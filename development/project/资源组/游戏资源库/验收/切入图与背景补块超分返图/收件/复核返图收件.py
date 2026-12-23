"""从固定生产 ZIP 和返图 ZIP 复核本次结构收件。

使用 python -B -X utf8 复核返图收件.py 重放并校验回执。
使用 --write 首次冻结成果，仅允许新建。图片直接从 ZIP 读取。
"""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import file_digest, sha256
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import unicodedata
from zipfile import ZipFile

from PIL import Image


HERE = Path(__file__).resolve().parent
LIBRARY = next(path for path in HERE.parents if path.name == "游戏资源库")
RESOURCES = LIBRARY.parent
RETURN = RESOURCES / "切入图与背景补块_超分返图.zip"
BASELINE = LIBRARY / "美术/超分发包/切入图与背景补块_超分原图与尺寸指导.zip"
FROZEN = RESOURCES / "美术统一/1080p超分试制_20261125"
RETURN_SHA = "e6fa3020c02344c8761a91c6265d05a25e120bd91a6b3fbc80bf270fac3affaf"
BASELINE_SHA = "2b21c8bb63ae031069ac44c8a7527fe9897dac0acca7a6e7682129e4a267665a"
ORDER_SHA = "0f0e59d406ab2ed452ca62420e8817a3ac8739f05137da2f551232cbd65e5fde"
PATCH_SHA = "aa10d6a122e6c9f2cd32ba7c3a390764a29dc43a31b6959466b35af87adc4f52"
SUBMITTED = "返图清单.tsv"
RECEIPT = "收件清单-r01.tsv"
SUMMARY = "收件复核-r01.json"


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def digest(data):
    return sha256(data).hexdigest()


def pin(path, expected):
    with path.open("rb") as stream:
        actual = file_digest(stream, "sha256").hexdigest()
    require(actual == expected, f"{path.name} 指纹不一致：{actual}")
    return {"资源组相对路径": path.relative_to(RESOURCES).as_posix(),
            "字节数": path.stat().st_size, "SHA256": actual}


def read_table(archive, name):
    raw = archive.read(name)
    with io.StringIO(raw.decode("utf-8-sig"), newline="") as buffer:
        rows = list(csv.DictReader(buffer, delimiter="\t"))
    return raw, rows


def key_index(rows, key):
    result = {row[key]: row for row in rows}
    require(len(result) == len(rows), f"重复字段 {key}")
    return result


def read_orders(name, expected_sha, prefix):
    source = FROZEN / name
    pin(source, expected_sha)
    orders = [row for line in source.read_bytes().splitlines()
              if (row := json.loads(line))["job_id"].startswith(prefix)]
    return key_index(orders, "job_id")


def safe_name(name):
    path = PurePosixPath(name)
    if not name or path.as_posix() != name or path.is_absolute() or "\\" in name:
        return False
    for part in path.parts:
        stem = part.split(".", 1)[0].upper()
        if (part in (".", "..") or part != part.rstrip(" .")
                or stem in ("CON", "PRN", "AUX", "NUL", "CLOCK$", "CONIN$", "CONOUT$")
                or re.fullmatch(r"(COM|LPT)[0-9¹²³]", stem)
                or any(ord(char) < 32 or char in '<>:"|?*' for char in part)):
            return False
    return True


def validate_zip(archive):
    entries = archive.infolist()
    names = [info.filename for info in entries]
    require(len(entries) == 199 and len(set(names)) == 199, "ZIP 成员应为 199 个且名称唯一")
    require(len({unicodedata.normalize("NFC", name).casefold() for name in names}) == 199,
            "ZIP 文件名归一后冲突")
    for info in entries:
        require(safe_name(info.filename) and info.orig_filename == info.filename, info.filename)
        require(not info.is_dir() and not (info.flag_bits & 1), info.filename)
        require(stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG), info.filename)
        require(info.filename.isascii() or info.flag_bits & 0x800, info.filename)
    require(SUBMITTED in names and sum(name.endswith(".png") for name in names) == 198,
            "返图 ZIP 应包含 198 张 PNG 和一份清单")
    require(archive.testzip() is None, "ZIP 成员 CRC 不通过")
    return {info.filename: info for info in entries}


def image_facts(raw):
    with Image.open(io.BytesIO(raw)) as image:
        require(image.format == "PNG", "图像内容并非 PNG")
        image.verify()
    with Image.open(io.BytesIO(raw)) as image:
        image.load()
        mode, frames = image.mode, image.n_frames
        rgba = image.convert("RGBA")
    alpha = rgba.getchannel("A")
    alpha_min, alpha_max = alpha.getextrema()
    histogram = alpha.histogram()
    return {
        "size": rgba.size,
        "mode": mode,
        "frames": frames,
        "bit_depth": raw[24],
        "color_type": raw[25],
        "rgba_sha": digest(rgba.tobytes()),
        "alpha_range": (alpha_min, alpha_max),
        "zero_alpha": histogram[0],
        "alpha_box": alpha.getbbox(),
    }


