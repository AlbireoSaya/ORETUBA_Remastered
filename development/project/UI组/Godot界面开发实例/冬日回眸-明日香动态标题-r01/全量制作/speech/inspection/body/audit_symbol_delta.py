"""Raw signed pre/post isolated checks for the final four additional detail bounds."""
from audit_symbols import ROOT,TRIAL,sha,valid,read,differences
from adjust_symbols import MODS,build
from measure import json_value
from arch_build import FRONT,BACK
from symbol_bounds import table,tests
import re,json
import numpy as np
from PIL import Image

TAGS=('a','b','f000','f114','f115','fback','f116','f230','r000','r114','r115','rback','r116','r230')
ZONE={'36':(729,62,833,155),'37':(709,61,827,166),'38':(501,421,651,527),'43':(607,233,740,339)}


def audit():
    path=TRIAL/'symbols04-plan.json'
    assert sha(path)=='e0424a07aaaef48da931e144e3a3484834a86cd6e7fd6b36bf5a2f8b4ac707d4'
    delta=read(path)
    assert sha(TRIAL/'face04/slot.gd')==delta['after']
    assert sha(TRIAL/'arch01/slot.gd')==delta['before']
    base=(TRIAL/'arch01/slot.gd').read_text('utf8')
    revised=(TRIAL/'face04/slot.gd').read_text('utf8')
    changes=[]
    for old,new in zip(base.splitlines(),revised.splitlines(),strict=True):
        if old==new:continue
        k=old.split('"')[1].split(':')[1]
        assert old.replace(*MODS[k])==new
        changes.append(k)
    assert set(changes)==MODS.keys()
    actor=delta['after']
    assert actor=='62adbc74d57320bb551a6cf71952897ac8f1ea67e926c3f61fa1cbf128417b14'
    left,right='symbols02','symbols03'
    source,A=valid(ROOT/left,FRONT,BACK)
    output,B=valid(ROOT/right,actor,BACK)
    diff=differences(source,output)
    assert diff==['motion/actors/slot.gd'],diff
    assert A['tests']==B['tests'] and len(A['states'])==len(B['states'])==854
    same=[]; changed=[]
    for a,b in zip(A['states'],B['states'],strict=True):
        assert a[:4]==b[:4]
        if a==b:
            same.append(a[:2])
        else:
            changed.append(a[:2])
            assert a[0] in ('ctrl3','ctrl4') or (a[0] in ZONE and a[1]not in ('a','b','f230','r230')),a
    assert set(k for k,t in changed)==set(ZONE)|{'ctrl3','ctrl4'}
    plan=read(TRIAL/'symbol-plan.json')['tests']
    stats={}
    for label in plan:
        a,b,x,y,w,h=A['tests'][label]
        assert [a,b]==plan[label][:2]
        px,py=np.meshgrid((x+np.arange(w)+.5-380)*1440/1032,(y+np.arange(h)+.5-116)*1440/1032)
        area=np.zeros((h,w),dtype=bool)
        for l,t,r,d in plan[label][3]:
            dx=(r-l)*.05;dy=(d-t)*.05
            area|=(px>=l+dx)&(px<r-dx)&(py>=t+dy)&(py<d-dy)
        if label in ZONE:
            l,t,r,d=ZONE[label]
            extra=(px>=l)&(px<r)&(py>=t)&(py<d)
        else:extra=np.zeros_like(area)
        def frame(run,info,tag):
            name=f'symbol-{label}-{tag}.png'
            path=ROOT/run/name
            assert info['saved'][name]==sha(path)
            with Image.open(path)as im:
                assert im.size==(w,h)
                return np.asarray(im,dtype=np.int16)[:,:,:3]
        def dist(p,q):return np.max(np.abs(p-q),2)
        frames={}
        for run,record in [(left,A),(right,B)]:
            old=frame(run,record,'a');new=frame(run,record,'b')
            affected=dist(old,new)>=48
            counts={}
            for tag in TAGS[2:]:
                shot=frame(run,record,tag)
                expect_previous=(tag[0]=='f')==(tag[1:]in ('000','114'))
                expected,opposite=(old,new) if expect_previous else (new,old)
                wrong=affected&(dist(shot,expected)>dist(shot,opposite))
                counts[tag]=[int(part.sum())for part in (wrong&area,wrong&extra,wrong&~area&~extra)]
                if tag=='f114' and (wrong&area).any():
                    counts['points']=list(zip(np.round(px[wrong&area],1),np.round(py[wrong&area],1)))
                if tag in ('f230','r230'):assert np.array_equal(shot,expected)
            frames[run]=counts
        stats[label]=frames
    revised={k:q for k,q in stats.items()if k in ZONE}
    agg={}
    for label in (left,right):
        agg[label]={tag:np.sum([v[label][tag]for k,v in stats.items() if not k.startswith('ctrl')],axis=0) for tag in TAGS[2:]}
    assert agg[right]['f114'][1]==agg[right]['r114'][1]==0
    assert agg[right]['f114'][0]==agg[right]['r114'][0]==9
    assert agg[right]['f115'].sum()==agg[right]['r115'].sum()==0
    return {'files':{label:{f:sha(ROOT/label/f)for f in ['probe.json','result.json']} for label in (left,right)},
            'slot':actor,'shader':BACK,'edits':changes,'controls_whole_cases':len(plan)-len(ZONE)-2,
            'equal_stamps':len(same),'different_stamps':changed,'symbols':agg,'focus':revised,
            'key':'original interior; final correction zones; rest of each saved rectangle. Number of large RGB differences closer to the unrequested endpoint.',
            'residual':{k:q[right]['points']for k,q in stats.items()if 'points'in q[right]and not k.startswith('ctrl')}}


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(audit(),ensure_ascii=False,default=json_value))
