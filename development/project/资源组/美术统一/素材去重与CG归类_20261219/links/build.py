"""WINGS-ART-01. Join existing manifests only. No image decoder or game call."""
from __future__ import annotations
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os
import sqlite3

HERE = Path(__file__).resolve().parent
ROOT = next(x for x in HERE.parents if (x/'Galgame.md').is_file())
Q = HERE.parent.relative_to(ROOT)
U = Q.parent
R = U.parent
A = R/'游戏资源库/美术'
F = Path('成品/我们没有翅膀 重制版/formal_data')
H = R/'美术统一_超分/CG背景'
T = Path('临时/Wingless-Assets-20261219/links')
FIVE = Path('工具/五源素材索引/asset-index.sqlite3')
SIX = R/'游戏资源库/六源运行库/r05/catalog.sqlite3'
READBACK = Path('临时/流程图贴纸74-20261206/鉴赏/r04-final/source-readback.json')
GALLERY = F/'gallery-catalog/index.json'
RATING = F/'age-rating-r01.json'
PRIOR = U/'1080p批量超分/本地超分交接/全角色事件CG盘点/全覆盖及原场索引.jsonl'
PHYSICAL = Q/'images/keys.jsonl'
TABLE = U/'清单_CG背景.tsv'
SCALES = H.parent/'超分清单.tsv'
ART = A/'索引.jsonl'
JOBS = A/'工单索引.jsonl'
SOURCE = {'ot':'OT','ota':'OTA','otv':'OTV','otr':'OTR','otp':'Prelude','np':'NP'}
FIXED = {GALLERY:'77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059',
         READBACK:'ebd9a57b684d6f2866943fac43cbec254e51bcb80d79c42a740bfadd28fde655',
         PHYSICAL:'c35620445e95b357a3453b1f0f5770961924d83465188923ae0986748a755c2a'}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def read(p):
    return json.loads((ROOT/p).read_bytes())


def lines(p):
    with (ROOT/p).open(encoding='utf-8-sig') as f:
        for row in f:
            yield json.loads(row)


def table(p):
    with (ROOT/p).open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f, delimiter='\t')


def sha(p):
    with (ROOT/p).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def compact(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))


def encode(rows):
    return ''.join(compact(row)+'\n' for row in rows).encode('utf-8')


def save(p,data):
    target=ROOT/p
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists() and target.read_bytes()==data:
        return
    tmp=target.with_name(target.name+'.partial')
    tmp.write_bytes(data)
    os.replace(tmp,target)


def database(p):
    return closing(sqlite3.connect((ROOT/p).as_uri()+'?mode=ro&immutable=1',uri=True))


def krfile(s):
    return R/'krkr素材库'/s/'_清单.json'


def catalogs():
    definitions={}
    signatures=defaultdict(list)
    np_index=defaultdict(list)
    with database(FIVE) as five:
        for s,k,name,sha256,raw in five.execute(
                "SELECT source,asset_key,name,raw_sha256,record_json FROM asset WHERE kind='image'"):
            info=json.loads(raw)
            rgba=info.get('visual_sha256')
            w,h=info.get('width'),info.get('height')
            sig=f'rgba8:{w}x{h}:1:{rgba}' if rgba and info.get('frame_count')==1 else None
            definitions[s,k]=dict(source=s,asset_key=k,name=name,original_sha256=sha256,
                                  native_identity=sig,catalog='five')
            if s=='NP':
                np_index[name.casefold()].append(k)
    with database(SIX) as six:
        for s,k,sig,digest,raw in six.execute(
                "SELECT source,asset_key,native_identity,raw_sha256,details_json "
                "FROM original_asset WHERE kind='image'"):
            evidence=json.loads(raw)['evidence']
            if (s,k) in definitions:
                x=definitions[s,k]
                check(x['original_sha256']==digest,(s,k,'raw sha256'))
                if sig and x['native_identity']:
                    check(x['native_identity']==sig,(s,k,'native pixels'))
            else:
                check(s=='Prelude',(s,k,'six-source asset'))
                x=definitions[s,k]=dict(source=s,asset_key=k,name=k.rsplit('/',1)[-1],
                                         original_sha256=digest,catalog='six',native_identity=sig)
            if sig:
                signatures[s,sig].append(k)
            if s!='Prelude':
                x['catalog']='five+six'
    return definitions,signatures,np_index


