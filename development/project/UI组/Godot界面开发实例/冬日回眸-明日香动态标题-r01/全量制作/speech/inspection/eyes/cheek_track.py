"""右颊白簇的原位参照。固定检测全 30 相的同一实采眼窗，保留源坐标和屏幕原像素。"""
from vertical_probe import *
from vertical_report import get
from ghost_cohorts import stream

IDS = {f"portrait:asu_{x}" for x in ("a12l","a12x","a18l","a18x","b12l","b12x","b18l")}
IDS.update("portrait:hiy_c"+p+r for p in ("01","08") for r in "slx")
OPEN_TICKS = (46,47,48,74,75)

def white_spots(z,t):
    a,b,w,h=z.e["rect"]
    s=z.s[t-46]
    sx,sy=s["scale"]
    ax,ay=s["anchors"][z.obs["eye"]]
    rx,ry,ix,iy=z.e['iris']
    l,top,W,H=s["roi"]
    g=z.array(s)
    x=a+w*.5+(np.arange(W)+l+.5-ax)/sx
    y=b+h*.5+(np.arange(H)+top+.5-ay)/sy
    mask=(g.min(2)>=236)&((g.max(2)-g.min(2))<=14)
    mask&=(abs(x-rx)<1.9*ix)&(y[:,None]>ry+1.2*iy)&(y[:,None]<ry+3*iy)
    pts=set(zip(*np.nonzero(mask)))
    groups=[]
    while pts:
        q=[pts.pop()]
        for i,k in q:
            for r in range(i-1,i+2):
                for c in range(k-1,k+2):
                    if (r,c) in pts:
                        pts.remove((r,c))
                        q.append((r,c))
        if len(q)<2:
            continue
        ys,xs=map(list,zip(*q))
        groups.append({"source":[round(float(x[xs].mean()),2),round(float(y[ys].mean()),2)],
                       "screen":[int(min(xs)+l),int(min(ys)+top),int(max(xs)+l),int(max(ys)+top)],"n":len(q)})
    return sorted(groups,key=lambda g:g["source"])

def run(tag,create):
    c,prior,matrix=signed(tag)
    q=get(tag)
    need(len(q)==len(c.targets),"同组范围")
    out=[]
    for n,(k,old) in enumerate(zip(c.targets,records(OUTDIR/tag/"readings.jsonl"),strict=True),1):
        need(k==old["id"]==q[n-1]["id"],"图号或签名漂移")
        if k not in IDS:continue
        prev=next(e for e in old["eyes"] if e["side"]==1)
        z=setup(c,k,prev["eye"],prev)
        need(z.obs["valid"] and z.e.get("iris") and len(z.s)==30,"缺少有效眼框或定位")
        samples={t:white_spots(z,t)for t in range(46,76)}
        base=[p["source"] for t in OPEN_TICKS for p in samples[t]]
        hits=[];single=[]
        for t,clusters in samples.items():
            for p in clusters:
                sx,sy=z.s[t-46]["scale"]
                x,y=p["source"]
                distance=min((np.hypot((x-u)*sx,(y-v)*sy)for u,v in base),default=None)
                p["nearest_px"]=None if distance is None else round(float(distance),2)
                p["new"]=bool(distance is not None and distance>3 and p["n"]>=3)
            if any(p["new"]for p in clusters):
                earlier=any(p["nearest_px"] is not None and p["nearest_px"]<=3 and p["n"]>=2 for p in clusters)
                (hits if earlier else single).append(t)
        out.append({"label":tag,"id":k,"number":n,"eye":prev["eye"],"side":1,"donor":c.ref[k],
                    "measurable":bool(base),"extra":hits,"other":single,"spots":samples})
    need(bool(out),"本次实采不含指定右颊参照")
    d=STORE/"cheek"/tag
    r={"label":tag,"count":len(out),"scripts":pin(HERE,["cheek_track.py","vertical_probe.py","vertical_report.py"]),
       "matrix":matrix,"prior":prior,"vertical":digest(STORE/tag/"receipt.json"),"open":list(OPEN_TICKS),
       "ids":[e["id"]for e in out],"unknown":[e["id"]for e in out if not e["measurable"]],
       "extra":{e["id"]:e["extra"] for e in out if e["extra"]},
       "other":{e["id"]:e["other"]for e in out if e["other"]},
       "scope":"实采画右，距原虹膜中线左右各1.9倍虹膜半宽，下方1.2至3倍半高。RGB下界236、通道差至多14，八连通实像素至少2个成参照。相距所有睁眼白点中心超过3屏幕像素且至少3点才标新增，与原位白点同时出现记 extra，单独出现记 other。适用当前实拍窗口，非逐像素判美。",
       "readings":save(d/"readings.jsonl",stream(out),create)}
    print(tag,save(d/"receipt.json",encode(r,True)+"\n",create),r["count"],r["extra"],r["other"],flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--create",action="store_true")
    a.add_argument("labels",nargs="+")
    args=a.parse_args()
    for tag in args.labels:run(tag,args.create)
