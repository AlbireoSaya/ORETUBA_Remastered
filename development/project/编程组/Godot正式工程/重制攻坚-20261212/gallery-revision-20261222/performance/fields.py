"""Numerical visibility / source-coordinate lookup tables.
An RG pair is a signed donor vector, in 1/4 units of the calibrated plate.
Channels never contain art, alpha cut-outs of the game art, or sampled colours.
"""
from pathlib import Path
import hashlib
import json
import zlib
import numpy as np
from PIL import Image
import contours as c

ROOT = next(p for p in Path(__file__).resolve().parents if (p/'Galgame.md').is_file())
DATA = ROOT/'成品/我们没有翅膀 重制版/formal_data'
CATALOG = json.loads((DATA/'gallery-catalog/index.json').read_bytes())['pictures']


def plate(digest):
    [entry] = [r['image'] for r in CATALOG if r['image']['sha256'] == digest]
    source = DATA / entry['file']
    assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
    with Image.open(source) as im:
        assert im.mode in ('RGB','RGBA')
        return np.asarray(im,dtype=np.float32)[...,:3]


def polygon(shape, text):
    xy = np.array([[float(q) for q in v.split(',')] for v in text.split()])
    a,b=xy,np.roll(xy,1,axis=0)
    result = np.zeros(shape,dtype=bool)
    for iy in range(shape[0]):
        y=iy+.5
        i=(a[:,1]>y)!=(b[:,1]>y)
        x=a[i,0]+(b[i,0]-a[i,0])*(y-a[i,1])/(b[i,1]-a[i,1])
        for start,end in np.rint(np.sort(x)).astype(int).reshape(-1,2):
            result[iy,max(0,start):max(0,end)]=True
    return result


def region(shape, outline, gaps=()):
    mask=polygon(shape,outline)
    for gap in gaps: mask &= ~polygon(shape,gap)
    return mask


def expand(a, n=1):
    h,w=a.shape
    for _ in range(n):
        p=np.pad(a,1,mode='edge')
        a=(p[:h,1:w+1]|p[1:h+1,:w]|p[2:,1:w+1]|p[1:h+1,2:]|a)
    return a


def blur(x):
    y=np.pad(x.astype(np.float32),1,mode='edge')
    y=.25*(y[:,2:]+2*y[:,1:-1]+y[:,:-2])
    return .25*(y[2:]+2*y[1:-1]+y[:-2])


def veil(mask, margin=0):
    # Slight overscan on painted outlines. The original UVs stay continuous.
    if margin>0: mask=expand(mask,margin)
    return np.clip(1.33*blur(mask)-.07,0,1)*255


