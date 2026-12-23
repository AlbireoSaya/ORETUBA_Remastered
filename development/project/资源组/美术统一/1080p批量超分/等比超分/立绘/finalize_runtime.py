"""Register recovered face crops and publish runtime-sized component receipts."""
from argparse import ArgumentParser
from collections import Counter
from contextlib import closing, ExitStack
from pathlib import Path
from shutil import copy2
import json
import sys

import numpy as np
from PIL import Image, ImageDraw

import produce as sr
import process_face_modules as work


ROOT = sr.OUTPUT
LANE = ROOT / "运行贴图修复"
RETRY = ROOT.parent / "三件补块实际重试.jsonl"
RECEIPTS = ROOT / "receipts.jsonl"
FAILURES = ROOT / "failures.jsonl"
AUDIT = ROOT / "审阅"

# The 29-item visual review retired these raw retry exports. Their registered
# textures and composites remain the evidence, including the alternate for eri02b.
RETIRED_RETRY_TEXTURES = {
    "P-MODULE-7636e99677a355b5": "e4c9f61104ad1de3e0dd3007b56b7bd4acd9cf0ca3142aa0acd710f99e914f6f",
    "P-MODULE-d0d6357de0f28541": "be9143df53b3bf93e77de40c05f034c8acf575d2ea9de4b07e468d95c6652022",
    "P-MODULE-225891d697f81117": "3fab5a1dc4585a367566f758b768fbfb706adf8ba754397976f6f65070e5f3aa",
}


def open_verified(path, checksum):
    sr.require(sr.digest(path) == checksum, f"贴图或基图指纹变化: {path}")
    return work.read_rgba(path)


def verify_retired_retries(job_ids):
    registration = {row["job_id"]: row for row in sr.rows(LANE / "修复回执.jsonl")}
    published = {row["job_id"]: row for row in sr.rows(RECEIPTS)}
    for job_id in job_ids:
        record = registration[job_id]
        current = published[job_id]
        expected = RETIRED_RETRY_TEXTURES[job_id]
        sr.require(record["output_sha256"] == current["master_sha256"] == expected, job_id)
        composite = record["composite_verification"]
        geometry = current["geometry"]
        sr.require(composite["sha256"] == geometry["runtime_composite_verification"]["sha256"], job_id)
        sr.require(record["base_output_sha256"] == geometry["runtime_base_sha256"], job_id)
        rect = tuple(record["stage_rect"])
        sr.require(rect == tuple(geometry["runtime_rect"]), job_id)
        sr.require(record["stage_rect_coordinate_space"] == "accepted_master_local", job_id)
        sr.require(composite["mode"] == "replace_rgba_without_mask", job_id)
        with (
            open_verified(Path(record["output"]), expected) as patch,
            open_verified(Path(record["base_output"]), record["base_output_sha256"]) as base,
            open_verified(Path(composite["path"]), composite["sha256"]) as registered,
        ):
            left, top, right, bottom = rect
            sr.require(patch.size == (right - left, bottom - top), job_id)
            sr.require(0 <= left < right <= base.width and 0 <= top < bottom <= base.height, job_id)
            base.paste(patch, (left, top))
            sr.require(base.size == registered.size and base.tobytes() == registered.tobytes(), job_id)
        print(f"{job_id} 已核对登记贴图和贴回图，原始返图已退出重建")


def published_component(row, actual_registration=None):
    geometry = row["geometry"].copy()
    texture = Path(geometry["runtime_texture_path"])
    base = Path(geometry["runtime_base_path"])
    checksum = geometry["runtime_texture_sha256"]
    sr.require(texture.is_absolute() and base.is_absolute(), row["job_id"])
    patch = open_verified(texture, checksum)
    sr.require(sr.digest(base) == geometry["runtime_base_sha256"], row["job_id"])
    left, top, right, bottom = geometry["runtime_rect"]
    with Image.open(base) as frame:
        sr.require(frame.mode == "RGBA" and patch.size == (right-left, bottom-top), row["job_id"])
        sr.require(0 <= left < right <= frame.width and 0 <= top < bottom <= frame.height, row["job_id"])
    new = {
        **row, "master_path": str(texture), "master_size": list(patch.size), "master_sha256": checksum,
        "master_alpha_sha256": sr.pixels(patch.getchannel("A")),
        "delivery_policy": "registered_runtime_texture", "geometry": geometry,
    }
    if row["master_path"] != str(texture):
        new["archived_independent_candidate"] = {
            k: row[k] for k in ("master_path", "master_size", "master_sha256", "master_alpha_sha256")
        }
        if "independent_master_shared_with" in new:
            new["archived_independent_candidate"]["shared_master_job_id"] = new.pop("independent_master_shared_with")
        if "source_to_master_scale" in geometry:
            new["archived_independent_candidate"]["source_to_master_scale"] = geometry.pop("source_to_master_scale")
        if "raw_registration" in geometry:
            new["archived_independent_candidate"]["raw_registration"] = geometry.pop("raw_registration")
        new["raw_evidence_scope"] = "same_original_independent_model_evidence"
    if actual_registration is not None:
        registration_path, record = actual_registration
        new["runtime_processing_evidence"] = {
            "receipt_path": str(registration_path), "status": record.get("status"),
            "tool": record.get("tool"), "ai_adopted": record.get("ai_adopted"),
            "generation_attempted": record.get("generation_attempted"),
        }
    geometry["alpha_policy"] = "preserve_target_alpha_within_runtime_rectangle"
    return new


