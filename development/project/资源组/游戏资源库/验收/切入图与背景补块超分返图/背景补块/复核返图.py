"""逐项核对并在内存中直贴背景返图，输出可视局部对照和度量。"""

import argparse
from collections import defaultdict
import csv
from functools import cache
from hashlib import file_digest, sha256
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


HERE = Path(__file__).resolve().parent
LIBRARY = HERE.parents[2]
RESOURCES = LIBRARY.parent
PACKAGE = LIBRARY / "美术/超分发包/切入图与背景补块/背景补块"
RETURN = RESOURCES / "切入图与背景补块_超分返图.zip"
RETURN_DIGEST = "e6fa3020c02344c8761a91c6265d05a25e120bd91a6b3fbc80bf270fac3affaf"
TABLE_DIGEST = "cb6fae87933d2c06aad32318a4fb3b6c0c731c25b1a5a2de42b34dbd963a52e6"
SCALE = 12 / 5
CONTEXT = 28
FOCUS = {
    "AD-0042": "left",
    "AD-0018": "left",
    "AD-0020": "left",
    "AD-0041": "bottom",
    "AD-0037": "right",
    "AD-0028": "left",
}


def file_sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def rgba_sha(image):
    return sha256(image.tobytes()).hexdigest()


@cache
def checked_png(relative, expected):
    path = PACKAGE / relative
    assert file_sha(path) == expected, path
    with Image.open(path) as image:
        assert image.format == "PNG", path
        return image.convert("RGBA")


def box(row, prefix):
    return tuple(int(row[prefix + edge]) for edge in ("左", "上", "右", "下"))


def size_text(size):
    return "×".join(map(str, size))


def projection(image, box, filter=Image.Resampling.BICUBIC):
    left, top, right, bottom = box
    return image.transform((right - left, bottom - top), Image.Transform.AFFINE,
                           (1 / SCALE, 0, left / SCALE, 0, 1 / SCALE, top / SCALE), filter)


def rgb(image):
    return np.asarray(image.convert("RGB")).astype(np.int16)


def static_mask(native_base, native_target, box):
    native_delta = np.abs(rgb(native_base) - rgb(native_target)).max(axis=2)
    steady = Image.fromarray(np.uint8(native_delta <= 4) * 255).filter(ImageFilter.MinFilter(7))
    changed = Image.fromarray(np.uint8(native_delta > 12) * 255)
    return (
        np.asarray(projection(steady, box, Image.Resampling.NEAREST)) == 255,
        np.asarray(projection(changed, box, Image.Resampling.NEAREST)) == 255,
    )


def filtered_stats(values, mask):
    values = values[mask]
    if not values.size:
        return ("", "")
    return (round(float(values.mean()), 3), round(float(np.percentile(values, 95)), 3))


def edge_stats(composite, master, steady, w, h):
    x, y = CONTEXT, CONTEXT
    end_x, end_y = x + w, y + h
    upper = slice(x, end_x)
    sides = slice(y, end_y)
    edges = [
        ("上", (y, upper), (y - 1, upper)),
        ("右", (sides, end_x - 1), (sides, end_x)),
        ("下", (end_y - 1, upper), (end_y, upper)),
        ("左", (sides, x), (sides, x - 1)),
    ]
    result = {}
    for name, inner, outer in edges:
        mask = steady[inner] & steady[outer]
        current = np.abs(composite[inner] - master[outer]).mean(axis=1)
        before = np.abs(master[inner] - master[outer]).mean(axis=1)
        induced = np.abs(composite[inner] - master[inner]).mean(axis=1)
        if np.any(mask):
            delta = current[mask] - before[mask]
            result[name] = (
                int(mask.sum()), round(float(induced[mask].mean()), 3),
                round(float(np.percentile(induced[mask], 95)), 3),
                round(float(np.percentile(delta, 95)), 3),
                int((delta > 10).sum()),
            )
        else:
            result[name] = (0, "", "", "", 0)
    return result


