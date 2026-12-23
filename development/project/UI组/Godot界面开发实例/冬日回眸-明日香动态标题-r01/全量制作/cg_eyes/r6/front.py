"""MIS72 profile and local colour checks. Never create or edit an image."""
import io
import json
from copy import deepcopy
from pathlib import Path

import numpy as np
from PIL import Image
from frozen import TEMP,P,INDEX,require,read,table,digest
from trace import grey
from edge_guard import detached
from build import validate,diagnostics

HERE=Path(__file__).resolve().parent
K='cg:mis72'
DELTA='e9a21abb977719a7424774899399f05dfc81fd2730935f9a30db1007596eebe2'
TRIAL='f51584b5b80288b91b3e95bedc0c265c4b7c6b774f1b67d86ffdc64c8e786fa0'
BATCHES={
 'event01':'b193df83031bedd5b4eaa54d7f1cb5fa8de936bcb9f8eb14ffa9f22e93e9390f',
 'event03':'2c76fbb830028b8598f355e234aea54652bd35beaff8b1c9a30ccfb5fd191200',
 'event04':'e007e75969748abda5c5001ef367c862333e1c1b0aa4977221082489913b8ec8',
}


def profile(original):
    """Only the front eye changes. Its side lock uses the existing fringe sampler."""
    r=deepcopy(original)
    e=r['eyes'][0]
    e['weight']=14.3
    e['line']=[
        [-88.5,19,24,32,26],[-82,12,19,36,26.4],[-76,-3,7,43,26.6],
        [-72,-8,2,43,26.8],[-68,-15,0,35.4,27],[-63,-22,-5,40,27.5],
        [-51,-38,-18,47,29],[-32,-59,-43,66,32],[-20,-68,-56,77,34],
        [-8,-76,-64,88,35],[7,-83,-71,102,35],[20,-87,-75,108,33],
        [27,-88,-76,109,32],[36,-89,-77,92,28],[46,-85,-72,62,21],
        [57,-75,-58,22,11],[66.5,-66,-51,-7,-9]]
    return r


def revision(r5,base_cards,active_cards):
    require(digest((HERE/'eyes.jsonl').read_bytes())==DELTA,'r6 file')
    patch=table(HERE/'eyes.jsonl')
    require(set(patch)=={K},'r6 scope')
    require(base_cards.keys()==active_cards.keys() and
            {k for k in base_cards if base_cards[k]!=active_cards[k]}=={K},'only MIS72 may change')
    reference=deepcopy(base_cards[K])
    target=reference['people'][0]['eyes'][0]
    strands=deepcopy(target['fringe'])
    require(len(strands)==5 and len(target['knots'])==17,'r5 eye shape')
    # The source-sampling interval starts in an untouched blue lock outside
    # the aperture. The active projection is still bounded by the aperture,
    # the strand ramp and the shader's 3.8 * weight depth cap.
    strands[2]=[-116,-65.5,-64.5,137.0,0.265,0.294,0.392]
    expected=profile(r5[K])
    eye=expected['eyes'][0]
    eye['fringe']=strands
    require(patch[K]==expected,('r6 source',K))
    target.update(lo=eye['line'][0][0],hi=eye['line'][-1][0],weight=eye['weight'],
                  knots=[z[0] for z in eye['line']],line=[z[1:] for z in eye['line']],fringe=strands)
    require(reference==active_cards[K],('r6 imported eye',K))
    raw=(json.dumps({K:reference},sort_keys=True,ensure_ascii=False,allow_nan=False,
                    separators=(',',':'))+'\n').encode()
    require(digest(raw)==TRIAL,'source no longer matches the sampled trial')
    return dict(r5,**patch)


def geometry(row,card,eyes):
    from eligible import read as source
    im=source('mis72')
    result=[]
    for e in eyes['eyes']:
        n=e['actor']
        radius=validate('mis72',n,e,row,card['people'][n],card)
        q=diagnostics(im,e)
        run=detached(im,e)
        require(q['ink']>=.70 and q['rim']>=.70 and q['pupil']>=.42 and run<11,(n,q))
        # Test source-space bounds of all sample positions, not just the
        # endpoints. Near the left root the lock begins outside the eye.
        x,t,m,b,s=np.asarray(e['line'],float).T
        ca,sa=np.cos(e['angle']),np.sin(e['angle'])
        def in_frame(xs,ys):
            pts=np.stack((e['origin'][0]+ca*xs-sa*ys,e['origin'][1]+sa*xs+ca*ys),axis=-1)
            require(np.isfinite(pts).all() and (pts>=0).all() and (pts<row['size']).all(),n)
        for lo,hi,tip,length,*rgb in e.get('fringe',[]):
            require(lo<hi and length>0 and all(0<=a<=1 for a in rgb),n)
            xs=np.linspace(lo,hi,201)
            in_frame(xs,np.interp(xs,x,t)-.37*e['weight'])
        xs=np.linspace(x[0],x[-1],513)
        top,ink,base,seam=[np.interp(xs,x,y) for y in (t,m,b,s)]
        values=[]
        for closure in (0.,.5,1.):
            center=(top+ink)*.5*(1.-closure)+seam*closure
            require((top<=center).all() and (center<=base).all(),n)
            in_frame(xs,center-e['weight'])
            in_frame(xs,center+e['weight'])
            values.append([round(float(center.min()),4),round(float(center.max()),4)])
        result.append(dict(q,actor=n,head_radius=radius,detached=run,centers=values))
    return result


