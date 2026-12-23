"""Read-only checks of *the supervised viewport captures*. No Godot, UI, or source-image I/O.
The earlier 242 playback pairs and 55 r6 followups are supplementary controls.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import io
import json
import math
import os
import sys
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
from PIL import Image
from agenda import U,P,R,RUNS,H,MASTER,ORDER,PINS,build,sha,read,records,dump,FILES

sys.path.insert(0,str(P/'cg'))
from measure import prepare,samples,check_contacts,eye_alignment
from support import PINNED
from lens_check import TRACES,VARIANTS,line_mask,trajectory,CHEEK

RUNS_N={1:(1,4),2:(5,58),3:(63,60),4:(123,61),5:(184,59)}
PRIOR={'cgscan01':'19ea6a4070587e1ce3c677c4164966e75789654a4f5fa19caaae766c09cec3e8',
       'cgproof02':'60545d27685ed83aba8e67ad4dff99b57b566e03d69e941f4c90f5c9f2af2469'}
OLD_PROBES=['b193df83031bedd5b4eaa54d7f1cb5fa8de936bcb9f8eb14ffa9f22e93e9390f',
            '73f66f32cdaf6e7a21f62e2e4a55db0ae15602826298a637f57544f0cb802fb0',
            '2c76fbb830028b8598f355e234aea54652bd35beaff8b1c9a30ccfb5fd191200',
            'e007e75969748abda5c5001ef367c862333e1c1b0aa4977221082489913b8ec8']
EXTRA_PINS={
    P/'cg/measure.py':'14bb59813858645aee040838e5d3fe0a8b9496b3886039d40d413ea7e1f93c0b',
    P/'cg/support.py':'3eb5808bf7421c527b912fd8875ba0cd4d2db92a723c3f1b1d5ae0aa1a71c410',
    P/'cg/lens_check.py':'c069444840c3590f12f98cecca395aec1b498ee2c1dee18417fc2867457e967a',
    U/'inspect.gd':'d07abc4c71196a7a50f5d775f44463cfcad05493c4bc26a11fc10acae5336d89',
    U/'agenda.jsonl':'b3dc6344b3321cb7e929e50cdf45a5561844da8a59de95421dc649ac33008578',
    MASTER.with_name('stage.gd'):'b726c8103e83b9332b8738d767aa3f0b5bd21a8f80af0c51be10402a32cde475',
    MASTER.with_name('surface.gd'):'5b9d22b494a4a499102bb26698996b7b36c15c17df9b02a399621853a6fd3734',
    MASTER.with_name('paper.gdshader'):'3b0bfa7ea32fc01e22ad263ac67859c8752d43a08fdc938e3eb4aa46762202e7',
}
ASSET='71d82b586f758500b7b6f02e4d8e7ba9fc157e43a30020e8b9df0c9e876dcd84'
BASE='26618c598742bd5235111f607912e5308b2bb45683e8fe935cf70cb568864f9a'
GUARD='71bd298bde930a0516de05b5403f1179a5b9874346136a4927eb9866632181b3'
NAV=U/'agenda.jsonl'


def checked(path,data):
    if path.exists():
        if path.read_bytes()!=data: raise ValueError('Existing evidence differs '+path.name)
    else:
        with path.open('xb') as f: f.write(data)
    return sha(path)


def guard_result(base):
    result=read(base/'result.json')
    final=result['terminal']
    assert final['desktop_mode']=='private' and final['desktop_closed'] and final['desktop_handle_closed']
    assert final['terminal_status']=='exited' and final['returncode']==0 and not final['timed_out']
    assert final['launch_error'] is None and not final['observer_errors'] and not final['errors'] and final['cleanup_ok']
    assert result['source_unchanged'] is True and result['errors']==[] and result['samples']>0
    actual=read(base/'actual.json')
    after=result['after']
    assert after['motion/cg/index.json']==PINS[MASTER]
    for file in ('stage.gd','paper.gdshader','surface.gd'):
        key='motion/cg/'+file
        assert after[key]==actual['overlay']['overlay'].get(key,EXTRA_PINS[MASTER.with_name(file)])
    return sha(base/'result.json')


def pack():
    if not __debug__: raise RuntimeError('Run without -O')
    for key,sig in EXTRA_PINS.items(): assert sha(key)==sig,key
    agenda,cards=build()
    assert NAV.read_bytes()==dump(agenda)
    prior={}
    for stage,sig in PRIOR.items():
        file=R/stage/'screen.jsonl'
        assert sha(file)==sig
        rows=records(file)
        assert len(rows)==(242 if stage=='cgscan01' else 55)
        assert len({z['id'] for z in rows})==len(rows)
        for s in rows:
            assert s['id'] in cards and not s['error'] and not s['failure']
            prior.setdefault(s['id'],{})[stage]=s
    assert set(prior)==set(cards)
    # Preserve the evidence lineage of old staged eyes without reading any old screenshot.
    for i,sig in enumerate(OLD_PROBES,1):
        file=R/f'event0{i}/probe.json'
        assert sha(file)==sig
        out=read(file)
        for label,rec in out['records'].items():
            if 'extra' not in rec: continue
            key=rec['extra'].get('id')
            if key in prior:
                prior[key].setdefault('trials',{}).setdefault('event0'+str(i),{})[label.rsplit('-',1)[1]]=rec['png']
    return agenda,cards,prior


def open_run(no):
    base=RUNS/f'events{no:02d}'
    guard_result(base)
    actual=read(base/'actual.json')
    probe=read(base/'probe.json')
    section=probe['details']['event']
    assert (section['begin'],section['count'])==RUNS_N[no]
    assert actual['case']=='event,range:%d:%d'%RUNS_N[no]
    assert actual['baseline']==BASE and actual['assets']==ASSET and actual['guard']==GUARD
    assert actual['helpers']['inspection/event/inspect.gd']==EXTRA_PINS[U/'inspect.gd']
    assert not any(k.startswith('motion/cg/') for k in actual['overlay']['overlay'])
    assert not probe['errors'] and section['ok'] and not section['failures'] and probe['window']==[1440,1080]
    assert section['cards']==PINS[MASTER] and section['order']==ORDER
    assert sha(base/'event.jsonl')==section['manifest']
    history=records(base/'event.jsonl')
    assert len(history)==section['count']
    assert len(probe['records'])==section['shots']==len(list(base.glob('ev-*.png')))
    return base,actual,probe,section,history


def telemetry(q,card,record,prior,section):
    ref=q['id']
    for name in ['id','n','sha256','size','people','eyes']: assert record[name]==q[name],(ref,name)
    moving=q['mode']=='motion'
    assert record['mode']==('dynamic' if moving else 'static') and not record['failures']
    assert record['exit_rgb']==section['blank']
    frames=record['frames']
    assert set(frames)=={'art','high','low','half','shut','first','second','repeat'}
    assert frames['first']['rgb']==frames['repeat']['rgb']
    assert frames['art']['rgb']!=record['exit_rgb']
    assert (frames['first']['rgb']!=frames['second']['rgb'])==moving
    assert (frames['low']['rgb']!=frames['high']['rgb'])==moving
    assert len({frames[t]['rgb'] for t in ['high','half','shut']})==(3 if q['eyes'] else 1)
    if not moving: assert len({z['rgb'] for z in frames.values()})==1
    compare={}
    for key,old in prior.items():
        if key=='trials':
            compare['history']={r:sorted(tags) for r,tags in old.items()}
            continue
        assert (old['people'],old['eyes'],old['mode'])==(record['people'],record['eyes'],record['mode'])
        compare[key]=[frames[t]['rgb']==old[t] for t in ('first','second')]
    wanted={'first':{'t':.81},'second':{'t':3.24},'repeat':{'t':.81},'art':{'t':.9,'original':True}}
    for tag,lid in [('low',0),('high',0),('half',.5),('shut',1)]:
        wanted[tag]={'t':.9,'closure':lid,'breath':-1 if tag=='low' else 1}
    for key,frame in frames.items():
        assert frame['state']==wanted[key] and frame['original']==(not moving or key=='art')
        assert len(frame['channels'])==q['people']
        assert ('file' in frame and 'png' in frame)==(key in q['tags'])
        assert len(frame['rgb'])==64
        for channel in frame['channels']:
            if key in ('low','high','half','shut'):
                assert channel['closure']==wanted[key]['closure']
                assert all(channel[p]==wanted[key]['breath'] for p in ['arm','neck','shoulder'])
    visible=[i for i,p in enumerate(card['people']) if p['eyes']]
    assert [z['person'] for z in record['natural']]==visible
    for peak in record['natural']:
        i=peak['person']
        assert len(peak['peaks'])==2
        for ob in peak['peaks']:
            assert ob['closure'][i]>.999 and len(ob['closure'])==q['people']
            assert all(0<=v<=1 for v in ob['closure'])
    live=[frames[t]['channels'] for t in ['first','second']]
    phase_pairs=[[round(float(z['shoulder']),6) for z in state] for state in live]
    independent=all(not math.isclose(a,b,abs_tol=1e-5) or not math.isclose(c,d,abs_tol=1e-5)
        for i,(a,c) in enumerate(zip(*phase_pairs)) for b,d in list(zip(*phase_pairs))[:i])
    return dict(history=compare,shoulder=phase_pairs,independent=independent,peak_checks=2*len(visible))


def load_images(base,probe,record,q):
    frames={}
    bytes_count=0
    for tag in q['tags']:
        label='ev-%03d-%s'%(q['n'],tag)
        c=record['frames'][tag]
        assert c['file']==label+'.png'
        evidence=probe['records'][label]
        assert evidence=={'n':q['n'],'id':q['id'],'tag':tag,'png':c['png']}
        data=(base/c['file']).read_bytes()
        assert hashlib.sha256(data).hexdigest()==c['png']
        bytes_count+=len(data)
        with Image.open(io.BytesIO(data)) as raw:
            assert raw.size==(1440,1080) and raw.format=='PNG' and raw.mode in ('RGB','RGBA')
            sample=np.asarray(raw)
            if raw.mode=='RGBA': assert sample[...,3].min()==255
            rgb=sample[:,:,:3]
            assert hashlib.sha256(rgb.tobytes()).hexdigest()==c['rgb']
            frames[tag]=rgb
    return frames,bytes_count


def delta(a,b):
    # A 3-code-value cutoff suppresses 8-bit interpolation noise. Retain strict nonzero counts too.
    return np.abs(np.subtract(a,b,dtype=np.int16)).max(2)


def box_count(mask):
    yy,xx=np.nonzero(mask)
    if not len(xx): return [0,None]
    return [int(len(xx)),[int(xx.min()),int(yy.min()),int(xx.max()-xx.min()+1),int(yy.max()-yy.min()+1)]]


def fit(card):
    w,h=card['size']
    z=min(1440/w,1080/h)
    wh=np.array([w*z,h*z])
    return (np.array([1440,1080])-wh)/2,wh


def signal(frames,q,card):
    # All measurements use the actual 1440 x 1080 raster. No derived image is written.
    margin,wh=fit(card)
    metric=dict(margin=np.round(margin,3).tolist())
    if q['mode']=='static':
        return metric
    motion=delta(frames['low'],frames['high'])
    major=motion>=3
    metric.update(low_high_rgb=int((motion>0).sum()),low_high_3=box_count(major),low_high_20=int((motion>=20).sum()))
    # Exclude a one-pixel boundary so a bilinear sample at a wide image's rim is not classified as spill.
    at=np.arange(1440)[None,:]+.5
    ay=np.arange(1080)[:,None]+.5
    outside=(at<margin[0]-1)|(at>margin[0]+wh[0]+1)|(ay<margin[1]-1)|(ay>margin[1]+wh[1]+1)
    metric['outside_fit']=int((major & outside).sum())
    metric['edge_1px']=int(major[[0,-1],:].sum()+major[1:-1,[0,-1]].sum())
    metric['reference_3']=[int((delta(frames['art'],frames[tag])>=3).sum()) for tag in ('low','high')]
    fixed={}
    for x,y in PINNED.get(q['id'][3:],[]):
        fixed[f'{x},{y}']=int(motion[y-11:y+12,x-11:x+12].max())
    if fixed: metric['fixed23']=fixed
    if q['id'][3:] in VARIANTS:
        bands={}
        for name,(r,path) in TRACES.items():
            roi=line_mask(1440,1080,np.asarray(path)*.9,round(r*.9))
            bands[name]=[int(roi.sum()),int(motion[roi].max()),int((major & roi).sum())]
        metric['spectacles']=bands
    if q['id'][3:] in ['asu69','asu69a']:
        knots=[(x+dx,y) for x,y in CHEEK for dx in (-3,3)]
        field=trajectory(card,knots)
        mismatch=np.linalg.norm(field[:,:,::2]-field[:,:,1::2],axis=1)
        metric['touch_analytical_max_px']=round(float(mismatch.max()),6)
        metric['touch_analytical_y_range_px']=round(float(np.ptp(field[:-2,1],axis=0).min()),6)
    if q['eyes']:
        region=np.zeros((1080,1440),bool)
        boxes=[]
        for person in q['windows']:
            for left,top,right,bottom in person['eyes']:
                region[top:bottom,left:right]=True
                boxes.append((left,top,right,bottom))
        for tag in ['half','shut']:
            step=delta(frames['high'],frames[tag])
            active=step>=3
            observed=[int(active[y:b,x:r].sum()) for x,y,r,b in boxes]
            metric[tag]=dict(rgb=int((step>0).sum()),change3=box_count(active),
                             outside=int(active[~region].sum()),outside_single=int((step[~region]>0).sum()),
                             windows=observed)
    return metric


def run(no,rows,cards,archive,write):
    base,actual,probe,section,history=open_run(no)
    start,count=RUNS_N[no]
    gathered=[]
    for n,row in enumerate(history,start):
        q=rows[n-1]
        card=cards[q['id']]
        check=telemetry(q,card,row,archive[q['id']],section)
        frames,used=load_images(base,probe,row,q)
        live=signal(frames,q,card)
        gathered.append(dict(n=n,id=q['id'],run=base.name,tags=q['tags'],people=q['people'],eyes=q['eyes'],
            png_bytes=used,**check,**live))
    payload=dump(gathered)
    if write: checked(H/f'{base.name}.jsonl',payload)
    report=dict(run=base.name,start=start,count=count,shots=section['shots'],
        renderer=probe['renderer'],packed=probe['packed'],png_bytes=sum(q['png_bytes'] for q in gathered),
        inputs={n:sha(base/n) for n in ('actual.json','probe.json','event.jsonl')},
        probe=actual['helpers']['inspection/event/inspect.gd'],
        output=hashlib.sha256(payload).hexdigest(),
        elapsed_us=section['elapsed_us'])
    if write: checked(H/f'{base.name}.json',dump([report]))
    print(report,flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--runs',type=int,nargs='+',choices=sorted(RUNS_N),default=list(RUNS_N))
    cli.add_argument('--write',action='store_true',help='Create immutable metrics in the declared temporary inspection folder')
    opt=cli.parse_args()
    navigation,master,archive=pack()
    for no in opt.runs:
        run(no,navigation,master,archive,opt.write)

