"""只读原睫与实采同位证据。按上睫重影、角部双色、闭睫下灰影和发梢细笔复算。"""
import argparse,json,re,time
import numpy as np
from course_capture import Course,LABELS,HERE,R,OUT,need,digest,read,pin
from line_capture import Real,Native,encode
from line_sensor import track
from line_pass import records
from motion_edges import probe
from wide_sequence import save
from eye_tips import face_side
ROOT=OUT/"lines"
OUTDIR=ROOT/"ghost01"
T=list(range(46,76))
OPEN=[0,1,2,28,29]
TAGS=("ghost_scan.py","course_capture.py","line_capture.py","motion_edges.py","line_sensor.py","eye_tips.py","wide_sequence.py")

def grids(c,k,i):
    states=[c.records[k][j][1]["eyes"]for j in T]
    e=c.profiles[k]["facial"]["eyes"][i];a,b,w,h=e["rect"]
    scales=np.asarray([s["scale"]for s in states],np.float64)
    anchors=np.asarray([s["anchors"][i]for s in states],np.float64)
    W,H=scales[0]*[w,h]
    u=np.arange(-int(.70*W),int(.70*W)+1)/W+.5
    v=np.arange(-int(.76*H),int(.89*H)+1)/H+.5
    X=np.floor(anchors[:,0,None]+(u-.5)*w*scales[:,0,None]).astype(int)
    Y=np.floor(anchors[:,1,None]+(v-.5)*h*scales[:,1,None]).astype(int)
    G=np.empty((30,len(v),len(u)),np.float32);valid=np.ones(G.shape[1:],bool)
    for j,s in enumerate(states):
        l,t,r,d=s["roi"];x=X[j]-l;y=Y[j]-t
        valid&=((x>=0)&(x<r))&((y>=0)&(y<d))[:,None]
        rgb=c.array(s)[np.clip(y,0,d-1)[:,None],np.clip(x,0,r-1)]
        G[j]=(2*rgb[...,1].astype(np.float32)+rgb[...,2])/3
    return e,states,G,X,Y,W,H,u,v,valid,anchors,scales

def span(flag):
    # A single subpixel hole may split a real contour. Its crossing does
    # not increase the count of independently supported columns.
    col=flag.any(0);c=col.copy()
    c[1:-1]|=col[:-2]&col[2:]
    p=np.arange(len(c));v=p-np.maximum.accumulate(np.where(c,-1,p))
    z=int(v.argmax());w=int(v[z]);l=z-w+1
    if not w:return 0,0,0,0,0,0
    y=np.flatnonzero(flag[:,l:z+1].any(1))
    return w,int(col[l:z+1].sum()),l,z,int(y[0]),int(y[-1])

def above(A,delta,default):
    a=np.full_like(A,default)
    a[delta:]=A[:-delta]
    return a

