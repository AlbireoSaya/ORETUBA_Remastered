"""从固定返图提取广告屏内容，按同组高清母版屏幕配准并生成透明贴图。"""

import argparse
import csv
from functools import cache
from hashlib import file_digest, sha256
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
ART = HERE.parent
RESOURCES = ART.parent.parent
PACKAGE = ART / "超分发包/切入图与背景补块/背景补块"
RETURN = RESOURCES / "切入图与背景补块_超分返图.zip"
RETURN_SHA = "e6fa3020c02344c8761a91c6265d05a25e120bd91a6b3fbc80bf270fac3affaf"
PACKAGE_SHA = "cb6fae87933d2c06aad32318a4fb3b6c0c731c25b1a5a2de42b34dbd963a52e6"
GEOMETRY = HERE / "屏内四角.tsv"
SUMMARY = HERE / "屏内贴图.tsv"
UNIT = ((0, 0), (1, 0), (1, 1), (0, 1))
SAMPLES = 8


def read_tsv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def hash_image(image):
    return sha256(image.tobytes()).hexdigest()


def homography(before, after):
    rows, values = [], []
    for (x, y), (u, v) in zip(before, after):
        rows.extend(((x, y, 1, 0, 0, 0, -u * x, -u * y),
                     (0, 0, 0, x, y, 1, -v * x, -v * y)))
        values.extend((u, v))
    return np.linalg.solve(rows, values)


def apply_transform(coeff, x, y):
    a, b, c, d, e, f, g, h = coeff
    scale = g * x + h * y + 1
    return (a * x + b * y + c) / scale, (d * x + e * y + f) / scale


