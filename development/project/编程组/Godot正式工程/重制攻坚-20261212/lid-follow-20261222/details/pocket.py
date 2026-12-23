"""Composite only the part of the pocket occluded by the open upper rim."""
from reference import *
from guides import GUIDES
from fringe import RUNS,sections
from restore import fit


def curve(lo,hi,z):
    a=np.clip((z-lo)/(hi-lo),0.,1.)
    return a*a*(3.-2.*a)


def colour(code):
    return np.frombuffer(bytes.fromhex(code),np.uint8).astype(float)


def outline(text,x,y):
    pts=np.array([tuple(map(float,v.split(','))) for v in text.split()])
    inside=np.zeros_like(x,dtype=bool)
    closest=np.full_like(x,np.inf)
    for (x0,y0),(x1,y1) in zip(pts,np.roll(pts,-1,axis=0)):
        a,b=x1-x0,y1-y0
        px,py=x-x0,y-y0
        if b:
            inside^=((y0>y)!=(y1>y))&(px<py*a/b)
        r=np.clip((px*a+py*b)/(a*a+b*b),0.,1.)
        closest=np.minimum(closest,(px-a*r)**2+(py-b*r)**2)
    return np.where(inside,1.,-1.)*np.sqrt(closest)


def tint(a,b,z):
    return a+(b-a)*np.asarray(z)[...,None]


def colour_stop(x,y,probes):
    points=[item.split(',') for item in probes.split()]
    light=np.zeros((*x.shape,3))
    total=np.zeros_like(x)
    # Fit light and blush separately at specified points in each orbital
    # pocket. The regularizer covers at most four native pixels at the stops.
    for sx,sy,hexcode in points:
        d=(x-float(sx))**2+.82*(y-float(sy))**2+14.
        w=d**(-1.18)
        light+=w[...,None]*colour(hexcode)
        total+=w
    return light/total[...,None]


