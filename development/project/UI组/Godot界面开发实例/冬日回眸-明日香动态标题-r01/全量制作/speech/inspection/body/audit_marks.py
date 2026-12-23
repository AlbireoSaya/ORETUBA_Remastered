"""Join the five symbol inspection ledgers with the actual nominated source pairs."""
import argparse,json
from collections import Counter
from measure import T, read, lines, sha, roster
from sight_plan import key

DIR=T/'speech/inspection'
MARKS='cd034a50a89a8f0fc097c5270042289744e00b8b58ecfd29e8f1458d3a402819'
RANGES=[(1,27),(28,54),(55,80),(81,106),(107,132)]


def verify(partial=False):
    rows,profiles,saved=roster()
    file=DIR/'body/mark-pairs.json'
    assert sha(file)==MARKS
    data=read(file)
    assert data['count']==len(data['groups'])==132
    all_zones=0
    for n,group in enumerate(data['groups'],1):
        assert group['n']==n and group['zones']
        all_zones+=len(group['zones'])
        for z in group['zones']:
            for item in z['ids']:
                assert list(key(rows['portrait:'+item]))==group['group']
    notes={}
    ledger={}
    seen=Counter()
    types=Counter()
    for index,(start,end) in enumerate(RANGES,1):
        f=DIR/'mark_sight'/f'{index:02d}.jsonl'
        if partial and not f.exists(): continue
        data_rows=list(lines(f))
        if partial and len({q['n'] for q in data_rows})!=end-start+1: continue
        assert {q['n'] for q in data_rows}==set(range(start,end+1)),index
        ledger[f.stem]=sha(f)
        for old in data_rows:
            n=old['n']
            assert start<=n<=end and type(n)==int,n
            item=data['groups'][n-1]
            regions=item['zones']
            zones=old['zones']
            assert isinstance(zones,list) and zones and len(zones)==len(set(zones)),old
            assert all(type(z)==int and 1<=z<=len(regions)for z in zones),old
            assert old['kind'] in ('framing','mark','minor','body','unclear'),old
            assert old['note'].strip()
            types[old['kind']]+=1
            seen['zones']+=len(zones)
            unique=notes.setdefault(n,{'n':n,'classes':[],'checked':[],'left':list(range(1,len(regions)+1))})
            if 1 in zones:seen['first']+=1
            checks=[{**regions[i-1],'zone':i}for i in zones]
            assert set(zones)<=set(unique['left']),(n,zones)
            unique['left']=[i for i in unique['left'] if i not in zones]
            unique['classes'].append(old)
            unique['checked']+=checks
    for n,note in notes.items():
        seen['some_regions' if note['left'] else 'all_regions']+=1
    if not partial:
        assert sorted(notes)==list(range(1,133))
    return dict(pairs=MARKS,files=ledger,groups=len(notes),screened_regions=all_zones,
                observed=seen,counts=types,entries=[notes[n]for n in sorted(notes)])


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--partial',action='store_true')
    print(json.dumps(verify(p.parse_args().partial),ensure_ascii=False))
