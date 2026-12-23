"""Shortlist variants that may share the already scheduled safe scene's outer frame."""
from pathlib import Path
from collections import defaultdict
import re
import sys
import numpy as np
from PIL import Image
from production_index import jsonl, read_json, write_rows
ROOT=Path(__file__).resolve().parent
PLAN=ROOT.parent/"1080p超分试制_20261125"
INDEX=ROOT/"lanes/background-wave06"
G=Path(r"X:\ZCode Workspace\Galgame\工具\五源素材索引\图片总目录")

def pixels(row):
    with Image.open(G/row["preview"]) as f:
        return np.asarray(f.convert("RGB").resize((120,90),Image.Resampling.LANCZOS),dtype=np.int16)

def stem(row):
    return re.match(r"[a-z_]+\d+",Path(row["source"]["name"]).stem.lower())[0]

def run():
    scope={r["job_id"] for r in jsonl(INDEX/"application-scope-review.jsonl") if r["source"]["source"]=="OTA"}
    rows={r["job_id"]:r for r in jsonl(PLAN/"原画排单.jsonl") if r["job_id"] in scope}
    seen={}
    for no in (13,16,18,19):
        p=ROOT/"lanes"/f"background-wave{no:02}"/"work.json"
        if p.is_file():
            seen.update({r["job_id"]:p.parent.name for r in read_json(p)})
    series=defaultdict(list)
    for jid,lane in seen.items():
        if jid in rows:
            donor=rows[jid]
            series[stem(donor)].append((jid,pixels(donor),lane))
    out=[]
    for j,row in rows.items():
        if j in seen or not series[stem(row)]:
            continue
        src=pixels(row)
        options=[]
        for jid,dest,lane in series[stem(row)]:
            d=np.abs(src-dest).max(2)
            area=float((d>16).mean())
            edges=float(max(d[:,:10].mean(),d[:,-10:].mean()))
            if edges<6 and area<.087:
                options.append({"donor_job":jid,"donor_name":rows[jid]["source"]["name"],"donor_lane":lane,
                                "preview_changed_area_gt_16":round(area,7),"preview_edge_mae_max":round(edges,6),
                                "preview_mae":round(float(d.mean()),6)})
        if not options:
            continue
        best=min(options,key=lambda r:r["preview_changed_area_gt_16"]+.003*r["preview_edge_mae_max"])
        out.append({"job_id":j,"source":row["source"],"best":best})
    write_rows(INDEX/"sibling-visual-candidates.jsonl",out)
    print(len(out))
    for r in out: print(r["source"]["name"],r["best"])
if __name__=="__main__":
    run()

