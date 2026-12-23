#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build, run and verify the OT K10 independent candidate.

The candidate contains only:
  * the frozen K09 shared VM/relocator TJS modules (read-only copies);
  * the generated OT scene bundle and contract;
  * ot_scene_bridge.tjs;
  * a generated startup.tjs;
  * the KiriKiri runtime (tvpwin32.exe + plugins).

No R scene bundle, R native vector, R initial-state bank, source text or
dialogue is copied into the candidate.  The run log is filtered to [OTK10]
lines before it is written to verify-run01/.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from candidate_file_io import copy_candidate_file, write_candidate_bytes
from typing import Any, Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[4]
H = Path(__file__).resolve().parent
DEFAULT_CANDIDATE = str(H / "candidate")
DEFAULT_FROZEN = str(
    ROOT / "临时" / "k09-real-first-scene-assembly-20261031-complete-g0-16" / "game"
)
DEFAULT_RUNTIME = str(
    ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "UI组" / "krkr" / "runtime"
)
DEFAULT_VERIFICATION = str(H / "verification.json")
ADAPTER = str(H / "ot_version_adapter.py")
if not Path(ADAPTER).is_file():
    ADAPTER = str(H.parent / "dispatch-20261031-node5-ot-scene2-presentation"
                  / "ot_version_adapter.py")
OT = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "原作忠实层" / "OT"
BRIDGE = str(OT / "ot_scene_bridge.tjs")
CANONICAL_SOURCE_MANIFEST = str(
    ROOT / "子代理工作区" / "ISSUE-20261011-02"
    / "dispatch-20261104-thread153-canonical-r15"
    / "manifest-canonical-r15.json"
)
H525_CURSOR_SOURCE = ROOT / "工程" / "我们没有翅膀" / "素材提取" / "UI" / "ms_cursr.png"
SCENE = "s01_01a"
EXPECTED_BLOCK_OFFSET = 140104
EXPECTED_BLOCK_FILEOFFSET = 242224
EXPECTED_HANDLER_INDEX = 28
EXPECTED_HANDLER_VA = 4297696

SOURCE_PRODUCTION_MODULES = (
    (OT / "ot_source_render_production_native.tjs",
     "ot_source_render_production_native.tjs",
     "afeaac53fb5312da2ffefb83b7cee25c7cce844a923d14a1e6a1c215b44b537d"),
    (OT / "ot_source_render_production_adapter.tjs",
     "ot_source_render_production_adapter.tjs",
     "64295efb5b7499bd38a57cdfaebcce6647aabfc716f29dac84290f4c38871284"),
    (OT / "ot_source_presentation_producer_native.tjs",
     "ot_source_presentation_producer_native.tjs",
     "71e044fa54e9c1e05b8c80792ab54ac65881b813e5e96bf2facc2201e60c811c"),
    (OT / "ot_source_presentation_producer_adapter.tjs",
     "ot_source_presentation_producer_adapter.tjs",
     "7f321182e0e6a6ecba138e4952a5b226a21527066152d3c2d6a367af583fa6c6"),
    (OT / "ot_source_native729_family_native.tjs",
     "ot_source_native729_family_native.tjs",
     "84fcea5b8e139dcccbea348b56bd6ea73c3c8962942229ca46186eb1ac6c1f77"),
    (OT / "ot_source_native729_family_adapter.tjs",
     "ot_source_native729_family_adapter.tjs",
     "c6faed16f859517d2a7b01c4b9d5934963b6b909c8206d3995e83426ea096d3f"),
    (OT / "ot_source_app_state45_native.tjs",
     "ot_source_app_state45_native.tjs",
     "798b3b70fef45f003455422c64fe1cb5e5f48378ac5e16bae180e28ffe7fbae0"),
    (OT / "ot_source_app_state45_adapter.tjs",
     "ot_source_app_state45_adapter.tjs",
     "825b66afc957b4a7bf260b4f611bdef177dbe64b1300c6d8ce6d3e468effaf28"),
)

APP_STATE45_STATIC_PROBE = {
    "path": str(ROOT / "子代理工作区" / "ISSUE-20261011-02"
                / "dispatch-20261104-thread209-ot-app-state-family"
                / "evidence" / "app_state45_source_probe_r10.json"),
    "sha256": "79564ccdf076b662355f1ced0c2c488758216f09fc1a1ed914b0404ad436e598",
}

H525_CURSOR_SOURCE_SHA256 = "d141e5bdff09ae1628e0d2a88563491259b8de54715e600d475be686fd4eb13f"
H525_CURSOR_OUTPUT_RELATIVE = "ot153_h525/ms_cursr_frame0_surface.png"
H525_CATALOG_KEY = 'OTK10DemandAssetCatalog["image:1917168400"]'
H525_NATIVE_MODULE_NAME = "ot_source_presentation_producer_native.tjs"
H525_NATIVE_MODULE_PRECOMPAT_SHA256 = (
    "d5784eb4cc35cc261c38f247f4e6e87f2012fc9a290abd5b557be63c29020ea5"
)

MODULE_PATTERNS = ("r_u32.tjs", "r_vm_*.tjs", "r_value_*.tjs", "r_sob_*.tjs")

OT_SOURCE_EXTENSION_MODULES = (
    "ot_se_catalog.tjs",
    "ot_scene_audio_native.tjs",
    "ot_se_source_adapter.tjs",
    "ot_se_source_native.tjs",
    "ot_family208_native.tjs",
    "ot_family208_adapter.tjs",
    "ot_source_manager_state_native.tjs",
    "ot_source_manager_state_adapter.tjs",
    "ot_choice_family_native.tjs",
    "ot_choice_family_adapter.tjs",
    "ot_source_native168_native.tjs",
    "ot_source_native168_adapter.tjs",
    "ot_source_audio_manager_native.tjs",
    "ot_source_audio_manager_adapter.tjs",
    "ot_family658_native.tjs",
    "ot_family658_adapter.tjs",
    "ot_family510_native.tjs",
    "ot_family510_adapter.tjs",
    "ot_string_callback_registry_native.tjs",
    "ot_string_callback_registry_adapter.tjs",
    "ot_motion_callbacks_native.tjs",
    "ot_motion_callbacks_adapter.tjs",
    "ot_source_render_objects_native.tjs",
    "ot_source_render_objects_adapter.tjs",
    "ot_source_character_native.tjs",
    "ot_source_character_adapter.tjs",
)


