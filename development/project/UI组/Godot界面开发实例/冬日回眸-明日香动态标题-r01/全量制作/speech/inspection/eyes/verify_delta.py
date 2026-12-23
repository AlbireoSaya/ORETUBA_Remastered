"""只读核验逐帧自然眨眼试样。变化的每个真实眼带都要有本次直接查看记录。"""
from pathlib import Path
import json,re,argparse,contextlib,io
from collections import Counter
import numpy as np
from audit import H,P,PROBE,OUT,read,digest,encode,need,askey
from sequence import FRAMES,NATURAL
import verify_blink,natural_data,blink_events,check_trajectories

HERE=PROBE.parent
BASE="09f2bba3fa558c6e9c350e5d478e5afe5528430b2e09281db0cd0c17355b3bcb"

def observations(folder,pin):
    marks=set()
    for rec in read(folder/"viewed.json"):
        i=rec["i"]
        need(rec["label"]==folder.name and rec["metadataSHA256"]==pin and 0<=i<len(NATURAL) and
             rec["id"]==NATURAL[i] and rec["zoom"] in (1,2,3) and re.fullmatch("[a-fA-F0-9]{64}",rec["pngSHA256"]),"查看批次或身份")
        need(set(rec["frames"])<=set(FRAMES) and len(rec["frames"])>0,"查看时刻")
        marks.update((rec["id"],f) for f in rec["frames"])
    return marks

def area(a,b,meta,profile):
    # 眼部标定矩形之外的强变化点只用于寻找错切脸缘的例子，不能自动判错。
    rx,ry,w,h=meta["roi"]
    sx,sy=meta["scale"]
    limit=np.zeros((h,w),bool)
    gy,gx=np.ogrid[ry:ry+h,rx:rx+w]
    for (x,y),q in zip(meta["anchors"],profile["facial"]["eyes"]):
        _,_,rw,rh=q["rect"]
        limit|=(np.abs(gx+.5-x)<.5*rw*sx)&(np.abs(gy+.5-y)<.5*rh*sy)
    d=np.abs(a.astype(np.int16)-b.astype(np.int16)).reshape(h,w,3).max(axis=-1)
    hot=(d>=64)&~limit
    ys,xs=np.where(hot)
    return {"pixels":int(np.count_nonzero(d)),"max":int(d.max()),"strong_inside":int(((d>=64)&limit).sum()),
            "strong_outside":int(hot.sum()),"outside_bounds_xyxy_inclusive":None if not len(xs) else
            [rx+int(xs.min()),ry+int(ys.min()),rx+int(xs.max()),ry+int(ys.max())]}

