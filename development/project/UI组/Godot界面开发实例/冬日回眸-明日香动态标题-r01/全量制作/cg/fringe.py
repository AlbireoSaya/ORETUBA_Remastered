"""Infer short occluding bangs from ink crossing above each measured eyelid.
Only sample the approved source. Outputs are contour parameters, never pixels.
"""
import numpy as np


def strands(eye, image, axis, skin):
    # Pixel charts are the only inputs. The original title has scene-specific
    # outlines in skin.gdshaderinc, in a different coordinate system.
    if eye['style'] not in {0,21,22} or 'metric' not in eye:
        return []
    lo,hi=eye['lo'],eye['hi']
    size=eye['weight']
    xs=np.arange(lo,hi+.5)
    top=np.interp(xs,eye['knots'],np.asarray(eye['line'])[:,0])
    anchor=(np.asarray(eye['origin'])-eye.get('sheet_offset',[0,0]))*eye['metric']
    above=np.array([.26,.58,.96,1.48,2.13])*max(3.5,size)
    loc=np.stack([np.broadcast_to(xs,(len(above),len(xs))),top[None,:]-above[:,None]],axis=-1)
    src=np.rint(loc@axis+anchor).astype(int)
    h,w=image.shape[:2]
    rgb=image[src[:,:,1].clip(0,h-1),src[:,:,0].clip(0,w-1)]/255.
    dark=((skin-rgb)@np.array([.30,.51,.19])>.095) | ((skin-rgb).max(axis=2)>.21)
    # Require a cluster across the crease. An isolated brow or a horizontal
    # line of ink parallel to the eyelid cannot form a fringe.
    run=dark[0] & (dark[1]|dark[2]) & (dark[2:].sum(axis=0)>=2)
    if len(run)>3:
        run[1:-1] |= run[2:]&run[:-2]
    transitions=np.flatnonzero(np.diff(np.r_[False,run,False])).reshape(-1,2)
    entries=[]
    for j,k in transitions:
        width=k-j
        if width<max(2,size*.12) or width>.49*(hi-lo):
            continue
        mid=(j+k-1)*.5
        direction=0
        for ix in (3,4):
            span=dark[ix]
            center=int(round(mid))
            limit=int(max(4,size*1.2))
            begin,end=max(0,center-limit),min(len(span),center+limit+1)
            roots=np.flatnonzero(span[begin:end])+begin
            if not len(roots):
                continue
            near=int(roots[np.argmin(abs(roots-mid))])
            l,r=near,near
            while l>0 and span[l-1]: l-=1
            while r+1<len(span) and span[r+1]: r+=1
            direction+=np.clip((mid-(l+r)*.5)/above[ix],-.58,.58)*.5
        left=float(xs[j]-.52)
        right=float(xs[k-1]+.52)
        depth=min(max(width*1.31,size*.65),max(2.4*size,.19*(hi-lo)))
        tip=.5*(left+right)+direction*depth
        if j==0:
            tip=left
        elif k==len(xs):
            tip=right
        colour=np.median(rgb[:2,j:k,:].reshape(-1,3),axis=0)
        entries.append((width,[left,right,tip,depth,*colour]))
    return [np.round(mark,4).tolist() for _,mark in sorted(entries,reverse=True)[:5]]

