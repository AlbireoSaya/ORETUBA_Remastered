"""Bind each actor, eye, authored time and unscaled native viewport region."""
from __future__ import annotations
from plan import (V,EV,MASTER,CASE,TARGET,TICKS,TRIAL,FROZEN,EXPECTED,ORDER,PINS,RUNS,
    setup,read,records,sha,checked,dump,existing,signed,native,smooth,Counter)
from evidence import guard_result,BASE,ASSET,GUARD
from collections import defaultdict
import argparse,math

def capture():
    src=RUNS/TRIAL
    result=guard_result(src)
    actual=read(src/'actual.json');probe=read(src/'probe.json')
    assert actual['case']==CASE and actual['assets']==ASSET and actual['guard']==GUARD and actual['baseline']==BASE
    assert actual['helpers']['inspection/eventcritical/revisions/20/candidate.gd']==sha(TARGET/'candidate.gd')
    assert {k:v for k,v in actual['overlay']['overlay'].items() if k.startswith('motion/cg/')}=={'motion/cg/'+name:v for name,v in EXPECTED.items()}
    s=probe['details']['event']
    assert probe['window']==[1440,1080] and not probe['errors'] and s['ok'] and not s['failures']
    assert s['order']==ORDER and s['cards']==PINS[MASTER] and s['manifest']==sha(src/'event.jsonl')
    data=records(src/'event.jsonl')
    assert s['accepted']==[r['n'] for r in data]==read(TARGET/'selection.json')
    assert (s['begin'],s['range'],s['count'],s['shots'])==(1,242,163,609)
    assert len(list(src.glob('ev-*.png')))==len(probe['records'])==s['shots']
    return src,probe,s,data

def evidence(src):
    return {key:sha(src/key) for key in ('actual.json','probe.json','result.json','event.jsonl','godot.log')}

def snapshot(write=False):
    cards,plan,subjects,pairs=setup()
    src,doc,stage,data=capture()
    originals={r['n']:r['frames']['art']['rgb'] for r in signed(16)[3]}
    by_trial={20:(src,doc)}
    participants=existing()
    for version in (15,19):by_trial[version]=signed(version)[:2]
    for row in data:
        n=row['n'];meta=cards[n-1]
        assert all(meta[k]==row[k] for k in ('id','n','size','sha256'))
        assert row['art']==originals[n] and row['exit_rgb']==stage['blank'] and not row['failures']
        assert row['lid_reference']==(cards[pairs[n]-1]['id'] if n in pairs else '')
        assert [z['person'] for z in row['film']]==subjects.get(n,[])
        for take in row['film']:
            key=(n,take['person'])
            assert key not in participants and [t['tick'] for t in take['samples']]==list(TICKS)
            participants[key]=(20,take)
    assert len(participants)==len(plan)==221
    files={str(v):evidence(s) for v,(s,d) in by_trial.items()}
    label='critical20-'+files['20']['event.jsonl'][:12]+'-'+files['20']['probe.json'][:12]
    ready=[];counter=Counter();included=set();byte_size=0
    for line in plan:
        n,p,g=line['n'],line['person'],line['group']
        key=(n,p)
        version,take=participants[key]
        assert version==line['source'] and abs(line['onset']-take['onset'])<1.e-6
        expected=[*TICKS,18] if n==185 else list(TICKS)
        checkpoints={f['tick']:f for f in take['samples']}
        source,report=by_trial[version]
        samples=[]
        for index in expected:
            f=checkpoints[index]
            assert (f['n'],f['id'],f['person'],f['rect'])==(n,line['id'],p,line['rect'])
            age=(index-2)/60.
            closure=smooth(age/.126)*(1-smooth((age-.182)/(.42-.182)))
            assert abs(f['t']-line['onset']-age)<.000001 and abs(closure-f['closure'])<.0001
            name='ev-%03d-cycle%02d-p%d'%(n,index,p)
            assert name not in included and f['file']==name+'.png'
            canonical=report['records'][name]
            assert all(f[k]==val for k,val in canonical.items())
            native(source,report,canonical,name,tuple(line['rect'][2:]))
            samples.append({k:canonical[k] for k in ('tick','t','closure','file','png','rgb','full')})
            byte_size+=(source/f['file']).stat().st_size
            included.add(name)
        assert len({f['rgb'] for f in samples})>=2,(n,p)
        counter[g]+=1
        ready.append(dict(line,label=label,number=counter[g],seen=expected,samples=samples))
    assert len(included)==664 and sum(len(x['eyes']) for x in ready)==419
    directions={}
    def verify_or_create(path,data):
        if write:return checked(path,data)
        assert path.read_bytes()==data,path
        return sha(path)
    nav=verify_or_create(V/'guide.jsonl',dump(ready))
    for group in 'ABCD':
        sub=[x for x in ready if x['group']==group]
        directions[group]=dict(
          records=verify_or_create(V/(group+'.jsonl'),dump(sub)),
          pictures=len({r['n'] for r in sub}),actors=len(sub),eyes=sum(len(x['eyes']) for x in sub),
          frames=sum(len(x['seen']) for x in sub),watch=sum(x['original_grade']=='watch' for x in sub),
          new=sum(x['source']==20 for x in sub))
    index=dict(label=label,schema='event-gaze-critical/1',runs=files,
      audit=FROZEN,live=EXPECTED,order=ORDER,cards=PINS[MASTER],assets=ASSET,guard=GUARD,
      probe=sha(TARGET/'candidate.gd'),roster=sha(V/'roster.jsonl'),guide=nav,groups=directions,
      primary=list(TICKS),extra=[dict(n=185,person=0,tick=18)],persons=len(ready),eyes=419,distinct=176,
      primary_windows=663,new_windows=609,read_windows=664,checked_bytes=byte_size,
      helpers=pairs,elapsed_us=stage['elapsed_us'])
    print('stamp',verify_or_create(V/'manifest.json',dump([index])))
    print(label,files['20']['probe.json'],stage['elapsed_us'],byte_size)
    for k,info in directions.items():print(k,info)
    return ready,index

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    snapshot(p.parse_args().write)
