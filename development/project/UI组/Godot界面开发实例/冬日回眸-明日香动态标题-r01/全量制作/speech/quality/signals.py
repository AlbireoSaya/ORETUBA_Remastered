"""Independent measurements in native screen pixels. No rendering, resampling or image output."""
import numpy as np
from frames import CAT,ROWS,P,ident,HELD,SPECIAL
from periphery import track,outer_edges
CIG=P/"mouth_extra/cigarettes.tsv"
PROTECTED={s[0]:list(map(float,s[1:])) for line in CIG.read_text("utf-8-sig").splitlines()
           if (s:=line.split()) and not s[0].startswith("#")}
PHASES=("rest","weak","half","peak")
def n3(v): return round(float(v),3)
def count(a):return int(np.count_nonzero(a))
def diff(a,b):return np.abs(a-b).max(axis=2)
def interp(v,frac):
    if np.isscalar(v):return np.full_like(frac,v)
    return np.interp(frac,np.linspace(0,1,len(v)),v)
def longest(mask):
    row_num=np.arange(1,len(mask)+1,dtype=np.int16)[:,None]
    return (row_num-np.maximum.accumulate(np.where(mask,0,row_num),axis=0)).max(axis=0)

class Field:
    def __init__(self,row,p,tag):
        vx,vy,w,h=row["roi"]; x,y,ww,hh=row["rect"]; sx,sy=row["scale"]
        cx,cy=row["states"][tag]["center"]
        X=x+.5*ww+(np.arange(w)+.5+vx-cx)/sx
        Y=(y+.5*hh+(np.arange(h)+.5+vy-cy)/sy)[:,None]
        if p.get("turn"):
            ox,oy,theta=p["turn"]
            c,s=np.cos(theta),np.sin(theta)
            X,Y=ox+c*(X-ox)+s*(Y-oy),oy-s*(X-ox)+c*(Y-oy)
        l,r=p["x"]; u=(X-l)/(r-l)
        upper=interp(p["upper"],u);lower=interp(p["lower"],u)
        top,bt=p.get("safe",(0,row.get("source_size",CAT[ident(row["id"])]["size"])[1]))
        top=interp(p.get("top",top),u);bt=interp(p.get("bottom",bt),u)
        gate=interp(p.get("gate",1),u)
        supported=(u>=0)&(u<=1)&(gate>.01)
        able=supported&(gate>=.35)
        if p.get("turn"):
            center=np.abs(Y-(upper+lower)*.5)*sy<1.2
            able=(able&center).any(axis=0)
            span_cols=((u>=0)&(u<=1)&center).any(axis=0)
        else:
            span_cols=(u>=0)&(u<=1)
        cols=np.flatnonzero(able if np.any(able) else span_cols)
        if not len(cols):cols=np.array([int(np.argmin(abs(u-.5)))%w])
        width=int(cols[-1]-cols[0]+1)
        core=able&(np.arange(w)>=cols[0]+.18*(width-1))&(np.arange(w)<=cols[-1]-.18*(width-1))
        if count(core)<2:core=np.isin(np.arange(w),cols)
        self.core=core; self.px=count(able); self.span=(r-l)*sx
        self.occlusion=1-self.px/max(1,count(span_cols))
        self.gap=float(p["gap"])*sy
        self.error=0.
        if row.get("actual_center") and tag!="art":
            j=len(p["upper"])//2
            dx=cx+(.5*(l+r)-x-.5*ww)*sx
            dy=cy+(.5*(p["upper"][j]+p["lower"][j])-y-.5*hh)*sy
            self.error=max(abs(dx-row["actual_center"][0]),abs(dy-row["actual_center"][1]))
        # The vertical search includes a margin for pre-painted teeth and moving lips.
        distance=(Y-.5*(upper+lower))*sy
        radius=np.maximum(np.maximum(0,lower-upper)*sy*.68,self.gap*.76)+1.8
        self.axis=distance
        self.local=(np.abs(distance)<=radius)&(Y>=top-.5/sy)&(Y<=bt+.5/sy)
        self.focus=self.local&core
        self.live=(Y>top)&(Y<bt)&supported
        self.arc=(u>=0)&(u<=1)&self.local
        self.ends=self.arc&((u<.07)|(u>.93))
        self.fringe=self.arc&((u<.16)|(u>.84))
        self.side=np.where(u<.5,-1,1)
        self.guard=np.zeros_like(self.live)
        k=ident(row["id"])
        if k in PROTECTED:
            xmax,ya,yb=PROTECTED[k]
            self.guard|=(X<=xmax)&(Y>=ya)&(Y<=yb)
        if p.get("protect"):
            ax,ay,aw,ah=p["protect"]
            self.guard|=(X>=ax)&(X<ax+aw)&(Y>=ay)&(Y<ay+ah)
        self.live&=~self.guard
        # Tolerate one display sample either side of the motion contour.
        padded=np.pad(self.live,1)
        self.outside=~np.logical_or.reduce([padded[i:i+h,j:j+w] for i in range(3) for j in range(3)])
        self.youtside=(Y<top-1.0/sy)|(Y>bt+1.0/sy)
        self.cut=bool(cols[0]<2 or cols[-1]>=w-2 or np.any(self.focus[[0,-1]]))

