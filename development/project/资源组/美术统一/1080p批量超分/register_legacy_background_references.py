"""Record verified historical PNG-source/JPEG deliveries as references, never as new output."""
from pathlib import Path
from collections import Counter
from production_index import aggregate, jsonl, read_json, write_rows, write_json

PROD=Path(__file__).resolve().parent
LANES=PROD/"lanes"
PLAN=PROD.parent/"1080p超分试制_20261125"
OLD=LANES/"background-prior-deliveries"

def main():
    _,idx,_=aggregate(PROD,PLAN,[])
    claimed={r["job_id"] for path in LANES.glob("background-wave*/work.json") for r in read_json(path)}
    guided={row["job_id"]:row for row in read_json(OLD/"guided-manifest.json")}
    outputs=[]
    for ref in jsonl(OLD/"verified-prior-widescreen.jsonl"):
        job=idx[ref["job_id"]]
        observed=job.get("receipt") or {}
        historical_only=job["job_id"] not in claimed and (job["status"]=="missing" or
                              observed.get("asset_generation_scope")=="historic_reference_only")
        entry={"job_id":job["job_id"],"historic_output":ref["historic_wide"],"historic_output_sha256":ref["historic_wide_sha256"],
              "historic_approved":True,"historical_only":historical_only,"name":ref["name"],"source":ref["source"],
              "historic_approval_source":ref["historic_approval_source"]}
        if not historical_only:
            entry["alternate_current_output"]=observed.get("output")
            entry["alternate_current_output_sha256"]=observed.get("output_sha256")
        if historical_only:
            entry["receipt"]={
                "job_id":job["job_id"],"status":"review","output":ref["historic_wide"],"output_sha256":ref["historic_wide_sha256"],
                "source":{k:ref["source"][k] for k in ("source","key","rgba_sha256")},
                "prompt":"此前人工定稿，保留历史整幅重绘尺寸和原始输出",
                "tool":{"reported_tool":ref["historic_method"],"source":ref["historic_approval_source"]},
                "reason":"旧 16:9 定稿 · 同源像素身份已核 · 本批新图数不计入",
                "asset_generation_scope":"historic_reference_only","new_imagegen_request":False,
                "historic_approved":True}
        guided_row=guided.get(job["job_id"])
        if guided_row:
            entry["protected_center_study_candidate"]=guided_row
        outputs.append(entry)
    write_rows(OLD/"comparison-index.jsonl",outputs)
    write_rows(OLD/"receipts.jsonl",[r["receipt"] for r in outputs if "receipt" in r])
    counts=Counter("historic_only" if r["historical_only"] else "also_current_version" for r in outputs)
    write_json(OLD/"handoff.json",{
        "matched_jobs":len(outputs),"counts":counts,
        "historic_only_receipts_file":str(OLD/"receipts.jsonl"),
        "method":"exact canonical original RGBA8, verified earlier two-times PNG lineage, old 16:9 delivery digest, compare visually",
        "preservation":"Historical art and current versions retained at separate immutable source paths",
        "full_redraw_historic":True,"count_historic_as_current_generation":False})
    print(dict(counts))
if __name__=="__main__":
    main()

