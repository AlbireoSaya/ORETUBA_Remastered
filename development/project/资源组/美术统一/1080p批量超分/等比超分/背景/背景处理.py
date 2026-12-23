"""Prepare exact original background inputs and register built-in image edits."""
from argparse import ArgumentParser
from collections import defaultdict
from contextlib import ExitStack, closing
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname
import json
import sys

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
BATCH = HERE.parents[1]
ART = BATCH.parent
PLAN = ART / "1080p超分试制_20261125"
TOOLS = ART.parents[1] / "编程组" / "统一素材索引"
sys.path.insert(0, str(HERE.parent))
from size_prompt import size_prompt, target_size

sys.path.insert(0, str(TOOLS))
from build_portrait_expressions import DEFAULT_DB, OriginalReader, read_db, original_db_asset
from build_picture_gallery import verified_local_png

sys.path.insert(0, str(Path(DEFAULT_DB.anchor) / "E盘暂存" / "codex借用" / "临时" /
                       "five-source-used-assets-20261122" / "hd-registration-libs"))
import cv2
import numpy as np
cv2.setNumThreads(1)

METHOD = "Codex image_gen.imagegen; OpenCV registration and source-anchored detail; PNG"
PROMPT = (" Enhance resolution, keeping the source's visual style, shapes, positions, color palette, "
          "lighting, scene, typography, and silhouettes. Keep faces at their original level of realism "
          "and preserve native texture. Remove resize artifacts subtly. Do not invent or reconstruct objects.")
STAGE_COORDS = HERE.parent / "裁剪" / "广告补块坐标.jsonl"
SCREEN = (" The rectangular display stays dark and empty with the same dimensions and exact four corners. "
          "Do not change the ALBATROSS sign under it or any surrounding typography, architecture, "
          "traffic signals, stripes, or figures.")
AD = (" This original crop is a registered advertisement patch. Preserve every glyph, color, edge, "
      "rectangular and transparent region, and any existing image of a sign, with its exact source position.")


def rows(path):
    if path.is_file():
        return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    return []


def save_rows(path, items):
    pending = path.with_suffix(".tmp")
    pending.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in items),
                       encoding="utf-8", newline="\n")
    pending.replace(path)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def open_rgba(path):
    with Image.open(path) as im:
        return im.convert("RGBA")


def verified_source(path, source):
    if not path.is_file():
        return None
    try:
        im = open_rgba(path)
    except OSError:
        return None
    if list(im.size) == source["native_canvas"] and sha256(im.tobytes()).hexdigest() == source["rgba_sha256"]:
        return im
    return None


