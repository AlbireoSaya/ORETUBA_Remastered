"""Reconcile the fixed parallel-D face components with native editor returns."""
from argparse import ArgumentParser
import errno
import importlib.util
import json
from pathlib import Path
import sys
import time

from PIL import Image


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("face_wave_reconcile", HERE.parent / "parallel-A-model/reconcile.py")
common = importlib.util.module_from_spec(spec)
cache_state = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    spec.loader.exec_module(common)
finally:
    sys.dont_write_bytecode = cache_state
common.HERE = HERE
common.WAVE = "parallel-D"
pipeline = common.pipeline
pipeline.configure(common.WAVE)
work = common.work


def rgba_identity(filename):
    with Image.open(filename) as source:
        rgba = source.convert("RGBA")
        return (rgba.size, work.sha_pixels(rgba))


def reuse_verified_return(job_id, donor_id):
    item = common.planned()[job_id]
    path = HERE / f"{job_id}.json"
    with work.lane_write_lock(pipeline.LANE):
        records = pipeline.optional_rows(pipeline.RECEIPTS)
        latest = {r["job_id"]: r for r in records}
        if job_id in latest or job_id in common.failures():
            print(job_id, "already registered")
            return
        donor = latest[donor_id]
        donor_inputs = donor["actual_edit_inputs"]
        target_inputs = [item["patch"], item["context"]]
        assert donor["ai_adopted"] and not donor.get("model_panel_recovery"), donor_id
        identities = [rgba_identity(filename) for filename in target_inputs]
        assert identities == [rgba_identity(filename) for filename in donor_inputs], job_id
        hint = donor["tool_receipt"]
        native = work.MODEL_PATH.search(hint)
        assert native, donor_id
        native_path = Path(native[1])
        assert work.file_sha(native_path) == donor["native_candidate_spec"]["sha256"], donor_id
        delivery = {
            "job_id": job_id, "ok": True, "attempt": 1, "prompt": donor["prompt"],
            "hint": hint, "raw": str(native_path),
            "base64_chars": 4 * ((native_path.stat().st_size + 2) // 3),
            "reused_from_job_id": donor_id,
        }
        common.verify_tool_return(delivery)
        candidate = work.process_one(item, delivery)
        assert candidate["ai_adopted"], job_id
        candidate["generation_attempted"] = False
        candidate["reused_model_return"] = {
            "donor_job_id": donor_id, "native_sha256": work.file_sha(native_path),
            "donor_actual_edit_inputs": donor_inputs, "equal_edit_input_rgba": identities,
        }
        temp = path.with_suffix(".writing")
        temp.write_text(json.dumps(delivery, ensure_ascii=False), encoding="utf-8")
        temp.replace(path)
        work.atomic_text(pipeline.RECEIPTS, [*records, candidate])
    print(job_id, "reused", donor_id, candidate["generated_texture_pixels"])


def apply_deliveries():
    items = common.planned()
    with work.lane_write_lock(pipeline.LANE):
        existing = common.latest() | common.failures()
    for result in common.each_delivery(items):
        job_id = result["job_id"]
        if job_id in existing:
            continue
        donor_id = result.get("reused_from_job_id")
        if donor_id:
            reuse_verified_return(job_id, donor_id)
            continue
        if result["ok"]:
            common.verify_tool_return(result)
        with work.lane_write_lock(pipeline.LANE):
            if job_id in common.latest() or job_id in common.failures():
                continue
            if result["ok"]:
                work.apply_delivery([result])
            else:
                pipeline.apply([result])


def with_lane_retry(action):
    for attempt in range(3):
        try:
            action()
            return
        except OSError as error:
            if error.errno not in (errno.EACCES, errno.EDEADLK) or attempt == 2:
                raise
            time.sleep(attempt + 1)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("apply", "pages", "verify", "accept", "recover", "reuse"))
    cli.add_argument("--reviewed-pages", type=int, nargs="+")
    cli.add_argument("--reuse-pair", nargs=2, metavar=("JOB", "DONOR"))
    args = cli.parse_args()
    actions = {
        "apply": apply_deliveries,
        "pages": lambda: common.pages(common.planned(), common.latest(), common.failures()),
        "accept": lambda: common.accept_pages(args.reviewed_pages or []),
        "recover": common.recover_panels,
        "reuse": lambda: reuse_verified_return(*args.reuse_pair),
        "verify": common.verify,
    }
    with_lane_retry(actions[args.command])