def features(rgb,f):
    # Exclude low-chroma skin, near-white enamel and common ochre contour tones.
    R,G,B=rgb.transpose(2,0,1)
    warm=warm_pixels(R,G,B)
    pale=(G>=157)&(B>=151)&(R-G<47)&(B-G>=-13)&(B<=R+39)
    dark=(G<123)&(R-G>14)&(B<141)
    cavity=warm&f.local
    a=cavity[:,f.core]; runs=longest(a)
    # Count a pale row between stronger red/dark rows above and below, within 2 px.
    edge=dark|warm
    around=edge&f.local
    above=np.zeros_like(edge);below=np.zeros_like(edge)
    above[1:]=around[:-1]; above[2:]|=around[:-2]
    below[:-1]=around[1:]; below[:-2]|=around[2:]
    bright=pale&f.focus
    island=bright&above&below
    # Skin-like gap crossing two separated strong marks, without counting white teeth.
    slit=(G>=161)&~pale&~warm&f.focus&above&below
    sep=(edge&f.local)[:,f.core]
    ink_runs=(sep[1:]&~sep[:-1]).sum(axis=0)+sep[0]
    gate=f.core
    return dict(run=n3(np.median(runs)),depth=n3(np.mean(runs)),red=count(a),
                cover=n3(np.mean(runs>=2)),wide=n3(np.mean(runs>=3)),
                pale=count(bright),bar=count(np.any(island,axis=0)),
                slit=count(np.any(slit,axis=0)),strata=count(ink_runs>=2),
                flank=count(cavity&f.fringe),inside=count(cavity&f.arc))