def interpolation(patch, returned):
    matches = []
    errors = {}
    actual = rgb(returned)
    for filter in (Image.Resampling.NEAREST, Image.Resampling.BILINEAR,
                   Image.Resampling.BICUBIC, Image.Resampling.LANCZOS):
        resized = patch.resize(returned.size, filter)
        if resized.tobytes() == returned.tobytes():
            matches.append(filter.name)
        errors[filter.name] = round(float(np.abs(rgb(resized) - actual).mean()), 3)
    best = min(errors, key=errors.get)
    return ",".join(matches), best, errors[best]


def best_translation(projected, actual, mask):
    # 度量原图广告区内的像素配准，保留像素级位移的测量边界。
    ref = projected.mean(axis=2)
    got = actual.mean(axis=2)
    k = 4
    ref_high = ref[1:-1, 1:-1] * 4 - ref[:-2, 1:-1] - ref[2:, 1:-1] - ref[1:-1, :-2] - ref[1:-1, 2:]
    got_high = got[1:-1, 1:-1] * 4 - got[:-2, 1:-1] - got[2:, 1:-1] - got[1:-1, :-2] - got[1:-1, 2:]
    focus = mask[1 + k:-1 - k, 1 + k:-1 - k] & (np.abs(ref_high[k:-k, k:-k]) > 4)
    wanted = ref_high[k:-k, k:-k][focus]
    if wanted.size < 100:
        return ("", "", "", "")
    height, width = ref_high.shape
    scores = {}
    for dx in range(-k, k + 1):
        for dy in range(-k, k + 1):
            sample = got_high[k + dy:height - k + dy, k + dx:width - k + dx][focus]
            values = np.corrcoef(wanted, sample)
            scores[dx, dy] = values[0, 1]
    dx, dy = max(scores, key=scores.get)
    return dx, dy, round(float(scores[dx, dy]), 4), round(float(scores[0, 0]), 4)


def sheet(path, label, native, before, after):
    assets = (("Native target x2.4", native), ("HD master + return", after), ("HD master off", before))
    w, h = before.size
    output = Image.new("RGB", (w * len(assets) + 8 * (len(assets) - 1), h + 54), "#17191d")
    draw = ImageDraw.Draw(output)
    font = ImageFont.load_default(size=16)
    draw.text((4, 4), label, font=font, fill="white")
    for n, (title, image) in enumerate(assets):
        x = n * (w + 8)
        draw.text((x + 4, 27), title, font=font, fill="white")
        output.paste(image.convert("RGB"), (x, 54))
    output.save(path, quality=91, subsampling=0, optimize=True)


def distance_in_rect(size):
    width, height = size
    y, x = np.ogrid[:height, :width]
    return np.minimum(np.minimum(y, height - 1 - y), np.minimum(x, width - 1 - x))


def edge_panel(number, before, after, distance):
    """局部标出生产框边，并预览恢复母版静态像素的效果。"""
    side = FOCUS[number]
    pad = CONTEXT
    h, w = distance.shape
    region = (pad, pad, pad + w, pad + h)
    inside = (slice(pad, pad + h), slice(pad, pad + w))
    a, b = rgb(after), rgb(before)
    difference = np.abs(a[inside] - b[inside]).mean(axis=2)
    if side == "left":
        x, y = pad, pad + int(difference[:, 0].argmax())
    elif side == "right":
        x, y = pad + w, pad + int(difference[:, -1].argmax())
    else:
        x, y = pad + int(difference[-1].argmax()), pad + h
    x = min(max(21, x), before.width - 21)
    y = min(max(21, y), before.height - 21)
    focus = (x - 21, y - 21, x + 21, y + 21)
    weight = np.clip((distance - 7) / 8, 0, 1)[..., None]
    trial = before.copy()
    patched = np.rint(b[inside] * (1 - weight) + a[inside] * weight).astype(np.uint8)
    trial.paste(Image.fromarray(patched), region[:2])
    assert trial.crop(region).size == (w, h)
    images = (before, after, trial)
    output = Image.new("RGB", (410, 152), "#17191d")
    font = ImageFont.load_default(size=14)
    draw = ImageDraw.Draw(output)
    draw.text((2, 2), f"{number}  {side} edge   3x", fill="white", font=font)
    for position, source in enumerate(images):
        left, top = position * 138, 24
        output.paste(source.crop(focus).resize((126, 126), Image.Resampling.NEAREST), (left, top))
        if side == "bottom":
            yy = top + (pad + h - focus[1]) * 3
            draw.line((left, yy, left + 4, yy), fill="#ff745f")
            draw.line((left + 121, yy, left + 125, yy), fill="#ff745f")
        else:
            xx = left + ((pad if side == "left" else pad + w) - focus[0]) * 3
            draw.line((xx, top, xx, top + 4), fill="#ff745f")
            draw.line((xx, top + 121, xx, top + 125), fill="#ff745f")
    return output


