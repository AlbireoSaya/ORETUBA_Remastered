"""Replay, edit and verify the original nonzero-origin portrait component."""
from argparse import ArgumentParser
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import sys

import numpy as np
from PIL import Image, ImageDraw

LANE = Path(__file__).resolve().parent
ROOT = LANE.parents[1]
sys.path.insert(0, str(ROOT))

import process_face_modules as face
from produce_portrait_masters import stage_geometry
from production_index import aggregate, candidate_schema, load_worklist, validate_ready
from register_portrait_outputs import direct_rgb_delta, file_sha, read_jsonl, sha_pixels

JOB_ID = "P-MODULE-687505d7b8aa5bbb"
REQUEST = LANE / "requests.jsonl"
RECEIPTS = LANE / "receipts.jsonl"
QA = LANE / "proof.jpg"


def original_frame(source):
    spec = spec_from_file_location("native_portrait_archive_reader", ROOT / "lanes/portrait-technical/produce.py")
    reader = module_from_spec(spec)
    spec.loader.exec_module(reader)
    with ExitStack() as stack:
        return reader.frame_for(source, {}, {}, stack)


def prepare():
    if REQUEST.exists():
        return read_jsonl(REQUEST)[0]
    _, _, jobs, _ = load_worklist(face.PLAN)
    job = jobs[JOB_ID]
    _, indexed, _ = aggregate(ROOT, face.PLAN, [])
    parent = indexed[job["depends_on_master_job"]]["receipt"]
    assert parent["status"] == "ready"
    base_native = face.read_rgba(Path(parent["source"]))
    assert sha_pixels(base_native) == job["base"]["rgba_sha256"]
    target = original_frame(job["target"])
    shift = tuple(job["geometry"]["native_origin_shift"])
    native_rect = tuple(job["geometry"]["native_rect"])
    native_size = tuple(job["geometry"]["native_target_canvas"])
    assert target.size == native_size
    assert shift == tuple(a - b for a, b in zip(job["base"]["original_anchor"], job["target"]["original_anchor"]))
    assert job["technical_base_id"] is None
    native_patch = face.GALLERY / job["source_patch"]["relative_path"]
    assert file_sha(native_patch) == job["source_patch"]["sha256"]
    patch = face.read_rgba(native_patch)
    assert patch.tobytes() == target.crop(native_rect).tobytes()
    moved = Image.new("RGBA", native_size)
    moved.paste(base_native, shift)
    replay = moved.copy()
    replay.paste(patch, native_rect[:2])
    assert replay.tobytes() == target.tobytes()

    geometry = stage_geometry(job["target"])
    stage_rect = geometry["candidate_stage_box"]
    parent_stage_rect = parent["geometry"]["candidate_stage_box"]
    work_size = tuple(geometry["candidate_work_size"])
    crop_parent = tuple(value - parent_stage_rect[i % 2] for i, value in enumerate(stage_rect))
    assert min(crop_parent[:2]) >= 0 and crop_parent[2] <= parent["geometry"]["candidate_work_size"][0]
    assert crop_parent[3] <= parent["geometry"]["candidate_work_size"][1]

    main_image = face.read_rgba(Path(parent["output"]))
    assert file_sha(Path(parent["output"])) == parent["output_sha256"]
    stage_original_base = face.target_size(moved, work_size)
    normalized_source = face.target_size(base_native, main_image.size)
    assert main_image.getchannel("A").tobytes() == normalized_source.getchannel("A").tobytes()
    baseline = np.asarray(stage_original_base, dtype=np.int16)
    inherited = np.asarray(normalized_source.crop(crop_parent), dtype=np.int16)
    processed = np.asarray(main_image.crop(crop_parent), dtype=np.int16)
    compatible = (baseline[:, :, 3] >= 250) & (baseline[:, :, 3] == inherited[:, :, 3])
    compatible &= np.abs(baseline[:, :, :3] - inherited[:, :, :3]).max(axis=2) <= 4
    rgb_delta = processed[:, :, :3] - inherited[:, :, :3]
    assert np.abs(rgb_delta).max() <= 5
    stage_pixels = baseline.copy()
    stage_pixels[:, :, :3] = np.clip(baseline[:, :, :3] + rgb_delta * compatible[:, :, None], 0, 255)
    stage_base = Image.fromarray(stage_pixels.astype(np.uint8))
    assert stage_base.getchannel("A").tobytes() == stage_original_base.getchannel("A").tobytes()

    stage_target = face.target_size(target, work_size)
    difference = np.any(np.asarray(stage_original_base) != np.asarray(stage_target), axis=2)
    nominal = tuple(round(value * work_size[i % 2] / native_size[i % 2]) for i, value in enumerate(native_rect))
    local = face.union(nominal, face.bbox_of_changes(difference))
    left, top, right, bottom = local
    changed = difference[top:bottom, left:right]
    expected = np.array(stage_base.crop(local))
    expected[changed] = np.asarray(stage_target.crop(local))[changed]
    reference = Image.fromarray(expected)
    assert reference.getchannel("A").tobytes() == stage_target.crop(local).getchannel("A").tobytes()
    paths = {}
    for name, im in (
        ("archive-target", target), ("native-replay", replay), ("reprojected-base", stage_base),
        ("original-stage-target", stage_target), ("local-reference", reference), ("base-context", stage_base.crop(local)),
    ):
        output = LANE / f"{name}.png"
        face.png(output, im)
        paths[name] = str(output)
    width, height = reference.size
    prompt = (
        f"Return one final PNG exactly {width} pixels wide and {height} pixels high.\n"
        "Directly upscale the exact author-drawn cropped face in Image 1. Image 2 is the crop "
        "of the accepted and reprojected base in the actual destination rectangle. Preserve "
        "the same nose, mouth, eyes, eyebrow and face geometry, color, brushwork and crop from "
        "Image 1, including original closed or open shapes. Use Image 2 for line scale and seam "
        "alignment only. Keep the crop fixed, refine only the existing lines, and preserve "
        "the original opacity, silhouette and antialiased edge. Return the patch alone."
    )
    item = dict(job_id=JOB_ID, job=job, parent=parent, geo=geometry, native_source_patch=str(native_patch),
                proof=paths, native_origin_shift=list(shift), crop_from_accepted_hd_master=list(crop_parent),
                local_rect=list(local), nominal_rect=list(nominal), size=[width, height], prompt=prompt,
                inputs=[str(native_patch), paths["base-context"]],
                requires_transparency=face.model_transparency(patch.getchannel("A")),
                reprojected_base_sha256=file_sha(Path(paths["reprojected-base"])),
                archive_target_sha256=sha_pixels(target), archive_replay_sha256=sha_pixels(replay),
                inherited_base_detail_pixels=int(np.any(rgb_delta != 0, axis=2)[compatible].sum()))
    face.atomic_text(REQUEST, [item])
    return item