def project(target, reach):
    # Propagate the nearest original coordinate only inside a thin band.
    # Never copy or synthesize RGB pixels. No table access can leave the sheet.
    h,w=target.shape
    stride=w+2
    padded=np.pad(target,1)
    carrier=np.arange(padded.size,dtype=np.int32)
    dst=np.where(padded.ravel(),carrier,-1)
    bound=np.zeros_like(padded,dtype=bool)
    bound[1:-1,1:-1]=True
    dst[~bound.ravel()]=-2
    dirs=np.array([1,-1,stride,-stride,stride+1,-stride-1,stride-1,1-stride],dtype=np.int32)
    edge=np.flatnonzero((expand(padded)&~padded&bound).ravel())
    for _ in range(reach):
        if not len(edge): break
        donors=dst[edge[:,None]+dirs]
        dx=donors%stride-(edge%stride)[:,None]
        dy=donors//stride-(edge//stride)[:,None]
        d=np.where(donors<0,10**8,dx*dx+dy*dy)
        dst[edge]=donors[np.arange(len(edge)),np.argmin(d,axis=1)]
        reach_next=(edge[:,None]+dirs).ravel()
        edge=np.unique(reach_next[dst[reach_next]==-1])
    inside=(dst>=0)
    dst=np.where(inside,dst,carrier)
    vec=np.stack((dst%stride-carrier%stride,dst//stride-carrier//stride),axis=1)
    vec=vec.reshape(h+2,w+2,2)[1:-1,1:-1,:]
    return vec.astype(np.float32),inside.reshape(padded.shape)[1:-1,1:-1]


def encode(field):
    return np.clip(np.rint(128+field*4.),0,255).astype(np.uint8)


def transition(mask, width, overscan):
    # Keep exact UVs across the near figure and share the motion with the
    # contact strip on the farther figure. No exposed finger / fringe splice.
    d,known=project(expand(mask,overscan),width+1)
    z=np.clip(np.sqrt(np.sum(d*d,axis=2))/float(width),0,1)
    weight=known*(1.-z*z*(3.-2.*z))
    table=np.zeros((*mask.shape,4),dtype=np.uint8)
    table[...,2]=np.rint(weight*255)
    table[...,3]=255
    return table


def stance():
    sh=(600,800)
    mask=region(sh,c.MIY04,c.MIY04_GAPS)
    return transition(mask,10,3)


def live():
    sh=(600,800)
    mask=region(sh,c.MIY55,c.MIY55_GAPS)
    return transition(mask,36,5)


def rise():
    im=plate('13fe79c6f1a99a8891562af03e6ec9f7a3213b84923e7a8783ce8ff0278b901f')
    sh=im.shape[:2]
    assert sh==(725,967)
    y,x=np.indices(sh)
    mask=region(sh,c.YY71,c.YY71_GAPS)
    # Hair tips are lighter and cooler than the shaft behind them.
    r,g,b=im.transpose(2,0,1)
    hair=((g>.35*r)&(b>83)&(g>48))
    select=(x>=313)&(x<690)&(y<324)&((y<261)|(x<409)|(x>580))
    mask[select]=hair[select]
    table=transition(mask,32,5)
    table[...,3]=veil(mask,2)
    return table


def ease(a,b,v):
    q=np.clip((v-a)/(b-a),0.,1.)
    return q*q*(3.-2.*q)


def aloft():
    # Vertex skin for the existing 161 x 121 mesh. A foreground contact is
    # carried by both adjoining poses. No samples of concealed colours have
    # to be invented at a radio, shoe/ankle or hair/coat intersection.
    shape=(600,800)
    masks=[region(shape,q,c.YY01_GAPS.get(i,())) for i,q in enumerate(c.YY01)]
    cast=np.logical_or.reduce(masks)
    transfer,known=project(expand(cast,4),42)
    distance=np.sqrt(np.sum(transfer*transfer,axis=2))
    support=known*(1.-ease(0,40,distance))
    for _ in range(15):
        support=blur(support)
    # A continuous skin across the two seated pairs. The middle passenger,
    # grip and radio share one rigid plateau. The steepest slope lies in
    # unlabeled sky or in the loose fabric between faces.
    y,x=np.mgrid[:600,:800]
    lower=ease(140.,218.,y)*ease(78.,157.,x)
    right=1.-(1.-ease(501.,603.,x))*(1.-ease(135.,246.,y))
    left_lip=ease(240.+73.*ease(331.,455.,y),276.+85.*ease(349.,455.,y),x)
    right_lip=ease(371.+17.*ease(97.,198.,y),417.+51.*ease(97.,198.,y),x)
    centre=left_lip*(1.-right_lip)
    mass=np.stack(((1.-left_lip)*(1.-lower),right_lip*(1.-right),
                   centre,(1.-left_lip)*lower,right_lip*right),axis=2)
    assert np.max(np.abs(mass.sum(axis=2)-1.))<1.e-5
    # Hold the island, including the lower cliffs and recognisable houses.
    # The roof meets the rear trouser leg; the short transition there follows
    # the overlap. The foreground boot stays on the outside of this gradient.
    island=(ease(364.,405.,x)*ease(289.,355.,y)
            + (1.-ease(364.,405.,x))*ease(377.,418.,y))
    island*=ease(290.,337.,x)*(1.-ease(430.,507.,x))
    support*=1.-island
    mass*=support[...,None]
    plane=np.rint(np.clip(mass,0.,1.)*255.).astype(np.uint8)
    # Pad grid by one sample so the independent OTA origin can be accessed
    # with linear filtering. The two panels hold five scalar bone weights.
    plane=np.pad(plane,((0,6),(0,6),(0,0)),mode='edge')[::5,::5]
    assert plane.shape==(122,162,5)
    second=np.zeros_like(plane[:,:,:4])
    second[...,0]=plane[...,4]
    return np.concatenate((plane[:,:,:4],second),axis=0)


def make(name):
    table=globals()[name]()
    assert table.dtype==np.uint8
    h,w,_=table.shape
    return w,h,zlib.compress(table.tobytes(),9)


if __name__=='__main__':
    for group in ['stance','rise','aloft','live']:
        w,h,data=make(group)
        print(group,w,h,len(data),hashlib.sha256(data).hexdigest())
