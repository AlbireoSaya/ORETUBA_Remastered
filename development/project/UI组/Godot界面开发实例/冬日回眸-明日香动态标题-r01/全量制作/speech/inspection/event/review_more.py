"""Connect the signed full comparison to only the retakes that actually changed."""
from __future__ import annotations
import argparse
from collections import Counter
from review_plan import PREV,generate,reviews
from recheck import H,U,signed,sha,read,records,dump,checked

def previous():
    rows=records(U/'events-r09.jsonl')
    meta=read(U/'events-r09.json')
    assert len(rows)==242 and sha(U/'events-r09.jsonl')=='bc6cb9e7c8e6dfa9d73d49520ed91ce9b5738c3f4e59b3d4eaf6550ade4c1204'
    assert sha(U/'events-r09.json')=='4870b8c46c20aeb7c1a2d951d59933cddb41b671c4bc4781b79f21549d9a3419'
    nav,_=generate(9)
    for group in PREV:
        notes,digest=reviews(nav,group)
        assert digest==meta['current_sight'][group]
        for row in notes:
            observed=rows[row['n']-1]['current']['observation']
            assert all(row[k]==v for k,v in observed.items() if k!='group')
    return rows

def prepare(version,write=False,base=9):
    rows=previous()
    path,_,_,shots,facts=signed(version)
    signed_data=read(H/(path.name+'.json'))
    assert all(signed_data[k]==v for k,v in facts.items())
    assert sha(H/(path.name+'.jsonl'))==signed_data['review_sha256']
    artifact=H/f'compare-{base:02d}-{version:02d}.json'
    compare=read(artifact)
    assert compare['manifests'][1]==facts['manifest'] and compare['time_or_outside_changed']==0
    assert sha(artifact.with_suffix('.jsonl'))==compare['rows']
    changed=set(compare['eyes'])|set(compare['peaks'])
    if base==9: assert {r['n'] for r in rows if r['current']['adjudication']=='issue'}<=changed
    title=path.name+'-'+facts['manifest'][:12]+'-'+facts['capture'][:12]
    source=read(U/'revisions'/f'{version:02d}'/'corrections.json')
    details=[]
    for shot in shots:
        n=shot['n']
        if n not in changed: continue
        old=rows[n-1]
        assert old['id']==shot['id'] and old['asset_sha256']==shot['sha256']
        obs=old['current']['observation']
        q=dict(n=n,id=old['id'],label=title,group=obs['group'],
               seen=['high',f'r{base:02d}_half',f'r{base:02d}_shut','half','shut'],eyes=obs['eyes'],
               grade=obs['verdict'],note=obs['note'],rect=obs.get('rect'),windows=old['windows'],
               targets=[[i,j] for k,i,j in source['target_eyes'] if k==n])
        assert all(i in q['eyes'] for i,j in q['targets'])
        details.append(q)
    assert {q['n'] for q in details}==changed
    plan=dict(label=title,version=version,base=base,count=len(details),
              proof=sha(artifact),manifest=facts['manifest'],capture=facts['capture'],
              groups={k:[o['n'] for o in details if o['group']==k] for k in PREV})
    if write:
        plan['directions']=checked(H/f'{title}-review.jsonl',dump(details))
        plan['batches']={k:checked(H/f'{title}-{k}.jsonl',dump([r for r in details if r['group']==k])) for k in PREV}
        print('guide',checked(H/f'{title}-review.json',dump([plan])))
        print(plan['batches'])
    else:
        saved=read(H/f'{title}-review.json')
        assert all(saved[k]==v for k,v in plan.items())
        assert saved['directions']==sha(H/f'{title}-review.jsonl') and records(H/f'{title}-review.jsonl')==details
        for k in PREV:
            group_file=H/f'{title}-{k}.jsonl'
            assert saved['batches'][k]==sha(group_file) and records(group_file)==[r for r in details if r['group']==k]
    return details,plan

def review(group,generation,data):
    path=H.parent/f'event_sight_r{generation}'/f'{group}.jsonl'
    expected=[r for r in data if r['group']==group]
    observations=records(path)
    assert len(observations)==len(expected)
    for statement,ref in zip(observations,expected,strict=True):
        for key in ('label','n','id','seen','eyes'):assert statement[key]==ref[key],(group,statement['n'],key)
        assert statement['note'].strip() and statement['verdict'] in ('issue','watch','ok','uncertain')
        if statement['verdict']!='ok':
            x,y,w,h=statement['rect']
            assert 0<=x<x+w<=1440 and 0<=y<y+h<=1080
    return observations,sha(path)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('version',type=int)
    ap.add_argument('--base',type=int,default=9)
    ap.add_argument('--iteration',type=int,default=3)
    ap.add_argument('--write',action='store_true')
    ap.add_argument('--batch',choices=list(PREV))
    ap.add_argument('--check',action='store_true')
    opt=ap.parse_args()
    data,meta=prepare(opt.version,opt.write,opt.base)
    print(meta['label'],meta['count'])
    for group,nums in meta['groups'].items():
        if opt.batch and group!=opt.batch: continue
        print(group,len(nums),','.join(map(str,nums)))
        if opt.batch:
            for r in data:
                if r['group']==group:print(r['n'],r['id'],r['eyes'],r['targets'],r['grade'],r['note'])
        if opt.check and nums:
            results,digest=review(group,opt.iteration,data)
            print(group,digest,dict(Counter(r['verdict'] for r in results)))