def dark(arr):
    r,g,b=arr.transpose(2,0,1)
    return (r>g+3)&(r>b+3)&(r<=110)&(g<80)&(b<80)


def samples(card):
    raw=(TEMP/'cg_eyes/r6/trial_a.json').read_bytes()
    require(digest(raw)==TRIAL and json.loads(raw)=={K:card},'trial input version')
    out={}
    normal_hash=None
    channel_state=None
    r5={}
    for tag,probe_sha in BATCHES.items():
        folder=TEMP/'release'/tag
        raw=(folder/'probe.json').read_bytes()
        require(digest(raw)==probe_sha,tag)
        meta=json.loads(raw)
        require(not meta['errors'],tag)
        live=read(folder/'combined.json')['inputs']
        for file in ('paper.gdshader','stage.gd','surface.gd'):
            f='motion/cg/'+file
            require(live[f]==digest((P/'project'/f).read_bytes()),f)
        report=dict(index=live['motion/cg/index.json'],frames={})
        for phase,target in (('normal',0.),('half',.5),('shut',1.)):
            name='mis72-'+phase
            rec=meta['records'][name]
            ext=rec['extra']
            require(ext['ready'] and ext['requested']==ext['id']==K and not ext['error'],name)
            require(ext['eyes']==ext['people']==2 and ext['size']==card['size'],name)
            require([c['closure'] for c in ext['channels']]==[target,target],name)
            state=[{k:v for k,v in c.items() if k!='closure'} for c in ext['channels']]
            if channel_state is None:
                channel_state=state
            require(state==channel_state,('non-eye motion drift',name))
            path=(folder/(name+'.png')).resolve()
            require(path.parent==folder.resolve() and path.is_relative_to(TEMP.resolve()),name)
            data=path.read_bytes()
            require(digest(data)==rec['png'],name)
            with Image.open(io.BytesIO(data)) as im:
                require(im.size==(1440,1080) and im.mode in ('RGB','RGBA'),name)
                rgb=np.asarray(im)[:,:,:3].astype(np.int16)
            if phase=='normal':
                normal=rgb
                if normal_hash is None:
                    normal_hash=rec['png']
                require(normal_hash==rec['png'],('normal changed',tag))
            a=normal[318:354,472:490]
            b=rgb[318:354,472:490]
            same=dark(a)&dark(b)&(np.abs(a-b).max(axis=2)<=2)
            count=int(same.sum())
            spill=int(((grey(a)<118)&(grey(b)>190)).sum())
            frame=dict(sha256=rec['png'],brown=count,light_over_dark=spill,
                       cross=rgb[339,484:487].tolist())
            if tag=='event03':
                r5[phase]=rgb
            elif tag=='event04':
                yy,xx=np.where(np.abs(rgb-r5[phase]).max(axis=2)>2)
                frame['delta_pixels']=int(yy.size)
                if phase=='normal':
                    require(not yy.size,'open must match')
                else:
                    require(len(xx)>0 and xx.min()>=460 and xx.max()<600 and
                            yy.min()>=210 and yy.max()<395,'changes off the front eye')
                    frame['delta_bounds']=[int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)]
                if phase=='shut':
                    dy,dx=np.where(same)
                    frame['remaining']=[[int(x+472),int(y+318)] for x,y in zip(dx,dy,strict=True)]
                    require(max(max(z) for z in frame['cross'])<65,'skin gap')
            report['frames'][phase]=frame
        out[tag]=report
    f=[out[t]['frames'] for t in BATCHES]
    require([v['shut']['brown'] for v in f]==[4,201,4],'brown corner')
    require(f[2]['shut']['light_over_dark']<f[1]['shut']['light_over_dark']<f[0]['shut']['light_over_dark'],
            'hair intrusion')
    require(f[2]['half']['brown']<f[1]['half']['brown'],'half blink')
    return out