def extraction():
    result=defaultdict(list)
    for src in SOURCE:
        manifest=read(krfile(src))
        if isinstance(manifest,dict):
            manifest=manifest['entries']
        for i,x in enumerate(manifest):
            base=Path(x['out_relpath'])
            if base.suffix.lower()=='.png':
                result[src,base.stem.casefold()].append((i,x))
    return result


def selected(p,kr,np_index,defs):
    src=p['选中源']
    s=SOURCE[src]
    stem=Path(p['选中原名']).stem.casefold()
    candidates=kr[src,stem]
    selected=[x for x in candidates if x[1]['out_bytes']==int(p['字节'])]
    # EyeCatch has duplicated system/extracted entries. Retain the actual PIC selection.
    if len(selected)>1:
        check(src=='otv' and {x['orig_name'].casefold() for _,x in selected}=={selected[0][1]['orig_name'].casefold()},
              ('duplicate extraction',stem))
        selected=[x for x in selected if x[1]['out_relpath'].startswith('pic/')]
    if not selected:
        check(src=='ota' and stem.startswith('ota_cit') and len(candidates)==1,('byte discrepancy',src,stem))
        selected=candidates
    check(len(selected)==1,(src,stem,'legacy selection'))
    n,row=selected[0]
    local=row['orig_name']
    name=Path(local).stem
    archive=row['archive'].split('/')[-1]
    if s=='NP':
        options=np_index[name.casefold()]
        check(len(options)==1,(s,name,'NP archive'))
        k=options[0]
    elif s=='OTV':
        primary={'CG':'CG.cpk','CHR':'CHR.cpk','EyeCatch':'SystemData.cpk'}[archive]
        if archive=='EyeCatch' and ('OTV','CG.cpk::'+local) in defs:
            check(('OTV','SystemData.cpk::'+local) not in defs,('EyeCatch ambiguous',name))
            primary='CG.cpk'
        k=primary+'::'+local
    elif s=='OTR':
        check(archive=='PIC',('OTR',archive))
        k='OTR:pic.lpk:'+name.lower()+'.elg'
    elif s=='OT':
        k='OT:'+archive+'/'+local
    elif s=='OTA':
        k='ota:'+archive.lower()+':'+local
    elif s=='Prelude':
        check(archive=='PIC',('Prelude',archive))
        k='Prelude:PIC.LPK/'+name+'.elg'
    else:
        raise ValueError(s)
    # A legacy locator that has no matching database row must not be promoted to a verified key.
    return s,k,n,row


def picture_signature(pid):
    prefix,size,digest=pid.split(':')
    check(prefix=='picture' and len(digest)==64,pid)
    return 'rgba8:'+size+':1:'+digest


def raw_inputs():
    for p,expected in FIXED.items():
        check(sha(p)==expected,p.as_posix())
    g=read(GALLERY)['pictures']
    rating=read(RATING)
    check(rating['gallery_catalog_sha256']==FIXED[GALLERY],'rating-gate catalog mismatch')
    allowed=set(rating['all_ages_gallery_entries'])
    blocked=set(rating['gallery_entries'])
    check(not allowed & blocked and allowed|blocked=={x['id'] for x in g},'gallery age partition')
    physical={x['key']:x for x in lines(PHYSICAL)}
    check(len(physical)==3542,'physical key set')
    jobs={x['job_id']:x for x in lines(JOBS) if x['category'] in {'cg','background','cutin'}}
    refs={}
    for jid,x in jobs.items():
        for m in x['source_identities']:
            addr=m['source'],m['asset_key']
            check(addr not in refs or refs[addr]==jid,('art job conflict',addr))
            refs[addr]=jid
    return g,rating,physical,jobs,refs


