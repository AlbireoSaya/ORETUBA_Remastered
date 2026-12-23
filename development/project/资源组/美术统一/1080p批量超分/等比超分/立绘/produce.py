from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
import json
from math import gcd
import os
from pathlib import Path
import re
import sys
from uuid import uuid4

import numpy as np
from PIL import Image, ImageChops, ImageFilter


OUTPUT = Path(__file__).resolve().parent
ROOT = OUTPUT.parents[1]
PLAN = ROOT.parent / "1080p超分试制_20261125"
GALLERY = ROOT.parents[4] / "工具/五源素材索引/图片总目录"
RESAMPLE = Image.Resampling.BICUBIC
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(OUTPUT.parent))
from size_prompt import target_size as required_master_size
from process_face_modules import atomic_text, target_size
from produce_portrait_masters import stage_geometry

MODEL_PATH = re.compile(r" as ([A-Z]:\\[^:\r\n]*\\generated_images\\[\da-f-]+\\exec-[\da-f-]+\.png)", re.I)


def rows(path):
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def optional(path):
    return rows(path) if path.is_file() else ()


def require(value, message):
    if not value:
        raise ValueError(message)


@lru_cache(maxsize=512)
def digest(path):
    checksum = sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 256), b""):
            checksum.update(block)
    return checksum.hexdigest()


def pixels(image):
    return sha256(image.tobytes()).hexdigest()


def read_original(path, identity):
    with Image.open(path) as image:
        require(image.format == "PNG" and image.mode == "RGBA", "原件不是 RGBA PNG")
        require(list(image.size) == identity["native_canvas"], "原件尺寸与冻结排单不同")
        require(pixels(image) == identity["rgba_sha256"], "原件像素指纹与冻结排单不同")
        return image.copy()


def read_patch(path, job):
    require(digest(path) == job["source_patch"]["sha256"], "原补块 PNG 指纹与冻结排单不同")
    left, top, right, bottom = job["geometry"]["native_rect"]
    with Image.open(path) as patch:
        require(patch.format == "PNG" and patch.mode == "RGBA", "原补块不是 RGBA PNG")
        require(patch.size == (right - left, bottom - top), "原补块尺寸与冻结矩形不同")
        return patch.copy()


def save_png(path, image, expected_alpha):
    require(image.mode == "RGBA", "输出不是 RGBA")
    require(image.getchannel("A").tobytes() == expected_alpha.tobytes(), "输出透明边界变化")
    path.parent.mkdir(parents=True, exist_ok=True)
    candidate = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        image.save(candidate, format="PNG", compress_level=2)
        with Image.open(candidate) as stored:
            require(stored.size == image.size and stored.mode == "RGBA", "PNG 回读格式或尺寸不符")
            require(pixels(stored.getchannel("A")) == pixels(expected_alpha), "PNG 回读 Alpha 不符")
        os.replace(candidate, path)
    finally:
        candidate.unlink(missing_ok=True)
    return digest(path)


def history_for():
    data = defaultdict(list)
    paths = sorted(ROOT.glob("portrait-*/receipts.jsonl")) + sorted(ROOT.glob("lanes/portrait-*/receipts.jsonl"))
    for path in paths:
        for number, row in enumerate(rows(path), 1):
            data[row["job_id"]].append({**row, "evidence_path": str(path), "evidence_line": number})
    return data


def get_raw(receipt):
    if "image_gen" not in str(receipt.get("tool")):
        return None
    specs = ("native_candidate_spec", "raw_imagegen_inspection")
    spec = next((receipt[n] for n in specs if receipt.get(n)), {})
    fields = ("native_candidate", "native_output", "raw_imagegen_output")
    for field in fields:
        value = receipt.get(field)
        if not isinstance(value, str):
            continue
        path = Path(value)
        if path.is_file() and (not spec.get("sha256") or digest(path) == spec["sha256"]):
            return path
    return None


def direct_tool_receipts():
    receipts = {}
    for path in sorted((OUTPUT / "新返图").glob("*.jsonl")):
        for number, row in enumerate(rows(path), 1):
            match = MODEL_PATH.search(row.get("hint", ""))
            native = Path(match.group(1)) if match is not None else None
            raw = str(native) if native and native.is_file() else None
            receipts[row["job_id"]] = {
                **row, "native_output": raw, "evidence_path": str(path), "evidence_line": number,
                "error": row.get("error") or (None if raw else "本次工具未返回可读的原生 PNG"),
            }
    return receipts


