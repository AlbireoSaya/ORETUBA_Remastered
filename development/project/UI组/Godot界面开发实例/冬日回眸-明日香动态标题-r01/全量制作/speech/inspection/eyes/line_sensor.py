"""眼线检查。只在原档取色及测量实际屏幕值；不会写出任何图、蒙版或像素替换。"""
import math
import numpy as np
from audit import need, active
from eye_tips import face_side
from inspect_pixels import bilin

TITLES={"gap":"上下深线间出现亮隙","new_gap":"原眼底下方新增悬线","old_gap":"旧下睑仍在、上方已分开","seam":"新增浅深色边",
 "side":"眼角或发束局部变浅","upper":"眉发上段变浅","added_top":"眉眼间新增深笔","old_top":"原上睑深笔在合眼时保留",
 "cut":"瞳下平截或新下缘","strip":"肤色或颊红的横向台阶","needle":"单时点细尖或闪边","source":"原睁眼已有线条"}
def fl(x):return round(float(x),3)
def xy(x,y):return [fl(x),fl(y)]
def luma(q):return .27*q[...,0]+.60*q[...,1]+.13*q[...,2]
def tone(q):return q[...,0]-q[...,2]
def step(q,n=1):
    above=np.concatenate([q[:,:1].repeat(n,1),q[:,:-n]],axis=1)
    below=np.concatenate([q[:,n:],q[:,-1:].repeat(n,1)],axis=1)
    return above,below
def pair(q):
    return np.concatenate([q[:1],q[:-1]]),np.concatenate([q[1:],q[-1:]])
def local_min(q):
    a,b=step(q)
    return np.minimum(q,np.minimum(a,b))
def prepared(q):
    return np.minimum.accumulate(q,axis=1)
def topography(q):
    # Above every site, find dark pigment and a subsequent, brighter intervening pixel.
    above,_=step(q)
    ink=prepared(above)
    gap=np.maximum.accumulate(np.where(ink<134,above,0.0),axis=1)
    # Ignore the current dark pixel itself for the separating ridge.
    return gap
def track(prof,x,curve,base):
    arr=prof.get(curve,[])
    return (np.interp(x,np.linspace(0,1,len(arr)),arr).astype(np.float32) if len(arr)>1
        else np.full_like(x,base))

def sample_frame(c,key,t,i,x,y,rect):
    state=c.records[key][t][1]["eyes"]
    sx,sy=state["scale"];xx,yy=state["anchors"][i]
    x0,y0,w,h=rect
    return bilin(c.array(state),xx-state["roi"][0]+(x-(x0+.5*w))*sx,yy-state["roi"][1]+(y-(y0+.5*h))*sy)

def straight(mask,weight,tol=1,slant=0.):
    # Per frame and x take the strongest qualifying edge. Break the chain at a
    # gap or steep vertical discontinuity. Fit the resulting chord in the
    # captured coordinate system. Do not count the entire bounding box as ink.
    n,h,w=weight.shape
    score=weight.reshape(n,h,w) if mask is None else np.where(mask,weight,0)
    y=score.argmax(axis=1).astype(np.int32)
    xx=np.arange(w)
    val=score[np.arange(n)[:,None],y,xx]
    on=val>0
    before=np.concatenate([np.zeros((n,1),bool),on[:,:-1]],1)
    split=(np.abs(y-np.concatenate([y[:,:1],y[:,:-1]],1)-slant)>tol)
    begin=np.maximum.accumulate(np.where(~on|~before|split,xx,-1),axis=1)
    lengths=(xx-begin+1)*on
    sums=np.cumsum(val,axis=1)
    prior=np.take_along_axis(np.column_stack([np.zeros(n),sums]),begin,axis=1)
    total=np.maximum(0,sums-prior)
    # Near-horizontal real edges, tilted frames, and short isolated high
    # contrast flicker all remain eligible. Length and contrast are independent.
    strength=np.where(on,np.sqrt(total*lengths),0)
    i1=strength.argmax(axis=1)
    at=np.arange(n)
    i0=begin[at,i1]
    return y,val,i0,i1,strength[at,i1],lengths[at,i1]