def inspect(row,p,data):
    uid=row["id"]; k=ident(uid); mouth=ROWS[k]["facial"]["mouth"]
    raw="mute" in data
    a,b=data["rest"],data["peak"]
    ref=data.get("end",a)
    voiced=diff(b,a); dynamic=np.maximum.reduce([diff(data[t],ref) for t in PHASES])
    active=dynamic>10
    states=row["states"]
    result=dict(id=uid,actor=row["actor"],view=row["mode"],voice=row["voice"],
                group="held" if k in HELD else "silent" if not row["voice"] else "special" if k in SPECIAL else "regular",
                shape=mouth.get("shape"),kind=p["kind"] if p else None,
                scale=n3(row["scale"][0]),mouth={t:n3(s["mouth"]) for t,s in states.items()},
                changed10=count(voiced>10),changed_exact=count(voiced),
                mute_exact=count(diff(ref,data["mute"])) if raw else None,
                end_rest=count(diff(ref,a)) if "end" in data else None,
                end_peak=count(diff(ref,b)) if "end" in data else None)
    result.update(control=check_states(row,p))
    if not p or not row["voice"]:
        result.update(motion=count(dynamic))
        result["critical"],result["hints"]=flag_result(result)
        result["flags"]=result["critical"]+result["hints"]
        return result
    f=Field(row,p,"rest")
    arts=Field(row,p,"art")
    by={t:features(d,arts if t=="art" else f) for t,d in data.items() if t!="mute"}
    core=count(f.core); rest=by["rest"]; peak=by["peak"]; orig=by.get("end",rest)
    grow=peak["depth"]-rest["depth"]
    gain=(peak["red"]-rest["red"])/core
    roll=[by[t]["depth"] for t in PHASES]
    # A new central bright ridge, relative to both controls, can show duplicated teeth.
    bar=(max(by[t]["bar"] for t in PHASES)-max(rest["bar"],orig["bar"]))/core
    pale=(max(by[t]["pale"] for t in PHASES)-max(orig["pale"],rest["pale"]))/core
    slit=(max(by[t]["slit"] for t in PHASES)-max(orig["slit"],rest["slit"]))/core
    extra=(max(by[t]["strata"] for t in PHASES)-max(orig["strata"],rest["strata"]))/core
    # Horizontal spread and column changes measured in the original display grid.
    ix=np.flatnonzero(np.any((voiced>10)&f.arc,axis=0))
    rim=np.flatnonzero(np.any(f.live,axis=0))
    pos=((ix[0]+ix[-1]-rim[0]-rim[-1])*.5 if ix.size and rim.size else 0)
    result.update(projection_error=n3(f.error),gap_px=n3(f.gap),width_px=n3(f.span),active_px=f.px,core_px=core,
                  occlusion=n3(f.occlusion),clipped=f.cut,features=by,
                  gain=n3(gain),growth=n3(grow),backstep=n3(max(0,-min(np.diff(roll)))),
                  new_bar=n3(bar),new_bright=n3(pale),new_slit=n3(slit),split=n3(extra),
                  shift=n3(pos),reach_cols=len(ix),corner=count(f.ends&active),
                  outside=count(f.outside&active),guard=count(f.guard&active),vertical=count(f.youtside&active),
                  focused=count((voiced>10)&f.focus),
                  phase_change=[count((diff(data[m],data[n])>10)&f.focus) for m,n in zip(PHASES,PHASES[1:])])
    result.update(alignment=alignment(data,f,row),**motion_edges(data,f),**enamel(data,f,p))
    result.update(**added_ink(a,b,f))
    result["external"]=track(row,p,data) or []
    result["outer_edges"]=outer_edges(row,p,data)
    result["critical"],result["hints"]=flag_result(result)
    result["flags"]=result["critical"]+result["hints"]
    return result

def alignment(data,f,row):
    """Registration check only. F2 breath differs. Use integral shifts, never interpolate pixels."""
    if "end" not in data:return None
    ref,src=data["end"],data["art"]
    movement=np.subtract(row["states"]["art"]["center"],row["states"]["end"]["center"])
    y,x=np.where(f.arc)
    if not x.size:return None
    a,b=movement.round().astype(int)
    good=(x+a>0)&(x+a+1<ref.shape[1])&(y+b>0)&(y+b+1<ref.shape[0])
    y,x=y[good],x[good]
    if not x.size:return None
    base=ref[y,x]
    opts=[]
    for dx in range(a-1,a+2):
        for dy in range(b-1,b+2):
            d=np.abs(base-src[y+dy,x+dx]).max(axis=1)
            opts.append((float(d.mean()),count(d>48),int(dx),int(dy)))
    mean,large,dx,dy=min(opts)
    return dict(best_offset=[dx,dy],mean=n3(mean),over48=large,coverage=n3(large/len(x)))

