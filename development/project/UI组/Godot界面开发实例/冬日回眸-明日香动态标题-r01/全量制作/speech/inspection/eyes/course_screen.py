"""同一图号的原画、睁眼、闭眼及全过程。热点是复看请求，不是缺陷判决。"""
from collections import Counter,defaultdict
from statistics import median
from course_capture import VERSION_SHA,LABELS
from line_capture import HERE,OUT,read,digest,pin,need,encode
from line_pass import KUR,CONTROL,records
from wide_sequence import save
from screening import FR, get_rows, compact
OPEN=(46,47,48,74,75)
SHUT=(56,57,58,59)
ROOT=OUT/"lines"
SCREEN_FILES=["course_screen.py","course_capture.py","screening.py","optical_scan.py","course_suite.py","edge_review.py","line_capture.py"]
def data(folder):
    base=["receipt.json","optical.receipt.json","pulse.receipt.json","pairs.receipt.json","edges.receipt.json"]
    idx={}
    for k,name in (("pair","pairs"),("optical","optical"),("events","events"),("edges","motion_edges"),
                   ("skin","skin"),("lens","lens"),("flash","lens.flash"),("curve","lens.curve"),("inner","inner")):
        p=folder/(name+".jsonl");idx[k]=get_rows(p)
        if p.is_file():base.append(p.name)
    for key in ("pulse","fade"):
        p=folder/(key+".jsonl")
        idx[key]=defaultdict(list)
        if p.is_file():
            base.append(p.name)
            for a in records(p):idx[key][a["id"]].append(a)
    idx["marks"]={}
    cheek=folder/"cheek_motion.json"
    if cheek.is_file():
        idx["marks"]={v["id"]:v for v in read(cheek)["items"]};base.append(cheek.name)
    brow=folder/"hiy-c13x-brow.json"
    if brow.is_file():
        q=read(brow);base.append(brow.name)
        idx["brow_ok"]=q["capture"]==read(folder/"receipt.json")["identity"]and all(v["dark"]==181 for v in q["frames"])
    need(all(list(idx[n])==list(idx["events"]) for n in ("pair","optical","pulse","edges")),"逐图输入次序")
    return idx,base

def consensus(edge):
    """保持双证据独立。开眼原虹膜区域中保留的色值是证据，不能当作实际虹膜面积。"""
    f={a["frame"]:a for a in edge["frames"]}
    need(list(f)==FR,"非完整连续帧")
    def obs(ts,k):
        z=[f[t][k] for t in ts if f[t][k]is not None]
        return median(z)if len(z)>=3 else None
    hi=obs(OPEN,"height_px");lo=obs(SHUT,"height_px")
    ir=obs(OPEN,"iris_colour_at_source");ic=obs(SHUT,"iris_colour_at_source")
    support=bool(hi and hi>=8 and ir and ir>=.4 and edge["original_iris_samples"]>=8)
    scans=[]
    for t,v in f.items():
        if not support or v["iris_colour_at_source"]is None or v["height_px"]is None:continue
        height=v["height_px"]/hi
        col=v["iris_colour_at_source"]/ir
        scans.append((t,v["state"],height,col))
    zones=[t for t,b,h,i in scans if .02<b<=.32 and h<.50 and i<.24]
    # Once a severe discrepancy has both kinds of evidence, retain other
    # independently measured low-aperture phases. No artificial padding.
    early=[t for t,b,h,i in scans if .001<b<=.55 and h<.39 and i<.20] if zones else []
    early=sorted(set(early+zones))
    erased=[t for t,b,h,i in scans if .001<b<=.18 and i<.15]
    still=[t for t,b,h,i in scans if b>=.98 and h>.72 and i>.6]
    return {"samples":len(scans),"height_open":hi,"height_closed":lo,"ink_support":edge["support"],
            "iris_open":ir,"iris_closed":ic,"iris_samples":edge["original_iris_samples"],"early":early,
            "lost_iris":erased,"retained":still,"side":edge["side"],"eye":edge["eye"]}

