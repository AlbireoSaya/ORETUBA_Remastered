"""实机双颊原亮点与同侧上下重复峰，保留全窗原坐标，分开不足、未见与疑似。"""
from vertical_probe import *
from vertical_report import get
from ghost_cohorts import stream
from collections import defaultdict,Counter
REF=(0,1,2,28,29)
def matrix(c,k,i,e):
    a,b,w,h=e['rect']
    result=[]
    for j in range(30):
        s=c.records[k][46+j][1]['eyes']
        x0,y0,W,H=s['roi']
        sx,sy=s['scale']
        ax,ay=s['anchors'][i]
        x=a+w*.5+(np.arange(W)+x0+.5-ax)/sx
        y=b+h*.5+(np.arange(H)+y0+.5-ay)/sy
        result.append((x,y,c.array(s),x0,y0,sx,sy))
    return result

def reference(m,iris):
    x,y,g,l,t,sx,sy=m
    rx,ry,ix,iy=iris
    u=np.where((abs(x-rx)<ix*2.1))[0]
    v=np.where((y>ry+1.08*iy)&(y<ry+3.4*iy))[0]
    if not u.size or not v.size:return []
    patch=g[v[:,None],u]
    sel=(patch.min(2)>=234)&(patch.max(2)-patch.min(2)<=18)
    # Large uniform white regions such as background and sclera do not seed compact cheek lights.
    pts=set(zip(*np.nonzero(sel)))
    groups=[]
    while pts:
        q=[pts.pop()]
        for ii,jj in q:
            for r in range(ii-1,ii+2):
                for col in range(jj-1,jj+2):
                    if (r,col) in pts:pts.remove((r,col));q.append((r,col))
        if len(q)<2:continue
        ys,xs=map(list,zip(*q))
        w=max(xs)-min(xs)+1;h=max(ys)-min(ys)+1
        if min(ys)==0 or max(ys)==len(v)-1 or min(xs)==0 or max(xs)==len(u)-1:continue
        if w>max(5,.72*ix*sx)or h>max(4,.45*iy*sy) or w*h>3*len(q):continue
        groups.append([float(x[u[xs]].mean()),float(y[v[ys]].mean()),w,h,len(q)])
    return sorted(groups)
def seeds(data,iris):
    out=[];refs={j:reference(data[j],iris)for j in REF}
    for j,groups in refs.items():
        for x,y,w,h,n in groups:
            d={i:min([(abs(a-x)*data[i][5]+abs(b-y)*data[i][6],a,b,c,d,num) for a,b,c,d,num in g],default=(99,)) for i,g in refs.items()}
            q=[v[1:]for v in d.values()if v[0]<2.75]
            if len(q)<3:continue
            a,b,c,h,n=map(float,np.median(q,axis=0))
            if any(abs(u[0]-a)*data[j][5]+abs(u[1]-b)*data[j][6]<2.75 for u in out):continue
            out.append([a,b,c,h,n])
    return sorted(out)