def endpoint(t,j,k,ctx):
    a=ctx["rgb"];u=ctx["base"];w=ctx["open"];d=ctx["donor"]
    prv=max(0,t-1);nxt=min(len(a)-1,t+1)
    y=ctx["lum"]; n=ctx["jump"]
    def out(v):return [int(round(z)) for z in v]
    return {"source":xy(ctx["x"][j,k],ctx["y"][j,k]),"rgb":out(a[t,j,k]),"native_rgb":out(u[j,k]),
      "donor_rgb":out(d[j,k]) if ctx["donor_ok"][j,k] else None,
      "upper_lower":[fl(y[t,max(j-n,0),k]),fl(y[t,min(j+n,y.shape[1]-1),k])],
      "prev_now_next":[fl(y[v,j,k]) if v!=t or v==t and x==1 else None for x,v in enumerate([prv,t,nxt])],
      "open":fl(w[j,k])}

def feature(name,mask,weight,ctx):
    ts=ctx["ticks"];x=ctx["x"];y=ctx["y"]
    yi,val,lo,hi,strong,count=straight(mask,weight,2 if name in ("upper","side","old_top","gap","new_gap","old_gap") else 1)
    if abs(ctx["slant"])>.20 and name in ("cut","seam","strip","new_gap","gap"):
        yi2,val2,lo2,hi2,strong2,count2=straight(mask,weight,1.1,ctx["slant"])
        swap=strong2>strong
        lo[swap],hi[swap],strong[swap],count[swap]=lo2[swap],hi2[swap],strong2[swap],count2[swap]
    real=ctx["unit"]; scales=ctx["scales"]
    # Keep the length/strength trace for every measured time including zero.
    score=strong*real*scales[:,0];best=int(score.argmax())
    peaks={"score":np.rint(score*10).astype(int).tolist(),"width":count.astype(int).tolist(),"peak":None}
    if not count[best]:return peaks
    i0=int(lo[best]);i1=int(hi[best]);ix=np.arange(i0,i1+1);iy=yi[best,ix]
    xx=x[iy,ix];yy=y[iy,ix];mx,my=xx.mean(),yy.mean()
    slope=np.sum((xx-mx)*(yy-my))/max(.0001,float(np.sum((xx-mx)**2)))
    residual=np.sqrt(np.mean((yy-my-slope*(xx-mx))**2))
    gx,gy=ctx["screen"][best]
    sx,sy=scales[best]
    x0,y0,w,h=ctx["rect"]
    def project(a,b):return xy(gx+(a-(x0+.5*w))*sx,gy+(b-(y0+.5*h))*sy)
    tr=np.array([np.median(ctx["lum"][z,iy,ix]) for z in range(len(ts))])
    old=ctx["original"][iy,ix]
    orig=ctx["open"][iy,ix]
    lines=ctx["lines"]
    peaks["peak"]={"frame":ts[best],"line":lines[best],"samples":len(ix),"score":fl(score[best]),
      "length":fl(len(ix)*real*sx),"strength":fl(np.mean(val[best,ix])),
      "neighbors":[[ts[t],fl(score[t]),fl(tr[t])] for t in range(max(best-1,0),min(len(ts),best+2))],
      "source":[xy(xx[0],yy[0]),xy(xx[-1],yy[-1])],"screen":[project(xx[0],yy[0]),project(xx[-1],yy[-1])],
      "slope":fl(slope*sy/sx),"rms":fl(residual*sy),"median_open":fl(np.median(orig)),"median_native":fl(np.median(old)),
      "median_now":fl(tr[best]),"native_diff":fl(np.median(np.abs(old-orig))),
      "native_alignment":fl(np.mean(np.abs(old-orig)<28)),"open_match":fl(np.mean(np.abs(ctx["lum"][best,iy,ix]-orig)<25)),
      "ends":[endpoint(best,int(yi[best,j]),j,ctx) for j in [i0,(i0+i1)//2,i1]]}
    return peaks

def measure_eye(c,key,index,atlas,frames=None,open_frames=None,source_frame=None):
    ticks=list(frames or c.frames);p=c.profiles[key]["facial"]["eyes"][index]
    rect=p["rect"];a,b,w,h=map(float,rect);brow=p["brow"]
    raw=[c.records[key][t][1]["eyes"] for t in ticks]
    anchors=np.array([r["anchors"][index] for r in raw],np.float32)
    scales=np.array([r["scale"] for r in raw],np.float32)
    sx,sy=np.median(scales,axis=0)
    x0=min(a-.16*w,float(brow[0])-1)
    x1=max(a+1.16*w,float(brow[0]+brow[2])+1)
    y0=min(b-.28*h,float(brow[1])-.08*h)
    y1=b+1.58*h
    # Near-native pixel spacing on the window, bounded in close-ups. No image
    # is produced. Preserve the actual sampling pitch so a thin-stroke miss
    # can be distinguished from a true absence.
    nx=max(24,min(140,math.ceil((x1-x0)*sx)))
    ny=max(20,min(115,math.ceil((y1-y0)*sy)))
    xs=np.linspace(x0,x1,nx,dtype=np.float32);ys=np.linspace(y0,y1,ny,dtype=np.float32)
    x,y=np.meshgrid(xs,ys);u=(x-a)/w;v=(y-b)/h
    unit=float(xs[1]-xs[0]);pitch=float(ys[1]-ys[0])
    td,ok=zip(*(sample_frame(c,key,t,index,x,y,rect) for t in ticks))
    rgb=np.stack(td);seen=np.stack(ok)
    native,safe=atlas.sample(key,x,y)
    closure=c.ref.get(key,"");pattern="unavailable"
    donor=np.zeros_like(native);donor_ok=np.zeros_like(safe)
    if closure and key in c.lids:
        ref,s,dx,dy,*_=c.lids[key]
        need(ref==closure,"闭睫身份")
        donor,donor_ok=atlas.sample(ref,x*s+dx,y*s+dy)
        pattern="nominal"
    elif closure:
        # Dedicated ASU02 shader shares coordinates only after registering
        # the same face. Keep that branch explicit and do not guess a shift.
        pattern="dedicated"
    blink=np.array([r["blink"] for r in raw],np.float32)
    use=[ticks.index(f) for f in (open_frames or (46,47,48,74,75)) if f in ticks]
    if use:
        need(all(blink[i]<.005 for i in use),"参考时并非睁眼")
        open_rgb=np.median(rgb[use],0);safe&=seen[use].all(0)
        basis="same_run"
    else:open_rgb=native;basis="native_only"
    if source_frame is not None:
        source,src_ok=sample_frame(c,key,source_frame,index,x,y,rect)
        field=safe&src_ok
        source_error=fl(np.median(np.abs(source-native)[field])) if field.any() else None
    else:source_error=None
    L=luma(rgb);D=tone(rgb);op=luma(open_rgb);och=tone(open_rgb)
    orig=luma(native);lid=luma(donor)
    valid=seen&safe
    jump=max(1,min(4,round(1.55/(pitch*sy))))
    above,below=step(L,jump);up_ch,dn_ch=step(D,jump)
    op1,op2=step(op[None],jump);oc1,oc2=step(och[None],jump)
    native1,native2=step(orig[None],jump)
    diff=L-op; dch=D-och
    ytop=track(p,u[0],"upper",b);ybot=track(p,u[0],"lower",b+h)
    in_eye=(u>=-.04)&(u<=1.04)
    outer=(u<=.19)|(u>=.81)
    on_top=y<=ytop+max(h*.045,pitch*1.4)
    down=y>=np.minimum(ybot-h*.22,b+h*.83)
    region=(v>=.43)&(v<=1.50)&(u>=-.12)&(u<=1.12)
    mid=(u>=.14)&(u<=.86)&(v>=.38)&(v<1.16)
    # A gap counts only when it is followed by a lower dark stroke with
    # a bright tail. Eye whites and natural two-stroke edges are controls.
    # Do not let a brow, well above the opening, count as a second lash.
    # The dark sample must be on the eye side of the upper lid contour.
    track_eye=(y>=ytop-max(.055*h,pitch))&(y>=b-.10*h)
    g=topography(np.where(track_eye,L,255))
    gopen=topography(np.where(track_eye,op,255)[None])
    gsrc=topography(np.where(track_eye,orig,255)[None])
    n=max(jump, min(8,round(.13*h/pitch)))
    left,tail=step(L,n);s0,s1=step(op[None],n)
    ink=np.minimum(g,tail)-L
    strong=(valid&region&down&(L<158)&(ink>=26)&(g>=164)&(left>132))
    old=(local_min(op[None])<144)&(local_min(orig[None])<160)
    # A new lash is distinct from the old rim. In the open frame and
    # unanimated file the same location must have been light.
    under=strong&(op>150)&(orig>151)&(op-L>46)&(orig-L>43)&(y>ybot-.06*h)
    source=(gopen>=165)&(gsrc>=155)&old&(s1-op>26)
    # Skin and warm edges use both brightness and chroma. Test proximity to
    # the original edge and to the source before treating it as new.
    grad_y=below-above;grad_c=dn_ch-up_ch
    new_y=np.abs(grad_y)-np.maximum(np.abs(op2-op1),.55*np.abs(native2-native1))
    new_c=np.abs(grad_c)-np.abs(oc2-oc1)
    edge=np.maximum(new_y,.90*new_c)
    skin=(np.minimum(above,below)>121)&(rgb[...,0]>=172)&((D>2)|(np.abs(grad_y)>19))
    band=valid&skin&((v>=.66)|(outer&(v>=.18))|on_top)&(edge>8)&((np.abs(diff)>5)|(np.abs(dch)>7))
    # The lower end of a rectangular color change may be much fainter
    # than the iris. Measure both signs, below the original eye as well.
    strip=valid&skin&((y>ybot+.02*h)|(outer&(v>.32)))&(edge>=6)&(np.abs(diff)+np.abs(dch)>=7)
    # Existing dark eyebrow/hair is the reference. Upper rim cuts and
    # actual residuals at the old contour are deliberately separate.
    lost=valid&(diff>36)&(L>151)&(op<168)&(orig<175)
    added=valid&(y<ytop+1)&(op>143)&(orig>143)&(L<78)
    prior_top=(np.abs(y-ytop)<max(.135*h,2*pitch))&(u>=.025)&(u<.975)
    residual=valid&prior_top&old&(L<124)&(tail-L>35)&(blink[:,None,None]>=.65)&donor_ok&(lid>145)
    # A new hard lower edge through the pupil can be dark or light. Very
    # regular paths are ranked separately from rough ramps via the RMS.
    flat=valid&mid&(grad_y>55)&(new_y>28)&(below>150)&(above<154)&(blink[:,None,None]>.1)
    # Require an actual reversal rather than elapsed-step magnitude. Do
    # not interpolate missing times in a sparse four-state run.
    prev,nxt=pair(L);period=np.diff(ticks)
    neighbors=np.zeros(len(ticks),bool)
    if len(ticks)>=3 and np.all(period==1):neighbors[1:-1]=True
    transient=np.maximum(np.minimum(prev,nxt)-L,L-np.maximum(prev,nxt))
    needle=valid&neighbors[:,None,None]&(transient>34)&(outer|down|on_top)&(np.abs(diff)>26)
    ctx={"rgb":rgb,"base":native,"open":op,"original":orig,"donor":donor,"donor_ok":donor_ok,
       "ticks":ticks,"x":x,"y":y,"lum":L,"unit":unit,"jump":jump,"screen":anchors,"scales":scales,"rect":rect,
       "lines":[c.records[key][t][0] for t in ticks],"slant":p.get("tilt",0)*unit/pitch}
    marks={}
    for name,mask,scores in (
        ("gap",strong&~source,ink),("new_gap",under,ink),("old_gap",strong&old&((g-gopen>20)|(s0-left<-28)),ink),
        ("seam",band,edge),("side",lost&outer&(v>.10)&(v<1.54),diff),
        ("upper",lost&on_top&(y<ytop-.035*h),diff),("added_top",added,op-L),("old_top",residual,tail-L),
        ("cut",flat,grad_y),("strip",strip,edge),("needle",needle,transient),
        ("source",strong&source&(np.abs(diff)<24),ink)):
        marks[name]=feature(name,mask,scores,ctx)
    center=(u>=.18)&(u<=.82)&(v>=.36)&(v<=1.30)&safe&seen.all(0)
    need(center.any(),"未采到眼心 "+key)
    # Anchor displacement against directly measured face center. The
    # residual shows how much one common rigid translation would miss.
    dr=[]
    for r in raw:
        xx,yy,ww,hh=r["source_roi"]
        dr.append([r["center"][0]+(a+w*.5-xx-ww*.5)*r["scale"][0],
                   r["center"][1]+(b+h*.5-yy-hh*.5)*r["scale"][1]])
    movement=np.abs(np.diff(L[:,center],axis=0)).mean(axis=1)
    return {"eye":index,"side":face_side(c,key,index),"rect":rect,"brow":brow,"tilt":p.get("tilt"),
      "moving":bool(active(p) and p["blink"]),"reference":basis,"original_branch":pattern,
      "pitch_px":xy(unit*sx,pitch*sy),"grid":[nx,ny],"region":[fl(x0),fl(y0),fl(x1),fl(y1)],
      "open_frames":[ticks[j] for j in use],"valid":fl(valid.mean()),"mask_native":fl(safe.mean()),
      "open_native_mae":fl(np.abs(op-orig)[center].mean()),"f2_native_median_error":source_error,
      "anchor_residual_px":fl(np.linalg.norm(anchors-dr,axis=1).max()),"between_mae":[fl(q) for q in movement],
      "stats":marks}
