"""同次工程候选 29–39 的实机测量回查，不把跨版本同人相加成人数。"""
import argparse
from collections import Counter
from phase_check import collect
from line_capture import HERE,OUT,pin,encode,read,digest,need
from wide_sequence import save
from line_pass import records
import numpy as np
D=OUT/"lines"
CASES=list(range(29,40))
MATE=[(30,32),(31,35),(32,33),(33,34),(34,36),(35,38),(36,37),(38,39)]
def tag(n):return f"blinkwide{n}"
def lights(d):
    q=read(d/"lens.receipt.json");spark=read(d/"lens.flash.receipt.json");bend=read(d/"lens.curve.receipt.json")
    need(q["scripts"]==pin(HERE,q["scripts"])and q["lines"]==digest(d/"lens.jsonl"),"镜片资料")
    need(spark["input"]==bend["basis"]==digest(d/"lens.receipt.json")and
         spark["code"]==digest(HERE/"lens_flash.py")and bend["scripts"]==pin(HERE,bend["scripts"]),"镜片版本")
    need(spark["data"]==digest(d/"lens.flash.jsonl")and spark["table"]==digest(d/"镜片复看.tsv") and
         bend["output"]==digest(d/"lens.curve.jsonl"),"镜片输出")
    samples=list(records(d/"lens.flash.jsonl"))
    need(len(samples)==spark["items"]==q["n"],"镜片项数")
    case=next(r for r in samples if r["id"]=="portrait:hiy05g")
    need(len(case["witness"])==28,"时相见证")
    right=next(r for r in records(d/"lens.curve.jsonl")if r["id"]==case["id"])
    curve={f["t"]:[f["n"],f["raw"]["linear_rms"],f["fractional"]["sag"]]for f in right["observations"]if f["t"]in (52,65,66)}
    return {"lens":q["n"],"probes":q["n"]*30,"near_straight":q["flat_right"],"same_scale":bend["n"],
            "points":sum(z["flashes"]for z in samples),"clustered":sum(z["cluster_pixels"]for z in samples),
            "special":spark["summary_frames"],
            "hiy05g":{"temporal":[case["witness"][t-47]["flashes"]for t in spark["summary_frames"]],"x455_483":curve}}
def collect_stage(create):
    code=pin(HERE,["control_03.py","phase_check.py","edge_review.py","compare_revisions.py","hiy_low_brow.py",
                    "lens_audit.py","lens_flash.py","lens_curve.py","outer_sweep.py","edge_skin.py","mark_audit.py","early_marks.py"])
    labels=[];keys=set();observed=Counter()
    shape={};supplement={}
    for n in CASES:
        label=tag(n);d=D/label
        meta,rows=collect(label)
        keys.update(r["id"]for r in rows)
        labels.append(meta);observed.update(meta["observed"])
        meta["envelope"]={}
        for side in ("upper","lower"):
            a=[abs(r["center_"+side][1]) for r in rows if r["center_"+side]]
            meta["envelope"][side]=[round(float(q),5)for q in np.percentile(a,[50,75,90,95,100])]
        extra={}
        if n>=32:
            q=read(d/"hiy-c13x-brow.json")
            need(pin(HERE,q["scripts"])==q["scripts"] and len(q["frames"])==30 and
                 all(v["outer"]==61 and v["dark"]==181 for v in q["frames"]),"原眉不连续")
            extra["hiy-c13x-brow.json"]=digest(d/"hiy-c13x-brow.json")
        if n in (31,35,38,39):
            shape[label]=lights(d)
            extra.update(pin(d,["lens.receipt.json","lens.flash.receipt.json","lens.curve.receipt.json"]))
        if n==36:
            need(digest(d/"corner.jsonl")==read(d/"corner.receipt.json")["data"],"外角")
            extra["corner.receipt.json"]=digest(d/"corner.receipt.json")
        if n==30 or n>=32:
            need(digest(d/"skin.jsonl")==read(d/"skin.receipt.json")["record"],"肤色")
            extra["skin.receipt.json"]=digest(d/"skin.receipt.json")
        if n!=30:
            need(digest(d/"眼下亮点.tsv")==read(d/"mark.receipt.json")["table"],"亮点")
            extra.update(pin(d,["mark.receipt.json","cheek_motion.json"]))
        supplement[label]=extra
    compared={}
    for left,right in MATE:
        name=tag(left)+"_"+tag(right)+"-delta";d=D/name;rec=read(d/"receipt.json")
        need(rec["output"]==digest(d/"overlap.jsonl")and rec["scripts"]==pin(HERE,rec["scripts"]),"同画面证据")
        compared[name]={"count":rec["counts"],"pin":digest(d/"receipt.json")}
    nkeys=sum(v["items"]for v in labels);eyes=sum(v["eyes"]for v in labels)
    need((nkeys,len(keys),eyes)==(287,112,569) and observed["center"]==eyes*29,"批次数或可测分母")
    result={"series":labels,"count":nkeys,"unique":len(keys),"screens":nkeys*30,"eyes":eyes,
            "eye_frames":eyes*30,"pairs":eyes*29,"observed":dict(observed),"supplement":supplement,"comparisons":compared,
            "lens":shape,"envelope_percentiles":[50,75,90,95,100],"scripts":code,
            "scope":"多轮候选有重复。沿各区独立计可测帧对。原眉反例不撤销旧信号。未把亮点次数当成瑕疵数，不提供等级判定。"}
    print(save(D/"control-steps02"/"steps.json",encode(result,True)+"\n",create),nkeys,len(keys),eyes,dict(observed))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true")
    collect_stage(p.parse_args().create)