def combine(m,k,segment=None):
    q=m["events"][k];ops=m["optical"][k]["eyes"]
    row=compact(q,ops,m,k)
    row["scope"].update(segment=segment[1] if segment else q["label"],
        segment_number=segment[2] if segment else q["number"],kur=k in KUR,
        closed_frames=list(SHUT),open_checks=list(OPEN))
    row["evidence"]+=["motion_edges.jsonl","optical.jsonl","events.jsonl","native.json"]
    row["measurements"]=[]
    blind=row["blind"]
    anchors={a["side"]:a for a in ops}
    def mark(typ,side,frames,px,norm,score,measure,source,screen=None,peak=None):
        if not frames:return
        ts=sorted(set(frames))
        need(side in anchors and set(ts)<=set(FR)and(peak is None or peak in ts),"线索时相")
        row["items"].append({"type":typ,"side":side,"frames":ts,"peak":peak if peak is not None else ts[0],
         "px":round(float(px),3),"unit":round(float(norm),5),"score":round(float(score),4),
         "measure":measure,"source":source,"screen":screen or []})
    for e in m["edges"][k]["eyes"]:
        side=e["side"];measure=consensus(e)
        row["measurements"].append(measure)
        if not q["moving"]:continue
        if measure["samples"]<30:
            blind.append(str(side)+" 同源虹膜与墨高可同时测 "+str(measure["samples"])+"/30")
        for typ,key,score in (("提前收窄","early",1.85),("早段虹膜骤失","lost_iris",1.35),("闭合仍见原虹膜","retained",1.3)):
            fs=measure[key]
            if not fs:continue
            frame=min(fs,key=lambda t:e["frames"][t-46]["iris_colour_at_source"]*(1 if key!="retained" else -1))
            sample=e["frames"][frame-46]
            mark(typ,side,fs,sample["height_px"],sample["height_px"]/measure["height_open"],score,
                 "可见墨高/本次睁眼高，核对原虹膜区留色及控制时钟","motion_edges.jsonl",peak=frame)
    for f in m["fade"].get(k,[]):
        if not q["moving"]or not f.get("raw"):continue
        p=f["peaks"]
        if min(x["share_60"]for x in p)<.58 or min(x["relative"]for x in p)<.32:continue
        sf=max(p,key=lambda r:r["relative"])
        s=f["side"]
        extreme=abs(f["raw"][24]-f["open"])/max(1,abs(f["shut"]-f["open"]))
        # Outer-ink disappearance is also a natural blink. Never make a
        # stand-alone failure out of the brightening of that ink.
        mark("外眼角集中变化",s,[v for x in p for v in (x["from"],x["from"]+1)],f["columns"],
             f["columns"]/max(1,anchors[s]["width"]),.72+.19*min(1,extreme),
             "原画及实拍睁眼均暗的外角，过半区域在一步内变动达60色阶。原眼线本身也会变浅",
             "fade.jsonl",peak=sf["from"]+1)
        blind.append(str(s)+" 眼角淡出快，睫线和额发交界需比对")
    if k in m["lens"]:
        seq=m["lens"][k]["frames"]
        high={v["t"]:v["left"]for v in seq if v["t"]in (50,69) and v["left"]["strong"]>=6 and
              v["left"]["broad"]>=.089*v["left"]["valid"] and v["left"]["valid"]>0}
        if high:
            peak=max(high,key=lambda t:high[t]["broad"]/high[t]["valid"]);v=high[peak]
            ts=[t for t in m["lens"][k]["mark_left"]if t in (50,51,66,67,68,69)]
            mark("镜片前发亮碎点",0,ts,v["broad"],v["broad"]/v["valid"],1.15,
                "上睫及前发交界原暗现亮点数/有效面积，至少6点被暗线夹住","lens.jsonl",
                [a[:2] for a in v["dots"][:2]],peak)
    if k in m["curve"]:
        need(1 in anchors,"镜片原始画侧")
        w=anchors[1]["height"]
        gaps=[]
        for v in m["curve"][k]["observations"]:
            if v["t"]not in (52,65,66):continue
            for a,b in zip(v["near"],v["near"][1:]):
                if a[2]is None or b[2]is None or b[0]!=a[0]+1 or a[1]<478 or b[1]>489:continue
                size=abs(b[2]-a[2])
                if size>=max(6,.175*w):gaps.append((v["t"],size,[[a[0],a[2]],[b[0],b[2]]]))
        if gaps:
            t,h,xy=max(gaps,key=lambda x:x[1])
            mark("镜片外侧下缘阶差",1,[a[0]for a in gaps],h,h/max(w,1),.91,
                 "相邻两列亮底的高度差/眼高。真实外眼角也可能陡降","lens.curve.jsonl",xy,t)
            blind.append("镜片边缘与眼角重叠，区分露底和真实收尖")
    if k in m["inner"]:
        a=m["inner"][k]
        cols=[(s["t"],x,u,g) for s in a["frames"]if s["t"]in (52,53,64,65,66)
              for x,u,g in s["blank_span"]if 314<=u<=318 and g>=2]
        if cols:
            t,x,u,h=max(cols,key=lambda r:r[-1])
            mark("内眼角暗笔分段",1,[it[0]for it in cols],h,h/max(1,anchors[1]["height"]),.88,
                 "闭睫对应位置相邻两段深色笔画间的亮行数。保留折线可能","inner.jsonl",peak=t)
            blind.append("内角本有笔触，分段不等于断笔")
    if k=="portrait:hiy_c13x" and m.get("brow_ok"):
        row["evidence"].append("原画低眉与同构图平移11px后连续181列，不能按上睫余线清除")
    row["items"].sort(key=lambda t:(-t["score"],t["side"],t["type"]))
    peak=row["items"][0]["score"] if row["items"]else 0.
    row["score"]=peak
    row["priority"]="hot"if peak>=1 else("look"if peak>=.6 else"normal")
    chosen=[a for a in row["items"]if a["score"]>=1]if peak>=1 else row["items"][:1]
    row["frames"]=sorted({t for a in chosen for t in a["frames"]})
    row["hint"]="、".join(dict.fromkeys(a["type"]for a in chosen))or"未达定向筛选值"
    row["blind"]=list(dict.fromkeys(blind))
    row["evidence"]=list(dict.fromkeys(row["evidence"]+[a["source"]for a in row["items"]if a["source"]]))
    return row

