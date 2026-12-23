"""Compose same-coordinate edges from a verified existing, non-explicit CG render."""
from contextlib import ExitStack, closing
from hashlib import sha256
from pathlib import Path
import json
import sys

import numpy as np
from PIL import Image
from prepare_background_wave import OriginalReader
from prepare_background_wave import DEFAULT_DB, read_db, original_db_asset
from production_index import aggregate, jsonl, read_json, write_rows, write_json
from stage_additional_backgrounds import image, extend

PROD=Path(__file__).resolve().parent
PLAN=PROD.parent/"1080p超分试制_20261125"
LANE=PROD/"lanes/background-wave14"
REUSE={"ai_06a","asu05"}

def sha(data):
    return sha256(data).hexdigest()

def run():
    _,index,_=aggregate(PROD,PLAN,[])
    jobs={r["job_id"]:r for r in jsonl(PLAN/"原画排单.jsonl")}
    candidate={r["job_id"]:r["strong_preliminary"][0] for r in jsonl(PROD/"lanes/background-wave06/cg-existing-wings-shortlist.jsonl") if r["strong_preliminary"]}
    rows=read_json(LANE/"work.json")
    out=[]
    scans=[]
    with ExitStack() as stack:
        db=stack.enter_context(closing(read_db(DEFAULT_DB)))
        for t in rows:
            name=t["name"]
            source=t["source_addr"]
            j=t["job_id"]
            paired=candidate[j]
            ref=jobs[paired["job_id"]]
            old=index[ref["job_id"]]
            donor=old["receipt"]
            asset=original_db_asset(db,(ref["source"]["source"],ref["source"]["key"]))
            reader=OriginalReader(stack,{0:asset},None)
            reloaded,_=reader.get(0)
            assert sha(reloaded.tobytes())==ref["source"]["rgba_sha256"]
            native=image(t["input"])
            assert native.size==reloaded.size and sha(native.tobytes())==source["rgba_sha256"]
            changes=np.abs(np.asarray(native,dtype=np.int16)-np.asarray(reloaded,dtype=np.int16)).max(2)
            edge=72
            wings=[changes[:,:edge],changes[:,-edge:]]
            metrics={"original_edge_width_px":edge,
                     "absolute_max_rgb_mae":[round(float(x.mean()),5) for x in wings],
                     "fraction_edge_pixels_differ_gt_16":[round(float((x>16).mean()),7) for x in wings]}
            scans.append({"name":name,"target":source,"donor":ref["source"]["key"],**metrics,"selected":name in REUSE})
            if name not in REUSE:
                continue
            assert max(metrics["absolute_max_rgb_mae"])<3 and max(metrics["fraction_edge_pixels_differ_gt_16"])<.055,metrics
            out_file=Path(donor["output"])
            source_out_sha=sha(out_file.read_bytes())
            if donor.get("output_sha256"):
                assert source_out_sha==donor["output_sha256"]
            canvas=image(out_file)
            assert canvas.size==(1920,1080)
            l,top,r,b=t["geometry"]
            assert (l,top,r,b)==(240,0,1680,1080)
            target=np.asarray(native.resize((r-l,b-top),Image.Resampling.LANCZOS))
            adapted=extend(np.asarray(canvas),target,(l,r))
            assert np.array_equal(adapted[top:b,l:r,:],target)
            p=LANE/"stage"/(name+".png")
            p.parent.mkdir(exist_ok=True)
            Image.fromarray(adapted).save(p,compress_level=6)
            assert image(p).tobytes()==adapted.tobytes()
            out.append({"job_id":j,"name":name,"source":source,"status":"review","output":str(p),
               "output_sha256":sha(p.read_bytes()),"prompt":"保留目标原版构图和表情，复用已存在CG的同构图宽屏边缘。",
               "tool":{"reported_tool":"original RGBA / existing output edge reuse","new_ai_request":False,
                       "donor_job":ref["job_id"],"donor_output":str(out_file),"donor_output_sha256":source_out_sha,
                       "donor_key":ref["source"]["key"],"donor_status_at_selection":old["status"]},
               "reason":"已沿用同构图的现有CG侧翼，源中幅完全保留，随原侧翼稿集中审阅。",
               "asset_generation_scope":"current_existing_cg_edge_reuse",
               "verification":{**metrics,"source_content_box":t["geometry"],"source_content_protected_rgba":True,
                                 "source_content_stage_sha256":sha(target.tobytes())}})
    write_json(LANE/"cross-source-edge-verification.json",scans)
    write_rows(LANE/"candidate-reuse-receipts.jsonl",out)
    print(scans)

if __name__=="__main__":
    run()