def motion_edges(data,f):
    """Look for columns where motion cuts off abruptly, or a corner moves at native scale."""
    ref=data.get("end",data["rest"])
    tags=PHASES
    changes=np.maximum.reduce([diff(data[t],ref) for t in tags])
    a=np.minimum(changes,255)
    around=f.live.copy()
    for axis in (0,1):
        for dr in (-1,1):around&=np.roll(f.live,dr,axis=axis)
    perimeter=f.live&~around
    boundary=(a>40)&perimeter
    seam=(a>80)&perimeter
    ys,xs=np.where(f.live)
    if not len(ys):return dict(edge40=0,edge80=0,edge_max=0,corner32=0,displacement=0.0,ragged=0,ragged_y=0.0,novel=0)
    # Inspect an endpoint ink mark. Exclude saturated highlight and beard below the local axis.
    endcols=f.ends | (f.fringe&(np.abs(f.axis)<2.0))
    def track(img):
        g=img[:,:,1]
        edge=(190-g).clip(0,160)*endcols*(np.abs(f.axis)<=3.5)
        confidence=edge.sum(axis=0)
        return (edge*f.axis).sum(axis=0)/np.maximum(1,confidence),confidence
    left,right=track(ref)
    move=[]
    novel=np.zeros_like(a,bool)
    orr,ogg,obb=ref.transpose(2,0,1)
    # A cool edge already present in the tooth painting is not a novel hue.
    blue=max(31,int((obb-orr)[f.arc].max(initial=0))+14)
    green=max(24,int((ogg-orr)[f.arc].max(initial=0))+14)
    for tag in tags:
        ar=data[tag]
        loc,conf=track(ar)
        valid=(right>=42)&(conf>=42)
        if np.any(valid):move.append(np.max(abs(loc[valid]-left[valid])))
        R,G,B=ar.transpose(2,0,1)
        novel|=f.arc&(diff(ar,ref)>30)&((B>R+blue)|(G>R+green)|((R>204)&(G<52))|((R>209)&(G-B>103)))
    # Difference of adjacent lip depths, evaluated on the displayed grid.
    # Step jumps along a naturally sloped feature are compared with its resting contour.
    def lengths(img):
        R,G,B=img.transpose(2,0,1)
        pigment=warm_pixels(R,G,B)&f.local
        return longest(pigment)
    active=f.core[1:]&f.core[:-1]
    jump=np.abs(np.diff(lengths(data["peak"])))-np.abs(np.diff(lengths(data["rest"])))
    return dict(edge40=count(boundary),edge80=count(seam),edge_max=int(a[perimeter].max(initial=0)),
                corner32=count((a>32)&f.ends),displacement=n3(max(move,default=0)),
                ragged=count(active&(jump>=3)),ragged_y=n3(jump[active].max(initial=0)),novel=count(novel))

def warm_pixels(R,G,B):
    return (((R-G>=49)&(B-G>=-17)&(G<=188))|((G<=86)&(R-G>=22)&(B-G>=-13)))&(R-B>=18)

def check_states(row,p):
    """The announced q is not evidence of movement. Check it separately from the pixels."""
    states=row["states"]
    if "mute" not in states:return []
    result=[]
    for t,state in states.items():
        active=bool(p) and row["voice"] and t in PHASES
        face=state.get("face",{})
        actual=float(state["mouth"])
        if abs(actual-(state["q"] if active else 0))>.001:result.append("state.q."+t)
        if t=="art":continue
        if abs(face.get("speech",0)-int(active))>.001:result.append("state.speech."+t)
        if p and not face.get("can_speak",False):result.append("state.inactive."+t)
        if p and face.get("speech_kind")!=p["kind"]:result.append("state.kind."+t)
        if p:
            src=row["id"] if p["kind"]=="cavity" else p.get("donor","")
            if face.get("speech_source","")!=src:result.append("state.source."+t)
    return result

def flag_result(z):
    hard=list(z["control"])
    if z["mute_exact"]:hard.append("mute_delta")
    if z["group"] in ("held","silent"):
        if z["motion"]:hard.append(z["group"]+"_motion")
        return hard,["hidden" if z["group"]=="held" else "no_track"]
    kind=z["kind"]
    if z["clipped"]:hard.append("roi_clipped")
    if z["projection_error"]>.7:hard.append("mapping")
    if kind in ("teeth","line") and z["end_rest"]:hard.append("rest_delta")
    if not z["changed_exact"]:hard.append("frozen")
    if z["guard"]:hard.append("protected")
    if z["outside"]:hard.append("outside")
    if z["vertical"]:hard.append("vertical")
    if not z["focused"]:hard.append("unfocused")
    q=z["features"]; r=q["rest"]; peak=q["peak"]
    hints=[]
    if peak["depth"]<1.1 or peak["cover"]<.25:
        hints.append("line_only" if z["changed10"] else "no_cavity")
    elif peak["depth"]<2.5 or peak["cover"]<.65:hints.append("thin")
    if z["growth"]<max(1.1,.14*peak["depth"]) and z["gain"]<max(1.2,.16*peak["depth"]):
        hints.append("pigment_overlap" if z["ink_depth"]>=2.0 and z["ink_cover"]>=.5 else "little_growth")
    if z["backstep"]>.7:hints.append("reverse")
    if z["phase_change"][-1]==0 or max(z["phase_change"][:2])==0:hints.append("step")
    if z["new_bar"]>=.25 and z["new_bright"]>=.25 and kind!="teeth":hints.append("added_bar")
    if z["new_slit"]>=.22 or (z["split"]>=.4 and kind!="teeth"):hints.append("two_edges")
    if kind=="teeth" and (z["new_bar"]>.62 or z["split"]>.65):hints.append("enamel")
    if abs(z["shift"])>max(1.6,.16*z["active_px"]) or z["displacement"]>1.7:hints.append("corners")
    if z["novel"]>=2:hints.append("color")
    if z["external"]:hints.append("external")
    if z["outer_edges"] and z["outer_edges"]["cool"]>=5:hints.append("cool_edge")
    if z["edge80"]>=7 or z["edge40"]>=12:hints.append("rim")
    if z["kind"]=="teeth" and z["dip"]>=2:hints.append("tooth_dip")
    if z["kind"]=="cavity" and z["tail"]>=2:hints.append("tail")
    if z["ragged"]>=2 or z["ragged_y"]>=5:hints.append("uneven")
    if z["active_px"]<8 or z["core_px"]<4 or z["occlusion"]>.38:hints.append("narrow")
    if z["alignment"] and z["alignment"]["mean"]>=18 and z["alignment"]["coverage"]>.14:hints.append("art_check")
    return hard,hints

