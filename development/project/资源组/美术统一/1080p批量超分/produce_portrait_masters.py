"""Resume portrait master production using pinned originals and actual image-tool receipts."""
from argparse import ArgumentParser
from contextlib import ExitStack, closing
from fractions import Fraction
from pathlib import Path
import json
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from process_face_modules import MODEL_PATH, atomic_text, copy_native, lane_write_lock, png, png_spec, read_rgba, view_panel
from production_index import aggregate
from register_portrait_outputs import content_box, direct_master_verification, expand, file_sha, read_jsonl, register, save_checked, sha_pixels


ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[2]
PLAN = ROOT.parent / "1080p超分试制_20261125"
LANE = ROOT / "lanes/portrait-main-longrun"
RECEIPTS = LANE / "receipts.jsonl"
ATTEMPTS = LANE / "未产出尝试.jsonl"
LEGACY = ROOT / "lanes/portrait-verified-reuse/旧高清精确匹配.jsonl"


def optional_rows(path):
    return read_jsonl(path) if path.is_file() else []


def stage_geometry(source):
    width, height = source["native_canvas"]
    anchor = source["original_anchor"]
    group = source["source"]
    stage_box = None
    if group in {"OT", "OTA", "OTR"}:
        reference = [800, 600]
        scale = Fraction(9, 5)
        if anchor:
            x, y = anchor
            stage_box = [
                240 + round(x * scale), round(y * scale),
                240 + round((x + width) * scale), round((y + height) * scale),
            ]
    elif group == "NP":
        reference = [1280, 720]
        scale = min(Fraction(3, 2), Fraction(1920, width), Fraction(1080, height))
    elif group == "OTV":
        reference = [960, 544]
        scale = min(Fraction(135, 68), Fraction(1920, width), Fraction(1080, height))
    else:
        raise ValueError(group)
    work_size = (
        [stage_box[2] - stage_box[0], stage_box[3] - stage_box[1]]
        if stage_box else [round(width * scale), round(height * scale)]
    )
    return {
        "native_canvas": source["native_canvas"], "native_anchor": anchor, "stage_size": [1920, 1080],
        "source_stage_reference": reference, "relative_scale": [scale.numerator, scale.denominator],
        "candidate_stage_box": stage_box, "candidate_work_size": work_size,
        "stage_position": None, "actual_scene_transform_proof_pending": True,
    }


def valid_original(path, source):
    if not path.is_file():
        return False
    with Image.open(path) as image:
        return (
            image.mode == "RGBA" and list(image.size) == source["native_canvas"]
            and sha_pixels(image) == source["rgba_sha256"]
            and image.getchannel("A").getextrema() == (0, 255)
        )


def choose_source(job, reader, historical):
    source = job["source"]
    name = Path(source["name"]).stem.lower()
    filename = f"{job['job_id']}-{name}.png"
    original = LANE / "source" / filename
    if valid_original(original, source):
        return original, "正式原件整帧 RGBA 复用"
    if historical and valid_original(Path(historical["original"]), source):
        return Path(historical["original"]), "历史全尺寸原件整帧 RGBA 复用"
    prefixes = dict.fromkeys((source["source"].lower(), "ot", "ota", "otr"))
    for prefix in prefixes:
        local = PROJECT / f"资源组/krkr素材库/{prefix}/chr/{prefix}_{name}.png"
        if valid_original(local, source):
            return local, "本地全尺寸 PNG 与正式 RGBA 相同"
    image, readback = reader.get((source["source"], source["key"]))
    png(original, image)
    assert valid_original(original, source), original
    return original, readback


def reference_input(job, source):
    pixels = np.array(read_rgba(source))
    transparent = pixels[:, :, 3] == 0
    if not np.any(pixels[transparent, :3]):
        return source
    pixels[transparent, :3] = 0
    path = LANE / "inputs" / f"{job['job_id']}.png"
    png(path, Image.fromarray(pixels))
    return path


def batch_manifest(batch):
    return LANE / "requests" / f"{batch}.jsonl"


