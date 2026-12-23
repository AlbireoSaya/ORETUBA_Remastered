"""Regenerate the cut-in production and original-use TSVs using read-only originals."""

import argparse
from collections import Counter
import csv
from fractions import Fraction
from functools import cache
from hashlib import sha256
from io import BytesIO, StringIO
import json
from math import ceil, gcd
from pathlib import Path
import re
import sqlite3

from PIL import Image


HERE = Path(__file__).resolve().parent
RESOURCE = HERE.parents[2]
ROOT = RESOURCE.parents[2]
DB = ROOT / "工具/五源素材索引/asset-index.sqlite3"
PLAN = RESOURCE / "美术统一/1080p超分试制_20261125/原画排单.jsonl"
LANE = RESOURCE / "美术统一/1080p批量超分/等比超分"
RAW_OTV = ROOT / "临时/ISSUE-20261011-02/four-source-preservation-20261025-01/OTV-original"
EVIDENCE = "X:/E盘暂存/codex借用/临时/unified-semantics-20261114/"
STAGE = {"OT": (800, 600), "OTA": (800, 600), "OTR": (800, 600),
         "OTV": (960, 544), "NP": (1280, 720)}
VERSION = {"OT": "本篇2009 原证", "OTA": "AfterStory 原证",
           "OTR": "otr-2011-06-24-limited-edition", "OTV": "PCSG00299", "NP": "np-v101-bgi1539"}
ACTOR_EVIDENCE = {
    "OT": "sol-3173-ot-portrait-selection/README.md",
    "OTA": "ota-reviews-3210/3216-r01/review.md",
    "OTR": "otr-20261121/review/object-family-r03/review.md",
    "OTV": "otv-20261121/source-character-appearance-r01/README.md",
    "NP": "np-20261121-review/stock-graphic-resource-r01/review.md",
}
# Original instruction replays. XY pairs are positions of the whole layer.
MOTION = {
    5091: ([(448, 98), (800, 98), (248, 98)], "13792→13876／13932→13988→14140",
           "review-OT3130-r01/review.md", "sol-3133-ot-common-plot-services/INTEGRATE.md"),
    5476: ([(248, 183), (448, 183), (-304, 183)], "28672→28756→31712→31852→31900",
           "sol-3141-ot-portrait-lifecycle/exit-r04.json"),
    674132: ([(0, 600), (0, 50)], "26439→26489及原动作/等待",
             "otr-20261121/review/object-family-r03/review.md"),
    677160: ([(800, 140), (186, 140)], "3781→3829→3865→3883→3919→3944",
             "otr-20261121/review/object-family-r03/review.md"),
    699671: ([(800, 98), (248, 98)], "3151→3200→3237→3344",
             "otr-20261121/review/object-family-r03/review.md", "astra-3011-otr-object/RESULT-r03.md"),
}
# Motion targets confirmed in the original scene and keyed to the preceding same-actor load.
# Values are target Task and actor field line, followed by the explicitly verified scale.
VITA_MOVE = {
    106826: ("Task1780", 1696, None),
    107304: ("Task2080", 2115, None),
    119575: ("Task2670", 2462, None),
    135064: ("Task2530", 2186, None),
    137953: ("Task4220", 4704, "0.1"),
}
VITA_RECT_SAMPLES = {*VITA_MOVE, 135138, 153596}
OTV_FIELDS = {"Position", "Center", "Scale", "Size", "Texture", "TextureRect", "Rect", "Tile",
              "Area", "Rotate", "Angle", "Priority", "Number", "Copy", "Rule", "Flip"}
MAIN_FIELDS = (
    "工单 主源 原名 原件键 原宽 原高 原宽高比 建议宽 建议高 纹理倍率 主源用途 规格依据 "
    "源端原点 元素Alpha框 原作视口 原视口映射 1080p逻辑显示尺寸 主源用点数 同画源及原件键 冻结排单行 主源RGBA"
).split()
USE_FIELDS = (
    "工单 源 版本 原名 原件键 与主源关系 原宽 原高 原宽高比 原件原点 元素Alpha框 "
    "建议宽 建议高 纹理倍率 原作视口 原视口映射 原场 原位置 用点ID 原指令 图层角色 用途 "
    "规格依据 用点状态 条件及原参数 摆位锚点 全纹理框 原作视口矩形 1080p舞台矩形 可见源纹理框 1080p逻辑显示尺寸 证据级别 证据路径 原件RGBA"
).split()


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def size_text(values):
    return "×".join(str(v) for v in values)


def number(value):
    value = Fraction(value)
    return value.numerator if value.denominator == 1 else str(value)


def stage_fit(source):
    w, h = STAGE[source]
    scale = min(Fraction(1920, w), Fraction(1080, h))
    return scale, (Fraction(1920 - w * scale, 2), Fraction(1080 - h * scale, 2))


