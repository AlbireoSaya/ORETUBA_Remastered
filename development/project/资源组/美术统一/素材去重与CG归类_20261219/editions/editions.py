"""WINGS-ART-01. Display editions by native image identity. Never read image payloads."""
from pathlib import Path
from collections import defaultdict,Counter
import hashlib, json, csv, argparse

HERE=Path(__file__).resolve().parent
Q=HERE.parent
ROOT=HERE.parents[5]
R=Q.parents[1]
T=ROOT/'临时/Wingless-Assets-20261219'
ART=R/'游戏资源库/美术'
IM=Q/'images'
LINKS=Q/'links'
PROD=Q/'library/entries.jsonl'
SCALE=R/'美术统一_超分/超分清单.tsv'
OTR=ART.parent/'原始媒体/manifest-OTR.jsonl'
INPUTS=[OTR,IM/'keys.jsonl',IM/'objects.jsonl',IM/'sources.jsonl',IM/'aliases.jsonl',
        LINKS/'links.jsonl',LINKS/'selected.jsonl',LINKS/'hd-provenance.jsonl',
        ART/'索引.jsonl',SCALE]
def check(value,why):
    if not value:raise ValueError(why)
def packed(x):
    return json.dumps(x,separators=(',',':'),ensure_ascii=False,sort_keys=True)
def digest(x):
    return hashlib.sha256(packed(x).encode('utf-8')).hexdigest()
