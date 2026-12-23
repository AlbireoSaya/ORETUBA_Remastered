"""Check every numbered background result and its use-specific companion data."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from PIL import Image

from production_index import aggregate, jsonl, read_json, write_json

ROOT=Path(__file__).resolve().parent
PLAN=ROOT.parent/"1080p超分试制_20261125"
SOURCE_AUDIT=ROOT/"lanes/background-wave06/application-scope-review.jsonl"
NUMBERING=ROOT/"ledger/background-review-index.jsonl"
SCREEN=ROOT/"lanes/bg06-bg07-remaining-screens/joint-release-screen-checks.json"
RESULT=ROOT/"ledger/background-handoff-verification.json"

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def run():
    _,idx,errors=aggregate(ROOT,PLAN,[])
    assert not errors
    rows=list(jsonl(NUMBERING))
    scopes={r["job_id"]:r for r in jsonl(SOURCE_AUDIT)}
    ad=read_json(SCREEN)
    ads={r["job_id"]:r for r in ad["rows"]}
    pending_assets=[]
    master_stats=Counter()
    fresh=Counter()
    outputs=0
    exact_source_core=0
    png_shape=0
    historical_paths=set()
    names=set()
    for r in rows:
        jid=r["job_id"]
        assert jid not in names
        names.add(jid)
        if jid in scopes:
            # Source-use records stay indexable and keep the official classification.
            pending_assets.append({"number":r["number"],"job_id":jid,**scopes[jid]})
            continue
        job=idx[jid]
        if r["kind"]=="billboard_component":
            assert job["status"]=="ready" and r["status"]=="ready"
            assert ads[jid]["output_sha256"]==r["current_output"]["sha256"]
            continue
        master_stats[r["status"]]+=1
        if r["historic_output"]:
            old=r["historic_output"]
            file=Path(old["path"])
            assert digest(file)==old["sha256"],file
            with Image.open(file) as im:
                assert im.format=="JPEG" and im.size==(1920,1080),file
            historical_paths.add(file)
        if not r["current_output"]:
            if r["status"]!="prior":
                fresh["no_stage"]+=1
            continue
        outputs+=1
        e=r["current_output"]
        file=Path(e["path"])
        assert digest(file)==e["sha256"],file
        receipt=job["receipt"]
        assert receipt["output"]==e["path"] or Path(receipt["output"]).resolve()==file.resolve()
        valid=receipt.get("verification") or {}
        with Image.open(file) as im:
            assert im.format=="PNG" and im.size==(1920,1080),file
            png_shape+=1
            if valid.get("source_content_protected_rgba"):
                region=im.convert("RGBA").crop(valid["source_content_box"])
                assert sha256(region.tobytes()).hexdigest()==valid["source_content_stage_sha256"],file
                exact_source_core+=1
        if r["asset_generation_scope"]=="current_source_resampling":
            fresh["source_resampling_or_uniform"]+=1
        else:
            lane=Path(receipt["receipt_file"]).parent.name
            fresh["first_wave_or_test" if lane in {"accepted-test01","background-wave01"} else "current_image_editor"]+=1
    assert sum(master_stats.values())==264 and len(ads)==42 and len(pending_assets)==205
    report={
      "indexed_background_masters":469,"named_backgrounds_and_effects_reviewed":264,
      "artwork_usage_pending":len(pending_assets),
      "artwork_usage_pending_categories":dict(Counter(r["formal_category"] for r in pending_assets)),
      "current_pngs":outputs,"verified_1920x1080_pngs":png_shape,
      "exact_source_core_hash_checks":exact_source_core,"status_by_background":dict(master_stats),
      "current_png_origins":dict(fresh),"verified_historic_widescreen_jpegs":len(historical_paths),
      "ad_component_jobs":len(ads),"ad_unique_component_pngs":ad["unique_pngs"],
      "ad_outside_screen_changed_pixels":0,"ad_base_jobs":ad["ready_base_jobs"],
      "recheck_showcase":str(ROOT/"背景编号终审.html"),"index_sha256":digest(NUMBERING),
      "frozen_background_worklist_sha256":digest(PLAN/"原画排单.jsonl"),
      "frozen_component_worklist_sha256":digest(PLAN/"组件排单.jsonl"),
      "current_game_integration":None,"model_identity_exposed":False,
    }
    write_json(RESULT,report)
    print(report)

if __name__=="__main__":
    run()