def points(data,iris,origin):
    # Each row is sampled directly in the rendered image. A shift of one sample pixel
    # is handled by comparing the candidate against the five separate open windows.
    rx,ry,ix,iy=iris
    cx,cy,w,h,n=origin
    px=max(3,int(round(min(ix*data[0][5]*.36,1.35*w+1))))
    py=max(5,int(round(iy*data[0][6]*.68)))
    cols=np.arange(-px,px+1);rows=np.arange(-py-1,py+2)
    def crop(m):
        x,y,rgb,l,t,sx,sy=m
        x0=np.argmin(abs(x-cx));y0=np.argmin(abs(y-cy))
        u=x0+cols;v=y0+rows
        valid=(v[:,None]>=0)&(v[:,None]<len(y))&(u>=0)&(u<len(x))
        patch=rgb[np.clip(v[:,None],0,len(y)-1),np.clip(u,0,len(x)-1)]
        val=patch.min(2).astype(float)
        val[~valid]=-1
        return val,x0,y0
    stack=[crop(m)for m in data]
    images=np.stack([a[0]for a in stack])
    base=np.median(images[list(REF)],axis=0)
    # A candidate must be detached from the original core, stay bright and have
    # a real intervening local minimum on the segment between the two peaks.
    lo=max(1,min(3,int(round(w*.35))))
    ph=np.abs(cols)<=max(1,.52*w)
    near=(abs(rows)<=max(1,.45*h))[:,None]&ph[None,:]
    gap=max(3,int(np.ceil(h*.83)))
    shell=(abs(rows)>=gap)&(abs(rows)<=py)
    out=[];idx=py+1
    for j,(raw,x0,y0)in enumerate(stack):
        if j in REF:continue
        x,y,_,l,t,sx,sy=data[j]
        bid=np.argmax(np.where(near,raw,-1))
        v,u=np.unravel_index(bid,raw.shape);bl=raw[v,u]
        if bl<225:continue
        peaks=(raw>=222)&(raw-base>=16)&(base>=145)&shell[:,None]
        peaks[1:-1]&=(raw[1:-1]>=raw[2:])&(raw[1:-1]>=raw[:-2])
        if not peaks.any():continue
        best=None
        for r,col in zip(*np.where(peaks)):
            if not (0<col<raw.shape[1]-1):continue
            # Nearby pixels in the same row, not just an isolated sensor sample.
            left,right=col-lo,col+lo+1
            use=slice(max(0,left),min(raw.shape[1],right))
            sides=raw[r,use]
            if np.sum((sides>=219)&(sides-base[r,use]>=12))<2:continue
            if abs(r-v)<3:continue
            # Compare two y peaks on a short connecting line, allowing lateral drift.
            yi=np.arange(min(r,v),max(r,v)+1)
            xi=np.rint(col+(yi-r)*(u-col)/(v-r)).astype(int)
            stroke=raw[yi,xi]
            valley=float(np.min(stroke[1:-1]));crest=float(raw[r,col]);dip=float(min(crest,bl)-valley)
            if valley<145 or dip<6:continue
            if raw[r,col]-raw[r-1 if r<idx else r+1,col]<1:continue
            if abs(col-px)>max(2.5,w*.85,ix*sx*.27):continue
            support=int(np.sum((sides>=219)&(sides-base[r,use]>=12)))
            score=min(crest-base[r,col],dip*2.5)+support+min(bl,crest)*.02
            if best is None or score>best[0]:
                sy0=int(y0+rows[r]);su=int(x0+cols[col])
                best=(score,{"frame":46+j,"screen":[int(su+l),int(sy0+t)],"source":[round(float(x[su]),2),round(float(y[sy0]),2)],
                 "axis":int(np.sign(r-idx)),"delta":[int(cols[col]),int(rows[r])],"support":support,
                 "levels":[int(base[r,col]),int(crest),int(valley),int(bl)],"dip":int(dip)})
        if best:out.append(best[1])
    raw=images[0];above=int(np.sum(raw[:idx,px]>=0));below=int(np.sum(raw[idx+1:,px]>=0))
    return {"origin":[round(v,2)for v in origin],"room":[above,below,py],"events":out}
def compact(m,hit):
    # Require a small isolated summit in both directions with surrounding skin.
    # A full-width white horizontal band, fringe gap or the ink-edge of the other
    # eye is not otherwise distinguishable by the vertical profile alone.
    x,y,g,l,t,sx,sy=m
    v,u=hit["screen"][1]-t,hit["screen"][0]-l
    z=g[max(0,v-6):v+7,max(0,u-12):u+13].min(2).astype(int)
    if z.shape!=(13,25):
        return None
    q=z[6]
    left=q[:12].min();right=q[13:].min();top=z[:6,12].min();bot=z[7:,12].min()
    dx=int(q[12]-max(left,right))
    dy=int(q[12]-max(top,bot))
    floor=int(min(left,right,top,bot))
    length=int(np.sum(q>q[12]-8))
    return {"x":dx,"y":dy,"floor":floor,"width":length,
            "compact":dx>=14 and dy>=6 and floor>=140 and length<=11}

def rate(event,orig,iris,data,all_origins):
    j=event["frame"]-46
    m=data[j]
    _,_,_,l,t,sx,sy=m
    s=compact(m,event)
    event["compact"]=s
    ox,oy=event["source"]
    distance=min(float(np.hypot((ox-q[0])*sx,(oy-q[1])*sy)) for q in all_origins)
    event["original_distance"]=round(distance,2)
    start,crest,valley,main=event["levels"]
    return (distance>=2.8 and s is not None and s["compact"] and crest>=228 and crest-start>=18 and
            main>=229 and event["dip"]>=7 and valley>=150 and event["support"]>=2)

def detail(data,iris,origins,rec):
    all_candidates=[]
    q=rec["candidates"]
    for p in q:
        rated=[e for e in p["events"] if rate(e,p["origin"],iris,data,origins)]
        for a in rated:
            # Compare in registered screen units. Multiple matches at one tick count once.
            hits=[v for v in rated if np.hypot((a["source"][0]-v["source"][0])*data[0][5],
                                               (a["source"][1]-v["source"][1])*data[0][6])<=3.0]
            close=[v for v in hits if 53<=v["frame"]<=64]
            if len(close)<3:continue
            _,peak=min((abs(v['frame']-56)+v['frame']*.0001,v)for v in close)
            all_candidates.append({"origin":p["origin"],"peak":peak,"hits":[v["frame"]for v in hits],
                                  "closed":len(close)})
    all_candidates.sort(key=lambda x:(-x["closed"],-len(x["hits"]),-x["peak"]["dip"]))
    rec["pairs"]=[]
    for e in all_candidates:
        x,y=e["peak"]["source"]
        if any(np.hypot((q["peak"]["source"][0]-x)*data[0][5],(q["peak"]["source"][1]-y)*data[0][6])<=3.5 for q in rec["pairs"]):
            continue
        rec["pairs"].append(e)
    if rec["pairs"]:rec["status"]="compact_pair"
    elif rec["status"]=="repeated":rec["status"]="diffuse_or_edge"
