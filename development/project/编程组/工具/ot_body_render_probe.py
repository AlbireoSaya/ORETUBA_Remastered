#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only OT source-body / story-text presentation probe.

This tool does not start the game, open a window, read input or write the
candidate.  It consumes one already-finished run's console log, the engine-side
Layer snapshots (``ot_pace_text_*.png``) and the OS window captures, then emits
a machine-readable classification of:

  * the source h462 command -> host text Layer chain;
  * whether the engine-side text Layer contains readable pixels;
  * whether the OS capture files are usable evidence;
  * why the type-0x6E body shadow draw was deferred.

The last point is deliberately kept separate from "no text on screen": the
host ``OTK10H462Real`` path draws the same message into ``OTK10Win.textLayer``
before the body provider is asked to draw.  A deferred body draw with
``takeover=0`` keeps that host Layer visible.

Only stdlib + Pillow are used.  Original game text is not copied into the
output; only lengths, hashes and derived pixel metadata are recorded.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
from pathlib import Path
from typing import Any

try:
    from PIL import Image
except Exception:  # pragma: no cover - the probe still emits console facts
    Image = None


SCHEMA = "ot-body-render-probe/1"
TIMESTAMPED = re.compile(r"^(\d{2}:\d{2}:\d{2}) \[OTK10\] (.*)$")
TAG = re.compile(r"^([A-Z0-9_]+)(?:\s|$)")
_KEEP_FIRST_LAST = {
    "H462_DISPLAY", "BODY_MESSAGE_DRAW_DEFERRED", "BODY_DRAW_NO_RECT",
    "BODY_DRAW", "BODY_RECORD_CREATE", "BODY_SET_TEXT", "BODY_ATTACH",
    "BODY_MANAGER_BIND", "BODY_BIND_PARENT", "BODY_SOURCE_INSTALL",
    "SOURCE_INSTALLED", "STORY_SOURCE_TEXT_HOOK", "SOURCE_BODY_WAIT",
    "BODY_DRAW_FAIL", "BODY_DRAW_NO_FONT", "BODY_DRAW_NO_LINE_HEIGHT",
    "PACE_SNAPSHOT", "PACE_SCENE_BEGIN", "PACE_SCENE_BOUNDARY",
    "PACE_ADVANCE", "PACE_WAIT", "STORY_SOURCE_TEXT_DRAW",
}

# Presentation source facts re-derived from the same-build PE image.  These are
# static constants here so the probe can remain a runtime-evidence consumer.
STATIC_BODY_FACTS = {
    "body_ctor_va": "0x004098A0",
    "body_vtable_va": "0x004ED950",
    "body_type_getter_va": "0x004098F0",
    "body_type_value": "0x6E",
    "body_draw_va": "0x00409970",
    "body_set_text_va": "0x00409B30",
    "body_base_ctor_va": "0x00458CD0",
    "body_embedded_child_ctor_va": "0x004465A0",
    "body_embedded_child_vtable_va": "0x004EE2F0",
    "body_embedded_child_offset": "0x180",
    "body_vtable_slot_2_va": "0x00409E50",   # -> child vtable +0x14
    "body_vtable_slot_3_va": "0x00409E60",   # -> child vtable +0x18
    "body_vtable_slot_8_va": "0x00409E70",   # -> child vtable +0x04
    "child_getter_0x18_va": "0x0043CC40",    # returns [child+0x10]
    "draw_reads_0x180": False,
    "set_text_reads_0x180": False,
    "note": (
        "0x458CD0 constructs the embedded child at body+0x180 via 0x4465A0 "
        "(vtable 0x4EE2F0).  The body vtable forwards slots +0x08/+0x0C/+0x20 "
        "to it.  0x409970 (draw) and 0x409B30 (set text) do not read +0x180, "
        "so a zeroed scratch +0x180 is an unconstructed embedded object, not a "
        "source NULL and not the reason a draw is deferred."
    ),
}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _as_int(value: str | None, default: int = 0) -> int:
    if value is None:
        return default
    try:
        return int(value, 0)
    except ValueError:
        return default


