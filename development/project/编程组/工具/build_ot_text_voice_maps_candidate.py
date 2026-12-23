#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Assemble the D59 OT normal candidate from the frozen 40M map run.

Only small code/data files are copied.  Runtime and the already exported
assets are read-only junctions to the frozen 40L candidate.  The 37.5 MB map
tree is referenced from D59/data/ot_maps and is never copied into the game
directory or Git.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from candidate_file_io import copy_candidate_file, write_candidate_bytes

WS = Path(r"E:\ZCode Workspace\Galgame")
H40M = WS / "子代理工作区" / "ISSUE-20261011-02" / "dispatch-20261101-node6-ot-bulk-text-voice-maps"
A = H40M / "candidate"
A_GAME = A / "game"
G = WS / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "原作忠实层" / "OT"
D59 = Path(r"D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59")
MAP_ROOT = D59 / "data" / "ot_maps"
OPENING_HASH = 1757735989
REPLACE_FILES = ("ot_scene_bridge.tjs", "ot_text_voice_map_loader.tjs",
                 "ot_resource_presentation.tjs")


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_junction(path: Path) -> bool:
    try:
        return bool(getattr(path, "is_junction", lambda: False)())
    except OSError:
        return False


def link_junction(link: Path, target: Path) -> None:
    if not target.is_dir():
        raise SystemExit("E_LINK_TARGET:" + str(target))
    if link.exists():
        raise SystemExit("E_LINK_EXISTS:" + str(link))
    p = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit("E_LINK_FAILED:" + (p.stderr or p.stdout))


def copy_module(src: Path, dst: Path) -> None:
    if not src.is_file():
        raise SystemExit("E_MODULE_MISSING:" + str(src))
    copy_candidate_file(src, dst)


def patch_startup(src: Path, dst: Path) -> None:
    text = src.read_text(encoding="utf-8")
    needle = 'OTK10SourceMapRoot = "ot_maps";'
    if needle not in text:
        raise SystemExit("E_STARTUP_MAP_ROOT")
    text = text.replace(needle, 'OTK10SourceMapRoot = "%s";' % MAP_ROOT.as_posix())
    if "OTK10LoadCatalogScene(%d)" % OPENING_HASH not in text:
        raise SystemExit("E_STARTUP_EXPLICIT_HOST")
    if "ot_auto" in text or "ot_mute" in text:
        raise SystemExit("E_STARTUP_TEST_FLAG")
    write_candidate_bytes(dst, text.encode("utf-8"))


def build_start_cmd() -> str:
    return "\n".join([
        "@echo off",
        "setlocal",
        'set "CANDIDATE=%~dp0"',
        'if not exist "%CANDIDATE%runtime\\tvpwin32.exe" goto missing',
        'if not exist "%CANDIDATE%game\\startup.tjs" goto missing',
        'if exist "%CANDIDATE%game\\ot_auto.txt" goto unsafe',
        'if exist "%CANDIDATE%game\\ot_auto2.txt" goto unsafe',
        'if exist "%CANDIDATE%game\\ot_mute.txt" goto unsafe',
        'if exist "%CANDIDATE%game\\ot_probe_soft.txt" goto unsafe',
        'if exist "%CANDIDATE%game\\ot_audio_selftest.txt" goto unsafe',
        "echo Starting OT normal entry (host scene %d); volume 30000, no test flag." % OPENING_HASH,
        '"%CANDIDATE%runtime\\tvpwin32.exe" "%CANDIDATE%game"',
        "exit /b 0",
        ":unsafe",
        "echo Test flag found; normal entry refuses to start.",
        "pause",
        "exit /b 2",
        ":missing",
        "echo Candidate incomplete.",
        "pause",
        "exit /b 1",
        "",
    ])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", default=str(D59 / "candidate" / "ot"))
    ap.add_argument("--map-root", default=str(MAP_ROOT))
    ap.add_argument("--report", default="")
    args = ap.parse_args()
    cand = Path(args.candidate).resolve()
    map_root = Path(args.map_root).resolve()
    if cand.exists():
        raise SystemExit("E_CANDIDATE_EXISTS:" + str(cand))
    if not (map_root / "ot_text_voice_catalog.tjs").is_file():
        raise SystemExit("E_MAP_ROOT:" + str(map_root))
    if not A_GAME.is_dir():
        raise SystemExit("E_FROZEN_CANDIDATE:" + str(A_GAME))
    runtime = Path(os.path.realpath(A / "runtime"))
    assets = Path(os.path.realpath(A_GAME / "assets"))
    if not runtime.is_dir() or not assets.is_dir():
        raise SystemExit("E_FROZEN_JUNCTION_TARGET")
    game = cand / "game"
    game.mkdir(parents=True)
    copied = []
    for src in sorted(A_GAME.glob("*.tjs")):
        if src.name == "startup.tjs":
            continue
        dst = game / src.name
        copy_module(src, dst)
        copied.append(src.name)
    for name in REPLACE_FILES:
        copy_module(G / name, game / name)
    patch_startup(A_GAME / "startup.tjs", game / "startup.tjs")
    link_junction(game / "assets", assets)
    link_junction(cand / "runtime", runtime)
    start = cand / "start.cmd"
    start.write_text(build_start_cmd(), encoding="ascii", newline="\n")
    manifest = {
        "schema": "ot-text-voice-candidate/59",
        "candidate": str(cand),
        "opening_hash": OPENING_HASH,
        "map_root": str(map_root),
        "modules": {p.name: {"bytes": p.stat().st_size, "sha256": sha_file(p)}
                    for p in sorted(game.glob("*.tjs"))},
        "junctions": [
            {"name": "assets", "target": str(assets)},
            {"name": "runtime", "target": str(runtime)},
        ],
        "startup": {"sha256": sha_file(game / "startup.tjs"),
                    "bytes": (game / "startup.tjs").stat().st_size,
                    "auto_start": 0, "test_flags": 0,
                    "host_explicit": "OTK10LoadCatalogScene"},
        "normal_volume": 30000,
        "normal_entry": str(start),
        "runtime_launched": False,
        "gui_launched": False,
        "sound_launched": False,
        "copied_module_count": len(copied) + len(REPLACE_FILES),
        "map_data_copied": False,
        "limits": [
            "Static assembly only; no TVP/VM/GUI/audio was started.",
            "196 exported voice payloads are read-only asset references; 20440 archive-only tokens stay unplayable.",
            "2 dynamic h1 requests, 25 no-text modules and h650 SE remain explicit gaps.",
        ],
    }
    (cand / "candidate_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    result = {
        "candidate": str(cand),
        "normal_entry": str(start),
        "modules": manifest["copied_module_count"],
        "runtime_junction": str(runtime),
        "assets_junction": str(assets),
        "map_root": str(map_root),
        "startup_sha256": manifest["startup"]["sha256"],
        "schema": "ot-text-voice-candidate-build/59",
    }
    if args.report:
        rp = Path(args.report)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8", newline="\n")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
