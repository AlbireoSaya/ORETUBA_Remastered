"""Look for moving external materials even when they fall inside a permissive deformation mask."""
import numpy as np

PHASES=("rest","weak","half","peak")

def materials(image):
    r,g,b=image.transpose(2,0,1)
    # Cool cloth, ink, ash and dark brown hair. Require an extended column in the unvoiced drawing.
    cold=(((b>=r+11)&(g<160))|((g>=r+15)&(r<148))|((r<51)&(g<55)&(b>=g-6)&(r-g<=10)))
    ink=((r<=140)&(g<=126)&(b<=156)&(r-g<32)&(r-b<46))
    hair=((r<=120)&(g<=103)&(b<=110)&(r-g<49)&(g-b<=28))
    # Pale material such as a glove or cigarette, away from the actual mouth.
    pale=(np.minimum(np.minimum(r,g),b)>=198)&(b>=g-6)&(r-b<18)
    return cold, (ink|hair|cold), pale

def runs(mask,n):
    # First fully occupied n-pixel segment per column. A single gap is tolerated in longer segments.
    y,x=mask.shape
    padded=np.pad(mask,((1,n-1),(0,0)),constant_values=0)
    cs=np.cumsum(padded,axis=0,dtype=np.int16)
    return mask&((cs[n:]-cs[:-n])>=n-(n>=5))

def start(mask,allowed):
    good=mask&allowed
    return np.where(good.any(axis=0),good.argmax(axis=0),len(mask))

def track(row,p,data):
    if p is None or not row["voice"] or "end" not in data:return None
    base=data["end"]
    x1,y1,w,h=row["roi"]; rx,ry,rw,rh=row["rect"]; sx,sy=row["scale"]
    x,y=row["center"]; ax=x-x1-(rx+rw/2)*sx;ay=y-y1-(ry+rh/2)*sy
    ux=(np.arange(w)+.5-ax)/sx
    left,right=p["x"]; frac=(ux-left)/(right-left)
    inside=(frac>=-.08)&(frac<=1.08)
    def edge(line):
        if not p.get("turn"):return ay+np.interp(frac,np.linspace(0,1,len(line)),line)*sy
        cx,cy,theta=p["turn"]
        xx=np.linspace(left,right,len(line))-cx
        yy=np.asarray(line)-cy
        xw=cx+np.cos(theta)*xx-np.sin(theta)*yy
        yw=cy+np.sin(theta)*xx+np.cos(theta)*yy
        order=np.argsort(xw)
        return ay+np.interp(ux,xw[order],yw[order])*sy
    bounds=(edge(p["lower"]),h-edge(p["upper"]))
    depth=max(8,min(42,round(p["gap"]*sy*.9)+2))
    axis=np.arange(h)[:,None]
    delta={t:np.abs(data[t]-base).max(axis=2) for t in PHASES}
    bright=np.maximum.reduce(list(delta.values()))>=22
    # Search across the ENTIRE observed aperture and its surroundings, never the declared safe/gate masks.
    old=materials(base)
    new={t:materials(data[t]) for t in PHASES if np.any(delta[t]>=22)}
    found=[]
    for kind,n,dist in ((0,4,.0),(1,6,1.0),(2,6,2.0)):
        if np.count_nonzero(old[kind]&inside)<n*2:continue
        for side,limit in enumerate(bounds):
            def orient(a):return a[::-1] if side else a
            initial=orient(old[kind])
            # The material must extend outwards from the original drawn lip.
            eligible=inside&(axis+.5>=limit+dist)
            if not np.any(eligible&initial&orient(bright)):continue
            orig=start(runs(initial,n),eligible)
            near=(orig<h-n)&(orig<limit+depth+4)
            if not np.any(near):continue
            for tag,masks in new.items():
                mask=orient(masks[kind])
                span=near&(axis>=orig-depth)&(axis<=orig+depth)&(axis+.5>=limit-depth)
                post=start(runs(mask,n),span)
                valid=near&(post<h-n)
                # Check the moving band actually changed in the capture.
                lo=np.minimum(orig,post);hi=np.maximum(orig,post)
                changed=(orient(delta[tag])>=22)&(axis>=lo-1)&(axis<=hi+1)
                strength=changed.sum(axis=0)
                # A material which was already present before the animated input should be stationary.
                # Reject a jump to an unrelated dark patch, e.g. the other lip in a wide-open mouth.
                band=(axis>=lo)&(axis<=hi+1)
                backed=np.where((post<orig)[None,:],mask,initial)
                chain=(band&backed).sum(axis=0)>=.7*band.sum(axis=0)
                good=valid&(strength>=1)&(orig!=post)&chain
                for sign in (-1,1):
                    source=(post-orig)*sign
                    active=good&(source>0)
                    if not np.any(active):continue
                    groups=np.split(np.flatnonzero(active),np.flatnonzero(np.diff(np.flatnonzero(active))>1)+1)
                    for block in groups:
                        dx=len(block);shift=source[block]
                        if dx<2 or shift.sum()<4:continue
                        if int(shift.max())<2 and (kind!=0 or dx<5):continue
                        mark=int(block[np.argmax(shift)])
                        npx=int(np.sum(np.minimum(shift,strength[block])))
                        if npx<4:continue
                        found.append(dict(material=("cool","dark","pale")[kind],side=("below","above")[side],
                                          phase=tag,pixels=npx,columns=dx,peak=int(shift.max())*sign*(-1 if side else 1),
                                          x=int(x1+mark),y=int(y1+(h-1-orig[mark] if side else orig[mark]))))
    if not found:return []
    best={}
    for m in sorted(found,key=lambda z:(z["pixels"],abs(z["peak"]),z["columns"]),reverse=True):
        best.setdefault((m["material"],m["side"]),m)
    return list(best.values())