def final(c,meta,create=False):
    folder=ROOT/c.label
    need(meta["signature"]==c.identity,"原采集错位")
    inputs,basis=data(folder)
    rows=[combine(inputs,k,seg)for k,seg in zip(c.targets,c.segments,strict=True)]
    need([r["id"]for r in rows]==c.targets and [r["number"]for r in rows]==list(range(1,1+len(rows))),"图号顺序")
    for r in rows:
        k=r["id"]
        need(r["label"]==c.label and r["scope"]["control"]==(k==CONTROL) and
             r["scope"]["reference"]==c.ref[k] and r["source"]==[c.records[k][f][0]for f in FR],"逐行回查 "+k)
        need(all(not (a["peak"] and a["peak"] not in a["frames"])for a in r["items"]),"峰值时相错位 "+k)
        need(all(q["side"]in r["scope"]["eyes"] and set(q["frames"])<=set(FR) for q in r["items"]),"候选范围")
    eye=[x for r in rows for x in r["measurements"]]
    coverage={"windows":len(rows)*30,"eye_frames":len(eye)*30,
      "aperture_and_iris":sum(x["samples"]for x in eye),"eyes":len(eye),
      "steps":read(folder/"pulse.receipt.json")["available"],"max_steps":len(eye)*29,
      "with_blind":sum(bool(r["blind"])for r in rows),"control":sum(r["scope"]["control"]for r in rows),
      "kur":sum(r["scope"]["kur"] for r in rows),"moving":sum(r["scope"]["moving"] for r in rows)}
    basis=list(dict.fromkeys(basis+["course.receipt.json"]+list(meta["sources"])))
    ret={"label":c.label,"n":len(c.targets),"frames":FR,"capture":c.identity,"marks":c.identity["landmarks.jsonl"],
      "rgb":c.identity["eyes.rgb"],"candidate":VERSION_SHA,"basis":pin(folder,basis),"scripts":pin(HERE,SCREEN_FILES),
      "counts":dict(Counter(r["priority"]for r in rows)),"coverage":coverage,"calibration":c.label not in LABELS,
      "scope":"全部真实时相数值，单眼侧0画左，1画右。屏幕点以左上为原点。原眼高取自同次开眼，墨高是可见深色上下边界之差，不能强解为闭眼后的生理下睑。仅列命中时相，不补邻帧。hot 需核，look 供分层优先，normal 仍可漏检。"}
    need(pin(c.batch,c.identity)==c.identity and pin(folder,meta["sources"])==meta["sources"],"筛查期间输入变化")
    ret["output"]=save(folder/"screening.jsonl","".join(encode(r)+"\n"for r in rows),create)
    print(c.label,"screening",save(folder/"screening.receipt.json",encode(ret,True)+"\n",create),
          ret["counts"],coverage,flush=True)
    return rows
