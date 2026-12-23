"""Register a protected eyebrow seam on each approved open/closed pair.
Uses transient numerical measurements only. Never creates or edits artwork."""
import sys
from pathlib import Path
from functools import lru_cache
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
SP=HERE.parents[1]
sys.path.insert(0,str(SP/'profile'))
from sources import ROWS,CAT,read_box,BASE,digest,load,compact
K=49
U=np.linspace(-.12,1.12,K)
V=np.linspace(-.54,1.46,101)
XI=np.arange(K)
def smooth(a,n=2):
    for i in range(n):
        q=np.pad(a,1,mode='edge')
        a=(q[2:]+q[:-2]+2*q[1:-1])*.25
    return a

def shift(a,dy):
    return a[np.clip(np.arange(len(a))+dy,0,len(a)-1)]

def seam(cost, slope=.035,radius=3):
    """Shortest path, continuous enough to separate a brow from its lashes."""
    n,m=cost.shape
    row=np.arange(n)
    off=np.arange(-radius,radius+1)
    join=(row[:,None]+off[None,:]).clip(0,n-1)
    step=slope*off*off
    path=np.empty((m,n),dtype=np.int32)
    best=cost[:,0]
    for i in range(1,m):
        trial=best[join]+step
        back=trial.argmin(axis=1)
        path[i]=join[row,back]
        best=cost[:,i]+trial[row,back]
    pts=np.empty(m,dtype=np.int32)
    pts[-1]=best.argmin()
    for i in range(m-1,0,-1):
        pts[i-1]=path[i,pts[i]]
    return pts

def around(y,values):
    return values[np.rint((y+.54)*50).astype(int).clip(0,100),XI]

def records(k):
    return [e for e in ROWS[k]['facial']['eyes'] if e.get('visible')]

@lru_cache(maxsize=20)
def read(k):
    r=np.array([e['rect'] for e in records(k)])
    wh=np.asarray(CAT[k]['size'])
    p0=np.maximum(0,np.floor((r[:,:2]-r[:,2:]*[.6,1.0]).min(axis=0)).astype(int))
    p1=np.minimum(wh,np.ceil((r[:,:2]+r[:,2:]*[1.6,2.0]).max(axis=0)).astype(int))
    rgb=read_box(k,(*p0,*p1))
    return p0,rgb[:,:,:3].astype(float)@[.48,.46,.06]

def sample(k,xx,yy):
    (x0,y0),a=read(k)
    x=np.clip(xx-x0-.5,0,a.shape[1]-1.001)
    y=np.clip(yy-y0-.5,0,a.shape[0]-1.001)
    i,j=x.astype(int),y.astype(int)
    u=a[j,i]*(i+1-x)+a[j,i+1]*(x-i)
    v=a[j+1,i]*(i+1-x)+a[j+1,i+1]*(x-i)
    return u*(j+1-y)+v*(y-j)

