"""Join independently approved artworks with current rigs and scene geometry, then deduplicate."""
from corrections import *
from historical import LEGACY
RUNTIME=P/'project/motion'
SELECTION=P/'portraits/selection.jsonl'
QMAN=LIBRARY.with_name('manifest.json')
def access_index(base,library=None):
    keyed={x['key']:x for x in lines(library or LIBRARY) if x['key'].startswith(('h:','a:'))}
    result={}
    for code,r in base.items():
        if not code.startswith('cg:'):continue
        k=r.get('library_key','h:'+r['variant'])
        if k in keyed:result[code]=keyed[k]
    return result
def library_admitted(b,row):
    if not b['eligible'] or row.get('preview_ok') is not True or row.get('review') is not False or row.get('kind')!='cg':return False
    if row.get('key')!=b.get('library_key','h:'+b['variant']):return False
    return row.get('sha256')==b['sha256'] and row.get('path')==b['file'] and row.get('bytes')==b['bytes'] and [row.get('width'),row.get('height')]==b['size']
def positive_delta(b,d,seen):
    return (b['eligible'] and d.get('id')==d.get('cg_id')==b['id'] and d['decision']=='ordinary' and d.get('evidence') and d.get('sites')
        and d['job_id']==b['art_id'] and d['source_key']==b['asset_key'] and d.get('selected_source_key',d['source_key'])==b.get('selected_asset_key',b['asset_key']) and d['gallery_ids']==b['gallery_ids']
        and b['library_key']==d['key']==seen.get('key') and d['sha256']==b['sha256']==seen.get('sha256')
        and d['path']==b['file']==seen.get('path') and seen.get('kind')=='cg'
        and seen.get('review') is False and seen.get('preview_ok') is True and seen.get('age_gate')=='all_ages')
def visual_admitted(b,v):
    return bool(b['eligible'] and v.get('key')==b.get('library_key','h:'+b['variant']) and v.get('preview_ok') is True
                and v.get('kind')=='cg' and v.get('age_gate')=='all_ages' and v.get('review') is False
                and v.get('sha256')==b['sha256'] and v.get('path')==b['file'] and v.get('evidence') and v.get('age_evidence'))
def direct_scenes():
    calls=defaultdict(set)
    for r in lines(HERE/'formal-assets.jsonl'):
        if r['kind']=='cg' and r['status'] in {'admitted_rendition','approved_original_only','stage_plan','conditional_preload'}:
            calls[r['source'],r['asset_key']].update(r['source']+':'+s for s in r['scenes'])
    return calls
def rules(base,partial):
    initial=list(lines(P/'cg_review/decisions.jsonl'))
    assert {x['id'] for x in initial}=={x['id'] for x in lines(HERE/'cg.jsonl') if x['eligible']}
    art=set(read(P/'cg/approved_visual.json'))
    delta={r['id']:r for r in lines(SUPPLEMENT)}
    if GALLERY_GAPS.is_file():
        delta.update({r['id']:r for r in lines(GALLERY_GAPS) if r.get('id')=='cg:ot_hiy07'})
    visual={r['key']:r for r in lines(SEEN)}
    for b in lines(HERE/'cg.corrections.jsonl'):
        if b['id'] not in delta:
            art.discard(b['id'])
            continue
        r=delta[b['id']]
        assert b['library_key']==r['key'] and r['source_key']==b['asset_key'] and b['art_id']==r['job_id']
        if positive_delta(b,r,visual.get(b['library_key'],{})):
            initial.append(r)
        else:
            art.discard(b['id'])
    calls=direct_scenes()
    for k in list(art):
        b=base[k]
        scopes=calls[b['source'],b['asset_key']]
        if scopes and not (scopes-set(A['scenes'])):art.discard(k)
    if not partial or LIBRARY.is_file():
        art={k for k in art if k in base and visual_admitted(base[k],visual.get(base[k].get('library_key','h:'+base[k]['variant']),{}))}
    return initial,art