def size_text(size):
    return f"{size[0]}×{size[1]}"


def coordinate_text(values):
    return ",".join(map(str, values)) if values else ""


def alpha_class(data):
    if data["zero_alpha"]:
        return "带全透明像素"
    return "全不透明" if data["alpha_range"] == (255, 255) else "仅含部分透明"


def production_specs(production):
    _, cut_rows = read_table(production, "切入图/切入图工单索引.tsv")
    _, patch_rows = read_table(production, "背景补块/背景补块工单.tsv")
    cut = key_index(cut_rows, "工单")
    patch = key_index(patch_rows, "工单ID")
    cut_orders = read_orders("原画排单.jsonl", ORDER_SHA, "cutin-")
    patch_orders = read_orders("组件排单.jsonl", PATCH_SHA, "BG-MODULE-")
    require(len(cut) == 156 and set(cut) == set(cut_orders), "冻结切入排单与生产索引不同")
    require(len(patch) == 42 and set(patch) == set(patch_orders), "冻结补块排单与生产索引不同")
    specs = {}
    for job, row in cut.items():
        frozen = cut_orders[job]["source"]
        require((row["来源"], row["原件键"], row["原件RGBA_SHA256"])
                == (frozen["source"], frozen["key"], frozen["rgba_sha256"]), job)
        form = "切入图/" + row["PNG相对路径"]
        specs[job] = {
            "category": "切入图", "source": row["来源"], "source_key": row["原件键"],
            "original": form, "original_sha": row["PNG_SHA256"], "original_rgba": row["原件RGBA_SHA256"],
            "native": (int(row["原宽"]), int(row["原高"])),
            "target": (int(row["建议交付宽"]), int(row["建议交付高"])),
            "return_dir": f'切入图/{row["来源"]}', "return_name": PurePosixPath(form).name,
            "master": "", "rect": "",
        }
    for job, row in patch.items():
        frozen = patch_orders[job]
        require(row["目标原件键"] == frozen["target"]["key"]
                and row["原生补块PNG_SHA256"] == frozen["source_patch"]["sha256"], job)
        specs[job] = {
            "category": "背景补块", "source": row["生产版本"], "source_key": row["目标原件键"],
            "original": "背景补块/" + row["原生补块PNG"], "original_sha": row["原生补块PNG_SHA256"],
            "original_rgba": "",
            "native": (int(row["原生宽"]), int(row["原生高"])),
            "target": (int(row["建议宽"]), int(row["建议高"])),
            "return_dir": "背景补块", "return_name": row["返图文件名"],
            "master": row["母版工单ID"], "rect": ",".join(row["母版"+edge] for edge in "左上右下"),
        }
    return specs


def examine(production, submitted, entry, row, spec):
    original = production.read(spec["original"])
    native = image_facts(original)
    original_sha = digest(original)
    require(original_sha == spec["original_sha"] and native["size"] == spec["native"], row["工单ID"])
    require(not spec["original_rgba"] or native["rgba_sha"] == spec["original_rgba"], row["工单ID"])

    raw = submitted.read(entry)
    actual = image_facts(raw)
    actual_sha = digest(raw)
    path = PurePosixPath(entry.filename)
    checks = (
        (row["使用的原文件"] == spec["original"], "原文件路径不符"),
        (row["原图尺寸"] == size_text(native["size"]), "声明原图尺寸不符"),
        (path.parent.as_posix() == spec["return_dir"] and path.name == spec["return_name"], "返图身份路径不符"),
        (row["最终尺寸"] == size_text(actual["size"]), "声明返图尺寸不符"),
        (actual["size"] == spec["target"], "返图实际尺寸不符"),
        (row["母版半开框LTRB"] == spec["rect"], "母版半开框不符"),
        (row["返图SHA256"] == actual_sha, "声明返图SHA不符"),
        ((actual["mode"], actual["frames"], actual["bit_depth"], actual["color_type"]) == ("RGBA", 1, 8, 6),
         "返图并非单帧8位RGBA PNG"),
        (alpha_class(native) == alpha_class(actual) and actual["alpha_range"][1] > 0, "透明通道类别改变"),
    )
    problems = [problem for passed, problem in checks if not passed]
    result = {
        "工单ID": row["工单ID"], "类别": spec["category"], "生产来源": spec["source"], "原件键": spec["source_key"],
        "使用的原文件": spec["original"], "原PNG_SHA256": original_sha, "原RGBA_SHA256": native["rgba_sha"],
        "原图尺寸": size_text(native["size"]), "返图路径": entry.filename, "返图字节": entry.file_size,
        "返图ZIP_CRC32": f"{entry.CRC:08x}", "声明返图SHA256": row["返图SHA256"],
        "返图PNG_SHA256": actual_sha, "返图RGBA_SHA256": actual["rgba_sha"], "返图模式": actual["mode"],
        "建议返图尺寸": size_text(spec["target"]), "实测返图尺寸": size_text(actual["size"]),
        "母版工单ID": spec["master"], "母版半开框LTRB": spec["rect"],
        "原Alpha范围": coordinate_text(native["alpha_range"]), "返图Alpha范围": coordinate_text(actual["alpha_range"]),
        "原Alpha0像素数": native["zero_alpha"], "返图Alpha0像素数": actual["zero_alpha"],
        "原Alpha非零框LTRB": coordinate_text(native["alpha_box"]),
        "返图Alpha非零框LTRB": coordinate_text(actual["alpha_box"]), "透明类别": alpha_class(actual),
        "结构结果": "复核通过" if not problems else "需复核", "异常": "；".join(problems),
    }
    return result


