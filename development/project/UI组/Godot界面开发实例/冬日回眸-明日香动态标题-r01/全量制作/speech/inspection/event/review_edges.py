"""Publish the exact final spot check, preserving each item's last reviewed source."""
from __future__ import annotations
import argparse
from watch import classify
from review_more import H,PREV,previous,prepare,review,sha,records,checked,dump,read
from recheck import signed
from collections import Counter

def issue(version=14,write=False):
    old=previous()
    guide,_=prepare(11)
    observations={q['n']:q for key in PREV for q in review(key,3,guide)[0]}
    assert len(observations)==38
    archive=read(H/f'eventtrial{version:02d}.json')
    folder,receipt,block,items,signature=signed(version)
    assert all(archive[k]==v for k,v in signature.items())
    assert sha(H/f'eventtrial{version:02d}.jsonl')==archive['review_sha256']
    title=folder.name+'-'+signature['manifest'][:12]+'-'+signature['capture'][:12]
    evidence={}
    chosen={}
    for base in (9,11):
        report=H/f'compare-{base:02d}-{version:02d}.json'
        sample=read(report)
        assert sha(report.with_suffix('.jsonl'))==sample['rows']
        assert sample['manifests'][1]==signature['manifest']
        chosen[base]=set(sample['eyes'])|set(sample['peaks'])
        evidence[base]=sha(report)
    flow=[]
    for card in items:
        n=card['n']
        previous_id=11 if n in observations else 9
        if n not in chosen[previous_id]: continue
        raw=old[n-1]
        base=raw['current']['observation']
        ref=observations.get(n,base)
        assert raw['n']==n and raw['id']==card['id']
        seen=['high',f'r{previous_id:02d}_half',f'r{previous_id:02d}_shut','half','shut']
        flow.append(dict(n=n,id=raw['id'],group=base['group'],label=title,base=previous_id,
                         seen=seen,eyes=ref['eyes'],windows=raw['windows'],
                         grade=ref['verdict'],note=ref['note'],rect=ref.get('rect')))
    assert all(o['n'] in {q['n'] for q in flow} for o in observations.values() if o['verdict']=='issue')
    facts=dict(version=version,label=title,count=len(flow),comparison={str(k):v for k,v in evidence.items()},
               groups={k:[q['n'] for q in flow if q['group']==k] for k in PREV},
               runtime=archive['files'],manifest=archive['manifest'],capture=archive['capture'])
    path=H/f'{title}-last.json'
    if write:
        facts['direction']=checked(path.with_suffix('.jsonl'),dump(flow))
        facts['batches']={k:checked(H/f'{title}-{k}.jsonl',dump([r for r in flow if r['group']==k])) for k in PREV if facts['groups'][k]}
        print('guide',checked(path,dump([facts])),facts['batches'])
    else:
        saved=read(path)
        assert all(saved[k]==v for k,v in facts.items())
        assert sha(path.with_suffix('.jsonl'))==saved['direction'] and records(path.with_suffix('.jsonl'))==flow
        for k in saved['batches']:
            group_file=H/f'{title}-{k}.jsonl'
            assert saved['batches'][k]==sha(group_file) and records(group_file)==[r for r in flow if r['group']==k]
    return flow,facts

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--version',type=int,default=14)
    ap.add_argument('--write',action='store_true')
    ap.add_argument('--check',action='store_true')
    ap.add_argument('--batch',choices=list(PREV))
    args=ap.parse_args()
    flow,facts=issue(args.version,args.write)
    print(facts['label'],facts['count'])
    for group,nums in facts['groups'].items():
        if not nums or args.batch and group!=args.batch:continue
        print(group,len(nums),','.join(map(str,nums)))
        if args.batch:
            for q in flow:
                if q['group']==group:print(q['n'],q['id'],q['seen'],q['eyes'],q['note'])
        if args.check:
            notes,digest=review(group,4,flow)
            print(group,digest,dict(Counter(r['verdict'] for r in notes)))

