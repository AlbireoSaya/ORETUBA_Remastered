"""复算冻结广告补块在 1022 现行母版上的几何，并验证 PC、PSV 原生重建。"""

import argparse
import csv
from fractions import Fraction
from functools import cache
from hashlib import file_digest, sha256
import io
import json
from math import ceil, floor
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

from PIL import Image


HERE = Path(__file__).resolve().parent
ART = HERE.parent
RESOURCES = ART.parent.parent
ROOT = RESOURCES.parents[2]
PLAN = RESOURCES / "美术统一/1080p超分试制_20261125"
UPSCALE = RESOURCES / "美术统一/1080p批量超分/等比超分"
GALLERY = ROOT / "工具/五源素材索引/图片总目录"
OUTPUT = HERE / "背景补块尺寸.tsv"
FIELDS = (
    "作业编号", "工单ID", "系列", "时段", "广告状态", "生产来源", "原版目标键",
    "母版左上XY", "建议补块宽×高", "母版外包半开框LTRB", "输出规格",
    "原补块宽×高", "原图半开框LTRB", "原补块PNG_项目相对路径", "原补块PNG_SHA256",
    "原图画布宽×高", "底图原件键", "底图原PNG_项目相对路径", "底图原RGBA_SHA256",
    "母版工单ID", "母版宽×高", "母版缩放", "母版PNG_美术库相对路径", "母版PNG_SHA256",
    "旧裁后舞台框LTRB_参考", "旧裁后舞台宽×高_参考", "本轮贴图状态", "已有候选数", "历史记录数",
    "PSV备用状态", "PSV底图原件键", "PSV底图原PNG_项目相对路径", "PSV目标原件键",
    "PSV原图画布宽×高", "PSV补块宽×高", "PSV原图半开框LTRB", "PSV补块原PNG_项目相对路径",
)


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()]


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def gallery_path(url):
    if url.startswith("file:"):
        return Path(url2pathname(urlsplit(url).path))
    return GALLERY / url


def relative_to_project(path):
    return path.relative_to(ROOT).as_posix()


@cache
def png_info(path):
    with Image.open(path) as image:
        assert image.format == "PNG", path
        return image.size, image.mode, image.convert("RGBA").tobytes()


def native_base(record):
    path = gallery_path(record["url"])
    assert digest(path) == record["sha256"], path
    _, _, rgba = png_info(path)
    assert sha256(rgba).hexdigest() == record["rgba_sha256"], path
    return path


def dimensions(rect):
    left, top, right, bottom = rect
    return right - left, bottom - top


def xy(values):
    return ",".join(map(str, values))


def size(values):
    return "×".join(map(str, values))


def enclosing(rect, scale, origin=(0, 0)):
    x0, y0 = origin
    left, top, right, bottom = rect
    return (
        floor((left - x0) * scale), floor((top - y0) * scale),
        ceil((right - x0) * scale), ceil((bottom - y0) * scale),
    )


def verify_native(base, patch, rect, canvas, expected_rgba):
    """在内存中按扫描线复算直通 RGBA，读取实物而不写图片。"""
    base_size, _, base_rgba = png_info(base)
    patch_size, mode, patch_rgba = png_info(patch)
    width, height = canvas
    left, top, right, bottom = rect
    assert base_size == tuple(canvas) and mode == "RGBA", (base, patch)
    assert patch_size == dimensions(rect), patch
    assert 0 <= left < right <= width and 0 <= top < bottom <= height, rect
    assert set(patch_rgba[3::4]) == {255}, patch
    scanline = patch_size[0] * 4
    recomposed = bytearray(base_rgba)
    for row in range(patch_size[1]):
        source = row * scanline
        dest = ((top + row) * width + left) * 4
        recomposed[dest:dest + scanline] = patch_rgba[source:source + scanline]
    assert sha256(recomposed).hexdigest() == expected_rgba, patch