def outer_edges(row,p,data):
    """Strong gradients on the original, outside the original lip, independent of the shader guard."""
    if not p or "end" not in data or not row["voice"]:return None
    pixels=data["end"];h,w=pixels.shape[:2]
    x0,y0,_,_=row["roi"];x,y,ww,hh=row["rect"];sx,sy=row["scale"];ox,oy=row["center"]
    X=x+ww*.5+(np.arange(w)+.5+x0-ox)/sx
    Y=y+hh*.5+(np.arange(h)[:,None]+.5+y0-oy)/sy
    if p.get("turn"):
        a,b,t=p["turn"]
        X,Y=a+np.cos(t)*(X-a)+np.sin(t)*(Y-b),b-np.sin(t)*(X-a)+np.cos(t)*(Y-b)
    fraction=(X-p["x"][0])/(p["x"][1]-p["x"][0])
    bound=lambda points:np.interp(fraction,np.linspace(0,1,len(points)),points)
    margin=np.maximum(Y-bound(p["lower"]),bound(p["upper"])-Y)*sy
    delta=np.maximum.reduce([np.abs(data[tag]-pixels).max(axis=2) for tag in PHASES])
    changed=delta>=30
    material=materials(pixels)
    combined=np.zeros_like(changed)
    for axis in (0,1):
        grad=np.abs(np.diff(pixels,axis=axis)).max(axis=2)
        projected=np.pad(grad,((0,1),(0,0)) if axis==0 else ((0,0),(0,1)))
        combined|=(np.maximum(np.roll(projected,1,axis=axis),projected)>=65)&changed&(margin>2.5)
    # Keep an independent, exact count for the lower cool material in each displayed tile.
    cold_lower=material[0]&(np.arange(h)[:,None]>h*.5+3)
    visible=material[0]&combined
    maxpos=None
    if np.any(visible):
        j,i=np.unravel_index(np.argmax(delta*visible),visible.shape)
        maxpos=[int(x0+i),int(y0+j)]
    return dict(cool=int(visible.sum()),dark=int((material[1]&combined).sum()),
                cold_lower=int(cold_lower.sum()),cold_lower_moved=int(np.count_nonzero(delta[cold_lower])),
                cold_lower_max=int(delta[cold_lower].max(initial=0)),
                pale=int((material[2]&combined).sum()),all=int(combined.sum()),cool_pos=maxpos)
