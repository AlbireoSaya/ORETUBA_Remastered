"""同一实机窗口的连续时刻与五档样例。只读屏幕区，不绘制或导出图像。"""
from pathlib import Path
import argparse
import numpy as np
from sequence import Series,FRAMES,NATURAL
from audit import H,OUT,PROBE,PHASES,read,write,encode,digest,need,active
from inspect_pixels import sample,rnd
HERE=PROBE.parent
HERE_SCRIPTS=["sequence.py","transitions.py","audit.py","inspector.gd","inspect_pixels.py","tears.json"]
DROPS={"portrait:"+key:ellipses for key,ellipses in read(HERE/"tears.json")["regions"].items()}

def points(c,k,i,xx,yy,frames):
    shots,mask=zip(*(sample(c,k,t,i,xx,yy) for t in frames))
    return np.stack(shots),np.logical_and.reduce(mask)

def tears(c,k,i,frames,op):
    if k not in DROPS:return {}
    x,y,rx,ry=DROPS[k][i]
    u,v=np.meshgrid(np.linspace(-1,1,43),np.linspace(-1,1,31))
    a,ok=points(c,k,i,x+u*rx,y+v*ry,frames)
    low=a.min(axis=-1)
    high=ok&(u*u+v*v<=1)&(low[op[0]]>220)&(low[op[1]]>213)&(low[op[2]]>213)
    n=int(high.sum())
    need(n>0,(k,i,"泪缘亮部采样为空"))
    return {"count":n,"bright":[rnd((g[high]>210).mean()) for g in low],
            "mad":[rnd(np.abs(p[high]-a[op[0]][high]).mean()) for p in a]}

def streaks(c,k,i,e,frames):
    # 检查脸颊是否出现持续纵向亮/暗纹。取各列绿色分量的横向二阶差，沿纵向做带符号均值。
    # 把原有斜腮红与受影响的横向相邻列分开，只作复看线索。
    l,t,w,h=e["rect"]
    u,v=np.meshgrid(np.linspace(.05,.95,max(32,int(w*.85))),np.linspace(1.035,1.39,29))
    a,area=points(c,k,i,l+w*u,t+h*v,frames)
    ok=area[:,2:]&area[:,:-2]&area[:,1:-1]
    vals=[]
    for p in a:
        green=p[...,1]
        diff=green[:,2:]+green[:,:-2]-2*green[:,1:-1]
        valid=ok&(green[:,1:-1]>135)
        n=valid.sum(axis=0)
        col=np.abs((diff*valid).sum(axis=0))/np.maximum(1,n)
        vals.append([int((n>17).sum()),int(((col>6)&(n>17)).sum()),
                 rnd(np.percentile(col[n>17],95)) if np.any(n>17) else None])
    return vals

def stats(progress,frames):
    # progress 使用这只眼睛实际打开与实际闭合的信号，不设美术合格分。
    delta=np.diff(progress)
    peak=int(np.argmax(np.abs(delta)))+1
    shut=np.asarray(progress)>.78
    count=int(shut[0])+int(np.sum((~shut[:-1])&shut[1:]))
    before=frames.index(56)
    after=frames.index(58)
    down=int(np.argmin(delta[:before]))+1
    up=int(np.argmax(delta[after:]))+after+1
    return {"segments":count,"max_jump":[frames[peak],rnd(delta[peak-1])],
            "max_back_down":[frames[down],rnd(max(0,-delta[down-1]))],
            "max_back_up":[frames[up],rnd(max(0,delta[up-1]))],
            "closed_span":rnd(np.ptp(progress[before:after+1])),
            "end":rnd(max(abs(progress[-1]),abs(progress[-2])))}

def eye_report(c,k,i,e):
    frames=FRAMES if c.natural else PHASES[:5]
    op=[0,1,2] if c.natural else [0,3,4]
    sh=[frames.index(x) for x in (56,57,58)] if c.natural else [2]
    l,t,w,h=e["rect"]
    u,v=np.meshgrid(np.linspace(-.16,1.16,69),np.linspace(-.4,1.35,77))
    a,ok=points(c,k,i,l+w*u,t+h*v,frames)
    core=(u>.13)&(u<.87)&(v>.03)&(v<1.07)
    need((core&ok).sum()>.97*core.sum(),k+" 眼心覆盖不足")
    inner=core&ok
    upper=ok&(u>=0)&(u<=1)&(v>=-.25)&(v<=.42)
    guide=ok&(u>.24)&(u<.76)&(v>=-.045)&(v<.96)
    luma=a[...,0]*.30+a[...,1]*.59+a[...,2]*.11
    opened=np.median(a[op],axis=0)
    closed=np.median(a[sh],axis=0)
    color=(a-opened)[:,inner,:]
    diff=(closed-opened)[inner]
    denom=float(np.mean(diff**2))
    before=np.median(luma[op],axis=0)
    after=np.median(luma[sh],axis=0)
    span=upper&(before<115)&(after<115)
    moving=bool(active(e) and e["blink"])
    measure={"eye":i,"rect":e["rect"],"moving":moving,"valid":int(inner.sum()),
             "closed_rms":rnd(np.sqrt(denom)),"closed_mae":rnd(np.abs(closed[inner]-opened[inner]).mean()),
             "distance_open":[rnd(np.abs(x).mean()) for x in color],
             "distance_closed":[rnd(np.abs(x-diff).mean()) for x in color],
             "step":[0.]+[rnd(np.abs(d).mean()) for d in np.diff(color,axis=0)],
             "light_on_shared_ink":[int(np.sum(span&(lum>183))) for lum in luma],
             "stable_ink":int(span.sum()),
             "tears":tears(c,k,i,frames,op),"cheek_columns":streaks(c,k,i,e,frames)}
    if moving and denom>=16**2:
        prog=np.mean(color*diff,axis=(1,2))/denom
        measure["relative_to_closed"]=[rnd(x) for x in prog]
        if c.natural:measure["trajectory"]=stats(prog,frames)
    # 逐列的上部深边约束。首段须至少连两点，可能落在发束上，须看实际眼部定格核准。
    edges=[];counts=[]
    for p in luma:
        dark=(p<115)&guide
        runs=dark[:-1]&dark[1:]
        use=runs.any(axis=0)
        counts.append(int(use.sum()))
        y=v[:-1,0][runs.argmax(axis=0)][use]
        edges.append(rnd(np.median(y)) if len(y)>=7 else None)
    measure["first_dark_y"]=edges
    measure["dark_columns"]=counts
    if c.natural:
        flashes=[]
        for j in range(1,len(frames)-1):
            zone=upper&(luma[j-1]<130)&(luma[j+1]<130)&(luma[j]>186)
            reverse=upper&(luma[j-1]>185)&(luma[j+1]>185)&(luma[j]<120)
            flashes.append([frames[j],int(zone.sum()),int(reverse.sum())])
        measure["upper_peak"]=max(flashes,key=lambda x:x[1]+x[2])
    return measure

