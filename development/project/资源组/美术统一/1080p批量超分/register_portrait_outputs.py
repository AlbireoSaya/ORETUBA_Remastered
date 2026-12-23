"""Register the received portrait textures onto their archived source geometry."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import os
from uuid import uuid4

import numpy as np
from PIL import Image, ImageFilter


SOURCE_FILTER = Image.Resampling.BICUBIC
MAX_LUMINANCE_ADDITION = 5
TILE_RADIUS = 32
TILE_STEP = 32


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def edit_receipt(path, records, row):
    scratch = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with scratch.open("x", encoding="utf-8", newline="\n") as output:
            for record in (*records, row):
                output.write(json.dumps(record, ensure_ascii=False) + "\n")
        os.replace(scratch, path)
    finally:
        scratch.unlink(missing_ok=True)
    records.append(row)


def file_sha(path):
    return sha256(path.read_bytes()).hexdigest()


def sha_pixels(image):
    return sha256(image.tobytes()).hexdigest()


def content_box(alpha):
    return alpha.point([0] * 128 + [255] * 128).getbbox()


def expand(mask, size, filter_type):
    return np.asarray(Image.fromarray(mask).filter(filter_type(size)), dtype=bool)


def protect_source(base, bbox):
    original = np.asarray(base, dtype=np.int16)
    alpha = base.getchannel("A")
    safe_interior = expand((np.asarray(alpha) >= 250).astype(np.uint8) * 255, 9, ImageFilter.MinFilter)
    red, green, blue = original[:, :, 0], original[:, :, 1], original[:, :, 2]
    warm_skin = (red >= 116) & (green >= 72) & (red > green + 4) & (green > blue + 2) & (red - blue < 135)
    no_skin = ~expand(warm_skin.astype(np.uint8) * 255, 11, ImageFilter.MaxFilter)
    safe = safe_interior & no_skin
    # Head, hair, upper hands, and nearby accessories inherit the source unconditionally.
    safe[: bbox[1] + round((bbox[3] - bbox[1]) * 0.54)] = False
    return safe


def image_planes(image):
    rgb = image.convert("RGB")
    low = np.asarray(rgb.filter(ImageFilter.GaussianBlur(2)), dtype=np.float32)
    high = np.asarray(rgb.convert("L"), dtype=np.float32) - np.asarray(
        rgb.convert("L").filter(ImageFilter.GaussianBlur(1.35)), dtype=np.float32
    )
    return low, high


def offsets_within(radius, step):
    axis = np.arange(-radius, radius + 1, step)
    return np.stack(np.meshgrid(axis, axis, indexing="ij"), axis=-1).reshape(-1, 2)


def best_shift(y, x, offsets, original, generated, donor_solid):
    py = y[None, :] + offsets[:, :1]
    px = x[None, :] + offsets[:, 1:]
    valid = (py >= 0) & (py < generated.shape[0]) & (px >= 0) & (px < generated.shape[1])
    py = np.clip(py, 0, generated.shape[0] - 1)
    px = np.clip(px, 0, generated.shape[1] - 1)
    valid &= donor_solid[py, px]
    color_error = np.abs(generated[py, px] - original[y, x][None, :, :]).mean(axis=2)
    loss = np.where(valid, np.minimum(color_error, 48), 48).mean(axis=1)
    # Resolve equivalent matches towards smaller offsets.
    loss += np.abs(offsets).sum(axis=1) * 0.035
    best = int(loss.argmin())
    return offsets[best], float(loss[best])


def texture_addition(base, donor, bbox, allowed):
    width, height = base.size
    original, original_high = image_planes(base)
    resized_donor = donor.crop(content_box(donor.getchannel("A"))).resize(
        (bbox[2] - bbox[0], bbox[3] - bbox[1]), SOURCE_FILTER
    )
    donor_frame = Image.new("RGBA", (width, height))
    donor_frame.paste(resized_donor, bbox[:2])
    donor_low, donor_high = image_planes(donor_frame)
    donor_solid = expand(
        (np.asarray(donor_frame.getchannel("A")) >= 244).astype(np.uint8) * 255, 7, ImageFilter.MinFilter
    )

    total = np.zeros((height, width), dtype=np.float32)
    coverage = np.zeros_like(total)
    coarse_offsets = offsets_within(18, 6)
    refine_offsets = offsets_within(2, 1)
    ramp = np.hanning(TILE_RADIUS * 2 + 2).astype(np.float32)[1:-1]
    used_tiles = 0
    maximum_shift = 0
    for mid_y in range(TILE_STEP // 2, height, TILE_STEP):
        for mid_x in range(TILE_STEP // 2, width, TILE_STEP):
            y = np.arange(max(0, mid_y - TILE_RADIUS), min(height, mid_y + TILE_RADIUS))
            x = np.arange(max(0, mid_x - TILE_RADIUS), min(width, mid_x + TILE_RADIUS))
            area = np.ix_(y, x)
            mask = allowed[area]
            if mask.sum() < 48:
                continue

            ramp_y = ramp[y - mid_y + TILE_RADIUS]
            ramp_x = ramp[x - mid_x + TILE_RADIUS]
            window = ramp_y[:, None] * ramp_x[None, :]
            coverage[area] += window
            sample_y, sample_x = np.nonzero(mask[::6, ::6])
            if sample_y.size < 12:
                continue

            match_args = original, donor_low, donor_solid
            sample_y = y[sample_y * 6]
            sample_x = x[sample_x * 6]
            coarse, _ = best_shift(sample_y, sample_x, coarse_offsets, *match_args)
            (dy, dx), loss = best_shift(sample_y, sample_x, coarse + refine_offsets, *match_args)
            if loss > 15 or max(abs(dy), abs(dx)) > 18:
                continue

            moved_y = np.clip(y + dy, 0, height - 1)
            moved_x = np.clip(x + dx, 0, width - 1)
            moved = np.ix_(moved_y, moved_x)
            color_error = np.abs(original[area] - donor_low[moved]).max(axis=2)
            old = original_high[area]
            edited = donor_high[moved]
            agreeing = mask & donor_solid[moved] & (color_error <= 13) & (old * edited > 1.5)
            new_detail = np.sign(old) * np.clip(np.abs(edited) - np.abs(old), 0, MAX_LUMINANCE_ADDITION)
            # Blend only extra contrast with existing line direction and consistent underlying color.
            total[area] += window * agreeing * new_detail * (1 - color_error.clip(0, 22) / 22) * 0.85
            if np.any(agreeing & (new_detail != 0)):
                used_tiles += 1
                maximum_shift = max(maximum_shift, int(abs(dx)), int(abs(dy)))

    addition = np.rint(np.divide(total, coverage, out=np.zeros_like(total), where=coverage > 0)).astype(np.int16)
    return addition, used_tiles, maximum_shift


def direct_rgb_delta(reference, candidate, editable):
    if candidate.mode != "RGBA" or candidate.size != reference.size:
        return None
    if candidate.getchannel("A").tobytes() != reference.getchannel("A").tobytes():
        return None
    original = np.asarray(reference, dtype=np.int16)[:, :, :3]
    delta = np.abs(np.asarray(candidate, dtype=np.int16)[:, :, :3] - original)
    if delta[~editable].any() or delta.max() > MAX_LUMINANCE_ADDITION:
        return None
    return int(np.any(delta, axis=2).sum()), int(delta.max())


def direct_master_verification(source, candidate, work_size):
    if candidate.size != work_size or candidate.mode != "RGBA":
        return None
    reference = source.resize(work_size, SOURCE_FILTER)
    alpha = source.getchannel("A").resize(work_size, SOURCE_FILTER)
    reference.putalpha(alpha)
    editable = protect_source(reference, content_box(alpha))
    delta = direct_rgb_delta(reference, candidate, editable)
    if delta is None:
        return None
    pixels, max_delta = delta
    return {
        "delivery_mode": "direct_model_png",
        "alpha_exactly_matches_resampled_source": True,
        "alpha_resampling": SOURCE_FILTER.name,
        "source_alpha_sha256": sha_pixels(source.getchannel("A")),
        "resampled_source_alpha_sha256": sha_pixels(alpha),
        "protected_rgb_matches_resampled_source": True,
        "protected_pixels": int((~editable).sum()),
        "generated_texture_pixels": pixels,
        "registered_texture_tiles": 0,
        "max_local_translation_px": 0,
        "max_absolute_rgb_delta": max_delta,
    }


def register(source, native, work_size, extra_allowed=None):
    base = source.resize(work_size, SOURCE_FILTER)
    inherited = source.getchannel("A").resize(work_size, SOURCE_FILTER)
    base.putalpha(inherited)
    source_array = np.asarray(base, dtype=np.int16)
    bbox = content_box(inherited)
    allowed = protect_source(base, bbox)
    if extra_allowed is not None:
        allowed |= extra_allowed(base, bbox)
    if content_box(native.getchannel("A")) is None:
        raise ValueError("生成图没有可配准的可见内容")
    addition, tiles, maximum_shift = texture_addition(base, native, bbox, allowed)
    rgba = source_array.copy()
    rgba[:, :, :3] = np.clip(source_array[:, :, :3] + addition[:, :, None], 0, 255)
    rgb_change = np.abs(rgba[:, :, :3] - source_array[:, :, :3])
    changed = np.any(rgb_change, axis=2)
    assert not changed[~allowed].any()
    assert rgb_change.max() <= MAX_LUMINANCE_ADDITION
    image = Image.fromarray(rgba.astype(np.uint8))
    assert sha_pixels(image.getchannel("A")) == sha_pixels(inherited)
    return image, {
        "alpha_exactly_matches_resampled_source": True,
        "alpha_resampling": SOURCE_FILTER.name,
        "source_alpha_sha256": sha_pixels(source.getchannel("A")),
        "resampled_source_alpha_sha256": sha_pixels(inherited),
        "protected_rgb_matches_resampled_source": True,
        "protected_pixels": int((~allowed).sum()),
        "generated_texture_pixels": int(changed.sum()),
        "registered_texture_tiles": tiles,
        "max_local_translation_px": maximum_shift,
        "max_absolute_rgb_delta": int(rgb_change.max()),
    }


def save_checked(path, image, expected_alpha):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        scratch = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
        try:
            image.save(scratch, format="PNG")
            os.replace(scratch, path)
        finally:
            scratch.unlink(missing_ok=True)
    with Image.open(path) as readback:
        assert readback.mode == "RGBA" and readback.size == image.size, path
        assert sha_pixels(readback) == sha_pixels(image), path
        assert sha_pixels(readback.getchannel("A")) == expected_alpha, path
    return file_sha(path)


def run(path, accept):
    records = read_jsonl(path)
    latest = {row["job_id"]: row for row in records}
    for receipt in latest.values():
        if receipt.get("registration"):
            output = Path(receipt["output"])
            assert file_sha(output) == receipt["output_sha256"], output
            if accept and receipt["status"] == "review" and receipt["registration"]["generated_texture_pixels"] > 0:
                row = dict(receipt, status="ready", visual_acceptance="原画与配准实物静态对照通过，原场绑定待证")
                edit_receipt(path, records, row)
                print(f'{row["job_id"]} ready {output.name}')
            continue
        if accept or not receipt.get("native_output") or not receipt.get("output"):
            continue

        source_path = Path(receipt["source"])
        native = Path(receipt["output"])
        assert file_sha(source_path) == receipt["source_spec"]["sha256"], source_path
        assert file_sha(native) == receipt["output_spec"]["sha256"], native
        work_size = tuple(receipt["geometry"]["candidate_work_size"])
        with Image.open(source_path) as source, Image.open(native) as generated:
            assert all(dim > 0 for dim in work_size)
            image, verification = register(source, generated.convert("RGBA"), work_size)

        deliverable = path.parent / "stage" / native.name
        checksum = save_checked(deliverable, image, verification["resampled_source_alpha_sha256"])
        alpha = image.getchannel("A")
        row = dict(
            receipt,
            output=str(deliverable),
            status="review",
            output_sha256=checksum,
            output_spec={
                "sha256": checksum,
                "bytes": deliverable.stat().st_size,
                "rgba_sha256": sha_pixels(image),
                "format": "PNG",
                "mode": image.mode,
                "size": list(image.size),
                "alpha_range": list(alpha.getextrema()),
                "alpha_visible_bbox": alpha.getbbox(),
                "alpha_at_least_128_bbox": content_box(alpha),
                "pixel_alpha_zero": alpha.histogram()[0],
            },
            native_candidate=str(native),
            native_candidate_spec=receipt["output_spec"],
            native_visual_conclusion=receipt["visual_conclusion"],
            visual_conclusion="原画布等比重采样，锁定原 Alpha、上半身五官与动作、肤色和全身边缘。仅同位置服装细线接纳微量生成亮度高频，原始图和生成候选均留档。",
            tool=receipt["tool"] + " + Pillow/NumPy 局部配准、原透明蒙版合成",
            registration=verification,
            visual_acceptance=None,
        )
        edit_receipt(path, records, row)
        print(f'{row["job_id"]} {work_size} {verification}')


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path, nargs="+")
    parser.add_argument("--accept", action="store_true", help="Record a completed static visual acceptance.")
    args = parser.parse_args()
    for receipt in args.receipt:
        run(receipt.resolve(), args.accept)