def prepare():
    originals = [item for item in rows(PLAN / "原画排单.jsonl") if item["queue_kind"] == "background"]
    modules = [item for item in rows(PLAN / "组件排单.jsonl") if item["job_id"].startswith("BG-MODULE-")]
    prior = BATCH / "lanes" / "background-event-handoff" / "event-owner-handoff.jsonl"
    local = {r["job_id"]: r for r in rows(prior) if r["status"] in
             {"explicit_tool_refusal", "not_submitted_content_scope"}}
    order = {r["job_id"]: r["number"] for r in rows(BATCH / "ledger" / "background-review-index.jsonl")}
    source_options = defaultdict(list)
    for index in (BATCH / "lanes").glob("*/work.json"):
        try:
            batch = json.loads(index.read_text(encoding="utf-8-sig"))
        except ValueError:
            continue
        for x in batch if isinstance(batch, list) else ():
            if isinstance(x, dict) and x.get("job_id") and x.get("input"):
                source_options[x["job_id"]].append(Path(x["input"]))
    screen_regions = {r["depends_on_master_job"]: r["geometry"]["native_rect"] for r in modules}
    known = {r["job_id"]: r for r in rows(HERE / "sources.jsonl")}
    failures = {r["job_id"]: r for r in rows(HERE / "failures.jsonl")}
    with ExitStack() as ctx:
        db = ctx.enter_context(closing(read_db(DEFAULT_DB)))
        assets = {}
        reader = OriginalReader(ctx, assets, None)
        for job in sorted(originals, key=lambda r: (r["job_id"] not in screen_regions, order.get(r["job_id"], ""))):
            jid, source = job["job_id"], job["source"]
            if jid in known and Path(known[jid]["source_path"]).is_file():
                continue
            options = source_options[jid]
            cache = HERE / "原图缓存" / f"{jid}.png"
            path = cache
            try:
                im = None
                for candidate in [*options, cache]:
                    im = verified_source(candidate, source)
                    if im is not None:
                        path = candidate
                        break
                if im is None:
                    asset = original_db_asset(db, (source["source"], source["key"]))
                    assets[jid] = asset
                    im, existing = verified_local_png(asset, reader.candidates)
                    if existing:
                        path = Path(url2pathname(urlsplit(existing).path))
                    else:
                        im, _ = reader.get(jid)
                if list(im.size) != source["native_canvas"] or sha256(im.tobytes()).hexdigest() != source["rgba_sha256"]:
                    raise ValueError("原图 RGBA 或尺寸和排单不同")
                if path == cache and not path.is_file():
                    cache.parent.mkdir(exist_ok=True)
                    im.save(cache)
                alpha = im.getchannel("A").getextrema()[0] < 255
                screen = screen_regions.get(jid)
                known[jid] = dict(job_id=jid, number=order[jid], name=source["name"],
                                  source_path=str(path.resolve()), source_size=list(im.size), alpha=alpha,
                                  prompted_size=list(target_size(*im.size)), protected_rect=screen,
                                  source_rgba_sha256=source["rgba_sha256"], local_handoff=jid in local,
                                  prior_status=local.get(jid, {}).get("status"),
                                  prompt=size_prompt(*im.size, alpha) + PROMPT + (SCREEN if screen else ""))
            except (OSError, ValueError, RuntimeError) as e:
                failures[jid] = dict(job_id=jid, source_path=str(Path(source.get("original_locator", {}).get(
                    "path") or cache).resolve()), reason=f"无法取得排单指纹匹配的原图：{e}")
                continue
            if jid in local:
                failures[jid] = dict(job_id=jid, source_path=known[jid]["source_path"],
                                     reason=local[jid]["reason"], prior_status=local[jid]["status"],
                                     attempted=False, prior_generation_attempted=local[jid]["status"] == "explicit_tool_refusal",
                                     prior_record=str(prior.resolve()))
    for job in modules:
        jid = job["job_id"]
        path = DEFAULT_DB.parent / "图片总目录" / job["source_patch"]["relative_path"]
        if not path.is_file() or digest(path) != job["source_patch"]["sha256"]:
            failures[jid] = dict(job_id=jid, source_path=str(path.resolve()), reason="原生补块缺失或指纹不符")
            continue
        im = open_rgba(path)
        rect = job["geometry"]["native_rect"]
        assert im.size == (rect[2]-rect[0], rect[3]-rect[1]), (jid, im.size, rect)
        alpha = im.getchannel("A").getextrema()[0] < 255
        known[jid] = dict(job_id=jid, number=order[jid], name=job["target"]["name"],
                          source_path=str(path.resolve()), source_size=list(im.size), alpha=alpha,
                          prompted_size=list(target_size(*im.size)), local_handoff=False,
                          source_patch_sha256=job["source_patch"]["sha256"],
                          base_job=job["depends_on_master_job"],
                          native_patch_rect=rect, native_base_canvas=job["geometry"]["native_target_canvas"],
                          prompt=size_prompt(*im.size, alpha) + PROMPT + AD)
    save_rows(HERE / "sources.jsonl", sorted(known.values(), key=lambda x: x["number"]))
    save_rows(HERE / "failures.jsonl", failures.values())
    print(len(originals), len(modules), len(known), len(failures), flush=True)


def fit_affine(reference, candidate):
    sift = cv2.SIFT_create(nfeatures=1600)
    refpoints, refdesc = sift.detectAndCompute(reference, None)
    candpoints, canddesc = sift.detectAndCompute(candidate, None)
    pairs = cv2.BFMatcher().knnMatch(refdesc, canddesc, k=2) if refdesc is not None and canddesc is not None else []
    matches = [best for pair in pairs if len(pair) == 2 for best, other in [pair] if best.distance < .75 * other.distance]
    if len(matches) >= 10:
        a = np.float32([refpoints[x.queryIdx].pt for x in matches])
        b = np.float32([candpoints[x.trainIdx].pt for x in matches])
        matrix, inliers = cv2.estimateAffine2D(a, b, ransacReprojThreshold=2.7)
        if matrix is not None and max(abs(matrix[0, 1]), abs(matrix[1, 0])) < .10:
            if .85 < matrix[0, 0] < 1.15 and .85 < matrix[1, 1] < 1.15 and int(inliers.sum()) >= 10:
                return matrix, int(inliers.sum())
    return np.eye(2, 3, dtype=np.float32), 0