def scale_rect(rect, scale, offset):
    return [number(value * scale + offset[axis % 2]) for axis, value in enumerate(rect)]


def texture_size(w, h, density):
    base = gcd(w, h)
    steps = ceil(base * density)
    return w // base * steps, h // base * steps, str(Fraction(steps, base))


def origin(asset):
    bindings = asset.get("bindings") or {}
    if asset.get("origin") is not None:
        return asset["origin"]
    if "elg_offset_x" in bindings:
        return [bindings["elg_offset_x"], bindings["elg_offset_y"]]
    if "anchor" in bindings:
        return [bindings["anchor"]["x"], bindings["anchor"]["y"]]
    return None


@cache
def otv_alpha(archive, offset, length, digest, w, h):
    with Path(archive).open("rb") as stream:
        stream.seek(offset)
        data = stream.read(length)
    if len(data) != length or sha256(data).hexdigest() != digest:
        raise ValueError(f"OTV archive member fingerprint changed: {archive}@{offset}")
    with Image.open(BytesIO(data)) as image:
        if image.size != (w, h):
            raise ValueError(f"OTV texture size changed: {archive}@{offset}")
        return image.convert("RGBA").getchannel("A").getbbox()


@cache
def vita_raw(scene, digest):
    path = RAW_OTV / scene
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"OTV script fingerprint changed: {path}")
    return path.relative_to(ROOT).as_posix(), data.decode("cp932", errors="replace").splitlines()


def vita_fields_at(path, lines, start, name):
    if lines[start - 1].strip() != f"[{name}]":
        raise ValueError(f"Unaligned OTV script point: {path}:{start}")
    fields = {}
    depth = 0
    for line in lines[start:]:
        code = line.split("//", 1)[0].strip()
        if code == "{":
            depth += 1
        elif code == "}":
            depth -= 1
            if depth <= 0:
                break
        elif depth == 1:
            match = re.match(r":(\w+)\s+(.*)", code)
            if match and match[1] in OTV_FIELDS:
                fields[match[1]] = re.sub(r"\s+", " ", match[2])
    return fields, f"{path}:{start}"


def vita_fields(use):
    path, lines = vita_raw(use["scene"], use["source_sha256"])
    condition = use.get("condition")
    if isinstance(condition, dict) and "slot_line" in condition:
        return vita_fields_at(path, lines, condition["slot_line"], condition["slot"])
    return vita_fields_at(path, lines, use["line"], use["task"])


def vita_rect(position, w, h, original_scale):
    # Here limited to no Tile/Center/rotation overrides and normal 0,0 motion flags.
    x, y = [int(field.strip()) for field in position.split(",")[:2]]
    px = int(Fraction(x * 3, 4))
    py = int(Fraction(y * 34, 45))
    span = Fraction(original_scale) * w / 2
    return [px - span, py, px + span, py + Fraction(original_scale) * h]

def cropped(rect, stage):
    x1, y1, x2, y2 = rect
    left, top = max(x1, 0), max(y1, 0)
    right, bottom = min(x2, stage[0]), min(y2, stage[1])
    if left < right and top < bottom:
        return [left - x1, top - y1, right - x1, bottom - y1]
    return None


