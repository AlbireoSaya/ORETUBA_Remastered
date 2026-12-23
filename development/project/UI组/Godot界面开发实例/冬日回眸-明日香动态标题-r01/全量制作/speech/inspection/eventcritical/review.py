"""Read-only per-actor review checks. No source or image mutation."""
from collections import Counter
import argparse,hashlib
from plan import V,H,records,read,sha,FROZEN
EXPECTED='0207a2ee0a665932dc0f7b5baab30c93a6e938f14f527f85e2bbe77e4d664628'
SIGHT=H.parent/'event_sight_critical'
FIELDS=('label','n','id','person','eyes','seen')

def load(group):
    assert sha(V/'manifest.json')==EXPECTED
    manifest=read(V/'manifest.json')
    assert manifest['audit']==FROZEN and group in manifest['groups']
    path=V/(group+'.jsonl')
    assert sha(path)==manifest['groups'][group]['records']
    roster=records(path)
    assert len(roster)==manifest['groups'][group]['actors']
    return roster,manifest

def verify(group,partial=False):
    guide,manifest=load(group)
    path=SIGHT/(group+'.jsonl')
    notes=records(path)
    assert len(notes)<=len(guide) and (partial or len(notes)==len(guide)),(group,len(notes),len(guide))
    for pos,entry in enumerate(notes):
        expected=guide[pos]
        key=(group,pos+1,expected['n'],expected['person'])
        for f in FIELDS:assert entry[f]==expected[f],(*key,f,entry[f])
        assert entry['verdict'] in ('ok','watch','issue','uncertain') and entry['note'].strip(),key
        if entry['verdict']!='ok':
            x,y,w,h=entry['rect']
            assert all(isinstance(n,int) for n in (x,y,w,h)) and 0<=x<x+w<=1440 and 0<=y<y+h<=1080,key
            l,t,u,v=expected['rect']
            assert max(l,x)<min(l+u,x+w) and max(t,y)<min(t+v,y+h),(*key,'coordinates in viewport',expected['rect'])
    facts=dict(actors=len(notes),eyes=sum(len(z['eyes']) for z in notes),frames=sum(len(z['seen']) for z in notes),
               verdicts=dict(Counter(z['verdict'] for z in notes)),digest=sha(path))
    return notes,facts

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--batch',choices=list('ABCD'))
    cli.add_argument('--check',action='store_true')
    cli.add_argument('--partial',action='store_true')
    cli.add_argument('--list',action='store_true')
    args=cli.parse_args()
    for k in ([args.batch] if args.batch else 'ABCD'):
        roster,m=load(k)
        print(m['label'],k,m['groups'][k])
        if args.list:
            for q in roster:print(q['number'],q['n'],q['id'],q['person'],q['eyes'],q['seen'],q['rect'],q['source'])
        if args.check or args.partial:print(verify(k,args.partial)[1])
