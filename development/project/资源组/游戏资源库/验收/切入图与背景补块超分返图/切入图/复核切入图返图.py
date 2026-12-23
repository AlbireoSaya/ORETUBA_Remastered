"""Read-only per-order audit of cut-in returns, with optional audit metadata output."""

import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
from hashlib import sha256, file_digest
from io import BytesIO, StringIO
import json
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageFilter, __version__ as pillow_version

CV_PATH = Path("X:/E盘暂存/codex借用/临时/five-source-used-assets-20261122/hd-registration-libs")
if CV_PATH.is_dir():
    sys.path.insert(0, str(CV_PATH))
import cv2


HERE = Path(__file__).resolve().parent
LIBRARY = HERE.parents[2]
ZIP = LIBRARY.parent / "切入图与背景补块_超分返图.zip"
PACKET = LIBRARY / "美术/超分发包/切入图与背景补块/切入图"
INDEX = PACKET / "切入图工单索引.tsv"
ZIP_SHA = "e6fa3020c02344c8761a91c6265d05a25e120bd91a6b3fbc80bf270fac3affaf"
INDEX_SHA = "c5e9dd90afef9c58f16df6810922819b8299c2b4943d1b61f33a9a5fe9b3b3cd"
REFERENCE_SHA = "b7321f085b5bba220735e99382cb11f4479053de1120663deeb2e668f4070989"
FILTERS = ("LANCZOS", "BICUBIC", "BILINEAR", "NEAREST", "HAMMING", "BOX")
CV_FILTERS = ("INTER_LANCZOS4", "INTER_CUBIC", "INTER_LINEAR", "INTER_NEAREST", "INTER_AREA")
HEADER = (
    "工单 来源 原名 原件键 原图尺寸 交付规格 实读返图尺寸 等比倍率 IHDR位深 IHDR颜色类型 完整Alpha滤波命中 "
    "原Alpha范围 返Alpha范围 原A正值框 返A正值框 A正值边界偏差像素 原A128框 返A128框 A128边界偏差像素 "
    "原大洞数 返大洞数 返相对基准大洞增减 返相对基准Alpha误差峰值 RGBA直接插值命中 可见RGBA直接插值命中 "
    "可见RGB对Lanczos差值MAE 原尺度低通可见RGB差值MAE 原尺寸最佳平移dxdy 平移前低通MAE "
    "可见灰度高频对Lanczos比率 返透明区非零RGB像素数 尺寸Alpha结论 原图相对路径 返图ZIP成员路径 PNG_SHA256"
).split()


def sha(data):
    return sha256(data).hexdigest()