def geometry(source, use, use_id, w, h, original_origin):
    role = use["role"]
    scale, offset = stage_fit(source)
    evidence = [f"工具/五源素材索引/asset-index.sqlite3#asset_use={use_id}"]
    extras = {}
    native_rect = []
    visible_texture = []
    dims = ""
    proof = "原作用点＋原件尺寸"
    if role in {"gallery-thumbnail", "gallery-full-image", "listed-gallery-cg"}:
        use_type = "鉴赏缩略图" if role == "gallery-thumbnail" else "鉴赏大图"
        anchor = "依原鉴赏界面构造与页面布局"
        basis = "按原舞台1:1采样密度预留完整纹理，鉴赏显示框待验证"
    elif source == "OTV":
        extras, site = vita_fields(use)
        evidence.extend((site, EVIDENCE + ACTOR_EVIDENCE[source]))
        use_type = "外框透明图层" if role in {"character_pose", "character_staged_pose"} else "舞台图或过场层"
        if "Scale" in extras:
            use_type += "／原指令指定缩放"
        anchor = "按原 Position、Center 和作用域"
        basis = "按原视口像素密度预留完整纹理，依原 Scale、Center 和元数据消费"
        proof = "原作用点＋原字段，设备矩形待验证"
        if use_id in VITA_RECT_SAMPLES:
            if extras.keys() & {"Tile", "Size", "Center", "Scale", "Rotate", "Angle"}:
                raise ValueError(f"Explicit geometry in OTV baseline sample {use_id}")
            assert (w, h) == (960, 540)
            native_rect = [vita_rect(extras["Position"], w, h, 1)]
            anchor = "脚本 Position 经本版原坐标换算，默认 Center(0,-1) 对应纹理顶边中点"
            proof = "原脚本位置和同版原绘制规则推算，需实机核对纹理元数据与像素"
            if use_id in VITA_MOVE:
                path, lines = vita_raw(use["scene"], use["source_sha256"])
                task, start, final_scale = VITA_MOVE[use_id]
                child = lines[start - 1].strip().strip("[]")
                move, site = vita_fields_at(path, lines, start, child)
                section = "\n".join(line.split("//", 1)[0].strip() for line in lines[start - 14:start])
                if (f"[{task}]" not in section or ':Tasktype\t"CharacterMove"' not in section
                        or move["Number"] != extras["Number"] or move.get("Copy", "0") != extras.get("Copy", "0")
                        or move.get("Scale") != final_scale):
                    raise ValueError(f"Unexpected OTV paired motion {use_id}")
                evidence.append(site)
                extras["原后继移动"] = {"Task": task, **move}
                use_type = "透明图层移动／舞台裁边"
                if final_scale:
                    use_type += "／原运行动作缩放"
                    evidence.append(EVIDENCE + "otv-20261121/review-source-character-full-r01/review.md")
                    extras["缩放参数说明"] = "目标Scale 0.1 已验原CPU float32。矩形按名义十分之一推算"
                native_rect.append(vita_rect(move["Position"], w, h, final_scale or 1))
            dims = " → ".join(size_text(number((r - l) * scale) for l, r in zip(rect, rect[2:]))
                              for rect in native_rect)
            # Infer visible source rectangles for these unrotated, uniformly scaled samples.
            for rect in native_rect:
                clip = cropped(rect, STAGE[source])
                density = Fraction(rect[2] - rect[0], w)
                visible_texture.append([number(p / density) for p in clip] if clip else None)
    elif source == "NP":
        use_type = "图层移动或淡变" if role == "reused_bustshot_motion_source" else "局部图层"
        evidence.append(EVIDENCE + ACTOR_EVIDENCE[source])
        anchor = "原小图槽与 _DrawBS／_MoveBS 参数"
        basis = "按原舞台1:1采样密度预留完整小图，实例矩形待验证"
    elif role in {"background_image", "named_cg_or_overlay"}:
        use_type = "整框背景来源"
        anchor = "依原背景槽、原视口及镜头"
        basis = "整体取样。按原舞台1:1基准，镜头倍率需现场核对"
        if (w, h) == STAGE[source] and original_origin == [0, 0]:
            dims = size_text(number(p * scale) for p in (w, h))
    elif role in {"portrait_pose", "portrait_set", "foreground_image", "portrait_image", "character_image"}:
        use_type = "原尺寸局部图层"
        evidence.append(EVIDENCE + ACTOR_EVIDENCE[source])
        anchor = "依原装图、槽前态、摆位及动作计算"
        dims = size_text(number(p * scale) for p in (w, h))
        basis = "按同版局部图层1:1基础密度，保留全图及原透明"
        proof = "原作用点＋同版原程序装图/摆位规则，实例起点待验证"
        if use_id in MOTION:
            points, chain, *paths = MOTION[use_id]
            use_type = "原尺寸图层移动／舞台裁边"
            native_rect = [[x, y, x + w, y + h] for x, y in points]
            visible_texture = [cropped(rect, STAGE[source]) for rect in native_rect]
            extras["原后继链"] = chain
            evidence.extend(EVIDENCE + path for path in paths)
            proof = "同版原指令、同原件和实例坐标"
    else:
        raise ValueError(f"Unhandled cut-in role: {source} {role}")
    for key in ("detail", "operands", "actor_placement", "actor_slot", "logical_side", "recipe", "variant", "via"):
        if use.get(key) is not None:
            extras[key] = use[key]
    final_rect = [scale_rect(rect, scale, offset) for rect in native_rect]
    native_rect = [[number(point) for point in rect] for rect in native_rect]
    return (use_type, basis, compact({"原条件": use.get("condition"), "原参数": extras}), anchor,
            *(compact(v) if v else "" for v in (native_rect, final_rect, visible_texture)),
            dims, proof, "；".join(evidence))


