"""Continue the direct face-module lane using accepted, exact-raster masters."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw

import process_face_modules as work
from production_index import aggregate, load_worklist, receipt_files
from register_portrait_outputs import file_sha, read_jsonl


LANE = work.ROOT / "lanes/portrait-face-longrun"
RECEIPTS = LANE / "receipts.jsonl"
BLOCKED = LANE / "未产出尝试.jsonl"


def optional_rows(path):
    return read_jsonl(path) if path.is_file() else []


def manifest(wave):
    return LANE / "requests" / f"{wave}.jsonl"


def configure(wave):
    work.LANE = LANE
    work.RECEIPTS = RECEIPTS
    work.RUN = manifest(wave)


def generation_input(row, attempt):
    alpha = work.read_rgba(Path(row["patch"])).getchannel("A")
    return {
        **{k: row[k] for k in ("job_id", "patch", "context", "stage_rect")},
        "transparent": work.model_transparency(alpha),
        "attempt": attempt,
        "target": row["job"]["target"]["name"],
        "source_rect": row["job"]["geometry"]["native_rect"],
        "base_name": row["job"]["base"]["name"],
    }


def prepare(wave, limit):
    path = manifest(wave)
    if path.is_file():
        entries = read_jsonl(path)
    else:
        _, _, plans, _ = load_worklist(work.PLAN)
        _, index, _ = aggregate(work.ROOT, work.PLAN, [])
        locked = {
            r["job_id"] for file in (LANE / "requests").glob("*.jsonl") for r in read_jsonl(file)
        }
        locked.update(r["job_id"] for r in optional_rows(BLOCKED))
        entries = []
        for row in index.values():
            cid = row["job_id"]
            if (row["kind"] != "component" or "portrait" not in row["art_roles"]
                or row["status"] != "missing" or row["blocked_by"] or cid in locked):
                continue
            job = plans[cid]
            parent_id = job["depends_on_master_job"]
            if (not parent_id or job["technical_base_id"] is not None
                or job["geometry"]["native_origin_shift"] != [0, 0]
                or job["geometry"]["native_target_canvas"] != job["base"]["native_canvas"]):
                continue
            master = index[parent_id]["receipt"]
            prepared = work.prepare_entry(job, master)
            prepared["wave_id"] = wave
            entries.append(prepared)
            if len(entries) == limit:
                break
        if entries:
            work.atomic_text(path, entries)
    effective = {r["job_id"]: r for r in optional_rows(RECEIPTS)}
    exhausted = {r["job_id"] for r in optional_rows(BLOCKED)}
    for row in entries:
        cid = row["job_id"]
        if cid in effective or cid in exhausted:
            continue
        print(json.dumps(generation_input(row, 1), ensure_ascii=False))


def rework_false_transparency(wave):
    rows = {r["job_id"]: r for r in read_jsonl(manifest(wave))}
    blocked = {r["job_id"] for r in optional_rows(BLOCKED)}
    for r in wave_entries(wave):
        if r["status"] != "review" or r["ai_adopted"] or r["job_id"] in blocked:
            continue
        subject = rows[r["job_id"]]
        if not subject["transparent"]:
            continue
        request = generation_input(subject, (r.get("attempt") or 1) + 1)
        if not request["transparent"] and request["attempt"] == 2:
            print(json.dumps(request, ensure_ascii=False))


def apply(results):
    failures = optional_rows(BLOCKED)
    exclusions = {row["job_id"] for row in failures}
    assert all(r["job_id"] not in exclusions for r in results if r.get("ok"))
    for result in results:
        if result.get("ok"):
            continue
        error = result.get("error") or "tool returned no attributable image"
        classification = "moderation_blocked" if "moderation_blocked" in error else "tool_failure"
        failure = dict(result, classification=classification, detail=error)
        if failure not in failures:
            failures.append(failure)
    if failures:
        work.atomic_text(BLOCKED, failures)
    work.apply_delivery([r for r in results if r.get("ok")])


def sheet_path(wave):
    return LANE / "qa" / f"{wave}.jpg"


def wave_entries(wave):
    return [r for r in {r["job_id"]: r for r in optional_rows(RECEIPTS)}.values() if r.get("wave_id") == wave]


def sheet(wave):
    entries = wave_entries(wave)
    if not entries:
        return
    manifest_rows = {r["job_id"]: r for r in read_jsonl(manifest(wave))}
    width, height = 436, 188
    rows = (len(entries) + 2) // 3
    overview = Image.new("RGB", (width * 3, rows * height), (235, 238, 243))
    draw = ImageDraw.Draw(overview)
    for i, row in enumerate(entries):
        item = manifest_rows[row["job_id"]]
        x, y = (i % 3) * width, (i // 3) * height
        draw.text((x + 6, y + 4), item["job"]["target"]["name"] + " " + row["job_id"][-8:], fill=(24, 29, 34))
        panels = [
            ("Original", item["patch"]), ("Model", row["native_candidate"]),
            ("Final patch", row["output"]), ("Composition", row["composite_verification"]["path"]),
        ]
        for j, (label, path) in enumerate(panels):
            px = x + j * 108 + 4
            draw.text((px, y + 20), label if path else "No model return", fill=(24, 29, 34))
            if path is None:
                continue
            crop = None
            if label == "Composition" and item["master"]["geometry"]["source_stage_reference"] == [1280, 720]:
                crop = work.content_box(work.read_rgba(Path(path)).getchannel("A"))
            overview.paste(work.view_panel(path, (104, 147), crop), (px, y + 37))
    output = sheet_path(wave)
    output.parent.mkdir(parents=True, exist_ok=True)
    overview.save(output, quality=93)
    print(output)


def accept(wave):
    evidence = sheet_path(wave)
    assert evidence.is_file()
    rows = optional_rows(RECEIPTS)
    accepted = []
    for r in wave_entries(wave):
        if r["status"] != "review" or not r["ai_adopted"]:
            continue
        assert file_sha(Path(r["output"])) == r["output_sha256"]
        proof = r["composite_verification"]
        assert file_sha(Path(proof["path"])) == proof["sha256"]
        accepted.append(dict(
            r, status="ready", visual_acceptance_path=str(evidence),
            visual_conclusion="贴回已验主图。原表情和 Alpha 保留，原位明暗底和框外核对通过。",
        ))
    if accepted:
        work.atomic_text(RECEIPTS, [*rows, *accepted])
    print(wave, "newly accepted", len(accepted))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "rework", "apply", "sheet", "accept"))
    parser.add_argument("wave")
    parser.add_argument("--limit", type=int, default=8)
    args = parser.parse_args()
    configure(args.wave)
    if args.command == "prepare":
        assert args.limit > 0
        with work.lane_write_lock(LANE):
            prepare(args.wave, args.limit)
    if args.command == "rework":
        rework_false_transparency(args.wave)
    if args.command == "apply":
        delivery = json.load(sys.stdin)
        for row in delivery:
            with work.lane_write_lock(LANE):
                apply([row])
    if args.command == "sheet":
        sheet(args.wave)
    if args.command == "accept":
        with work.lane_write_lock(LANE):
            accept(args.wave)

