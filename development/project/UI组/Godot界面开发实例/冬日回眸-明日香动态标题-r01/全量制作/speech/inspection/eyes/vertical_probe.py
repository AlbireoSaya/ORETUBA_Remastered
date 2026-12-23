"""单眼竖笔、原位中性白与两类端点数测。只读签过的实际 RGB，测量不构成画质验收。"""
from types import SimpleNamespace
from collections import Counter
from ghost_scan import *
STORE=ROOT/"vertical01"
FOCUS=(4,5,6,19,20,21,22)
def setup(c,k,i,earlier):
    e,s,g,x,y,w,h,u,v,good,anchors,scales=grids(c,k,i)
    m=(g-earlier["ink"])/max(40.,earlier["skin"]-earlier["ink"])
    return SimpleNamespace(e=e,s=s,G=g,X=x,Y=y,W=w,H=h,u=u,v=v,valid=good,anchors=anchors,
        scales=scales,ink=earlier["ink"],skin=earlier["skin"],M=m,obs=earlier,
        O=np.median(m[OPEN],axis=0),C=np.median(m[10:14],axis=0),array=c.array)
def white(z):
    if len(z.e.get("iris")or[])!=4:return None
    a,b,w,h=z.e['rect'];rx,ry,zx,zy=z.e['iris']
    if min(zx,zy)<=0:return None
    X=z.u*w+a;Y=z.v*h+b
    upper=track(z.e,z.u,"upper",b)
    roi=(abs(X-rx)<zx*.98)&(Y[:,None]<ry-.2*zy)&(Y[:,None]>ry-1.45*zy)&(Y[:,None]<upper+.055*h)&z.valid
    def get(i):
        s=z.s[i];x,y,ww,hh=s["roi"]
        u=np.clip(z.X[i]-x,0,ww-1);v=np.clip(z.Y[i]-y,0,hh-1)
        rgb=z.array(s)[v[:,None],u]
        return (rgb.min(2)>=240)&(rgb.max(2)-rgb.min(2)<=15)
    open_count=sum(get(j).astype(np.int16)for j in OPEN)
    ref=roi&(open_count>=3)
    if not ref.any():return {"reference":0,"masked":True}
    found={}
    r=max(3,round(.11*z.H))
    for i in (0,4,5,6,10,19,20,21,22,29):
        pts=get(i)&ref
        # In the iris crown, detect a small retained neutral white highlight alongside residual dark ink.
        info={"n":int(pts.sum())}
        if info["n"]:
            y,x=np.where(pts);l0,l1=x.min(),x.max();t0,t1=y.min(),y.max()
            margin=np.s_[max(0,t0-r):t1+r+1,max(0,l0-r):l1+r+1]
            original_dark=(z.O<.33)&(z.M[i]<.33)
            info.update(box=box(z,i,int(l0),int(l1),int(t0),int(t1)),dark=int(original_dark[margin].sum()))
        found[i+46]=info
    return {"reference":int(ref.sum()),"masked":False,"retained":found}
def box(z,i,l,r,t,b):
    a,c,w,h=z.e["rect"];xx,yy=z.anchors[i];sx,sy=z.scales[i]
    x1,x2=int(z.X[i,l]),int(z.X[i,r]);y1,y2=int(z.Y[i,t]),int(z.Y[i,b])
    return {"screen":[x1,y1,x2,y2],"source":[round(float(a+w*.5+(x+.5-xx)/sx),2)for x in (x1,x2)]+[round(float(c+h*.5+(y+.5-yy)/sy),2)for y in (y1,y2)]}
