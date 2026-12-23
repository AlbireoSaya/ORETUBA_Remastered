"""Per-card sampling, smooth tangent fits and foreground gate."""
from traces import *
MASKED={(195,1),(192,7),(193,5),(193,7),(984,1),(984,2),(1143,1)}
WEAK={(192,5),(192,6),(192,8),(193,6),(193,8),(195,3),(196,3),(197,3),(652,3)}
def validmax(scores):
    idx=np.flatnonzero(scores>.16)
    return (int(idx.min()),int(idx.max())) if len(idx) else (14,50)

def fit(r):
    s=r.s
    n=s.slot,s.i
    if s.slot==683:
        z=first(s)
        if s.i==1:
            z[0,12:21,1]=2.46
            z[0,25:49,1]=2.13
            z[1,27:48,:3]=np.clip(z[1,27:48,:3]-np.array([0,.024,.025]),0.,1.)
        return z
    z=np.zeros((4,65,4))
    if n in MASKED or r.support<4:
        return z
    w=s.weight
    X=s.X
    j=np.arange(len(X))
    px=s.px
    a=r.valid.copy()
    # Limit the coloured restoration to the exposed parts of a parallel rim.
    # A crossing eyebrow or vertical rim of an eyeglass may win one or two
    # columns but will not have the adjacent similar depth of an eyelid.
    pos=(r.lower-r.old)/w
    a*=unit((pos+.04)/.265)*unit((1.90-pos)/.39)
    a*=unit(np.minimum(j-1.8,62.2-j)/1.6)
    a*=unit((blur(a,1.33)-.13)/.29)
    if n[0] in {485,486}:
        a*=unit((pos-.32)/.23)*unit((1.29-pos)/.33)
        a*=unit(np.minimum(j-10,55-j)/3.)
    if n in WEAK:a*=unit((blur(a,1.7)-.25)/.25)
    if a.sum()<2.5:return z
    # Bridge the location, never the opacity, behind occluding locks.
    ok=np.where(a>.10)[0]
    raw=np.interp(j,ok,r.old[ok])
    pred=blur(raw,2.35)
    err=abs(pred-r.old)
    a*=unit((.833*w-err)/(.395*w))
    conf=unit((a-.12)/.55)
    gap0=(r.lower-r.old)/w
    residual=np.interp(j,ok,gap0[ok])
    crest=blur(s.curve(X),1.31)-w*blur(np.clip(residual,.306,1.45),2.72)
    old=r.old*conf+crest*(1.-conf)
    exposed=unit(blur(a,1.28)*3.1)
    # A clean side of the line can carry a hard cast shadow. Sample the two
    # sides independently with no colour diffusion across strand boundaries.
    dw=r.reach
    hi=s.rgb(X,r.old-dw,9)
    lo=s.rgb(X,r.old+dw,9)
    mid=s.rgb(X,r.old,9)
    src=s.rgb(X,r.old,0)
    ok1=np.isfinite(hi).all(axis=1)&np.isfinite(lo).all(axis=1)&np.isfinite(src).all(axis=1)
    flank=unit((np.minimum(hi[:,0],lo[:,0])-132)/42)
    flank*=unit((np.minimum(hi[:,1],lo[:,1])-96)/46)
    a*=np.nan_to_num(ok1*flank)
    use=np.flatnonzero((a>.20)&(np.minimum(hi[:,0],lo[:,0])>155))
    if not len(use):return z
    def carry(rgb):
        return np.stack([np.interp(j,use,rgb[use,k]) for k in range(3)],axis=1)
    upper=carry(hi)/255
    lower=carry(lo)/255
    selected=np.where((a>.25)&(r.persist>10))[0]
    if len(selected):
        contrast=(.50*(hi+lo)-mid)[selected]
        ink=np.median(contrast,axis=0)/255
    else:ink=np.array([.094,.205,.167])
    ink=np.clip(ink,[.016,.125,.094],[.235,.336,.312])
    ink=.78*ink+.22*np.array([.095,.242,.207])
    # The stroke carries the pressure of the actual visible brush. Soft, small
    # background faces retain their finer pen and their original low contrast.
    reach=np.clip(.114*w+.821*px,1.37*px,3.28*px)
    xx=2.*grid(65)-1.
    lo_j,hi_j=validmax(a)
    lx=max(2.,min(13,lo_j-3.));hx=min(62.,max(51,hi_j+3.))
    arch=unit((j-lx)/7.)*unit((hx-j)/7.)
    if n in WEAK or (s.w/px<51 and r.weighted<9):
        arch*=.68
        reach*=.83
    # Ease into the eye's own angle of contact as it rolls. Retain more of
    # a high fold where the source line is well above a fine upper lash.
    offset=np.median(np.clip(pos[use],.415,1.21))
    gap=np.clip(.705+offset*.685,1.016,1.46)
    z[0,:,0]=old
    z[0,:,1]=dw*1.125
    z[0,:,2]=np.clip(a*1.43,0,1)
    z[0,:,3]=reach*(.86+.14*unit(1.-xx*xx))
    z[1,:,:3]=upper
    z[1,:,3]=w*(gap+.075*unit(1.-xx*xx))
    z[2,:,:3]=lower
    z[2,:,3]=.835
    z[3,:,:3]=ink
    z[3,:,3]=arch
    assert np.all(np.isfinite(z))
    return z

def make_guides(slots=None):
    stats=[]
    guides={}
    for k,r in all_ridges(slots):
        out=fit(r)
        guides.setdefault(k,[]).extend(np.round(out,5).ravel().tolist())
        stats.append(report(r)|dict(card=k,ink=round(float(out[3,:,3].max()),2),restore=int(np.count_nonzero(out[0,:,2]>.32))))
    return guides,stats
