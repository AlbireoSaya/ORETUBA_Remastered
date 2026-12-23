"""Read every active advertisement PNG and confirm each recorded full stage replay."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
from PIL import Image

HOME=Path(__file__).resolve().parent
PROD=HOME.parent.parent
PLAN=PROD.parent/"1080p超分试制_20261125"
sys.path.insert(0,str(PROD))
from production_index import aggregate, jsonl, write_json

def sha(b):
    return sha256(b).hexdigest()

def png(path):
    p=Path(path)
    with Image.open(p) as f:
        assert f.format=="PNG"
        return f.convert("RGBA")

def run():
    _,idx,errors=aggregate(PROD,PLAN,[])
    selected=[r for r in jsonl(PLAN/"组件排单.jsonl")
              if r.get("target",{}).get("key","").startswith(("OT:PIC.LPK/bg06","OT:PIC.LPK/bg07"))]
    rows=[]
    for job in selected:
        card=idx[job["job_id"]]
        base=idx[job["depends_on_master_job"]]
        assert card["status"]==base["status"]=="ready"
        rc,rb=card["receipt"],base["receipt"]
        assert rc.get("base_output_sha256")==base["output_check"]["sha256"]
        part=png(rc["output"])
        background=png(rb["output"])
        box=rc["stage_rect"]
        assert part.size==(box[2]-box[0],box[3]-box[1]) and background.size==(1920,1080)
        alpha=part.getchannel("A")
        replay=background.copy()
        replay.paste(part,tuple(box[:2]),alpha)
        rgba_sha=sha(replay.tobytes())
        x0,y0,x1,y1=(881,452,1090,596)
        changed=np.any(np.asarray(replay)!=np.asarray(background),axis=2)
        assert changed.sum()>0 and changed.sum()==changed[y0:y1,x0:x1].sum()
        verify=rc.get("verification") or {}
        expected=verify.get("actual_composite_rgba_sha256")
        current_method="receipt_rgba_hash"
        if expected is None:
            out=(rc.get("composite") or {}).get("path")
            if out:
                expected=sha(png(out).tobytes())
                current_method="recorded_composite_png"
            else:
                current_method="new_full_rgba_readback"
        if expected is not None:
            assert expected==rgba_sha,(card["job_id"],expected,rgba_sha,current_method)
        rows.append({"job_id":job["job_id"],"base_job_id":base["job_id"],"original_key":job["target"]["key"],
                     "output":rc["output"],"output_sha256":card["output_check"]["sha256"],
                     "base_output_sha256":base["output_check"]["sha256"],"stage_rect":box,
                     "changed_outside_native_screen":0,"actual_composite_rgba_sha256":rgba_sha,"match_scope":current_method})
    assert len(rows)==42
    write_json(HOME/"joint-release-screen-checks.json",{"jobs":len(rows),
        "unique_pngs":len({r["output_sha256"] for r in rows}),
        "ready_base_jobs":len({r["base_job_id"] for r in rows}),
        "expected_composite_checks":dict(Counter(r["match_scope"] for r in rows)),
        "screen_rect_half_open":[881,452,1090,596],"critical_ledger_errors":len(errors),
        "rows":rows})
    print(len(rows),len({r["output_sha256"] for r in rows}),Counter(r["match_scope"] for r in rows))
if __name__=="__main__":
    run()