def by_eye(z):
    # Candidate pixel requires simultaneous contrast against both side flanks.
    m=z.M;w=z.W;h=z.H
    zone=(z.u[None,:]>=-.14)&(z.u[None,:]<=1.14)&(z.v[:,None]>.01)&(z.v[:,None]<1.24)&z.valid
    a=np.arange(m.shape[1],dtype=np.int16)[None,:,None]
    idx=FOCUS
    strokes=[]
    for p in (1,2,3):
        si=slice(p,-p)
        image=m[:,:,si];Q=np.minimum(m[:,:,:-2*p],m[:,:,2*p:])-image
        ref=lambda y:np.minimum(y[:,:-2*p],y[:,2*p:])-y[:,si]
        o=ref(z.O);c=ref(z.C)
        black=(image<.82)&(Q>.135)&zone[:,si];candidate=black&(Q>o+.09)&(Q>c+.09)
        depth=a-np.maximum.accumulate(np.where(candidate[list(idx)],np.int16(-1),a),axis=1)
        yb=depth.argmax(1);span=depth.max(1)
        for ix,j in enumerate(idx):
            for col in np.flatnonzero(span[ix]>=max(7,.16*h)):
                ht=int(span[ix,col]);b=int(yb[ix,col]);t=b-ht+1;
                # Require the whole segment to be narrow and contrasted. Count any
                # same-axis dark stripe within one pixel in the original eye.
                rr=np.s_[t:b+1];
                raw=black[:,rr,max(0,col-1):col+2].sum(axis=1).max(axis=1)/ht
                d=Q[j,rr,col]
                moved=(z.O[rr,col+p]-image[j,rr,col])
                strokes.append((round(ht/h,4),j,int(col+p),t,b,p,ht,round(float(np.median(d)),2),float(raw[OPEN].max()),float(raw[10:14].max()),float(raw[0]),float(raw[10]),float(np.mean(moved))))
    return strokes

def vert(z):
    strokes=by_eye(z);frames={j:[]for j in FOCUS}
    for r in strokes:
        frac,j,col,t,b,p,ht,contrast,open_peak,shut_peak,*_=r
        origin=max(open_peak,shut_peak)
        if contrast<.15:continue
        grade="existing"if origin>.78 else "strong"if ht>=11 and frac>=.26 and contrast>=.18 else "weak"
        frames[j].append((grade,r))
    def describe(e):
        cat,r=e;frac,j,col,t,b,p,ht,contrast,open_peak,shut_peak,*_=r
        return {"status":cat,"frame":46+j,"axis":int(col),"rows":ht,"height_ratio":round(float(frac),4),
                "flank_px":p,"contrast":round(contrast,3),"open":round(open_peak,3),"shut":round(shut_peak,3),
                **box(z,j,col,col,t,b)}
    pairs=[]
    for left,right in [(5,21),(4,22),(6,19),(6,20)]:
        for q,r in frames[left]:
            if q=="existing":continue
            for q2,r2 in frames[right]:
                if q2=="existing":continue
                close=abs(r[2]-r2[2]); overlap=(1+min(r[4],r2[4])-max(r[3],r2[3]))/min(r[6],r2[6])
                if close>max(2,.026*z.W)or overlap<.55:continue
                kind="strong"if q==q2=="strong"else"weak"
                both=[describe((q,r)),describe((q2,r2))]
                vote=(int(kind=="strong"),min(r[0],r2[0]),min(r[7],r2[7]),-close)
                pairs.append((vote,{"phase":[left+46,right+46],"status":kind,"overlap":round(float(overlap),3),"measures":both}))
    def peaks(cat):
        return [describe(max(candidates,key=lambda item:(item[1][0],item[1][7]))) for j,lst in frames.items()if(candidates:=[a for a in lst if a[0]in cat])]
    keyframes=[]
    for phase in ([51,67],[50,68],[52,65],[52,66]):
        subset=[v for v in pairs if v[1]["phase"]==phase]
        if not subset:continue
        best=max(subset,key=lambda v:v[0])[1]
        keyframes.append(best)
    initial=next((r["status"]for r in keyframes if r["phase"]==[51,67]),"below")
    all_new=peaks(("strong","weak"))
    return {"51_67":initial,"pairs":keyframes,"peak":all_new,"original_or_closed":peaks(("existing",)),
            "one_phase_strong":sorted(a["frame"]for a in all_new if a["status"]=="strong")}
def highlight_status(q):
    if q is None or q["masked"]or q["reference"]<4:return "unknown"
    f=q["retained"]
    both=min(f[j]["n"] for j in (51,67));dark=min(f[j].get("dark",0)for j in (51,67))
    closed=max(f[j]["n"]for j in (52,56,65))
    if both>=4 and both>=.16*q["reference"]and dark>=4 and closed<=.35*both:return "paired"
    if both>=4 and closed>.35*both:return "present_closed"
    return "below"
