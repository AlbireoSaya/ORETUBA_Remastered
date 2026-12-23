"""Issue a read-only list of changed native samples and validate the assigned reviews."""
from __future__ import annotations
import argparse
import json
from collections import Counter
from evidence import H,U,sha,records,read,checked,dump,pack
from recheck import signed,sight,PREV
from roll import LABEL

SEEN=['high','old_shut','half','shut']
PAPER=['art','old_low','old_high','low','high','first','second','old_shut','half','shut']


def check_evidence(no,run=None):
    rows,_,_=pack()
    prior=sight(rows)
    base,_,_,raw,approved=signed(no,run)
    report=read(H/f'{base.name}.json')
    assert all(report[k]==v for k,v in approved.items())
    assert approved['accepted']==list(range(1,243))
    file=H/f'{base.name}.jsonl'
    assert sha(file)==report['review_sha256']
    observed=records(file)
    assert [r['n'] for r in observed]==list(range(1,243))
    assert sorted(report['changed'])==[r['n'] for r in observed if r['changed']]
    assert report['before']==PREV and report['peaks']==442
    label=base.name+'-'+report['manifest'][:12]+'-'+report['capture'][:12]
    return rows,prior,raw,report,observed,label


def generate(no,save=False,run=None):
    rows,prior,raw,proof,observed,label=check_evidence(no,run)
    data=[]
    for q,shot,result in zip(rows,raw,observed):
        n=q['n']
        if not result['changed']: continue
        assert n==result['n']==shot['n'] and q['id']==result['id']==shot['id']
        old=prior[n]
        note=old['note'].replace('话筒','蓝色纸卷') if n==214 else old['note']
        selection=PAPER if n==214 else SEEN
        if not q['eyes'] or result['full'] and n!=214:
            selection=['art','old_low','old_high','low','high']+[tag for tag in result['full'] if tag not in ('art','low','high')]
        data.append(dict(n=n,id=q['id'],group=q['batch'],label=label,original=old['verdict'],
                         seen=selection,eyes=[v['person'] for v in q['windows']],
                         windows=q['windows'],changed=result['changed'],whole=result['full'],
                         old_note=note,old_rect=old.get('rect'),outside=result['outside_eyes']))
    signature=dict(label=label,revision=no,scope=242,total=len(data),main=proof['files'],
                   captures=proof['capture'],evidence=proof['review_sha256'],manifest=proof['manifest'],
                   old=PREV,extra=proof['unexpected'],outside=proof['outside'],full=proof['full'],
                   groups={g:[r['n'] for r in data if r['group']==g] for g in PREV})
    if save:
        signature['directions']=checked(H/(label+'.jsonl'),dump(data))
        print('navigation',checked(H/(label+'.json'),dump([signature])))
    return data,signature


def reviews(data,group):
    expected={w['n']:w for w in data if w['group']==group}
    path=H.parent/'event_sight_r2'/(group+'.jsonl')
    result=records(path)
    assert [r['n'] for r in result]==list(expected),('missing / duplicate / out of order',group)
    for obs in result:
        q=expected[obs['n']]
        for k in ('n','id','label','eyes','seen'): assert obs[k]==q[k],(group,obs['n'],k)
        assert obs['verdict'] in ('ok','issue','watch','uncertain') and obs['note'].strip()
        if obs['verdict']!='ok':
            x,y,w,h=obs['rect']
            assert min(w,h)>0 and min(x,y)>=0 and x+w<=1440 and y+h<=1080
    return result,sha(path)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('revision',type=int)
    cli.add_argument('--label',default=None)
    cli.add_argument('--batch',choices=list(PREV))
    cli.add_argument('--write',action='store_true')
    cli.add_argument('--check',action='store_true')
    args=cli.parse_args()
    data,sig=generate(args.revision,args.write,args.label)
    print(sig['label'],sig['total'],'full',sig['full'],'unexpected',sig['extra'],'outside',sig['outside'])
    for batch,ns in sig['groups'].items():
        if args.batch and batch!=args.batch: continue
        print(batch,len(ns),','.join(map(str,ns)))
        if args.batch:
            for w in data:
                if w['group']==batch:
                    print(w['n'],w['id'],w['seen'],w['eyes'],w['original'],w['old_note'])
        if args.check:
            notes,checksum=reviews(data,batch)
            print(batch,checksum,dict(Counter(z['verdict'] for z in notes)))

