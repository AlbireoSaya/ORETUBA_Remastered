"""Issue-specific evidence after the independent close-up review. Read only."""
from pathlib import Path
import hashlib
import json
import numpy as np
from PIL import Image
from build import DST, PIN, ID, HERE
from artwork import CANDIDATE
from lip import source
from measure import ROOT, sha, read

FINAL='8e4ce490c1826a1590b262e7b629509467d23ded9712f22a6ece742ac31f8ee9'
SHADER='2be3041b6c8a5bf43cc955335c827a7d0376dc4172e9ed17afb25f6445a2d678'
SCRIPT='41c216b293cf963d813f4159cbfc8723f7e9db3ca3bab5bf09300cbc2395ab21'
PINS={'truepairs01':PIN,'truepairs02':CANDIDATE,'truepairs03':FINAL}
PHASES={'000':0,'114':114,'115':115,'back':115,'again':115,'116':116,'149':149,'150':150,'230':230}
ART='7aaacc29cd78de7762352e1021127c184b9445260b51e2a6c9fc8ab0f73b1855'


def run_record(label,expected):
    p=ROOT/label
    res,job,stamp,probe=[read(p/q)for q in ['result.json','actual.json','launch.json','probe.json']]
    t=res['terminal']
    assert res['source_unchanged'] and t['returncode']==0 and t['cleanup_ok'] and not t['timed_out']
    assert t['desktop_mode']=='private' and t['desktop_closed'] and not probe['errors'] and not res['errors']
    files=res['after']
    assert files==stamp['before'] and files['motion/actors/slot.gd']==expected
    assert files['motion/actors/display.gdshader']==SHADER
    assert job['helpers']['inspection/body-02/truepairs.gd']==SCRIPT==sha(HERE/'truepairs.gd')
    result=probe['details']['truepairs']
    assert result['ok'] and not result['errors'] and not result['failures']
    assert len(result['saved'])==100 and len(result['states'])==280 and len(result['pure'])==17
    for k,v in result['saved'].items():
        assert Path(k).name==k and sha(p/k)==v
    return files,result


def smooth(ms):
    s=ms/230
    return s*s*(3-2*s)


def timing(result,records):
    q=result['scope']
    new=result['new']
    assert q['nominal']==5424 and q['rejected']==75
    assert sorted([sorted(pair)for pair in q['removed']])==records['old_cuts']
    best={name for name,p in records['samples'].items()if p['expression']}
    assert len(best)==5
    observed={a+'-'+b:flag for a,b,flag in q['new_pairs']}
    assert observed.keys()==records['samples'].keys()
    assert {k for k,v in observed.items()if v}==(best if new else set())
    series={(case,tag):(key,target,wait,mix,h) for case,tag,key,target,wait,mix,h in result['states']}
    assert len(series)==280
    for case,approved in observed.items():
        x,y=case.split('-')
        for tag,person in [('a',x),('b',y)]:
            assert series[case,tag]==(ID+person,ID+person,0,1,result['pure'][person])
        for sign,a,b in [('f',x,y),('r',y,x)]:
            for phase,ms in PHASES.items():
                shown,target,wait,mix,digest=series[case,sign+phase]
                if approved:
                    assert shown==target==ID+(a if phase=='back' else b)
                    assert wait==0 and abs(mix-smooth(ms))<1e-6
                    if phase=='again':assert digest==series[case,sign+'115'][-1]
                    if ms==230:assert digest==result['pure'][b]
                else:
                    person=a if ms<150 else b
                    pending=0 if phase=='back' else max(0,150-ms)/1000
                    assert shown==ID+person and target==ID+(a if phase=='back' else b)
                    assert abs(wait-pending)<1e-6 and mix==1 and digest==result['pure'][person]
    return series


def pixels(label,result,records):
    def load(case,tag):
        name=f'pair-{case}-{tag}.png'
        assert name in result['saved']
        with Image.open(ROOT/label/name) as im:
            assert im.size==(472,400)
            return np.asarray(im).astype('i2')[:,:,:3]
    def diff(a,b):
        return np.max(np.abs(a-b),axis=2)
    shots={}
    for case,facts in records['samples'].items():
        if not facts['expression']: continue
        a,b=load(case,'a'),load(case,'b')
        spread=diff(a,b)
        strong=spread>=48
        detail={'strong':int(strong.sum())}
        for sign,prev,after in [('f',a,b),('r',b,a)]:
            frames={k:load(case,sign+k) for k in PHASES}
            wrong,ghost={},{}
            for phase,ms in PHASES.items():
                desired=prev if ms<115 else after
                if not result['new']:desired=prev if ms<150 else after
                da,db=diff(frames[phase],prev),diff(frames[phase],after)
                current=da if desired is prev else db
                other=db if desired is prev else da
                wrong[phase]=int((strong&(current>other)).sum())
                ghost[phase]=int((strong&(np.minimum(da,db)*5>=spread)).sum())
                if phase=='230' or not result['new']:assert not current.any()
            assert max(wrong.values())==max(ghost.values())==0, (case,wrong,ghost)
            assert np.array_equal(frames['again'],frames['115'])
            change=diff(frames['back'],frames['115'])
            detail[sign]=dict(wrong=wrong,ghost=ghost,
                peak=int(change.max()),above9=int((change>=10).sum()),
                lip_peak=int(change[284:326,204:304].max()),
                max_mean=round(float(change.mean()),8))
        shots[case]=detail
    return dict(strong=sum(r['strong']for r in shots.values()),samples=shots,
                max_back=max(r[d]['peak']for r in shots.values()for d in ('f','r')),
                lip_back=max(r[d]['lip_peak']for r in shots.values()for d in ('f','r')))


def audit():
    assert sha(DST/'artwork.json')==ART
    facts=read(DST/'artwork.json')
    assert sha(DST/'lip/slot.gd')==FINAL and (DST/'lip/slot.gd').read_text('utf8')==source()[1]
    out={}
    base_files,baseline=run_record('truepairs01',PIN)
    original=timing(baseline,facts)
    for label,key in PINS.items():
        files,observations=run_record(label,key)
        assert observations['new']==(key!=PIN) and observations['pure']==baseline['pure']
        changed=sorted(k for k in files.keys()|base_files.keys() if files.get(k)!=base_files.get(k))
        assert changed==(['motion/actors/slot.gd']if key!=PIN else [])
        series=timing(observations,facts)
        active={k for k in series if series[k][-1]!=original[k][-1]}
        expected={(case,sign+step) for case,r in facts['samples'].items()if r['expression']
                  for sign in 'fr' for step in PHASES if step!='230'}
        assert active==(expected if key!=PIN else set())
        x=pixels(label,observations,facts)
        assert x['strong']==44316
        x.update(changed=len(active),checks=observations['checks'],
                 hashes={name:sha(ROOT/label/name)for name in ('actual.json','probe.json','result.json','launch.json')})
        out[label]=x
    assert out['truepairs02']['lip_back']==15 and out['truepairs03']['max_back']<=6
    return dict(runs=out, inputs=PINS, shader=SHADER, source=ART, probe=SCRIPT,
                issued_pairs=5424,cut=91,unchanged_new_group_cuts=9,new_expressions=5,
                captures_per_run=100,steps_per_run=280,corrupted_profile_cases_per_run=75,
                scope='Both directions; 114,115,reverse,again,116,149,150,230 ms. Constant t=3.7 s, mouth 0.46, speech 0.87.')


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions are required')
    print(json.dumps(audit(),sort_keys=True,ensure_ascii=False))