def sample_coverage(size, coeff):
    width, height = size
    y, x = np.ogrid[:height, :width]
    hits = np.zeros((height, width), np.uint16)
    for sx in range(SAMPLES):
        for sy in range(SAMPLES):
            u, v = apply_transform(coeff, x + (sx + 0.5) / SAMPLES, y + (sy + 0.5) / SAMPLES)
            hits += (0 <= u) & (u <= 1) & (0 <= v) & (v <= 1)
    return ((hits * 255 + SAMPLES * SAMPLES // 2) // (SAMPLES * SAMPLES)).astype(np.uint8)


def vertices(text):
    return tuple(tuple(float(value) for value in pair.split(",")) for pair in text.split(";"))


@cache
def reference_alpha(size, points):
    return sample_coverage(size, homography(points, UNIT))


@cache
def mapping(size, source, destination, observed):
    to_unit = homography(destination, UNIT)
    to_source = homography(UNIT, source)
    alpha = reference_alpha(size, destination)
    within_screen = reference_alpha(size, observed)
    assert np.all(alpha <= within_screen)
    active = np.nonzero(alpha)
    y, x = active
    u, v = apply_transform(to_unit, x + 0.5, y + 0.5)
    # 靠近原屏边时沿屏内延取，双线性采样不读进边框。
    u = np.clip(u, 0.006, 0.994)
    v = np.clip(v, 0.008, 0.992)
    x, y = apply_transform(to_source, u, v)
    x -= 0.5
    y -= 0.5
    ix, iy = x.astype(int), y.astype(int)
    assert np.all(ix >= 0) and np.all(ix + 1 < size[0])
    assert np.all(iy >= 0) and np.all(iy + 1 < size[1])
    source_to_unit = homography(source, UNIT)
    for sx, sy in ((0.5, 0.5), (1.5, 0.5), (1.5, 1.5), (0.5, 1.5)):
        u, v = apply_transform(source_to_unit, ix + sx, iy + sy)
        assert np.all((0 <= u) & (u <= 1) & (0 <= v) & (v <= 1))
    weights_x, weights_y = (x - ix)[:, None], (y - iy)[:, None]
    return alpha, active, ix, iy, weights_x, weights_y, within_screen


def extract(image, geometry):
    source, destination, observed = (vertices(geometry[field]) for field in (
        "返图取样四角", "输出屏内四角", "母版实测屏缘四角"))
    alpha, active, x, y, wx, wy, observed_mask = mapping(image.size, source, destination, observed)
    src = np.asarray(image)[:, :, :3]
    top = src[y, x] * (1 - wx) + src[y, x + 1] * wx
    bottom = src[y + 1, x] * (1 - wx) + src[y + 1, x + 1] * wx
    pixels = np.zeros((image.height, image.width, 4), np.uint8)
    pixels[active[0], active[1], :3] = np.rint(top * (1 - wy) + bottom * wy).astype(np.uint8)
    pixels[:, :, 3] = alpha
    return Image.fromarray(pixels), observed_mask


@cache
def read_master(relative, expected):
    path = PACKAGE / relative
    assert digest(path) == expected, path
    with Image.open(path) as image:
        assert image.format == "PNG" and image.size == (1920, 1440), path
        return image.convert("RGBA")


def place(master, overlay, rect, screen):
    left, top, right, bottom = rect
    original = master.crop(rect)
    combined = Image.alpha_composite(original, overlay)
    a = np.asarray(overlay)
    transparent = a[:, :, 3] == 0
    assert not np.any(a[transparent])
    pixels, base = np.asarray(combined), np.asarray(original)
    assert np.array_equal(pixels[transparent], base[transparent])
    assert np.array_equal(pixels[screen == 0], base[screen == 0])
    scene = master.copy()
    scene.paste(combined, (left, top))
    for outer in ((0, 0, 1920, top), (0, bottom, 1920, 1440), (0, top, left, bottom), (right, top, 1920, bottom)):
        assert scene.crop(outer).tobytes() == master.crop(outer).tobytes()
    return scene


def comparison(path, label, photos):
    width, height = photos[0][1].size
    canvas = Image.new("RGB", ((width + 8) * len(photos) - 8, height + 48), "#17191d")
    text = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=16)
    text.text((3, 3), label, fill="#fff", font=font)
    for n, (heading, photo) in enumerate(photos):
        left = n * (width + 8)
        text.text((left + 4, 25), heading, fill="#fff", font=font)
        canvas.paste(photo.convert("RGB"), (left, 48))
    canvas.save(path, quality=91, subsampling=0, optimize=True)


def corner_view(path, label, before, after, geometry):
    views = vertices(geometry["输出屏内四角"])
    width, height = 24, 24
    step = 24 * 4 + 8
    result = Image.new("RGB", (step * 4, 254), "#17191d")
    draw = ImageDraw.Draw(result)
    font = ImageFont.load_default(size=14)
    draw.text((3, 3), label, fill="#fff", font=font)
    draw.text((3, 25), "Top = HD master, bottom = screen overlay (4x)", fill="#fff", font=font)
    for n, (x, y) in enumerate(views):
        left, top = round(x) - 11, round(y) - 11
        region = (left, top, left + width, top + height)
        for k, image in enumerate((before, after)):
            patch = image.crop(region).resize((width * 4, height * 4), Image.Resampling.NEAREST)
            result.paste(patch.convert("RGB"), (n * step + 4, 46 + k * 105))
    result.save(path, optimize=True)


def process(row, source_record, archive, config, write):
    job = row["工单ID"]
    geom = config[row["母版工单ID"]]
    assert geom["母版PNG_SHA256"] == row["母版PNG_SHA256"], job
    rect = tuple(int(row["母版" + key]) for key in "左上右下")
    l, t, r, b = rect
    assert row["返图文件名"] == Path(source_record["返图路径"]).name, job
    assert source_record["母版半开框LTRB"] == ",".join(map(str, rect)), job
    raw = archive.read(source_record["返图路径"])
    assert sha256(raw).hexdigest() == source_record["返图SHA256"], job
    with Image.open(BytesIO(raw)) as source:
        assert source.format == "PNG" and source.n_frames == 1 and source.mode == "RGBA", job
        assert source.size == (int(row["建议宽"]), int(row["建议高"])) == (r - l, b - t), job
        assert source.getchannel("A").getextrema() == (255, 255), job
        overlay, screen_mask = extract(source, geom)
    base = read_master(row["母版PNG"], row["母版PNG_SHA256"])
    combined = place(base, overlay, rect, screen_mask)
    screen_alpha = np.asarray(overlay.getchannel("A"))
    on, partial = (screen_alpha == 255), ((0 < screen_alpha) & (screen_alpha < 255))
    assert int(on.sum()) > 50000 and int(partial.sum()) > 200, job
    assert on.sum() / np.count_nonzero(screen_mask) > 0.93, job
    relative = "透明补块/" + row["返图文件名"]
    local = HERE / relative
    label = row["返图文件名"] + f"    {r-l}x{b-t}    at ({l},{t})"
    if write:
        overlay.save(local, compress_level=7)
        window = (l - 20, t - 20, r + 20, b + 20)
        comparison(HERE / "近景" / (local.stem + ".jpg"), label,
                   (("HD master off", base.crop(window)), ("Screen-only over HD master", combined.crop(window))))
        if row["广告状态"] == "5":
            factor = Image.Resampling.LANCZOS
            comparison(HERE / "整图示例" / (geom["组别"] + ".jpg"), label,
                       (("HD master off", base.resize((960, 720), factor)),
                        ("Screen-only over HD master", combined.resize((960, 720), factor))))
        if row["广告状态"] in {"2", "5"}:
            corner_view(HERE / "屏角放大" / (local.stem + ".png"), label, base.crop(rect), combined.crop(rect), geom)
    with Image.open(local) as readback:
        assert readback.format == "PNG" and readback.mode == "RGBA" and readback.size == overlay.size, local
        assert readback.tobytes() == overlay.tobytes(), local

    return {
        "作业编号": row["作业编号"], "工单ID": job,
        "组别": geom["组别"], "广告状态": row["广告状态"],
        "透明补块PNG": relative, "画布宽": r-l, "画布高": b-t,
        "母版原点X": l, "母版原点Y": t, "母版半开框": source_record["母版半开框LTRB"],
        "母版工单ID": row["母版工单ID"], "母版PNG_SHA256": row["母版PNG_SHA256"],
        "贴回方式": "source-over", "返图PNG_SHA256": source_record["返图SHA256"],
        "透明补块PNG_SHA256": digest(local), "透明补块RGBA_SHA256": hash_image(overlay),
        "全透明像素": int((screen_alpha == 0).sum()), "边缘部分透明像素": int(partial.sum()),
        "全不透明像素": int(on.sum()), "母版屏外逐字节一致": "是",
        "整图合成RGBA_SHA256": hash_image(combined),
    }


def verify_package():
    rows = read_tsv(SUMMARY)
    geometry = {row["母版工单ID"]: row for row in read_tsv(GEOMETRY)}
    assert len(rows) == len({row["工单ID"] for row in rows}) == 42
    assert len({row["透明补块PNG"] for row in rows}) == 42
    for row in rows:
        path = HERE / row["透明补块PNG"]
        points = vertices(geometry[row["母版工单ID"]]["输出屏内四角"])
        screen = (int(row["画布宽"]), int(row["画布高"]))
        l, t, r, b = map(int, row["母版半开框"].split(","))
        assert (l, t) == (int(row["母版原点X"]), int(row["母版原点Y"]))
        assert screen == (r - l, b - t) and row["贴回方式"] == "source-over"
        assert digest(path) == row["透明补块PNG_SHA256"], path
        with Image.open(path) as image:
            assert image.format == "PNG" and image.mode == "RGBA" and image.size == screen, path
            assert hash_image(image) == row["透明补块RGBA_SHA256"], path
            pixels = np.asarray(image)
            alpha = reference_alpha(screen, points)
            assert np.array_equal(pixels[:, :, 3], alpha) and not np.any(pixels[alpha == 0]), path
    print("离线包检查通过，42 张 RGBA、清单、透明区域和屏内遮罩一致")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="生成生产贴图与对照")
    mode.add_argument("--verify-package", action="store_true", help="只用解压包验证透明贴图")
    args = parser.parse_args()
    if args.verify_package:
        verify_package()
        return
    package_index = PACKAGE / "背景补块工单.tsv"
    assert digest(RETURN) == RETURN_SHA and digest(package_index) == PACKAGE_SHA
    work = read_tsv(package_index)
    config = {row["母版工单ID"]: row for row in read_tsv(GEOMETRY)}
    assert len(config) == 6 and len(work) == 42
    if args.write:
        for entry in ("透明补块", "近景", "整图示例", "屏角放大"):
            (HERE / entry).mkdir(exist_ok=True)
    with ZipFile(RETURN) as archive:
        members = list(csv.DictReader(StringIO(archive.read("返图清单.tsv").decode("utf-8-sig")), delimiter="\t"))
        returned = {row["工单ID"]: row for row in members if row["工单ID"].startswith("BG-MODULE-")}
        assert set(returned) == {row["工单ID"] for row in work}
        rows = [process(row, returned[row["工单ID"]], archive, config, args.write) for row in work]
    data = StringIO(newline="")
    writer = csv.DictWriter(data, fieldnames=rows[0].keys(), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    raw = data.getvalue().encode("utf-8-sig")
    if args.write:
        SUMMARY.write_bytes(raw)
    assert SUMMARY.read_bytes() == raw
    print("通过 42 项画布、屏内透明遮罩、外像素直通、读取指纹及清单回读")
    print("屏内贴图.tsv SHA-256", sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