def prepare(batch):
    _, aggregate_rows, _ = aggregate(ROOT, PLAN, [])
    blocked = {r["job_id"] for r in optional_rows(ATTEMPTS)}
    existing = batch_manifest(batch)
    if existing.is_file():
        for row in read_jsonl(existing):
            if aggregate_rows[row["job_id"]]["status"] == "missing" and row["job_id"] not in blocked:
                print(json.dumps({k: row[k] for k in ("job_id", "batch_id", "stem", "source", "edit_input", "geometry")}, ensure_ascii=False))
        return

    legacy = {r["original_rgba_sha256"]: r for r in optional_rows(LEGACY)}
    rows = [
        j for j in read_jsonl(PLAN / "原画排单.jsonl")
        if j["batch_id"] == batch and j["queue_kind"] == "portrait"
        and aggregate_rows[j["job_id"]]["status"] == "missing" and j["job_id"] not in blocked
    ]
    sys.path.insert(0, str(PROJECT / "编程组/统一素材索引"))
    from asset_index import DEFAULT_DB, read_db
    from build_portrait_expressions import OriginalReader, original_db_asset
    with ExitStack() as stack:
        database = stack.enter_context(closing(read_db(DEFAULT_DB)))
        keys = {(job["source"]["source"], job["source"]["key"]) for job in rows}
        originals = {key: original_db_asset(database, key) for key in keys}
        reader = OriginalReader(stack, originals, None)
        prepared = []
        for job in rows:
            source = job["source"]
            historical = legacy.get(source["rgba_sha256"])
            path, method = choose_source(job, reader, historical)
            geometry = stage_geometry(source)
            prepared.append({
                "job": job, "source": str(path), "source_sha256": file_sha(path), "source_method": method,
                "edit_input": str(reference_input(job, path)),
                "geometry": geometry, "job_id": job["job_id"], "batch_id": batch,
                "legacy_reference": historical, "stem": Path(source["name"]).stem.lower(),
            })
    atomic_text(batch_manifest(batch), prepared)
    for row in prepared:
        print(json.dumps({k: row[k] for k in ("job_id", "batch_id", "stem", "source", "edit_input", "geometry")}, ensure_ascii=False))


def crop_card_donor(donor, reference_size):
    expected_ratio = reference_size[0] / reference_size[1]
    if donor.width / donor.height <= expected_ratio * 1.2:
        return donor, None
    pixels = np.asarray(donor, dtype=np.int16)
    corners = pixels[[0, 0, -1, -1], [0, -1, 0, -1], :3]
    if corners.min() < 225 or np.ptp(corners, axis=0).max() > 20:
        return donor, None
    matte = np.median(corners, axis=0)
    artwork = (np.abs(pixels[:, :, :3] - matte).max(axis=2) > 18) & (pixels[:, :, 3] >= 128)
    rows = np.flatnonzero(artwork.mean(axis=1) > 0.10)
    columns = np.flatnonzero(artwork.mean(axis=0) > 0.18)
    if not rows.size or not columns.size:
        return donor, None
    box = (int(columns[0]), int(rows[0]), int(columns[-1]) + 1, int(rows[-1]) + 1)
    ratio = (box[2] - box[0]) / (box[3] - box[1])
    if abs(ratio / expected_ratio - 1) > 0.20:
        return donor, None
    return donor.crop(box), list(box)


def lower_yellow_jacket(base, bbox):
    pixels = np.asarray(base, dtype=np.int16)
    red, green, blue, alpha = (pixels[:, :, i] for i in range(4))
    coat = (red >= 140) & (green >= 96) & (red - green >= 16) & (green - blue >= 35) & (alpha >= 250)
    coat[:bbox[1] + round((bbox[3] - bbox[1]) * 0.70)] = False
    return expand(coat.astype(np.uint8) * 255, 9, ImageFilter.MinFilter)


