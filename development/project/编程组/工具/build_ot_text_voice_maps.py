#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Materialize the frozen OT 412-module text/voice map tree for production.

This is intentionally not a second exporter: it copies the already frozen
41M map run into the persistent D59 data root and verifies every sidecar
against its manifest.  Re-running over an existing identical tree only
verifies; it never regenerates source text, bundles or voice payload.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

WS = Path(r"E:\ZCode Workspace\Galgame")
H40M = WS / "子代理工作区" / "ISSUE-20261011-02" / "dispatch-20261101-node6-ot-bulk-text-voice-maps"
SRC = H40M / "maps" / "ot-text-voice-20261101-01"
D59 = Path(r"D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59")
DEFAULT_DEST = D59 / "data" / "ot_maps"
CATALOG_SHA = "bacc0d6b068e2666145d3a40bd185019323430192c582b434c477e8280576f81"
MANIFEST_SHA = "19bd1bc434c474d735d76a6be1f55c675d6245a6fe0298cae66bcb6d9cb1b598"
SIDE_CAR_BYTES = 37572072
EXPECTED = {
    "modules": 412,
    "scenes": 388,
    "text_entries": 57865,
    "name_entries": 1377,
    "voice_entries": 21706,
    "voice_exported": 197,
    "voice_archive": 21509,
    "voice_unresolved": 0,
    "no_text": 25,
}


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_meta(text: str) -> dict:
    matches = re.findall(r"OTK10SourceTextVoiceMeta\s*=\s*%\[(.*?)\];", text, re.S)
    if not matches:
        raise SystemExit("E_CATALOG_META")
    body = max(matches, key=len)
    out = {}
    for key in ("modules", "scenes", "text_entries", "name_entries", "voice_entries"):
        mm = re.search(r"\b%s\s*:\s*(\d+)" % key, body)
        if not mm:
            raise SystemExit("E_CATALOG_FIELD:" + key)
        out[key] = int(mm.group(1))
    return out


def validate(root: Path) -> dict:
    catalog = root / "ot_text_voice_catalog.tjs"
    manifest_path = root / "manifest.json"
    if not catalog.is_file() or not manifest_path.is_file():
        raise SystemExit("E_MAP_TREE")
    cat_sha = sha_file(catalog)
    man_sha = sha_file(manifest_path)
    if cat_sha != CATALOG_SHA:
        raise SystemExit("E_CATALOG_SHA:" + cat_sha)
    if man_sha != MANIFEST_SHA:
        raise SystemExit("E_MANIFEST_SHA:" + man_sha)
    meta = parse_meta(catalog.read_text(encoding="utf-8", errors="strict"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    mods = manifest.get("modules")
    if not isinstance(mods, dict):
        raise SystemExit("E_MANIFEST_MODULES")
    if len(mods) != EXPECTED["modules"]:
        raise SystemExit("E_MODULE_COUNT:%d" % len(mods))
    total_bytes = 0
    agg = {"text_entries": 0, "name_entries": 0, "voice_entries": 0,
           "voice_exported": 0, "voice_archive": 0, "voice_unresolved": 0,
           "no_text": 0, "scenes": 0, "system": 0}
    for name, row in mods.items():
        rel = row.get("map", "")
        p = root / rel
        if not p.is_file():
            raise SystemExit("E_SIDE_CAR:" + name)
        if p.stat().st_size != int(row["map_bytes"]):
            raise SystemExit("E_SIDE_CAR_BYTES:" + name)
        if sha_file(p) != row["map_file_sha256"]:
            raise SystemExit("E_SIDE_CAR_SHA:" + name)
        total_bytes += p.stat().st_size
        for key in ("text_entries", "name_entries", "voice_entries",
                    "voice_exported", "voice_archive", "voice_unresolved"):
            agg[key] += int(row.get(key, 0))
        if row.get("overall") == "no_text_sites":
            agg["no_text"] += 1
        if row.get("role") == "scene":
            agg["scenes"] += 1
        else:
            agg["system"] += 1
    if total_bytes != SIDE_CAR_BYTES:
        raise SystemExit("E_SIDE_CAR_TOTAL:%d" % total_bytes)
    if meta["modules"] != len(mods) or meta["scenes"] != EXPECTED["scenes"]:
        raise SystemExit("E_META_MODULE_SCENE")
    for key, value in EXPECTED.items():
        if key in ("modules", "scenes"):
            if meta[key] != value:
                raise SystemExit("E_META_%s:%d" % (key, meta[key]))
        elif key == "text_entries":
            if agg[key] != value or meta[key] != value:
                raise SystemExit("E_TEXT_COUNT")
        elif key == "name_entries":
            if agg[key] != value or meta[key] != value:
                raise SystemExit("E_NAME_COUNT")
        elif key == "voice_entries":
            if agg[key] != value or meta[key] != value:
                raise SystemExit("E_VOICE_COUNT")
        elif agg[key] != value:
            raise SystemExit("E_%s:%d" % (key, agg[key]))
    return {
        "root": str(root),
        "catalog_sha256": cat_sha,
        "manifest_sha256": man_sha,
        "sidecars": len(mods),
        "sidecar_bytes": total_bytes,
        "scenes": meta["scenes"],
        "text_entries": meta["text_entries"],
        "name_entries": meta["name_entries"],
        "voice_entries": meta["voice_entries"],
        "voice_exported": agg["voice_exported"],
        "voice_archive": agg["voice_archive"],
        "voice_unresolved": agg["voice_unresolved"],
        "no_text_modules": agg["no_text"],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=str(SRC))
    ap.add_argument("--dest", default=str(DEFAULT_DEST))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--report", default="")
    args = ap.parse_args()
    src = Path(args.source).resolve()
    dest = Path(args.dest).resolve()
    if not src.is_dir():
        raise SystemExit("E_SOURCE:" + str(src))
    if str(dest).lower().startswith(str(WS).lower()):
        raise SystemExit("E_DEST_IN_GIT_WORKSPACE")
    if not args.check:
        if dest.exists():
            result = validate(dest)
            result["action"] = "validated_existing"
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(src, dest)
            result = validate(dest)
            result["action"] = "copied_frozen_run"
    else:
        result = validate(dest)
        result["action"] = "checked"
    result["schema"] = "ot-text-voice-production-data/59"
    result["source"] = str(src)
    if args.report:
        rp = Path(args.report)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8", newline="\n")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
