"""对已封存的自然眨眼实拍作逐帧逐眼筛疑。标签锁定到真实 ID 和屏幕摘要，仅写数值。"""
import argparse,re
from collections import Counter
from pathlib import Path
import numpy as np
from line_capture import Real,Native,SEL,FRAMES,OUT,PROBE,R,H,encode,read,need,active,digest,pin
from line_sensor import TITLES,measure_eye,fl,xy
from wide_sequence import save
HERE=PROBE.parent
TOOLS=["audit.py","sequence.py","wide_sequence.py","inspect_pixels.py","eye_tips.py","line_capture.py","line_sensor.py","trace_lines.py"]
# The ranking is a lead for review. These cutoffs are not pass or fail.
LIMITS={"new_gap":145,"old_gap":165,"gap":255,"seam":148,"strip":92,"upper":195,"added_top":155,
        "old_top":115,"side":172,"cut":430,"needle":210}
def grade(result):
    base=np.asarray(result["stats"]["source"]["score"])
    warnings=[];ordered=[]
    for k,lim in LIMITS.items():
        detail=result["stats"][k]
        if not detail["peak"]:continue
        top=detail["peak"]
        score=top["score"]
        # A flat truncation should stay near a line, unlike an eyelash or
        # a curved eyelid. Keep the unweighted measurements in evidence.
        if k in ("cut","strip","seam") and top["rms"]>1.5:
            score*=1.5/top["rms"]
        if not result["moving"]:continue
        ratio=score/lim
        ranked=(fl(ratio),k,top["frame"])
        ordered.append(ranked)
        if score>=lim:warnings.append(ranked)
    return sorted(warnings,reverse=True),sorted(ordered,reverse=True)
def focus(c,k,n,eyes):
    r=c.records[k];first,last=c.frames[0],c.frames[-1];tokens=set()
    peaks=[];chosen=[];notes=[];account=[]
    for d in eyes:
        i=d["eye"];side="画右" if d["side"] else "画左"
        warn,worst=grade(d)
        tokens.update(p[1] for p in warn)
        a,b,x,y=d["region"]
        evidence=[]
        for ratio,name,t in (warn[:4] or worst[:1]):
            p=d["stats"][name]["peak"];state=r[t][1]["eyes"]
            selected={"kind":name,"frame":t,"line":r[t][0],"roi":state["roi"],"source":p["source"],
                   "screen":p["screen"],"length":p["length"],"score":p["score"],"relative":ratio}
            evidence.append(selected);peaks.append((ratio,t,name,i,side))
        account.append({"eye":i,"side":d["side"],"region":[a,b,x,y],"rect":d["rect"],"ref":d["open_frames"],
                "events":evidence,"flags":[q[1] for q in warn]})
    for ratio,t,name,i,side in sorted(peaks,reverse=True):
        if name in chosen or len(chosen)>=3:continue
        chosen.append(name);notes.append("%d 帧%s%s"%(t,side,TITLES[name]))
    # Every expression is still subject to all requested frames, even with
    # no threshold flags. Provide neighboring frames to show onset and exit.
    ticks=set()
    for _,t,_,_,_ in sorted(peaks,reverse=True)[:4]:
        ticks.update(f for f in [t-1,t,t+1] if f in r)
    if not ticks:ticks.update([52,64,65,66])
    return {"id":k,"label":c.label,"actor":c.rows[k]["actor"],"number":n,"frame_range":[first,last],
       "frames":sorted(ticks),"line":[r[first][0],r[last][0]],"roi":r[first][1]["eyes"]["roi"],
       "hint":"。".join(notes)+"。" if notes else "原生姿态对照。","eyes":account,"flags":sorted(tokens)}
def analyze(c,ids=None):
    results=[];priorities=[]
    with Native(c) as ar:
        for n,k in enumerate(c.targets,1):
            if ids and k not in ids:continue
            items=[measure_eye(c,k,i,ar) for i,e in enumerate(c.profiles[k]["facial"]["eyes"])]
            details={"id":k,"label":c.label,"number":n,"actor":c.rows[k]["actor"],
                "eyes":items,"frames":list(c.frames),"closure":c.ref[k],
                "marks":[c.records[k][t][0] for t in c.frames],"moving":any(d["moving"] for d in items),
                "ticks":[fl(c.records[k][t][1]["eyes"]["blink"]) for t in c.frames],
                "occlusion":c.profiles[k]["facial"].get("occlusion",""),
                "clipped":any(c.records[k][t][1]["eyes"]["clipped"] for t in c.frames)}
            results.append(details)
            priorities.append(focus(c,k,n,items))
        sources=ar.inputs
    return results,priorities,sources
def report(c,rows,entries,sources):
    eyes=[e for r in rows for e in r["eyes"]]
    closed=Counter(e["original_branch"] for e in eyes if e["moving"])
    basis=Counter(e["reference"] for e in eyes)
    checks=sum(len(t["frames"])*len(t["eyes"]) for t in rows)
    need(len(rows)==len(entries)==len(c.targets) and
         all(len(v["score"])==len(v["width"])==len(c.frames) for e in eyes for v in e["stats"].values()),"缺测")
    targets={k for k in c.targets if c.ref[k]}
    need(set(c.targets)<=sources.keys() and {c.ref[k] for k in targets if k in c.lids}<=sources.keys(),"原画核对缺失")
    need(pin(c.batch,c.identity)==c.identity,"测量期间实拍内容变化")
    return {"label":c.label,"packed":c.packed,"ids":len(rows),"screens":c.n_screens,"eye_samples":checks,
      "eyes":len(eyes),"active":sum(e["moving"] for e in eyes),"reference":dict(basis),
      "closure_alignment":dict(closed),"source_ids":len(sources),"count_flagged":sum(bool(q["flags"]) for q in entries),
      "clipped":[r["id"] for r in rows if r["clipped"]],"max_residual":max(e["anchor_residual_px"] for e in eyes),
      "max_pitch":max(max(e["pitch_px"]) for e in eyes),
      "max_open_native_mae":max(e["open_native_mae"] for e in eyes),"same_run_open":len(c.frames)==30,
      "frames":list(c.frames),"flag_counts":dict(Counter(name for q in entries for name in q["flags"])),
      "score_multiplier":10,"limits":LIMITS,"names":TITLES,"source_map":c.runtime["motion/asset_map.json"],
      "face_runtime":{k:v for k,v in c.runtime.items() if (k.startswith("motion/faces/") or k=="motion/portraits/index.json") and not k.endswith(".uid")},
      "identity":c.identity,"marks":c.identity["landmarks.jsonl"],"rgb":c.identity["eyes.rgb"],"scripts":pin(HERE,TOOLS)}
def run(label,create):
    c=Real(label)
    rows,index,sources=analyze(c)
    info=report(c,rows,index,sources)
    folder=OUT/"lines"/label
    info["outputs"]={"events.jsonl":save(folder/"events.jsonl","".join(encode(x)+"\n" for x in rows),create),
                     "focus.jsonl":save(folder/"focus.jsonl","".join(encode(x)+"\n" for x in index),create),
                     "native.json":save(folder/"native.json",encode(sources)+"\n",create)}
    sha=save(folder/"receipt.json",encode(info,True)+"\n",create)
    print(label,sha,info["ids"],info["eyes"],info["count_flagged"],flush=True)
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("labels",nargs="+");ap.add_argument("--create",action="store_true")
    a=ap.parse_args()
    for label in a.labels:run(label,a.create)