def build(c):
    for i,(palette,region,probes) in enumerate(GUIDES[c.slot]):
        # No cheek, mouth, book, tears or facial contour outside this upper
        # arc. The original pixels remain authoritative above the open margin.
        x,y=c.x,c.y
        d=outline(region,x,y)
        s,q,b=c.eyes[i]
        bridge=c.slot in (994,1068,1070) or i==1 and c.slot in (776,777,933,935,996,997)
        gate=(d>(-30. if bridge else -21.))&(q>(-2.93 if bridge else -2.26))&(b<.28)&(s>-.21)&(s<1.22)
        assert gate.any()
        keep=np.flatnonzero(gate)
        old=c.before.reshape(-1,4)[keep].astype(float)
        local=c.origin[4:-4,4:-4].reshape(-1,3)[keep]
        x,y=x.flat[keep],y.flat[keep]
        s,q,b,d=(a.flat[keep] for a in (s,q,b,d))
        edge,core,body,shadow=map(colour,palette)
        pocket=colour_stop(x,y,probes)
        # The old lower plate has the original cheek light and reflected
        # highlights. Retain it below the area made visible by the fringe.
        # Measure distance from the secondary upper stroke rather than the
        # opening. The latter has a very different curvature at each canthus.
        centre,scale,axis,length,coeff,width,left_flow,right_flow,_=fit(c,i)
        centre=(centre*c.size/[800.,600.]-[c.left,c.top])*c.scale+c.shift-.5
        u=((x-centre[0])*axis[0]+(y-centre[1])*axis[1])/length
        delta=(-(x-centre[0])*axis[1]+(y-centre[1])*axis[0])-np.polynomial.polynomial.polyval(u,coeff)
        track=(1.-curve(.96,1.08,np.abs(u)))
        healed=curve(-1.2*width,-.24*width,delta)*track
        broad=np.maximum(curve(-1.55,1.05,d),curve(-20.,-13.,d)*healed)
        move=np.maximum(curve(-.38,.15,q),healed)
        active=broad*move*(1.-curve(-.57,.12,b))
        active*=curve(-.19,-.04,s)*(1.-curve(1.04,1.19,s))
        base=old[:,:3]
        new=pocket.copy()
        # Keep the local modulation of the source red, blue and green channels
        # at known bare skin. Never extend the open white, pupil or lash over it.
        known=curve(227.,247.,base[:,0])*curve(139.,179.,base[:,1])
        known*=1.-curve(16.,41.,np.linalg.norm(base-pocket,axis=1))
        new=tint(new,base,known*.45)
        healthy=curve(241.,253.,local[:,0])*curve(118.,170.,local[:,1])
        healthy*=curve(.8,2.,local[:,1]-local[:,2])
        healthy*=1.-curve(14.,29.,np.linalg.norm(local-pocket,axis=1))
        new=tint(new,local,.72*healthy*(1.-curve(-.05,.65,q)))
        if bridge:
            # Keep the independently drawn shadow between two locks. Follow
            # the original edge through the pen band instead of flattening it
            # into the colour of the lit part of the upper eyelid.
            ray=left_flow+(right_flow-left_flow)*curve(-.82,.91,u)
            slope=np.polynomial.polynomial.polyval(u,np.polynomial.polynomial.polyder(coeff))/length
            den=np.clip(axis[0]-ray*axis[1]-slope*(axis[1]+ray*axis[0]),.58,2.4)
            dy=(delta+1.95*width)/den
            outer=sampler(c.bangs,x-dy*ray+c.pad,y-dy+c.pad)
            depth=20. if c.slot in (933,935,1068,1070) else 12.
            skin=curve(206.,237.,outer[:,0])*curve(103.,139.,outer[:,1])
            skin*=(1.-curve(width*.52,depth,delta))*track
            skin*=curve(-2.15*width,-.95*width,delta)
            new=tint(new,outer,.94*skin)
        for distance,age,rgb in sections(c,i,x-1.82,y-3.45):
            # Preserve the shadow of the bang as a distinct, warmer facet.
            occlusion=curve(-2.4,1.5,distance)*(.23+.16*age)
            new=tint(new,shadow,occlusion)
        hair=np.zeros(len(x))
        for distance,age,rgb in sections(c,i,x,y):
            # One display sample can cover a whole narrow diagonal tip.
            # Integrate the two edges over the native source pixel size.
            half_sample=(.51 if c.slot==994 else .69 if bridge else .78)*float(c.scale[0])
            coverage=curve(-half_sample,half_sample,distance)
            hair=np.maximum(hair,coverage)
            pressure=.38 if c.slot in (994,996,997) else .65
            fibre=tint(rgb,edge,(1.-curve(-.7,2.15,distance))*age*pressure)
            new=tint(new,fibre,coverage)
        # Close a possible one-texel notch where the opaque root meets the
        # skin. Both the width and the two sides come from the source lock.
        root=(1.-curve(1.1,1.8,q))*curve(-19.,-2.,d)*hair
        root*=curve(-1.24*width,-.18*width,delta)*track
        active=np.maximum(active,root)
        active=np.maximum(active,curve(-1.75,1.05,d)*curve(-.36,.11,q)*(1.-curve(-.57,.12,b)))
        if bridge:
            # The same cross-section spans the whole former line. The first
            # and last unpainted samples stay on the original artwork.
            seam=track*curve(-29.,-20.,d)*curve(-1.91*width,-.44*width,delta)
            seam*=1.-curve(.02,.96,q)
            active=np.maximum(active,seam)
        # Merge into the lower, already calibrated part of this particular eye.
        fall=1.-curve(1.35,3.70,q)
        fall=np.maximum(fall,hair)
        if c.slot==977:
            # The temporal corners are near vertical on the two left eyes.
            # Continue the warm material behind the brush edge where the old
            # staircase used the dark hair pixels as a donor.
            temporal=(1.-curve(.02,.18,s)) if i%2==0 else curve(.82,.98,s)
            fall=np.maximum(fall,temporal)
        if c.slot in (996,997,1070):
            # Keep the original rim and the tear highlights on the lower edge.
            fall*=1.-curve(-1.35,-.53,b)
        amount=active*fall
        # On a transparent texel the atlas stores unassociated RGB. The
        # original zero RGB must not be darkened a second time on display.
        rgb_weight=amount
        if c.slot in (933,935,994,996,997,1070):
            rgb_weight=amount/np.maximum(np.maximum(1e-6,amount),old[:,3]/255.)
        out=tint(base,new,rgb_weight)
        # Alpha already limits the first edge. Do not multiply it twice,
        # which would leave a sliver of the old matte over a tapered point.
        partial=curve(-1.38*width,-.13*width,delta)*track*(1.-curve(.02,.68,q))
        out=tint(out,new,curve(-20.,-14.,d)*partial)
        if bridge:
            out=tint(out,new,seam)
        alpha=np.maximum(old[:,3],255.*amount)
        buf=np.clip(np.rint(np.column_stack([out,alpha])),0,255).astype(np.uint8)
        c.raw.reshape(-1,4)[keep]=buf
        c.notes.append(dict(eye=i+1,locks=len(RUNS[c.slot,i]),touched=int(np.any(old!=buf,axis=1).sum()),
                            covered=int(np.count_nonzero(amount>.9))))
    return c
