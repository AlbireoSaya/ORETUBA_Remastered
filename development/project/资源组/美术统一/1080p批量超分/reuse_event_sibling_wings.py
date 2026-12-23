"""Read the original event variants and reuse verified same-composition stage wings."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw
from production_index import aggregate, jsonl, read_json, write_rows, write_json
from stage_additional_backgrounds import image, extend

ROOT=Path(__file__).resolve().parent
PLAN=ROOT.parent/"1080p超分试制_20261125"
lane_name=next((x for x in sys.argv[1:] if x in {"background-wave17","background-wave20"}),"background-wave17")
LANE=ROOT/"lanes"/lane_name

def digest(data):
    return sha256(data).hexdigest()

def boxes(mask):
    y,x=np.where(mask)
    return None if y.size==0 else [int(v) for v in (x.min(),y.min(),x.max()+1,y.max()+1)]

def handle(finish):
    _,idx,_=aggregate(ROOT,PLAN,[])
    targets=read_json(LANE/"work.json")
    options={r["job_id"]:r["best"] for r in jsonl(ROOT/"lanes/background-wave06/sibling-visual-candidates.jsonl")}
    donors={r["job_id"]:r for p in (ROOT/"lanes").glob("background-wave*/work.json") if p.parent.name not in {"background-wave17","background-wave20"} for r in read_json(p)}
    view=Image.new("RGB",(1000,171*((len(targets)+3)//4)),"#171A21"); label=ImageDraw.Draw(view)
    data,recipe=[],[]
    accepted=set((LANE/"accepted-safe-geometry.txt").read_text(encoding="utf8").splitlines()) if finish else set()
    for i,t in enumerate(targets):
        found=options[t["job_id"]]
        old=donors[found["donor_job"]]
        if t["native_canvas"]!=old["native_canvas"] or t["geometry"]!=old["geometry"]:
            continue
        actual=image(t["input"])
        orig=image(old["input"])
        assert digest(actual.tobytes())==t["source_rgba_sha256"] and digest(orig.tobytes())==old["source_rgba_sha256"]
        d=np.abs(np.asarray(actual,dtype=np.int16)-np.asarray(orig,dtype=np.int16)).max(2)
        l,r=d[:,:72],d[:,-72:]
        m=d>16
        bounds=boxes(m)
        proof={"target_job":t["job_id"],"target_name":t["name"],"target":t["source_addr"],
               "donor_job":old["job_id"],"donor_name":old["name"],"donor":old["source_addr"],
               "original_changed_max_gt_16_roi":bounds,"fraction_original_changed_gt_16":round(float(m.mean()),7),
               "original_edge_72_mae":[round(float(k.mean()),6) for k in (l,r)],
               "original_edge_72_fraction_gt_16":[round(float((k>16).mean()),7) for k in (l,r)]}
        exact=not (l.any() or r.any())
        threshold=(max(proof["original_edge_72_mae"])<3.7 and max(proof["original_edge_72_fraction_gt_16"])<.07
                   and proof["fraction_original_changed_gt_16"]<.044)
        data.append({**proof,"eligible_geometry":threshold,"exact_both_edges":exact})
        x,y=250*(i%4),171*(i//4)
        mark=orig.convert("RGB").resize((197,148))
        if bounds:
            draw=ImageDraw.Draw(mark)
            a,b,c,e=bounds
            draw.rectangle((a*197/actual.width,b*148/actual.height,c*197/actual.width,e*148/actual.height),outline="#23ed83",width=2)
        view.paste(mark,(x+2,y+18)); label.text((x+4,y+2),f"{t['name']} <- {old['name']} {threshold}",fill="white")
        if not finish or t["name"] not in accepted or not threshold:
            continue
        neighbor=idx[old["job_id"]]
        rec=neighbor.get("receipt") or {}
        if neighbor["status"] not in {"ready","review"} or not rec.get("output"):
            continue
        parent=Path(rec["output"])
        previous=digest(parent.read_bytes())
        assert not rec.get("output_sha256") or previous==rec["output_sha256"]
        x0,y0,x1,y1=t["geometry"]
        assert (x0,y0,x1,y1)==(240,0,1680,1080)
        plate=np.asarray(image(parent))
        assert plate.shape==(1080,1920,4)
        protected=np.asarray(actual.resize((x1-x0,y1-y0),Image.Resampling.LANCZOS))
        result=extend(plate,protected,(x0,x1))
        assert np.array_equal(result[:,x0:x1,:],protected)
        dest=LANE/"stage"/f"{t['name']}.png"
        dest.parent.mkdir(exist_ok=True)
        Image.fromarray(result).save(dest,compress_level=6)
        assert image(dest).tobytes()==result.tobytes()
        recipe.append({"job_id":t["job_id"],"name":t["name"],"source":t["source_addr"],"status":"review",
          "output":str(dest),"output_sha256":digest(dest.read_bytes()),"prompt":"同原场表情变体，保留目标完整原画，只复用已出图的同构图侧翼。",
          "tool":{"reported_tool":"Pillow source-locked same-composition edge compositing","new_ai_request":False,
                  "donor_job":old["job_id"],"donor_source":old["source_addr"],"donor_output":str(parent),
                  "donor_output_sha256":previous,"donor_state":neighbor["status"]},
          "asset_generation_scope":"current_existing_background_edge_reuse",
          "verification":{**proof,"source_content_box":t["geometry"],"source_content_stage_sha256":digest(protected.tobytes()),
                          "source_content_protected_rgba":True},"reason":"保留此工单原表达，仅接回已验证的同构图侧翼。"})
    view.save(LANE/"verified-difference-on-safe-donor.jpg",quality=90)
    write_rows(LANE/"native-edge-evidence.jsonl",data)
    if finish:
        write_rows(LANE/"candidate-receipts.jsonl",recipe)
    print(dict(Counter(r["eligible_geometry"] for r in data)),len(recipe))

if __name__=="__main__":
    handle("--finish" in sys.argv)