def exact_patch_source(r, source_digest, patch_jobs):
    references = list((r.get("actual_edit_inputs") or [])[:1])
    references.extend(v for v in (r.get("input_patch"), r.get("source_path")) if v)
    source = r.get("source")
    if isinstance(source, dict) and source.get("input_patch"):
        references.append(source["input_patch"])
    for value in dict.fromkeys(references):
        path = Path(value)
        if path.is_file() and digest(path) == source_digest:
            return True
    if r.get("source_patch", {}).get("sha256") == source_digest:
        return True
    donor_job = r.get("model_source_job")
    if donor_job:
        return r.get("source_archive_and_rgba_verified") and patch_jobs[donor_job]["source_patch"]["sha256"] == source_digest
    return False


def accepted_output(receipt):
    if receipt.get("status") not in {"ready", "review"} or not receipt.get("output"):
        return None
    path = Path(receipt["output"])
    checksum = receipt.get("output_sha256") or (receipt.get("output_spec") or {}).get("sha256")
    if path.is_file() and checksum and digest(path) == checksum:
        return path
    return None


def best_rgb_registration(source, raw):
    """Confirm a corresponding full frame or visible box before transferring detail."""
    w, h = source.size
    source_a = source.getchannel("A")
    alpha_cutoff = lambda a: a.point([0] * 32 + [255] * 224)
    source_box = alpha_cutoff(source_a).getbbox()
    raw_box = alpha_cutoff(raw.getchannel("A")).getbbox()
    require(source_box and raw_box, "原画或返图没有可配准的像素")
    frame = (0, 0, raw.width, raw.height)
    choices = []
    source_w, source_h = source_box[2] - source_box[0], source_box[3] - source_box[1]
    for source_frame, target_box, method in (
        (frame, (0, 0, w, h), "full_canvas_ratio_correction"),
        (raw_box, source_box, "visible_alpha_box_registration"),
    ):
        rw, rh = source_frame[2] - source_frame[0], source_frame[3] - source_frame[1]
        ow, oh = target_box[2] - target_box[0], target_box[3] - target_box[1]
        ratio_error = abs((rw * oh) / (rh * ow) - 1)
        if ratio_error > (0.19 if method == "visible_alpha_box_registration" else 0.10):
            continue
        candidate = Image.new("RGBA", (w, h))
        candidate.paste(raw.resize((ow, oh), RESAMPLE, box=source_frame), target_box[:2])
        sample_mask = np.asarray(source_a) >= 244
        native = np.asarray(source.convert("RGB").filter(ImageFilter.GaussianBlur(1.15)), dtype=np.int16)
        projected = np.asarray(candidate.convert("RGB").filter(ImageFilter.GaussianBlur(1.15)), dtype=np.int16)
        donor = np.asarray(candidate.getchannel("A")) >= 160
        check = sample_mask & donor
        if not np.any(check) or not np.any(sample_mask):
            continue
        overlap = int(check.sum()) / int(sample_mask.sum())
        error = float(np.abs(native[check] - projected[check]).mean())
        choices.append((error + 35 * (1 - overlap), error, overlap, source_frame, target_box, method, ratio_error))
    require(choices, "返图画幅或可见轮廓超出原图配准范围")
    _, error, overlap, source_frame, target_box, method, ratio_error = min(choices)
    require(error <= 42 and overlap >= 0.61, f"返图与原件颜色/轮廓吻合不足 ({error:.1f}, {overlap:.2f})")
    return {
        "model_crop": source_frame, "source_box": target_box, "registration": method,
        "raw_ratio_error": round(ratio_error, 6), "preview_rgb_mae": round(error, 3),
        "visible_overlap": round(overlap, 5), "source_visible_box_size": [source_w, source_h],
    }


