
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json,sys
from PIL import Image
import numpy as np
prod=Path(r'X:\ZCode Workspace\Galgame\工程\我们没有翅膀——格雷塔迦露德与柳木原\资源组\美术统一\1080p批量超分')
lane=Path(r'X:\ZCode Workspace\Galgame\工程\我们没有翅膀——格雷塔迦露德与柳木原\资源组\美术统一\1080p批量超分\lanes\portrait-face-longrun')
work=lane/"parallel-B-model"
sys.path.insert(0,str(prod))
import produce_portrait_modules as module
from register_portrait_outputs import read_jsonl,file_sha
mod=module.work
def rows(path):return read_jsonl(path) if path.is_file() else []
def latest(path):return {r["job_id"]:r for r in rows(path)}
def files(path):
    return {f.stem:dict(json.loads(f.read_text(encoding="utf8")), evidence=str(f)) for f in sorted(path.glob("*.json"))}
def main():
    pa=ArgumentParser()
    pa.add_argument("--accept",action="store_true")
    pa.add_argument("--review",default="")
    pa.add_argument("--allow-incomplete",action="store_true")
    a=pa.parse_args()
    manual=set(filter(None,a.review.split(",")))
    ids={r["job_id"]:r for r in read_jsonl(module.manifest("parallel-B"))}
    assert len(ids)==120
    attempt=files(work/"tool-attempts")
    thrown=files(work/"application-errors")
    interrupted_file=work/"interrupted-prior-cells.jsonl"
    interrupted=latest(interrupted_file)
    primary=latest(module.RECEIPTS)
    stopped=latest(module.BLOCKED)
    visual=latest(work/"qa/visual-sheets.jsonl")
    outcome=[]
    newready=[]
    checked_fallback=[]
    dims=Counter()
    attempts_ct=Counter()
    for jid,item in ids.items():
        rec=attempt.get(jid)
        if rec:
            x,y,r,b=item["stage_rect"]
            dims[(r-x,b-y)]+=1
            line=f"Return one final PNG exactly {r-x} pixels wide and {b-y} pixels high."
            assert rec["prompt"].startswith(line)
            attempts_ct["tool_result_file"]+=1
        current=primary.get(jid)
        if not current:
            if jid in stopped:
                st=stopped[jid]
                assert rec and not rec.get("ok")
                kind=st["classification"]
                detail=st.get("detail")
            elif jid in thrown:
                kind="local_application_error"
                detail=thrown[jid]["error"]
            elif jid in interrupted and rec is None:
                kind=interrupted[jid]["disposition"]
                detail=interrupted[jid]["cause_qualifier"]
            else:
                kind="awaiting_attributable_result"
                detail=None
            outcome.append({"job_id":jid,"outcome":kind,"detail":detail,
                           "attempt_evidence":rec["evidence"] if rec else None,
                           "application_evidence":thrown[jid]["evidence"] if jid in thrown else None,
                           "checkpoint_evidence":str(interrupted_file) if jid in interrupted else None})
            continue
        r=current
        assert r["wave_id"]=="parallel-B" and r.get("status") in ("ready","review")
        assert r["stage_rect"]==item["stage_rect"]
        box=tuple(r["stage_rect"])
        w,h=box[2]-box[0],box[3]-box[1]
        path=Path(r["output"])
        donor=Path(r["native_candidate"]) if r.get("native_candidate") else None
        composite=Path(r["composite_verification"]["path"])
        master_p=Path(item["master"]["output"])
        assert file_sha(path)==r["output_sha256"]
        if donor:
            assert file_sha(donor)==r["native_candidate_spec"]["sha256"]
        else:
            assert r["delivery_mode"]=="source_preserving_size_adaptation"
            assert r["status"]=="review" and not r["ai_adopted"]
            assert jid in interrupted and r["prior_generation_evidence"]==str(interrupted_file)
        assert file_sha(composite)==r["composite_verification"]["sha256"]
        assert file_sha(master_p)==r["base_output_sha256"]==item["master"]["output_sha256"]
        assert file_sha(Path(item["patch"]))==item["job"]["source_patch"]["sha256"]
        with Image.open(path) as f:
            assert f.format=="PNG" and f.mode=="RGBA" and f.size==(w,h)
        patch=mod.read_rgba(path)
        master=mod.read_rgba(master_p)
        true_patch,support,original_target=mod.component_from_source(item,master)
        assert patch.getchannel("A").tobytes()==true_patch.getchannel("A").tobytes()
        # The source-supported true target constrains any generator-supplied color delta.
        rgb_delta=np.abs(np.asarray(patch.convert("RGB"),dtype=np.int16)-np.asarray(true_patch.convert("RGB"),dtype=np.int16)).max(axis=2)
        eligible=mod.editable_patch_pixels(true_patch,support)
        assert not rgb_delta[~eligible].any()
        assert int((rgb_delta!=0).sum())==r["generated_texture_pixels"]
        assert int(rgb_delta.max())==r["max_absolute_rgb_delta"]
        roundtrip=mod.paste_on_master(master,patch,box)
        assert roundtrip.tobytes()==mod.read_rgba(composite).tobytes()
        pixels,bbox=mod.verify_composite(master,roundtrip,original_target,box)
        assert pixels==r["composite_verification"]["changed_pixels"]
        assert list(bbox)==r["composite_verification"]["difference_bbox"]
        v=visual.get(jid)
        if v:
            assert v["output_sha256"]==r["output_sha256"] and Path(v["visual_check_sheet"]).is_file()
        if a.accept and r["status"]=="review" and r.get("ai_adopted") and jid not in manual:
            assert v,jid
            newready.append(dict(r,status="ready",visual_acceptance_path=v["visual_check_sheet"],
                                 visual_conclusion="原表情、Alpha 和贴回位置目视对照通过，框外 RGBA 逐像素一致。"))
        if a.accept and v and not donor and not r.get("visual_acceptance_path"):
            checked_fallback.append(dict(r,visual_acceptance_path=v["visual_check_sheet"],
                                         visual_conclusion="已目视比对原表情与贴回接缝。旧波次未找回可核实的 AI 回图，原图保真版继续待审。"))
        disposition=("ready" if r["status"]=="ready" or (a.accept and r.get("ai_adopted") and jid not in manual)
                     else "review_ai_retained" if r.get("ai_adopted") else "review_source_preserving_no_ai_detail_adopted")
        outcome.append({"job_id":jid,"outcome":disposition,"output":str(path),"output_sha256":r["output_sha256"],
                        "target_png_size":[w,h],"raw_png_size":r["native_candidate_spec"]["size"] if donor else None,
                        "delivery_mode":r.get("delivery_mode"),"generated_texture_pixels":r["generated_texture_pixels"],
                        "outside_changes":0,"patch_alpha_matched":True,"stage_rect":list(box),
                        "composite":str(composite),"visual_evidence":v["visual_check_sheet"] if v else None,
                        "checkpoint_evidence":str(interrupted_file) if jid in interrupted else None,
                        "prior_generation_state":r.get("prior_generation_state"),
                        "attempt_evidence":rec["evidence"] if rec else None})
    counts=Counter(r["outcome"] for r in outcome)
    if not a.allow_incomplete:
        assert not counts["awaiting_attributable_result"],counts
        assert len(outcome)==120
    receipt_updates=[*newready,*checked_fallback]
    if receipt_updates:
        with mod.lane_write_lock(lane):
            current=rows(module.RECEIPTS)
            most_recent={r["job_id"]:r for r in current}
            for r in receipt_updates:
                match=most_recent[r["job_id"]]
                assert match["wave_id"]=="parallel-B" and match["status"]=="review"
                assert match["output_sha256"]==r["output_sha256"]
            mod.atomic_text(module.RECEIPTS,[*current,*receipt_updates])
    mod.atomic_text(work/"audit.jsonl",outcome)
    summary={"claimed":len(ids),"attempt_files":len(attempt),"passed_png_alpha_and_outside_zero_verification":sum("output" in r for r in outcome),
             "outcomes":dict(counts),"newly_ready":len(newready),
             "visually_checked":sum(bool(r.get("visual_evidence")) for r in outcome),
             "native_exact_target_size":sum(r.get("raw_png_size") is not None and r["raw_png_size"]==r.get("target_png_size") for r in outcome),
             "source_preserving_size_adaptation_review":sum(r.get("delivery_mode")=="source_preserving_size_adaptation" for r in outcome),
             "direct_png_delivery":sum(r.get("delivery_mode")=="direct_model_png" for r in outcome),
             "registered_png_delivery":sum(r.get("delivery_mode")=="registered_to_original" for r in outcome),
             "target_size_distribution":{f"{w}x{h}":c for (w,h),c in dims.items()}}
    (work/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(json.dumps(summary,ensure_ascii=False))
if __name__=="__main__":main()