def build():
    component_rows = read_rows(PLAN / "组件排单.jsonl")
    jobs = [row for row in component_rows if row["art_roles"] == ["background"]]
    masters = {row["job_id"]: row for row in read_rows(PLAN / "原画排单.jsonl")}
    art_jobs = {row["job_id"]: row for row in read_rows(ART / "工单索引.jsonl")}
    art = {row["path"]: row for row in read_rows(ART / "索引.jsonl")}
    old = {row["job_id"]: row for row in read_rows(UPSCALE / "裁剪/广告补块坐标.jsonl")}
    numbers = {row["job_id"]: row["number"] for row in read_rows(UPSCALE / "背景/sources.jsonl")}
    alternatives = read_rows(PLAN / "背景PSV原生另档.jsonl")
    psv = {(row["family"], row["display_time"]): row for row in alternatives}
    manifest = json.loads((GALLERY / "背景差分/manifest.json").read_text(encoding="utf-8"))
    original_bases = manifest["offline_native_base_pngs"]
    assert len(jobs) == len(old) == 42 and len(alternatives) == len(psv) == 6
    assert set(old) == {row["job_id"] for row in jobs}

    selected_sources = {
        (identity["asset_key"], identity.get("rgba_sha256"))
        for row in art.values() if row["status"] == "selected" and row["processing_stage"] == "upscale_master"
        for identity in row["source_identities"] if identity["relation"] in {"selected_source", "exact"}
    }
    output = []
    times = {"day": "白天", "dusk": "黄昏", "night": "夜间"}
    for job in sorted(jobs, key=lambda row: (row["base"]["name"], row["state"])):
        job_id = job["job_id"]
        base_id = job["depends_on_master_job"]
        base, target = job["base"], job["target"]
        assert job["platform"] == "PC" and base["source"] == target["source"] == "OT", job_id
        assert job["geometry"]["native_origin_shift"] == [0, 0], job_id
        frozen_source = masters[base_id]["source"]
        for field in ("source", "key", "native_canvas", "rgba_sha256"):
            assert frozen_source[field] == base[field], (job_id, field)
        pc_record = original_bases[masters[base_id]["background_original_recipe"]]
        assert pc_record["rgba_sha256"] == base["rgba_sha256"], job_id
        base_png = native_base(pc_record)
        assert base["native_canvas"] == target["native_canvas"] == job["geometry"]["native_target_canvas"], job_id
        pc_patch = gallery_path(job["source_patch"]["relative_path"])
        assert digest(pc_patch) == job["source_patch"]["sha256"], job_id
        rect = job["geometry"]["native_rect"]
        verify_native(base_png, pc_patch, rect, base["native_canvas"], target["rgba_sha256"])

        master_path, = art_jobs[base_id]["selected_paths"]
        master = art[master_path]
        assert master["asset_key"] == base["key"] and master["job_id"] == base_id, job_id
        assert master["status"] == "selected" and master["representation"] == "proportional_master", job_id
        assert "/2026-11-27-1022/" in master_path, master_path
        selected, = (row for row in master["source_identities"] if row["relation"] == "selected_source")
        assert selected["asset_key"] == base["key"] and selected["rgba_sha256"] == base["rgba_sha256"], job_id
        assert selected["source"] == base["source"] and selected["native_canvas"] == base["native_canvas"], job_id
        data = ART / master_path
        assert digest(data) == master["sha256"], data
        (width, height), _, _ = png_info(data)
        assert (width, height) == (master["width"], master["height"]) == (1920, 1440), data
        native_w, native_h = base["native_canvas"]
        scale = Fraction(width, native_w)
        assert scale == Fraction(height, native_h) == Fraction(12, 5), data
        master_rect = enclosing(rect, scale)
        left, top, right, bottom = master_rect
        assert 0 <= left < right <= width and 0 <= top < bottom <= height, job_id

        old_row = old[job_id]
        assert old_row["base_job_id"] == base_id and old_row["source_box"] == rect, job_id
        stage_rect = tuple(old_row["stage_box_enclosing"])
        crop = master["geometry"]["crop_plan"]
        assert crop["source_key"] == base["key"] and crop["source_rgba_sha256"] == base["rgba_sha256"], job_id
        assert Fraction(str(crop["source_to_stage_scale"])) == scale, job_id
        assert crop["source_box"] == [0, 150, 800, 600] and crop["stage_box"] == [0, 0, 1920, 1080], job_id
        assert stage_rect == enclosing(rect, scale, origin=(0, 150)), job_id

        family = base["name"][:4]
        time = job["display_time"]
        alternative = psv[family, time]
        psv_base = alternative["base"]
        assert alternative["scope"] == "archive_native_platform_alternative_no_default_generation", job_id
        assert psv_base["source"] == "OTV" and psv_base["size"] == [960, 544], job_id
        assert not any(key == psv_base["key"] or rgba == psv_base["rgba_sha256"] for key, rgba in selected_sources), job_id
        psv_record = original_bases[alternative["group_id"] + "-0"]
        assert psv_record["rgba_sha256"] == psv_base["rgba_sha256"], job_id
        psv_base_png = native_base(psv_record)
        psv_state, = (r for r in alternative["states"] if r["state"] == job["state"])
        psv_patch = psv_state["native_patch"]
        psv_ref = psv_state["native_ref"]
        assert psv_ref["source"] == "OTV" and psv_patch["source_canvas"] == psv_base["size"] == psv_ref["size"], job_id
        psv_patch_png = gallery_path(psv_patch["url"])
        assert psv_patch["shift"] == [0, 0] and digest(psv_patch_png) == psv_patch["sha256"], job_id
        verify_native(psv_base_png, psv_patch_png, psv_patch["rect"], psv_base["size"], psv_ref["rgba_sha256"])

        work = art_jobs[job_id]
        assert work["depends_on_master_job"] == base_id and work["asset_key"] == target["key"], job_id
        assert not work["selected_paths"], job_id
        output.append((
            numbers[job_id], job_id, family.upper(), times[time], job["state"], "OT／PC", target["key"],
            xy(master_rect[:2]), size(dimensions(master_rect)), xy(master_rect), "RGBA PNG／矩形直接替换",
            size(dimensions(rect)), xy(rect), relative_to_project(pc_patch), job["source_patch"]["sha256"],
            size(base["native_canvas"]), base["key"], relative_to_project(base_png), base["rgba_sha256"],
            base_id, size((width, height)), str(scale), master_path, master["sha256"],
            xy(stage_rect), size(dimensions(stage_rect)), "2026-11-27-1022 母版待制／待试拼",
            len(work["candidate_paths"]), len(work["historical_paths"]),
            "原生另档／无同源现行高清母版", psv_base["key"], relative_to_project(psv_base_png), psv_ref["key"],
            size(psv_base["size"]), size(dimensions(psv_patch["rect"])), xy(psv_patch["rect"]),
            relative_to_project(psv_patch_png),
        ))
    assert len({row[19] for row in output}) == 6
    assert len({row[0] for row in output}) == len({row[6] for row in output}) == 42
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="新建背景补块尺寸.tsv")
    args = parser.parse_args()
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter="\t", lineterminator="\n")
    writer.writerow(FIELDS)
    writer.writerows(build())
    expected = output.getvalue().encode("utf-8-sig")
    if args.write:
        with OUTPUT.open("xb") as stream:
            stream.write(expected)
    assert OUTPUT.read_bytes() == expected, OUTPUT
    print("PASS: 42 PC + 42 PSV 原生整帧 RGBA、6 张现行母版、42 个半开框及 TSV 回读")
    print("TSV SHA-256:", sha256(expected).hexdigest())


if __name__ == "__main__":
    main()