def dedup(result,pack,base,people,art,access):
    """Sharing a display record must never give an alias access to the gallery."""
    groups={}
    historical={r['id']:r for r in lines(LEGACY)}
    records=[]
    gallery_map={g['id']:g for g in gallery}
    for key in ('portraits','cg'):
        accepted=[]
        if key=='portraits':result[key].sort(key=lambda x:x['id'])
        if key=='cg':
            # Preserve the human-facing original number instead of an internal e_ mirror.
            result[key].sort(key=lambda x:(x['id'].startswith('cg:e_'),x['id']))
        for x in result[key]:
            code=x['id']
            b=base[code]
            info=dict(id=code,asset_key=x['asset_key'],source=x['source'],sources=x['sources'],
                      variant=x['variant'],actor=x['actor'],group=x['group'])
            if key=='portraits':
                r=people[code]
                g=[key,x.get('sha256') or x.get('recipe_id'),x['character_id'],r['outfit'],r['pose'],r['face'],
                   r.get('camera'),r['body'],r['facial']]
                info['geometry_key']=sha(js(g).encode())
                if code in historical:
                    h=historical[code]
                    assert h['selected_key']==b['asset_key'] and h['source']==b['source']
                    x['original_asset_key']=info['original_asset_key']=h['original_asset_key']
                    x['aliases']=sorted(set(x.get('aliases',[]))|{h['original_name'],h['original_asset_key']})
                info['group']=b.get('group','')
                info['selected_name']=b.get('selected_name','')
            else:
                r=art[code]
                g=[key,x['sha256'],x['size'],r.get('rect'),r.get('crop'),r.get('layers'),r.get('tint')]
                ids=b['gallery_ids']
                assert ids and set(ids)<=gallery_allow and not set(ids)&gallery_block
                info['gallery']=[{k:gallery_map[i].get(k) for k in ['id','kind','sources','visits','gates','routes','label']}for i in ids]
                if b.get('correction'):
                    info['correction']=b['correction']
                    info['selected_asset_key']=b.get('selected_asset_key',b['asset_key'])
                    info['context_source']=b['source']
                    info['context_asset_key']=b['asset_key']
                    x['aliases']=sorted({b['asset_key'],info['selected_asset_key'],b.get('selected_name','')}-{''})
                if access is not None:
                    a=access[code]
                    info['library']={k:a.get(k) for k in ('key','old_routes','routes','visits','gates','kind','people','primary','preview_ok','age_gate','visual_age_gate','gallery_gate','source_keys','preview_reason','selected_source','selected_source_key','selected_gate')}
                    if a.get('people'):
                        x['people']=a['people']
                        x['aliases']=sorted({*x.get('aliases',[]),*(s for s in a['people'] if isinstance(s,str))})
            signature=sha(js(g).encode())
            master=groups.get(signature)
            if master is None:
                x['alias_ids']=[]
                x.setdefault('aliases',[])
                groups[signature]=master=x
                accepted.append(x)
            else:
                master['alias_ids'].append(code)
                master['aliases']=sorted({*master.get('aliases',[]),*x.get('aliases',[]),code,code.split(':',1)[1],x['asset_key'],x['variant'],x['source'],x['actor']}-{''})
            info['main_id']=master['id']
            records.append(info)
        result[key]=accepted
    keys={part['id'] for k in ('portraits','cg')for row in result[k]for part in row.get('parts',[row])}
    payload=[r for r in pack if r['id'] in keys]
    assert keys=={r['id'] for r in payload}
    return result,payload,records
def generate(pts,cards,decisions,base,visual,access):
    assert len({r['id'] for r in decisions})==len(decisions)
    allow={r['id'] for r in decisions if r['decision']=='ordinary' and r.get('evidence')}
    result={'schema':'wings-motion-catalog-v1','portraits':[],'cg':[]}
    pack={}
    # Six module pairs have different production filenames and exactly the same approved bytes.
    # Use the last recorded physical alias consistently with the packager. Keep every path in the source ledger.
    part_file={p['id']:p['file'] for b in base.values() if b['eligible'] for p in b.get('parts',[]) if p['eligible']}
    def media(b):
        assert b.get('eligible') is True
        uri='res://motion/assets/'+b['sha256']+'.blob'
        raw=dict(id=b['id'],file=part_file.get(b['id'],b['file']),uri=uri,sha256=b['sha256'],bytes=b['bytes'],size=b['size'])
        assert pack.setdefault(b['id'],raw)==raw
        return dict(file=uri,sha256=b['sha256'],bytes=b['bytes'])
    def add(group,b,extra):
        row={k:b[k] for k in ['id','source','sources','asset_key','variant','size','eligible','group']}
        row.update(extra)
        if 'parts' in b:
            assert group=='portraits' and b['parts'][0]['size']==b['size']
            row.update(parts=[],recipe_id=b['recipe_id'])
            for i,part in enumerate(b['parts']):
                assert part['op']==('base' if not i else 'replace') and part['id']=='part:'+part['sha256']
                assert all(0<=x and x+n<=bound for x,n,bound in zip(part['offset'],part['size'],b['size']))
                entry={k:part[k] for k in ('op','offset','size','id','eligible')}
                entry.update(media(part))
                row['parts'].append(entry)
        else:row.update(media(b))
        result[group].append(row)
    for rec in pts:
        b=base[rec['id']]
        if rec.get('eligible') is not True or b['eligible'] is not True:continue
        assert rec['character_id']==b['character_id'] and rec['body']['size']==b['size'],rec['id']
        fields={k:rec[k] for k in ['actor','outfit','pose','pose_id','face','quality','character_id','camera'] if k in rec}
        fields['actor_id']=b['character_id']
        if rec['id'].startswith('portrait:extra_'):
            fields['variant']=rec.get('variant',rec['id'].split(':',1)[1])
            fields['selected_name']=b['selected_name']
            fields['aliases']=[b['variant'],b['selected_name'],b.get('reference_id','')]
        add('portraits',b,fields)
    for code,rec in cards.items():
        if code not in allow or code not in visual:continue
        b=base[code]
        if access is not None and not library_admitted(b,access.get(code,{})):continue
        if b['eligible'] is not True:continue
        assert rec['size']==b['size'] and rec['sha256']==b['sha256'] and rec['mode'] in {'motion','static'},code
        fields=dict(actor=rec.get('actor',''),mode=rec['mode'],group=rec.get('group',b['group']),variant=rec.get('variant',b['variant']))
        if b.get('selected_source',b['source'])!=b['source']:
            assert rec.get('source')==b['selected_source'] and rec.get('scene_source')==b['source']
            fields.update(source=b['selected_source'],asset_key=b['selected_asset_key'],context_source=b['source'],
                          context_asset_key=b['asset_key'],variant=stem(b['selected_asset_key'].split('::')[-1]))
        add('cg',b,fields)
    ids=[r['id'] for kind in ['portraits','cg'] for r in result[kind]]
    assert len(set(ids))==len(ids) and pack
    return dedup(result,list(pack.values()),base,{x['id']:x for x in pts},cards,access)