def validate_recovered(item, case, decoded, archived_readback):
    planned = item["job"]
    prepared_source = Path(item["patch"])
    runtime_base = Path(item["master"]["output"])
    source = sr.read_patch(prepared_source, planned)
    original, rebuilt = work.native_parts(planned, item["master"], prepared_source)
    sr.require(rebuilt.tobytes() == decoded.tobytes(), "冻结差分无法逐像素贴回实际归档目标")
    raw_path = Path(case["raw_path"])
    sr.require(raw_path.is_absolute() and raw_path.is_file(), "缺少 Codex 原生返图")
    view = work.process_one(item, {
        "ok": True, "prompt": case["prompt"], "hint": f"Codex native PNG as {raw_path} by default",
    })
    staging = open_verified(runtime_base, item["master"]["output_sha256"])
    runtime = open_verified(Path(view["output"]), view["output_sha256"])
    composed = open_verified(Path(view["composite_verification"]["path"]), view["composite_verification"]["sha256"])
    exact = work.target_size(decoded, staging.size)
    rect = tuple(view["stage_rect"])
    sr.require(srgb_delta(staging, composed, rect) == 0, "贴回矩形外像素变化")
    sr.require(composed.getchannel("A").tobytes() == exact.getchannel("A").tobytes(), "整帧原 Alpha 不同")
    reference, changed, _ = work.component_from_source(item, staging)
    ref = np.asarray(reference, dtype=np.int16)
    delivered = np.asarray(runtime, dtype=np.int16)
    delta = np.abs(ref - delivered)
    sr.require(not delta[~work.editable_patch_pixels(reference, changed)].any(), "面部或缝线保护区变化")
    sr.require(int(delta.max()) <= 5, "生成图颜色接管超出核准范围")
    sr.require(runtime.tobytes() == composed.crop(rect).tobytes(), "运行贴图与贴回的像素不一致")
    comparison = {
        "native_original_target_rgba_sha256": sr.pixels(decoded),
        "native_replayed_target_rgba_sha256": sr.pixels(rebuilt),
        "archived_target_readback": archived_readback,
        "native_replay_matches_archived_target_pixel_exactly": True,
        "runtime_target_alpha_pixel_exactly": True,
        "runtime_outside_rectangle_rgba_pixel_exactly": True,
        "runtime_protected_face_and_seams_pixel_exactly": True,
        "generation_rgb_channel_delta_max": int(delta.max()),
        "raw_model_used_only_for_matching_detail": bool(view["generated_texture_pixels"]),
    }
    target_path = LANE / "目标对照" / f"{planned['job_id']}.png"
    work.png(target_path, exact)
    view["archive_comparison"] = {
        **comparison, "target_stage_path": str(target_path), "target_stage_sha256": sr.digest(target_path),
    }
    return view, source


def srgb_delta(base, result, rect):
    original_pixels = np.asarray(base)
    pasted_pixels = np.asarray(result)
    changed = np.any(original_pixels != pasted_pixels, axis=2)
    left, top, right, bottom = rect
    changed[top:bottom, left:right] = False
    return int(changed.sum())


def contact_sheet(cases):
    sheet = Image.new("RGB", (570, 420), (239, 240, 243))
    draw = ImageDraw.Draw(sheet)
    for i, (case, record) in enumerate(cases):
        y = i * 140
        draw.text((5, y + 4), case["job_id"], fill=(22, 28, 37))
        crop = tuple(record["stage_rect"])
        panels = [
            ("Bound base", record["base_output"], crop),
            ("Archive target", record["archive_comparison"]["target_stage_path"], crop),
            ("Registered runtime", record["output"], None),
            ("Pasted result", record["composite_verification"]["path"], crop),
        ]
        for j, (label, path, box) in enumerate(panels):
            x = j * 142
            draw.text((x + 5, y + 19), label, fill=(22, 28, 37))
            sheet.paste(work.view_panel(Path(path), (134, 102), box), (x + 5, y + 35))
    output = LANE / "贴回对照.png"
    sheet.save(output)
    return output