def materialize(item, response):
    if RECEIPTS.exists():
        return read_jsonl(RECEIPTS)[-1]
    paths = item["proof"]
    reprojected = Path(paths["reprojected-base"])
    base = face.read_rgba(reprojected)
    assert file_sha(reprojected) == item["reprojected_base_sha256"]
    native_patch = face.read_rgba(Path(item["native_source_patch"]))
    target = face.read_rgba(Path(paths["original-stage-target"]))
    reference = face.read_rgba(Path(paths["local-reference"]))
    rect = item["local_rect"]
    diff = np.any(np.asarray(base.crop(rect)) != np.asarray(reference), axis=2)
    out = LANE / "component.png"
    delivery_mode = "source_preserving_size_adaptation"
    raw_file, donor_spec, donor_prep = None, None, None
    result, pixels, maximum, tiles = reference, 0, 0, 0

    hint = response.get("hint", "")
    match = face.MODEL_PATH.search(hint)
    if match:
        raw_file = Path(match[1])
        donor_path = LANE / "model-return.png"
        face.copy_native(raw_file, donor_path)
        with Image.open(donor_path) as encoded:
            assert encoded.format == "PNG"
            media = encoded.convert("RGBA")
            donor_spec = dict(mode=encoded.mode, size=list(encoded.size), format=encoded.format,
                              sha256=file_sha(donor_path), bytes=donor_path.stat().st_size)
            direct = direct_rgb_delta(reference, encoded, face.editable_patch_pixels(reference, diff))
            if direct is not None:
                result, (pixels, maximum) = encoded.copy(), direct
                face.copy_native(donor_path, out)
                delivery_mode = "direct_model_png"
            else:
                donor, donor_prep = face.normalize_artificial_transparency(reference, native_patch, media)
                result, pixels, maximum, tiles = face.aligned_patch(reference, diff, donor)
                delivery_mode = "registered_to_original"

    face.png(out, result)
    assert result.getchannel("A").tobytes() == reference.getchannel("A").tobytes()
    composite_path = LANE / "composite.png"
    composite = face.paste_on_master(base, face.read_rgba(out), rect)
    changed_pixels, bbox = face.verify_composite(base, composite, target, rect)
    face.png(composite_path, composite)

    stage_bounds = item["geo"]["candidate_stage_box"]
    job = item["job"]
    record = dict(
        job_id=JOB_ID, batch_id=job["batch_id"], source=job["source"], output=str(out),
        output_sha256=file_sha(out), output_spec=face.png_spec(out, result), status="review",
        prompt=item["prompt"], tool="Codex image_gen.imagegen",
        actual_edit_inputs=item["inputs"], confirmed_model=None, generation_attempted=True,
        tool_receipt=hint or None, model_error=response.get("error"),
        native_output=str(raw_file) if raw_file else None,
        native_candidate=str(LANE / "model-return.png") if raw_file else None,
        native_candidate_spec=donor_spec, donor_preparation=donor_prep,
        generated_texture_pixels=pixels, registered_texture_tiles=tiles, max_absolute_rgb_delta=maximum,
        ai_adopted=bool(pixels) or delivery_mode == "direct_model_png", delivery_mode=delivery_mode,
        base_output=item["parent"]["output"], base_output_sha256=item["parent"]["output_sha256"],
        composition_base_output=str(reprojected), composition_base_output_sha256=file_sha(reprojected),
        native_origin_shift=item["native_origin_shift"], stage_rect=rect,
        stage_rect_coordinate_space="reprojected_master_target_canvas",
        candidate_1920x1080_stage_rect=[value + stage_bounds[i % 2] for i, value in enumerate(rect)],
        native_rect=job["geometry"]["native_rect"], nominal_work_rect=item["nominal_rect"],
        actual_scene_position=None, runtime_acceptance=None,
        archived_target_rgba_matches_native_replay=(item["archive_target_sha256"] == item["archive_replay_sha256"]),
        archived_target_rgba_sha256=item["archive_target_sha256"],
        source_archive_target=paths["archive-target"], source_native_replay=paths["native-replay"],
        crop_from_accepted_hd_master=item["crop_from_accepted_hd_master"],
        inherited_base_detail_pixels=item["inherited_base_detail_pixels"],
        composite_verification=dict(path=str(composite_path), sha256=file_sha(composite_path),
                                    stage_size=list(composite.size), exact_stage_alpha=True,
                                    outside_rect_unchanged=True, difference_bbox=bbox, changed_pixels=changed_pixels),
        reason="Original native replay and alpha verified; compositing checked against the reprojected base.",
    )
    assert candidate_schema(record, {JOB_ID: job}) is None
    face.atomic_text(RECEIPTS, [record])
    return record