def protect(job, size):
    sw, sh = job["source_size"]
    w, h = size
    result = np.ones((h, w), dtype=np.float32)
    screen = job.get("protected_rect")
    if not screen:
        return result, []
    # The patch crosses the screen frame. Its surrounding source pixels also anchor later compositing.
    lock = [screen]
    if job["name"].lower().startswith("bg07"):
        lock += [[188, 389, 272, 468], [411, 387, 489, 460]]
    if [sw, sh] != [800, 600]:
        raise ValueError("受保护的背景坐标只能用于 800×600 底板")
    fade = round(7 * w / sw)
    for region in lock:
        x0,y0,x1,y1 = [round(q * (w if j % 2 == 0 else h) / (sw if j % 2 == 0 else sh))
                       for j, q in enumerate(region)]
        result[max(0,y0-fade):y1+fade,max(0,x0-fade):x1+fade] = 0
    return cv2.GaussianBlur(result, (0, 0), fade / 4), lock


def calibrate(job, path):
    src, gen = open_rgba(job["source_path"]), open_rgba(path)
    sw, sh = src.size
    rw, rh = gen.size
    w, h = apparent_size(job)
    if abs((rw / rh) / (sw / sh) - 1) > .095:
        raise ValueError(f"返图宽高比与源图偏差超过 9.5% ({rw}×{rh})")
    gen_rgb = gen.convert("RGB")
    src_rgb = src.convert("RGB")
    reference_size = (max(40, round(sw * min(1, 640 / max(sw, sh)))),
                      max(40, round(sh * min(1, 640 / max(sw, sh)))))
    small = tuple(max(24, int(d / 2)) for d in reference_size)
    reference = np.asarray(src_rgb.resize(reference_size, Image.Resampling.LANCZOS))
    candidate = np.asarray(gen_rgb.resize(reference_size, Image.Resampling.LANCZOS))
    a = cv2.cvtColor(reference, cv2.COLOR_RGB2GRAY)
    b = cv2.cvtColor(candidate, cv2.COLOR_RGB2GRAY)
    matrix, inliers = fit_affine(a, b)
    before = float(np.abs(reference.astype(np.float32) - candidate).mean())
    rough = cv2.warpAffine(b, matrix, reference_size, flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                           borderMode=cv2.BORDER_REPLICATE)
    flow = cv2.calcOpticalFlowFarneback(cv2.resize(a, small), cv2.resize(rough, small), None,
                                       .5, 4, 21, 5, 7, 1.5, 0)
    flow = np.clip(cv2.GaussianBlur(flow, (0, 0), 2.5), -13, 13)
    flow = cv2.resize(flow, (w, h), interpolation=cv2.INTER_CUBIC)
    map_y, map_x = np.indices((h, w), dtype=np.float32)
    xref = (map_x + .5) * reference_size[0] / w - .5 + flow[:, :, 0] * reference_size[0] / small[0]
    yref = (map_y + .5) * reference_size[1] / h - .5 + flow[:, :, 1] * reference_size[1] / small[1]
    gx = (matrix[0, 0] * xref + matrix[0, 1] * yref + matrix[0, 2] + .5) * rw / reference_size[0] - .5
    gy = (matrix[1, 0] * xref + matrix[1, 1] * yref + matrix[1, 2] + .5) * rh / reference_size[1] - .5
    del map_x, map_y, xref, yref, flow
    valid = (gx >= 1) & (gy >= 1) & (gx < rw - 2) & (gy < rh - 2)
    reg = cv2.remap(np.asarray(gen_rgb), gx.astype(np.float32), gy.astype(np.float32), cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
    del gx, gy
    base = np.asarray(src_rgb.resize((w, h), Image.Resampling.LANCZOS))
    protected, locked_rects = protect(job, (w, h))
    alpha = np.asarray(src.getchannel("A").resize((w, h), Image.Resampling.LANCZOS))
    blend = .8 * protected * valid * (alpha == 255)
    if job.get("base_job"):
        # Preserve the rim at native RGB and alpha. Independently edited patches must still fit the base.
        blend[:8] = blend[-8:] = 0
        blend[:, :8] = blend[:, -8:] = 0
    sigma = max(1.3, w / (2.2 * sw))
    low_base = cv2.GaussianBlur(base, (0, 0), sigma)
    low_reg = cv2.GaussianBlur(reg, (0, 0), sigma)
    diff = np.abs(low_base.astype(np.int16) - low_reg).mean(axis=2).astype(np.float32)
    after = float(diff[valid].mean()) if np.any(valid) else float("inf")
    if (inliers == 0 and after > 16) or after > 43:
        raise ValueError(f"返图构图对应不足，内点 {inliers}，校准后色差 {after:.2f}")
    blend *= np.clip(1 - cv2.GaussianBlur(diff, (0, 0), sigma) / 30, 0, 1)
    out = np.empty_like(base)
    for i in range(3):
        detail = reg[:, :, i].astype(np.float32) - low_reg[:, :, i]
        out[:, :, i] = np.clip(np.rint(base[:, :, i] + blend * np.clip(detail, -13, 13)), 0, 255)
    exact_lock = protected == 0
    if np.any(base[exact_lock] != out[exact_lock]):
        raise ValueError("保留区与原图等比版本不一致")
    changed = int(np.count_nonzero(np.any(base != out, axis=2)))
    if changed < max(500, 0.001 * w * h):
        if np.max(np.ptp(np.asarray(src_rgb), axis=(0, 1))) > 2:
            raise ValueError(f"可信超分细节覆盖过少，仅 {changed} 像素")
        if after > 3:
            raise ValueError("原画是纯色，返图颜色偏离")
        mode = "实色原画与返图核对后同比采样"
    else:
        mode = "以原画为母版坐标与色彩基线，几何对位后局部叠加可信返图细节"
    final = Image.fromarray(out)
    if job["alpha"] or job.get("base_job"):
        final.putalpha(Image.fromarray(alpha))
    directory = "广告纹理" if job.get("base_job") else "母版"
    output = HERE / directory / f"{job['number']}_{Path(job['name']).stem}_{job['job_id'].split('-')[-1]}.png"
    output.parent.mkdir(exist_ok=True)
    temp = output.with_suffix(".tmp")
    final.save(temp, format="PNG", compress_level=5)
    temp.replace(output)
    with Image.open(output) as checked:
        checked.verify()
    if not job.get("base_job"):
        assert (w, h) == target_size(sw, sh) and w * sh == h * sw and (w > 1920 and h > 1080)
    metrics = dict(mode=mode, inliers=inliers, aligned_model_detail_pixels=changed,
                   raw_to_source_mean_abs_rgb=round(before, 4), registered_mean_abs_rgb=round(after, 4),
                   source_locked_rects=locked_rects, protected_pixel_count=int(exact_lock.sum()),
                   native_alpha_restored=job["alpha"])
    return output, (rw, rh), metrics


def apparent_size(job):
    if job.get("base_job"):
        left, top, right, bottom = patch_geometry(job)["stage_rect"]
        return right-left, bottom-top
    return tuple(job["prompted_size"])


def native_lineage(result, job, preceding=None):
    edit = result.get("edit_input_path")
    if not edit:
        edit = job["source_path"]
    with Image.open(edit) as im:
        edit_size = list(im.size)
    generation = dict(iteration=1 + (preceding or {}).get("iteration", 0), edit_input_path=edit,
                      edit_input_size=edit_size, generated_path=result.get("generated_path"),
                      requested_prompt=result.get("prompt"))
    if result.get("generated_path"):
        with Image.open(result["generated_path"]) as im:
            generation["generated_size"] = list(im.size)
    else:
        generation["error"] = result["error"]
    return generation


def main_size_ready(size):
    return size and size[0] > 1920 and size[1] > 1080


def register():
    known = {r["job_id"]: r for r in rows(HERE / "sources.jsonl")}
    accepted = {r["job_id"]: r for r in rows(HERE / "receipts.jsonl")}
    failures = {r["job_id"]: r for r in rows(HERE / "failures.jsonl")}
    processed = {r["generated_path"] for r in accepted.values()} | {
        r["generated_path"] for r in failures.values() if r.get("generated_path")}
    attempts = defaultdict(list)
    for result in rows(HERE / "returned.jsonl"):
        jid = result["job_id"]
        job = known[jid]
        prior = attempts[jid][-1] if attempts[jid] else None
        try:
            generation = native_lineage(result, job, prior)
        except OSError as e:
            generation = dict(iteration=1 + (prior or {}).get("iteration", 0), error=str(e))
        attempts[jid].append(generation)
        if job["local_handoff"] or jid in accepted:
            continue
        raw = result.get("generated_path")
        if raw in processed or not raw and jid in failures:
            continue
        if not raw:
            failures[jid] = dict(job_id=jid, source_path=job["source_path"], reason=result["error"], attempted=True,
                                 requested_prompt=result.get("prompt"))
            save_rows(HERE / "failures.jsonl", failures.values())
            continue
        path = Path(raw)
        if "generated_size" not in generation:
            failures[jid] = dict(job_id=jid, source_path=job["source_path"], attempted=True,
                                 reason=generation["error"], generated_path=str(path.resolve()))
            continue
        if not job.get("base_job") and not main_size_ready(generation["generated_size"]):
            continue
        try:
            output, raw_size, metrics = calibrate(job, path)
        except (OSError, ValueError, cv2.error) as e:
            failures[jid] = dict(job_id=jid, source_path=job["source_path"], reason=str(e), attempted=True,
                                 generated_path=str(path.resolve()), requested_prompt=result.get("prompt"))
            save_rows(HERE / "failures.jsonl", failures.values())
            print(job["number"], "REVIEW", e, flush=True)
            continue
        receipt = dict(job_id=jid, number=job["number"], source_path=job["source_path"],
                       source_size=job["source_size"], generated_path=str(path.resolve()),
                       generated_size=list(raw_size), master_path=str(output.resolve()),
                       master_size=list(apparent_size(job)), master_sha256=digest(output), tool=METHOD,
                       requested_prompt=result.get("prompt"),
                       generation_lineage=attempts[jid], size_correction=apparent_size(job) != raw_size,
                       calibration=metrics)
        if job.get("base_job"):
            receipt.update(patch_geometry(job), texture_path=str(output.resolve()), texture_sha256=digest(output))
        accepted[jid] = receipt
        failures.pop(jid, None)
        save_rows(HERE / "receipts.jsonl", accepted.values())
        save_rows(HERE / "failures.jsonl", failures.values())
        print(job["number"], metrics, flush=True)



    waiting = []
    for jid, lineage in attempts.items():
        if jid in accepted or jid in failures or known[jid].get("base_job"):
            continue
        last = lineage[-1]
        if last.get("generated_size") is None:
            continue
        run = 0
        for x in reversed(lineage[1:]):
            a, b = x.get("generated_size"), x.get("edit_input_size")
            if a and b and a[0] <= b[0] and a[1] <= b[1]:
                run += 1
            else:
                break
        state = "尺寸停滞待复核" if run >= 2 else "返图待续跑"
        entry = dict(job_id=jid, source_path=known[jid]["source_path"], last=last,
                     lineage=lineage, consecutive_no_growth=run, status=state)
        waiting.append(entry)
        if run >= 2:
            failures[jid] = dict(job_id=jid, source_path=known[jid]["source_path"], attempted=True,
                                 reason=f"连续 {run} 次继续编辑未增长，末次返图仍为 "
                                        f"{last['generated_size'][0]}×{last['generated_size'][1]}",
                                 generation_lineage=lineage, generated_path=last["generated_path"])
    save_rows(HERE / "返图进度.jsonl", waiting)
    save_rows(HERE / "failures.jsonl", failures.values())


def patch_geometry(job):
    jid = job["job_id"]
    coord = next(r for r in rows(STAGE_COORDS) if r["job_id"] == jid)
    if coord["source_box"] != job["native_patch_rect"] or coord["base_job_id"] != job["base_job"]:
        raise ValueError(f"广告原图矩形与裁剪方坐标不一致：{jid}")
    left, top, right, bottom = coord["stage_box_enclosing"]
    return dict(base_job=job["base_job"], native_patch_rect=job["native_patch_rect"],
                stage_rect=[left, top, right, bottom], texture_size=[right-left, bottom-top],
                stage_box_float=coord["stage_box_float"])

def current_rules():
    jobs = rows(HERE / "sources.jsonl")
    for job in jobs:
        if not job.get("base_job"):
            continue
        stage_size = apparent_size(job)
        w, h = stage_size
        sw, sh = job["source_size"]
        job["prompted_size"] = list(stage_size)
        job["prompt"] = (f"Return one full-frame PNG exactly {w}×{h} px, intended for the patch's rectangular "
                         f"opening in a 1920×1080 image. Source patch dimensions are {sw}×{sh} px. "
                         "Preserve all of the original patch, every edge and detail, its native aspect ratio, "
                         "border and alpha. Do not outpaint, crop, add margins, or alter its composition."
                         + PROMPT + AD)
    save_rows(HERE / "sources.jsonl", jobs)
    by_id = {j["job_id"]:j for j in jobs}
    accepted, provisional = [], rows(HERE / "待续跑校准稿.jsonl")
    provisional_ids = {r["job_id"] for r in provisional}
    for row in rows(HERE / "receipts.jsonl"):
        job = by_id[row["job_id"]]
        path = Path(row["master_path"])
        if job.get("base_job"):
            geometry = patch_geometry(job)
            replacing = path.parent.name != "广告纹理"
            if replacing:
                texture = HERE / "广告纹理" / path.name
                texture.parent.mkdir(exist_ok=True)
                with Image.open(path) as original:
                    if digest(path) != row["master_sha256"]:
                        raise ValueError(f"迁移前广告摘要不符：{path}")
                    adjusted = original.convert("RGBA").resize(tuple(geometry["texture_size"]), Image.Resampling.LANCZOS)
                tmp = texture.with_suffix(".tmp")
                adjusted.save(tmp, format="PNG", compress_level=5)
                tmp.replace(texture)
                row["calibration_before_texture"] = dict(path=str(path.resolve()), size=row["master_size"],
                                                         sha256=row["master_sha256"])
                row.update(master_path=str(texture.resolve()), master_sha256=digest(texture),
                           master_size=geometry["texture_size"], size_correction=True)
            row.pop("base_master_size", None)
            row.pop("base_master_patch_rect", None)
            row.update(geometry, texture_path=row["master_path"], texture_sha256=row["master_sha256"])
        elif not main_size_ready(row["generated_size"]):
            if row["job_id"] not in provisional_ids:
                provisional.append(dict(row, status="保留坐标校准稿，返图未过尺寸门槛，未计模型达标"))
            continue
        accepted.append(row)
    save_rows(HERE / "receipts.jsonl", accepted)
    save_rows(HERE / "待续跑校准稿.jsonl", provisional)
    print("accepted", len(accepted), "original-sized follow-up required", len(provisional))
    register()

def sheet(ids, filename):
    source = {r["job_id"]: r for r in rows(HERE / "sources.jsonl")}
    receipt = {r["job_id"]:r for r in rows(HERE / "receipts.jsonl")}
    selected = [source[jid] for jid in ids]
    width, height = 950, len(selected) * 258
    image = Image.new("RGB", (width, height), (237, 237, 237))
    draw = ImageDraw.Draw(image)
    for i, job in enumerate(selected):
        y = i * 258
        row = receipt.get(job["job_id"], {})
        for k, key in enumerate(("source_path", "generated_path", "master_path")):
            path = job[key] if key in job else row.get(key)
            if not path:
                continue
            with Image.open(path) as im:
                thumb = im.convert("RGBA")
            thumb.thumbnail((310, 232), Image.Resampling.LANCZOS)
            x = 315 * k
            image.paste(thumb, (x, y), thumb.getchannel("A"))
            draw.text((x + 4, y + 235), f"{job['number']} {job['name']} {key}", fill=(10, 10, 10))
    image.save(filename)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("prepare", "register", "current-rules", "sheet"))
    cli.add_argument("ids", nargs="*")
    cli.add_argument("--sheet-path", type=Path)
    args = cli.parse_args()
    if args.mode == "prepare":
        prepare()
    elif args.mode == "register":
        register()
    elif args.mode == "current-rules":
        current_rules()
    else:
        sheet(args.ids, args.sheet_path)