def job_rows(conn, line, job):
    jid = job["job_id"]
    primary = job["source"]
    selected = primary["source"], primary["key"]
    members = sorted({(mem["source"], mem["key"]) for mem in job["source_members"]},
                     key=lambda member: (member != selected, *member))
    if members[0] != selected:
        raise ValueError(f"Primary source missing for {jid}")
    main = None
    detail = []
    for source, key in members:
        asset_query = conn.execute("SELECT record_json FROM asset WHERE source=? AND asset_key=?", (source, key))
        asset = json.loads(asset_query.fetchone()[0])
        w, h = asset["width"], asset["height"]
        selected_member = (source, key) == selected
        rgba = asset.get("visual_sha256") or ""
        same_rgba = bool(rgba and rgba == primary.get("rgba_sha256") and [w, h] == primary["native_canvas"])
        if selected_member and not same_rgba:
            raise ValueError(f"Frozen source image identity changed for {jid}")
        original_origin = origin(asset)
        origin_field = compact(original_origin) if original_origin is not None else ""
        alpha = ""
        if source == "OTV":
            alpha = compact(otv_alpha(asset["archive_path"], asset["offset"], asset.get("stored_size", asset["size"]),
                                      asset["raw_sha256"], w, h))
        ratio = f"{w // gcd(w, h)}:{h // gcd(w, h)}"
        fit, offset = stage_fit(source)
        stage_map = compact({"scale": str(fit), "offset": [number(p) for p in offset]})
        tw, th, density = texture_size(w, h, fit)
        relation = "排单主源" if selected_member else "同画且同RGBA" if same_rgba else "同画来源，独立取样"
        uses = conn.execute("SELECT use_id,record_json FROM asset_use WHERE source=? AND asset_key=? ORDER BY use_id",
                            (source, key)).fetchall()
        if not uses:
            raise ValueError(f"Original-use evidence missing for {source} {key}")
        categories = set()
        reasons = set()
        displays = set()
        for use_id, record in uses:
            use = json.loads(record)
            kind, basis, conditions, anchor, nrect, trect, crop, dims, proof, evidence = geometry(
                source, use, use_id, w, h, original_origin)
            categories.add(kind)
            reasons.add(basis)
            if dims:
                displays.add(dims)
            site = compact(use["site"]) if isinstance(use["site"], dict) else use["site"]
            opcode = use.get("call") or use.get("task_type") or use.get("opcode") or use.get("op") or ""
            if source == "NP":
                opcode = use.get("via", "")
            detail.append((jid, source, use.get("source_version", VERSION[source]), asset["name"], key, relation,
                           w, h, ratio, origin_field, alpha, tw, th, density, size_text(STAGE[source]), stage_map,
                           use["scene"], site, use_id, opcode, use["role"], kind, basis, use["status"], conditions, anchor,
                           compact([0, 0, w, h]), nrect, trect, crop, dims, proof, evidence, rgba))
        if selected_member:
            main = (jid, source, asset["name"], key, w, h, ratio, tw, th, density, "、".join(sorted(categories)),
                    "；".join(sorted(reasons)), origin_field, alpha, size_text(STAGE[source]), stage_map,
                    "、".join(sorted(displays)), len(uses), compact(members[1:]), line, rgba)
    return main, detail


def tsv(fields, records):
    stream = StringIO(newline="")
    out = csv.writer(stream, delimiter="\t", lineterminator="\n")
    out.writerow(fields)
    out.writerows(records)
    return stream.getvalue().encode("utf-8-sig")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the two generated TSVs")
    args = parser.parse_args()
    current_geometry = LANE / "切入/geometry.jsonl"
    fullscreen_log = LANE / "裁剪/切入全屏成品回执.jsonl"
    if current_geometry.is_file() or fullscreen_log.stat().st_size:
        parser.error("The upstream cut-in geometry changed. Reconcile before regenerating.")
    with PLAN.open(encoding="utf-8-sig") as stream:
        plan = [(line, row) for line, text in enumerate(stream, 1)
                if (row := json.loads(text)).get("queue_kind") == "cutin"]
    if len(plan) != 156 or len({j["job_id"] for _, j in plan}) != 156:
        parser.error("Need exactly 156 unique cut-in work orders")
    plan.sort(key=lambda item: (item[1]["source"]["name"].lower().removeprefix("st_"), item[1]["source"]["source"]))
    with sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True) as conn:
        rows = [job_rows(conn, line, job) for line, job in plan]
    summary = [row for row, _ in rows]
    detail = [row for _, details in rows for row in details]
    outputs = (("切入图尺寸.tsv", MAIN_FIELDS, summary), ("切入图原作用点.tsv", USE_FIELDS, detail))
    for name, fields, records in outputs:
        path = HERE / name
        data = tsv(fields, records)
        if args.write:
            path.write_bytes(data)
        elif path.read_bytes() != data:
            parser.error(f"TSV differs: {path}")
        print(f"{name}: {len(records)} rows sha256={sha256(data).hexdigest()}")
    print("Primary orders:", dict(Counter(row[1] for row in summary)))
    print("Original identities:", len({(row[0], row[1], row[4]) for row in detail}))
    print("Vita alpha textures / scene files read:", otv_alpha.cache_info().currsize, vita_raw.cache_info().currsize)
    print("Use classes:", dict(Counter(row[21] for row in detail)))


if __name__ == "__main__":
    main()
