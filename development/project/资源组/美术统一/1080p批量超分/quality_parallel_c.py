"""Build and attest segmented visual checks for parallel-C."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

import numpy as np
from PIL import Image,ImageDraw
import process_face_modules as work
import produce_portrait_modules as queue
from reconcile_parallel_c import atomic_with_windows_read_retry
from production_index import write_json,write_rows

WAVE="parallel-C"
LANE=queue.LANE
PATH=LANE/"parallel-C-model"
MANIFEST=queue.optional_rows(queue.manifest(WAVE))
ALL={r["job_id"] for r in MANIFEST}
assert len(ALL)==145
PER_PAGE=18

def sha(p):
    return sha256(Path(p).read_bytes()).hexdigest()

def crop_side(path,t,margin):
    l,a,r,b=t["stage_rect"]
    rgba=work.read_rgba(Path(path))
    return rgba.crop((max(l-margin,0),max(a-margin,0),min(r+margin,rgba.width),min(b+margin,rgba.height)))

def thumb(canvas,img,x,y,maxw,maxh):
    img=img.copy()
    img.thumbnail((maxw,maxh),Image.Resampling.LANCZOS)
    canvas.paste(img,(x+(maxw-img.width)//2,y+(maxh-img.height)//2),img.getchannel("A"))

def rows():
    return {r["job_id"]:r for r in queue.optional_rows(queue.RECEIPTS) if r["job_id"] in ALL}

def page(no):
    base=(no-1)*PER_PAGE
    manifest=MANIFEST[base:base+PER_PAGE]
    events=rows()
    subset=[]
    for ix,item in enumerate(manifest,base):
        rec=events.get(item["job_id"])
        if rec:
            subset.append((ix,item,rec))
    if not subset:
        return
    w,h=420,139
    canvas=Image.new("RGB",(w*3,h*((len(subset)+2)//3)),"#222730")
    label=ImageDraw.Draw(canvas)
    evidence=[]
    for ix,(listing,item,record) in enumerate(subset):
        x,y=w*(ix%3),h*(ix//3)
        name=item["job"]["target"]["name"]
        stage=record["composite_verification"]
        phrasing="model detail" if record["ai_adopted"] else "original only"
        label.text((x+4,y+3),f"{listing+1:03d} {name} | {record['job_id'][-8:]} | {phrasing}",fill="white")
        for j,f in enumerate(("Original expression","Delivered patch","Adopted master + patch")):
            label.text((x+7+j*138,y+19),f,fill="#c8ccd5")
        thumb(canvas,work.read_rgba(Path(item["patch"])),x+1,y+35,136,97)
        thumb(canvas,work.read_rgba(Path(record["output"])),x+139,y+35,136,97)
        thumb(canvas,crop_side(stage["path"],item,26),x+277,y+35,136,97)
        evidence.append({"job_id":record["job_id"],"output_sha256":record["output_sha256"],"main_sha256":record["base_output_sha256"],
             "geometry":record["stage_rect"],"has_compatible_model_detail":record["ai_adopted"],"sheet_number":no})
    filepath=PATH/f"result-group-{no:02d}.jpg"
    canvas.save(filepath,quality=93)
    write_json(PATH/f"result-group-{no:02d}.json",evidence)
    print(no,len(evidence))

def accept(no,rejected):
    page_path=PATH/f"result-group-{no:02d}.jpg"
    proof=json.loads((PATH/f"result-group-{no:02d}.json").read_bytes())
    attest={r["job_id"]:r for r in proof}
    changed=[]
    with work.lane_write_lock(LANE):
        all_receipts=queue.optional_rows(queue.RECEIPTS)
        active=rows()
        for ident,pin in attest.items():
            r=active[ident]
            if r["status"]!="review" or not r["ai_adopted"] or ident in rejected:
                continue
            assert pin["output_sha256"]==r["output_sha256"]==sha(r["output"])
            assert sha(r["base_output"])==r["base_output_sha256"]==pin["main_sha256"]
            comp=r["composite_verification"]
            assert comp["pixels_outside_rect_unchanged"] and comp["patch_alpha_matches_source_target_rect"]
            assert sha(comp["path"])==comp["sha256"]
            changed.append(dict(r,status="ready",visual_acceptance_path=str(page_path),
                                 visual_acceptance_sha256=sha(page_path),
                                 visual_conclusion="贴回既有主图目视检查，原表情和脸框对齐，源 Alpha 及框外逐像素保持。"))
        if changed:
            atomic_with_windows_read_retry(queue.RECEIPTS,[*all_receipts,*changed])
    print(no,"accepted",len(changed))

def audit():
    events=rows()
    unseen={r["job_id"]:r for r in queue.optional_rows(queue.BLOCKED) if r["job_id"] in ALL and r["job_id"] not in events}
    native_records={}
    active=0
    for jid,r in events.items():
        target=Path(r["output"])
        result=work.read_rgba(target)
        a,b,c,d=r["stage_rect"]
        assert list(result.size)==[c-a,d-b]
        assert sha(target)==r["output_sha256"]
        raw=Path(r["native_candidate"])
        assert sha(raw)==r["native_candidate_spec"]["sha256"]
        compare=r["composite_verification"]
        assert sha(compare["path"])==compare["sha256"]
        assert sha(r["base_output"])==r["base_output_sha256"]
        stage=work.read_rgba(Path(compare["path"]))
        prior=work.read_rgba(Path(r["base_output"]))
        actual=np.asarray(stage); master=np.asarray(prior)
        assert np.array_equal(np.asarray(result),actual[b:d,a:c])
        for a0,b0,c0,d0 in ((0,0,prior.width,b),(0,d,prior.width,prior.height),(0,b,a,d),(c,b,prior.width,d)):
            assert np.array_equal(actual[b0:d0,a0:c0],master[b0:d0,a0:c0])
        assert work.sha_pixels(result.getchannel("A"))==r["output_spec"]["alpha_sha256"]
        assert compare["full_target_resampled_alpha_matches"] and compare["patch_alpha_matches_source_target_rect"]
        native_records[jid]={
            "job_id":jid,"status":r["status"],"output":str(target),"output_sha256":r["output_sha256"],
            "stage_rect":r["stage_rect"],"source":r["source"],"source_patch_sha256":r["source_patch"]["sha256"],
            "raw_path":str(raw),"raw_sha256":r["native_candidate_spec"]["sha256"],
            "delivery_mode":r["delivery_mode"],"alpha_range":r["output_spec"]["alpha_range"],
            "model_detail_pixels":r["generated_texture_pixels"],
            "true_raw_output_size":r["native_candidate_spec"]["size"],
            "exact_requested_raw_size":r["native_candidate_spec"]["size"]==list(result.size),
            "new_imagegen_request":not r.get("raw_reuse_verified_inputs",False),
            "reused_raw_from":r.get("raw_reuse_from_job"),"source_alpha_and_outside_rgba_verified":True,
            "model_detail_adopted":r["ai_adopted"],"visual_evidence":r.get("visual_acceptance_path")}
    for jid in ALL-events.keys():
        if jid in unseen:
            r=unseen[jid]
            native_records[jid]={"job_id":jid,"status":"actual_tool_error","classification":r["classification"],
                                 "error":r["detail"],"tool_return":str(PATH/"returns"/f"{jid}.json")}
        else:
            missing=PATH/"reuse-donor-unavailable"/f"{jid}.json"
            if missing.is_file():
                ref=json.loads(missing.read_bytes())
                native_records[jid]={"job_id":jid,"status":"unavailable_identical_input_donor","donor_job":ref["donor_job"]}
            else:
                native_records[jid]={"job_id":jid,"status":"open"}
                active+=1
    out=[native_records[x["job_id"]] for x in MANIFEST]
    assert len(out)==len({r["job_id"] for r in out})==145
    write_rows(PATH/"handoff.jsonl",out)
    summary={"obligations":145,"status_counts":dict(Counter(r["status"] for r in out)),
             "actual_pngs":len(events),"requests_submitted":len(list((PATH/"submitted").glob("*.json"))),
             "requests_returned":len(list((PATH/"returns").glob("*.json"))),
             "request_manifest_sha256":sha(queue.manifest(WAVE)),
             "outputs_with_nonopaque_pixels":sum(x.get("alpha_range",[255])[0]<255 for x in out),
             "direct_size_model_outputs":sum(r.get("exact_requested_raw_size",False) for r in out),
             "reused_pngs":sum(r.get("reused_raw_from") is not None for r in out),
             "pngs_with_model_detail":sum(r.get("model_detail_pixels",0)>0 for r in out),
             "handoff_sha256":sha(PATH/"handoff.jsonl"),"open":active}
    write_json(PATH/"summary.json",summary)
    print(summary)

if __name__=="__main__":
    arg=sys.argv[1]
    if arg=="page":
        for no in map(int,sys.argv[2:]):
            page(no)
    elif arg=="accept":
        accept(int(sys.argv[2]),set(sys.argv[3:]))
    else:
        assert arg=="audit"
        audit()