def _parse_console(path: Path) -> dict[str, Any]:
    counts: dict[str, int] = {}
    first: dict[str, dict[str, Any]] = {}
    last: dict[str, dict[str, Any]] = {}
    events: list[dict[str, Any]] = []
    h462: list[dict[str, Any]] = []
    deferred: list[dict[str, Any]] = []
    install: dict[str, Any] | None = None
    body_install: dict[str, Any] | None = None
    source_installed: dict[str, Any] | None = None
    pace_snapshots: list[dict[str, Any]] = []
    scene_begins: list[dict[str, Any]] = []
    draw_no_rect: dict[str, Any] | None = None
    source_body_wait: dict[str, Any] | None = None

    with path.open("r", encoding="utf-8-sig", errors="replace") as stream:
        for line in stream:
            line = line.rstrip("\r\n")
            m = TIMESTAMPED.match(line)
            if not m:
                continue
            ts, rest = m.groups()
            tm = TAG.match(rest)
            if not tm:
                continue
            tag = tm.group(1)
            counts[tag] = counts.get(tag, 0) + 1

            fields: dict[str, Any] = {}
            for part in rest[len(tag):].strip().split():
                if "=" in part:
                    key, value = part.split("=", 1)
                    fields[key] = value
            event = {"t": ts, "tag": tag, "fields": fields}
            first.setdefault(tag, event)
            last[tag] = event

            if tag == "H462_DISPLAY":
                h462.append(event)
            elif tag == "BODY_MESSAGE_DRAW_DEFERRED":
                deferred.append(event)
            elif tag == "BODY_SOURCE_INSTALL":
                body_install = event
            elif tag == "SOURCE_INSTALLED":
                source_installed = event
            elif tag == "SOURCE_BODY_WAIT":
                source_body_wait = event
            elif tag == "BODY_DRAW_NO_RECT":
                draw_no_rect = event
            elif tag == "PACE_SNAPSHOT":
                pace_snapshots.append(event)
            elif tag == "PACE_SCENE_BEGIN":
                scene_begins.append(event)
            elif tag == "STORY_SOURCE_TEXT_HOOK":
                install = event
            if len(events) < 8:
                events.append(event)

    scene_activity: list[dict[str, Any]] = []
    for index, begin in enumerate(scene_begins):
        start = begin["t"]
        end = scene_begins[index + 1]["t"] if index + 1 < len(scene_begins) else "99:99:99"
        rows = [e for e in h462 if start <= e["t"] < end]
        scene_activity.append({
            "scene": begin["fields"].get("scene", ""),
            "module": begin["fields"].get("module", ""),
            "begin": start,
            "next_begin": end if end != "99:99:99" else None,
            "h462_draws": len(rows),
            "h462_first_t": rows[0]["t"] if rows else None,
            "h462_last_t": rows[-1]["t"] if rows else None,
            "h462_chars_sum": sum(_as_int(r["fields"].get("chars")) for r in rows),
            "h462_sample": [
                {"t": r["t"], "chars": _as_int(r["fields"].get("chars")),
                 "lines": _as_int(r["fields"].get("lines"))}
                for r in rows[:3]
            ] + ([{"t": rows[-1]["t"], "chars": _as_int(rows[-1]["fields"].get("chars")),
           "lines": _as_int(rows[-1]["fields"].get("lines"))}] if len(rows) > 3 else []),
        })

    with path.open("rb") as count_stream:
        line_count = sum(1 for _ in count_stream)

    return {
        "line_count": line_count,
        "counts": counts,
        "first": {k: v for k, v in first.items() if k in _KEEP_FIRST_LAST},
        "last": {k: v for k, v in last.items() if k in _KEEP_FIRST_LAST},
        "h462_first": h462[0] if h462 else None,
        "h462_last": h462[-1] if h462 else None,
        "h462_count": len(h462),
        "deferred_count": len(deferred),
        "deferred_first": deferred[0] if deferred else None,
        "deferred_last": deferred[-1] if deferred else None,
        "text_hook": install,
        "body_install": body_install,
        "source_installed": source_installed,
        "source_body_wait": source_body_wait,
        "draw_no_rect": draw_no_rect,
        "pace_snapshots": pace_snapshots,
        "scene_activity": scene_activity,
    }


