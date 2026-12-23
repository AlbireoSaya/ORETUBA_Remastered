"""标记自然闭眼定格要回看的相邻帧。对眼心信号、上缘、泪区和运行状态分别统计。"""
from pathlib import Path
import json,re,argparse
from collections import Counter
import numpy as np
from audit import H,OUT,read,digest,encode,write,need
from sequence import FRAMES,NATURAL,lid
from inspect_pixels import rnd

def start_span(progress,threshold):
    return [i for i,p in zip(FRAMES,progress) if p>=threshold]

def ref_window(rows):
    pairs=[]
    for i,r in enumerate(rows):
        need(i==r["number"]-1 and len(r["seconds"])==30 and r["index"]==list(range(i*30+1,i*30+31)),r["id"]+" 行号或取样")
        need(all(abs(t-f/60)<1e-7 for t,f in zip(r["seconds"],FRAMES)),r["id"]+" 非原时刻")
        fixed=r["id"]=="portrait:aki01k"
        expected=[0. if fixed else lid(t) for t in r["seconds"]]
        need(all(abs(z-v)<.0001 for z,v in zip(r["closure"],expected)),"实测开合数量改变")
        item={"id":r["id"],"source":r["source"],"fixed":fixed,"lines":[r["index"][0],r["index"][-1]],"eyes":[]}
        for o in r["eyes"]:
            z=o.get("relative_to_closed")
            v={"eye":o["eye"],"shut_rms":o["closed_rms"],"peak_ink_loss":max(o["light_on_shared_ink"]),
              "counts_ink":o["stable_ink"],"upper_peak":o["upper_peak"],
              "last_distance":o["distance_open"][-1],"max_distance":max(o["distance_open"])}
            i_max=int(np.argmax(o["step"]))
            v["max_advance"]=[FRAMES[i_max],o["step"][i_max]]
            y=o["first_dark_y"]
            diffs=[(abs(u-b),f,rnd(u-b)) for b,u,f in zip(y,y[1:],FRAMES[1:]) if b is not None and u is not None]
            v["upper_largest"]=list(max(diffs)[1:]) if diffs else []
            if z:
                # 0.5 与 0.78 用于对照局部状态间有无第二次接近闭睫，绝非开眼面积。
                half=start_span(z,.5)
                v.update(o["trajectory"])
                v["half_span"]=[half[0],half[-1]] if half else []
                v["max_signal_error"]=rnd(np.max(np.abs(np.asarray(z)-r["closure"])))
            if o["tears"]:
                bright=o["tears"]["bright"]
                v["tear_count"]=o["tears"]["count"]
                v["least_bright"]=[FRAMES[int(np.argmin(bright))],min(bright)]
                v["bright_sealed"]=bright[FRAMES.index(57)]
            item["eyes"].append(v)
        if len(item["eyes"])==2 and all(v.get("half_span") for v in item["eyes"]):
            item["gap_frames"]=[abs(a-b) for a,b in zip(*(v["half_span"] for v in item["eyes"]))]
        pairs.append(item)
    return pairs

def run(label,check):
    need(re.fullmatch(r"blink[0-9]{2}[a-z]?",label),"实拍标签")
    f=OUT/"natural"/label
    p=read(f/"receipt.json")
    actual=read(H/"release"/label/"actual.json")
    need(set(actual["case"].split(","))=={"landmarks","naturaleyes","target"},"应为独立静音自然闭眼窗口")
    need(p["captured"]["actual.json"]==digest(H/"release"/label/"actual.json") and p["rows_sha256"]==digest(f/"series.jsonl"),"读数未固定")
    rows=list(map(json.loads,(f/"series.jsonl").read_bytes().splitlines()))
    need(tuple(r["id"] for r in rows)==NATURAL and p["frames"]==480 and p["frames_per_id"]==30,"自然闭眼样本范围")
    pairs=ref_window(rows)
    all_eyes=[(p["id"],v) for p in pairs for v in p["eyes"]]
    moving=[v for k,v in all_eyes if "segments" in v]
    triples=[v["least_bright"] for k,v in all_eyes if "least_bright" in v]
    need(len(triples)==8 and len(all_eyes)==32,"泪和对照的眼数")
    brief={"eyes":len(all_eyes),"tracked":len(moving),
           "half_spans":[v["half_span"] for v in moving],"max_pair_gap":max((max(p["gap_frames"]) for p in pairs if p.get("gap_frames")),default=None),
           "segments":dict(Counter(v["segments"] for v in moving)),
           "max_steps_by_frame":dict(Counter(v["max_advance"][0] for v in moving)),
           "largest_mae_step":max(v["max_advance"][1] for v in moving),"largest_return_mae":max(v["last_distance"] for v in moving),
           "tear_zone_min":min(t[1] for t in triples),"tear_zone_min_frame":min(triples,key=lambda t:t[1])[0]}
    out={"case":actual["case"],"receipt":digest(f/"receipt.json"),"script":digest(Path(__file__)),
         "summary":brief,"pairs":pairs}
    print(encode(brief,False))
    print(write(f/"events.json",encode(out,True)+"\n",check))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("label")
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    run(a.label,a.check)
