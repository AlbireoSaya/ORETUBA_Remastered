"""归并已签眨眼复算记录，给出精确交接时相与对应原实包测量，不新增阈值。"""
import argparse,re
from collections import Counter
from ghost_cohorts import HOME,OUTDIR,FOLLOW,MAN,HERE,CASES,digest,need,encode,save,load,read,records,pin,stream,side_by,grade
FOCUS=(49,50,51,52,64,65,66,67,68,69,70,71)
CORE=(51,67,68)
def timeline(tag,primary,dest):
    d=OUTDIR/tag;met=read(d/"transitions.receipt.json")
    need(digest(d/"transitions.receipt.json")==primary["transit"] and met["data"]==digest(d/"transitions.jsonl"),"时相读数变动")
    for r in records(d/"transitions.jsonl"):
        for e in r["eyes"]:
            by={n:{x["frame"]:x for x in e["signals"][n]} for n in ["fade","dual","linger"]}
            dest[(tag,r["id"],e["side"])]=by
def typed(q,e,by,t):
    f,d,g=[by[n][t]for n in ("fade","dual","linger")]
    w=e["W"];h=e["H"]
    r=min(f["px"]/22,f["fraction"]/.48,f.get("active",0)/(w*h*.045),d["px"]/6,d["fraction"]/.06)
    return {"label":q["label"],"id":q["id"],"number":q["number"],"side":e["side"],"frame":t,
          "line":q["line_range"][0]+t-46,"W":w,"grey":f["px"],"grey_fraction":f["fraction"],
          "dual":d["px"],"dual_fraction":d["fraction"],"linger":g["px"],
          "score":round(r,5),"tier":grade(r),"grey_screen":f.get("screen"),"dual_screen":d.get("screen"),
          "source":d.get("source"),"levels":d.get("levels")}
def manual17(latest,reference):
    out=[]
    for note in records(HOME/"manual17.jsonl"):
        k=note["id"];q=latest.get(k);tests,blind=CASES[k[9:]]
        det=[]
        if q is not None:
            for side,n,frames in tests:
                old=side_by(reference[k],side)["measure"][n]
                new=side_by(q,side)["measure"][n]
                det.append({"side":side,"kind":n,"original_frames":frames,"tiers":[old["tier"],new["tier"]],
                 "px":[old["px"],new["px"]],"targeted":[f for f in frames if f in new["frames"]]})
        out.append({"id":k,"label":q["label"]if q else None,"number":q["number"]if q else None,
          "state":note["state"],"original_marker":note["marker"],"tests":det,"limits":blind,"frames":note["frames"]})
    return out
