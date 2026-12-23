"""Read-only actor expression A/B. Analyze runner RGB samples; never write any pictures."""
import json
from collections import Counter
from pathlib import Path
import re

import numpy as np
from PIL import Image
from measure import HERE, T, ROOT, read, receipt, roster, sha, json_value

TRIAL=T/'speech/inspection/body'
RUNS={
    'expression01':'94289a1852b45486fa48d60adcbe6a9f35d2d3bc899c53d9980d7c0256f96724',
    'expression02':'85332931dfa078d9b40ef2c7e99b7d43d31c83b0444da0f75459e02db048426a',
    'expression03':'2527b93cee5073a19f47c7075445666714cd320739e80d2621d455fbccf3866c'
}
LABELS=['glass','native','close','talk','pipe','beard','asuka','live']
TURN=['asuka','talk','pipe','pipeup','beard','glass']
DETAILS={'asuka','talk','pipe'}
CLOCK=[n/60 if n<7 else (.115 if n==7 else min((n-1)/60,.23)) for n in range(16)]


def differences(before,after):
    return sorted(k for k in before.keys()|after.keys() if before.get(k)!=after.get(k))


def narrow_change():
    base=(HERE/'base-4fd365ca.gd.txt').read_text('utf8')
    new=(TRIAL/'face02/slot.gd').read_text('utf8')
    def methods(text):
        return {k:v for k,v in re.findall(r'(?ms)^((?:static )?func \w+)(.*?)(?=^(?:static )?func |\Z)',text)}
    a,b=map(methods,(base,new))
    changed=differences(a,b)
    assert changed==['func _commit','func _register_face']
    assert all(x in base and x in new for x in ('const WAIT := 0.150','const CHANGE := 0.230'))
    assert base.split('var _wire := false')[0]==new.split('var _wire := false')[0]
    assert base.split('# Opaque inline asset IDs')[1].split('func _commit(')[0]==new.split('# Opaque inline asset IDs')[1].split('func _commit(')[0]
    assert a['func _commit'].split('    _finish_expression()'.strip())[1]==b['func _commit'].split('_finish_expression()')[1].replace('\t\t_prior_at_half = preserve_half\n','')
    old=(HERE/'base-e323caf6.gdshader.txt').read_text('utf8')
    next_shader=(TRIAL/'face02/display.gdshader').read_text('utf8')
    # A cut, F2 and single-drawing playback bypass this branch.
    assert old.split('void fragment()')[1].split('if (expression < 1.0)')[0]==next_shader.split('void fragment()')[1].split('if (expression < 1.0)')[0]
    assert old.split('\tif (wire)')[1]==next_shader.split('\tif (wire)')[1]
    return {'changed_methods':changed,'identical_methods':sorted(set(a)-set(changed))}


def picture(path,info,file,size):
    assert sha(path/file)==info['saved'][file]
    with Image.open(path/file) as im:
        assert list(im.size)==size
        return np.asarray(im,dtype=np.int16)[:,:,:3]


def diff(a,b):
    return np.max(np.abs(a-b),axis=2)


def metric(frames):
    # The reference is the actual first and last crop inside this test,
    # never a rescaled original. Ignore the live breathing rows for this metric.
    a=frames[0]
    b=frames[-1]
    d=diff(a,b)
    strong=d>=48
    assert strong.sum()>50
    middle=[]
    wrong=[]
    for j,frame in enumerate(frames):
        left=diff(frame,a)
        right=diff(frame,b)
        middle.append(int((strong & (np.minimum(left,right)*5>=d)).sum()))
        wrong.append(int((strong & ((right<left) if j<7 else (left<right))).sum()))
    return {'strong':int(strong.sum()),'mixed':middle,'opposite':wrong}


def check_case(path,stage):
    info=stage['details']['expression']
    assert stage['window']==[1440,1080] and info['ok'] and not info['errors'] and not info['failures']
    assert len(info['saved'])==len(info['status'])==128 and len(info['reverse'])==8
    results={}
    for i,label in enumerate(LABELS):
        names=info['full'][label]
        rows=info['status'][16*i:16*(i+1)]
        assert [names[k] for k in [1,2,3]]==[rows[t][7] for t in (0,7,15)]
        for n,row in enumerate(rows):
            sec=CLOCK[n]
            u=sec/.230
            assert row[:2]==[label,n] and abs(row[4]-u*u*(3-2*u))<.000001
            assert abs(row[2]-(3.7+(sec if label=='live' else 0)))<.000001
        reverse=info['reverse'][i]
        assert reverse[0]==label and abs(reverse[1]+reverse[2]-1)<.000001
        frames=[picture(path,info,f'expr-{label}-{n:02d}.png',info['region'][label][2:]) for n in range(16)]
        results[label]=metric(frames) if label!='live' else {'measured_clock':True}
    return results