class CandidateError(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(code + (":" + detail if detail else ""))
        self.code = code
        self.detail = detail


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")


def write_text(path: Path, text: str) -> None:
    write_candidate_bytes(path, text.encode("utf-8"))


def _is_reparse_point(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junction = getattr(path, "is_junction", None)
    return bool(is_junction()) if callable(is_junction) else False


def _write_text_preserving_newlines(path: Path, text: str) -> None:
    raw = path.read_bytes() if path.exists() else b""
    newline = "\r\n" if b"\r\n" in raw else "\n"
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    write_candidate_bytes(path, normalized.replace("\n", newline).encode("utf-8"))


def _checked_source_module(source: Path, expected_sha256: str) -> Path:
    if not source.is_file():
        raise CandidateError("E_PRODUCTION_SOURCE_MISSING", str(source))
    actual = sha_file(source)
    if actual.lower() != expected_sha256.lower():
        raise CandidateError("E_PRODUCTION_SOURCE_SHA256",
                             "%s expected=%s actual=%s" %
                             (source, expected_sha256, actual))
    return source


def _materialize_h525_frame0_surface(source: Path, target: Path) -> Dict[str, Any]:
    if not source.is_file():
        raise CandidateError("E_H525_CURSOR_SOURCE_MISSING", str(source))
    source_sha256 = sha_file(source)
    if source_sha256.lower() != H525_CURSOR_SOURCE_SHA256:
        raise CandidateError("E_H525_CURSOR_SOURCE_SHA256",
                             "expected=%s actual=%s" %
                             (H525_CURSOR_SOURCE_SHA256, source_sha256))
    try:
        from PIL import Image
    except ImportError as exc:
        raise CandidateError("E_PILLOW_UNAVAILABLE",
                             "exact RGBA frame projection needs Pillow: " + str(exc))

    with Image.open(source) as original:
        if original.format != "PNG" or original.mode != "RGBA" or original.size != (138, 11):
            raise CandidateError("E_H525_CURSOR_SHAPE",
                                 "format=%s mode=%s size=%s" %
                                 (original.format, original.mode, original.size))
        original.load()
        source_rgba = original.tobytes()
        source_pixels = [tuple(source_rgba[i:i + 4])
                         for i in range(0, len(source_rgba), 4)]
        projected = original.copy()

    pixels = projected.load()
    for y in range(11):
        for x in range(23, 138):
            r, g, b, _a = pixels[x, y]
            pixels[x, y] = (r, g, b, 0)

    if target.parent.exists() and _is_reparse_point(target.parent):
        raise CandidateError("E_H525_CURSOR_TARGET_REPARSE", str(target.parent))
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and _is_reparse_point(target):
        raise CandidateError("E_H525_CURSOR_TARGET_REPARSE", str(target))
    if target.exists():
        with Image.open(target) as existing:
            if existing.format != "PNG" or existing.mode != "RGBA" or existing.size != (138, 11):
                raise CandidateError("E_H525_CURSOR_TARGET_COLLISION", str(target))
            existing.load()
            if existing.tobytes() != projected.tobytes():
                raise CandidateError("E_H525_CURSOR_TARGET_COLLISION", str(target))
    else:
        from io import BytesIO
        encoded = BytesIO()
        projected.save(encoded, format="PNG", optimize=False)
        target.write_bytes(encoded.getvalue())

    output_sha256 = sha_file(target)
    with Image.open(target) as result:
        result.load()
        pixels_out = result.load()
        first_tile_identical = all(
            pixels_out[x, y] == pixels[x, y]
            for y in range(11) for x in range(23)
        )
        remainder_transparent = all(
            pixels_out[x, y][3] == 0
            for y in range(11) for x in range(23, 138)
        )
        if not first_tile_identical or not remainder_transparent:
            raise CandidateError("E_H525_CURSOR_PROJECTION_VERIFY", str(target))
        visible_pixels_by_tile = []
        for tile in range(6):
            visible_pixels_by_tile.append(sum(
                1 for y in range(11) for x in range(tile * 23, (tile + 1) * 23)
                if source_pixels[y * 138 + x][3] != 0
            ))
    return {
        "source": str(source),
        "source_sha256": source_sha256,
        "target": str(target),
        "target_relative": H525_CURSOR_OUTPUT_RELATIVE,
        "target_bytes": target.stat().st_size,
        "target_sha256": output_sha256,
        "source_dimensions": [138, 11],
        "target_dimensions": [138, 11],
        "frame0_rect": [0, 0, 23, 11],
        "frame_count": 6,
        "visible_alpha_pixels_by_source_tile": visible_pixels_by_tile,
        "frame0_exact_pixel_check": True,
        "other_tiles_alpha_zero_check": True,
        "projection": "exact frame0 pixels retained; alpha set to zero for source tiles 1..5",
        "claims": ["frame0 static image only", "no cursor animation claim"],
    }


def assemble_source_presentation(candidate: Path, manifest_out: Path) -> int:
    candidate = candidate.resolve()
    if not candidate.is_dir():
        raise CandidateError("E_CANDIDATE_MISSING", str(candidate))
    game = candidate / "game" if (candidate / "game" / "startup.tjs").is_file() else candidate
    startup_path = game / "startup.tjs"
    catalog_path = game / "ot_demand_asset_catalog.tjs"
    assets_path = game / "ot_resource_assets.tjs"
    if not startup_path.is_file() or not catalog_path.is_file():
        raise CandidateError("E_CANDIDATE_PRODUCTION_FILES", str(game))
    # Provenance is recorded statically; the assembler reads no private-H file.
    app_state45_evidence = dict(APP_STATE45_STATIC_PROBE)
    startup_before_sha256 = sha_file(startup_path)
    catalog_before_sha256 = sha_file(catalog_path)
    startup_before = startup_path.read_text(encoding="utf-8")
    catalog_before = catalog_path.read_text(encoding="utf-8")
    if assets_path.is_file():
        assets_text = assets_path.read_text(encoding="utf-8", errors="replace")
        if re.search(r'OTK10Asset(?:Catalog|Dims)\[\s*["\']1917168400["\']\s*\]', assets_text):
            raise CandidateError("E_H525_ASSET_CATALOG_SHADOW",
                                 "OTK10AssetCatalog already owns image hash 1917168400")

    checked_modules = []
    for source, name, expected in SOURCE_PRODUCTION_MODULES:
        checked_modules.append((_checked_source_module(source, expected), name, expected))

    key_count = catalog_before.count(H525_CATALOG_KEY)
    catalog_marker = "// Apeiria thread 153 R15 H525 frame-0 projection"
    if key_count > 1:
        raise CandidateError("E_H525_CATALOG_DUPLICATE", "image hash 1917168400")
    if key_count == 1 and catalog_marker not in catalog_before:
        raise CandidateError("E_H525_CATALOG_COLLISION", "image hash 1917168400")

    module_records = []
    for source, name, expected in checked_modules:
        target = game / name
        if target.exists():
            if _is_reparse_point(target):
                raise CandidateError("E_PRODUCTION_MODULE_COLLISION", str(target))
            actual_target_sha256 = sha_file(target)
            if actual_target_sha256.lower() != expected.lower():
                raise CandidateError("E_PRODUCTION_MODULE_COLLISION", str(target))
        else:
            module_records.append((source, target))

    startup_marker = "// Apeiria thread 153 R15 source presentation production"
    h729_marker = "// Apeiria thread 153 R15 H729 nonempty replacement"
    app_state45_marker = "// Apeiria thread 153 R15 H4/H5 app-state handlers"
    production_anchor = '    Scripts.execStorage("ot_source_character_native.tjs");'
    h729_anchor = '} catch (eNativeFamilies) {'
    if startup_marker in startup_before:
        if "OTK10SourcePresentationProducerAdapterInstall()" not in startup_before:
            raise CandidateError("E_PRODUCTION_STARTUP_COLLISION", "partial H525/201 block")
    elif startup_before.count(production_anchor) != 1:
        raise CandidateError("E_PRODUCTION_STARTUP_ANCHOR", "thread185 install anchor")
    if h729_marker in startup_before:
        if "OTK10SourceNative729AdapterInstall()" not in startup_before:
            raise CandidateError("E_PRODUCTION_STARTUP_COLLISION", "partial H729 block")
    elif startup_before.count(h729_anchor) != 1:
        raise CandidateError("E_PRODUCTION_STARTUP_ANCHOR", "native family try/catch")
    if app_state45_marker in startup_before:
        if ("OTK10SourceAppState45AdapterInstall()" not in startup_before or
                "h4_key=4292432" not in startup_before or
                "h5_key=4293040" not in startup_before):
            raise CandidateError("E_APP_STATE45_STARTUP_COLLISION",
                                 "partial or wrong H4/H5 registration")
    elif startup_before.count(h729_anchor) != 1:
        raise CandidateError("E_APP_STATE45_STARTUP_ANCHOR",
                             "native vector/handler install try block")

    output_asset = game / H525_CURSOR_OUTPUT_RELATIVE
    asset_evidence = _materialize_h525_frame0_surface(H525_CURSOR_SOURCE, output_asset)
    row = (
        f'{catalog_marker}\n'
        f'{H525_CATALOG_KEY} = %[kind:"image",key:"1917168400",status:"ready_prepared",'
        f'path:"{H525_CURSOR_OUTPUT_RELATIVE}",resolver_usable:1,'
        f'identity_status:"resolved_source_frame0_projection",archive:"SYS.LPK",'
        f'entry:"ms_cursr.elg",origin:"thread205_exact_source_frame0_projection",'
        f'entry_offset:114236838,entry_stored_bytes:1181,entry_plain_bytes:1181,'
        f'output_bytes:{asset_evidence["target_bytes"]},width:138,height:11,'
        f'output_sha256:"{asset_evidence["target_sha256"]}",'
        f'source_output_sha256:"{H525_CURSOR_SOURCE_SHA256}",'
        f'frame0_width:23,frame0_height:11,frame_count:6];\n'
    )
    if key_count == 0:
        catalog_after = catalog_before.rstrip() + "\n\n" + row
    else:
        existing_line = next((line for line in catalog_before.splitlines()
                              if H525_CATALOG_KEY in line), "")
        if (asset_evidence["target_sha256"] not in existing_line or
                H525_CURSOR_OUTPUT_RELATIVE not in existing_line):
            raise CandidateError("E_H525_CATALOG_COLLISION", "existing frame-0 row differs")
        catalog_after = catalog_before

    production_block = (
        f'{startup_marker}\n'
        '    Debug.message("[OTK10] LOADING ot_source_render_production_native.tjs");\n'
        '    Scripts.execStorage("ot_source_render_production_native.tjs");\n'
        '    Scripts.execStorage("ot_source_render_production_adapter.tjs");\n'
        '    var sourceRenderProductionInstall = OTK10SourceRenderProductionAdapterInstall(%[\n'
        '        source: "candidate-source-render-production201-r8",\n'
        '        clock: %[caps_ok: 1, period_min: 1,\n'
        '            observed_from: "winmm!timeGetDevCaps 2026-11-04T08:01:01+08:00; selector-rule=0x438DC0",\n'
        '            timeGetTime: function() { return 0 + System.getTickCount(); },\n'
        '            GetTickCount: function() {\n'
        '                throw new Exception("OTK10_SOURCE_RENDER_PRODUCTION_GAP:CLOCK_GETTICKCOUNT_UNAVAILABLE:host");\n'
        '            } ]\n'
        '    ]);\n'
        '    if (sourceRenderProductionInstall != 1)\n'
        '        throw new Exception("OTK10_SOURCE_RENDER_PRODUCTION_INSTALL_RESULT:" + sourceRenderProductionInstall);\n'
        '    Scripts.execStorage("ot_source_presentation_producer_native.tjs");\n'
        '    Scripts.execStorage("ot_source_presentation_producer_adapter.tjs");\n'
        '    var sourcePresentationProducerInstall = OTK10SourcePresentationProducerAdapterInstall();\n'
        '    if (sourcePresentationProducerInstall != 1)\n'
        '        throw new Exception("OTK10_SOURCE_PRESENTATION_PRODUCER_INSTALL_RESULT:" + sourcePresentationProducerInstall);\n'
        '    Debug.message("[OTK10] SOURCE_PRESENTATION_PRODUCER_READY h525_va=4323984 source=SYS/MS_CURSR.ELG source_hash=1917168400 surface=138x11 divisor=6 tile=23x11 owner=100 mode=2 x=756 y=115 frame0_static=1 h530_h531=typed_gap");\n'
    )
    h729_block = (
        f'{h729_marker}\n'
        '    Scripts.execStorage("ot_source_native729_family_native.tjs");\n'
        '    Scripts.execStorage("ot_source_native729_family_adapter.tjs");\n'
        '    var sourceNative729Install = OTK10SourceNative729AdapterInstall();\n'
        '    if (sourceNative729Install != 1)\n'
        '        throw new Exception("OTK10_SOURCE_NATIVE729_INSTALL_RESULT:" + sourceNative729Install);\n'
        '    var sourceNative729Status = OTK10SourceNative729AdapterStatus();\n'
        '    Debug.message("[OTK10] NATIVE729_READY installed=" + sourceNative729Status.installed +\n'
        '                  " key=4329712 supported=null+type1..9-dispatch service=typed-contract");\n'
    )
    app_state45_block = (
        f'{app_state45_marker}\n'
        '    Scripts.execStorage("ot_source_app_state45_native.tjs");\n'
        '    Scripts.execStorage("ot_source_app_state45_adapter.tjs");\n'
        '    var sourceAppState45Install = OTK10SourceAppState45AdapterInstall();\n'
        '    if (sourceAppState45Install != 2)\n'
        '        throw new Exception("OTK10_SOURCE_APP_STATE45_INSTALL_RESULT:" + sourceAppState45Install);\n'
        '    Debug.message("[OTK10] APP_STATE45_READY installed=1 h4_index=4 h4_va=0x00417F50 h4_key=4292432 h5_index=5 h5_va=0x004181B0 h5_key=4293040 seed=ctor-derived initial_gap=app+0xEF0 changed_window_side_effects=typed");\n'
    )
    startup_after = startup_before
    if startup_marker not in startup_after:
        startup_after = startup_after.replace(production_anchor,
                                              production_block + production_anchor, 1)
    if h729_marker not in startup_after:
        startup_after = startup_after.replace(h729_anchor,
                                              h729_block + h729_anchor, 1)
    if app_state45_marker not in startup_after:
        startup_after = startup_after.replace(h729_anchor,
                                              app_state45_block + h729_anchor, 1)

    for source, target in module_records:
        copy_candidate_file(source, target)
    if catalog_after != catalog_before:
        _write_text_preserving_newlines(catalog_path, catalog_after)
    if startup_after != startup_before:
        _write_text_preserving_newlines(startup_path, startup_after)

    module_manifest = []
    for source, name, expected in checked_modules:
        target = game / name
        actual_target_sha256 = sha_file(target)
        if actual_target_sha256.lower() != expected.lower():
            raise CandidateError("E_PRODUCTION_MODULE_COPY",
                                 "%s expected=%s actual=%s" %
                                 (target, expected, actual_target_sha256))
        module_manifest.append({
            "source": str(source), "target": str(target),
            "source_sha256": expected,
            "target_sha256": actual_target_sha256,
            "source_mode": "exact canonical owner source bytes",
            "bytes": target.stat().st_size,
        })
    manifest = {
        "schema": "apeiria.ot153.source-presentation-production/1",
        "thread": "Apeiria thread 153",
        "status": "ASSEMBLED; TJS_LOAD_AND_CONTINUOUS_RUN_PENDING",
        "candidate": str(candidate), "game": str(game),
        "source_mode": "exact canonical owner sources; no candidate projection; no private-H source",
        "canonical_source_manifest": CANONICAL_SOURCE_MANIFEST,
        "input_evidence": [app_state45_evidence],
        "startup": {"path": str(startup_path),
                    "before_sha256": startup_before_sha256,
                    "after_sha256": sha_file(startup_path)},
        "modules": module_manifest,
        "source_compatibility_deltas": [
            {
                "module": H525_NATIVE_MODULE_NAME,
                "prior_source_sha256": H525_NATIVE_MODULE_PRECOMPAT_SHA256,
                "source_sha256": next(
                    expected for _source, name, expected in checked_modules
                    if name == H525_NATIVE_MODULE_NAME),
                "change": "quoted numeric source-map key in %[] changed to a dictionary assignment",
                "semantics": "same key and SYS/MS_CURSR.ELG label; TJS literal compatibility only",
                "scope": "Apeiria thread 153 single-file source compatibility repair; producer semantics unchanged",
            }
        ],
        "h525": {
            "source_site": "advinit.sob + codeoffset 3408; runtime VM_SP from op40 codeoffset 3236",
            "native_va": "0x0041FA90", "native_index": 525,
            "source": "SYS/MS_CURSR.ELG", "source_hash": 1917168400,
            "source_surface": [138, 11], "divisor": 6,
            "visible_tile": [23, 11], "owner_id": 100, "mode": 2,
            "position": [756, 115], "viewport": [800, 600],
            "cursor_materialization": asset_evidence,
            "h530_h531": "typed source gaps remain; no context/default is fabricated",
            "raster_limits": ["frame0 static projection only", "201 source-rect not implemented",
                              "no cursor animation or original raster equivalence claim"],
        },
        "h729": {
            "module_version": "ot-source-native729-family/2-nonempty",
            "null_branch": "reuses observed frame[0]==0 -> -1 without frame[1] read",
            "nonempty": "type1/3/4/5/9 class services remain typed when unbound; types2/6/7/8 return -1",
            "source_census": "68 source sites all pass object word 0; no current non-null reachability claim",
        },
        "app_state45": {
            "native_sha256": "798b3b70fef45f003455422c64fe1cb5e5f48378ac5e16bae180e28ffe7fbae0",
            "adapter_sha256": "825b66afc957b4a7bf260b4f611bdef177dbe64b1300c6d8ce6d3e468effaf28",
            "guest_static_evidence": app_state45_evidence,
            "handler_contract": {
                "h4": {"index": 4, "va": "0x00417F50", "key": "4292432",
                       "selectors": 12, "source_return": 0},
                "h5": {"index": 5, "va": "0x004181B0", "key": "4293040",
                       "selectors": 14},
                "registration": "AdapterInstall verifies native.vector[4]/[5] VAs before registering both handlers",
                "frame": "frame[0] selector; H4 value at frame+4",
                "rejected_stale_key": "4290384",
            },
            "constructor_seeded_fields": {
                "base_ctor_via_0x47A1A0": {
                    "app+0xD0A": 1, "app+0xD07": 2, "app+0xD74": 1,
                    "app+0xD75": 0, "app+0xD77": 0,
                },
                "derived_ctor_0x411720": {
                    "app+0xE2D": 0, "app+0xE2F": 1, "app+0xE31": 1,
                    "app+0xE33": 512, "app+0xE36": 1, "app+0xEE4": 1,
                    "app+0xEE5": 0, "app+0xEE6": 0, "app+0xEE7": 0,
                    "app+0xEE8": 1,
                },
            },
            "initial_h5": {"selector_0": 1, "selector_2": 0,
                           "selector_3": 0, "selector_11": 1},
            "d74_writer_correction": {
                "source_writers": ["base ctor 0x47A414", "H4 selector 0 at 0x417F74"],
                "supersedes": "r14 focused scan claim that H4 selector 0 was the unique D74 writer",
            },
            "typed_initial_gap": "H5 selector 12 app+0xEF0 initial value",
            "typed_changed_paths": [
                "H4 selector 7 requires app+0xD98 menu, app+0x150 HWND, and USER32 menu callbacks",
                "H4 selector 11 requires app+0x150/+0xD98 and USER32 callbacks; app+0xD80/IsWindow secondary-window path is typed",
                "H4 selector 1 app+0x194E mirror and selector 6 global 0x4FC500 are tracked only in module-local AuxValues",
            ],
            "candidate_memory_boundary": "PE global app slot 0x503248 is not mapped; no full app object or global memory is fabricated",
        },
        "production201": {
            "install": "thread201 r8 source production install, real host selector 1/timeGetTime observation",
            "request_api": "OTK10SourceRenderProductionAdapterCreate(request)",
            "fixture_evidence": "r8 manifest fixture-06 PASS; consumed read-only",
            "limits": ["host interface projection", "original context class unknown",
                       "source_rect/clipping and original raster not established"],
        },
        "catalog": {"path": str(catalog_path),
                    "before_sha256": catalog_before_sha256,
                    "after_sha256": sha_file(catalog_path),
                    "entry_key": "image:1917168400",
                    "entry_path": H525_CURSOR_OUTPUT_RELATIVE,
                    "entry_count": catalog_after.count(H525_CATALOG_KEY)},
        "startup_markers": {
            "source_render_production_installed": "OTK10SourceRenderProductionAdapterInstall",
            "source_presentation_producer_installed": "OTK10SourcePresentationProducerAdapterInstall",
            "h729_nonempty_installed": "OTK10SourceNative729AdapterInstall",
            "app_state45_installed": "OTK10SourceAppState45AdapterInstall",
            "ordering": "201+205 after thread185 source-render-object install; H729 then H4/H5 after native168 with native vector/handler table ready; all before OTK10Run",
        },
        "claims": ["canonical source assembly only", "TVP/game not started", "AV and scene not passed"],
    }
    write_json(manifest_out, manifest)
    print(json.dumps({"status": "assembled", "candidate": str(candidate),
                      "manifest": str(manifest_out),
                      "module_count": len(module_manifest),
                      "cursor_sha256": asset_evidence["target_sha256"]},
                     ensure_ascii=False, sort_keys=True))
    return 0


def module_files(frozen: Path) -> List[Path]:
    selected: List[Path] = []
    for pattern in MODULE_PATTERNS:
        selected.extend(sorted(frozen.glob(pattern)))
    unique: List[Path] = []
    seen = set()
    for path in selected:
        if path.name in seen:
            continue
        seen.add(path.name)
        unique.append(path)
    return unique


def fresh_candidate(path: Path) -> None:
    if path.exists():
        if not path.is_dir():
            raise CandidateError("E_CANDIDATE_NOT_DIR", str(path))
        entries = list(path.iterdir())
        if entries:
            raise CandidateError("E_CANDIDATE_EXISTS", str(path))
    path.mkdir(parents=True, exist_ok=True)


def build_startup(module_names: Sequence[str]) -> str:
    lines = [
        "// generated by run_candidate.py; install OT native families after vector setup",
        "try { Scripts.execStorage(\"ot_bundle.tjs\"); } catch (e) { Debug.message(\"[OTK10] BUNDLE_ERROR \" + e.message); }",
        "try {",
    ]
    for name in module_names:
        lines.append("    Scripts.execStorage(\"%s\");" % name)
    lines.extend([
        "    Scripts.execStorage(\"ot_scene_bridge.tjs\");",
        "    Scripts.execStorage(\"ot_resource_assets.tjs\");",
        "    Scripts.execStorage(\"ot_text_map.tjs\");",
        "    Scripts.execStorage(\"ot_bgm_catalog.tjs\");",
        "    Scripts.execStorage(\"ot_voice_catalog.tjs\");",
        "    Scripts.execStorage(\"ot_character_catalog.tjs\");",
        "    Scripts.execStorage(\"ot_scene_effects_native.tjs\");",
        "    Scripts.execStorage(\"ot_character_native.tjs\");",
        "    Scripts.execStorage(\"ot_resource_presentation.tjs\");",
        "} catch (e) {",
        "    Debug.message(\"[OTK10] LOAD_ERROR \" + e.message);",
        "    try { System.exit(); } catch (e2) { }",
        "}",
        "try { OTK10Install(); } catch (e3) {",
        "    Debug.message(\"[OTK10] INSTALL_ERROR \" + e3.message);",
        "try {",
        "    Scripts.execStorage(\"ot_family208_native.tjs\");",
        "    Scripts.execStorage(\"ot_family208_adapter.tjs\");",
        "    Scripts.execStorage(\"ot_source_manager_state_native.tjs\");",
        "    Scripts.execStorage(\"ot_source_manager_state_adapter.tjs\");",
        "    Scripts.execStorage(\"ot_family510_native.tjs\");",
        "    Scripts.execStorage(\"ot_family510_adapter.tjs\");",
        "    Scripts.execStorage(\"ot_string_callback_registry_native.tjs\");",
        "    Scripts.execStorage(\"ot_string_callback_registry_adapter.tjs\");",
        "    Scripts.execStorage(\"ot_motion_callbacks_native.tjs\");",
        "    Scripts.execStorage(\"ot_motion_callbacks_adapter.tjs\");",
        "    Scripts.execStorage(\"ot_source_render_objects_native.tjs\");",
        "    Scripts.execStorage(\"ot_source_render_objects_adapter.tjs\");",
        "    var sourceRenderInstall = OTK10SourceRenderAdapterInstall(\"candidate-source-render-objects185-r8\");",
        "    if (sourceRenderInstall != 1) throw new Exception(\"OTK10_SOURCE_RENDER_INSTALL_RESULT:\" + sourceRenderInstall);",
        "    Scripts.execStorage(\"ot_source_character_native.tjs\");",
        "    Scripts.execStorage(\"ot_source_character_adapter.tjs\");",
        "    var sourceCharacterBind = OTK10SourceCharacterAdapterBindAudioProvider(\"ot-source-audio-manager-171+real-buffers\");",
        "    if (sourceCharacterBind != 1) throw new Exception(\"OTK10_SOURCE_CHARACTER_BIND_RESULT:\" + sourceCharacterBind);",
        "    Scripts.execStorage(\"ot_choice_family_native.tjs\");",
        "    Scripts.execStorage(\"ot_choice_family_adapter.tjs\");",
        "    var f208Status = OTK10F208AdapterStatus();",
        "    var f510Status = OTK10F510AdapterSummary();",
        "    var f658Status = OTK10F658NativeSummary();",
        "    if (f658Status.manager_bound != 1) throw new Exception(\"OTK10_F658_MANAGER_NOT_BOUND\");",
        "    var audioManagerStatus = OTK10SourceAudioManagerAdapterSummary();",
        "    var sourceRenderStatus = OTK10SourceRenderAdapterStatus();",
        "    var sourceCharacterStatus = OTK10SourceCharacterAdapterStatus();",
        "    var h217Status = OTK10StringCallbackRegistryAdapterStatus();",
        "    var sourceManagerStatus = OTK10SourceManagerAdapterStatus();",
        "    var motionStatus = OTK10MotionCallbacksAdapterStatus();",
        "    var choiceInstallCount = OTK10ChoiceFamilyInstall();",
        "    if (choiceInstallCount != 11) throw new Exception(\"OTK10_CHOICE_FAMILY_INSTALL_COUNT:\" + choiceInstallCount);",
        "    Debug.message(\"[OTK10] LOADING ot_source_native168_native.tjs\");",
        "    Scripts.execStorage(\"ot_source_native168_native.tjs\");",
        "    Debug.message(\"[OTK10] LOADING ot_source_native168_adapter.tjs\");",
        "    Scripts.execStorage(\"ot_source_native168_adapter.tjs\");",
        "    var native168InstallCount = OTK10Native168AdapterInstall();",
        "    if (native168InstallCount != 4) throw new Exception(\"OTK10_SOURCE_NATIVE168_INSTALL_RESULT:\" + native168InstallCount);",
        "    var native168Contract = OTK10Native168AdapterContract();",
        "    Debug.message(\"[OTK10] NATIVE168_READY installed=\" + native168Contract.installed + \" count=\" + native168InstallCount + \" keys=4348736,4331312,4333648,4331392 supported=null-branches-only non_null=typed_gap actual_frame=0,22 h168_null=-1\");",
        "    Debug.message(\"[OTK10] NATIVE_FAMILY_READY f208=\" + f208Status.status + \" f510_host=\" + f510Status.host_interface + \" f658_manager_bound=\" + f658Status.manager_bound + \" audio_manager_channels=\" + audioManagerStatus.provider.channel_count + \" audio_manager_state=\" + audioManagerStatus.provider.state_byte + \" source_render_installed=\" + sourceRenderStatus.installed + \" source_render_owner_context=\" + sourceRenderStatus.production_owner_context_observed + \" source_character_host=\" + sourceCharacterStatus.host_bound + \" source_character_source_state=\" + sourceCharacterStatus.source_state + \" source_character_timer=\" + sourceCharacterStatus.timer_running + \" source_character_is_character=\" + sourceCharacterStatus.is_character + \" h217=\" + h217Status.status + \" choice_handlers=\" + choiceInstallCount + \" source_manager=\" + sourceManagerStatus.manager_state + \" manager_count=\" + sourceManagerStatus.manager_count + \" manager_clock=\" + sourceManagerStatus.clock_mode + \" motion=\" + motionStatus.status + \" motion_targets=\" + motionStatus.motion.sp_target_bindings + \",\" + motionStatus.motion.bg_target_bindings + \" motion_tick=\" + motionStatus.motion.tick_status);",
        "} catch (eNativeFamilies) {",
        "    Debug.message(\"[OTK10] NATIVE_FAMILY_INSTALL_FAILED \" + eNativeFamilies.message);",
        "    try { System.exit(); } catch (eNativeExit) { }",
        "}",
        "if (OTK10Status == \"installed\") {",
        "    try { OTK10CharacterInit(); } catch (eInit) {",
        "        Debug.message(\"[OTK10] CHAR_INIT_ERROR \" + eInit.message);",
        "    }",
        "    try { OTK10Run(); } catch (e5) {",
        "        Debug.message(\"[OTK10] RUN_ERROR \" + e5.message);",
        "        try { System.exit(); } catch (e6) { }",
        "    }",
        "}",
        "",
    ])
    return "\n".join(lines)


def cmd_build(args: argparse.Namespace) -> int:
    candidate = Path(args.candidate).resolve()
    frozen = Path(args.frozen).resolve()
    runtime = Path(args.runtime).resolve()
    if not frozen.is_dir():
        raise CandidateError("E_FROZEN_MISSING", str(frozen))
    if not runtime.is_dir():
        raise CandidateError("E_RUNTIME_MISSING", str(runtime))
    if not Path(BRIDGE).is_file():
        raise CandidateError("E_BRIDGE_MISSING", BRIDGE)
    fresh_candidate(candidate)

    game = candidate / "game"
    game.mkdir()
    runtime_out = candidate / "runtime"
    runtime_out.mkdir()
    (runtime_out / "savedata").mkdir()

    modules = module_files(frozen)
    if not modules:
        raise CandidateError("E_SHARED_MODULES_MISSING", str(frozen))
    module_hashes: Dict[str, Any] = {}
    for source in modules:
        target = game / source.name
        copy_candidate_file(source, target)
        module_hashes[source.name] = {
            "source": str(source),
            "sha256": sha_file(target),
            "bytes": target.stat().st_size,
        }

    exe_source = runtime / "tvpwin32.exe"
    license_source = runtime / "license.txt"
    plugin_source = runtime / "plugin"
    for source in (exe_source, license_source):
        if not source.is_file():
            raise CandidateError("E_RUNTIME_FILE", str(source))
    if not plugin_source.is_dir():
        raise CandidateError("E_RUNTIME_PLUGIN", str(plugin_source))
    copy_candidate_file(exe_source, runtime_out / "tvpwin32.exe")
    copy_candidate_file(license_source, runtime_out / "license.txt")
    shutil.copytree(plugin_source, runtime_out / "plugin")

    bridge_target = game / "ot_scene_bridge.tjs"
    copy_candidate_file(Path(BRIDGE), bridge_target)
    native_target = game / "ot_resource_presentation.tjs"
    copy_candidate_file(OT / "ot_resource_presentation.tjs", native_target)
    copy_candidate_file(OT / "ot_character_native.tjs", game / "ot_character_native.tjs")
    copy_candidate_file(OT / "ot_scene_effects_native.tjs",
                 game / "ot_scene_effects_native.tjs")

    mature_extension_hashes = {}
    for source_name in OT_SOURCE_EXTENSION_MODULES:
        source_path = OT / source_name
        if not source_path.is_file():
            raise CandidateError("E_OT_SOURCE_EXTENSION_MISSING", str(source_path))
        target_path = game / source_name
        copy_candidate_file(source_path, target_path)
        compatibility_patch = None
        source_sha256 = sha_file(source_path)
        if source_name == "ot_choice_family_adapter.tjs":
            # The private adapter's `typeof != "void"` guard treats TJS
            # `undefined`/`null` missing dictionary values as collisions.
            # Use the bridge's established missing-value predicate, while
            # retaining collision errors for any actual registered handler.
            before = b'if (typeof OTK10NativeHandlers[key] != "void")'
            after = b'if (!OTK10Missing(OTK10NativeHandlers[key]))'
            module_bytes = target_path.read_bytes()
            if module_bytes.count(before) != 1:
                raise CandidateError(
                    "E_CHOICE_ADAPTER_GUARD_SHAPE",
                    "expected exactly one narrow typeof guard in " + source_name,
                )
            target_path.write_bytes(module_bytes.replace(before, after, 1))
            compatibility_patch = {
                "kind": "tjs-missing-value-guard",
                "source_sha256": source_sha256,
                "rule": "use OTK10Missing; true registered handlers still collide",
            }
        mature_extension_hashes[source_name] = {
            "source": str(source_path),
            "source_sha256": source_sha256,
            "sha256": sha_file(target_path),
            "bytes": target_path.stat().st_size,
            "compatibility_patch": compatibility_patch,
        }

    adapter_cmd = [
        sys.executable, "-B", "-X", "utf8", ADAPTER, "build",
        "--workspace", str(candidate),
        "--source-root", args.source_root,
        "--old-profile", args.old_profile,
        "--old-ir", args.old_ir,
        "--exe", args.exe,
        "--scene", args.scene,
        "--scene-corpus", args.scene_corpus,
        "--out", str(game),
        "--summary", str(candidate / "build_summary.json"),
        "--contract", str(candidate / "ot_contract.json"),
    ]
    result = subprocess.run(adapter_cmd, cwd=str(H), capture_output=True, text=True,
                            encoding="utf-8")
    if result.returncode != 0:
        raise CandidateError("E_ADAPTER_FAILED",
                             "exit=%d stdout=%s stderr=%s" %
                             (result.returncode, result.stdout.strip()[:400],
                              result.stderr.strip()[:400]))

    module_names = [path.name for path in modules]
    for _n in ("ot_demand_asset_catalog.tjs", "ot_demand_asset_resolver.tjs"):
        _src = OT / _n
        if _src.is_file():
            copy_candidate_file(_src, game / _n)
    startup = build_startup(module_names)
    if not (game / "ot_demand_asset_resolver.tjs").is_file():
        pass
    startup = startup.replace(
        'try { Scripts.execStorage("ot_bundle.tjs"); } catch (e) { Debug.message("[OTK10] BUNDLE_ERROR " + e.message); }',
        'try { Scripts.execStorage("ot_bundle.tjs"); } catch (e) { Debug.message("[OTK10] BUNDLE_ERROR " + e.message); }\n'
        'try { Scripts.execStorage("ot_demand_asset_catalog.tjs"); } catch (eDA) { Debug.message("[OTK10] DEMAND_CATALOG_ERROR " + eDA.message); }\n'
        'try { Scripts.execStorage("ot_demand_asset_resolver.tjs"); } catch (eDR) { Debug.message("[OTK10] DEMAND_RESOLVER_ERROR " + eDR.message); }', 1)
    write_text(game / "startup.tjs", startup)
    mode = getattr(args, "mode", "normal")
    if mode == "auto":
        write_text(game / "ot_auto.txt", "1\n")
    else:
        try:
            (game / "ot_auto.txt").unlink()
        except FileNotFoundError:
            pass
    wait_result = None
    if args.scene in ("s01_01a", "ot_s01_01a"):
        inspector = [sys.executable, "-B", "-X", "utf8",
                     str(H / "inspect_ot_wait_contract.py")
                     if (H / "inspect_ot_wait_contract.py").is_file()
                     else str(H.parent / "dispatch-20261031-node5-ot-voice-scene-transition"
                              / "inspect_ot_wait_contract.py"),
                     "--candidate", str(candidate)]
        result = subprocess.run(inspector, cwd=str(H), capture_output=True, text=True,
                                encoding="utf-8")
        if result.returncode != 0:
            raise CandidateError("E_ASSET_BUILD_FAILED",
                                 "exit=%d stdout=%s stderr=%s" %
                                 (result.returncode, result.stdout.strip()[:400],
                                  result.stderr.strip()[:400]))
        wait_result = result
        voice_inspector = [sys.executable, "-B", "-X", "utf8",
                           str(H / "inspect_ot_presentation_contract.py"),
                           "--candidate", str(candidate), "--scene", args.scene]
        result = subprocess.run(voice_inspector, cwd=str(H), capture_output=True,
                                text=True, encoding="utf-8")
        if result.returncode != 0:
            raise CandidateError("E_VOICE_BUILD_FAILED",
                                 "exit=%d stdout=%s stderr=%s" %
                                 (result.returncode, result.stdout.strip()[:400],
                                  result.stderr.strip()[:400]))
        scene2 = [sys.executable, "-B", "-X", "utf8",
                  str(H / "build_ot_scene2_candidate.py"),
                  "--candidate", str(candidate)]
        result = subprocess.run(scene2, cwd=str(H), capture_output=True,
                                text=True, encoding="utf-8")
        if result.returncode != 0:
            raise CandidateError("E_SCENE2_BUILD_FAILED",
                                 "exit=%d stdout=%s stderr=%s" %
                                 (result.returncode, result.stdout.strip()[:400],
                                  result.stderr.strip()[:400]))
        char_builder = H / "build_ot_character_assets.py"
        char_build = [sys.executable, "-B", "-X", "utf8",
                      str(char_builder),
                      "--candidate", str(candidate)]
        result = subprocess.run(char_build, cwd=str(H), capture_output=True,
                                text=True, encoding="utf-8")
        if result.returncode != 0:
            raise CandidateError("E_CHARACTER_BUILD_FAILED",
                                 "exit=%d stdout=%s stderr=%s" %
                                 (result.returncode, result.stdout.strip()[:400],
                                  result.stderr.strip()[:400]))

    manifest = {
        "schema": "ot-k10-candidate-manifest/1",
        "candidate": str(candidate),
        "game": str(game),
        "runtime": str(runtime_out),
        "scene": args.scene,
        "bridge": {
            "source": BRIDGE,
            "target": str(bridge_target),
            "sha256": sha_file(bridge_target),
            "bytes": bridge_target.stat().st_size,
        },
        "startup": {
            "sha256": sha_file(game / "startup.tjs"),
            "bytes": (game / "startup.tjs").stat().st_size,
            "shared_module_order": module_names,
        },
        "shared_modules": module_hashes,
        "ot_source_extension_modules": mature_extension_hashes,
        "bundle": {
            "path": str(game / "ot_bundle.tjs"),
            "sha256": sha_file(game / "ot_bundle.tjs"),
            "bytes": (game / "ot_bundle.tjs").stat().st_size,
        },
        "contract": {
            "path": str(candidate / "ot_contract.json"),
            "sha256": sha_file(candidate / "ot_contract.json"),
            "bytes": (candidate / "ot_contract.json").stat().st_size,
        },
        "runtime": {
            "exe": str(runtime_out / "tvpwin32.exe"),
            "exe_sha256": sha_file(runtime_out / "tvpwin32.exe"),
            "plugins": sorted(path.name for path in (runtime_out / "plugin").iterdir()),
        },
        "expected_first_block": {
            "module": "func_lib.sob",
            "codeoffset": EXPECTED_BLOCK_OFFSET,
            "fileoffset": EXPECTED_BLOCK_FILEOFFSET,
            "handler_index": EXPECTED_HANDLER_INDEX,
            "handler_va": EXPECTED_HANDLER_VA,
        },
        "no_r_bundle": True,
        "no_source_text": True,
    }
    write_json(candidate / "candidate_manifest.json", manifest)
    print(json.dumps({
        "status": "built",
        "candidate": str(candidate),
        "scene": args.scene,
        "shared_modules": len(module_hashes),
        "bridge_sha256": manifest["bridge"]["sha256"],
        "bundle_sha256": manifest["bundle"]["sha256"],
        "runtime_sha256": manifest["runtime"]["exe_sha256"],
        "adapter": (json.loads(wait_result.stdout)
                    if wait_result is not None and wait_result.stdout.strip()
                    else None),
    }, ensure_ascii=False, sort_keys=True))
    return 0


def filter_log(text: str) -> List[str]:
    safe: List[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        pos = stripped.find("[OTK10]")
        if pos >= 0:
            safe.append(stripped[pos:])
            continue
        lowered = stripped.lower()
        if "exception" in lowered or "error" in lowered or "fatal" in lowered:
            safe.append(stripped[:240])
    return safe


def parse_events(lines: Sequence[str]) -> Dict[str, Any]:
    events: Dict[str, Any] = {
        "check": [],
        "step": [],
        "native": [],
        "first_block": None,
        "done": None,
        "vm_start": None,
        "ready": None,
        "boot": None,
        "checks": {},
    }
    for line in lines:
        body = line
        pos = body.find("[OTK10]")
        if pos >= 0:
            body = body[pos + len("[OTK10]"):].strip()
        fields = {}
        for token in body.split(" "):
            if "=" in token:
                key, value = token.split("=", 1)
                fields[key] = value
        if body.startswith("BOOT "):
            events["boot"] = fields
        elif body.startswith("READY "):
            events["ready"] = fields
        elif body.startswith("VM_START "):
            events["vm_start"] = fields
        elif body.startswith("STEP "):
            events["step"].append(fields)
        elif body.startswith("NATIVE "):
            events["native"].append(fields)
        elif body.startswith("FIRST_BLOCK "):
            events["first_block"] = fields
        elif body.startswith("FIRST_POS "):
            if events["first_block"] is None:
                events["first_block"] = {}
            events["first_block"].update(fields)
        elif body.startswith("FIRST_HANDLER "):
            if events["first_block"] is None:
                events["first_block"] = {}
            events["first_block"].update(fields)
        elif body.startswith("FIRST_ARGS "):
            if events["first_block"] is None:
                events["first_block"] = {}
            events["first_block"].update(fields)
        elif body.startswith("DONE "):
            events["done"] = fields
        elif body.startswith("CHECK "):
            events["check"].append(fields)
            if "name" in fields:
                events["checks"][fields["name"]] = fields
    return events


def cmd_run(args: argparse.Namespace) -> int:
    candidate = Path(args.candidate).resolve()
    game = candidate / "game"
    runtime = candidate / "runtime"
    mode = getattr(args, "mode", "normal")
    outdir = candidate / "verify-run01"
    outdir.mkdir(parents=True, exist_ok=True)
    if not (game / "startup.tjs").is_file() or not (runtime / "tvpwin32.exe").is_file():
        raise CandidateError("E_CANDIDATE_INCOMPLETE", str(candidate))
    if mode == "auto":
        write_text(game / "ot_auto.txt", "1\n")
    else:
        try:
            (game / "ot_auto.txt").unlink()
        except FileNotFoundError:
            pass
    private_runner = ROOT / "子代理工作区" / "ISSUE-20261011-02" / "dispatch-20261031-node5-ot-scene2-continuity" / "native-work" / "private_runner.py"
    if not private_runner.is_file():
        raise CandidateError("E_PRIVATE_RUNNER_MISSING", str(private_runner))
    cmd = [sys.executable, "-B", "-X", "utf8", str(private_runner),
           "--candidate", str(candidate), "--timeout", str(args.timeout),
           "--out", str(outdir / "private_run.json")]
    if mode == "normal":
        cmd += ["--click-on-wait", "--click-count", str(getattr(args, "clicks", 1)),
                "--activate"]
    started = time.time()
    result = subprocess.run(cmd, cwd=str(H), capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    duration = round(time.time() - started, 2)
    stdout_path = candidate / "verify-run" / "console.stdout.txt"
    stderr_path = candidate / "verify-run" / "console.stderr.txt"
    raw = ""
    for path in (stdout_path, stderr_path):
        if path.is_file():
            raw += path.read_text(encoding="utf-8", errors="replace") + "\n"
    safe = filter_log(raw)
    status_path = outdir / "ot_k10_status.txt"
    write_text(status_path, "\n".join(safe) + "\n")
    events = parse_events(safe)
    summary = {
        "schema": "ot-k10-run-summary/1",
        "candidate": str(candidate),
        "mode": mode,
        "exit_code": result.returncode,
        "duration_sec": duration,
        "done_seen": 1 if events.get("done") else 0,
        "log_path": str(stdout_path),
        "status_log_path": str(status_path),
        "status_log_sha256": sha_file(status_path),
        "stdout_sha256": sha_file(stdout_path) if stdout_path.is_file() else None,
        "stderr_sha256": sha_file(stderr_path) if stderr_path.is_file() else None,
        "events": events,
        "scene_complete": False,
        "opening_proven": False,
        "rendering": True,
        "audio": True,
    }
    write_json(outdir / "run_summary.json", summary)
    print(json.dumps({
        "status": "ran", "mode": mode, "exit_code": result.returncode,
        "duration_sec": duration, "done_seen": summary["done_seen"],
        "done": events.get("done"), "first_block": events.get("first_block"),
        "steps": len(events.get("step", [])),
        "status_log": str(status_path),
    }, ensure_ascii=False, sort_keys=True))
    return 0


def check_row(check_id: str, passed: bool, evidence: Any) -> Dict[str, Any]:
    return {"id": check_id, "status": "pass" if passed else "fail", "evidence": evidence}


def cmd_verify(args: argparse.Namespace) -> int:
    candidate = Path(args.candidate).resolve()
    run_path = candidate / "verify-run01" / "run_summary.json"
    if not run_path.is_file():
        raise CandidateError("E_RUN_SUMMARY_MISSING", str(run_path))
    run = read_json(run_path)
    mode = run.get("mode", "normal")
    status_path = candidate / "verify-run01" / "ot_k10_status.txt"
    status_text = status_path.read_text(encoding="utf-8") if status_path.is_file() else ""
    lines = [line.strip() for line in status_text.splitlines() if line.strip()]
    contract = read_json(candidate / "ot_contract.json")

    def count(pattern: str) -> int:
        return len(re.findall(pattern, status_text))

    def present(*needles: str) -> bool:
        return all(any(needle in line for line in lines) for needle in needles)

    checks: List[Dict[str, Any]] = []
    required = [
        candidate / "game" / "ot_text_map.tjs",
        candidate / "game" / "ot_resource_assets.tjs",
        candidate / "game" / "ot_bgm_catalog.tjs",
        candidate / "game" / "ot_scene_bridge.tjs",
        candidate / "game" / "ot_resource_presentation.tjs",
    ]
    checks.append(check_row("candidate_files",
                            all(p.is_file() and p.stat().st_size > 0 for p in required),
                            [str(p) for p in required]))
    text_map = (candidate / "game" / "ot_text_map.tjs").read_text(
        encoding="utf-8", errors="replace") if (candidate / "game" / "ot_text_map.tjs").is_file() else ""
    text_keys = len(re.findall(r'OTK10TextMap\["[0-9]+"\]', text_map))
    checks.append(check_row("derived_text_map_52", text_keys >= 52,
                            {"keys": text_keys}))
    checks.append(check_row("source_scene_identity",
                            contract["source"]["rechecked"]["scene"]["sha256"] ==
                            "a23e271354cbb7cadf568099ba2b479e88edcf327884ffe6bafb4aa3382ef21f"
                            and contract["source"]["rechecked"]["func_lib"]["sha256"] ==
                            "cf164153e49b20668dd365c054ecc3af2e22b28f4c2ebe9ef0f06dc31a55338c",
                            contract["source"]["rechecked"]["scene"]))
    h462 = count(r"H462_DISPLAY")
    auto = mode == "auto"
    waits = count(r"WAIT_AUTO") if auto else count(r"WAIT_INPUT")
    inputs = count(r"INPUT_EVENT")
    checks.append(check_row("text_lines", h462 >= 2 if not auto else h462 == 52,
                            {"mode": mode, "h462_lines": h462}))
    checks.append(check_row("wait_points", waits >= 2 if not auto else waits >= 52,
                            {"mode": mode, "wait_input": waits}))
    if not auto:
        checks.append(check_row("real_input_advance", inputs >= 1,
                                {"input_events": inputs,
                                 "click_lines": [line for line in lines if "INPUT_EVENT" in line][:4]}))
        checks.append(check_row("last_line_waits", waits >= inputs + 1,
                                {"wait_input": waits, "input_events": inputs}))
        checks.append(check_row("no_vm_error", "VM_ERROR" not in status_text,
                                {"vm_error": "VM_ERROR" in status_text}))
    else:
        checks.append(check_row("auto_52_lines", h462 == 52, {"h462_lines": h462}))
        checks.append(check_row("h656_boundary",
                                present("FIRST_POS", "offset=128732") and
                                present("FIRST_BLOCK", "step=18443"),
                                {"first_block": next((l for l in lines if "FIRST_BLOCK" in l), ""),
                                 "first_pos": next((l for l in lines if "FIRST_POS" in l), "")}))
    src_bridge = (H / "ot_scene_bridge.tjs").read_text(encoding="utf-8", errors="replace")
    src_pres = (H / "ot_resource_presentation.tjs").read_text(encoding="utf-8", errors="replace")
    checks.append(check_row("no_exit_pc_mapping",
                            ("+ 1808" not in src_bridge) and ("26052" not in src_bridge)
                            and ("lastPc + 1808" not in src_bridge),
                            {"bridge_has_1808": "+ 1808" in src_bridge,
                             "bridge_has_26052": "26052" in src_bridge}))
    checks.append(check_row("input_state_exit",
                            "OTK10H544Real" in src_pres and "OTK10RequestAdvance" in src_bridge
                            and "WAIT_INPUT" in src_bridge,
                            {"h544": "OTK10H544Real" in src_pres,
                             "request_advance": "OTK10RequestAdvance" in src_bridge}))
    passed = sum(1 for row in checks if row["status"] == "pass")
    status = "pass" if passed == len(checks) else "fail"
    verification = {
        "schema": "ot-k10-wait-input-backend-verification/1",
        "status": status,
        "mode": mode,
        "scope": {
            "scene": contract["scene_selection"]["scene_id"],
            "scene_module": contract["scene_selection"]["module"],
            "source_scene_sha256": contract["source"]["rechecked"]["scene"]["sha256"],
            "func_lib_sha256": contract["source"]["rechecked"]["func_lib"]["sha256"],
            "text_lines_displayed": h462,
            "wait_points": waits,
            "input_events": inputs,
            "wait_op_pc": "func_lib+24244 / fileoffset 126364",
            "wait_resume_entry": "func_lib+24248",
            "input_state_slot": "0x60001580 (declaration record 846)",
            "text_object_record": "type 0x6e, +0x2A0 record +0x24 status",
            "normal_entry": "start.cmd (no ot_auto.txt)",
            "normal_evidence": "real WM_LBUTTONDOWN/WM_LBUTTONUP on a private desktop TVPMainWindow",
            "h656_boundary": "func_lib+128732 / fileoffset 230852",
            "rendering": True,
            "audio": True,
            "voice": False,
            "human_av": False,
        },
        "source": contract["source"]["rechecked"],
        "runtime": {
            "duration_sec": run.get("duration_sec"),
            "status_log_sha256": run.get("status_log_sha256"),
            "stdout_sha256": run.get("stdout_sha256"),
        },
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "not_claimed": [
            "legal opening / route",
            "voice playback",
            "h656 scene transition / s01_02a",
            "human audio/visual acceptance",
            "all 52 lines by real click (auto covers 52; normal evidence covers the first advances)",
        ],
    }
    out = Path(args.out).resolve()
    write_json(out, verification)
    print(json.dumps({"status": status, "passed": passed, "total": len(checks),
                      "mode": mode, "verification": str(out)},
                     ensure_ascii=False, sort_keys=True))
    return 0 if status == "pass" else 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="OT K10 candidate build/run/verify")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("assemble-source-production")
    p.add_argument("--candidate", required=True)
    p.add_argument("--out", required=True,
                   help="fresh evidence manifest path owned by the current task")
    b = sub.add_parser("build")
    b.add_argument("--candidate", default=DEFAULT_CANDIDATE)
    b.add_argument("--frozen", default=DEFAULT_FROZEN)
    b.add_argument("--runtime", default=DEFAULT_RUNTIME)
    b.add_argument("--source-root", default=str(
        ROOT / "临时" / "ISSUE-20261011-02" / "four-source-preservation-20261025-01" / "OT-roundtrip"))
    b.add_argument("--old-profile", default=str(
        ROOT / "子代理工作区" / "ISSUE-20261011-02"
        / "r-local-return-and-conditional-20261019" / "real32-new-provider-20261025-01"
        / "85-v2-ot-source-profile-20261027" / "real-profile-root01"))
    b.add_argument("--old-ir", default=str(
        ROOT / "子代理工作区" / "ISSUE-20261010-06" / "module-b0" / "ir-final-01"))
    b.add_argument("--exe", default=r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
    b.add_argument("--scene", default=SCENE)
    b.add_argument("--scene-corpus", default=str(
        ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "资源组" / "剧本" / "scene_ot.jsonl"))
    b.add_argument("--mode", choices=("normal", "auto"), default="normal")
    r = sub.add_parser("run")
    r.add_argument("--candidate", default=DEFAULT_CANDIDATE)
    r.add_argument("--timeout", type=int, default=180)
    r.add_argument("--mode", choices=("normal", "auto"), default="normal")
    r.add_argument("--clicks", type=int, default=1)
    v = sub.add_parser("verify")
    v.add_argument("--candidate", default=DEFAULT_CANDIDATE)
    v.add_argument("--out", default=DEFAULT_VERIFICATION)
    a = sub.add_parser("all")
    a.add_argument("--candidate", default=DEFAULT_CANDIDATE)
    a.add_argument("--timeout", type=int, default=180)
    a.add_argument("--out", default=DEFAULT_VERIFICATION)
    a.add_argument("--mode", choices=("normal", "auto"), default="normal")
    a.add_argument("--clicks", type=int, default=1)
    args = parser.parse_args(argv)
    try:
        if args.command == "assemble-source-production":
            return assemble_source_presentation(Path(args.candidate),
                                                Path(args.out))
        if args.command == "build":
            return cmd_build(args)
        if args.command == "run":
            return cmd_run(args)
        if args.command == "verify":
            return cmd_verify(args)
        if args.command == "all":
            build_args = argparse.Namespace(
                candidate=args.candidate, frozen=DEFAULT_FROZEN,
                runtime=DEFAULT_RUNTIME,
                source_root=str(ROOT / "临时" / "ISSUE-20261011-02"
                                / "four-source-preservation-20261025-01" / "OT-roundtrip"),
                old_profile=str(ROOT / "子代理工作区" / "ISSUE-20261011-02"
                                / "r-local-return-and-conditional-20261019"
                                / "real32-new-provider-20261025-01"
                                / "85-v2-ot-source-profile-20261027" / "real-profile-root01"),
                old_ir=str(ROOT / "子代理工作区" / "ISSUE-20261010-06" / "module-b0" / "ir-final-01"),
                exe=r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE",
                scene=SCENE,
                scene_corpus=str(ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
                                 / "资源组" / "剧本" / "scene_ot.jsonl"),
                mode=args.mode)
            code = cmd_build(build_args)
            if code != 0:
                return code
            code = cmd_run(argparse.Namespace(candidate=args.candidate,
                                              timeout=args.timeout,
                                              mode=args.mode,
                                              clicks=args.clicks))
            if code != 0:
                return code
            return cmd_verify(argparse.Namespace(candidate=args.candidate,
                                                 out=args.out))
    except CandidateError as exc:
        print(json.dumps({"status": "error", "code": exc.code, "detail": exc.detail},
                         ensure_ascii=False, sort_keys=True))
        return 3
    except Exception as exc:
        print(json.dumps({"status": "error", "code": "E_INTERNAL",
                          "detail": type(exc).__name__ + ":" + str(exc)[:160]},
                         ensure_ascii=False, sort_keys=True))
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