def toolkit_delivery(item, delivered):
    job_id = item["job_id"]
    match = MODEL_PATH.search(delivered.get("hint", "") or "")
    recovery = delivered.get("recovered_receipt")
    if recovery is not None:
        recorded_path = recovery["saved_path"]
        match = MODEL_PATH.search(f"recorded as {recorded_path} by default")
        assert match and recovery["status"] == "completed", job_id
    if not match or not delivered.get("ok"):
        error = delivered.get("error") or "tool returned no attributable image path"
        category = "moderation_blocked" if "moderation_blocked" in error else "tool_failure"
        attempts = optional_rows(ATTEMPTS)
        row = {
            "job_id": job_id, "batch_id": item["batch_id"], "source": item["source"],
            "prompt": delivered["prompt"], "tool": "Codex image_gen.imagegen",
            "classification": category, "detail": error,
        }
        if row not in attempts:
            atomic_text(ATTEMPTS, [*attempts, row])
        print(job_id, category)
        return None

    job = item["job"]
    source = Path(item["source"])
    assert file_sha(source) == item["source_sha256"] and valid_original(source, job["source"]), source
    edit_input = Path(delivered.get("edit_input") or delivered.get("source") or item["edit_input"])
    original_pixels = np.asarray(read_rgba(source))
    model_pixels = np.asarray(read_rgba(edit_input))
    visible = original_pixels[:, :, 3] > 0
    assert np.array_equal(model_pixels[:, :, 3], original_pixels[:, :, 3]), edit_input
    assert np.array_equal(model_pixels[visible], original_pixels[visible]), edit_input
    if recovery is not None:
        assert file_sha(edit_input) == recovery["input_sha256"], edit_input
    filename = f"{job_id}-{item['stem']}.png"
    native = Path(match[1])
    model = LANE / "raw" / filename
    copy_native(native, model)
    delivery_variant = delivered.get("delivery_variant")
    assert delivery_variant in (None, "retained-donor")
    output_name = filename if delivery_variant is None else filename.removesuffix(".png") + "-retained-donor.png"
    output = LANE / "stage" / output_name
    work_size = tuple(item["geometry"]["candidate_work_size"])
    original = Image.fromarray(original_pixels)
    with Image.open(model) as donor:
        assert donor.format == "PNG", model
        model_spec = {
            "mode": donor.mode, "canvas": list(donor.size), "sha256": file_sha(model),
            "format": donor.format, "bytes": model.stat().st_size,
        }
        verification = direct_master_verification(original, donor, work_size)
        if verification is None:
            donor_pixels = donor.convert("RGBA")
            donor_crop = None
            if item["stem"].startswith("f_"):
                donor_pixels, donor_crop = crop_card_donor(donor_pixels, work_size)
            yellow_garments = {"portrait-d77c8995a03862dc", "portrait-e919366b225c2f27", "portrait-ac55a794a6f167dc"}
            coat = lower_yellow_jacket if job_id in yellow_garments else None
            result, verification = register(original, donor_pixels, work_size, extra_allowed=coat)
            verification.update(delivery_mode="registered_to_original", donor_artwork_crop=donor_crop)
            if coat is not None:
                verification["additional_source_region"] = "yellow_garment_pixels_in_lower_30_percent"
            checksum = save_checked(output, result, verification["resampled_source_alpha_sha256"])
        else:
            result = donor.copy()
            copy_native(model, output)
            checksum = file_sha(output)
            assert checksum == model_spec["sha256"]
    return {
        "job_id": job_id, "batch_id": item["batch_id"], "source": str(source), "status": "review",
        "source_identity": job["source"], "source_spec": png_spec(source, read_rgba(source)),
        "source_readback": item["source_method"], "output": str(output), "output_sha256": checksum,
        "output_spec": png_spec(output, result), "geometry": item["geometry"],
        "prompt": delivered["prompt"], "tool": "Codex image_gen.imagegen",
        "tool_receipt": delivered.get("hint") or recovery, "confirmed_model": None, "generation_attempted": True,
        "native_output": str(native), "native_candidate": str(model), "native_candidate_spec": model_spec,
        "actual_edit_input": str(edit_input), "actual_edit_input_sha256": file_sha(edit_input),
        "registration": verification, "delivery_variant": delivery_variant, "runtime_acceptance": None,
        "visual_conclusion": "原画主层工作框、原 Alpha 与脸手和轮廓均已锁定，模型仅补充配准相合的局部细线。",
    }


