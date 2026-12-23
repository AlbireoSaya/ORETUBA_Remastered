"""A dark crease and an opaque lock need different contrast tests."""
from weft import *

def shader(s):
    start=s.index('        float fine=1.-smoothstep(')
    end=s.index('        colour=mix(colour,restored,old*strength);',start)
    return s[:start]+"""        // Require agreement between independent banks before removing
        // a strong stroke. A single dark centre can have more contrast
        // than either flank, so a raw RGB distance rejects the wrong pixels.
        float same=1.-smoothstep(.11,.39,mismatch);
        float under=smoothstep(.34,.77,min(high.r,low.r));
        float tint=smoothstep(.20,.47,original.r);
        float supported=max(same,.78*under);
        float p0=.405+.38*max(tint,supported);
        float p1=.722+.44*max(tint,supported);
        float fine=1.-smoothstep(p0,p1,collision);
        fine*=1.-smoothstep(.267,.483,original.g-restored.g);
        float delta=restored.r-original.r;
        float belongs=1.-smoothstep(.32+.188*same+.128*tint,.572+.208*same+.126*tint,delta);
        float shade=smoothstep(.17,.69,restored.r);
        float light=smoothstep(.063,.214,original.g-restored.g);
        float narrow=1.-smoothstep(.612,1.21,abs(dist));
        float old=path.z*start*narrow*layer*fine*belongs;
        float strength=mix(.968,1.,shade);
        old*=1.-light*split*.59;
"""+s[end:]

# All positions measured on the 100% wide-box receipts. Reprojecting through
# the card's chart also registers the same art with shifted narrative crops.
ARC={
 (491,1):([(33,207),(48,181),(65,162),(82,151),(99,143),(121,136),(140,132),(161,130),(179,131),(195,134),(211,139),(219,143)],4.54),
 (491,2):([(37,182),(50,169),(73,153),(95,143),(119,136),(141,133),(160,132),(181,133),(200,138),(219,146),(236,158)],4.47),
 (654,1):([(51,178),(69,161),(88,147),(103,140),(119,136),(132,135),(145,135),(160,138),(174,143),(190,151),(202,159)],4.37),
 (656,1):([(53,176),(70,157),(87,145),(103,138),(116,135),(133,133.6),(151,134.6),(167,138),(184,145),(196,152)],4.44),
 (615,1):([(54,186),(67,172),(82,161),(102,150),(120,143),(137,138),(152,136),(169,136),(186,139),(204,145),(220,152)],3.95),
 (1143,2):([(71,101),(84,102),(95,105),(107,111),(118,119),(129,132),(136,145),(141,159),(142,173)],3.18),
 (1111,1):([(53,141),(66,135),(81,130),(95,129),(109,130),(122,132),(139,138),(151,145),(163,157),(172,171)],3.9),
}
@lru_cache(None)
def registered(slot,i):
    return Shot(T/'qa/gallery08a/lids',eye(slot,i).tag,i)
def tune(s,z):
    n=s.slot,s.i
    if n not in ARC:return z
    if not np.any(z[3,:,3]):return z
    anchors,width=ARC[n]
    ref=registered(*n)
    x,y=ref.reverse(*np.array(anchors).T)
    # Angles and origins may differ between motion cards.
    if ref.card_id!=s.card_id:
        xx,yy=ref.forward(x,y)
        x,y=s.reverse(xx+ref.bx-s.bx,yy+ref.by-s.by)
        if max(x)<s.lo or min(x)>s.hi:return z
    assert np.all(np.diff(x)>0),n
    j=s.X
    px=s.px
    # Extend linearly for just one pixel of antialiasing.
    curve=np.interp(j,x,y)
    u=unit((j-x[0]+1.48*px)/(2.39*px))*unit((x[-1]-j+1.48*px)/(2.39*px))
    a=z[0,:,0]
    follow=unit((2.74*px-abs(a-curve))/(1.99*px))
    blend=follow*z[0,:,2]*.43
    z[0,:,0]=np.where(u>.05,blend*a+(1.-blend)*curve,a)
    z[0,:,1]=width*px
    z[0,:,2]=u
    # Re-evaluate the strand direction along each directly measured line.
    d=np.gradient(z[0,:,0],j)
    old=z[2,:,1]/np.maximum(.44,z[2,:,2])
    stretch=np.maximum(.62,1.-old*d)
    z[2,:,1]=old/stretch
    z[2,:,2]=1./stretch
    return z
def run(rev):
    import donor
    from build import make
    guides=read(G/'r05/guides.json')
    stats=read(G/'r05/registration.json')
    for k,body in guides.items():
        if active[k] not in {n for n,i in ARC}:continue
        entries=np.array(body).reshape(-1,4,65,4)
        for i,e in enumerate(entries,1):
            tune(shot(k,i),e)
        guides[k]=entries.round(5).ravel().tolist()
    for info in stats:
        k=info['card'];i=info['eye']
        z=np.array(guides[k]).reshape(-1,4,65,4)[i-1]
        info.update(restore=int(np.count_nonzero(z[0,:,2]>.32)))
    make(rev,guides,stats,donor.changes())