def fit(k,side,e,pair):
    d=pair[0][9:]
    x,y,w,h=e['rect']
    sc,dx,dy=pair[1:4]
    xx=x+w*U[None,:]; yy=y+h*V[:,None]
    a=sample(k,xx,yy)
    b=sample(d,xx*sc+dx,yy*sc+dy)
    ink=np.clip((168-a)/127.,0,1)
    peer=np.clip((168-b)/127.,0,1)
    hi=np.asarray(e['upper'])
    upper=np.interp(U,np.linspace(0,1,len(hi)),(hi-y)/h)
    closed=pair[4][side]
    # A broad dark region below the lid distinguishes it from a thin brow
    # and the highlights running across it. Use the traced local tilt.
    vv=V[:,None]
    x2=(U*2-1).clip(-1,1)
    high=smooth(upper,5)
    norm=np.clip(.025 + .32*x2*x2 - .06*x2,0,.46)
    guess=norm*.29+high*.71
    band=(ink+shift(ink,1)+shift(ink,2)+shift(ink,3)+shift(ink,4)+shift(ink,5))*.166667
    clear=1-(shift(ink,-1)+shift(ink,-2)+shift(ink,-3))*.33333
    cost=2.6*np.abs(vv-guess) - band*.84 - band*clear*.94 + .21*shift(ink,-1)
    cost+=.5*np.clip(np.abs(vv-guess)-.19,0,1)*15
    edge=V[seam(cost)]
    brush=smooth(edge,5)+.071
    brush=np.minimum(brush,np.maximum(.19,closed-.10))
    # Preserve the source until both images agree in the short band
    # directly above the upper lash. This keeps bangs and low eyebrows.
    diff=np.minimum(np.abs(a-b),112.)/112
    agree=diff*.50+(shift(diff,1)+shift(diff,-1))*.25
    window=np.minimum(edge-.05,high+.015)
    cost=np.abs(vv-window)*3.6+agree*1.25+np.maximum(0,vv-(edge-.035))*18
    handover=smooth(V[seam(cost,.028,4)],1)
    # In very wide eyes the old outline sometimes starts on a highlight.
    # A broad vertical run under a much lighter closed-painting sample is
    # strong evidence of exposed iris even above the stored upper bound.
    visible=(a < 115.) & (a+47.<b) & (band>.61)
    early=np.where(visible & (vv>guess-.27) & (vv<handover+.02),vv,10.).min(axis=0)
    ceiling=np.minimum(handover,early-.053)
    handover=np.minimum(handover,smooth(ceiling,2))
    # Find long narrow horizontal ink in the closed source near the raised
    # brow, separately from the downward, thicker resting lash.
    contrast=np.maximum(0,np.minimum(shift(b,5),shift(b,-5))-b)
    thin=np.clip((contrast-46)/118,0,1)*peer
    limit=min(.30,closed-.31)
    center=V[seam(np.abs(vv+.075)*.50-thin*1.7+np.maximum(0,vv-limit)*24,.017,3)]
    found=(around(center,thin)>.24)&(center<limit+.01)&(U>.00)&(U<1.)
    strong=bool(np.sum(found)>=7)
    center=smooth(center,1)
    if not strong: center[:]=-1.
    # Narrow high-contrast source eyebrows can descend below a previous
    # silhouette guard. They continue through gaps in the fringe; do not
    # replace the end of a frown just because the donated brow sits higher.
    left=np.maximum(0,np.minimum(shift(a,3),shift(a,-3))-a)
    mark=np.clip((left-34)/134,0,1)*ink
    ink_start=V[seam(.46*np.abs(vv+.085)-mark*1.6+np.maximum(0,vv-.19)*24,.017,3)]
    leading=(around(ink_start,mark)>.29)&(U>-.02)&(U<1.02)&(ink_start<.199)
    if sum(leading)>=8:
        there=np.flatnonzero(leading)
        band_y=np.interp(XI,there,ink_start[there])
        distance=np.min(np.abs(XI[:,None]-there[None,:]),axis=1)
        coverage=np.clip((8-distance)/5.,0,1)
        take=np.maximum(0.,np.minimum(.21,smooth(band_y,1)+.061-handover))*coverage
        handover=handover+take
    # A thick old lash hidden under a wide brow used to be read as the
    # thin brow itself. Recheck the first long ink run before preserving it.
    strong=(a<111.) & (a+38.<b)
    ink_run=(shift(ink,0)+shift(ink,1)+shift(ink,2)+shift(ink,3)+shift(ink,4))>.68*5
    dark_origin=np.where((vv>-.28)&(vv<.27)&strong&ink_run,vv,1.0).min(axis=0)
    fresh=np.minimum(handover,dark_origin-.052)
    patch=smooth(fresh,3)
    handover=np.minimum(handover,np.minimum(fresh+.036,patch+.003))
    # Extract the actual painted closed lash location in this column.
    low=np.maximum(.10,closed-.23)
    cost=np.abs(vv-closed)*2.8-(peer+.45*shift(peer,1)+.45*shift(peer,-1))*.56
    cost+=np.maximum(0,low-vv)*14
    rest=smooth(V[seam(cost,.025)],4)
    # The width of the transfer is local to each drawing. The closed
    # lash must fit, yet the lower outline of the original eye must not
    # survive. Preserve skin and all marks below the optical edge.
    measured=np.interp(U,np.linspace(0,1,len(e['lower'])),(np.array(e['lower'])-y)/h)
    max_v=min(1.66,1.0+max(.18,.258*w/h))
    seen=(vv>.55)&(vv<max_v)&(a<176)&(a+33.<b)
    tail=np.where(seen,vv,0).max(axis=0)
    floor=np.maximum(measured+.019,rest+.120)
    floor=np.maximum(floor,np.minimum(max_v,tail+.019))
    floor=np.maximum(np.minimum(floor,max_v),.76)
    floor=np.maximum(smooth(floor,2),floor-.044)
    floor=smooth(np.max(np.lib.stride_tricks.sliding_window_view(np.pad(floor,2,mode='edge'),5),axis=-1),2)+.044
    floor=np.maximum(floor,1.012)
    if k.startswith("kaz04") and side==0:
        floor=np.full_like(floor,1.45)
    if k in ("extra_kaz_013_v60","extra_kaz_016","extra_kaz_016_v1311") and side==0:
        floor=np.maximum(floor,1.24)
    # A low eyebrow on a different expression is above the closed
    # lash. Begin sampling just below that brow without thinning hair.
    cut=np.where(center>-.5,center+.061,-1.)
    skip=np.clip(cut-handover,0,np.maximum(0.,.53*(rest-handover-.1)))
    skip=np.minimum(.31,smooth(skip,4))
    # Isolated locks must not move the transfer boundary sharply through
    # the surrounding brow or eye. Restrict its slope at sub-column scale.
    a0=handover.copy()
    med=np.median(np.lib.stride_tricks.sliding_window_view(
        np.pad(a0,2,mode='edge'),5),axis=-1)
    joint=np.where(np.abs(a0-med)>.102,med,a0)
    handover=smooth(joint,3)
    handover=np.minimum(handover,smooth(rest-.102,2))
    handover=np.minimum(handover,brush-.024)
    # Keep the upper occlusion. When the unopened fringe coincides with
    # the donor fringe, no displacement in either direction is needed.
    match=around(handover,agree)
    straight=smooth(((around(handover,ink)>.46)&(match<.20)).astype(float),2)
    if d.startswith(('hiy','extra_hiy','extra_pre_hiy')) or (d.startswith(('aki','har')) and d.endswith('a')):
        skip*=0.
    else:
        skip*=np.clip(1.-.84*straight,0,1)
    handover=np.maximum(handover,-.305)
    # Units are thousandths of the current open eye rectangle height.
    return [np.round(v*1000).astype(int).tolist() for v in (handover,brush,skip,rest,floor)]

def generate(selection,pairs):
    rows={}
    for key in selection:
        if key not in pairs:
            continue
        k=key[9:];pair=pairs[key];r=ROWS[k]
        if r['facial'].get('occlusion')=='glasses' or '眼镜' in r['outfit']:continue
        assert CAT[k]['actor_id']==CAT[pair[0][9:]]['actor_id']
        eyes=records(k)
        assert len(eyes)==len(pair[4]) and all(e.get('blink') for e in eyes)
        rows[key]=[fit(k,side,e,pair) for side,e in enumerate(eyes)]
    # Ellipses only identify the neighborhood. The shader additionally
    # checks the real source colour; it never copies a whole lower iris.
    for key,rims in load(HERE/'tears.json').items():
        if key in rows:
            assert len(rows[key])==len(rims)==2
            rows[key]={'guides':rows[key],'tears':rims}
    return rows
