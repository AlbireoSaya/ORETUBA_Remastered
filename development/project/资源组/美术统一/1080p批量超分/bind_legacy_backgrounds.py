"""Bind historic wide-screen deliveries to exact originals in today's background worklist."""
from pathlib import Path
import csv
from collections import defaultdict
from hashlib import md5, sha256
from contextlib import suppress

from PIL import Image, ImageDraw
from production_index import aggregate, jsonl, read_json, write_json, write_rows

HERE=Path(__file__).resolve().parent
PLAN=HERE.parent/"1080p超分试制_20261125"
ASSETS=HERE.parent.parent
HIST=ASSETS/"美术统一_交付_16比9"
SCALE=ASSETS/"美术统一_超分"
LANE=HERE/"lanes/background-prior-deliveries"

def tsv(path):
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream,delimiter="\t"))

def file_sha(path):
    return sha256(path.read_bytes()).hexdigest()

def png(path):
    with Image.open(path) as image:
        assert image.format=="PNG",path
        return image.convert("RGBA")

def load_legacy():
    jobs=defaultdict(list)
    for row in jsonl(PLAN/"原画排单.jsonl"):
        if row["queue_kind"]=="background":
            jobs[Path(row["source"]["name"]).stem.lower()].append(row)
    scales={r["统一名"]:r for r in tsv(SCALE/"超分清单.tsv") if r["类别"]=="CG背景"}
    scale_proofs={}
    for name,perhaps in jobs.items():
        if f"{name}.png" not in scales:
            continue
        prior_native=ASSETS/"美术统一/CG背景"/f"{name}.png"
        enlarged=SCALE/"CG背景"/f"{name}.png"
        if not prior_native.is_file() or not enlarged.is_file():
            continue
        rgba=png(prior_native)
        native_hash=sha256(rgba.tobytes()).hexdigest()
        relevant=[r for r in perhaps if native_hash==r["source"]["rgba_sha256"] and list(rgba.size)==r["source"]["native_canvas"]]
        if not relevant:
            continue
        entry=scales[f"{name}.png"]
        if md5(prior_native.read_bytes()).hexdigest()!=entry["输入md5"] or md5(enlarged.read_bytes()).hexdigest()!=entry["输出md5"]:
            continue
        for job in relevant:
            scale_proofs[job["job_id"]]={"job_id":job["job_id"],"source":job["source"],"name":name,
                "original":str(prior_native),"native_rgba_sha256":native_hash,
                "legacy_2x_source":str(enlarged),"legacy_2x_file_sha256":file_sha(enlarged),
                "legacy_2x_canvas":[int(v) for v in entry["输出画布(w,h)"].split("x")]}
    candidates=[]
    excluded=[]
    for ref in tsv(HIST/"交付清单.tsv"):
        finished=ASSETS/ref["新件路径"]
        name=finished.stem
        if not name.startswith("bg"):
            continue
        chain=[r for r in scale_proofs.values() if r["name"]==name]
        native_to_delivery=ASSETS/ref["原件交付层路径"]
        if len(chain)!=1:
            excluded.append({"name":name,"reason":"no_single_current_background_master_with_full_rgba_identity"})
            continue
        if name.startswith(("bg06_","bg06a_","bg06b_","bg07_","bg07a_","bg07b_")):
            excluded.append({"name":name,"reason":"billboard_state_uses_production_composite_with_pinned_base"})
            continue
        if not md5(finished.read_bytes()).hexdigest().startswith(ref["md5"]):
            excluded.append({"name":name,"reason":"old_delivery_md5_does_not_match"})
            continue
        proof=chain[0]
        with Image.open(native_to_delivery) as prev, Image.open(finished) as wide:
            if list(prev.size)!=proof["legacy_2x_canvas"] or wide.size!=(1920,1080):
                excluded.append({"name":name,"reason":"old_input_or_output_canvas_mismatch"})
                continue
        candidates.append({**proof,"historic_receipt":ref["编号"],"historic_wide":str(finished),
            "historic_wide_sha256":file_sha(finished),"legacy_16_9_source":str(native_to_delivery),
            "legacy_16_9_source_sha256":file_sha(native_to_delivery),
            "historic_approval_source":str(HIST/"逐件回执.md"),"historic_method":ref["生成方式"],
            "historic_central_fidelity":"historical_full_canvas_redraw"})
    return candidates,list(scale_proofs.values()),excluded

def sheet(rows,path):
    board=Image.new("RGB",(1440,170*((len(rows)+2)//3)),"#191B21")
    draw=ImageDraw.Draw(board)
    for i,r in enumerate(rows):
        x,y=480*(i%3),170*(i//3)
        draw.text((x+7,y+3),f"{r['name'].upper()} {r['source']['source']} - original / prior widescreen",fill="white")
        for side,key,max_size in [(0,"original",(190,142)),(183,"historic_wide",(285,147))]:
            with Image.open(r[key]) as im:
                im.thumbnail(max_size,Image.Resampling.LANCZOS)
                board.paste(im.convert("RGB"),(x+5+side,y+19))
    board.save(path,quality=90)

def main():
    LANE.mkdir(parents=True,exist_ok=True)
    candidates,scales,excluded=load_legacy()
    write_rows(LANE/"verified-sources-2x.jsonl",scales)
    write_rows(LANE/"verified-prior-widescreen.jsonl",candidates)
    for index in range(0,len(candidates),12):
        sheet(candidates[index:index+12],LANE/f"prior-compare-{1+index//12}.jpg")
    _,current,_=aggregate(HERE,PLAN,[])
    claimed={r["job_id"]:p.parent.name for p in (HERE/"lanes").glob("background-wave*/work.json") for r in read_json(p)}
    write_json(LANE/"reference-summary.json",{
        "legacy_widescreen":len(candidates),"legacy_upscale_verified":len(scales),
        "excluded":excluded,"current_states":{k:{
            "state":current[k]["status"],"existing_lane":claimed.get(k)} for k in (r["job_id"] for r in candidates)},
    })
    print(len(candidates),len(scales),excluded)
if __name__=="__main__":
    main()