def iterate(tag):
    c,prior,sig=signed(tag);qs=get(tag)
    out=[]
    for n,(k,old) in enumerate(zip(c.targets,records(OUTDIR/tag/"readings.jsonl"),strict=True),1):
        need(k==old["id"]==qs[n-1]["id"],"图号漂移")
        for ee in old["eyes"]:
            i=ee["eye"];e=c.profiles[k]["facial"]["eyes"][i]
            iris=e.get("iris");rec={"number":n,"id":k,"side":ee["side"],"eye":i,"actor":old["actor"],"donor":old["donor"],"candidates":[]}
            out.append(rec)
            if not iris or min(iris[2:])<=0:
                rec["status"]="no_axis"; continue
            data=matrix(c,k,i,e)
            rx,ry,ix,iy=iris
            rec["coverage"]=round(float(min((m[1][-1]-ry)/iy for m in data)),3)
            rec["iris"]=iris
            origins=seeds(data,iris)
            if not origins:
                rec["status"]="low_roi" if rec["coverage"]<1.95 else "no_anchor"
                continue
            rec["candidates"]=[points(data,iris,src)for src in origins]
            grade="absent"
            for cand in rec["candidates"]:
                p=cand['events'];nmax=0;best=[]
                for seed in p:
                    match=[e for e in p if seed['axis']==e['axis'] and abs(seed['delta'][0]-e['delta'][0])<=2 and abs(seed['delta'][1]-e['delta'][1])<=2]
                    vals=[e['frame']for e in match]
                    if len(vals)>nmax:nmax=len(vals);best=match
                cand["stable_frames"]=[e["frame"]for e in best]
                if nmax:
                    largest=max(best,key=lambda e:(e["dip"],e["support"]))
                    cand["peak"]=largest
                if nmax>=3 and any(53<=e['frame']<=64 for e in best) and sum(e["levels"][1]-e["levels"][0]>=20 and e["support"]>=2 and e["dip"]>=8 for e in best)>=3:
                    cand["status"]="repeated";grade="repeated"
                elif nmax:
                    cand["status"]="trace"
                    if grade=="absent":grade="trace"
                else:cand["status"]="absent"
            rec["status"]=grade
            detail(data,iris,origins,rec)
    return out,prior,sig
def run(tag,create):
    out,prior,sig=iterate(tag)
    need(len({(r['id'],r['side'])for r in out})==len(out),"重复眼侧")
    same=defaultdict(list)
    lines=[["序号","图号","原闭眼供体","画面侧","参考源X","参考源Y","新峰帧","新峰源X","新峰源Y","屏幕X","屏幕Y","原位亮度","新增亮峰","两峰间谷","原有亮峰","闭眼段强支持帧数","同位强支持帧"]]
    for rec in out:
        for p in rec.get("pairs",[]):
            e=p["peak"]
            same[rec["id"]].append(rec["side"])
            lines.append([rec["number"],rec["id"],rec["donor"],"右"if rec["side"]else"左",*p["origin"][:2],e["frame"],*e["source"],*e["screen"],*e["levels"],p["closed"],",".join(map(str,p["hits"]))])
    if tag=="blinkwide63":
        need(any(r["id"]=="portrait:asu_b16x"and r["side"]==0 and any(56 in p["hits"]for p in r.get("pairs",[]))for r in out),"指定画左未校准")
    base=STORE/"bilateral"/tag
    contents="\ufeff"+"\r\n".join("\t".join(str(k)for k in line)for line in lines)+"\r\n"
    low=[r for r in out if r.get("coverage",99)<3.4]
    result={"label":tag,"n":len(out),"ids":len(set(r["id"]for r in out)),"eyes":dict(Counter(r["status"]for r in out)),
            "shorter_than_search":len(low),"unanchored_shorter_than_1p95":sum(r["status"]=="low_roi" for r in out),
            "compact_ids":len(same),"compact_pairs":len(lines)-1,"paired_ids":dict(same),"sig":sig,"prior":prior,
            "vertical":digest(STORE/tag/"receipt.json"),"scripts":pin(HERE,["cheek_pairs.py","vertical_probe.py","vertical_report.py"]),
            "limits":"实机可见眼窗内，以连续重复出现的两处紧凑亮峰作线索。screen 按实像素，source 由同帧投影反算。没有够亮的原簇或画面高度不足时不推断无异常。参考位置按五次睁眼多数表决，原位置、重复位置三屏幕像素以内各自聚合。side=0画面左，1画面右。",
            "outputs":{"双颊紧凑双峰.tsv":save(base/"双颊紧凑双峰.tsv",contents,create),
                       "readings.jsonl":save(base/"readings.jsonl",stream(out),create)}}
    print(tag,save(base/"receipt.json",encode(result,True)+"\n",create),result["eyes"],result["compact_ids"],result["shorter_than_search"],flush=True)
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag");parser.add_argument("--create",action="store_true")
    args=parser.parse_args()
    run(args.tag,args.create)
