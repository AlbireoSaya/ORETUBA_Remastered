#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Derive the s01_01a presentation contract from local, read-only OT sources.

Writes only derived artifacts under this module's candidate/evidence:
  * candidate/game/ot_text_map.tjs   (actual decoded text, local candidate only)
  * candidate/game/ot_resource_assets.tjs (asset hash -> relative PNG)
  * candidate/game/assets/asset_<hash>.png
  * evidence/resource_contract.json  (no text, no original asset bytes)

The original script/PE/asset bytes are read only by this local program.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List

HERE = Path(__file__).resolve().parent
WS = HERE.parents[3]
SOURCE_ROOT = WS / "临时" / "ISSUE-20261011-02" / "four-source-preservation-20261025-01" / "OT-roundtrip"
IR_ROOT = WS / "子代理工作区" / "ISSUE-20261010-06" / "module-b0" / "ir-final-01"
OT_ROOT = Path(r"D:\Gal\[Navel]我们没有翅膀")
SCENE_ID = "s01_01a"
SCENE_MODULE = SCENE_ID + ".sob"
SCENE_BASE = 0x52000000
ASSET_REQUESTS = [2219142115]
BGM_REQUESTS = [2351651579]

sys.path.insert(0, str(WS / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具"))
sys.path.insert(0, str(WS / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "资源组" / "工具"))
sys.path.insert(0, str(WS / "工具" / "lucifen" / "Lucifen-Tools"))

import lucifen_sob_loader as loader  # noqa: E402


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def name_hash(name: str) -> int:
    value = 0
    for ch in name:
        code = ord(ch)
        if 65 <= code <= 90:
            code += 32
        if 48 <= code <= 57 or 97 <= code <= 122:
            value = ((value * 131) + code) & 0xFFFFFFFF
    return value


def ascii_hash_bytes(data: bytes) -> int:
    value = 0
    for code in data:
        if 65 <= code <= 90:
            code += 32
        if 48 <= code <= 57 or 97 <= code <= 122:
            value = ((value * 131) + code) & 0xFFFFFFFF
    return value


def tjs_quote(text: str) -> str:
    out = ['"']
    for ch in text:
        code = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif code < 32:
            out.append("\\x%02x" % code)
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def read_text_pointers() -> List[Dict[str, Any]]:
    pushes: Dict[int, int] = {}
    calls: List[Dict[str, Any]] = []
    with (IR_ROOT / "instructions.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            if SCENE_ID not in line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if row.get("module") != SCENE_MODULE:
                continue
            codeoffset = row.get("codeoffset")
            operands = row.get("operands") or []
            if codeoffset is None:
                continue
            if int(row.get("op", -1)) == 8 and operands:
                rels = operands[0].get("relocations") or []
                value = next((int(r.get("value")) for r in rels
                              if int(r.get("table", -1)) == 4), None)
                if value is not None:
                    pushes[int(codeoffset)] = value
            if len(operands) >= 3:
                rels = operands[0].get("relocations") or []
                if any(int(r.get("table", -1)) == 1 and int(r.get("value", -1)) == 462
                       for r in rels):
                    calls.append({"codeoffset": int(codeoffset),
                                  "call": row})
    result: Dict[int, Dict[str, Any]] = {}
    for call in calls:
        before = [off for off in pushes if off < call["codeoffset"]]
        if not before:
            continue
        push_off = max(before)
        offset = pushes[push_off]
        pointer = SCENE_BASE + offset
        result[pointer] = {
            "codeoffset": call["codeoffset"],
            "push_codeoffset": push_off,
            "offset": offset,
            "pointer": pointer,
        }
    return [result[key] for key in sorted(result)]


def build_text_map(scene: Dict[str, Any], pointers: List[Dict[str, Any]]) -> Dict[str, Any]:
    data = scene["data"]
    header = scene["header"]
    entries: Dict[str, Any] = {}
    failures: List[Dict[str, Any]] = []
    for item in pointers:
        offset = item["offset"]
        start = header + offset
        try:
            end = data.index(b"\x00", start + 3)
        except ValueError:
            failures.append({"pointer": item["pointer"], "code": "unterminated"})
            continue
        header_bytes = data[start:start + 3]
        raws = data[start + 3:end]
        if len(raws) == 0:
            entries[str(item["pointer"])] = {
                "text": "", "bytes": 0, "chars": 0,
                "voice": (header_bytes[1] << 8) | header_bytes[2],
                "markup": header_bytes[0], "codeoffset": item["codeoffset"],
                "empty": True,
            }
            continue
        try:
            text = raws.decode("cp932")
        except UnicodeDecodeError as exc:
            failures.append({"pointer": item["pointer"], "code": "cp932", "detail": str(exc)})
            continue
        voice = (header_bytes[1] << 8) | header_bytes[2] if len(header_bytes) == 3 else 0
        entries[str(item["pointer"])] = {
            "text": text,
            "bytes": len(raws),
            "chars": len(text),
            "voice": voice,
            "markup": header_bytes[0] if header_bytes else 0,
            "codeoffset": item["codeoffset"],
        }
    return {"entries": entries, "failures": failures}


def build_text_tjs(entries: Dict[str, Any]) -> str:
    keys = sorted(entries, key=lambda x: int(x))
    lines = [
        "// Generated by inspect_ot_resource_contract.py; local candidate text cache.",
        "var OTK10TextMap = %[];",
        "var OTK10TextInfo = %[];",
    ]
    for pointer in keys:
        row = entries[pointer]
        lines.append("OTK10TextMap[%s] = %s;" % (tjs_quote(pointer), tjs_quote(row["text"])))
        lines.append("OTK10TextInfo[%s] = [%d, %d, %d, %d];" % (
            tjs_quote(pointer), row["bytes"], row["chars"], row["voice"], row["markup"]))
    lines.append("")
    return "\n".join(lines)


def build_asset_tjs(catalog: Dict[int, Dict[str, Any]]) -> str:
    keys = sorted(catalog)
    lines = [
        "// Generated by inspect_ot_resource_contract.py; local candidate asset catalog.",
        "var OTK10AssetCatalog = %[];",
        "var OTK10AssetDims = %[];",
    ]
    for key in keys:
        row = catalog[key]
        lines.append("OTK10AssetCatalog[%s] = %s;" % (tjs_quote(str(key)), tjs_quote(row["path"])))
        lines.append("OTK10AssetDims[%s] = [%d, %d];" % (tjs_quote(str(key)), row["w"], row["h"]))
    lines.append("")
    return "\n".join(lines)


def resolve_asset(request_hash: int, output_dir: Path) -> Dict[str, Any]:
    import lpk_media as media
    import elg2png

    lpk = OT_ROOT / "PIC.LPK"
    game = "Ore-tachi ni Tsubasa wa Nai"
    archive = media.load(str(lpk), game=game)
    matches = []
    for entry in media.names(archive):
        variants = [entry, "PIC\\" + entry, "PIC/" + entry]
        if any(name_hash(v) == request_hash for v in variants):
            matches.append(entry)
    if len(matches) != 1:
        raise RuntimeError("asset hash match count=%d for %d" % (len(matches), request_hash))
    entry = matches[0]
    payload = media.read(archive, entry)
    reader = elg2png.Reader(payload)
    reader.read_header()
    asset_name = "asset_%d.png" % request_hash
    output_dir.mkdir(parents=True, exist_ok=True)
    png_path = output_dir / asset_name
    tmp = output_dir / (asset_name + ".elg")
    tmp.write_bytes(payload)
    try:
        elg2png.convert_one(str(tmp), str(png_path))
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    return {
        "hash": request_hash,
        "archive": "PIC.LPK",
        "entry_bytes": len(payload),
        "entry_sha256": sha(payload),
        "sha256": sha(payload),
        "w": reader.w,
        "h": reader.h,
        "bpp": reader.bpp,
        "elg_type": reader.type,
        "offset_x": reader.offset_x,
        "offset_y": reader.offset_y,
        "path": "assets/" + asset_name,
        "png_sha256": sha(png_path.read_bytes()),
        "png_bytes": png_path.stat().st_size,
    }


def resolve_bgm(request_hash: int, output_dir: Path) -> Dict[str, Any]:
    import lpk_media as media

    lpk = OT_ROOT / "BGM.LPK"
    game = "Ore-tachi ni Tsubasa wa Nai"
    archive = media.load(str(lpk), game=game)
    matches = []
    for entry in media.names(archive):
        variants = [entry, "BGM\\\\" + entry, "BGM/" + entry]
        if any(name_hash(v) == request_hash for v in variants):
            matches.append(entry)
    if len(matches) != 1:
        raise RuntimeError("bgm hash match count=%d for %d" % (len(matches), request_hash))
    entry = matches[0]
    payload = media.read(archive, entry)
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / ("asset_%d.ogg" % request_hash)
    target.write_bytes(payload)
    return {
        "hash": request_hash,
        "archive": "BGM.LPK",
        "entry_bytes": len(payload),
        "entry_sha256": sha(payload),
        "path": "assets/bgm/" + target.name,
        "ogg_sha256": sha(payload),
    }


def build_bgm_tjs(catalog: Dict[int, Dict[str, Any]]) -> str:
    keys = sorted(catalog)
    lines = [
        "// Generated by inspect_ot_resource_contract.py; local candidate BGM catalog.",
        "var OTK10BgmCatalog = %[];",
    ]
    for key in keys:
        lines.append("OTK10BgmCatalog[%s] = %s;" % (tjs_quote(str(key)), tjs_quote(catalog[key]["path"])))
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", default=str(HERE / "candidate"))
    args = ap.parse_args()
    scene_path = SOURCE_ROOT / SCENE_MODULE
    scene_bytes = scene_path.read_bytes()
    scene = loader.parse_container(scene_bytes, SCENE_MODULE)
    pointers = read_text_pointers()
    text = build_text_map(scene, pointers)
    if text["failures"]:
        raise RuntimeError("text failures: %s" % json.dumps(text["failures"][:5]))

    candidate_game = Path(args.candidate).resolve() / "game"
    candidate_game.mkdir(parents=True, exist_ok=True)
    (candidate_game / "ot_text_map.tjs").write_text(build_text_tjs(text["entries"]), encoding="utf-8")

    assets_dir = candidate_game / "assets"
    catalog: Dict[int, Dict[str, Any]] = {}
    for request in ASSET_REQUESTS:
        catalog[request] = resolve_asset(request, assets_dir)
    (candidate_game / "ot_resource_assets.tjs").write_text(build_asset_tjs(catalog), encoding="utf-8")

    bgm_catalog: Dict[int, Dict[str, Any]] = {}
    for request in BGM_REQUESTS:
        bgm_catalog[request] = resolve_bgm(request, candidate_game / "assets" / "bgm")
    (candidate_game / "ot_bgm_catalog.tjs").write_text(build_bgm_tjs(bgm_catalog), encoding="utf-8")

    evidence = {
        "schema": "ot-k10c-resource-contract/1",
        "scene": SCENE_ID,
        "scene_sha256": sha(scene_bytes),
        "scene_bytes": len(scene_bytes),
        "scene_base": SCENE_BASE,
        "text": {
            "pointers": len(pointers),
            "entries": len(text["entries"]),
            "failures": text["failures"],
            "bytes": sum(row["bytes"] for row in text["entries"].values()),
            "chars": sum(row["chars"] for row in text["entries"].values()),
            "voices": sorted(set(row["voice"] for row in text["entries"].values())),
            "markup": sorted(set(row["markup"] for row in text["entries"].values())),
            "map_sha256": sha((candidate_game / "ot_text_map.tjs").read_bytes()),
            "map_bytes": (candidate_game / "ot_text_map.tjs").stat().st_size,
        },
        "assets": [
            {key: row[key] for key in ("hash", "archive", "entry_bytes", "entry_sha256",
                                        "w", "h", "bpp", "elg_type", "offset_x", "offset_y",
                                        "path", "png_sha256", "png_bytes")}
            for row in catalog.values()
        ],
        "asset_catalog_sha256": sha((candidate_game / "ot_resource_assets.tjs").read_bytes()),
        "bgm": [
            {key: row[key] for key in ("hash", "archive", "entry_bytes",
                                        "entry_sha256", "path", "ogg_sha256")}
            for row in bgm_catalog.values()
        ],
        "bgm_catalog_sha256": sha((candidate_game / "ot_bgm_catalog.tjs").read_bytes()),
        "note": "Derived metadata only. Text/asset bytes stay in the local candidate.",
    }
    out = HERE / "evidence" / "resource_contract.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(evidence, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    print(json.dumps({
        "text_pointers": len(pointers),
        "text_entries": len(text["entries"]),
        "text_chars": evidence["text"]["chars"],
        "assets": len(catalog),
        "asset_dims": [[row["w"], row["h"]] for row in catalog.values()],
        "evidence": str(out),
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