def duplicate_job_groups(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[column] for column in key)].append(row["工单ID"])
    return [jobs for jobs in groups.values() if len(jobs) > 1]


def replay():
    source_pin = pin(RETURN, RETURN_SHA)
    production_pin = pin(BASELINE, BASELINE_SHA)
    with ZipFile(BASELINE) as production, ZipFile(RETURN) as submitted:
        specs = production_specs(production)
        entries = validate_zip(submitted)
        manifest, source_rows = read_table(submitted, SUBMITTED)
        by_job = key_index(source_rows, "工单ID")
        photos = key_index(source_rows, "返图路径")
        require(len(by_job) == 198 and set(by_job) == set(specs), "返图清单工单覆盖不同")
        require(set(photos) == set(entries) - {SUBMITTED}, "返图清单路径与 ZIP 文件不同")
        data = [examine(production, submitted, entries[row["返图路径"]], row, specs[job])
                for job, row in by_job.items()]

    duplicates = {
        "文件字节重复组": duplicate_job_groups(data, ("返图PNG_SHA256",)),
        "完整RGBA像素重复组": duplicate_job_groups(data, ("实测返图尺寸", "返图RGBA_SHA256")),
    }
    anomalies = [{"工单ID": row["工单ID"], "异常": row["异常"]} for row in data if row["异常"]]
    with io.StringIO(newline="") as buffer:
        writer = csv.DictWriter(buffer, fieldnames=data[0].keys(), delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
        receipt = buffer.getvalue().encode("utf-8")
    summary = {
        "验收": "切入图与背景补块返图结构收件",
        "版本": "r01",
        "返图ZIP": source_pin,
        "生产基准ZIP": production_pin,
        "冻结排单SHA256": {"原画排单.jsonl": ORDER_SHA, "组件排单.jsonl": PATCH_SHA},
        "原返图清单SHA256": digest(manifest),
        "收件清单SHA256": digest(receipt),
        "ZIP完整性": {"成员数": len(entries), "解压总字节": sum(entry.file_size for entry in entries.values()),
                      "CRC32": "全成员通过", "路径": "相对、安全、UTF-8、无冲突"},
        "工单覆盖": dict(Counter(row["类别"] for row in data)),
        "透明类别": {category: dict(Counter(row["透明类别"] for row in data if row["类别"] == category))
                   for category in ("切入图", "背景补块")},
        "结构结论": "通过" if not anomalies and not any(duplicates.values()) else "需复核",
        "逐项异常": anomalies,
        **duplicates,
        "复核边界": "覆盖 ZIP、身份、文件与像素指纹、尺寸、透明类别和母版框。图像观感、返图质量和高清试拼由独立视觉验收负责。",
    }
    summary_bytes = (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    return receipt, summary_bytes, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    receipt, summary_bytes, summary = replay()
    outputs = [(HERE / RECEIPT, receipt), (HERE / SUMMARY, summary_bytes)]
    if args.write:
        require(not any(path.exists() for path, _ in outputs), "固定回执已存在")
        for path, data in outputs:
            with path.open("xb") as stream:
                stream.write(data)
    else:
        for path, data in outputs:
            require(path.read_bytes() == data, f"固定回执不一致：{path.name}")
    print(f'结构复核{summary["结构结论"]}。198 工单，收件清单 SHA-256 {digest(receipt)}')


if __name__ == "__main__":
    main()