def _near_white(rgb: tuple[int, int, int], threshold: int = 247) -> bool:
    return rgb[0] >= threshold and rgb[1] >= threshold and rgb[2] >= threshold


def _analyze_png(path: Path) -> dict[str, Any]:
    result: dict[str, Any] = {
        "name": path.name,
        "path": str(path),
        "bytes": path.stat().st_size,
        "sha256": _sha256_file(path),
        "mtime": _dt.datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
    }
    if Image is None:
        result["analysis"] = "pillow_missing"
        return result
    try:
        image = Image.open(path)
    except Exception as exc:
        result["analysis_error"] = f"{type(exc).__name__}: {exc}"
        result["readable_text_candidate"] = False
        result["white_client_candidate"] = False
        return result
    with image:
        result["size"] = [image.width, image.height]
        result["mode"] = image.mode
        rgba = image.convert("RGBA")
        pixels = rgba.load()
        width, height = rgba.size
        # Step 2 keeps this cheap while still sampling every glyph stroke.
        step = 2
        transparent = 0
        opaque = 0
        dark = 0
        bright = 0
        bright_bbox = [width, height, -1, -1]
        near_white = 0
        sampled = 0
        for y in range(0, height, step):
            for x in range(0, width, step):
                r, g, b, a = pixels[x, y]
                sampled += 1
                if a < 8:
                    transparent += 1
                    continue
                opaque += 1
                luma = (r * 299 + g * 587 + b * 114) // 1000
                if a > 32 and luma < 48:
                    dark += 1
                if a > 32 and luma > 180:
                    bright += 1
                    if x < bright_bbox[0]:
                        bright_bbox[0] = x
                    if y < bright_bbox[1]:
                        bright_bbox[1] = y
                    if x > bright_bbox[2]:
                        bright_bbox[2] = x
                    if y > bright_bbox[3]:
                        bright_bbox[3] = y
                rgb = (r, g, b)
                if _near_white(rgb):
                    near_white += 1
        bbox_w = max(0, bright_bbox[2] - bright_bbox[0] + 1)
        bbox_h = max(0, bright_bbox[3] - bright_bbox[1] + 1)
        result.update({
            "sampled_pixels": sampled,
            "transparent_ratio": round(transparent / sampled, 6) if sampled else 0,
            "opaque_ratio": round(opaque / sampled, 6) if sampled else 0,
            "dark_ratio": round(dark / sampled, 6) if sampled else 0,
            "near_white_ratio": round(near_white / sampled, 6) if sampled else 0,
            "bright_text_pixels_sampled": bright,
            "bright_bbox": bright_bbox if bbox_w and bbox_h else None,
            "bright_bbox_size": [bbox_w, bbox_h] if bbox_w and bbox_h else None,
            "readable_text_candidate": bool(bright >= 80 and bbox_w >= 20 and bbox_h >= 8),
            "white_client_candidate": bool(near_white / sampled >= 0.85) if sampled else False,
        })
    return result