def edge_sheet(panels):
    output = Image.new("RGB", (840, 487), "#17191d")
    draw = ImageDraw.Draw(output)
    font = ImageFont.load_default(size=14)
    for column in range(2):
        x = column * 424
        for i, title in enumerate(("HD master off", "Direct paste", "8px restore trial")):
            draw.text((x + i * 138 + 2, 4), title, fill="white", font=font)
    for i, panel in enumerate(panels):
        output.paste(panel, (i % 2 * 424, i // 2 * 155 + 20))
    output.save(HERE / "六组接缝放大.png", optimize=True)


def review(archive, manifest, row, write):
    job = row["工单ID"]
    record = manifest[job]
    patch = checked_png(row["原生补块PNG"], row["原生补块PNG_SHA256"])
    base = checked_png(row["原生底图PNG"], row["原生底图PNG_SHA256"])
    master = checked_png(row["母版PNG"], row["母版PNG_SHA256"])
    assert rgba_sha(base) == row["原生底图RGBA_SHA256"]
    src_box = box(row, "原生")
    l, t, r, b = rect = box(row, "母版")
    assert record["使用的原文件"] == "背景补块/" + row["原生补块PNG"], job
    assert record["返图路径"] == "背景补块/" + row["返图文件名"], job
    assert record["母版半开框LTRB"] == ",".join(map(str, rect)), (job, record)
    data = archive.read(record["返图路径"])
    digest = sha256(data).hexdigest()
    assert digest == record["返图SHA256"], job
    with Image.open(BytesIO(data)) as image:
        assert image.format == "PNG" and image.mode == "RGBA" and image.n_frames == 1, job
        returned = image.copy()
    alpha = returned.getchannel("A").getextrema()
    assert alpha == patch.getchannel("A").getextrema() == (255, 255), (job, alpha)
    assert record["原图尺寸"] == size_text(patch.size) and record["最终尺寸"] == size_text(returned.size), job
    w, h = returned.size
    assert returned.size == (r - l, b - t) == (int(row["建议宽"]), int(row["建议高"])), job
    assert base.size == (800, 600) and master.size == (1920, 1440), job
    native = base.copy()
    native.paste(patch, src_box[:2])
    assert rgba_sha(native) == row["原生目标RGBA_SHA256"], job
    composed = master.copy()
    composed.paste(returned, (l, t))
    assert composed.crop(rect).tobytes() == returned.tobytes(), job
    for outside in ((0, 0, 1920, t), (0, b, 1920, 1440), (0, t, l, b), (r, t, 1920, b)):
        assert composed.crop(outside).tobytes() == master.crop(outside).tobytes(), job

    pad = CONTEXT
    roi = (l - pad, t - pad, r + pad, b + pad)
    native_roi = projection(native, roi)
    master_roi = master.crop(roi)
    applied_roi = composed.crop(roi)
    steady, changed = static_mask(base, native, roi)
    m, a, o = (rgb(image) for image in (master_roi, applied_roi, native_roi))
    inner = (slice(pad, pad + h), slice(pad, pad + w))
    static_count = int(steady[inner].sum())
    changed_count = int(changed[inner].sum())
    distance = distance_in_rect(returned.size)
    changed_distance = int(distance[changed[inner]].min())
    static_distance = int(distance[~steady[inner]].min())
    assert (changed_distance >= 60 and static_distance >= 32), job
    near = distance < 16
    base_projection = rgb(projection(base, rect))
    original_ring_error = int(np.max(np.abs(base_projection - o[inner])[near]))
    static_error = filtered_stats(np.abs(a[inner] - m[inner]).mean(axis=2), steady[inner])
    ad_error = filtered_stats(np.abs(a[inner] - o[inner]).mean(axis=2), changed[inner])
    edges = edge_stats(a, m, steady, w, h)
    worst_side = max(edges, key=lambda side: edges[side][2] if edges[side][0] else -1)
    dx, dy, peak, zero = best_translation(o[inner], a[inner], changed[inner])
    match, best, error = interpolation(patch, returned)
    label = row["返图文件名"] + f"   {w}x{h} @ ({l},{t})   clean HD outside box"
    panel = None
    if write:
        sheet(HERE / "局部对照" / (Path(row["返图文件名"]).stem + ".jpg"), label, native_roi, master_roi, applied_roi)
        if row["作业编号"] in FOCUS:
            panel = edge_panel(row["作业编号"], master_roi, applied_roi, distance)
    result = {
        "作业编号": row["作业编号"], "工单ID": job, "返图": record["返图路径"],
        "母版工单ID": row["母版工单ID"], "建议半开框": record["母版半开框LTRB"],
        "实读尺寸": size_text(returned.size), "模式": "RGBA", "alpha范围": "255,255",
        "返图SHA256": digest, "测试合成RGBA_SHA256": rgba_sha(composed),
        "框外逐字节一致": "是", "保守静态像素": static_count, "明显原版变化像素": changed_count,
        "明显原版变化离框边最少像素": changed_distance, "非保守静态区离框边最少像素": static_distance,
        "外16像素原版目标与底图单通道最大差": original_ring_error,
        "静态处对母版RGB平均差": static_error[0], "静态处对母版RGB差P95": static_error[1],
        "广告内对原图基准RGB平均差": ad_error[0], "广告内对原图基准RGB差P95": ad_error[1],
        "最差静态边": worst_side, "最差静态边RGB差P95": edges[worst_side][2],
        "广告高频配准偏移X": dx, "广告高频配准偏移Y": dy, "最大相关": peak, "零偏移相关": zero,
        "与常见Pillow插值完全相同": match, "最接近常见Pillow插值": best, "该插值RGB平均差": error,
    }
    for side, (count, mae, p95, seam_p95, unusual) in edges.items():
        result.update({
            f"{side}边静态比较点": count, f"{side}边静态RGB平均差": mae, f"{side}边静态RGB差P95": p95,
            f"{side}边新增跨缝跳变P95": seam_p95, f"{side}边新增跳变大于10点数": unusual,
        })
    return result, panel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="生成局部对照 JPG 与 TSV")
    args = parser.parse_args()
    package_table = PACKAGE / "背景补块工单.tsv"
    assert file_sha(package_table) == TABLE_DIGEST
    assert file_sha(RETURN) == RETURN_DIGEST
    with package_table.open(encoding="utf-8-sig", newline="") as stream:
        work = list(csv.DictReader(stream, delimiter="\t"))
    if args.write:
        (HERE / "局部对照").mkdir(exist_ok=True)
    with ZipFile(RETURN) as archive:
        text = archive.read("返图清单.tsv").decode("utf-8-sig")
        records = [row for row in csv.DictReader(StringIO(text), delimiter="\t") if row["工单ID"].startswith("BG-MODULE-")]
        manifest = {row["工单ID"]: row for row in records}
        member_paths = [info.filename for info in archive.infolist()
                        if info.filename.startswith("背景补块/") and not info.is_dir()]
        assert len(member_paths) == len(records) == len(manifest) == len(work) == 42
        assert set(member_paths) == {row["返图路径"] for row in records}
        assert set(manifest) == {row["工单ID"] for row in work}
        results, panels = zip(*(review(archive, manifest, row, args.write) for row in work))
    out = StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=results[0].keys(), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
    data = out.getvalue().encode("utf-8-sig")
    if args.write:
        (HERE / "背景补块返图指标.tsv").write_bytes(data)
        edge_sheet([panel for panel in panels if panel is not None])
    else:
        assert (HERE / "背景补块返图指标.tsv").read_bytes() == data
    print("42 原生和高清半开框、RGBA、实物指纹、直贴结果及框外字节一致通过")
    print("指标 TSV SHA-256", sha256(data).hexdigest())


if __name__ == "__main__":
    main()