def prepare_recoveries(history, cases):
    plan = {j["job_id"]: j for j in sr.rows(sr.PLAN / "组件排单.jsonl") if "portrait" in j["art_roles"]}
    actual = []
    published = []
    work.LANE = LANE
    LANE.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(sr.ROOT.parents[2] / "编程组/统一素材索引"))
    from asset_index import DEFAULT_DB, read_db
    from build_portrait_expressions import OriginalReader, original_db_asset
    with ExitStack() as stack:
        database = stack.enter_context(closing(read_db(DEFAULT_DB)))
        targets = [(plan[case["job_id"]]["target"]["source"], plan[case["job_id"]]["target"]["key"]) for case in cases]
        originals = {key: original_db_asset(database, key) for key in targets}
        reader = OriginalReader(stack, originals, None)
        for number, (case, key) in enumerate(zip(cases, targets, strict=True), 1):
            job = plan[case["job_id"]]
            base = history[job["depends_on_master_job"]][-1]
            item = work.prepare_entry(job, base)
            sr.require(Path(case["source_path"]) == Path(item["patch"]), "实际工具输入与冻结补块来源不一致")
            decoded, readback = reader.get(key)
            record, source = validate_recovered(item, case, decoded, readback)
            record["tool_request_path"] = str(RETRY)
            record["tool_request_line"] = number
            record["tool_artifact_original_path"] = case["raw_path"]
            record["status"] = "ready"
            actual.append((case, record))
            geometry = {
                **job["geometry"], **sr.runtime_binding(record), "base_job_id": job["depends_on_master_job"],
                "technical_base_id": job["technical_base_id"], "source_context_key": job["source_context_key"],
                "target_source_identity": job["target"], "runtime_png_reuses_previous_registration": False,
                "runtime_archive_comparison": record["archive_comparison"],
                "nominal_runtime_rect": record["nominal_work_rect"],
            }
            candidate = {
                "job_id": job["job_id"], "kind": "component", "source_path": case["source_path"],
                "source_size": list(source.size), "source_sha256": sr.digest(Path(case["source_path"])),
                "source_rgba_sha256": sr.pixels(source), "master_path": record["output"],
                "raw_path": case["raw_path"], "raw_size": record["native_candidate_spec"]["size"],
                "raw_mode": record["native_candidate_spec"]["mode"],
                "raw_sha256": record["native_candidate_spec"]["sha256"],
                "tool": case["tool"], "prompt": case["prompt"], "geometry": geometry,
                "model_source_job_id": job["job_id"], "model_source_receipt_path": str(RETRY),
                "model_source_receipt_line": number, "raw_evidence_scope": "actual_runtime_model_attempt",
                "generation_attempted": True, "model_rgb_pixels_adopted": record["generated_texture_pixels"],
                "model_requested_size": case["requested_size"], "model_requested_transparency": case["transparent_background"],
            }
            published.append(published_component(candidate, (LANE / "修复回执.jsonl", record)))
    receipt_path = LANE / "修复回执.jsonl"
    retired = [row for row in sr.optional(receipt_path) if row["job_id"] in RETIRED_RETRY_TEXTURES]
    work.atomic_text(receipt_path, (*retired, *(record for _, record in actual)))
    sheet = contact_sheet(actual)
    return published, sheet


def publish(recovered, history):
    previous = list(sr.rows(RECEIPTS))
    recovered_ids = {r["job_id"] for r in recovered}
    new = []
    for row in previous:
        key = row["job_id"]
        if key in recovered_ids:
            continue
        if row["kind"] != "component":
            new.append(row)
            continue
        if row.get("delivery_policy") == "registered_runtime_texture":
            new.append(published_component(row))
            continue
        last = history[key][-1]
        actual = Path(last["evidence_path"])
        pinned = published_component(row, (actual, last))
        pinned["runtime_processing_evidence"]["receipt_line"] = last["evidence_line"]
        new.append(pinned)
    new.extend(recovered)
    counts = Counter(r["kind"] for r in new)
    sr.require(counts == {"portrait": 327, "component": 826, "technical_base": 9}, counts)
    sr.require(len({r["job_id"] for r in new}) == len(new), "重复的正式工单")
    for path, backup_name in ((RECEIPTS, "独立补块旧口径_成功回执.jsonl"), (FAILURES, "补块重试前_失败回执.jsonl")):
        backup = AUDIT / backup_name
        if not backup.is_file():
            copy2(path, backup)
    work.atomic_text(RECEIPTS, new)
    work.atomic_text(FAILURES, (r for r in sr.optional(FAILURES) if r["job_id"] not in recovered_ids))
    return dict(counts)


def main():
    parser = ArgumentParser()
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    cases = list(sr.rows(RETRY))
    retired = [case["job_id"] for case in cases if case["job_id"] in RETIRED_RETRY_TEXTURES]
    if retired:
        verify_retired_retries(retired)
    pending = [case for case in cases if case["job_id"] not in RETIRED_RETRY_TEXTURES]
    if not pending:
        return
    history = sr.history_for()
    recovered, sheet = prepare_recoveries(history, pending)
    for r in recovered:
        geom = r["geometry"]
        print(r["job_id"], r["master_size"], geom["runtime_rect"], r["model_rgb_pixels_adopted"])
    print(sheet)
    if not args.prepare_only:
        print(json.dumps(publish(recovered, history), ensure_ascii=False))


if __name__ == "__main__":
    main()

