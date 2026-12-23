"""Rebuild independent directed coverage from the signed catalog and live receipts."""
from collections import Counter, defaultdict
from itertools import permutations
import argparse
import json
import re
from measure import HERE, lines, read, receipt, roster, sha

HASH = re.compile('[a-f0-9]{64}')


def groups_of(rows):
    groups={}
    people=defaultdict(dict)
    for k,r in rows.items():
        key=(r['actor_id'],r['outfit'],r['camera'])
        poses=groups.setdefault(key,{})
        variants=poses.setdefault(r['pose_id'],[])
        if k=='portrait:'+r['pose_id']: variants.insert(0,k)
        else: variants.append(k)
        people[key[0]][key]=k
    assert len(groups)==120 and len(people)==35
    full={k:([v[0] for v in p.values()], False) if len(p)>1 else (next(iter(p.values())), None) for k,p in groups.items()}
    for actor,choices in people.items():
        if len(choices)>1:
            ids=list(choices.values())
            full[actor]=([ids[0],ids[-1]], True)
    return full


def validate(label, plan, saved):
    path,probe=receipt(label,'changes',saved)
    data=probe['details']['changes']
    assert probe['window']==[1440,1080] and data['ok'] and not data['error_count'] and not data['failures']
    actual=path/'body-switch.jsonl'
    assert sha(actual)==data['sha256']
    by_group=defaultdict(list)
    for item in lines(actual):
        k=item['group']
        key=tuple(json.loads(k)) if k.startswith('[') else k
        by_group[key].append(item)
    counts=Counter()
    actors=Counter()
    for key,recs in by_group.items():
        ids,cross=plan[key]
        if cross: counts['cross']+=1
        else:
            counts['groups']+=1
            actors[key[0]]+=1
        source=ids[0]
        if cross is None:
            assert len(recs)==1
            item=recs[0]
            assert item['repeat']==source and HASH.fullmatch(item['pure0']) and item['pure0']==item['first0']
            counts['rgb']+=1
            if len(ids)==1:
                assert 'face' not in item
                counts['single']+=1
            else:
                assert item['face']==ids[1] and abs(item['mid']-.5)<1e-6
                assert HASH.fullmatch(item['pure14']) and item['end']==item['pure14']
                counts['expressions']+=1
                counts['rgb']+=1
            continue
        if not cross: counts['multi']+=1
        pure=recs[0]['pure']
        assert set(ids)==pure.keys() and recs[0]['cross'] is cross
        for stamps in pure.values():
            assert len(stamps)==len(set(stamps))==3 and all(HASH.fullmatch(s) for s in stamps)
        assert recs[1]['cancel']==source and recs[1]['frame8']==pure[source][1]
        counts['cancel']+=1
        counts['rgb']+=1
        edges=set(permutations(ids,2))
        for n,item in enumerate(recs[2:]):
            x,y=item['old'],item['new']
            assert x==source and (x,y) in edges and item['cross'] is cross
            edges.remove((x,y))
            assert item['ids']==[x]*8+[y] and item['rgb']==pure[x][:2]+[pure[y][2]]
            counts['steps']+=9
            counts['rgb']+=3
            counts['outside' if cross else 'directed']+=1
            if not n and len(ids)>2:
                assert item['superseded'] in set(ids)-{x,y}
                counts['supersede']+=1
            else: assert item['superseded']==''
            source=y
        assert not edges and source==ids[0]
    assert dict(actors)==data['actors']
    for k in ('groups','multi','expressions','single','cross','cancel','supersede','steps','rgb','directed','outside'):
        assert counts[k]==data[k], (label,k,counts[k],data[k])
    return set(by_group),counts,actors,dict(sha256=data['sha256'],ms=data['elapsed_ms'],totals=counts)


def run(labels, sample=False, peaks=None):
    rows,profiles,saved=roster()
    plan=groups_of(rows)
    selected=set()
    counts=Counter()
    actors=Counter()
    receipts={}
    for label in labels:
        groups,qty,people,proof=validate(label,plan,saved)
        assert not groups & selected
        selected.update(groups)
        counts.update(qty)
        actors.update(people)
        receipts[label]=proof
    if not sample:
        assert selected==plan.keys() and len(actors)==35
    result=dict(groups=len(selected),by_actor=actors,totals=counts,runs=receipts,probe=sha(HERE/'changes.gd'))
    if peaks:
        folder,probe=receipt(peaks,'peaks',saved)
        data=probe['details']['peaks']
        assert data['ok'] and not data['errors'] and probe['window']==[1440,1080]
        codes='lr201e asu05n asu_a06x asu_g13x hiy_e05l kaz01b kaz01h extra_kaz_001 nar04a sak01c sak02c kin01a'.split()
        files={f'body-{k}-{t}.png' for k in codes for t in (850,3700)}|{'body-asu02j-925.png','body-asu02c-925.png'}
        assert data['saved'].keys()==files and all(sha(folder/k)==data['saved'][k] for k in files)
        result['peaks']={'label':peaks,'count':len(files),'probe':sha(HERE/'peaks.gd'),'receipt':sha(folder/'probe.json')}
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('labels',nargs='+')
    p.add_argument('--sample',action='store_true')
    p.add_argument('--peaks')
    opt=p.parse_args()
    if not __debug__: raise ValueError('Assertions required')
    print(json.dumps(run(opt.labels,opt.sample,opt.peaks),ensure_ascii=False,sort_keys=True))