def run(label,natural,check):
    c=Series(label,natural)
    selected=list(c.records) if natural or len(c.records)<1667 else [k for k in c.records if k in set(DROPS)|set(NATURAL)]
    out=[]
    for k in selected:
        e=c.profiles[k]["facial"]["eyes"]
        times=FRAMES if natural else PHASES[:5]
        logs=[c.records[k][f][1] for f in times]
        item={"id":k,"number":c.targets.index(k)+1,"source":c.ref[k],
              "index":[c.records[k][f][0] for f in times],
              "phases":[r["eyes"]["phase"] for r in logs],"seconds":[r["t"] for r in logs],
              "closure":[rnd(r["eyes"]["blink"]) for r in logs],
              "eyes":[eye_report(c,k,i,eye) for i,eye in enumerate(e)]}
        out.append(item)
    root=OUT/("natural" if natural else "trials")/label
    proof=c.intact()
    eyes=[eye for r in out for eye in r["eyes"]]
    actual=[e for e in eyes if e["moving"]]
    tear=[e["tears"] for e in eyes if e["tears"]]
    reference=FRAMES.index(57) if natural else 2
    proof.update({"mode":"natural" if natural else "samples","negative_inputs":c.negatives,"selected":len(out),
        "measured_eyes":len(eyes),"moving_eyes":len(actual),"tear_eyes":len(tear),
        "min_bright_at_reference":min((e["bright"][reference] for e in tear),default=None),
        "sources":{n:digest(HERE/n) for n in HERE_SCRIPTS}})
    if natural:
        tracked=[e["trajectory"] for e in actual if "trajectory" in e]
        proof.update({"frames_per_id":len(FRAMES),"fixed":[r["id"] for r in out if not any(r["closure"])],
            "trajectories":len(tracked),"one_segment":sum(z["segments"]==1 for z in tracked),
            "largest_backstep":max((max(z["max_back_down"][1],z["max_back_up"][1]) for z in tracked),default=None),
            "largest_step":max((abs(z["max_jump"][1]) for z in tracked),default=None),
            "end_residual":max((z["end"] for z in tracked),default=None)})
        need(proof["moving_eyes"]==30 and proof["tear_eyes"]==8 and proof["fixed"]==["portrait:aki01k"],"自然样本覆盖")
    data="".join(encode(r)+"\n" for r in out)
    proof["rows_sha256"]=write(root/"series.jsonl",data,check)
    if natural:
        t=["立绘\t眼序\t帧序\t时间（秒）\t闭合量\t离开睁眼参考的程度\t与前一帧差值\t上缘深线位置\t前发共同深色处瞬时变亮点数\t泪区亮点保留比例\t记录行"]
        for item in out:
            for e in item["eyes"]:
                for j,f in enumerate(FRAMES):
                    def at(a):return str(a[j]) if a and a[j] is not None else ""
                    t.append("\t".join([item["id"],str(e["eye"]+1),str(f),f"{item['seconds'][j]:.6f}",at(item["closure"]),
                        at(e.get("relative_to_closed")),at(e["step"]),at(e["first_dark_y"]),at(e["light_on_shared_ink"]),
                        at(e["tears"].get("bright")),at(item["index"])]))
        proof["trajectory_sha256"]=write(root/"逐帧.tsv","\ufeff"+"\r\n".join(t)+"\r\n",check)
    sha=write(root/"receipt.json",encode(proof,True)+"\n",check)
    print(encode({k:v for k,v in proof.items() if k not in ("runtime","captured","helpers","sources","excluded_aliases")},True))
    print("receipt sha256",sha)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label")
    parser.add_argument("--natural",action="store_true")
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    run(args.label,args.natural,args.check)
