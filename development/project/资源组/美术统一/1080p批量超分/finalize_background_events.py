"""Close background event jobs without treating unsent source art as editor refusal."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
from PIL import Image
from production_index import aggregate,jsonl,read_json,write_json,write_rows

PROD=Path(__file__).resolve().parent
PLAN=PROD.parent/"1080p超分试制_20261125"
LANES=PROD/"lanes"
OUT=LANES/"background-event-handoff"

# Names in these two sets reflect direct source-frame review. A similar basename
# is a review lead only. It never counts as a tool decision.
CONTENT_HOLD={
    "asu66b","asu67","asu72b","hiy64b","hiy64c","hiy65b","hiy67","kob62c","kob64",
    "mas61","mis62","miy63","nar68","xx_65","e_ten52","kin61",
}


def hashpath(p):
    return sha256(Path(p).read_bytes()).hexdigest()

def run():
    _,ledger,errors=aggregate(PROD,PLAN,[])
    assert not errors,errors
    plans={r["job_id"]:r for r in jsonl(PLAN/"原画排单.jsonl")}
    scope={r["job_id"]:r for r in jsonl(LANES/"background-wave06/application-scope-review.jsonl")}
    numbered={r["job_id"]:r["number"] for r in jsonl(PROD/"ledger/background-review-index.jsonl")}
    dispatched={}
    for lane in (13,14,15,16,18,19):
        p=LANES/f"background-wave{lane:02}"
        for jid in read_json(p/"dispatch.json")["jobs"]:
            assert jid not in dispatched and jid in scope
            dispatched[jid]=p.name
    returned={}
    actual_moderation={}
    for p in LANES.glob("background-wave*/imagegen-results.json"):
        work={r["name"]:r["job_id"] for r in read_json(p.parent/"work.json")}
        for row in read_json(p):
            jid=work[row["name"]]
            if jid in scope and row.get("path"):
                assert Path(row["path"]).is_file()
                assert hashpath(row["path"])==row["raw_sha256"]
                returned[jid]=row
    for p in LANES.glob("background-wave*/explicit-tool-refusals.jsonl"):
        for row in jsonl(p):
            jid=row["job_id"]
            if jid not in scope:
                continue
            assert row["received_generated_file"] is False and row["attempted"] is True
            assert hashpath(row["tool_receipt"])==row["tool_receipt_sha256"]
            actual_moderation[jid]=row
    assert not (set(returned)&set(actual_moderation))
    native_2x={r["job_id"]:r for r in jsonl(LANES/"background-prior-deliveries/verified-sources-2x.jsonl")}
    parent_refused={}
    for lane in ("background-wave17","background-wave20"):
        for row in jsonl(LANES/lane/"native-edge-evidence.jsonl"):
            parent=row["donor_job"]
            if parent in actual_moderation:
                assert row["eligible_geometry"]
                parent_refused[row["target_job"]]=parent
    jobs=[]
    for j,b in scope.items():
        reg=ledger[j]
        plan=plans[j]
        rec=reg.get("receipt") or {}
        named=Path(b["source"]["name"]).stem.lower()
        row={"number":numbered[j],"job_id":j,"owner":"background","formal_art_roles":plan["art_roles"],
             "original":b["source"],"official_original_use":b["formal_category_detail"],
             "editor_attempted":j in dispatched,"editor_return_present":j in returned,"editor_lane":dispatched.get(j)}
        if rec.get("output"):
            p=Path(rec["output"])
            actual=hashpath(p)
            assert actual==rec["output_sha256"]
            pr=rec.get("verification") or {}
            with Image.open(p) as im:
                assert im.size==(1920,1080) and im.format=="PNG"
                if pr.get("source_content_protected_rgba"):
                    crop=im.convert("RGBA").crop(pr["source_content_box"])
                    assert sha256(crop.tobytes()).hexdigest()==pr["source_content_stage_sha256"]
            row.update(status="ready" if reg["status"]=="ready" else "review",
                       path=str(p),sha256=actual,stage=[1920,1080],
                       origin=rec.get("asset_generation_scope"),reason=rec.get("reason"))
        elif j in actual_moderation:
            ev=actual_moderation[j]
            row.update(status="explicit_tool_refusal",moderation_stage=ev["tool_moderation_stage"],
                       moderation_categories=ev["tool_moderation_categories"],
                       evidence=ev["tool_receipt"],evidence_sha256=ev["tool_receipt_sha256"],
                       reason="本次编辑返回明确拒绝，保留原工单。原图 H 属性不据工具标签推定。")
        elif j in returned:
            row.update(status="review_unregistered_editor_frame",raw=returned[j]["path"],
                       raw_sha256=returned[j]["raw_sha256"],reason="实际回图待与原场几何对齐。")
        elif j in dispatched:
            row.update(status="dispatched_no_file",reason="本次已送编辑，但未取得可验文件或可归档的明确拒绝。")
        elif j in parent_refused:
            row.update(status="not_submitted_dependency",donor_job=parent_refused[j],
                       reason="同构图供体未产出，本变体保持原画，未提交工具。")
        elif named in CONTENT_HOLD:
            row.update(status="not_submitted_content_scope",reason="画面预检后留原，未发送编辑工具。")
        else:
            row.update(status="not_submitted_source_review",reason="该原画尚未明确纳入安全扩绘范围，保留原图。")
        if j in native_2x and not row.get("path"):
            row["existing_verified_2x_reference"]=native_2x[j]["legacy_2x_source"]
            row["existing_verified_2x_sha256"]=native_2x[j]["legacy_2x_file_sha256"]
        jobs.append(row)
    assert len(jobs)==len(set(r["number"] for r in jobs))==205
    OUT.mkdir(parents=True,exist_ok=True)
    write_rows(OUT/"event-owner-handoff.jsonl",jobs)
    states=Counter(row["status"] for row in jobs)
    out={"ownership_jobs":205,"formal_background_and_cg":sum("cg" in r["formal_art_roles"] for r in jobs),
       "status_counts":states,"actual_editor_attempts":len(dispatched),"actual_editor_frames":len(returned),
       "explicit_tool_refusals":len(actual_moderation),
       "explicit_tool_refusals_formal_dual_role":sum("cg" in actual_moderation[x]["formal_art_roles"] for x in actual_moderation),
       "produced_widescreen_pngs":states["ready"]+states["review"],
       "existing_2x_reference_available_without_widescreen":sum("existing_verified_2x_reference" in r for r in jobs),
       "receipt_errors":len(errors),"handoff_sha256":hashpath(OUT/"event-owner-handoff.jsonl")}
    write_json(OUT/"summary.json",out)
    print(out)

if __name__=="__main__":
    run()