def j(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def table(data):
    return list(csv.DictReader(StringIO(data.decode("utf-8-sig")), delimiter="\t"))


def tsv(records):
    stream = StringIO(newline="")
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
    writer.writerow(HEADER)
    writer.writerows(records)
    return stream.getvalue().encode("utf-8-sig")


def size_string(size):
    return "×".join(str(p) for p in size)


def alpha_bounds(alpha, threshold):
    return Image.fromarray(np.uint8(alpha >= threshold) * 255).getbbox()


def edge_delta(original, output, scale):
    if original is None or output is None:
        return []
    return [round(out - old * float(scale), 4) for old, out in zip(original, output)]


def holes(alpha, area_floor):
    # Four-connected internal, mostly transparent components. Border areas belong to the exterior.
    n, _, stats, _ = cv2.connectedComponentsWithStats(np.uint8(alpha < 128), connectivity=4)
    w, h = alpha.shape[1], alpha.shape[0]
    regions = []
    for x, y, rw, rh, area in stats[1:n]:
        if x > 0 and y > 0 and x + rw < w and y + rh < h and area >= area_floor:
            regions.append(int(area))
    return sorted(regions, reverse=True)


def weighted_rgb(a, b, weight):
    area = float(weight.sum(dtype=np.float64))
    if not area:
        return 0.0
    return float((np.abs(a - b) * weight[:, :, None]).sum(dtype=np.float64) / (3 * area))


def low_frequency_pair(original, output):
    scale = original.size
    # BOX creates source-pixel measurements, then Gaussian suppresses subpixel residuals.
    left = np.asarray(original, dtype=np.float32)
    right = np.asarray(output.resize(scale, Image.Resampling.BOX), dtype=np.float32)
    l_rgb = cv2.GaussianBlur(left[:, :, :3] * (left[:, :, 3:4] / 255.0), (0, 0), 1.1)
    r_rgb = cv2.GaussianBlur(right[:, :, :3] * (right[:, :, 3:4] / 255.0), (0, 0), 1.1)
    # Uniform comparison region holds the original support fixed for all tested translations.
    alpha = (left[:, :, 3] >= 128).astype(np.uint8)
    core = cv2.erode(alpha, np.ones((5, 5), np.uint8))[2:-2, 2:-2]
    weight = core if core.any() else left[2:-2, 2:-2, 3]
    height, width = l_rgb.shape[:2]
    prev = l_rgb[2:-2, 2:-2]
    candidates = []
    for y in range(-2, 3):
        for x in range(-2, 3):
            tail = r_rgb[2 + y:height - 2 + y, 2 + x:width - 2 + x]
            candidates.append((weighted_rgb(prev, tail, weight), abs(x) + abs(y), x, y))
    best, _, dx, dy = min(candidates)
    zero = candidates[12][0]
    return best, [dx, dy], zero


def compare_planes(original, output):
    original_data = np.asarray(original)
    result = np.asarray(output)
    src_alpha = original_data[:, :, 3]
    dst_alpha = result[:, :, 3]
    mask = dst_alpha > 0
    channels, rgba, visible = [], [], []
    alpha_diffs = []
    first_valid_alpha = None
    lanczos = np.asarray(original.resize(output.size, Image.Resampling.LANCZOS))
    closest = None

    def compare(name, candidate, plane):
        nonlocal first_valid_alpha, closest
        alpha_error = np.abs(plane.astype(np.int16) - dst_alpha)
        mae = float(alpha_error.mean())
        alpha_diffs.append((mae, int(alpha_error.max()), name))
        if closest is None or mae < closest[0]:
            closest = mae, plane
        if not mae:
            channels.append(name)
            if first_valid_alpha is None:
                first_valid_alpha = plane
        if np.array_equal(candidate, result):
            rgba.append(name)
        if np.array_equal(candidate[mask], result[mask]) and np.array_equal(candidate[:, :, 3], dst_alpha):
            visible.append(name)

    alpha_image = original.getchannel("A")
    for name in FILTERS:
        kernel = getattr(Image.Resampling, name)
        full = lanczos if name == "LANCZOS" else np.asarray(original.resize(output.size, kernel))
        compare("Pillow " + name, full, np.asarray(alpha_image.resize(output.size, kernel)))
    for name in CV_FILTERS:
        flags = getattr(cv2, name)
        full = cv2.resize(original_data, output.size, interpolation=flags)
        compare("OpenCV " + name, full, cv2.resize(src_alpha, output.size, interpolation=flags))

    weight = np.minimum(dst_alpha, lanczos[:, :, 3]).astype(np.float32) / 255
    color_mae = weighted_rgb(result[:, :, :3].astype(np.float32), lanczos[:, :, :3].astype(np.float32), weight)
    # Opaque core excludes transparency and its interpolation edge from the structure comparison.
    strong = cv2.erode(np.uint8(weight >= 0.98), np.ones((3, 3), np.uint8)) > 0
    high_freq = []
    for array in (result, lanczos):
        gray = cv2.cvtColor(np.ascontiguousarray(array[:, :, :3]), cv2.COLOR_RGB2GRAY).astype(np.float32)
        spectrum = cv2.Laplacian(gray, cv2.CV_32F)
        high_freq.append(float(np.abs(spectrum[strong]).mean()) if strong.any() else 0)
    ratio = high_freq[0] / high_freq[1] if high_freq[1] else None
    hidden = int(np.count_nonzero(np.any(result[:, :, :3] != 0, axis=2) & ~mask))
    best_alpha = first_valid_alpha if first_valid_alpha is not None else closest[1]
    return channels, rgba, visible, best_alpha, min(alpha_diffs)[1], color_mae, ratio, hidden


def audit():
    with ZIP.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != ZIP_SHA:
            raise ValueError("Wrong return ZIP revision")
    index = INDEX.read_bytes()
    if sha(index) != INDEX_SHA:
        raise ValueError("Wrong production index revision")
    source_rows = table(index)
    source_keys = {row["工单"] for row in source_rows}
    if len(source_rows) != 156 or len(source_keys) != 156:
        raise ValueError("Incomplete cut-in production index")
    with ZipFile(ZIP) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate ZIP filenames")
        manifest = [row for row in table(archive.read("返图清单.tsv")) if row["工单ID"].startswith("cutin-")]
        returned = {row["工单ID"]: row for row in manifest}
        cutin_files = {name for name in names if name.startswith("切入图/") and not name.endswith("/")}
        if len(manifest) != len(returned) or set(returned) != source_keys or len(cutin_files) != 156:
            raise ValueError("Unexpected cut-in work orders or file count")
        seen = set()
        results = []
        for job in source_rows:
            key = job["工单"]
            row = returned[key]
            source_path = job["PNG相对路径"]
            expected_source = "切入图/" + source_path
            member = f"切入图/{job['来源']}/{Path(source_path).name}"
            if row["使用的原文件"] != expected_source or row["返图路径"] != member or row["母版半开框LTRB"]:
                raise ValueError(f"Wrong original-to-return path binding: {key}")
            seen.add(member)
            data = archive.read(member)
            raw = (PACKET / source_path).read_bytes()
            if sha(data) != row["返图SHA256"] or sha(raw) != job["PNG_SHA256"]:
                raise ValueError(f"PNG file bytes differ from their indexes: {key}")
            if data[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
                raise ValueError(f"Not PNG: {key}")
            w, h, depth, kind = struct.unpack(">IIBB", data[16:26])
            with Image.open(BytesIO(raw)) as original, Image.open(BytesIO(data)) as output:
                if (output.format, output.mode, depth, kind, output.n_frames) != ("PNG", "RGBA", 8, 6, 1):
                    raise ValueError(f"Not straight RGBA8 PNG: {key}")
                size = original.size
                if (size != tuple(int(job[f]) for f in ("原宽", "原高"))
                        or (w, h) != tuple(int(job[f]) for f in ("建议交付宽", "建议交付高"))
                        or output.size != (w, h) or original.mode != "RGBA"
                        or sha(original.tobytes()) != job["原件RGBA_SHA256"]
                        or row["原图尺寸"] != size_string(size) or row["最终尺寸"] != size_string(output.size)
                        or w * size[1] != h * size[0]):
                    raise ValueError(f"False or mismatched canvas: {key}")
                scale = Fraction(w, size[0])
                ao, ar = np.asarray(original.getchannel("A")), np.asarray(output.getchannel("A"))
                alpha, rgba, visible, reference, peak, color_mae, high_freq, hidden = compare_planes(original, output)
                alpha1o, alpha1r = alpha_bounds(ao, 1), alpha_bounds(ar, 1)
                alpha128o, alpha128r = alpha_bounds(ao, 128), alpha_bounds(ar, 128)
                limit = int(np.ceil(9 * float(scale ** 2)))
                ohole, rhole, bhole = holes(ao, 9), holes(ar, limit), holes(reference, limit)
                best, shift, zero = low_frequency_pair(original, output)
                results.append((
                    key, job["来源"], job["原名"], job["原件键"], size_string(size), row["最终尺寸"],
                    size_string(output.size), str(scale), depth, kind, "、".join(alpha),
                    j([int(ao.min()), int(ao.max())]), j([int(ar.min()), int(ar.max())]),
                    j(alpha1o), j(alpha1r), j(edge_delta(alpha1o, alpha1r, scale)),
                    j(alpha128o), j(alpha128r), j(edge_delta(alpha128o, alpha128r, scale)),
                    len(ohole), len(rhole), len(rhole) - len(bhole), peak, "、".join(rgba), "、".join(visible),
                    round(color_mae, 5), round(best, 5), j(shift), round(zero, 5),
                    round(high_freq, 5) if high_freq is not None else "", hidden,
                    "全画布等比，Alpha吻合插值" if alpha else "Alpha需人工核查",
                    expected_source, member, sha(data),
                ))
        if seen != cutin_files:
            raise ValueError("Returned PNG list does not equal the on-disk ZIP members")
    return results


def pixel_signature(image):
    small = image.resize((64, 64), Image.Resampling.BOX).filter(ImageFilter.GaussianBlur(radius=0.8))
    data = np.array(small, dtype=np.float32)
    data[:, :, :3] *= data[:, :, 3:4] / 255
    return data


def hidden_edge_midpoint(image):
    data = np.asarray(image)
    peak = 0.0
    for side1, side2 in ((data[:, 1:], data[:, :-1]), (data[1:, :], data[:-1, :])):
        for hidden, visible in ((side1, side2), (side2, side1)):
            adjacent = (hidden[:, :, 3] == 0) & (visible[:, :, 3] > 0)
            rgba = visible[adjacent].astype(np.float32)
            # Difference of straight and premultiplied interpolation at the pair midpoint,
            # after a single alpha composite. This isolates only zero-Alpha RGB influence.
            delta = np.abs(hidden[adjacent, :3].astype(np.float32) - rgba[:, :3]) * (rgba[:, 3:4] / 1020)
            peak = max(peak, float(delta.max(initial=0)))
    return peak


def audit_content(results):
    refs = (PACKET / "跨版本原图索引.tsv").read_bytes()
    if sha(refs) != REFERENCE_SHA:
        raise ValueError("Wrong cross-version index revision")
    paths = {row["PNG相对路径"]: row["PNG_SHA256"] for row in table(INDEX.read_bytes()) + table(refs)}
    if len(paths) != 298:
        raise ValueError("Wrong count of cross-version comparison images")
    originals = defaultdict(dict)
    for path, expected in paths.items():
        data = (PACKET / path).read_bytes()
        if sha(data) != expected:
            raise ValueError(f"Wrong comparison image: {path}")
        with Image.open(BytesIO(data)) as image:
            originals[image.size][path] = pixel_signature(image)
    nearest_original = 0
    hidden_max = (0.0, "")
    with ZipFile(ZIP) as archive:
        for row in results:
            report = dict(zip(HEADER, row, strict=True))
            source = report["原图相对路径"].removeprefix("切入图/")
            size = tuple(map(int, report["原图尺寸"].split("×")))
            with Image.open(BytesIO(archive.read(report["返图ZIP成员路径"]))) as image:
                signature = pixel_signature(image)
                candidate = min(originals[size],
                                key=lambda p: float(np.abs(originals[size][p] - signature).mean()))
                nearest_original += candidate == source
                if report["返透明区非零RGB像素数"]:
                    hidden_max = max(hidden_max, (hidden_edge_midpoint(image), report["原名"]))
    print("Nearest use-matched original within same-canvas sources:", nearest_original, "/", len(results))
    print("Largest simulated hidden-RGB midpoint effect (8-bit channel value):", hidden_max)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the audit TSV")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    result = audit()
    destination = HERE / "切入图逐项核查.tsv"
    data = tsv(result)
    if args.write:
        destination.write_bytes(data)
    elif destination.read_bytes() != data:
        parser.error("Audit TSV differs")
    print(f"{len(result)} records SHA-256={sha(data)} (NumPy {np.__version__}, Pillow {pillow_version}, OpenCV {cv2.__version__})")
    print("Alpha matches", dict(Counter(row[10] for row in result)))
    print("RGBA / visible exact interpolation matches", sum(bool(row[23]) for row in result), sum(bool(row[24]) for row in result))
    print("Nonzero best shifts", [(row[0], row[27], row[28], row[26]) for row in result if row[27] != "[0,0]"])
    for metric in (25, 26):
        print(HEADER[metric], [(row[0], row[2], row[metric]) for row in sorted(result, key=lambda a: a[metric], reverse=True)[:8]])
    audit_content(result)


if __name__ == "__main__":
    main()