def ridge(rgb,f):
    """Depth and top of the longest vertical run in each native column."""
    r,g,b=rgb.transpose(2,0,1)
    mask=warm_pixels(r,g,b)&f.arc
    num=np.arange(1,len(mask)+1,dtype=np.int16)[:,None]
    runs=num-np.maximum.accumulate(np.where(mask,0,num),axis=0)
    depth=runs.max(axis=0)
    low=runs.argmax(axis=0)
    high=low-depth+1
    return depth,high,low

def enamel(data,f,p):
    """Look for an abrupt concave dip in the upper margin of a newly exposed cavity."""
    d={}
    for tag in ("half","peak"):
        rgb=data[tag]; depth,top,_=ridge(rgb,f)
        valid=depth>=2
        rr,gg,bb=rgb.transpose(2,0,1)
        pale=(gg>=130)&(bb>=125)&(rr-gg<57)&(rr-bb<62)
        px=np.arange(len(top))
        crown=pale[np.maximum(0,top-1),px]|pale[np.maximum(0,top-2),px]
        radius=min(7,max(3,round(f.span*.18)))
        depths=[]
        for col in np.flatnonzero(f.core&valid&crown):
            L=top[valid&(px<col)&(px>=col-radius)]
            R=top[valid&(px>col)&(px<=col+radius)]
            if not L.size or not R.size:continue
            depths.append((int(top[col]-max(min(L),min(R))),int(col)))
        d[tag]=max(depths,default=(0,-1))
    peak,xc=max(d.values())
    # Depth change at lower corners in a compressed pause.
    rest,_,low=ridge(data["rest"],f)
    ends=np.flatnonzero((rest>=2)&np.any(f.arc,axis=0)&(f.axis[low,np.arange(len(low))]<max(5,f.gap*.24)))
    trail=0
    if ends.size>=6:
        a,b=ends[:3],ends[-3:]
        trail=max(0,int(low[a[0]]-min(low[a[1:]])),int(low[b[-1]]-min(low[b[:-1]])))
    return dict(dip=max(0,peak),dip_roi_x=xc,dip_half=max(0,d["half"][0]),dip_peak=max(0,d["peak"][0]),tail=trail)

def added_ink(rest,peak,f):
    """New dark red area relative to an already pigmented lip, independent of total warm-pixel count."""
    r,g,b=peak.transpose(2,0,1);r0,g0,b0=rest.transpose(2,0,1)
    # Relax the red contrast threshold in the deepest shadows, retaining only actual darkening.
    dark=((r-g>=15)&(r-b>=7)&(b-g>=-21)&(g<=177))
    fresh=dark&((g0-g>=15)|((r-g-(r0-g0)>=19)&(g0>g)))
    inner=(fresh&f.local)[:,f.core]
    lengths=longest(inner)
    return dict(ink_depth=n3(np.mean(lengths)),ink_cover=n3(np.mean(lengths>=2)),ink_pixels=count(inner))