def _inspect_source(source_dir: Path, startup: Path | None) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    snippets = {
        "ot_resource_presentation.tjs": [
            'OTK10NativeHandlers["" + 4398752] = OTK10H462Real;',
            "layer.fillRect(0, 360, 800, 240, 0xff101010)",
            "layer.drawText(30, 392 + i * 32, lines[i]",
            "OTK10TextLines = OTK10TextLines + 1;",
        ],
        "ot_text_voice_map_loader.tjs": [
            'OTK10NativeHandlers["" + 4398752] = OTK10H462SourceMapped;',
            "result = OTK10SourcePrevTextHandler(framePtr);",
        ],
        "ot_body_source_native.tjs": [
            'OTK10NativeHandlers["" + 4398752] = OTK10StoryH462;',
            "OTK10StoryCaptureText(ptr);",
            "OTK10BodyOnMessage(ptr);",
            "if (OTK10BodyTakeOver == 1 && rec.draw_ok == 1)",
        ],
        "ot_body_source_install.tjs": [
            "OTK10StoryInstallTextHook();",
            "OTK10BodyHandlerInstall();",
        ],
    }
    for name, wanted in snippets.items():
        path = source_dir / name
        item: dict[str, Any] = {"file": name, "exists": path.is_file()}
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace")
            item["sha256"] = _sha256_file(path)
            item["matched"] = [needle for needle in wanted if needle in text]
            item["all_matched"] = len(item["matched"]) == len(wanted)
        else:
            item["matched"] = []
            item["all_matched"] = False
        checks.append(item)

    order: dict[str, Any] = {"startup": str(startup) if startup else None}
    if startup and startup.is_file():
        text = startup.read_text(encoding="utf-8", errors="replace")
        idx_body = text.find('Scripts.execStorage("ot_body_source_native.tjs")')
        idx_install = text.find("OTK10BodySourceInstall()")
        idx_scene = text.find("OTK10LoadCatalogScene(")
        idx_map = text.find('Scripts.execStorage("ot_text_voice_map_loader.tjs")')
        order.update({
            "body_native_index": idx_body,
            "body_install_index": idx_install,
            "scene_load_index": idx_scene,
            "map_loader_index": idx_map,
            "body_install_before_scene": bool(0 <= idx_install < idx_scene),
            "map_loader_before_scene_install": bool(0 <= idx_map < idx_scene),
        })
    return {"checks": checks, "order": order}


