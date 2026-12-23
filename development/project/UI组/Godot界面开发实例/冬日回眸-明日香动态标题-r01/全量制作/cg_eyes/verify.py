"""Read-only verification of handoff, exclusion rules, and optional CG importer."""
from __future__ import annotations
from collections import Counter
from pathlib import Path
from unittest.mock import patch
import argparse
import json
import math

import eligible
from eligible import HERE, P, rows, check, digest, lines, hashes


def read_table(folder,name):
    seq=lines((folder/name).read_bytes())
    by_id={r['id']:r for r in seq}
    check(len(seq)==len(by_id),name+' duplicate')
    return by_id


def blocked():
    """Only mutate in-memory text fixtures, never a live decision or picture."""
    raw=Path.read_bytes
    a,b,c,d=(P/f for f in eligible.SOURCES)
    key='cg:hiy13'
    def reject(path,replacement):
        with patch.object(Path,'read_bytes',lambda p: replacement if p==path else raw(p)):
            try:
                eligible.scope()
            except ValueError:
                return
        raise ValueError('did not reject changed '+str(path))
    def data(obj):
        return json.dumps(obj).encode('utf-8')
    records=lines(raw(a))
    selected=next(r for r in records if r['id']==key)
    selected['eligible']=False
    reject(a,b'\n'.join(map(data,records)))
    reject(b,raw(b)+b'\n'+data(dict(id=key,decision='hold')))
    reject(c,data([k for k in json.loads(raw(c)) if k!=key]))
    index=json.loads(raw(d))
    index['items'][key]['sha256']='0'*64
    reject(d,data(index))
    index['items'].pop(key)
    reject(d,data(index))


def bridge(key,e,v,row,card):
    check(v['weight']==e['weight'] and v['angle']==e['angle'] and v['iris']==e['iris'],key)
    check(len(v['knots'])==len(v['line'])==17 and v['factor']==1,key)
    check(v['lo']==e['line'][0][0] and v['hi']==e['line'][-1][0],key)
    for x,y,src in zip(v['knots'],v['line'],e['line'],strict=True):
        check([x]+y==src,(key,'point'))
    rect=card['rect']
    for i in (0,1):
        metric=row['size'][i]/rect[i+2]
        check(abs(metric-v['metric'][i])<1e-6,key)
        check(abs((v['origin'][i]-rect[i])*metric-e['origin'][i])<1e-5,key)
    check(len(v['fringe'])<=5 and all(0<=color<=1 for color in v['skin']),key)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--integrated',action='store_true',help='also compare current cg/index and coverage')
    args=parser.parse_args()
    blocked()
    eyes=read_table(HERE,'eyes.jsonl')
    audit=read_table(HERE,'alignment.jsonl')
    coverage=read_table(HERE,'coverage.jsonl')
    ids={r['id'] for r,c in rows.values()}
    check(set(eyes)==set(audit)==set(coverage)==ids,'coverage mismatch')
    if args.integrated:
        report=read_table(P/'cg','coverage.jsonl')
    seen={}
    count=Counter()
    for k,(r,c) in rows.items():
        key=r['id']
        item=eyes[key]
        record=coverage[key]
        marks=item['eyes']
        check(item['sha256']==record['sha256']==r['sha256']==c['sha256'],key)
        check(seen.setdefault(r['sha256'],marks)==marks,key)
        check(len(marks)==len(audit[key]['alignments'])==record['eyes']<=8,key)
        check(marks or record['reason'],key)
        check(len(c['people'])==len(record['actors']),key)
        by_actor=Counter(e['actor'] for e in marks)
        check(all(0<=i<len(c['people']) and 1<=n<=2 for i,n in by_actor.items()),key)
        if args.integrated:
            check(report[key]['sha256']==r['sha256'] and report[key]['eyes']==len(marks),key)
            check(report[key]['eye_note']==record['reason'],(key,'note'))
        for i,p in enumerate(c['people']):
            note=record['actors'][i]
            check(note['actor']==i and note['eyes']==by_actor[i],key)
            check(bool(note['reason'])==(by_actor[i]<2),key)
            if args.integrated:
                src=[e for e in marks if e['actor']==i]
                check(len(p['eyes'])==len(src)==report[key]['eyes_by_actor'][i],(key,i))
                for e,v in zip(src,p['eyes'],strict=True):
                    bridge(key,e,v,r,c)
                    count['fringes']+=len(v['fringe'])
        count['marked']+=int(bool(marks))
        count['blinking']+=len(by_actor)
        count['multi']+=int(len(by_actor)>=2)
        count['eyes']+=len(marks)
    for k in ('hiy13b','hiy13c','ai_61a','asu10a','ai_33b','mis75a','ore06a','hiy71a'):
        check(not eyes['cg:'+k]['eyes'],k+' should keep expression')
    for k in ('hiy13','hiy13a','ai_61','asu10','ai_33','mis75','ore06b','hiy71'):
        check(len(eyes['cg:'+k]['eyes'])>=2,k+' missing open eyes')
    check([e['actor'] for e in eyes['cg:mis72']['eyes']]==[0,1],'mis72')
    check([e['actor'] for e in eyes['cg:mis72a']['eyes']]==[1],'mis72a')
    check(len(eyes['cg:cg_asu05']['eyes'])==8,'ensemble')
    print('5 fail-closed metadata fixtures, 8 retained + 8 open, profile pair, eight-eye ensemble')
    print('pictures',len(ids),'unique',len(seen),dict(count))
    if args.integrated:
        print('index',hashes[eligible.SOURCES[-1]])
        print('coverage',digest((P/'cg/coverage.jsonl').read_bytes()))


if __name__=='__main__':
    main()