def inspect(c,k,i,baseline):
    e,s,G,X,Y,W,H,u,v,valid,anchors,scales=grids(c,k,i)
    a,b,w,h=e["rect"];side=face_side(c,k,i)
    need(baseline["side"]==side and baseline["source_rect"]==e["rect"],"原眼标定")
    black=float(baseline["ref_black"]);skin=float(baseline["ref_skin"]);contrast=skin-black
    scale=max(40.,contrast)
    A=(G-black)/scale
    O=np.median(A[OPEN],axis=0)
    C=np.median(A[10:14],axis=0)
    U=u[None,:];V=v[:,None];Y0=np.arange(len(v))[:,None]
    top=(track(e,u,"upper",b)-b)/h
    box=(V>=-.21)&(V<=1.30)&(U>-.09)&(U<1.09)
    coverage=float(valid[box].mean())
    box&=valid
    upper=box&(V<.74)&(V>=top-.16)&(V<top+.48)
    corner=box&((U<.27)|(U>.73))&(V>=.03)&(V<=1.18)
    outer=(U<.5 if side==0 else U>.5)
    findings={}
    def record(name,j,mask):
        width,count,l,r,t,d=span(mask)
        q={"frame":j+46,"px":width,"cols":count,"fraction":round(width/W,4)}
        if width:
            xx,yy=int(X[j,l]),int(Y[j,t])
            x2,y2=int(X[j,r]),int(Y[j,d])
            q["screen"]=[xx,yy,x2,y2]
            q["source"]=[round(float(a+.5*w+(x+.5-anchors[j,0])/scales[j,0]),2)for x in (xx,x2)]+[
             round(float(b+.5*h+(y+.5-anchors[j,1])/scales[j,1]),2)for y in (yy,y2)]
            flag=mask[t:d+1,l:r+1]
            q["active"]=int(flag.sum())
            q["levels"]=[round(float(np.median(g[t:d+1,l:r+1][flag])),2)for g in (O*scale+black,G[max(0,j-1)],G[j],G[min(29,j+1)],C*scale+black)]
        findings.setdefault(name,[]).append(q)
    # The two light/dark changes must occur in the same x positions with
    # a measurable separation. Retain faded arcs even without a visible gap.
    for j,next_j in ((3,4),(25,24)):
        g=A[j];adj=A[next_j]
        fade=upper&(O<.35)&(g>.23)&(g<.78)&(adj>.61)&(g-O>.20)&(adj-g>.13)
        low=upper&(O>.58)&(g<.79)&(g>.10)&(adj<.46)&(O-g>.16)&(g-adj>.08)
        y0=np.where(fade,Y0,len(v)+1).min(0);y1=np.where(low,Y0,-1).max(0)
        ok=(y1-y0>=max(2,.052*H))&(y1-y0<.48*H)
        record("fade",j,fade);record("dual",j,(fade|low)&ok)
    for j in (3,4,5,22,23,24,25):
        g=A[j]
        pitch=max(2,round(H*.04))
        diff=corner&(O>.68)&(g<.60)&(O-g>.30)
        vertical=(above(g,pitch,0.)-g>.23)&(above(g[::-1],pitch,0.)[::-1]-g>.23)
        record("needle_outer",j,diff&vertical&outer)
        record("needle_inner",j,diff&vertical&~outer)
    for j in (6,19):
        g=A[j]
        # The local ink threshold adapts to a dark face. A split needs
        # two real strokes, an intervening brighter pixel, and a new dark
        # change on approaching or leaving the half-open phase.
        zone=corner&(V>.37)
        fresh=zone&(g<.47)&(O-g>.22)&(np.maximum(A[5],A[20])-g>.31)
        bright=np.zeros_like(valid);strong=np.zeros_like(valid);split=np.zeros_like(valid)
        for delta in range(1,max(4,round(.34*H))):
            higher=above(g,delta,0.)
            split|=bright&(higher<.48)&(higher-g<.35)
            bright|=(higher>.68)&(higher-g>.36)
            strong|=(higher>1.05)&(higher-g>.57)
        record("hook_outer",j,fresh&bright&outer)
        record("hook_inner",j,fresh&bright&~outer)
        record("split_outer",j,fresh&split&outer)
        record("split_inner",j,fresh&split&~outer)
        record("white_dark",j,fresh&strong&outer)
        edge=corner&(V>.2)&(g>.87)&(g-C>.28)
        under=np.zeros_like(valid)
        for dz in range(1,max(3,round(H*.108))):under[:-dz]|=g[dz:]<.35
        record("slit",j,edge&outer&under)
    # A grey fringe that exists between the fully closed image and the
    # first open image. Check the part below the closed ink separately.
    j=18;g=A[j]
    body=box&(V>=.37)&(V<=1.28)&(U>.06)&(U<.94)
    desc=body&(g>.22)&(g<.89)&(A[17]-g>.105)&(g-A[19]>.115)
    line=body&(C<.43)&(V<1.10)
    last=np.where(line,Y0,-300).max(0)
    underside=desc&(Y0>last)&(Y0-last<max(5,.38*H))
    boundary=underside&(above(g[::-1],1,0.)[::-1]-g>.13)
    record("grey",j,desc);record("under",j,underside);record("grey_bar",j,boundary)
    # Follow the complete sequence, including the opposite side of a
    # transition, on the same registered screen pixels and open references.
    presence=upper&(O<.35)&(A>.23)&(A<.78)&(A-O>.2)
    frames=presence.sum((1,2)).astype(int).tolist()
    counts=(box&(A<.47)&(O>.65)).sum((1,2)).astype(int).tolist()
    return {"eye":i,"side":side,"width":round(W,3),"height":round(H,3),"ink":black,"skin":skin,
           "coverage":round(coverage,4),"valid":bool(coverage>=.95 and contrast>=40 and W>=12 and H>=9),
           "grey_pixels":frames,"fresh_ink":counts,"signals":findings}

def measured(c):
    nm=c.label
    prev=ROOT/nm/"edges.receipt.json"
    src=ROOT/nm/"motion_edges.jsonl"
    baseline={}
    if prev.is_file() and src.is_file():
        book=read(prev)
        need(book["outputs"]["motion_edges.jsonl"]==digest(src)and book["actual"]==c.identity,"旧采样基准有变")
        baseline={v["id"]:v["eyes"]for v in records(src)}
        need(list(baseline)==c.targets,"原始顺序")
    with Native(c)as archive:
        rows=[]
        for n,k in enumerate(c.targets,1):
            eyes=[]
            for i,e in enumerate(c.profiles[k]["facial"]["eyes"]):
                axis=baseline[k][i]if baseline else probe(c,archive,k,i)
                eyes.append(inspect(c,k,i,axis))
            rows.append({"label":nm,"id":k,"number":n,"actor":c.rows[k]["actor"],"donor":c.ref[k],
                         "frames":T,"moving":bool(c.records[k][46][1]["eyes"]["blink_eyes"]),"eyes":eyes})
        origin=archive.inputs
    return rows,({"edges":digest(prev),"measures":digest(src)}if baseline else {"native":origin})

def run(tag,create):
    need(tag in LABELS or re.fullmatch(r"blinkwide\d{2}[a-z]?",tag),"指定自然眨眼批号")
    c=Course(tag)if tag in LABELS else Real(tag)
    start=time.perf_counter();rows,src=measured(c)
    need(pin(c.batch,c.identity)==c.identity and len(rows)==len(c.targets),"测量期间原始采集漂移")
    d=OUTDIR/tag
    out={"label":tag,"capture":c.identity,"basis":src,"scripts":pin(HERE,TAGS),
       "n":len(rows),"screens":c.n_screens,"eyes":sum(len(q["eyes"])for q in rows),
       "unknown":sum(not e["valid"]for r in rows for e in r["eyes"]),"packed":c.packed,
       "scope":"screen为峰值簇最小框左上和右下像素，source为原画x0,x1,y0,y1。levels 是原睁、前帧、本帧、后帧、实闭的同坐标中位亮度。cols 计实际支持列。px 允许跨一个断列，不累计无关段。原图分位基准按同一实际运行身份复用。两眼独立，画左侧0，画右侧1。"}
    out["sha"]=save(d/"readings.jsonl","".join(encode(v)+"\n"for v in rows),create)
    print(tag,save(d/"receipt.json",encode(out,True)+"\n",create),out["n"],out["eyes"],out["unknown"],round(time.perf_counter()-start,2),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+")
    p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for t in a.labels:run(t,a.create)
