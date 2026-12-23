"""Verify the 1080x810 H toggle, two left key presses and a 150 ms click separately."""
from measure import *
from PIL import Image
import numpy as np
def verify_rapid(tag):
    d=U/tag
    log=read(d/'probe.json')
    test=log['details']['rapid']
    assert log['window']==[1080,810] and not log['errors'] and test['ok']
    a,b,c=['portrait:hiy_c'+code+'x' for code in ('14','12','10')]
    assert test['choices'][test['selected_slot']]==c
    steps=test['steps']
    real={}
    for name,r in steps.items():
        s=r['state']
        assert s['paused'] and s['stage']['ready']
        if 'png' not in r:continue
        raw=d/('arm-'+name+'.png')
        assert sha(raw)==r['png']
        with Image.open(raw) as im:
            assert im.size==(1080,810)
            rgb=np.array(im.convert('RGB'))
            assert hashlib.sha256(rgb.tobytes()).hexdigest()==r['full']
            box=rgb[87:667,285:1059]
            assert hashlib.sha256(box.tobytes()).hexdigest()==r['preview']
            real[name]=box.astype(np.int16)
    assert steps['open']['state']['id']==steps['full']['state']['id']=='portrait:hiy07c'
    assert not steps['open']['state']['full'] and steps['full']['state']['full'] and not steps['returned']['state']['full']
    assert steps['open']['preview']==steps['returned']['preview']!=steps['full']['preview']
    def check(name,key,displayed,delay):
        s=steps[name]['state']
        v=s['stage']
        assert s['id']==key==v['target'] and v['id']==displayed and v['pose_pending']==(key!=displayed)
        assert abs(v['pose_wait']-delay)<1e-5
        return v
    assert check('left1',b,b,0)['expression_mix']==0
    assert check('left2',c,c,0)['expression_mix']==1
    assert steps['left2']['preview']==steps['pure10']['preview']!=steps['pure14']['preview']
    assert steps['direct']['preview']==steps['pure14']['preview']
    check('direct',c,a,.15)
    for step in range(1,10):
        current=a if step<9 else c
        name='step'+str(step)
        v=check(name,c,current,(9-step)/60)
        assert abs(v['t']-step/60)<1e-5
        assert v['expression_mix']==1 and steps[name]['preview']==steps['pure-'+current.split(':')[1]+'-'+str(step)]['preview']
    signal=np.abs(real['pure14']-real['pure12']).max(-1)
    residual=np.abs(real['pure14']-real['left1']).max(-1)
    values,counts=np.unique(residual,return_counts=True)
    stat=dict(max_abs=int(residual.max()),strong=int((signal>=48).sum()),wrong_side=int(((signal>=48)&(2*residual>=signal)).sum()),
              histogram={str(n):int(v)for n,v in zip(values,counts)})
    assert stat==test['expression_delta'] and stat['strong']>0 and stat['wrong_side']==0 and stat['max_abs']<=5
    return dict(label=tag,probe=sha(d/'probe.json'),client=log['window'],panel=steps['open']['rect'],
                toggled_and_restored=True,selected=test['choices'],left_keys=[b,c],transition=stat,third_selection_is_pure=True,
                direct_click=[a]*8+[c],samples_against_pure=9,files={n:steps[n]['png'] for n in real})
if __name__=='__main__':
    persist(sys.argv[1]+'-keys',verify_rapid(sys.argv[1]))