def file_hash(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def table(p):
    with p.open(encoding='utf-8-sig') as f:
        for line in f:yield json.loads(line)
def bykey(p):
    answer={}
    for row in table(p):
        check(row['key'] not in answer,(p,'duplicate key'))
        answer[row['key']]=row
    return answer
def put(path,items):
    data=''.join(packed(item)+'\n' for item in items).encode('utf-8')
    if path.exists():
        check(path.read_bytes()==data,('output differs, use fresh directory',path))
    else:
        with path.open('xb') as f:f.write(data)
def gates(x):
    return [x['age_gate'],x['selected_gate'] or x['gallery_gate'],x['visual_age_gate'],
            x['preview_ok'],x['review'],sorted(x['rating_hits']),sorted(x['rating_scene_hits'])]
def people(x):
    return [x['kind'],x['multi'],x['person_count']]+[sorted(x[k]) for k in
          ('routes','people','primary','companions','candidates')]
def qualification(x,anchor):
    reasons=[]
    if x['kind'] not in ('cg','background','cutin') or anchor['kind']!=x['kind']:reasons.append('kind')
    if x['conflicts'] or anchor['conflicts']:reasons.append('conflicts')
    if people(x)!=people(anchor):reasons.append('cast_or_kind')
    # Personal-page ownership is separate from who appears on screen. Missing
    # original-page credits for one remaster cannot be inherited from a sibling.
    if any(set(x.get(field,[]))!=set(anchor.get(field,[])) for field in ('personal_routes','personal_gallery')):
        reasons.append('personal_affiliation')
    first=x.get('personal_gallery_selected');second=anchor.get('personal_gallery_selected')
    if first and second and set(first)!=set(second):reasons.append('selected_owner')
    if gates(x)!=gates(anchor):reasons.append('access_partition')
    if x['age_gate'] not in ('all_ages','restricted') or x['age_gate']!=(x['selected_gate'] or x['gallery_gate']):
        reasons.append('unsettled_rating')
    if x['preview_ok'] and (x['review'] or x['age_gate']!='all_ages'):reasons.append('preview_conflict')
    return reasons

def prepare(lib):
    entries=bykey(lib);links=bykey(LINKS/'links.jsonl');sel=bykey(LINKS/'selected.jsonl')
    hd=bykey(LINKS/'hd-provenance.jsonl');keys=bykey(IM/'keys.jsonl')
    check(set(entries)==set(links)==set(keys) and len(entries)==3542,'keys differ')
    objects={x['sha256']:x for x in table(IM/'objects.jsonl')}
    native=defaultdict(set)
    for x in table(IM/'sources.jsonl'):
        if 'native' in x['relations']:native[x['source'],x['asset_key']].add(x['sha256'])
    otr={x['asset_key']:x for x in table(OTR) if x['kind']=='image' and x['status']=='available'}
    aliases={x['path']:x['sha256'] for x in table(IM/'aliases.jsonl') if 'unified_original' in x['roles']}
    art={};legacy={}
    for r in table(ART/'索引.jsonl'):
        if r['path'].startswith(('现行/事件CG/','现行/背景/')):
            art[f"a:{(ART/r['path']).relative_to(ROOT).as_posix()}"]=r
        elif r['representation']=='legacy_2x':
            legacy[r['path']]=r
    with SCALE.open(encoding='utf-8-sig',newline='') as f:
        scale={};scale_line={}
        for line,r in enumerate(csv.DictReader(f,delimiter='\t'),2):
            if r['类别']=='CG背景':
                k='h:'+Path(r['统一名']).stem.lower()
                scale[k]=r;scale_line[k]=line
    check(set(scale)==set(hd) and set(art)|set(hd)==set(sel),'source coverage')
    proofs={};versions=defaultdict(list)
    for k,x in entries.items():
        h=x['sha256'];v=links[k];versions[h].append(k)
        check(all(x[t]==v[t]==keys[k][t] for t in ('path','sha256','width','height','bytes')),(k,'input drift'))
        check(objects[h]['format']=='png' and objects[h]['depth']==8,(k,'format'))
        pr=proofs[k]=dict(key=k,sha256=h,entry_sha256=digest(x),anchor=None,reasons=[])
        reasons=pr['reasons']
        if k.startswith('g:'):
            check(k==f"g:picture:{x['width']}x{x['height']}:{objects[h]['rgba8_sha256']}",(k,'gallery digest'))
            check(x['gates']==v['gates'] and x['visits']==v['visits'],(k,'access provenance'))
            pr.update(anchor=k,proof='gallery',source_rgba8=objects[h]['rgba8_sha256'])
            continue
        s=sel[k]
        check(all(x[t]==(s[t] if s[t] is not None else '') for t in ('selected_source','selected_source_key','selected_gate','selected_gallery_keys','sha256','path')),(k,'selection drift'))
        sk=(s['selected_source'],s['selected_source_key'])
        origins=[o for o in v['origins'] if (o['source'],o['asset_key'])==sk]
        pr.update(source=sk[0],asset_key=sk[1])
        if k.startswith('h:'):
            p=hd[k]
            check(p['sha256']==h and p['path']==x['path'] and aliases[p['input_path']]==p['input_sha256'],(k,'hd drift'))
            pr.update(proof='hd_2x',input_sha256=p['input_sha256'])
            if p['scale_canvas_changed']:reasons.append('changed_canvas')
            if not p['bytes_equal'] or p['extracted_sha256']!=p['input_sha256']:reasons.append('changed_input')
        else:pr['proof']='accepted_proportional_master'
        if len(origins)!=1:reasons.append('missing_selected_origin')
        if len(s['selected_gallery_keys'])!=1:
            reasons.append('no_unique_gallery_anchor')
            continue
        gk=s['selected_gallery_keys'][0];anchor=entries[gk]
        check(gk.startswith('g:'),(k,gk))
        pr['anchor']=gk
        reasons.extend(qualification(x,anchor))
        if len(origins)!=1:continue
        master=objects[anchor['sha256']]
        sw,sh=anchor['width'],anchor['height']
        rgba=master['rgba8_sha256'];pr['source_rgba8']=rgba
        native_id=f'rgba8:{sw}x{sh}:1:{rgba}'
        if origins[0]['native_identity']!=native_id:reasons.append('native_raster')
        if not any((o['source'],o['asset_key'])==sk and o['native_identity']==native_id for o in links[gk]['origins']):
            reasons.append('gallery_member')
        if x['width']*sh!=x['height']*sw:reasons.append('aspect_ratio')
        # Confirm the selected raw object's complete raster and colour metadata
        # when a second encoded representation exists. No image data is opened.
        for raw in native[sk]:
            if raw!=anchor['sha256'] and any(objects[raw].get(t)!=master.get(t) for t in
                ('width','height','rgba8_sha256','png_type','side_sha256','depth')):
                reasons.append('raw_layout_or_colour')
        if k.startswith('h:'):
            img=objects[p['input_sha256']];j=scale[k]
            hist=legacy[p['legacy_index']]
            hist_source='Prelude' if hist['source']=='OTP' else hist['source']
            if (p['recovered_source_key']!=sk[1] or hist_source!=sk[0] or
                hist['origin_path']!=x['path'] or hist['sha256']!=h or
                hist['evidence']['path']!=SCALE.relative_to(ROOT).as_posix() or
                hist['evidence']['line']!=scale_line[k]):
                reasons.append('hd_source')
            pr['scale_line']=scale_line[k]
            if (j['状态'],j['倍数'],j['输入画布(w,h)'],j['输出画布(w,h)'])!=('ok','2',f'{sw}x{sh}',f'{sw*2}x{sh*2}'):
                reasons.append('hd_recipe')
            if (x['width'],x['height'])!=(2*sw,2*sh):reasons.append('not_full_2x')
            actual_rgba=img.get('rgba8_sha256')
            if not actual_rgba and sk[0]=='OTR' and sk[1] in otr:
                native_otr=otr[sk[1]]
                decoded=native_otr['bindings'].get('decode_provenance',{})
                if (decoded.get('decoded_file_sha256')==p['input_sha256'] and
                    native_otr['source']==sk[0] and native_otr['sha256']==anchor['sha256']
                    and native_otr['original_sha256']==origins[0]['original_sha256']
                    and native_otr['evidence']=='indexed_raw_and_rgba8_sha256'
                    and native_otr['frame_count']==1 and native_otr['rgba8_sha256']==rgba):
                    actual_rgba=rgba
                    pr['input_proof']='otr_lossless_decode_provenance'
            if actual_rgba!=rgba or any(img.get(t)!=master.get(t) for t in ('width','height','png_type','side_sha256','depth')):
                reasons.append('hd_input_raster_or_colour')
            if objects[h]['png_type']!=img['png_type']:reasons.append('hd_channel_change')
        else:
            j=art[k];geo=j['geometry'];pr['job_id']=j['job_id']
            ident=[r for r in j['source_identities'] if r['relation']=='selected_source']
            if not(len(ident)==1 and (ident[0]['source'],ident[0]['asset_key'])==sk and
                   ident[0]['native_canvas']==[sw,sh] and ident[0]['rgba_sha256']==rgba):
                reasons.append('art_selected_source')
            if not(j['sha256']==j['origin_sha256']==h and j['job_id'] in v['job_ids'] and
                   j['processing_stage']=='upscale_master' and j['representation']=='proportional_master'
                   and j['media_acceptance']=='user_dimension_table_pass' and geo['native_canvas']==[sw,sh]
                   and geo['target_canvas']==[x['width'],x['height']] and
                   geo['source_to_output_scale_xy']==[x['width']/sw,x['height']/sh]):
                reasons.append('not_accepted_full_frame')
            if master['png_type']!=objects[h]['png_type'] and not (master['png_type']==2 and
                     objects[h]['png_type']==6 and j.get('alpha_range')==[255,255]):
                reasons.append('uncertain_alpha')
            if not native[sk] or anchor['sha256'] not in native[sk]:reasons.append('missing_raw_file_match')
    check(len(versions)==3509,'file count')
    return entries,versions,proofs

def assemble(lib):
    e,versions,proof=prepare(lib)
    kept=defaultdict(list)
    for h,ks in versions.items():
        if any(k[0]=='g' for k in ks):
            check(len(ks)==1,'ambiguous gallery')
            continue
        targets={proof[k]['anchor'] for k in ks}
        if len(targets)!=1 or None in targets or any(proof[k]['reasons'] for k in ks):
            if len(ks)>1:
                for k in ks:proof[k]['reasons'].append('isolate_file_aliases')
            continue
        kept[next(iter(targets))].append(h)
    groups=[];excluded=[];members=[]
    def emit(hashes,anchor):
        hashes=sorted(hashes)
        keys=sorted(k for h in hashes for k in versions[h])
        pref=sorted(keys,key=lambda k:('ahg'.index(k[0]),-e[k]['width']*e[k]['height'],k))
        gid='ed:'+digest(hashes)
        if len(hashes)>1:
            mode='versions';basis=['同一原画的完整尺寸与 RGBA 指纹已核对']
            if any(k[0]=='a' for k in keys):basis.append('现行工单选用原件一致，保留整幅等比母版')
            if any(k[0]=='h' for k in keys):basis.append('高清输入与提取件一致，保留原画幅的二倍版本')
            partitions=[dict(keys=keys)]
        elif len(keys)>1:
            mode='aliases';basis=['文件字节相同，各来源的访问与分级单列']
            partitions=[dict(keys=[k]) for k in keys]
        else:
            mode='single';basis=['独立保留'];partitions=[dict(keys=keys)]
        groups.append(dict(group_id=gid,key_count=len(keys),object_count=len(hashes),keys=keys,
                           sha256s=hashes,preferred_keys=pref,basis=basis,mode=mode,
                           partitions=partitions,anchor=anchor))
        for k in keys:
            pr=proof[k]
            members.append(dict(group_id=gid,mode=mode,**pr))
            if pr['reasons']:excluded.append(dict(group_id=gid,**pr))
    assigned=set()
    for k,seq in kept.items():
        hashes=seq+[e[k]['sha256']]
        candidates=[e[item] for h in hashes for item in versions[h]]
        declared={tuple(sorted(x['personal_gallery_selected'])) for x in candidates if x.get('personal_gallery_selected')}
        if len(declared)>1:
            for x in candidates:
                if x['key']!=k:proof[x['key']]['reasons'].append('selected_owner')
            continue
        check(not assigned.intersection(hashes),'duplicate object assignment')
        assigned.update(hashes);emit(hashes,k)
    for h in sorted(set(versions)-assigned):emit([h],None)
    return sorted(groups,key=lambda j:j['group_id']),sorted(members,key=lambda j:j['key']),sorted(excluded,key=lambda j:j['key'])

def build(lib,out):
    pins={p.relative_to(ROOT).as_posix():file_hash(p) for p in INPUTS+[lib]}
    groups,members,excluded=assemble(lib)
    out.mkdir(parents=True,exist_ok=True)
    for label,items in [('groups',groups),('members',members),('excluded',excluded)]:
        put(out/(label+'.jsonl'),items)
    check(all(file_hash(ROOT/p)==d for p,d in pins.items()),'changed inputs')
    summary=dict(schema='wingless-editions/1',library_sha256=pins[lib.relative_to(ROOT).as_posix()],
        groups_sha256=file_hash(out/'groups.jsonl'),key_count=len(members),object_count=3509,
        group_count=len(groups),folded_objects=3509-len(groups),modes=dict(Counter(j['mode'] for j in groups)),
        object_counts=dict(Counter(j['object_count'] for j in groups)),
        excluded_keys=len(excluded),reasons=dict(Counter(r for j in excluded for r in j['reasons'])),
        inputs=pins,media_reads=0,source_changes=0,redirects=0)
    put(out/'summary.json',[summary])
    print(packed({k:v for k,v in summary.items() if k!='inputs'}))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--trial',help='local metadata trial label, e.g. trial02')
    parser.add_argument('--revision',default='')
    parser.add_argument('--publish',action='store_true')
    opts=parser.parse_args()
    if opts.trial:
        check(not opts.publish and (opts.trial+opts.revision).isalnum(),'trial label')
        build(T/'library'/opts.trial/'entries.jsonl',T/'editions'/(opts.trial+opts.revision))
    else:build(PROD,HERE if opts.publish else T/'editions/repro')