def _build_report(probe: dict[str, Any]) -> str:
    cls = probe["classification"]
    facts = probe["source_chain"]["facts"]
    text_draw = probe["source_chain"]["text_draw"]
    snaps = probe["engine_text_snapshots"]
    os_caps = probe["os_window_captures"]
    lines = [
        "# OT source body / story-text presentation probe",
        "",
        f"- schema: `{probe['schema']}`",
        f"- generated: `{probe['created_local']}`",
        f"- console: `{probe['inputs']['console']['path']}`",
        f"- savedata: `{probe['inputs']['savedata']['given']}`",
        f"- savedata resolved: `{probe['inputs']['savedata']['path']}`",
        f"- engine snapshot date filter: `{probe['inputs']['console']['path']}` mtime date; "
        f"fallback `{probe['classification']['snapshot_date_filter_fallback']}`",
        "",
        "## 结论（分层，不合并）",
        "",
        f"- **source text render**: `{cls['source_text_render']}`",
        f"- **OS window capture**: `{cls['os_window_capture']}`",
        f"- **body shadow draw**: `{cls['body_shadow_draw']}`",
        f"- **scene AV / full composite**: `{cls['scene_av']}`",
        f"- **source-state faking**: `{cls['source_state']}`",
        "",
        "## candidate 与当前 G 源的字节绑定",
        "",
    ]
    if probe.get("candidate_binding"):
        lines += [
            f"- candidate: `{probe['candidate_binding']['candidate_game']}`",
            f"- all_same: `{probe['candidate_binding']['all_same']}`",
            "",
            "| 文件 | G source | candidate | same |",
            "| --- | --- | --- | --- |",
        ]
        for row in probe["candidate_binding"]["files"]:
            lines.append(
                "| `{file}` | `{src}` | `{cand}` | {same} |".format(
                    file=row["file"],
                    src=(row.get("source_sha256") or "-")[:16],
                    cand=(row.get("candidate_sha256") or "-")[:16],
                    same="yes" if row["same"] else "**no**",
                )
            )
        lines += [
            "",
            f"- console deferred log schema: `{probe['console_source_schema']['deferred_log']}`",
            "- 若 candidate 与 G 不同，则 live09 的日志由旧 body 源产生；"
            "新增的只读 API/计数只能由重建后的 candidate 使用，不能把 live09 当新 API 实跑证据。",
            "",
        ]
    lines += [
        "",
        "## 计数",
        "",
        "| 事件 | 次数 |",
        "| --- | ---: |",
    ]
    for tag in (
        "H462_DISPLAY", "BODY_MESSAGE_DRAW_DEFERRED", "BODY_DRAW_NO_RECT",
        "BODY_DRAW", "BODY_RECORD_CREATE", "BODY_SET_TEXT", "BODY_ATTACH",
        "BODY_MANAGER_BIND", "BODY_BIND_PARENT", "STORY_SOURCE_TEXT_DRAW",
        "SOURCE_BODY_WAIT",
    ):
        lines.append(f"| `{tag}` | {probe['console']['counts'].get(tag, 0)} |")
    lines += [
        "",
        "## 逐场 H462 正文绘制（日志层）",
        "",
        "| scene | module | begin | H462 draws | chars sum | first/last |",
        "| --- | --- | --- | ---: | ---: | --- |",
    ]
    for row in probe["console"].get("scene_activity", []):
        lines.append(
            "| {scene} | `{module}` | {begin} | {draws} | {chars} | {first} / {last} |".format(
                scene=row["scene"], module=row["module"], begin=row["begin"],
                draws=row["h462_draws"], chars=row["h462_chars_sum"],
                first=row["h462_first_t"] or "-", last=row["h462_last_t"] or "-",
            )
        )
    lines += [
        "",
        "`H462_DISPLAY` 是 `OTK10H462Real` 成功执行 `fillRect` + `drawText` 后"
        "才自增的日志；场次边界按 `PACE_SCENE_BEGIN` 切分。"
        "H187 final-manifest 的 `lines=52/365` 是 runner 行计数，与本表 H462 计数"
        "不是同一口径；总数 `H462_DISPLAY=421` 为准。",
        "",
        "## 真实绘制链",
        "",
        "```text",
        "h462 0x431EA0",
        "  -> OTK10H462SourceMapped (ot_text_voice_map_loader.tjs)",
        "  -> OTK10StoryH462        (ot_body_source_native.tjs)",
        "  -> OTK10H462Real         (ot_resource_presentation.tjs)",
        "  -> OTK10Win.textLayer.drawText(...)",
        "```",
        "",
        f"- text draw function: `{text_draw['function']}` @ `{text_draw['file']}`",
        f"- window: `{text_draw['window_class']}` caption `{text_draw['window_caption']}` "
        f"inner `{text_draw['inner_size'][0]}x{text_draw['inner_size'][1]}`",
        f"- layer: `{text_draw['layer']}` type `{text_draw['layer_type']}`",
        f"- fill: `{text_draw['fill_rect']}`; origin `{text_draw['origin']}`; "
        f"step `{text_draw['line_step']}`; max lines `{text_draw['max_lines']}`; "
        f"wrap `{text_draw['wrap_width']}`; font `{text_draw['font']}`",
        "",
        "## 引擎侧文本 Layer 快照（同一 live09 run）",
        "",
        "| 文件 | 尺寸 | 亮像素(采样) | 文本框 | 可读候选 | SHA256 |",
        "| --- | --- | ---: | --- | --- | --- |",
    ]
    for snap in snaps:
        if snap.get("analysis_error"):
            lines.append(
                "| `{name}` | unreadable | - | - | no | `{sha}` |".format(
                    name=snap["name"], sha=snap["sha256"][:16] + "..."))
            continue
        lines.append(
            "| `{name}` | {size} | {bright} | {bbox} | **{readable}** | `{sha}` |".format(
                name=snap["name"],
                size="x".join(str(v) for v in snap.get("size", [])),
                bright=snap.get("bright_text_pixels_sampled", "-"),
                bbox=snap.get("bright_bbox_size", "-"),
                readable="yes" if snap.get("readable_text_candidate") else "no",
                sha=snap["sha256"][:16] + "...",
            )
        )
    lines += [
        "",
        f"本表只取 console mtime 同日的快照；过滤掉 {probe['classification']['stale_engine_snapshot_count']} "
        "个旧日期快照。旧快照不计入本 run 证据。",
        "",
        "这些 PNG 由 `OTPaceSnapshot` 调用 "
        "`OTK10WinText.copyToBitmapFromMainImage(bmp)` + `bmp.save(...)` 产生，"
        "是引擎内 Layer 位图，不是 OS 截屏；亮像素文本框为实际台词墨迹。",
        "",
        "## OS 窗口抓图（3 张同 hash）",
        "",
        "| 文件 | 尺寸 | near-white | 白底候选 | SHA256 |",
        "| --- | --- | ---: | --- | --- |",
    ]
    for cap in os_caps:
        lines.append(
            "| `{name}` | {size} | {white} | {candidate} | `{sha}` |".format(
                name=cap["name"],
                size="x".join(str(v) for v in cap.get("size", [])),
                white=cap.get("near_white_ratio", "-"),
                candidate="yes" if cap.get("white_client_candidate") else "no",
                sha=cap["sha256"][:16] + "...",
            )
        )
    lines += [
        "",
        "抓图由 runner 的 `PrintWindow(hwnd, mdc, 2)` / `PrintWindow(...,0)` / "
        "`BitBlt` 路径产生。项目既有结论与本次样本一致：D3D/krkr 窗口的 "
        "`PrintWindow(PW_RENDERFULLCONTENT)` 可返回全白，不能作为正文缺失证据。",
        "",
        "## body shadow draw 为什么 deferred",
        "",
        "`OTK10BodyRect` 依次尝试 explicit / source_probe / guest +0x40..+0x4C / "
        "parent +0x40..+0x4C / consumer fallback；live09 全部为空：",
        "",
        "```text",
        f"{json.dumps(facts['draw_no_rect'], ensure_ascii=False)}",
        "```",
        "",
        "`OTK10BodyCreate` 不是源 VM 创建的真实 body：它由 h462 捕获后按 PE ctor "
        "形状在 scratch 构造，未绑定 parent/owner（`BODY_BIND_PARENT=0`、"
        "`BODY_BIND_OWNER=0`），也没有 source rect probe。因此 `rect_ok=0`，"
        "`OTK10BodyDraw` 返回 0；`takeover=0` 保留 host text Layer。",
        "",
        "## +0x180 嵌入子对象（已核证）",
        "",
        f"- body ctor `{STATIC_BODY_FACTS['body_ctor_va']}` 调 base ctor "
        f"`{STATIC_BODY_FACTS['body_base_ctor_va']}`；后者在 "
        f"`+0x180` 调 `{STATIC_BODY_FACTS['body_embedded_child_ctor_va']}` 构造嵌入子对象，"
        f"vtable `{STATIC_BODY_FACTS['body_embedded_child_vtable_va']}`。",
        f"- body vtable slot `+0x08`/`+0x0C`/`+0x20` 分别是 "
        f"`{STATIC_BODY_FACTS['body_vtable_slot_2_va']}` / "
        f"`{STATIC_BODY_FACTS['body_vtable_slot_3_va']}` / "
        f"`{STATIC_BODY_FACTS['body_vtable_slot_8_va']}`，转发到 child vtable "
        f"`+0x14` / `+0x18` / `+0x04`；`+0x18` getter "
        f"`{STATIC_BODY_FACTS['child_getter_0x18_va']}` 返回 `[child+0x10]`。",
        "- `0x409970`（draw）和 `0x409B30`（set text）**不读取** `+0x180`；"
        "所以 scratch 中 `+0x180` 为 0 是“未构造的嵌入组合对象”，"
        "不是 source NULL，也不是 deferred 的原因。本线程不补假指针。",
        "",
        "## 给 thread 190 / 153 的精确接口",
        "",
        "引擎侧取证（不是 OS 截屏）：",
        "",
        "```tjs",
        "var st = OTK10BodyPresentationState();",
        "OTK10Log(\"AV_TEXT_STATE\", \"visible=\" + st.host_text_visible +",
        "         \" w=\" + st.host_text_width + \" h=\" + st.host_text_height +",
        "         \" draws=\" + st.host_text_draw_count +",
        "         \" deferred=\" + st.body_message_deferred);",
        "var bmp = new Bitmap();",
        "OTK10Win.textLayer.copyToBitmapFromMainImage(bmp);",
        "bmp.save(dir + \"/ot_text_\" + seq + \".png\", \"png\");",
        "```",
        "",
        "- `OTK10WinText` / `OTK10Win.textLayer` 是台词层，`ltAlpha`，800x600；"
        "`copyToBitmapFromMainImage` 只取该层，不含子层。",
        "- 要合成整窗，按 `OTK10Win` 的 add 顺序逐层取图（layer/effectLayer/charLayer/"
        "textLayer/nameLayer/statusLayer/transitionLayer/choiceLayer），"
        "按 `left/top/opacity` 离线 alpha 合成；不要用 `OTK10WinLayer` 单张当整窗。",
        "- `OTK10Win.layer` 是 opaque 底色，`fillRect(0,0,800,600,0xff101010)`；"
        "`OTK10Win.textLayer` 在 y=360..600 自带 `0xff101010` 消息底。",
        "",
        "## 不声称",
        "",
        "- 不声称三张 OS PNG 是画面证据；它们是白底抓图失败样本。",
        "- 不声称完整场景 AV 通过（无 BG/char/音轨合成，无人工画音）。",
        "- 不声称 body shadow draw 成功；它是 `deferred_no_source_rect`，"
        "可见台词来自 host text Layer。",
        "- 不把 `+0x180` 的 0 当作 source NULL；它是未构造的嵌入对象。",
        "",
    ]
    return "\n".join(lines)


