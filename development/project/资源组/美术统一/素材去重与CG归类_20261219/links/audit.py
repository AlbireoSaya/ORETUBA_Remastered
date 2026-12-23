"""Audit fixed tables without writing to the product or opening any picture."""
from pathlib import Path
import hashlib
import argparse
from collections import Counter, defaultdict
from build import (ROOT, HERE, Q, R, F, PHYSICAL, GALLERY, RATING, JOBS, ART, TABLE,
                   SCALES, PRIOR, READBACK, SOURCE, krfile, lines, read, sha, compact,
                   encode, check, save, build, output)
from supplement import DECISIONS, DELTA, derive as ota
from gallery_gaps import CHAPTERS, derive as gaps
from verify import execute

L=Q/'links'


def audit():
    rows=list(lines(L/'links.jsonl'))
    bykey={x['key']:x for x in rows}
    physical={x['key']:x for x in lines(PHYSICAL)}
    originals=read(GALLERY)['pictures']
    official=read(RATING)
    galleries=[x for x in rows if x['key'].startswith('g:')]
    check(len(bykey)==len(rows)==3542 and set(bykey)==set(physical),'keys')
    check([x['key'][2:] for x in galleries]==[x['id'] for x in originals],'gallery order')
    for x,y in zip(galleries,originals,strict=True):
        check((x['old_kind'],x['old_routes'],x['label'],x['sources'],x['gates'],x['visits'])==
              (y['kind'],y['routes'],y['label'],y['sources'],y['gates'],y['visits']),x['key'])
        check((x['gallery_gate']=='restricted')==(y['id'] in official['gallery_entries']),x['key'])
    by_source=Counter()
    uses=list(lines(L/'calls.jsonl'))
    positions=defaultdict(list)
    for u in uses:
        for scene,records in u['calls'].items():
            for pos,role,uid,where in records:
                si,kind,idx=where.split('/')
                check(kind=='selections',where)
                positions[int(si)].append((int(idx),u['source'],u['asset_key'],scene,pos,role,str(uid)))
    scene_index=read(F/'image-library/index.json')['scenes']
    for i,slice_ in positions.items():
        rec=scene_index[i]
        fp=F/'image-library'/rec['file']
        check(sha(fp)==rec['sha256'],rec['file'])
        scene=read(fp)['selections']
        for idx,s,k,sn,pos,role,uid in slice_:
            req=scene[idx]['request']
            check((req['source'],req['asset_key'],req['source']+':'+req['scene'],
                   req['site'],req['role'],str(req['use_id']))==(s,k,sn,pos,role,uid),('call',sn,k))
            by_source[s]+=1
    check(sum(by_source.values())==8781 and len(positions)==739,'formal uses')
    remaps=sum(len(x['r05_previous_records']) for x in uses)
    check(remaps==1120,'legacy index remap')
    for x in rows:
        key=x['key']
        check(all(x[k]==v for k,v in physical[key].items()),key)
        check([uses[i]['asset_key'] for i in x['call_rows']]==x['source_keys'],('reference',key))
        check([q['key'] for q in x['relations']]==x['related_keys'] and key not in x['related_keys'],key)
        for rel in x['relations']:
            y=bykey[rel['key']]
            check(key in y['related_keys'] and set(rel['via'])==set(rel['evidence']),('relation',key))
            tests={'file_sha256':set([x['sha256']]) & {y['sha256']},
                   'source_key':set(x['source_keys']) & set(y['source_keys']),
                   'job':set(x['job_ids']) & set(y['job_ids']),
                   'native_identity':{m['native_identity'] for m in x['origins']} &
                                     {m['native_identity'] for m in y['origins']}}
            check({k:set(v) for k,v in rel['evidence'].items()}=={k:v for k,v in tests.items() if v},key)
        check(('restricted'==x['age_gate'])==bool(x['rating_hits']),key)
        if x['link_status']=='legacy_only':
            check(not x['source_keys'] and x['age_gate']=='unknown',key)
    check('g:picture:800x600:239ad6fd4feddc76d8e6a46aa4766e6e84b38719ef5e9c14d09c75ef8ce7f8b4'
          not in bykey['h:yy_01']['related_keys'],'YY_01 false association')
    check(bykey['h:bg87']['legacy_key']=='ota:pic.lpk:bg87.elg' and not bykey['h:bg87']['source_keys'],'BG87 thumbnail')
    check(bykey['h:cg_cin152a']['sha256']==bykey['h:cin152a']['sha256'] and
          bykey['h:cg_cin152a']['source_keys']!=bykey['h:cin152a']['source_keys'],'equal bytes across archives')
    editions=list(lines(L/'selected.jsonl'))
    check({x['key'] for x in editions}=={k for k in bykey if not k.startswith('g:')},'edition scope')
    for row in editions:
        x=bykey[row['key']]
        check(row['sha256']==x['sha256'] and row['path']==x['path'],row['key'])
        if row['selected_gate']=='all_ages':
            check(x['age_gate']=='all_ages' and any(
                x['selected_source_key'] in bykey[k]['source_keys'] and bykey[k]['age_gate']=='all_ages'
                for k in row['selected_gallery_keys']),row['key'])
    corrections=ota()
    unlinked=gaps()
    check(encode(corrections)==(HERE/'supplement.jsonl').read_bytes(),'OTA addendum')
    check(encode(unlinked)==(HERE/'gallery-gaps.jsonl').read_bytes(),'gallery gaps')
    check({x['id'] for x in corrections+unlinked if x['decision']=='ordinary'}==
          {'cg:aki61','cg:aki61a','cg:aki61b','cg:xx_62','cg:xx_63','cg:xx_64','cg:xx_67','cg:ota_yy_01'},
          'held or duplicate subject')
    evidence=[GALLERY,RATING,READBACK,PHYSICAL,ART,JOBS,TABLE,SCALES,PRIOR,F/'image-library/index.json',
              CHAPTERS,DECISIONS,DELTA,R/'05_章节总表.tsv',R/'美术统一/待复核_CG背景.tsv',
              *[krfile(s) for s in SOURCE]]
    files=sorted(p.relative_to(ROOT) for p in HERE.iterdir() if p.is_file()
                 and p.suffix in ('.jsonl','.json','.py') and p.name!='audit.json')
    return dict(version='WINGS-ART-01/links-r1',keys=len(bykey),gallery_visits=sum(len(x['visits']) for x in galleries),
                gallery_members=sum(len(x['source_keys']) for x in galleries),
                links=sum(len(x['related_keys']) for x in rows)//2,unlinked=sum(not x['related_keys'] for x in rows),
                physical_file_hashes=len({row['sha256'] for row in rows}),source_assets=len(uses),
                current_calls_by_source=by_source,current_scene_files=len(positions),r05_records_remapped=remaps,
                supplement=Counter(x['decision'] for x in corrections),gaps=Counter(x['decision'] for x in unlinked),
                input_sha256={p.as_posix():sha(p) for p in evidence},
                outputs={p.name:sha(p) for p in files})


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--write',action='store_true',help='write only the audit receipt')
    ap.add_argument('--rebuild-check',action='store_true',help='also verify output reproduction and input-byte digests')
    options=ap.parse_args()
    if options.rebuild_check:
        output(*build(),write=False)
        execute(False)
    result=audit()
    if options.write:
        save(L/'audit.json',(compact(result)+'\n').encode('utf-8'))
    check(result==read(L/'audit.json'),'stale audit receipt')
    print(compact({k:v for k,v in result.items() if k not in ('input_sha256','outputs')}))
    print(sha(L/'audit.json'))