def compare(label,require_views):
    need(re.fullmatch(r"blink[0-9]{2}[a-z]?",label) and label!="blink01","批次")
    base=H/"release/blink01"
    folder=OUT/"natural"/label
    new=H/"release"/label
    rec=read(folder/"receipt.json")
    prior=HERE/"blink01.freeze.json"
    need(digest(prior)==BASE and read(prior)==verify_blink.review("blink01"),"首批签名、测量、实拍或查看表变化")
    need(rec["batch"]==label and rec["mode"]=="natural" and rec["frames"]==rec["states"]==480 and
         rec["moving_eyes"]==30 and rec["fixed"]==["portrait:aki01k"] and tuple(read(new/"target.json"))==NATURAL,"对照样本")
    need(all(digest(new/p)==h for p,h in rec["captured"].items()) and
         all(digest(HERE/p)==h for p,h in rec["sources"].items()),"实采或计算代码已变")
    need(rec["trajectory_sha256"]==digest(folder/"逐帧.tsv") and rec["rows_sha256"]==digest(folder/"series.jsonl"),"逐项表")
    ev=read(folder/"events.json")
    need(ev["receipt"]==digest(folder/"receipt.json") and ev["script"]==digest(HERE/"blink_events.py") and
         [p["id"] for p in ev["pairs"]]==list(NATURAL),"读数表")
    plan0=read(base/"launch.json")["before"];plan=read(new/"launch.json")["before"]
    diff={k:[plan0.get(k),plan.get(k)] for k in sorted(plan.keys()|plan0.keys()) if plan0.get(k)!=plan.get(k)}
    keys="motion/portraits/index.json"
    need(plan0[keys]==plan[keys]==digest(P.parent/"project"/keys),"原标定变化")
    profiles=askey(read(P.parent/"project"/keys)["portraits"])
    images=[np.memmap(p/"eyes.rgb",mode="r",dtype=np.uint8) for p in (base,new)]
    rows0,rows=[[json.loads(s) for s in (p/"landmarks.jsonl").read_bytes().splitlines()] for p in (base,new)]
    need(len(rows0)==len(rows)==480,"样本行数")
    views=observations(folder,rec["captured"]["landmarks.jsonl"]) if require_views else set()
    affected={k:[] for k in NATURAL}
    shifts=[]
    for n,(left,right) in enumerate(zip(rows0,rows)):
        key=NATURAL[n//30];f=FRAMES[n%30]
        need(left["id"]==right["id"]==key and abs(right["t"]-f/60)<1e-7,"身份时序")
        a,b=left["eyes"],right["eyes"]
        for col in ("id","sha256","parts","recipe_id","source_size","available","roi","anchors","scale","blink","gaze"):
            need(a[col]==b[col],"原画、眼位、视点或动作不同，不能复用旧采集 "+col)
        ai,bi=[im[m["offset"]:m["offset"]+m["bytes"]] for im,m in zip(images,[a,b])]
        need(ai.size==bi.size==3*a["w"]*a["h"]>0,"取景")
        if np.array_equal(ai,bi):continue
        affected[key].append(f)
        shifts.append({"line":n+1,"id":key,"frame":f,**area(ai,bi,b,profiles[key])})
        if require_views:need((key,f) in views,"有未查看的实改屏幕 "+key+" "+str(f))
    counts=Counter(z["frame"] for z in shifts)
    peaks=Counter()
    for z in shifts:peaks[z["id"]]+=z["strong_outside"]
    brief={"batch":label,"changed":len(shifts),"identical":480-len(shifts),"changed_ids":sum(bool(z) for z in affected.values()),
       "viewed":len(views),"frames_changed":dict(counts),"outside_strong_pixels":sum(peaks.values()),
       "outside_top":peaks.most_common(4),"max_mae":ev["summary"]["largest_mae_step"],"step_end":ev["summary"]["max_steps_by_frame"],
       "segments":ev["summary"]["segments"],"max_step":rec["largest_step"],"min_tear_bright":ev["summary"]["tear_zone_min"]}
    return {"summary":brief,"against":"blink01","base_sha256":BASE,"changes":diff,"frames":affected,"per_frame":shifts}

def receipt(label,compute,freeze):
    work=OUT/"natural"/label
    if compute:
        with contextlib.redirect_stdout(io.StringIO()):
            natural_data.data(label,True)
            blink_events.run(label,True)
    doc=HERE/("自然眨眼-"+label+".md")
    data=compare(label,True)
    delta=(encode(data,True)+"\n").encode("utf8")
    out=work/"delta.json"
    if freeze:
        if not out.exists():
            with out.open("xb") as f:f.write(delta)
    need(delta==out.read_bytes(),"场景差量")
    capture=read(work/"receipt.json")
    scripts=(*capture["sources"],"verify_blink.py","verify_delta.py","natural_data.py","blink_events.py","check_trajectories.py",doc.name)
    summary={"summary":data["summary"],"reference":BASE,
        "raw":capture["captured"],"runtime":capture["runtime"],"helpers":capture["helpers"],
        "sources":{s:digest(HERE/s) for s in scripts},"selftest":check_trajectories.test(),
        "evidence":{s:digest(work/s) for s in ("receipt.json","series.jsonl","逐帧.tsv","events.json","viewed.json","delta.json")}}
    signature=HERE/(label+".delta.freeze.json")
    signed=(encode(summary,True)+"\n").encode("utf8")
    if freeze:
        with signature.open("xb") as f:f.write(signed)
    need(signature.read_bytes()==signed,"签名")
    print(encode(data["summary"]),digest(signature))

if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("label")
    args.add_argument("--recompute",action="store_true")
    opt=args.add_mutually_exclusive_group()
    opt.add_argument("--freeze",action="store_true")
    opt.add_argument("--scan",action="store_true",help="查看前先列有变化的实拍，不产生签名")
    a=args.parse_args()
    need(re.fullmatch(r"blink[0-9]{2}[a-z]?",a.label) and a.label!="blink01","批次参数")
    if a.scan:
        result=compare(a.label,False)
        print(encode(result["summary"]));print(encode(result["frames"]));print(encode(result["changes"]))
    else:receipt(a.label,a.recompute,a.freeze)
