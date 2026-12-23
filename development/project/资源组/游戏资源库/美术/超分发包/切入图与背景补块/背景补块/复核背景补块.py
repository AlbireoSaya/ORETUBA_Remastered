"""离线验证背景补块发包和可选的高清返图目录。"""

import argparse
from collections import defaultdict
import csv
from fractions import Fraction
from functools import cache
from hashlib import file_digest, sha256
from math import ceil, floor
from pathlib import Path

from PIL import Image


HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


@cache
def read_png(relative, expected):
    path = HERE / relative
    with path.open("rb") as stream:
        require(file_digest(stream, "sha256").hexdigest() == expected, f"PNG 指纹不同 {relative}")
    with Image.open(path) as image:
        require(image.format == "PNG", f"格式并非 PNG {relative}")
        return image.mode, image.convert("RGBA")


def rect(row, prefix):
    return tuple(int(row[prefix + edge]) for edge in ("左", "上", "右", "下"))


def dimensions(box):
    left, top, right, bottom = box
    return right - left, bottom - top


def inside(box, size):
    left, top, right, bottom = box
    width, height = size
    return 0 <= left < right <= width and 0 <= top < bottom <= height


def rgba_digest(image):
    return sha256(image.tobytes()).hexdigest()


def verify_returns(directory, job, filename, expected_size):
    with Image.open(directory / filename) as image:
        require(image.format == "PNG" and image.mode == "RGBA", f"{job} 返图须为 RGBA PNG")
        require(image.size == expected_size, f"{job} 返图尺寸错误，得到 {image.size}，应为 {expected_size}")
        image.load()


def verify(returns):
    with (HERE / "背景补块工单.tsv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    require(len(rows) == len({row["工单ID"] for row in rows}) == 42, "工单应为 42 条且 ID 唯一")
    files = defaultdict(set)
    states = defaultdict(list)
    base_of = {}
    for row in rows:
        job = row["工单ID"]
        require(row["生产版本"] == "OT／PC", f"{job} 版本错误")
        patch_mode, patch = read_png(row["原生补块PNG"], row["原生补块PNG_SHA256"])
        _, base = read_png(row["原生底图PNG"], row["原生底图PNG_SHA256"])
        _, master = read_png(row["母版PNG"], row["母版PNG_SHA256"])
        for group in ("原生补块PNG", "原生底图PNG", "母版PNG"):
            files[group].add(row[group])
        base_id = row["母版工单ID"]
        pairing = (row["原生底图PNG"], row["母版PNG"])
        require(base_of.setdefault(base_id, pairing) == pairing, f"{job} 同一母版工单绑定了多个底图")
        states[base_id].append(int(row["广告状态"]))
        require(base.size == (800, 600) and master.size == (1920, 1440), f"{job} 底图或母版尺寸不符")
        require(rgba_digest(base) == row["原生底图RGBA_SHA256"], f"{job} 原生底图像素指纹不符")
        source_box = rect(row, "原生")
        require(inside(source_box, base.size) and patch_mode == "RGBA", f"{job} 原生补块矩形或模式错误")
        source_size = (int(row["原生宽"]), int(row["原生高"]))
        require(patch.size == dimensions(source_box) == source_size, f"{job} 原生补块尺寸错误")
        rebuilt = base.copy()
        rebuilt.paste(patch, source_box[:2])
        require(rgba_digest(rebuilt) == row["原生目标RGBA_SHA256"], f"{job} 原生整帧复算不同")

        scale = Fraction(master.width, base.width)
        require(scale == Fraction(master.height, base.height), f"{job} 底图两轴倍率不同")
        left, top, right, bottom = (coordinate * scale for coordinate in source_box)
        expected_box = (floor(left), floor(top), ceil(right), ceil(bottom))
        master_box = rect(row, "母版")
        require(inside(master_box, master.size) and master_box == expected_box, f"{job} 高清贴回框错误")
        expected_size = (int(row["建议宽"]), int(row["建议高"]))
        require(dimensions(master_box) == expected_size, f"{job} 建议宽高与贴回框不符")
        if returns is not None:
            verify_returns(returns, job, row["返图文件名"], expected_size)
    require(len(states) == 6 and all(sorted(v) == list(range(1, 8)) for v in states.values()),
            "每张母版应有完整的 1–7 状态")
    require({key: len(value) for key, value in files.items()} == {"原生补块PNG": 42, "原生底图PNG": 6, "母版PNG": 6},
            "实物应包括 42 张补块、6 张原生底图和 6 张母版")
    print("通过 54 张 PNG、42 项母版矩形及 42 项原生 RGBA 整帧指纹。")
    if returns is not None:
        print("42 张高清返图的 PNG 格式、RGBA 模式与尺寸均通过。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--returns", type=Path, help="按工单表的返图文件名检查该目录")
    verify(parser.parse_args().returns)


if __name__ == "__main__":
    main()