def build():
    gallery,rating,physical,jobs,refs=raw_inputs()
    defs,signatures,np_index=catalogs()
    kr=extraction()
    readback={x['id']:x for x in read(READBACK)['photos']}
    poses={x['id']:x for x in lines(PRIOR)}
    gated_keys={k.casefold() for k in rating['gallery_assets']}
    denied=set(rating['gallery_entries'])
    scales={x['统一名']:x for x in table(SCALES) if x['类别']=='CG背景'}
    entries={}
    addresses={}
    source_lookup=defaultdict(set)
    job_lookup=defaultdict(set)
    identity_lookup=defaultdict(set)
    file_lookup=defaultdict(set)

    def row(key,path,label,kind,addrs,evidence,**values):
        check(key not in entries,key)
        x=dict(physical[key])
        check(path.as_posix()==x['path'],('path',key))
        check(not path.is_absolute() and '..' not in path.parts and (ROOT/path).stat().st_size==x['bytes'],('bytes',key))
        job_ids=sorted({refs[a] for a in addrs if a in refs})
        x.update(label=label,old_kind=kind,old_routes=[],gates=[],visits=[],
                 gallery_gate=None,sources=sorted({s for s,k in addrs}),
                 source_keys=[k for s,k in addrs],job_ids=job_ids,evidence=evidence)
        x.update(values)
        addresses[key]=addrs
        x['origins']=[defs[addr] for addr in addrs]
        for addr in addrs:
            source_lookup[addr].add(key)
            identity=defs[addr]['native_identity']
            if identity:
                identity_lookup[identity].add(key)
        for jid in job_ids:
            job_lookup[jid].add(key)
        file_lookup[x['sha256']].add(key)
        entries[key]=x
        return x

    for number,p in enumerate(gallery):
        pid=p['id']
        back=readback[pid]
        check(back['kind']==p['kind'] and back['routes']==p['routes'],('gallery readback',pid))
        addrs=[]
        sig=picture_signature(pid)
        for source in p['sources']:
            options=signatures[source,sig]
            check(len(options)==1,('picture ambiguity',source,pid))
            addrs.append((source,options[0]))
        check(set(addrs)=={(m['source'],m['asset_key']) for m in back['members']},('gallery member',pid))
        check(set(p['visits'])=={v for m in back['members'] for v in m['uses']},('gallery visits',pid))
        key='g:'+pid
        x=row(key,F/p['image']['file'],p['label'],p['kind'],addrs,[
            'gallery-catalog/index.json#pictures/'+str(number),
            '六源运行库/r05 original_asset 按来源、原画布与 RGBA8 指纹唯一匹配',
            'r04-final/source-readback.json 回读成员、原路由和访问场次'],
            gallery_index=number,old_routes=p['routes'],visits=p['visits'],gates=p['gates'],
            sources=p['sources'],gallery_gate='restricted' if pid in denied else 'all_ages',
            gallery_members=[{k:v for k,v in m.items() if k!='uses'} for m in back['members']])
        check(x['sha256']==p['image']['sha256'] and [x['width'],x['height']]==p['image']['size'],('gallery bytes',pid))

    for number,p in enumerate(table(TABLE),2):
        name=p['统一名']
        s,k,n,item=selected(p,kr,np_index,defs)
        key='h:'+Path(name).stem.casefold()
        sc=scales[name]
        addr=s,k
        valid=addr in defs
        refs_now=[addr] if valid else []
        if valid and defs[addr]['native_identity']:
            check(defs[addr]['native_identity'].split(':')[1]==p['尺寸(w,h)'],('legacy canvas',key))
        evidence=['清单_CG背景.tsv#L'+str(number),
                  str(krfile(p['选中源']).as_posix())+'#'+str(n),
                  '超分清单.tsv#CG背景/'+name]
        if not valid:
            evidence.append('仅旧提取档和成员名，正式原键索引未收，不用同名其他档替代')
        elif item['out_bytes']!=int(p['字节']):
            evidence.append('旧提取清单所记输出字节与后续统一选源不同，仅认同档成员来源')
        else:
            evidence.append('选中源、原件所属档、成员名及画布核对')
        src_path=U/'CG背景'/name
        check((ROOT/src_path).stat().st_size==int(p['字节']),('pre-scale file',key))
        x=row(key,H/name,Path(name).stem,{'CG':'cg','背景':'background','其他':'other'}[p['判读类别']],
              refs_now,evidence,sources=[s],old_kind_raw=p['判读类别'],selected_source=s,
              selected_source_key=k if valid else None,selected_name=p['选中原名'],legacy_key=k,
              legacy_record={'archive':item['archive'],'original_name':item['orig_name'],'entry':n,
                             'extracted_bytes':item['out_bytes'],'selected_bytes':int(p['字节']),
                             'selection':p['分类'],'canvas':p['尺寸(w,h)'],'mode':p['模式'],
                             'input_md5':sc['输入md5'],'output_md5':sc['输出md5'],
                             'input_path':src_path.as_posix(),'entry_source':p['选中源']})
        x['link_status']='indexed' if valid else 'legacy_only'
        x['legacy_bytes_match']=item['out_bytes']==int(p['字节'])
        x['scale_canvas_record']=sc['输出画布(w,h)']

    for n,master in enumerate(lines(ART),1):
        if not master['path'].startswith(('现行/背景/','现行/事件CG/')):
            continue
        path=A/master['path']
        key='a:'+path.as_posix()
        jid=master['job_id']
        job=jobs[jid]
        check(master['status']=='selected' and master['path'] in job['selected_paths'],('selected master',key))
        check(job['source_identities']==master['source_identities'],('job identities',jid))
        addrs=[(m['source'],m['asset_key']) for m in job['source_identities']]
        check(addrs[0]==(master['source'],master['asset_key']),('master identity',jid))
        check(job['source_identities'][0]['original_bytes_sha256']==defs[addrs[0]]['original_sha256'],('raw source',jid))
        x=row(key,path,Path(job['source_identities'][0]['name']).stem,master['category'],addrs,[
            '美术/索引.jsonl#L'+str(n),'美术/工单索引.jsonl#'+jid,
            '现行路径、选用原键、工单成员及原件字节摘要交叉核对'],
            selected_source=master['source'],selected_source_key=master['asset_key'],
            aliases=master['aliases'],art_roles=master['art_roles'],
            member_relations={m['asset_key']:m['relation'] for m in job['source_identities']},
            art_category=job['category'],master_representation=master['representation'],
            source_canvas=job['source_identities'][0].get('native_canvas'),
            crop_source_box=((master.get('geometry') or {}).get('crop_plan') or {}).get('source_box'))
        check(x['job_ids']==[jid] and x['sha256']==master['sha256'] and
              (x['width'],x['height'])==(master['width'],master['height']),('master bytes',key))
    check(entries.keys()==physical.keys(),'coverage')

    calls=defaultdict(lambda:defaultdict(list))
    with database(SIX) as db:
        for s,k,scene,site,role,uid,domain,record in db.execute(
                "SELECT source,asset_key,scene,site_json,role,use_id,domain,record_key FROM original_use "
                "WHERE kind='image' AND domain='image_r14' ORDER BY id"):
            if (s,k) in source_lookup:
                calls[s,k][s+':'+scene].append([json.loads(site) if site else None,role,uid,record])
    # r05 record_key is a database address. Two current system tables were reordered.
    # Re-resolve by the complete request, keeping both addresses when they differ.
    product={}
    for index,scene in enumerate(read(F/'image-library/index.json')['scenes']):
        path=F/'image-library'/scene['file']
        check(sha(path)==scene['sha256'],('selection file',scene['file']))
        for offset,selection in enumerate(read(path)['selections']):
            request=selection['request']
            addr=request['source'],request['asset_key']
            if addr not in source_lookup:
                continue
            sn=request['source']+':'+request['scene']
            signature=(addr,sn,compact(request['site']),request['role'],str(request['use_id']))
            check(signature not in product,('ambiguous formal use',signature))
            product[signature]=f'{index}/selections/{offset}'
    earlier=defaultdict(dict)
    for addr,scenes in calls.items():
        for sn,records in scenes.items():
            for record in records:
                site,role,uid,old=record
                actual=product.pop((addr,sn,compact(site),role,str(uid)))
                if old!=actual:
                    check(sn in {'OT:gallery.sob','OT:main.sob'} and role=='gallery_viewer_layer',
                          ('unexpected remap',sn,role))
                    earlier[addr][actual]=old
                    record[3]=actual
    check(not product,'formal uses missing from r05')
    # Keep research-only operations out of gallery visits and product calls.
    research=defaultdict(lambda:defaultdict(set))
    with database(FIVE) as db:
        for s,k,scene,site,uid,role in db.execute(
                "SELECT source,asset_key,scene,site_json,use_id,json_extract(record_json,'$.role') "
                "FROM asset_use WHERE kind='image' AND resolved=1 ORDER BY use_id"):
            if (s,k) in source_lookup:
                research[s,k][s+':'+scene].add(role or '')
    use_rows=[]
    for addr in sorted(source_lookup):
        s,k=addr
        use_rows.append(dict(source=s,asset_key=k,
                             calls=dict(calls[addr]),r05_previous_records=earlier[addr],
                             research_roles={v:sorted(roles) for v,roles in research[addr].items()}))
    by_asset={x['asset_key']:i for i,x in enumerate(use_rows)}
    check(len(by_asset)==len(use_rows),'source keys require source qualifier')

    for key,x in entries.items():
        addrs=addresses[key]
        jids=x['job_ids']
        visits={v for a in addrs for v in calls[a]}
        if key.startswith('g:'):
            check(set(x['visits'])<=visits,('no product request',key,sorted(set(x['visits'])-visits)))
        else:
            x['visits']=sorted(visits)
        x['call_rows']=[by_asset[k] for s,k in addrs]
        x['roles']=sorted({site[1] for addr in addrs for ss in calls[addr].values() for site in ss if site[1]})
        x['review_labels']={jid:poses[jid]['class'] for jid in jids if jid in poses}
        x['rating_scene_hits']=sorted(set(x['visits']) & rating['scenes'].keys())
        x['link_status']=x.get('link_status','indexed')
        relations=defaultdict(lambda:defaultdict(set))
        def join(others,via,proof):
            for other in others-{key}:
                relations[other][via].add(proof)
        for addr in addrs:
            join(source_lookup[addr],'source_key',addr[1])
            sig=defs[addr]['native_identity']
            if sig:
                join(identity_lookup[sig],'native_identity',sig)
        for jid in jids:
            join(job_lookup[jid],'job',jid)
        join(file_lookup[x['sha256']],'file_sha256',x['sha256'])
        x['related_keys']=sorted(relations)
        x['relations']=[dict(key=k,via=sorted(relations[k]),
                             evidence={v:sorted(p) for v,p in relations[k].items()}) for k in x['related_keys']]
        hits=set()
        exact_gallery=set()
        for k in [key]+x['related_keys']:
            target=entries[k]
            if target['gallery_gate']=='restricted':
                hits.add(k)
            if target['gallery_gate']=='all_ages':
                if k==key or {'source_key','native_identity','file_sha256'} & relations[k].keys():
                    exact_gallery.add(k)
            hits.update('asset:'+name for name in target['source_keys'] if name.casefold() in gated_keys)
            for jid in target['job_ids']:
                if (jobs[jid].get('content_review') or {}).get('classification')=='adult_confirmed':
                    hits.add('job:'+jid)
        x['rating_hits']=sorted(hits)
        x['all_ages_evidence']=sorted(exact_gallery)
        caution=any(v in {'边界或待判','同段剧情或同构图差分','画面可确认 H'} for v in x['review_labels'].values())
        x['age_gate']='restricted' if hits else ('all_ages' if exact_gallery and not caution else 'unknown')
    return list(entries.values()),use_rows


