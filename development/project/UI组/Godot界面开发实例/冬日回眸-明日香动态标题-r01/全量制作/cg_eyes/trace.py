"""Measure original ink runs in an oriented eye window. No bitmap writes."""
from __future__ import annotations
import math
import numpy as np
from eligible import check


def sample(im, origin, angle, x, y):
    co,si=math.cos(angle),math.sin(angle)
    xp=np.floor(origin[0]+co*x-si*y).astype(int)
    yp=np.floor(origin[1]+si*x+co*y).astype(int)
    return im[yp.clip(0, im.shape[0]-1),xp.clip(0, im.shape[1]-1)].astype(float)


def grey(rgb):
    return rgb[...,0]*.47 + rgb[...,1]*.41 + rgb[...,2]*.12


def avg(x, r):
    if not r:
        return x
    pad=np.pad(x,[(0,0)]*(x.ndim-1)+[(r,r)],mode='edge')
    return np.mean(np.lib.stride_tricks.sliding_window_view(pad,2*r+1,axis=-1),axis=-1)


def path(score):
    """Dynamic programming with bounded slope around a smooth frame-local reference."""
    height,width=score.shape
    step=np.arange(-4,5)[:,None]
    row=np.arange(height)
    window=(row[None,:]+step).clip(0,height-1)
    loss=.077*np.abs(step)**1.36
    total=score[:,0]
    back=np.empty_like(score,dtype=np.int16)
    output=np.zeros(width,dtype=int)
    for j in range(1,width):
        options=total[window]-loss
        back[:,j]=window[options.argmax(axis=0),row]
        total=score[:,j]+options.max(axis=0)
    output[-1]=total.argmax()
    for j in range(width-1,0,-1):
        output[j-1]=back[output[j],j]
    return output


def outline(value, xx, yy, expect, sign):
    # value is the measured brightness, normalised to the local skin range.
    # The two passes prefer ink with brighter skin *outside* the aperture.
    def offset(v):
        return value[(np.arange(len(yy))+sign*v).clip(0,len(yy)-1)]
    dark=np.clip((.60-value)/.45,0.,1.)
    depth=np.clip((.65-offset(3))/.45,0.,1.)
    outside=.55*offset(-4)+.45*offset(-8)
    contrast=(outside-value).clip(0.,.86)
    front=avg(dark*.32+depth*.25+contrast*.85,1)
    deviation=yy[:,None]-expect[None,:]
    merit=front - (4.5 if sign==1 else 3.4)*deviation**2
    if sign==1:
        # Starting at deep iris colours when bangs fade into a lash causes
        # the upper boundary to slide. The dark first run is the better cue.
        merit-=.24*deviation
    else:
        merit+=.62*deviation
    merit[abs(deviation)>.34]=-90
    idx=path(merit)
    return yy[idx],front[idx,np.arange(len(xx))]


def interpolate(z,x,px):
    return np.interp(px,x,z)


