"""Offline functional checks for the fixed gallery02 event delta."""
from pathlib import Path
import json,math,os,sys,runpy,hashlib
from collections import Counter
home=Path(__file__).resolve().parent
globals().update(runpy.run_path(str(home/'build.py')))
def check(a,detail):
    assert a,detail
def distance(disc,z,inside):
    x,y,r=disc
    cx,cy,w,h,angle=z[:5]
    c=math.cos(math.radians(angle));s=math.sin(math.radians(angle))
    u=((x-cx)*c+(y-cy)*s)/w
    v=((y-cy)*c-(x-cx)*s)/h
    d=math.hypot(u,v)
    if inside:return (.76-d)*min(w,h)
    return (d-1)*d/max(1e-12,math.hypot(u/w,v/h))
def counts(kind):
    tally=Counter()
    for key,a in links[kind].items():
        profile=idx[a['id']]
        eyes=a['mode']=='motion'
        if eyes:assert any(x['eyes'] for x in profile['people'])
        active=a['id'] not in quiet
        value='both' if eyes and active else 'eyes' if eyes else 'breath' if active else 'still'
        tally[value]+=1
        if value=='still':print(kind,key,a['id'])
        for x,y,r in poses[a['id']]:
            if r:
                l,t,w,h=a['rect'];assert min(x-l,y-t,l+w-x,t+h-y)>=r+9
    return dict(tally)
report={k:counts(k) for k in ['story','gallery']}
assert report['story']==dict(both=271,eyes=11,breath=135,still=23)
assert report['gallery']==dict(both=122,eyes=6,breath=95,still=6)
times=[]
phase=[]
for k,A in poses.items():
    people=idx[k]['people']
    assert len(A)==len(people)
    for i,(a,d) in enumerate(zip(people,A)):
        x,y,r=d
        if not r:continue
        assert r>=14 and max(distance(d,z,True) for z in a['coat'])>=r+9,(k,d,'outside')
        for j,other in enumerate(people):
            for part in ['head','lock','arm','pin']:
                for z in other[part]:
                    check(distance(d,z,False)>=r+9,(k,d,part,z))
            if j<i and A[j][2]:
                check(math.hypot(x-A[j][0],y-A[j][1])>=r+A[j][2]+18,(k,d,'overlap'))
                assert other['phase']!=a['phase']
        for nx,ny,z,w in a['cuts']:check((nx*x+ny*y-z-w)/math.hypot(nx,ny)>=r+9,(k,d,'cut'))
        for l,t,right,bottom in RESTRICT.get(k,[]):
            check(math.hypot(max(0,l-x,x-right),max(0,t-y,y-bottom))>=r+9,(k,d,'rect'))
        assert math.hypot(*a['axis'])>0.5
        times.append(a['period']+1.1)
assert len(poses)==236
assert len(delta)==7 and all('motion/events' in n for n in delta)
orig=text('surface.gd')
for a,b in [('static func _lid(', 'func apply_frame('),('var interval :=','_blink[i] =')]:
    assert orig.split(a)[1].split(b)[0]==surface.split(a)[1].split(b)[0]
for name in ['paper','plain','basic','custom']:
    fn=name+'.gdshader';s=out[fn];old=text(fn)
    assert s.split(shader)[1]==old[old.index('\n}',old.index('cg_affected ='))+2:]
    assert 'actor_at(' not in s and s.count('VERTEX +=')==1 and shader in s
    assert sha(s.encode()) in contract+surface
assert sha(surface.encode()) in contract
assert json.loads(surface.split('const REST := ')[1].splitlines()[0])=={idx[k]['sha256']:v for k,v in poses.items()}
assert set(json.loads(contract.split('const BLINK_ONLY := ')[1].splitlines()[0]))==quiet
report.update(period=[min(times),max(times)],max_native=.10,max_canvas=.22,active_people=len(times),hashes=hashes)
print('Passed',compact(report))