def sheet(item):
    record = read_jsonl(RECEIPTS)[-1]
    paths = [item["native_source_patch"], record["native_candidate"], record["output"],
             record["composition_base_output"], record["composite_verification"]["path"]]
    labels = ["Original patch", "Model output", "Final patch", "Reprojected base", "Recomposed target"]
    page = Image.new("RGB", (880, 275), (233, 236, 241))
    draw = ImageDraw.Draw(page)
    for i, (label, path) in enumerate(zip(labels, paths)):
        left = 4 + i * 176
        draw.text((left, 6), label, fill=(24, 28, 34))
        if path:
            page.paste(face.view_panel(path, (168, 240)), (left, 25))
    page.save(QA, quality=94)


def accept(item):
    rows = read_jsonl(RECEIPTS)
    r = rows[-1]
    assert QA.is_file()
    if r["status"] != "review" or not r["ai_adopted"]:
        return r
    assert validate_ready(item["job"], r, {})[0] == "ready"
    assert file_sha(Path(r["base_output"])) == r["base_output_sha256"]
    assert file_sha(Path(r["composition_base_output"])) == r["composition_base_output_sha256"]
    assert file_sha(Path(r["composite_verification"]["path"])) == r["composite_verification"]["sha256"]
    r = dict(r, status="ready", visual_acceptance_path=str(QA),
             reason="Original offset replay, reprojected canvas, real model detail and visual composition approved statically.")
    face.atomic_text(RECEIPTS, [*rows, r])
    return r


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "apply", "sheet", "accept"))
    args = parser.parse_args()
    item = prepare()
    if args.command == "prepare":
        print(json.dumps({k: item[k] for k in ("job_id", "size", "prompt", "inputs", "requires_transparency",
                                               "crop_from_accepted_hd_master", "inherited_base_detail_pixels",
                                               "local_rect")}, ensure_ascii=True))
    elif args.command == "apply":
        print(json.dumps(materialize(item, json.load(sys.stdin)), ensure_ascii=True))
    elif args.command == "sheet":
        sheet(item)
    else:
        print(json.dumps(accept(item), ensure_ascii=True))
