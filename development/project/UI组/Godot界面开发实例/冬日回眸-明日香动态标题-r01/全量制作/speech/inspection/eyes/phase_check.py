"""按实际采集与可测帧对归总。旧版可重叠，完整单版检查必须为九个互斥批次。"""
from collections import Counter
import argparse
from pathlib import Path
from audit import read, digest, encode, need, OUT
from line_capture import HERE, R, pin
from line_pass import D, records
from wide_sequence import save
from edge_review import verify

def collect(tag):
    base,ids,summary,edges,bands=verify(tag)
    q=read(base/"pulse.receipt.json")
    need(q["scripts"]==pin(HERE,q["scripts"]) and q["inputs"]==pin(base,q["inputs"]) and
         digest(base/"pulse.jsonl")==q["detail"] and digest(base/"连续复看.tsv")==q["table"],"逐眼时相指纹")
    need(q["label"]==tag and q["items"]==len(ids) and q["frames"]==list(range(46,76)),"采样数")
    rows=[]
    for r in records(base/"pulse.jsonl"):
        n=r["number"]
        src=ids[n-1]
        need(src["id"]==r["id"] and 0<=r["eye"]<src["eyes"],"眼睛编号")
        weak={a:v["measured"] for a,v in r["zones"].items() if v["measured"]<29}
        rows.append({"label":tag,"number":n,"eye":r["eye"],"id":r["id"],"moving":r["moving"],
            "side":r["side"],"widths":r["early"],"height":r["orig_height"],"weak":weak,
            "center_upper":r["zones"]["center"]["high"],"center_lower":r["zones"]["center"]["low"],
            "narrow_measured":r["fixed_probe_pairs"],"original_support":r["extended_same_source"],
            "reverse":r["zones"]["center"]["one_frame"],"isolated":r["zones"]["center"]["sudden"],
            "all_steps":{k:v["low"] for k,v in r["zones"].items()}})
    need(len(rows)==len({(r["id"],r["eye"]) for r in rows})==q["eyes"]==sum(v["eyes"] for v in ids),"眼睛数")
    info={"label":tag,"items":len(ids),"active_items":sum(v["moving"] for v in ids),"eyes":len(rows),
          "screens":30*len(ids),"eye_frames":30*len(rows),"possible_steps":29*len(rows),
          "observed":q["available"],"narrow_steps":sum(x["narrow_measured"] for x in rows),
          "early":q["early_ids"],"lower":q["lower"],"upper":q["upper"],
          "center_reverse":sorted({r["id"] for r in rows if r["reverse"]}),
          "center_isolated":sorted({r["id"] for r in rows if r["isolated"]}),
          "weak_center":sorted({r["id"] for r in rows if "center" in r["weak"]}),
          "weak_inner":sorted({r["id"] for r in rows if "inner" in r["weak"]}),
          "weak_outer":sorted({r["id"] for r in rows if "outer" in r["weak"]}),
          "mismatch":q["mismatch"],"receipt":digest(base/"pulse.receipt.json"),
          "trial_inputs":summary["release_sha"],"packed":summary["packed"]}
    for t in q["available"]:
        need(sum(r["weak"].get(t,29) for r in rows)==q["available"][t],"可测帧对")
    return info,rows
def compute(mode,create):
    notes={}
    if mode=="calibration":
        labels=["blinkwide%02d"%x for x in range(23,29)]
        folder=D/"control-steps01"
        control=D/"blinkwide26_blinkwide27_blinkwide28-same"
        comparison=read(control/"receipt.json")
        need(comparison["labels"]==labels[-3:] and comparison["script"]==digest(HERE/"point_transfer.py")
          and comparison["record"]==digest(control/"paired.jsonl") and comparison["table"]==digest(control/"同帧对照.tsv"),
          "三批对照封存已变")
        notes["same_pose"]=digest(control/"receipt.json")
        notes["first_series"]=digest(D/"calibration01/receipt.json")
    else:
        folder=D/(mode+"01")
        m=read(folder/"receipt.json")
        notes["population"]=digest(folder/"receipt.json")
        need(m["purpose"]==mode and m["inputs_all_equal"] and m["code"]==digest(HERE/"line_pass.py"),"缺乏同一版运行记录")
        labels=m["labels"]
    rollup=[]
    raw=[]
    for tag in labels:
        info,rows=collect(tag)
        rollup.append(info);raw.extend(rows)
    keys={(v["label"],v["id"]) for v in raw}
    ids={k[1] for k in keys}
    need(len(keys)==sum(x["items"] for x in rollup),"采集项数")
    if mode=="calibration":
        need([len(u["early"]) for u in rollup]==[0,0,0,11,9,0],"起止双笔对照")
        need([len(u["lower"]) for u in rollup]==[10,5,6,1,2,3],"下缘对照")
        for t in rollup[-3:]:
            need(t["receipt"]==comparison["inputs"][t["label"]]["evidence"],"同位测量摘要")
    else:
        need(len(keys)==len(ids)==m["items"] and [z["trial_inputs"] for z in rollup]==
             [t["release_sha"]for t in m["runs"]],"名单重复、换源或漏项")
    cover={t:sum(z["observed"][t] for z in rollup) for t in ("center","inner","outer")}
    stage={"mode":mode,"versions":labels,"provenance":notes,"unique_ids":len(ids),"items":len(keys),
       "screens":len(keys)*30,"eyes":len(raw),"single_eye_frames":len(raw)*30,"possible_per_band":len(raw)*29,
       "narrow":sum(q["narrow_steps"] for q in rollup),"observed":cover,
       "mismatch":sum(len(q["mismatch"])for q in rollup),"packed":all(q["packed"]for q in rollup),
       "parts":rollup,"code":digest(Path(__file__)),"scope":"按实际批号回查。三条带可部分重合，不能相加作分母。不能以数值代替实拍目视。"}
    stage["observations"]=save(folder/"observations.jsonl","".join(encode(r)+"\n" for r in raw),create)
    print(mode,save(folder/"steps.json",encode(stage,True)+"\n",create),len(keys),len(ids),len(raw),cover)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("mode",choices=("calibration","population","population-kur"))
    p.add_argument("--create",action="store_true")
    a=p.parse_args()
    compute(a.mode,a.create)