def join(partial=False,check=False,phase=False):
    out=HERE/'phase01' if phase else HERE
    if phase:
        shortlist=[Q2/'library/cg',ROOT/'临时/Wingless-Assets-20261219/library/phase01']
        fixed=[p for p in shortlist if (p/'manifest.json').is_file() and (p/'entries.jsonl').is_file()]
        assert len(fixed)==1,'Exactly one phase01 permission table is required'
        library=fixed[0]/'entries.jsonl'
        manifest=fixed[0]/'manifest.json'
        assert check or not (out/'assembly.json').exists(),'The phase01 directory has already been signed'
    else:library,manifest=LIBRARY,QMAN
    assert not partial,'Sample generation has ended. A signed direct-source entry is required.'
    pts=RUNTIME/'portraits/index.json'
    cpath=RUNTIME/'cg/index.json'
    dpath=P/'cg_review/decisions.jsonl'
    vpath=P/'cg/approved_visual.json'
    from lock_portraits_r2 import LOCK,projection,build as portrait_lock
    inputs=inventory_paths()+[LOCK,pts,cpath,dpath,vpath,DELTA,SUPPLEMENT,SEEN,LEGACY,Q2/'images/keys.jsonl',HERE/'formal-assets.jsonl']
    if GALLERY_GAPS.is_file():inputs.append(GALLERY_GAPS)
    access_paths=[library,manifest]
    inputs.extend([SELECTION,*access_paths,P/'cg/coverage.jsonl',RUNTIME/'faces/lids.json'])
    original={q:digest(q) for q in inputs}
    base=inventory_all()
    people=read(pts)['portraits']
    cards=read(cpath)['items']
    approved,visual=rules(base,partial)
    if not partial:
        selected={r['id']:r for r in lines(SELECTION)}
        assert {k for k,x in base.items() if x['eligible'] and k.startswith('portrait:extra_')}==set(selected)
        rigs={r['id']for r in people if r.get('eligible') is True}
        wanted={k for k,b in base.items() if k.startswith('portrait:') and b['eligible'] and
                (k not in selected or selected[k]['decision']=='include')}
        assert rigs==wanted,sorted(rigs^wanted)
        assert all(r['decision']=='include' and r['reason'] and r['asset_key']==base[k]['asset_key'] and r['size']==base[k]['size'] for k,r in selected.items()),'Re-examine alias or dormant candidates'
    access=access_index(base,library)
    if access is not None:
        lib=read(manifest)
        assert lib['outputs']['entries.jsonl']==original[library]
        for q,h in original.items():
            if rel(q) in lib.get('inputs',{}):assert lib['inputs'][rel(q)]==h,rel(q)
    if not partial:assert set(access)=={k for k in base if k.startswith('cg:')}
    result,pack,aliases=generate(people,cards,approved,base,visual,access)
    assert result['cg'] and result['portraits']
    assert projection(result,pack,aliases)==portrait_lock(False)
    assert all(digest(q)==sha0 for q,sha0 in original.items()),'Input changed during assembly'
    runtime=out/'index.json' if phase else RUNTIME/'catalog/index.json'
    if check:
        assert read(runtime)==result and list(lines(out/'pack.jsonl'))==pack and list(lines(out/'aliases.jsonl'))==aliases
    else:
        rows(out/'pack.jsonl',pack)
        rows(out/'aliases.jsonl',aliases)
        save(runtime,(js(result)+'\n').encode())
    pins={rel(q):code for q,code in original.items()}
    pins.update({rel(q):digest(q)for q in (runtime,out/'pack.jsonl',out/'aliases.jsonl')})
    record=dict(sample=phase,pins=pins,stage='phase01' if phase else 'release',library=rel(library))
    if check:assert read(out/'assembly.json')==record
    else:save(out/'assembly.json',(js(record)+'\n').encode())
    print('aliases incl main',len(aliases),'portraits',len(result['portraits']),'cg',len(result['cg']),'parts',len(pack),'images',len({r['sha256'] for r in pack}))
    return result,pack,aliases
if __name__=='__main__':
    assert __debug__
    join('--sample' in sys.argv,'--check' in sys.argv,'--phase01' in sys.argv)