targets6=[("hiy_c05l",0),("hiy_c05l",1),("asu_a12l",0),("asu_a18l",0),("kin01c",0),("miy03k",1),("extra_kaz_020",0),("extra_kaz_020",1)]
def hand(z):
 a,b,w,h=z.e["rect"];sx,sy=z.scales[0]
 lo=track(z.e,z.u,"lower",b+h);upper=track(z.e,z.u,"upper",b)
 true=(z.v[:,None]*h+b)
 diff=(true-lo)*sy
 return lo,upper,true,diff
def chunks(m):
 p=np.flatnonzero(m)
 if len(p)==0:return []
 return [(int(x[0]),int(x[-1]))for x in np.split(p,np.flatnonzero(np.diff(p)>1)+1)]
def ranges(z,j,mask):
 a,b,w,h=z.e['rect']
 def comp(t):
  return [round(float(a+.5*w+(z.X[j,x]+.5-z.anchors[j,0])/z.scales[j,0]),1)for x in t]
 rr=[]
 for y in np.flatnonzero(np.sum(mask,axis=1)>2):
  for l,r in chunks(mask[y]):
   if r-l<2:continue
   oy=round(float(b+.5*h+(z.Y[j,y]+.5-z.anchors[j,1])/z.scales[j,1]),1)
   val=[int(round(float(q[y,l:r+1].mean()*(z.skin-z.ink)+z.ink)))for q in [z.O,z.M[j],z.C]]
   rr.append((r-l+1,*comp((l,r)),oy,int(z.X[j,l]),int(z.X[j,r]),int(z.Y[j,y]),*val))
 return sorted(rr,reverse=True)
def bands(z,f):
 j=f-46;lo,up,y,diff=hand(z);g=z.M[j];O=z.O;C=z.C
 zone=(z.u[None,:]>=-.06)&(z.u[None,:]<=1.06)&(z.v[:,None]>.53)&(z.v[:,None]<1.24)&(diff>-.26*z.H)&(diff<.18*z.H)
 base=(z.u[None,:]>.14)&(z.u[None,:]<.88)&zone
 shadow=(g>.30)&(g<.933)&(g<O-.066)&(g<C-.066)
 overlap=(g>.24)&(g<.915)&(O<.64)&(C>.73)&(g-O>.065)
 fixed=(g<.40)&(O<.4)&(C>.7)
 return [ranges(z,j,m)for m in (zone&shadow,zone&overlap,zone&fixed)]
def grey(z):
    e=z.e;a,b,w,h=e['rect']
    lo,up,y,diff=hand(z)
    # Open ink that actually disappears under full closure, below the midline.
    zone=(z.u[None,:]>=-.12)&(z.u[None,:]<=1.12)&(z.v[:,None]>.54)&(z.v[:,None]<1.31)&(diff>-.24*z.H)&(diff<.32*z.H)
    mask=zone&z.valid&(z.O<.68)&(z.C>.65)&(z.C-z.O>.27)
    last=np.where(mask,np.arange(mask.shape[0])[:,None],-1).max(0)
    valid=last>=0
    # Disregard separated columns, but keep short and oblique strokes as separate runs.
    runs=[(l,r)for l,r in chunks(valid)if r-l+1>=max(3,z.W*.044)]
    out=[]
    for l,r in runs:
        xs=np.arange(l,r+1);indices=last[xs];nx=a+z.u[xs]*w;ny=b+z.v[indices]*h
        out.append((l,r,xs,indices,nx,ny))
    return mask,last,out