def check_turn(path,stage):
    info=stage['details']['turnback']
    assert stage['window']==[1440,1080] and info['ok'] and not info['errors'] and not info['failures']
    assert len(info['checks'])==18 and len(info['saved'])==24
    assert info['crop']==[590,157,550,355]
    results={}
    for i,label in enumerate(TURN):
        for j,t in enumerate((114,115,116)):
            key,ms,forward,back,x,y=info['checks'][i*3+j]
            assert (label,t)==(key,ms) and abs(forward+back-1)<1e-6
            assert (t-115)*(forward-.5)>0 if j!=1 else forward==back==.5
        old,first,mid,reverse=[picture(path,info,f'turn-{label}-{tag}.png',info['crop'][2:]) for tag in ['source','first','middle','reverse']]
        d0=diff(old,first)
        d1=diff(mid,reverse)
        # Exclude spatial resampling of the background hair and scarf. Test
        # only pixels with strongly different first and midpoint colors.
        changed=diff(first,mid)>=48
        after_error=diff(reverse,first)<diff(reverse,mid)
        results[label]={'max_delta_first':d0.max(),'max_delta_reverse':d1.max(),
            'first_outside_16':(d0>16).sum(),'reverse_outside_16':(d1>16).sum(),
            'strong_midpoint':changed.sum(),'nearer_old_on_reverse':(changed & after_error).sum()}
    return results


def audit():
    assert __debug__
    rows,profiles,pins=roster()
    scope=narrow_change()
    stamps={}
    probes={}
    measurements={}
    for label,digest in RUNS.items():
        path,probe=receipt(label,'expression',pins)
        assert sha(path/'result.json')==digest
        stamps[label]=read(path/'result.json')['after']
        probes[label]=probe['details']['expression']
        measurements[label]=check_case(path,probe)
    path,report=receipt('expression03','turnback',pins)
    turn=check_turn(path,report)
    base=stamps['expression01']
    assert differences(base,stamps['expression02'])==['motion/actors/display.gdshader']
    assert differences(base,stamps['expression03'])==['motion/actors/display.gdshader','motion/actors/slot.gd']
    # The drawings, renderer, speech/eyes and time are shared. Final and
    # source hashes cover the full render target, not just the PNG crops.
    for label in LABELS:
        assert len({p['full'][label][0] for p in probes.values()})==1
        assert len({p['full'][label][3] for p in probes.values()})==1
        assert len({p['full'][label][1] for p in probes.values()})==(2 if label in DETAILS else 1)
        if label not in DETAILS:
            assert probes['expression02']['full'][label]==probes['expression03']['full'][label]
    assert len({json.dumps([row[:7] for row in p['status']]) for p in probes.values()})==1
    assert len({json.dumps(p['region'],sort_keys=True) for p in probes.values()})==1
    result={}
    for label,measure in measurements.items():
        high=[m for tag,m in measure.items() if tag!='live']
        result[label]=dict(mixed_by_step=np.sum([m['mixed'] for m in high],axis=0),
             strong=sum(m['strong'] for m in high),opposite_by_step=np.sum([m['opposite'] for m in high],axis=0))
    return {'runs':RUNS,'script_sha':sha(HERE/'expression.gd'),'turn_sha':sha(HERE/'turnback.gd'),
            'scope':scope,'crops':408,'steps_ms':[round(1000*t,3)for t in CLOCK],
            'controls':{'same_time_mouth_blink_and_ids':128,'source_and_final_whole_view':16,'turnback_ms':[114,115,116]},
            'mixed_definition':'Frozen crops, RGB max channel. Endpoints differ >=48 and both distances >=20% of that difference.',
            'totals':result,'detail':measurements,'turnback':turn}


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(audit(),ensure_ascii=False,default=json_value))
