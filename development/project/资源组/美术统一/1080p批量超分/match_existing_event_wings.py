"""Find source-compatible CG renders by full-image appearance and edge evidence."""
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image
import sys

from production_index import aggregate, jsonl, write_rows, write_json

PROD=Path(__file__).resolve().parent
STAGE=PROD/"lanes/background-wave06"
PLAN=PROD.parent/"1080p超分试制_20261125"
GALLERY=Path(r"X:\ZCode Workspace\Galgame\工具\五源素材索引\图片总目录")

def image(row):
    path=GALLERY/row["preview"]
    with Image.open(path) as f:
        return np.asarray(f.convert("RGB").resize((90,68),Image.Resampling.LANCZOS),dtype=np.float32)

def selected(r):
    return tuple(r["geometry"]["provisional_content_rect"])

def pack_image(row):
    a=image(row)
    centered=a-a.mean(axis=(0,1),keepdims=True)
    norm=centered/(np.linalg.norm(centered)+.001)
    return a,norm

def main():
    _,ledger,err=aggregate(PROD,PLAN,[])
    ids={r["job_id"] for r in jsonl(STAGE/"application-scope-review.jsonl")}
    plans=list(jsonl(PLAN/"原画排单.jsonl"))
    candidates=[]
    owned=[r for r in plans if r["job_id"] in ids]
    for r in plans:
        key=r["job_id"]
        if r["queue_kind"]!="cg":
            continue
        state=ledger[key]
        rc=state.get("receipt") or {}
        out=rc.get("output")
        if state["status"] not in {"ready","review"} or not out or not Path(out).is_file() or not r.get("preview"):
            continue
        candidates.append((r,state,*pack_image(r)))
    report=[]
    flags=Counter()
    for target in owned:
        a,n=pack_image(target)
        result=[]
        for ref,state,b,m in candidates:
            if selected(ref)!=selected(target):
                continue
            d=np.abs(a-b)
            normalized=float(np.sum(n*m))
            total=float(d.mean())
            edge_means=[float(d[:,:10].mean()),float(d[:,-10:].mean())]
            if normalized<.8 or total>36:
                continue
            result.append({"job_id":ref["job_id"],"formal_card":ref["card"],"source":ref["source"],
               "rgba_mae_proxy":round(total,3),"edge_mae_proxy":[round(x,3) for x in edge_means],
               "centered_correlation":round(normalized,5),"status":state["status"],
               "output":state["receipt"]["output"]})
        ranked=sorted(result,key=lambda c:(c["rgba_mae_proxy"]+.35*max(c["edge_mae_proxy"])))
        strong=[c for c in ranked if c["rgba_mae_proxy"]<=11 and max(c["edge_mae_proxy"])<=10 and c["centered_correlation"]>=.93]
        flags["strong_candidate_targets"]+=bool(strong)
        flags["potential_candidate_targets"]+=bool(ranked)
        report.append({"job_id":target["job_id"],"source":target["source"],"image_neighbors":ranked[:3],"strong_preliminary":strong[:3]})
    write_rows(STAGE/"cg-existing-wings-shortlist.jsonl",report)
    write_json(STAGE/"cg-existing-wings-tally.json",{"owned":len(owned),"staged_distinct_cg":len(candidates),"preliminary":flags,
        "proof_scope":"existing CG frame and common central stage geometry, preview screen only; reuse requires full native and visual confirmation"})
    print(dict(flags))
    for row in report:
        if row["strong_preliminary"]:
            print(row["source"]["source"],row["source"]["name"],[(x["source"]["source"],x["source"]["name"],x["rgba_mae_proxy"],x["edge_mae_proxy"],x["status"]) for x in row["strong_preliminary"]])

if __name__=="__main__":
    main()