def _binding_report(candidate_game: Path, source_dir: Path) -> dict[str, Any]:
    files = [
        "ot_body_source_native.tjs",
        "ot_body_source_adapter.tjs",
        "ot_body_source_install.tjs",
        "ot_resource_presentation.tjs",
        "ot_text_voice_map_loader.tjs",
        "ot_scene_bridge.tjs",
    ]
    rows = []
    for name in files:
        src = source_dir / name
        cand = candidate_game / name
        row: dict[str, Any] = {
            "file": name,
            "source_exists": src.is_file(),
            "candidate_exists": cand.is_file(),
        }
        if src.is_file():
            row["source_sha256"] = _sha256_file(src)
        if cand.is_file():
            row["candidate_sha256"] = _sha256_file(cand)
        row["same"] = bool(
            row.get("source_sha256") and row.get("candidate_sha256") and
            row["source_sha256"] == row["candidate_sha256"]
        )
        rows.append(row)
    return {
        "candidate_game": str(candidate_game),
        "files": rows,
        "all_same": all(row["same"] for row in rows),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--console", type=Path, required=True)
    parser.add_argument("--savedata", type=Path, required=True)
    parser.add_argument("--frames", type=Path)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--startup", type=Path)
    parser.add_argument("--candidate-game", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--run-id", default="")
    args = parser.parse_args()

    console = args.console.resolve(strict=True)
    savedata_given = args.savedata
    frames_given = args.frames
    savedata = args.savedata.resolve(strict=True)
    source = args.source.resolve(strict=True)
    frames = args.frames.resolve(strict=True) if args.frames else None
    startup = args.startup.resolve(strict=True) if args.startup else None
    candidate_game = args.candidate_game.resolve(strict=True) if args.candidate_game else None

    parsed = _parse_console(console)
    source_chain = _inspect_source(source, startup)
    binding = _binding_report(candidate_game, source) if candidate_game else None
    deferred_fields = (
        parsed["deferred_first"]["fields"] if parsed["deferred_first"] else {}
    )
    console_deferred_log = (
        "191-with-host-text-lines" if "host_text_lines" in deferred_fields
        else "pre-191-without-host-text-lines"
    )

    console_date = _dt.datetime.fromtimestamp(console.stat().st_mtime).date()
    all_snaps = [_analyze_png(p) for p in sorted(savedata.glob("ot_pace_text_*.png"))]
    current_snaps = [
        s for s in all_snaps
        if _dt.datetime.fromtimestamp(Path(s["path"]).stat().st_mtime).date() == console_date
    ]
    stale_snaps = [s for s in all_snaps if s not in current_snaps]
    date_filter_fallback = False
    if current_snaps:
        text_snaps = current_snaps
    else:
        text_snaps = all_snaps
        date_filter_fallback = True
    os_caps = []
    if frames and frames.is_dir():
        os_caps = [_analyze_png(p) for p in sorted(frames.glob("scene_*.png"))]

    h462 = parsed["h462_count"]
    deferred = parsed["deferred_count"]
    readable = [s for s in text_snaps if s.get("readable_text_candidate")]
    white_os = [c for c in os_caps if c.get("white_client_candidate")]
    identical_os = len({c["sha256"] for c in os_caps}) == 1 if os_caps else False

    if h462 > 0 and readable:
        source_text_render = "pass_engine_side_text_layer_only"
    elif h462 > 0:
        source_text_render = "log_only_no_pixel_evidence"
    else:
        source_text_render = "no_text_draw"

    if not os_caps:
        os_capture = "not_present"
    elif len(white_os) == len(os_caps) and identical_os:
        os_capture = "fail_white_client_identical_hash"
    elif white_os:
        os_capture = "partial_white_client"
    else:
        os_capture = "capture_pixels_present"

    if deferred > 0 and parsed["counts"].get("BODY_DRAW", 0) == 0:
        body_draw = "deferred_no_source_rect_host_text_layer_visible"
    elif parsed["counts"].get("BODY_DRAW", 0) > 0:
        body_draw = "drawn"
    else:
        body_draw = "not_attempted"

    probe = {
        "schema": SCHEMA,
        "thread": "Apeiria thread 191",
        "run_id": args.run_id,
        "created_local": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "inputs": {
            "console": {
                "path": str(console),
                "bytes": console.stat().st_size,
                "sha256": _sha256_file(console),
            },
            "savedata": {
                "path": str(savedata),
                "given": str(savedata_given),
                "resolved_from_junction": str(savedata_given) != str(savedata),
            },
            "frames": (
                {"path": str(frames), "given": str(frames_given),
                 "resolved_from_junction": str(frames_given) != str(frames)}
                if frames else None
            ),
            "source": {"path": str(source)},
            "startup": {"path": str(startup)} if startup else None,
            "candidate_game": {"path": str(candidate_game)} if candidate_game else None,
        },
        "candidate_binding": binding,
        "console_source_schema": {
            "deferred_log": console_deferred_log,
            "has_host_text_lines_field": "host_text_lines" in deferred_fields,
        },
        "source_chain": {
            "facts": {
                "body": STATIC_BODY_FACTS,
                "draw_no_rect": parsed["draw_no_rect"],
            },
            "text_draw": {
                "function": "OTK10H462Real",
                "file": "ot_resource_presentation.tjs",
                "h462_va": "0x00431EA0",
                "window_class": "OTK10Window",
                "window_caption": "OT K10 representative scene",
                "inner_size": [800, 600],
                "layer": "OTK10Win.textLayer",
                "layer_type": "ltAlpha",
                "fill_rect": [0, 360, 800, 240, "0xff101010"],
                "origin": [30, 392],
                "line_step": 32,
                "max_lines": 5,
                "wrap_width": 730,
                "font": "MS Gothic 22",
                "ports": ["OTK10Win", "OTK10WinLayer", "OTK10WinText"],
            },
            "checks": source_chain["checks"],
            "startup_order": source_chain["order"],
        },
        "console": parsed,
        "engine_text_snapshots": text_snaps,
        "stale_engine_text_snapshots": stale_snaps,
        "os_window_captures": os_caps,
        "classification": {
            "source_text_render": source_text_render,
            "os_window_capture": os_capture,
            "body_shadow_draw": body_draw,
            "scene_av": "pending_no_full_composite_no_audio_no_human",
            "source_state": "not_faked_consumer_geometry_not_claimed",
            "engine_snapshot_count": len(text_snaps),
            "readable_engine_snapshot_count": len(readable),
            "stale_engine_snapshot_count": len(stale_snaps),
            "snapshot_date_filter_fallback": date_filter_fallback,
            "os_capture_count": len(os_caps),
            "os_white_count": len(white_os),
            "os_identical_hash": identical_os,
        },
        "no_claims": [
            "OS PNG is not scene/AV evidence",
            "full scene composite / audio / human AV not verified",
            "body shadow draw did not succeed",
            "0x180 zero field is not a source NULL",
            "no source rect/parent/owner was fabricated",
        ],
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(probe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(_build_report(probe), encoding="utf-8")

    print("RESULT=OK")
    print("source_text_render=" + source_text_render)
    print("os_window_capture=" + os_capture)
    print("body_shadow_draw=" + body_draw)
    print("h462=" + str(h462) + " deferred=" + str(deferred) +
          " readable_engine_snapshots=" + str(len(readable)) +
          " os_captures=" + str(len(os_caps)))
    print("out=" + str(args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