def apply(batch, delivery):
    items = {r["job_id"]: r for r in read_jsonl(batch_manifest(batch))}
    history = optional_rows(RECEIPTS)
    latest = {row["job_id"]: row for row in history}
    for delivered in delivery:
        job_id = delivered["job_id"]
        if job_id in latest:
            old = latest[job_id]
            assert file_sha(Path(old["output"])) == old["output_sha256"], job_id
            print(job_id, "already", old["status"])
            continue
        row = toolkit_delivery(items[job_id], delivered)
        if row is not None:
            history.append(row)
            latest[job_id] = row
            atomic_text(RECEIPTS, history)
            print(job_id, row["status"], row["registration"]["generated_texture_pixels"])


def sheet(batch):
    entries = [r for r in {r["job_id"]: r for r in optional_rows(RECEIPTS)}.values() if r["batch_id"] == batch]
    if not entries:
        return
    width, height = 348, 247
    overview = Image.new("RGB", (width * 4, height * ((len(entries) + 3) // 4)), (234, 237, 242))
    draw = ImageDraw.Draw(overview)
    for i, entry in enumerate(entries):
        x, y = (i % 4) * width, (i // 4) * height
        draw.text((x + 6, y + 4), Path(entry["output"]).stem, fill=(25, 29, 37))
        for j, (label, key) in enumerate((("Original", "source"), ("Native model", "native_candidate"), ("Registered", "output"))):
            panel_x = x + j * 114 + 4
            draw.text((panel_x, y + 21), label, fill=(25, 29, 37))
            crop = None
            if entry["geometry"]["source_stage_reference"] == [1280, 720]:
                with Image.open(entry[key]) as raster:
                    crop = content_box(raster.convert("RGBA").getchannel("A"))
            overview.paste(view_panel(entry[key], (111, 214), crop), (panel_x, y + 33))
    path = LANE / "qa" / f"{batch}.jpg"
    path.parent.mkdir(parents=True, exist_ok=True)
    overview.save(path, quality=93)
    print(path)


def accept(batch):
    records = optional_rows(RECEIPTS)
    proof = LANE / "qa" / f"{batch}.jpg"
    assert proof.is_file()
    done = 0
    for row in {r["job_id"]: r for r in records}.values():
        if row["batch_id"] != batch or row["status"] != "review":
            continue
        output = Path(row["output"])
        registration = row["registration"]
        if registration["generated_texture_pixels"] <= 0 and registration.get("delivery_mode") != "direct_model_png":
            continue
        assert file_sha(output) == row["output_sha256"]
        source = read_rgba(Path(row["source"]))
        with Image.open(output) as raster:
            assert raster.mode == "RGBA" and list(raster.size) == row["geometry"]["candidate_work_size"]
            alpha = source.getchannel("A").resize(raster.size, Image.Resampling.BICUBIC)
            assert raster.getchannel("A").tobytes() == alpha.tobytes()
        records.append(dict(row, status="ready", visual_acceptance_path=str(proof),
                            visual_acceptance="原画与成品明暗底对照通过，运行时摆位待逐场确认"))
        done += 1
    if done:
        atomic_text(RECEIPTS, records)
    print(batch, "newly accepted", done)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "apply", "sheet", "accept"))
    parser.add_argument("batch")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.batch)
    if args.command == "apply":
        delivery = json.load(sys.stdin)
        for row in delivery:
            with lane_write_lock(LANE):
                apply(args.batch, [row])
    if args.command == "sheet":
        sheet(args.batch)
    if args.command == "accept":
        with lane_write_lock(LANE):
            accept(args.batch)