def output(rows,uses,write=False):
    tables={'links.jsonl':encode(rows),'calls.jsonl':encode(uses)}
    for name,data in tables.items():
        target=Q/'links'/name
        if write:
            save(target,data)
        else:
            check((ROOT/target).read_bytes()==data,('stale',name))
    summary={'format':'WINGS-ART-01/links-r1','files':{p:hashlib.sha256(v).hexdigest() for p,v in tables.items()},
             'counts':{},'source_origins':len(uses),
             'directed_relations':sum(len(x['related_keys']) for x in rows),
             'unique_files':len({x['sha256'] for x in rows})}
    by_key={x['key']:x for x in rows}
    for x in rows:
        for rel in x['relations']:
            reverse=by_key[rel['key']]['relations']
            check(dict(rel,key=x['key']) in reverse,('asymmetric',x['key'],rel['key']))
    for prefix,total in [('g:',1159),('h:',1361),('a:',1022)]:
        subset=[x for x in rows if x['key'].startswith(prefix)]
        check(len(subset)==total,(prefix,len(subset)))
        summary['counts'][prefix]={'entries':len(subset),'age_gate':dict(Counter(x['age_gate'] for x in subset)),
            'old_kind':dict(Counter(x['old_kind'] for x in subset)),
            'source_key_count':sum(len(x['source_keys']) for x in subset),
            'legacy_only':sum(x['link_status']=='legacy_only' for x in subset),
            'with_related':sum(bool(x['related_keys']) for x in subset),
            'with_visits':sum(bool(x['visits']) for x in subset)}
    if write:
        save(Q/'links/summary.json',(json.dumps(summary,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
    else:
        check(read(Q/'links/summary.json')==summary,'summary')
    print(compact(summary))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true',help='write the derived tables; default checks current files')
    args=parser.parse_args()
    output(*build(),write=args.write)
