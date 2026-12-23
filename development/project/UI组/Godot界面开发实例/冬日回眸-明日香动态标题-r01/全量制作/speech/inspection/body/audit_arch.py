"""Prove the isolation of the two raw arch registrations against all 320 real rendering states."""
from arch import SAME, examine
from arch_build import FRONT,BACK,OUT
from measure import ROOT,HERE,json_value,sha,read
import json
import numpy as np
from PIL import Image
from collections import Counter

LABELS={'archbase01':'e60e9746eb761900955a6b8718e8415978399ccde3f2e9e425e30da3d0721f91',
        'arch01':'31e9015564189cea84e7144d872ac3b4bcfcdd32badef860804aa0a3e5eb4537'}
CANDIDATE='644acf956d902576c2001afa6d395b8cdfcfe94eff9e460740a55581471c90c9'


def run():
    lookup={k:r for k,r,x in SAME}
    assert sha(OUT/'slot.gd')==CANDIDATE
    assert sha(OUT.parent/'arch-plan.json')=='a0d74e399e85383e9263e7d105dd6f84c640b0e3ab09aa17a6ee0998e3f2559c'
    assert json.loads(json.dumps(examine(),default=json_value))==read(OUT.parent/'arch-plan.json')['inputs']
    assert sha(HERE/'arch.gd')=='48f5f8da4670109432bc3872719adb6691a15deffc96abfb3eca5e69618ff098'
    proofs={}
    for label,seal in LABELS.items():
        path=ROOT/label
        assert sha(path/'result.json')==seal
        report=read(path/'result.json');data=read(path/'probe.json');receipt=read(path/'actual.json')
        assert receipt['assets']=='71d82b586f758500b7b6f02e4d8e7ba9fc157e43a30020e8b9df0c9e876dcd84'
        assert receipt['helpers']['inspection/body/arch.gd']==sha(HERE/'arch.gd')
        term=report['terminal']
        assert term['desktop_mode']=='private' and term['desktop_closed'] and term['cleanup_ok'] and term['returncode']==0
        assert not term['timed_out'] and not report['errors'] and report['source_unchanged'] and not data['errors']
        assert report['after']==read(path/'launch.json')['before'] and data['window']==[1440,1080]
        stage=report['after']
        assert stage['motion/actors/display.gdshader']==BACK
        assert stage['motion/actors/slot.gd']==(FRONT if label=='archbase01' else CANDIDATE)
        if label=='archbase01':before=stage
        else:assert [k for k in set(stage)|set(before) if stage.get(k)!=before.get(k)]==['motion/actors/slot.gd']
        rec=data['details']['arch']
        assert rec['ok'] and not rec['errors'] and not rec['failures']
        assert len(rec['frames'])==320 and len(rec['saved'])==48
        for filename,digest in rec['saved'].items():assert sha(path/filename)==digest
        proofs[label]=rec['frames']
    old,new=proofs.values()
    assert old.keys()==new.keys()
    c=Counter()
    for name,r in new.items():
        prior=old[name]
        assert r['rest']==prior['rest'] and r['face']==prior['face']
        assert all(r[k]==prior[k] for k in r if k not in ('top','rgb'))
        c['face_and_outside']+=1
        if name.endswith('-raw'):
            assert len(r['raw'])==64 and not r['top']
            c['raw']+=1
        if name.startswith('walk-'):c['cut_steps']+=1
        if r['id'] in lookup and not name.endswith(('-raw','-F2')):
            assert r['top']==['portrait:'+lookup[r['id']]] and prior['top']==[] and prior['rgb']!=r['rgb']
            c[r['id']]+=1
        else:
            assert r==prior
            c['unchanged']+=1
    tracks=[]
    def mask(label,name,t):
        with Image.open(ROOT/label/f'arch-{name}-{t}.png')as im:
            assert im.size==(346,100)
            x=np.asarray(im,dtype=np.int16)[:,:,:3]
        return (x-x[0,0]).max(2)>55
    for k,source in lookup.items():
        for ms in (520,850,925,1800,3700,5500):
            target=mask('arch01',k,ms)
            ref=mask('arch01',source,ms)
            initial=mask('archbase01',k,ms)
            a,b=target[:,80:245],ref[:,80:245]
            top=np.nonzero(target)[0].min()
            assert top==np.nonzero(ref)[0].min() and int(initial[:,120:213].sum())==0
            yy=np.argmax(a,axis=0);height=a.sum(axis=0)
            assert height.min()>=7 and height.max()<=12
            assert np.max(np.abs(yy-np.argmax(b,axis=0)))<=1
            assert np.max(np.abs(np.diff(yy)))<=2
            assert all(np.all(vertical[base:base+h])for vertical,base,h in zip(a.T,yy,height))
            tracks.append(dict(name=k,t=ms,top=16+top,min_width=height.min(),max_width=height.max(),
                               largest_ref_error=np.abs(yy-np.argmax(b,axis=0)).max()))
    return dict(before=FRONT,after=CANDIDATE,shader=BACK,runs=LABELS,states=c,full_rgb_crop_count=96,tracks=tracks)


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(run(),default=json_value))