EXTRA={("portrait:"+k,i)for k,i in targets6}|{("portrait:asu_a18l",1)}
def endpoints(z):
    axis=[];mask,last,traces=grey(z)
    for l,r,xs,indices,nx,ny in traces:
        axis.append({"source_x":[round(float(x),2)for x in (nx[0],nx[-1])],
                     "source_y":[round(float(x),2)for x in (ny[0],ny[-1])],
                     "profile":[[int(z.X[0,c]),int(z.Y[0,y])]for c,y in zip(xs,indices,strict=True)]})
    samples={}
    for f in (49,50,52,65,68,71):
        j=f-46;g=z.M[j]
        reads=bands(z,f)
        rem=mask&(g>.24)&(g<.915)&(g-z.O>.065)&(z.C-g>.075)
        cnt=int(rem.sum())
        # Only count a faded original stroke if it still contrasts with the closed reference.
        cluster=ranges(z,j,rem)
        samples[f]={"shadow":reads[0][:1],"overlap":reads[1][:1],"dark":reads[2][:1],
                    "ink_to_grey":cluster[:1],"grey_support":cnt}
    return {"open":axis,"phases":samples}
def signed(tag):
    need(tag in LABELS or re.fullmatch(r"blinkwide\d{2}[a-z]?",tag),"需已验收的自然眼窗")
    d=OUTDIR/tag;m=read(d/"receipt.json")
    need(pin(HERE,m["scripts"])==m["scripts"] and m["sha"]==digest(d/"readings.jsonl"),"早先标定变动")
    c=Course(tag)if tag in LABELS else Real(tag)
    need(c.identity==m["capture"],"原采变动")
    matrix=R/"reports"/(tag+"-matrix.json");book=read(matrix)
    need(book["marks"]==c.identity["landmarks.jsonl"]and book["rgb"]==c.identity["eyes.rgb"] and book["items"]==len(c.targets),"实采矩阵不一致")
    return c,digest(d/"receipt.json"),digest(matrix)
def run(tag,create):
    start=time.perf_counter();c,prior,matrix=signed(tag)
    rows=[];hits=Counter();whites=Counter()
    for n,(k,a) in enumerate(zip(c.targets,records(OUTDIR/tag/"readings.jsonl"),strict=True),1):
        need(k==a["id"]and a["label"]==tag and n==a["number"],"横向实采顺序")
        q={name:a[name]for name in ("id","number","label","actor","moving","donor")}
        q["eyes"]=[]
        for j,earlier in enumerate(a["eyes"]):
            z=setup(c,k,j,earlier);side=earlier["side"]
            need(j==earlier["eye"]and side==face_side(c,k,j),"实测眼侧")
            v=vert(z);w=white(z)
            limit="n/a"if not q["moving"]else "unknown"if not earlier["valid"]else None
            r={"eye":j,"side":side,"width":earlier["width"],"height":earlier["height"],
             "vertical":v,"white":w,"status":limit or v["51_67"],"white_status":limit or highlight_status(w)}
            if (k,side)in EXTRA:r["edges"]=endpoints(z)
            hits[r["status"]]+=1;whites[r["white_status"]]+=1
            q["eyes"].append(r)
        rows.append(q)
    base=STORE/tag
    information={"input":prior,"matrix":matrix,"scripts":pin(HERE,["vertical_probe.py","ghost_scan.py"]),
        "label":tag,"frames":list(T),"focus":[v+46 for v in FOCUS],"ids":len(rows),"eyes":sum(hits.values()),"vertical":dict(hits),"whites":dict(whites),
        "status":"画左0画右1。新竖笔按51/67同位重复的窄线实测。original_or_closed 保留原睁或闭眼已有直笔证据。white_status 为原位中性白伴邻近深笔，不能自动判定眼睛或发丝。unknown 为无足够可测高光或标定不足。",
        "box":"screen 左上x,y及右下x,y，source 原图 x0,x1,y0,y1。edges 各段为屏幕跨度、源x0,x1,y、屏幕x0,x1,y、原睁、当前、实闭亮度。ink_to_grey 要求灰色比实闭同位仍暗。",
        "data":save(base/"eyes.jsonl","".join(encode(r)+"\n"for r in rows),create)}
    print(tag,save(base/"receipt.json",encode(information,True)+"\n",create),dict(hits),dict(whites),round(time.perf_counter()-start,2),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true");p.add_argument("labels",nargs="+")
    a=p.parse_args()
    for tag in a.labels:run(tag,a.create)