def fit(im, actor, seed):
    cx,cy,w,h,deg,dx,rx,dy=seed
    a=math.radians(deg)
    origin=[cx,cy]
    check(w>=22 and h>=13 and rx>2 and abs(dx)<w*.39, seed)
    # Sample only XYZ measurement coordinates. The painting is never
    # transformed into a new texture. Coordinates refer to pixel centres.
    xx=np.linspace(-.54,.54,109)
    yy=np.linspace(-.79,.79,159)
    rgb=sample(im,origin,a,xx[None,:]*w,yy[:,None]*h)
    values=grey(rgb)
    ink,skin=np.percentile(values,[3,88])
    check(skin>ink+30,('low contrast',seed))
    basis=np.clip((values-ink)/(skin-ink),0,1.)
    u=np.minimum(abs(xx*2.),1.08)
    # The outer corner curls down. The lower, almost straight ink segment
    # is attached to the iris rather than the centre of the eye.
    rel=np.minimum(abs((xx-dx/w)*2),1.1)
    top0=-.447+.162*u**2+.155*u**5
    bot0=.485-.19*rel**4-.10*u**4
    top,top_q=outline(basis,xx,yy,top0,1)
    base,base_q=outline(basis,xx,yy,bot0,-1)
    center=(abs(xx)<.32)
    # Brow, hair tips and catchlights are not reliable fit samples. Infer a
    # quadratic arch from the strong central ink responses, then send outlying
    # points to the arch instead of extending the mask into hair.
    ok=(top_q>.46) & (abs(top-top0)<.185) & (abs(xx)<.433)
    trend=top0
    if ok.sum()>=16 and np.ptp(xx[ok])>.33:
        smooth=np.polyval(np.polyfit(xx[ok],top[ok],2),xx)
        trend=top0+np.clip(smooth-top0,-.12,.12)
    top=np.where((top_q<.30) | (abs(top-trend)>.155),trend,top)
    top=avg(top,2)
    # The detached lower stroke can end up to ~10% of an opening below
    # the iris. Retain the outermost ink crossing when the cheek is bright
    # on the outside. Long, unbroken side locks get no such preference.
    u0=abs(xx-dx/w)
    threshold=basis<.545
    lower=yy[:,None]
    bottom_band=(lower>bot0-.22) & (lower<bot0+.17) & (u0<rx/w+.092)
    exit_skin=avg(basis[(np.arange(len(yy))+5).clip(0,len(yy)-1)],1)
    tail=np.max(np.where(bottom_band & threshold & (exit_skin>.52),lower,-1.),axis=0)
    edge=np.maximum(base,tail)
    # A weak trace in the outer sclera follows the measured aperture.
    edge=np.where((base_q<.26)&(tail<0),bot0,edge)
    edge=np.minimum(edge,.652)
    edge=avg(edge,1)
    tweight=np.clip(.073*w+.025*h,2.6,.20*h)
    # Keep enough clearance at each tip for the antialias fringe and the
    # lower lashes, including the segments between adjacent shader samples.
    px=np.linspace(-.50,.50,17)
    t=np.interp(px,xx,top)
    b=np.interp(px,xx,edge)
    # Local conservative envelope, evaluated at all source columns.
    high=np.maximum(0,np.interp(xx,px,t)-top)
    low=np.maximum(0,edge-np.interp(xx,px,b))
    for j,x in enumerate(px):
        band=abs(xx-x)<.058
        t[j]-=min(.048,high[band].max())
        b[j]+=min(.078,low[band].max())
    t=t*h-max(.82,.018*h)
    b=b*h+max(1.1,.024*h)
    # The original artist's fine corners should taper even when the paint
    # fades into a dark lock of hair.
    b=np.maximum(t+.11*h,b)
    x2=(2*px)**2
    closed=np.clip(.182*h-.171*h*x2+.023*h*(px*dx/w),t+.042*h,b-.019*h)
    width=tweight*(1.19-.07*x2-.36*x2*x2)
    inner=np.minimum(t+width,b)
    pts=np.column_stack([px*w,t,inner,b,closed])
    # Iris radii describe the visible colour extent, not a replacement eye.
    ry=min(.475*h,max(.28*h,.5*(np.interp(dx,px*w,b)-np.interp(dx,px*w,inner))))
    return dict(actor=actor,origin=origin,angle=round(a,7),weight=round(float(tweight),2),
                iris=[round(float(v),2) for v in (dx,dy,rx,ry)],line=pts.round(2).tolist())


def diagnostics(im,e):
    """Numerical alignment on the source. Never simulate a rendered frame."""
    shape=np.array(e['line'],float)
    x=shape[:,0]
    span=x[-1]-x[0]
    check(len(x)==17 and span>0 and np.all(np.diff(x)>0),'knot spacing')
    check(np.all(shape[:,1]<=shape[:,2]) and np.all(shape[:,2]<=shape[:,3]),'inverted lid')
    check(np.all(shape[:,1]<=shape[:,4]) and np.all(shape[:,4]<=shape[:,3]),'seam outside')
    cheight=float(np.median(shape[5:12,3]-shape[5:12,1]))
    px=np.linspace(*x[[0,-1]],101)
    t,m,b,c=[np.interp(px,x,shape[:,j]) for j in range(1,5)]
    # These are actual source pixels, at expected upper/lower/full blink
    # positions, independent of the fit's adaptive sampling grid.
    dx,dy,rx,ry=e['iris']
    col=abs(px-dx)<.75*rx
    core=abs(px-.5*(x[0]+x[-1]))<.35*span
    stack=np.linspace(-.22,.22,41)[:,None]*cheight
    def probe(ys):
        return grey(sample(im,e['origin'],e['angle'],px[None,:],ys))
    apex=probe(t+stack)
    bottom=probe(b+stack)
    inner=probe(np.linspace(0.,1.,41)[:,None]*(b-t)+t)
    light=max(85.,float(np.percentile(bottom,85)))
    threshold=float(np.percentile(inner,6))*.58+.42*light
    sharp=(apex[20:27].min(axis=0)<threshold)
    dark=(bottom[6:21].min(axis=0)<threshold)
    pupil=inner[9:31,col]
    # Detached dark chips below the marked lower margin receive explicit
    # counters for triage, rather than hiding them inside a mean error.
    debris=(bottom[21:27].min(axis=0)<threshold)&(bottom[30:40].mean(axis=0)>threshold+20)
    inner_debris=(apex[14:20].min(axis=0)<threshold)&(apex[10:13].mean(axis=0)>threshold+20)
    return dict(ink=round(float(sharp[core].mean()),3),rim=round(float(dark[col].mean()),3),
                pupil=round(float((pupil<threshold+18).mean()),3),
                outside=int(debris[core].sum()),above=int(inner_debris[core].sum()),
                height=round(cheight,2),width=round(span,2))