def measurement(tags,package,create):
    sign=read(HOME/"receipt.json")
    need(sign["script"]==digest(HERE/"ghost_cohorts.py")and sign["outputs"]==pin(HOME,sign["outputs"]),"旧测口径已变")
    origin={r["id"]:r for r in records(HOME/"cohorts.jsonl")}
    need(digest(FOLLOW/"manifest.json")==MAN and read(FOLLOW/"manifest.json")["outputs"]["observations.jsonl"]==digest(FOLLOW/"observations.jsonl"),"人工项变更")
    fixes={n["id"]for n in records(FOLLOW/"observations.jsonl")if n["state"]=="fix"}
    seen={};ticks={};release={};comparison={};tstats={};points=[];flags=[];nscore=[]
    for tag in tags:
        need(re.fullmatch(r"blinkwide\d{2}[a-z]?",tag),"试样名")
        rows,release[tag]=load(tag);timeline(tag,release[tag],ticks)
        p=HOME/"comparisons"/tag
        paths=sorted(p.glob("from-*/receipt.json"))
        need(len(paths)==1,"需指定唯一同姿差量 "+tag)
        signed=read(paths[0]);earlier=signed["population"]
        need(signed["pins"][tag]==release[tag] and digest(HERE/"ghost_regression.py")==signed["script"]and pin(paths[0].parent,signed["outputs"])==signed["outputs"],"差量签名")
        comparison[tag]={"sha256":digest(paths[0]),"directory":paths[0].parent.name,"prior":earlier}
        flags.extend(dict(x,label=tag)for x in records(paths[0].parent/"risks.jsonl"))
        local=[]; eye_stat=Counter()
        for q in rows:
            k=q["id"]; prev=seen.get(k)
            seen[k]=q
            if not q["moving"]:continue
            for e in q["eyes"]:
                ref=ticks[(tag,k,e["side"])]
                prior=prev["label"]if prev else None
                for t in FOCUS:
                    a=typed(q,e,ref,t)
                    a["prior"]=prior;a["fix"]=k in fixes
                    if prev:
                        b=typed(prev,side_by(prev,e["side"]),ticks[(prior,k,e["side"])],t)
                        a["prior_values"]=[b[n]for n in ("grey","dual","linger","score")]
                    local.append(a)
                # No pooling across times. The historical two-phase flag is separate.
                for n in ("double","corner","brow","grey","strand","needle","slit"):
                    if e["measure"][n]["tier"]=="strong":eye_stat[n]+=1
        points.extend(local)
        core=[a for a in local if a["frame"]in CORE]
        tstats[tag]={"n":len(rows),"moving_eyes":signed["moving_eyes"],"fix":signed["prior_fix"],
             "joint_strong":dict(eye_stat),"independent_core":dict(Counter(a["tier"]for a in core)),
             "core_stats":{str(t):[sum(a[k]for a in core if a["frame"]==t) for k in ("grey","dual","linger")]for t in CORE}}
        nscore.extend([max((a for a in core if a["frame"]==t),key=lambda x:(x["score"],x["dual_fraction"],x["grey_fraction"]))for t in CORE])
    chosen=[a for a in points if a["label"]==seen[a["id"]]["label"]]
    need(len(chosen)==len(FOCUS)*sum(len(q["eyes"])for q in seen.values()if q["moving"]),"重复行或时点")
    # Keep eye-specific regressions and do not drop earlier positives merely because another batch arrived.
    for f in flags:
        row=seen[f["id"]]
        z=side_by(row,f["side"])["measure"][f["category"]]
        f["latest"]={"label":row["label"],"number":row["number"],"tier":z["tier"],"score":z["score"],"frames":z["frames"]}
    notes=manual17(seen,origin)
    ranked=sorted((a for a in chosen if a["frame"]in CORE),key=lambda a:(-a["score"],-a["dual_fraction"],-a["grey_fraction"],a["id"],a["frame"]))
    view=["批次\t序号\t图号\t侧别\t帧\t原实拍行\t灰弧像素\t同列低笔像素\t跨两步低笔像素\t灰弧占眼宽\t低笔占眼宽\t同帧支持比\t上次批次\t上次灰弧\t上次同列低笔"]
    for a in ranked:
        view.append("\t".join(map(str,[a["label"],a["number"],a["id"],"画右"if a["side"]else "画左",a["frame"],a["line"],
            a["grey"],a["dual"],a["linger"],a["grey_fraction"],a["dual_fraction"],a["score"],a["prior"]or"",*a.get("prior_values",["",""])[:2]])))
    base=HOME/package
    files={"phase.jsonl":stream(points),"rank.jsonl":stream(ranked),"delta.jsonl":stream(flags),"manual17.jsonl":stream(notes),
        "top.jsonl":stream(nscore),"重点时点.tsv":"\ufeff"+"\r\n".join(view)+"\r\n"}
    receipt={"script":digest(HERE/"ghost_brief.py"),"scope":MAN,"baseline":digest(HOME/"receipt.json"),
        "inputs":release,"prior":comparison,"stats":tstats,"unique":len(seen),"active":sum(r["moving"]for r in seen.values()),
        "fix":len(fixes&set(seen)),"not_sampled":sorted(fixes-set(seen)),"manual17":sum(bool(r["label"])for r in notes),
        "windows":sum(v["n"]for v in tstats.values())*30,"unique_fix":len(fixes),
        "focus":FOCUS,"core":CORE,"available":{tag:sum(x["label"]==tag for x in seen.values())for tag in tags},
        "repeated_prior":"phase 中 prior 指本次清单内上一个同号试样。delta 以每批原签比较的最近参考为准。先后的试样组合只用于定位，不能冒充一个实包版本。",
        "definition":"score 沿用旧灰段及同列低笔的几何和归一阈值，在单个时点分别计算，仅供排序。强支持要求同帧均满足，本表不要求两个方向俱达门槛。跨两步量另列。screen 为原眼窗所在的实采坐标。行及序号从1计。未覆盖项及原人工判定不撤销。",
        "outputs":{n:save(base/n,s,create)for n,s in files.items()}}
    print(save(base/"receipt.json",encode(receipt,True)+"\n",create),receipt["windows"],receipt["unique"],receipt["fix"],receipt["manual17"],flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true");p.add_argument("--name",required=True)
    a=p.parse_args()
    need(re.fullmatch(r"brief-[0-9a-z-]+",a.name)and len(set(a.labels))==len(a.labels),"只接受新批次名和不重复实采")
    measurement(a.labels,a.name,a.create)