def seeded_by_model(source, raw):
    """Extract only matching added line contrast while keeping the original color and alpha."""
    geometry = best_rgb_registration(source, raw)
    width, height = source.size
    factor = min(4, 760 / max(width, height))
    sw, sh = max(1, round(width * factor)), max(1, round(height * factor))
    reference = target_size(source, (sw, sh))
    left, top, right, bottom = geometry["source_box"]
    dest = (round(left * sw / width), round(top * sh / height),
            round(right * sw / width), round(bottom * sh / height))
    donor = Image.new("RGBA", (sw, sh))
    donor.paste(raw.resize((dest[2] - dest[0], dest[3] - dest[1]), RESAMPLE,
                           box=geometry["model_crop"]), dest[:2])
    likeness = ImageChops.difference(reference.convert("RGB").filter(ImageFilter.GaussianBlur(2)),
                                     donor.convert("RGB").filter(ImageFilter.GaussianBlur(2)))
    allowed = (np.asarray(likeness).max(axis=2) <= 25) & (np.asarray(donor.getchannel("A")) >= 224)
    allowed &= np.asarray(reference.getchannel("A").filter(ImageFilter.MinFilter(7))) >= 244
    allowed[:5] = allowed[-5:] = False
    allowed[:, :5] = allowed[:, -5:] = False
    old_gray = reference.convert("L")
    new_gray = donor.convert("L")
    old_signal = np.asarray(old_gray, dtype=np.int16) - np.asarray(old_gray.filter(ImageFilter.GaussianBlur(1.55)), dtype=np.int16)
    new_signal = np.asarray(new_gray, dtype=np.int16) - np.asarray(new_gray.filter(ImageFilter.GaussianBlur(1.55)), dtype=np.int16)
    contribution = np.sign(old_signal) * np.clip((np.abs(new_signal) - np.abs(old_signal)) * 0.7, 0, 5)
    contribution[(old_signal * new_signal < 3) | ~allowed] = 0
    contribution = np.rint(contribution).astype(np.int8)
    count = int(np.count_nonzero(contribution))
    require(count > 0, "返图没有可在原线条上配准的新增清晰度")
    adjusted = np.array(reference)
    for channel in range(3):
        adjusted[:, :, channel] = np.clip(adjusted[:, :, channel].astype(np.int16) + contribution, 0, 255)
    return Image.fromarray(adjusted), {**geometry, "generated_texture_pixels": count, "size": [sw, sh]}


def historical_model_art(source, runtime, receipt, component):
    """Reuse previously accepted model detail when its source geometry is verified."""
    with Image.open(runtime) as im:
        require(im.mode == "RGBA", "旧注册图不是 RGBA")
        if not component:
            info = receipt.get("registration") or {}
            require(info.get("generated_texture_pixels", 0) > 0, "旧主图没有实际采用模型像素")
            expected = source.getchannel("A").resize(im.size, RESAMPLE)
            require(pixels(im.getchannel("A")) == pixels(expected), "旧主图的 Alpha 与原件不同")
            return im.copy(), {"registration": "reviewed_full_sprite_source_alpha", "size": list(im.size),
                               "generated_texture_pixels": info["generated_texture_pixels"]}
        require(receipt.get("ai_adopted"), "旧补块没有实际采用模型像素")
        stage = receipt.get("stage_rect")
        nominal = receipt.get("nominal_work_rect", receipt.get("nominal_stage_rect"))
        if not nominal:
            nominal = stage
        require(stage and nominal, "旧补块缺少可还原原矩形的坐标")
        crop = (nominal[0] - stage[0], nominal[1] - stage[1], nominal[2] - stage[0], nominal[3] - stage[1])
        require(0 <= crop[0] < crop[2] <= im.width and 0 <= crop[1] < crop[3] <= im.height,
                "旧补块超出名义原矩形")
        return seeded_by_model(source, im.crop(crop))


