#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Thin reproducible-build wrapper for the OT wait/input candidate.

Usage:
  python -B -X utf8 build_candidate.py --candidate candidate-new
  # then run:
  python -B -X utf8 native-work\\private_runner.py --candidate candidate-new ...
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from candidate_file_io import copy_candidate_file, write_candidate_bytes

H = Path(__file__).resolve().parent
OT = H.parent / "原作忠实层" / "OT"


def install_controller657(candidate: Path) -> int:
    game = candidate / "game" if (candidate / "game" / "startup.tjs").is_file() else candidate
    startup = game / "startup.tjs"
    if not startup.is_file():
        print("controller657: startup.tjs missing under %s" % game, file=sys.stderr)
        return 2
    for name in ("ot_source_controller657_native.tjs",
                 "ot_source_controller657_adapter.tjs"):
        source = OT / name
        if not source.is_file():
            print("controller657: source missing %s" % source, file=sys.stderr)
            return 2
        copy_candidate_file(source, game / name)
    text = startup.read_text(encoding="utf-8")
    if "OTK10SourceController657AdapterBindAudioProvider" in text:
        print("controller657: already assembled")
        return 0
    anchor = '    Scripts.execStorage("ot_choice_family_native.tjs");'
    if anchor not in text:
        print("controller657: choice anchor missing", file=sys.stderr)
        return 2
    block = (
        '    Debug.message("[OTK10] LOADING ot_source_controller657_native.tjs");\n'
        '    Scripts.execStorage("ot_source_controller657_native.tjs");\n'
        '    Debug.message("[OTK10] LOADING ot_source_controller657_adapter.tjs");\n'
        '    Scripts.execStorage("ot_source_controller657_adapter.tjs");\n'
        '    var sourceController657Install = OTK10SourceController657AdapterInstall();\n'
        '    if (sourceController657Install != 1)\n'
        '        throw new Exception("OTK10_SOURCE_CONTROLLER657_INSTALL_RESULT:" + sourceController657Install);\n'
        '    var sourceController657Bind = OTK10SourceController657AdapterBindAudioProvider("ot-source-audio-manager-171+real-bgm-pair");\n'
        '    if (sourceController657Bind != 1)\n'
        '        throw new Exception("OTK10_SOURCE_CONTROLLER657_BIND_RESULT:" + sourceController657Bind);\n'
        '    var sourceController657Status = OTK10SourceController657AdapterStatus();\n'
        '    Debug.message("[OTK10] SOURCE_CONTROLLER657_READY installed=" +\n'
        '                  sourceController657Status.installed +\n'
        '                  " host_bound=" + sourceController657Status.host_bound +\n'
        '                  " scheduler=" + sourceController657Status.scheduler_bound +\n'
        '                  " pair_ready=" + sourceController657Status.pair_ready +\n'
        '                  " is_character=" + sourceController657Status.is_character);\n'
    )
    write_candidate_bytes(startup, text.replace(anchor, block + anchor, 1).encode("utf-8"))
    print("controller657: assembled under %s" % game)
    return 0


def install_native168(candidate: Path) -> int:
    game = candidate / "game" if (candidate / "game" / "startup.tjs").is_file() else candidate
    startup = game / "startup.tjs"
    if not startup.is_file():
        print("native168: startup.tjs missing under %s" % game, file=sys.stderr)
        return 2
    for name in ("ot_source_native168_native.tjs",
                 "ot_source_native168_adapter.tjs"):
        source = OT / name
        if not source.is_file():
            print("native168: source missing %s" % source, file=sys.stderr)
            return 2
        copy_candidate_file(source, game / name)
    text = startup.read_text(encoding="utf-8")
    if "OTK10Native168AdapterInstall" in text:
        print("native168: already assembled")
        return 0
    anchor = '    var choiceInstallCount = OTK10ChoiceFamilyInstall();'
    if anchor not in text:
        print("native168: choice install anchor missing", file=sys.stderr)
        return 2
    block = (
        '\n'
        '    Debug.message("[OTK10] LOADING ot_source_native168_native.tjs");\n'
        '    Scripts.execStorage("ot_source_native168_native.tjs");\n'
        '    Debug.message("[OTK10] LOADING ot_source_native168_adapter.tjs");\n'
        '    Scripts.execStorage("ot_source_native168_adapter.tjs");\n'
        '    var native168InstallCount = OTK10Native168AdapterInstall();\n'
        '    if (native168InstallCount != 4)\n'
        '        throw new Exception("OTK10_SOURCE_NATIVE168_INSTALL_RESULT:" + native168InstallCount);\n'
        '    var native168Contract = OTK10Native168AdapterContract();\n'
        '    Debug.message("[OTK10] NATIVE168_READY installed=" +\n'
        '                  native168Contract.installed +\n'
        '                  " count=" + native168InstallCount +\n'
        '                  " keys=4348736,4331312,4333648,4331392" +\n'
        '                  " supported=null-branches-only non_null=typed_gap" +\n'
        '                  " actual_frame=0,22 h168_null=-1");\n'
    )
    write_candidate_bytes(startup, text.replace(anchor, anchor + block, 1).encode("utf-8"))
    print("native168: assembled under %s" % game)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", default=str(H / "candidate-new"))
    ap.add_argument("--scene", default="s01_01a")
    ap.add_argument("--mode", choices=("normal", "auto"), default="normal")
    ap.add_argument("--integrated-maps", action="store_true",
                    help="assemble the D59 412-map source candidate instead of the old two-scene candidate")
    ap.add_argument("--with-controller657", action="store_true",
                    help="copy and load H657 native/adapter after the H186 block")
    ap.add_argument("--install-source-production", action="store_true",
                    help="assemble canonical G 201/H525, H729, and H4/H5 app-state sources into an existing candidate")
    ap.add_argument("--source-production-manifest", default="",
                    help="fresh evidence manifest path for --install-source-production")
    args = ap.parse_args()
    if args.install_source_production:
        if args.integrated_maps or args.with_controller657:
            ap.error("--install-source-production cannot be combined with build-only options")
        manifest = args.source_production_manifest
        if not manifest:
            manifest = str(Path(args.candidate).resolve() / "source-production-r15-manifest.json")
        cmd = [sys.executable, "-B", "-X", "utf8",
               str(H / "run_ot_scene_candidate.py"), "assemble-source-production",
               "--candidate", str(Path(args.candidate).resolve()),
               "--out", str(Path(manifest).resolve())]
        return subprocess.call(cmd, cwd=str(H))
    if args.integrated_maps:
        cmd = [sys.executable, "-B", "-X", "utf8",
               str(H / "build_ot_text_voice_maps_candidate.py"),
               "--candidate", str(Path(args.candidate).resolve())]
    else:
        cmd = [sys.executable, "-B", "-X", "utf8", str(H / "run_ot_scene_candidate.py"),
               "build", "--candidate", str(Path(args.candidate).resolve()),
               "--scene", args.scene, "--mode", args.mode]
    code = subprocess.call(cmd, cwd=str(H))
    if code != 0:
        return code
    code = install_native168(Path(args.candidate).resolve())
    if code != 0:
        return code
    if args.with_controller657:
        return install_controller657(Path(args.candidate).resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
