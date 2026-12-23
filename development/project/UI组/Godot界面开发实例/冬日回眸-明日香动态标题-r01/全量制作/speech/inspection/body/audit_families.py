"""Cross-check grouping against original alpha samples and renderer output."""
from collections import Counter,defaultdict
from itertools import combinations
import argparse
import json
from measure import HERE,P,T,sha,read,receipt,roster
from sight_plan import key

ARMS={'portrait:hiy_c14x':['hiy03b','前臂横放'],'portrait:hiy_c15x':['hiy03','手靠髋部'],
      'portrait:hiy_e14x':['hiy05b','前臂横放']}
SLOT='4fd365caeedfdeabddbb962622d7f2feb58ab4375499d3a1a6a8e7b52fe36edc'


def silhouette(rows):
    f=T/'speech/inspection/body/samepose01.json'
    assert sha(f)=='f04406d92f3abd94a4cad87a57a883cc63ae37fb238dc68a4978bf8aad64c7c6'
    src=read(f)
    possible=defaultdict(list)
    for k,r in rows.items():possible[key(r)].append(k)
    all_pairs={tuple(sorted(p))for ids in possible.values()for p in combinations(ids,2)}
    assert len(all_pairs)==5424==len(src['pairs'])
    edges=defaultdict(set)
    counts=Counter()
    switches=set()
    for a,b,n,col,fraction,shape,above,where in src['pairs']:
        a,b='portrait:'+a,'portrait:'+b
        pair=tuple(sorted((a,b)))
        all_pairs.remove(pair)
        assert n>0 and abs(col/n-fraction)<1e-6
        if shape<=10:continue
        group=key(rows[a])
        edges[group].add(pair)
        who=rows[a]['actor_id']
        assert who in ('kur','hiy')
        counts[(who,rows[a]['camera'])]+=1
        if who=='kur' or rows[a]['camera']=='特写':
            switches.add(pair)
    assert not all_pairs and len(edges)==11 and len(switches)==91
    assert counts=={('kur','标准'):75,('hiy','标准'):93,('hiy','特写'):16}
    summary=[]
    for group,marked in edges.items():
        whole=set(possible[group])
        first=min(whole)
        second={y if x==first else x for x,y in marked if first in (x,y)}
        other=whole-second
        assert {(min(x,y),max(x,y))for x in other for y in second}==marked
        summary.append(dict(group=group,one=sorted(other),two=sorted(second),edges=len(marked),
                            action='cut' if marked<=switches else 'expression'))
    return switches,summary


def retiring(path,report):
    info=report['details']['retire']
    assert info['ok'] and not info['errors'] and info['released']==3 and info['cross']==11
    samples=info['checks']
    assert len(samples)==124 and len(info['references'])==34
    totals=Counter()
    for label,k,rgb,ends,pending,mix,tips in samples:
        special=label in ('chain','chain restored')
        assert ends==info['references'][k][1]
        if special:assert 0<mix<1 and not pending
        else:assert rgb==info['references'][k][0]
        if k.endswith('-orig'):assert not tips
        assert pending==label.startswith(('step1>','paused F2>','step8>','supersede'))
        totals[label.split('>')[0]]+=1
    return dict(tags=totals,count=len(samples),released=info['released'])


def pictures(path,report,expected):
    data=report['details']['cohort']
    assert data['ok'] and not data['errors'] and len(data['pairs'])==len(data['refs'])==24
    for k,rec in data['refs'].items():
        assert rec['png']==sha(path/('body-'+k+'-3700.png'))
    checks=set()
    for name,i,id,pending,mix,rec in data['observed']:
        a,b=name.split('>')
        assert (name,i)not in checks
        checks.add((name,i))
        should=tuple(sorted(('portrait:'+a,'portrait:'+b))) in expected
        assert data['pairs'][name]==should and pending==(should and i==0)
        key=a if pending else b
        assert id=='portrait:'+key and rec['bottom']==data['refs'][key]['bottom']
        if should or i==2:
            assert mix==1 and rec['rgb']==data['refs'][key]['rgb']
        elif i==0:
            assert abs(mix-0.5)<1e-6
        if 'png'in rec:assert rec['png']==sha(path/('body-'+a+'-mid-3700.png'))
    assert checks=={(k,i) for k in data['pairs'] for i in range(3)}
    return dict(pairs=data['pairs'],directed=len(data['pairs']),checks=len(checks),cuts=sum(data['pairs'].values()))


def run(last):
    rows,profiles,manifest=roster()
    changed,description=silhouette(rows)
    results={}
    for label in ['retire01',last]:
        path,probe=receipt(label,'cohort',manifest)
        receipt(label,'retire',manifest)
        result=dict(probe=sha(path/'probe.json'),visual=pictures(path,probe,changed if label==last else set()),
                    retire=retiring(path,probe))
        results[label]=result
        if label!=last:continue
        receipt(label,'families',manifest)
        assert read(path/'result.json')['after']['motion/actors/slot.gd']==SLOT
        assert result['visual']['cuts']==14
        f=probe['details']['families']
        assert f['ok'] and not f['errors'] and len(f['events'])==24 and f['count']==5424 and f['names']==ARMS
        assert {tuple(sorted(pair))for pair in f['removed']}==changed and len(f['removed'])==len(changed)
        assert set(f['saved'])=={f'arm-{k[9:]}-{ms}.png' for k in ARMS for ms in (850,3700)}
        for name,h in f['saved'].items():
            assert sha(path/name)==h
            if name.endswith('-3700.png'):
                assert h==sha(path/name.replace('arm-','body-'))
        result.update(saved=f['saved'],events=f['events'],arm_names=f['names'])
    return dict(slot=SLOT,nominal_pairs=5424,classifier_changed=len(changed),cohorts=description,receipts=results)


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('label')
    print(json.dumps(run(p.parse_args().label),ensure_ascii=False))