def master_receipt(job_id, kind, source_path, source, donor_receipt, raw_path, seed, registration, geometry, content_key):
    size = required_master_size(*source.size)
    checked = source.getchannel("A").resize(size, RESAMPLE)
    # Keep crisp source edges even if the model pass had a slightly different intermediate pixel grid.
    master = seed.resize(size, RESAMPLE)
    master.putalpha(checked)
    folder = {"portrait": "完整立绘", "technical_base": "技术底图", "component": "独立补块"}[kind]
    output = OUTPUT / folder / f"{content_key}.png"
    with Image.open(raw_path) as raw:
        require(raw.format == "PNG" and raw.width > 0 and raw.height > 0, "实际工具返图不是 PNG")
        require(raw.width >= source.width and raw.height >= source.height,
                "实际工具返图小于原图")
        raw_size, raw_mode = list(raw.size), raw.mode
    checksum = save_png(output, master, checked)
    return {
        "job_id": job_id, "kind": kind, "master_path": str(output), "source_path": str(source_path),
        "source_size": list(source.size), "master_size": list(size), "raw_size": raw_size,
        "tool": "Codex image_gen.imagegen", "raw_path": str(raw_path), "raw_mode": raw_mode,
        "source_sha256": digest(source_path), "raw_sha256": digest(raw_path), "master_sha256": checksum,
        "source_rgba_sha256": pixels(source), "master_alpha_sha256": pixels(checked),
        "model_source_job_id": donor_receipt["job_id"], "model_source_receipt_path": donor_receipt["evidence_path"],
        "model_source_receipt_line": donor_receipt["evidence_line"], "prompt": donor_receipt.get("actual_model_prompt") or donor_receipt.get("prompt"),
        "model_receipt": donor_receipt.get("hint") or donor_receipt.get("tool_receipt"),
        "geometry": {**geometry, "source_to_master_scale": [size[0] // gcd(size[0], source.width),
                                                           source.width // gcd(size[0], source.width)],
                     "alpha_policy": "original_straight_alpha_resampled_once", "raw_registration": registration},
    }


def runtime_binding(receipt):
    patch = accepted_output(receipt)
    rect = receipt.get("stage_rect")
    straight = receipt.get("technical_base_output") or receipt.get("base_output")
    base = receipt.get("composition_base_output") or straight
    expected_base_sha = receipt.get("composition_base_output_sha256") or receipt.get("base_output_sha256")
    require(patch and rect and base and expected_base_sha, "旧 1080p 贴图或基图未登记")
    base = Path(base)
    require(base.is_file() and digest(base) == expected_base_sha, "已验证运行基图缺档或指纹变化")
    with Image.open(patch) as edit, Image.open(base) as layer:
        left, top, right, bottom = rect
        require(0 <= left < right <= layer.width and 0 <= top < bottom <= layer.height, "运行贴图矩形越界")
        require(edit.mode == "RGBA" and edit.size == (right-left, bottom-top), "运行贴图尺寸或格式不符")
    return {
        "runtime_texture_path": str(patch), "runtime_texture_sha256": digest(patch),
        "runtime_rect": rect, "runtime_rect_space": receipt.get("stage_rect_coordinate_space"),
        "runtime_candidate_stage_rect": receipt.get("candidate_1920x1080_stage_rect"),
        "runtime_base_path": str(base), "runtime_base_sha256": expected_base_sha,
        "runtime_composite_verification": receipt.get("composite_verification"),
        "runtime_png_reuses_previous_registration": True,
        "runtime_replace_mode": "replace_rgba_without_alpha_blend",
    }


def direct_runtime(job, source, master, seed, old):
    require(job["geometry"]["native_origin_shift"] == [0, 0], "偏移组件需历史投影基图")
    require(job["technical_base_id"] is None, "技术组件需有独立运行基图")
    require(master is not None, "当前路线尚无可用运行基图")
    base_path = Path(master["runtime_texture_path"])
    rect = job["geometry"]["native_rect"]
    with Image.open(base_path) as frame, Image.open(master["source_path"]) as orig:
        require(orig.size == tuple(job["geometry"]["native_target_canvas"]), "当前路线原始基图尺寸不符")
        target = orig.copy()
        target.paste(source, rect[:2])
        require(pixels(target) == job["target"]["rgba_sha256"], "原附件无法重放为冻结目标")
        before = target_size(orig, frame.size)
        after = target_size(target, frame.size)
        change_box = ImageChops.difference(before.convert("RGB"), after.convert("RGB")).getbbox()
        alpha_box = ImageChops.difference(before.getchannel("A"), after.getchannel("A")).getbbox()
        mapped = [round(v * frame.size[i % 2] / orig.size[i % 2]) for i, v in enumerate(rect)]
        actual = mapped[:]
        for box in (change_box, alpha_box):
            if box:
                actual = [min(actual[i], box[i]) if i < 2 else max(actual[i], box[i]) for i in range(4)]
        initial = np.asarray(before.crop(tuple(actual)))
        final = np.asarray(after.crop(tuple(actual)))
        edit = np.array(frame.crop(tuple(actual)))
        changed = np.any(initial != final, axis=2)
        edit[changed] = final[changed]
        width, height = mapped[2] - mapped[0], mapped[3] - mapped[1]
        adapted = np.asarray(seed.resize((width, height), RESAMPLE), dtype=np.int16)
        original = np.asarray(source.resize((width, height), RESAMPLE), dtype=np.int16)
        patch_x, patch_y = mapped[0] - actual[0], mapped[1] - actual[1]
        region = edit[patch_y:patch_y+height, patch_x:patch_x+width, :3]
        eligible = changed[patch_y:patch_y+height, patch_x:patch_x+width].copy()
        eligible[:3] = eligible[-3:] = False
        eligible[:, :3] = eligible[:, -3:] = False
        delta = np.clip(adapted[:, :, :3] - original[:, :, :3], -4, 4)
        region[eligible] = np.clip(region[eligible].astype(np.int16) + delta[eligible], 0, 255)
        texture = Image.fromarray(edit)
        alpha = after.getchannel("A").crop(tuple(actual))
        path = OUTPUT / "运行贴图" / f"{job['job_id']}.png"
        checksum = save_png(path, texture, alpha)
    return {
        "runtime_texture_path": str(path), "runtime_texture_sha256": checksum, "runtime_rect": actual,
        "runtime_rect_space": "accepted_master_local", "runtime_base_path": str(base_path),
        "runtime_base_sha256": master["runtime_texture_sha256"], "runtime_png_reuses_previous_registration": False,
        "runtime_replace_mode": "replace_rgba_without_alpha_blend",
        "runtime_original_target_native_rgba_verified": True,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", choices=("portrait", "component", "technical_base"), action="append")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--job", action="append")
    args = parser.parse_args()
    history = history_for()
    updates = direct_tool_receipts()
    main_jobs = {j["job_id"]: j for j in rows(PLAN / "原画排单.jsonl") if j["queue_kind"] == "portrait"}
    technical = {j["technical_base_id"]: j for j in rows(PLAN / "原技术基图.jsonl")}
    old_technical = {j["technical_base_id"]: j for j in rows(ROOT / "lanes/portrait-technical/technical-bases.jsonl")}
    modules = {j["job_id"]: j for j in rows(PLAN / "组件排单.jsonl") if "portrait" in j["art_roles"]}
    existing = {j["job_id"]: j for j in optional(OUTPUT / "receipts.jsonl")}
    failed = {j["job_id"]: j for j in optional(OUTPUT / "failures.jsonl")}
    candidates = defaultdict(list)
    for key, job in modules.items():
        content = job["source_patch"]["sha256"]
        for item in [updates.get(key), *reversed(history[key])]:
            if item and get_raw(item) and exact_patch_source(item, content, modules):
                candidates[content].append(item)
    independent = {row["source_sha256"]: row for row in existing.values() if row["kind"] == "component"}
    counts = Counter()
    group = (("portrait", main_jobs), ("technical_base", technical), ("component", modules))
    with (OUTPUT / "receipts.jsonl").open("a", encoding="utf-8", newline="\n") as out:
        for kind, jobs in group:
            if args.kind and kind not in args.kind:
                continue
            for key, job in jobs.items():
                if key in existing or args.job and key not in args.job:
                    continue
                if args.limit and counts["attempted"] == args.limit:
                    break
                counts["attempted"] += 1
                old = history[key][-1] if history[key] else {}
                seed = None
                source_path = None
                try:
                    if kind == "portrait":
                        source_path = Path(old["source"])
                        source = read_original(source_path, job["source"])
                        raw_path = get_raw(old)
                        require(raw_path, "旧立绘模型原生返图缺档或指纹不同")
                        runtime = accepted_output(old)
                        require(runtime, "旧立绘经过验收的运行栅格缺档")
                        seed, reg = historical_model_art(source, runtime, old, False)
                        geometry = {
                            **stage_geometry(job["source"]), "frozen_geometry": job["geometry"],
                            "runtime_texture_path": str(runtime), "runtime_texture_sha256": digest(runtime),
                        }
                        receipt = master_receipt(key, kind, source_path, source, old, raw_path, seed, reg, geometry, key)
                    elif kind == "technical_base":
                        source_path = Path(old_technical[key]["native_output"])
                        source = read_original(source_path, job["source"])
                        current = updates.get(key, {})
                        raw_path = get_raw(current)
                        require(raw_path, current.get("error") or "缺少技术底图的独立 Codex 编辑")
                        with Image.open(raw_path) as raw:
                            seed, reg = seeded_by_model(source, raw.convert("RGBA"))
                        runtime = Path(old_technical[key]["output"])
                        runtime_sha = digest(runtime)
                        require(runtime_sha == old_technical[key]["output_spec"]["sha256"], "技术底图的旧运行纹理变动")
                        geometry = {**old_technical[key]["geometry"], "runtime_texture_path": str(runtime),
                                    "runtime_texture_sha256": runtime_sha, "dependent_component_jobs": job["component_routes"]}
                        receipt = master_receipt(key, kind, source_path, source, current, raw_path, seed, reg, geometry, key)
                    else:
                        content = job["source_patch"]["sha256"]
                        source_path = GALLERY / job["source_patch"]["relative_path"]
                        source = read_patch(source_path, job)
                        prior = independent.get(content)
                        if not prior and not candidates.get(content):
                            error = (updates.get(key) or {}).get("error")
                            previous = old.get("tool_receipt") or old.get("model_error")
                            if "moderation_blocked" in str(previous):
                                error = previous
                            raise ValueError(error or "缺少可追溯的独立补块 Codex 编辑")
                        runtime_master = existing.get(job["depends_on_master_job"] or job["technical_base_id"])
                        try:
                            if updates.get(key) and not updates[key].get("error"):
                                raise ValueError("new model edit")
                            runtime = runtime_binding(old)
                        except ValueError:
                            try:
                                if prior:
                                    with Image.open(prior["master_path"]) as image:
                                        seed = image.resize((min(image.width, 750), round(min(image.width, 750) * image.height / image.width)), RESAMPLE)
                                elif candidates.get(content):
                                    selected = candidates[content][0]
                                    with Image.open(get_raw(selected)) as raw:
                                        seed, _ = seeded_by_model(source, raw.convert("RGBA"))
                                runtime = direct_runtime(job, source, (runtime_master or {}).get("geometry"), seed, old)
                            except (ValueError, KeyError, OSError):
                                runtime = runtime_binding(old)
                        geometry = {
                            **job["geometry"], **runtime, "base_job_id": job["depends_on_master_job"],
                            "technical_base_id": job["technical_base_id"], "source_context_key": job["source_context_key"],
                            "target_source_identity": job["target"],
                            "runtime_base_master_path": (runtime_master or {}).get("master_path"),
                        }
                        if prior:
                            require(Path(prior["master_path"]).is_file() and digest(Path(prior["master_path"])) == prior["master_sha256"],
                                    "相同独立补块母版缺档或变化")
                            receipt = {**prior, "job_id": key, "source_path": str(source_path),
                                       "geometry": {**geometry, **{k: prior["geometry"][k] for k in (
                                           "source_to_master_scale", "alpha_policy", "raw_registration"
                                       )}}, "independent_master_shared_with": prior["job_id"]}
                        else:
                            why = []
                            for donor in candidates[content]:
                                raw_path = get_raw(donor)
                                try:
                                    with Image.open(raw_path) as raw:
                                        seed, reg = seeded_by_model(source, raw.convert("RGBA"))
                                except ValueError as exc:
                                    try:
                                        prior_patch = accepted_output(donor)
                                        require(prior_patch, "缺旧验收纹理")
                                        seed, reg = historical_model_art(source, prior_patch, donor, True)
                                        reg["historical_registered_art"] = str(prior_patch)
                                    except ValueError as old_exc:
                                        why.append(f"{donor['job_id']}: {exc}; {old_exc}")
                                        continue
                                receipt = master_receipt(key, kind, source_path, source, donor, raw_path, seed, reg, geometry, content)
                                independent[content] = receipt
                                break
                            else:
                                raise ValueError("；".join(dict.fromkeys(why))[:2500])
                    out.write(json.dumps(receipt, ensure_ascii=False) + "\n")
                    out.flush()
                    existing[key] = receipt
                    failed.pop(key, None)
                    counts[kind] += 1
                    if counts[kind] % 25 == 0:
                        print(kind, counts[kind], flush=True)
                except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
                    failed[key] = {"job_id": key, "reason": str(exc), "source_path": str(source_path) if source_path else None}
                    counts["failed"] += 1
    atomic_text(OUTPUT / "failures.jsonl", failed.values())
    print(json.dumps(dict(counts), ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

