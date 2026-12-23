#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Thin, resumable batch entry for OT / OTA / OTV / OTR scene units.

The unit denominator is the existing script/scene-unit index, not every library
or system file: OT 388, OTA 172, OTV 463, OTR 418 = 1,441.  This tool only
enumerates existing manifests/catalogs and consumes already-produced handoffs;
it never starts a game, TVP, GUI, ffmpeg or capture process and never reads
dialogue text into its reports.

Commands:
  enumerate   build input-index.json, job-state.json, batch-results.* and
              blocker-groups.json; reuses state rows whose input SHA is stable
  check       re-hash inputs and report stale/unprocessed units
  plan        rebuild owner-packages.json from the current state
  consume      incrementally consume a four-version-mature-inputs/1 manifest:
              current readiness reports + owner deltas + actual owner receipts;
              writes mature-consumption/queue/owner-receipts/next-actions
  next        print the next legal owner actions from queue.json; never starts
              a game and never rewrites evidence
  queue       print queue counts / filtered items
  status      print the recoverable state summary

All writes go to --state-dir (default: this tool's caller-supplied private
dispatch directory is not assumed; the default below is the thread-140 private
directory for compatibility).  The tool is a consumer/queue builder, not a
scheduler: it registers recipes, commands and evidence, and leaves execution to
the owning thread.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter, OrderedDict
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(r"E:\ZCode Workspace\Galgame")
G = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
GT = G / "编程组" / "工具"
OT_DIR = G / "编程组" / "原作忠实层" / "OT"
OTA_DIR = G / "编程组" / "原作忠实层" / "OTA"
OTV_DIR = G / "编程组" / "原作忠实层" / "OTV"
ISSUE = ROOT / "子代理工作区" / "ISSUE-20261011-02"
D_BORROW = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02")
D_TEMP = Path(r"D:\E盘暂存\codex借用\临时")
HERE = Path(r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02\dispatch-20261103-thread140-batch-scene")
THREAD150 = ISSUE / "dispatch-20261103-thread150-incremental-runtime-batch"
DEFAULT_MATURE_MANIFEST = THREAD150 / "mature-inputs.json"
DEFAULT_BASELINE_STATE = HERE / "job-state.json"

OT_MANIFEST = ISSUE / "dispatch-20261031-node6-ot-bulk" / "batch_manifest.json"
OTA_MANIFEST = ISSUE / "dispatch-20261031-node6-ota-bulk" / "batch_manifest.json"
OTV_INDEX = OTV_DIR / "runtime_scene_index.json"
OTR_MANIFEST = ROOT / "临时" / "r-full-scene-bundles-20261028-01" / "batch_manifest.json"
BASELINE = HERE / "batch-results.json"

OTV_PACKAGE = D_BORROW / "apeiria-thread-122-otv-control-resource-production" / "输出" / "runtime-dict-contract-04" / "package"
OTV_PROJECTION = D_BORROW / "apeiria-thread-122-otv-control-resource-production" / "输出" / "runtime-dict-contract-04" / "projection" / "runtime-index.json"
OTV_OLD_LOG = D_BORROW / "dispatch-20261031-node5-otv-batch-runtime-integration" / "verify-run" / "runtime33-final.log"
OTV_121_LOG = D_BORROW / "apeiria-thread-121-otv-e-option1" / "输出树" / "run" / "f2-body-audio-20261103" / "instance" / "savedata" / "krkr.console.log"
OTV_SCENE_ROOT = D_BORROW / "dispatch-20261101-node5-otv-all-supported-scene-library" / "scene-library" / "all463" / "scenes"
READINESS_R = ISSUE / "dispatch-20261103-thread117-r-batch-readiness" / "current-readiness.json"
READINESS_OT_OTA = ISSUE / "dispatch-20261103-thread139-ot-ota-batch-readiness" / "runs" / "run-001" / "current-readiness.json"
READINESS_OTV = ISSUE / "dispatch-20261103-apeiria-thread-120-current-readiness" / "decoupled-input-02" / "current-readiness.json"
OTV_TOOL = GT / "run_otv_continuous_scene.py"
OTV_CANDIDATE_121 = (D_BORROW / "apeiria-thread-121-otv-e-option1" / "输出树" / "run"
                     / "option1-map-image-fix-20261102-0721" / "candidate")

D58_TABLE = D_TEMP / "ota-audio-completion-production-20261101-58" / "candidate" / "game" / "ota_object_resource_data.tjs"
G_R_EVENT = G / "编程组" / "原作忠实层" / "R" / "r_scene_system_event_control_native.tjs"
G_R_PRODUCT = G / "编程组" / "原作忠实层" / "R" / "r_scene_product_session.tjs"
G_R_INPUT = G / "编程组" / "原作忠实层" / "R" / "r_scene_system_input_continuation.tjs"
G_OT_RES = OT_DIR / "ot_resource_assets.tjs"
G_OTV_FRONTEND = OTV_DIR / "otv_task_scene_frontend.tjs"
G_OTV_BUILDER = GT / "build_otv_scene_candidate.py"

OWNER_DOMAIN = {
    "node3/117": "R 公共输入/产品会话（110/117）",
    "node6/130": "OT 场景系统与后继（130）",
    "node6/131": "OTA 真实返回/资源表（131）",
    "node5/120": "OTV 正式前端/连续宿主（唯一 writer）",
    "node5/121": "OTV 场景 driver/F2 实证",
    "node5/122": "OTV 控制资源 map producer",
    "node5/123": "OTV 角色/优先级/效果语义",
    "node5/124": "OTV 转场/场景名语义",
}

OTV_SEMANTIC_TASKS = {
    "SpritePriority": "node5/123",
    "CharacterPriority": "node5/123",
    "CharacterStop": "node5/123",
    "SetSceneName": "node5/124",
}

OWNER_FILES = {
    "node3/117": [
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/R/r_scene_audio_resolver.tjs",
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/R/r_scene_system_event_control_native.tjs",
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/R/r_scene_product_session.tjs",
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/R/r_scene_system_input_continuation.tjs",
    ],
    "node3/110": [
        "D:/E盘暂存/codex借用/子代理工作区/ISSUE-20261011-02/dispatch-20261102-node3-r-firstscene-av-repair/run_first_scene_av.py",
    ],
    "node6/130": [
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/OT/ot_resource_assets.tjs",
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/OT/ot_bulk_scene_catalog.tjs",
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/OT/ot_source_scene_continuation_native.tjs",
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/run_ot_scene_candidate.py",
    ],
    "node6/131": [
        "D:/E盘暂存/codex借用/临时/ota-audio-completion-production-20261101-58/candidate/game/ota_object_resource_data.tjs",
        "D:/E盘暂存/codex借用/临时/ota-audio-completion-production-20261101-58/candidate/game/ota_object_action_adapter.tjs",
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/ota_bulk_pipeline.py",
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/ota_bulk_adapter.py",
    ],
    "node5/120": [
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/OTV/otv_task_scene_frontend.tjs",
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/build_otv_scene_candidate.py",
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/run_otv_continuous_scene.py",
    ],
    "node5/121": [
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/run_otv_continuous_scene.py",
    ],
    "node5/122": [
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/build_otv_control_resource_maps.py",
        "D:/E盘暂存/codex借用/ISSUE-20261011-02/apeiria-thread-122-otv-control-resource-production/输出/runtime-dict-contract-04/package/otv_control_resource_map/index.tjs",
    ],
    "node5/123": [
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/OTV/otv_task_scene_frontend.tjs",
    ],
    "node5/124": [
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/OTV/otv_task_scene_frontend.tjs",
    ],
}

OWNER_DEPENDS = {
    "CAPABILITY_UNIMPLEMENTED:CharacterPriority": ["node5/120 file writer"],
    "CAPABILITY_UNIMPLEMENTED:CharacterStop": ["node5/120 file writer"],
    "CAPABILITY_UNIMPLEMENTED:SetSceneName": ["node5/120 file writer"],
    "CAPABILITY_UNIMPLEMENTED:SpritePriority": ["node5/120 file writer"],
    "ENTRY_UNPROVEN": ["node5/120"],
    "RESOURCE_BINDING_UNCLOSED": ["node5/122"],
    "RESOURCE_MISSING_FILE": ["node5/122"],
    "RESOURCE_SEMANTIC_DEPENDENCY": ["node5/122"],
    "CONTROL_EDGE_UNRESOLVED": ["node5/122"],
}

IMPLEMENTATION_NEED = {
    "R_AUDIO_RESOLVER_STRING_REPLACE": "consume_private_fix_formally",
    "R_AUDIO_VOICE_CATALOG_FORMAL_SE_ONLY": "voice_catalog_formal_consume",
    "R_INPUT_CALLBACK_ORIG_SCOPE": "consume_private_fix_retest",
    "R_RES_PIC_BG06_BG07_BASE_FRAME_UNPROVEN": "resource_frame_probe",
    "R_CAP_HIGH_NATIVE_TABLE_FALLBACK_UNPROVEN": "capability_evidence",
    "R_CAP_LOW_RECORD_DYNAMIC_HANDLER_UNPROVEN": "capability_evidence",
    "R_CAP_RUNTIME_RECORD_UNVERIFIED": "capability_evidence",
    "R_RUNTIME_NOT_RUN": "runtime_verify",
    "R_RUNTIME_PARTIAL_FIRST_SCENE": "runtime_verify",
    "R_RUNTIME_HUMAN_AV_NOT_RUN": "human_av_not_code",
    "R_RUNTIME_NATURAL_BOUNDARY_NOT_REACHED": "runtime_boundary_verify",
    "native_support_gap": "implement_native_handler",
    "static_operand_unknown": "semantic_unproven",
    "resource_unmapped": "resource_prep",
    "runtime_not_run": "runtime_verify",
    "ota_structural_invalid_tob": "source_invalid_no_fix",
    "ota_native_abi_unbound": "implement_native_abi",
    "no_verified_skip_state": "runtime_skip_state_verify",
    "local_cache_partial": "resource_cache_info",
    "CAPABILITY_UNIMPLEMENTED:CharacterPriority": "implement_task_family",
    "CAPABILITY_UNIMPLEMENTED:CharacterStop": "implement_task_family",
    "CAPABILITY_UNIMPLEMENTED:SetSceneName": "implement_task_family",
    "CAPABILITY_UNIMPLEMENTED:SpritePriority": "implement_task_family",
    "CONTROL_EDGE_UNRESOLVED": "control_semantics",
    "ENTRY_UNPROVEN": "entry_initial_state_verify",
    "RESOURCE_BINDING_UNCLOSED": "resource_binding",
    "RESOURCE_MISSING_FILE": "resource_prepare_one",
    "RESOURCE_SEMANTIC_DEPENDENCY": "semantic_resource_evidence",
}

OLD_GAP_RECONCILIATION = [
    {"old_group": "OTV_UNKNOWN_TASK_FAMILY:Jump_Tag/SpriteQuake/FlagSwitch_Tag/BacklogMessage/MessageSwitch_Tag",
     "old_count": 171, "old_owner": "历史 122/123/126/127",
     "current": "52C5 frontend handles these five families; not a current gap",
     "current_owner": "node5/120", "status": "fixed_pending_batch_consume"},
    {"old_group": "OTV_UNKNOWN_TASK_FAMILY:SpritePriority/CharacterPriority/CharacterStop/SetSceneName",
     "old_count": 50, "old_owner": "历史 127/126",
     "current": "source check shows SpritePriority/CharacterPriority/CharacterStop/SetSceneName absent",
     "current_owner": "node5/123 / node5/124", "status": "still_current_semantic_gap"},
    {"old_group": "OTV_UNSUPPORTED_MOVIE", "old_count": 12, "old_owner": "历史 44",
     "current": "52C5 handles MoviePlay and MovieStop; removed from current blocker set",
     "current_owner": "node5/120", "status": "fixed_pending_batch_consume"},
    {"old_group": "OTA_SCENE_RUNNER_ABSENT", "old_count": 171, "old_owner": "历史 39",
     "current": "run24 table/action load passed; advanced to unbound 0x41A810 ABI",
     "current_owner": "node6/131", "status": "advanced_to_runtime_blocker"},
    {"old_group": "OTV_RESOURCE_CHARACTER + OTV_RESOURCE_MEDIA", "old_count": 234, "old_owner": "历史 131/120",
     "current": "resource producer package current; 422 scenes still have resource_partial overlap",
     "current_owner": "node5/122", "status": "resource_prep_current"},
    {"old_group": "OT_BATCH_RUNNER_ABSENT", "old_count": 388, "old_owner": "历史 40",
     "current": "388 bundles current; no public multi-scene host; s01_02b ready unarmed",
     "current_owner": "node6/130", "status": "capability_gap_owner_reassigned"},
    {"old_group": "R_BATCH_SCENE_ENTRY_ABSENT", "old_count": 417, "old_owner": "历史 117",
     "current": "no public multi-scene host; run32 only one visible 9203 successor frame",
     "current_owner": "node3/117", "status": "capability_gap_current"},
    {"old_group": "R_INPUT_CONTINUATION_UNRESOLVED", "old_count": 1, "old_owner": "历史 117",
     "current": "117 D8B/5B5 current; run32 input global-holder fix untested",
     "current_owner": "node3/117", "status": "fixed_source_pending_retest"},
    {"old_group": "OTV_ENTRY_UNPROVEN", "old_count": 2, "old_owner": "历史 120",
     "current": "7 non-main-component scenes remain resource-ready but entry-unproven",
     "current_owner": "node5/120", "status": "entry_unproven_current"},
    {"old_group": "OTV_SCENE_NOT_REACHED / OTA_SOURCE_HEADER_INVALID", "old_count": 2, "old_owner": "历史 121/39",
     "current": "M09 path not current; sr.tob still header-invalid",
     "current_owner": "node5/121 / node6/131", "status": "unchanged_or_partial"},
]

OWNER_EVIDENCE = (
    ("node3/117", "R waiting input handoff", ISSUE / "dispatch-20261102-node3-current-production-intake" / "117-waiting-input-timing-04" / "handoff.md", "30/30 selfcheck; D8B getter + 5B5 waiting poll"),
    ("node3/117", "R waiting input freeze", ISSUE / "dispatch-20261102-node3-current-production-intake" / "117-waiting-input-timing-04" / "freeze.json", "source-level fix frozen"),
    ("node3/110", "R run32 visible body", D_BORROW / "子代理工作区" / "ISSUE-20261011-02" / "dispatch-20261102-node3-r-firstscene-av-repair" / "receipt-run32.json", "run32 visible classroom frame; 50/52 voice; input fix untested"),
    ("node6/131", "OTA input-waiting 24", ISSUE / "dispatch-20261101-thread131-ota-real-return" / "diagnostics11" / "input-waiting-consumption-24.json", "table load/action passed; ABI 0x41A810; actual903 false"),
    ("node6/130", "OT upstream139 consumption", ISSUE / "dispatch-20261101-thread130-ot-system-successor" / "successor-source-production-20261102" / "upstream139-20261103" / "consumption-receipt.json", "7 resources consumed; live-succ-10 ready unarmed"),
    ("node5/120", "OTV continuity production", ISSUE / "dispatch-20261103-apeiria-thread-120-continuity-production" / "freeze.json", "tool AA77; 41/41 offline; not launched"),
    ("node5/121", "OTV F2 body/audio", ISSUE / "dispatch-20261103-apeiria-thread-121-f2-body-audio" / "summary.json", "132 messages; natural F2->S01_03A; no ear"),
    ("node5/122", "OTV 463 contract", ISSUE / "dispatch-20261102-apeiria-thread-122-otv-control-resource-production" / "runtime-dict-contract-04" / "consumer-readiness.json", "463 scenes/1599 edges/44325 bindings; ready_for_120"),
)


def now_local() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def read_json(path: Path):
    with path.open("r", encoding="utf-8-sig") as stream:
        return json.load(stream)


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def loc(path: Path | None) -> str:
    if path is None:
        return ""
    try:
        return str(path.resolve().relative_to(ROOT))
    except (ValueError, OSError):
        return str(path)


def file_fact(path: Path) -> dict:
    return {"path": loc(path), "exists": path.is_file(),
            "bytes": path.stat().st_size if path.is_file() else 0,
            "sha256": sha256(path) if path.is_file() else ""}


def payload(path: Path | None, expected_size: int | None = None) -> tuple[bool, str]:
    if path is None:
        return False, "no payload path"
    if not path.is_file():
        return False, "missing"
    size = path.stat().st_size
    if expected_size is not None and size != expected_size:
        return False, "size %d != manifest %d" % (size, expected_size)
    return True, "present %d B" % size


def decode_log(path: Path) -> str:
    raw = path.read_bytes()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    return raw.decode("utf-8", errors="replace")


def scene_dones(path: Path) -> list[str]:
    if not path.is_file():
        return []
    text = decode_log(path)
    done = [m.group(1) for m in re.finditer(r"SCENE_DONE id=(\S+) next=(\S+)", text)]
    for match in re.finditer(r"BOUNDARY sc=(\S+) id=(\d+) next=(\S+)", text):
        if match.group(1) not in done:
            done.append(match.group(1))
    return done


def load_baseline(path: Path) -> tuple[dict, dict]:
    if not path.is_file():
        return {}, {"available": False, "reason": "baseline file missing", "path": loc(path)}
    data = read_json(path)
    schema = data.get("schema", "")
    if not str(schema).startswith("apeiria-batch-scene-results/1"):
        return {}, {"available": False, "path": loc(path), "schema": schema,
                    "reason": "baseline was overwritten by the upgraded tool; group-level reconciliation is used"}
    units = {}
    for row in data.get("rows", []):
        units[(row["version"], row["scene_id"])] = row
    return units, {"available": True, "path": loc(path),
                   "generated_at": data.get("summary", {}).get("generated_at", ""),
                   "sha256": sha256(path)}


def gate(name: str, path: Path, expected: str) -> dict:
    actual = sha256(path) if path.is_file() else ""
    return {"name": name, "path": loc(path), "expected": expected, "actual": actual,
            "ok": bool(actual) and actual.lower() == expected.lower()}


def unit(version: str, scene_id: str, unit_type: str, source: Path, source_sha: str,
         payload_path: Path | None, payload_sha: str, payload_ok: bool,
         readiness: str, runtime: str, blocker: str, detail: str, owner: str,
         evidence: str, extra: dict | None = None) -> dict:
    row = {
        "version": version,
        "scene_id": scene_id,
        "unit": unit_type,
        "source_locator": loc(source),
        "source_sha256": source_sha,
        "payload_locator": loc(payload_path),
        "payload_sha256": payload_sha,
        "payload_present": bool(payload_ok),
        "readiness": readiness,
        "runtime_status": runtime,
        "av_status": "unverified",
        "blocker_code": blocker,
        "blocker_detail": detail,
        "owner": owner,
        "owner_domain": OWNER_DOMAIN.get(owner, ""),
        "evidence": evidence,
        "input_sha": hashlib.sha256((version + ":" + scene_id + ":" + source_sha + ":" +
                                     payload_sha + ":" + blocker).encode("utf-8")).hexdigest(),
    }
    if extra:
        row.update(extra)
    return row


def collect_ot(baseline: dict) -> list[dict]:
    data = read_json(OT_MANIFEST)
    source_root = Path(data.get("source", {}).get("root", ""))
    rows = []
    for module in data.get("modules", []):
        if module.get("role") != "scene":
            continue
        sid = Path(module.get("module", "")).stem
        bundle = Path(module.get("bundle", "")) if module.get("bundle") else None
        ok, why = payload(bundle, module.get("bundle_bytes"))
        source = source_root / module.get("module", "")
        special = sid == "s01_02b"
        blocker = "OT_SCENE_READY_UNARMED" if special else "OT_MULTI_SCENE_HOST_ABSENT"
        detail = ("s01_02b 7-resource lookahead consumed; live-succ-10 ready, unarmed; no new run"
                  if special else "388 bundles built; no public multi-scene scene host")
        row = unit("OT", sid, "scene_module", OT_MANIFEST, module.get("source_sha256", ""),
                   bundle, module.get("bundle_sha256", ""), ok,
                   "structural_ready", "not_run", blocker, detail, "node6/130",
                   loc(OT_MANIFEST) + "#" + module.get("module", ""),
                   {"freshness_note": "G ot_resource_assets 6FDF...; 130 receipt current"})
        rows.append(row)
    return rows


def collect_ota(baseline: dict) -> list[dict]:
    data = read_json(OTA_MANIFEST)
    bundle_dir = Path(data.get("bundles", {}).get("dir", ""))
    source_root = Path(data.get("source_root", ""))
    rows = []
    for source in data.get("sources", []):
        if source.get("category") != "tob_source":
            continue
        sid = source.get("source_id") or Path(source.get("file", "")).stem
        storage = source.get("storage") or ""
        bundle = (bundle_dir.parent / storage) if storage else None
        if source.get("status") == "exported":
            ok, why = payload(bundle, source.get("bundle_bytes"))
            rows.append(unit(
                "OTA", sid, "tob_source", OTA_MANIFEST, source.get("sha256", ""),
                bundle, source.get("bundle_sha256", ""), ok,
                "structural_ready", "blocked_common", "OTA_NATIVE_ABI_UNBOUND_0x41A810",
                "run24 table/action loaded; offset1080 wait16; ABI 0x41A810 unbound; actual903 false",
                "node6/131", loc(OTA_MANIFEST) + "#" + source.get("file", ""),
                {"freshness_note": "D58 table B2647A; 131 consumption current"}))
        else:
            rows.append(unit(
                "OTA", sid, "tob_source", OTA_MANIFEST, source.get("sha256", ""),
                None, "", False, "static_gap", "not_run",
                "OTA_SOURCE_HEADER_INVALID",
                "sr.tob R_TOB_HEADER_INVALID; no zero-fill/no bundle",
                "node6/131", loc(OTA_MANIFEST) + "#" + source.get("file", "")))
    return rows


def collect_otv(baseline: dict) -> tuple[list[dict], dict]:
    index = read_json(OTV_INDEX)
    projection = read_json(OTV_PROJECTION) if OTV_PROJECTION.is_file() else {"scenes": []}
    package_rows = {row.get("id"): row for row in projection.get("scenes", [])}
    old_done = scene_dones(OTV_OLD_LOG)
    new_done = scene_dones(OTV_121_LOG)
    actual = OrderedDict()
    for sid in old_done:
        actual.setdefault(sid, "runtime33-final.log")
    for sid in new_done:
        actual.setdefault(sid, "121-f2-body-audio krkr.console.log")
    rows = []
    for scene in index.get("scenes", []):
        sid = scene.get("id", "")
        task = OTV_SCENE_ROOT / (sid + ".tjs")
        task_ok, why = payload(task)
        task_sha = scene.get("scene_sha256", "")
        pkg = package_rows.get(sid)
        pkg_ok = bool(pkg) and (OTV_PACKAGE / "otv_control_resource_map" / "shards" / (sid + ".tjs")).is_file()
        if sid in actual:
            rows.append(unit(
                "OTV", sid, "scene", OTV_INDEX, task_sha, task, task_sha, task_ok,
                "runtime_reached", "reached", "NONE", "",
                "node5/121" if actual[sid].startswith("121") else "node5/120",
                actual[sid], {"package_shard_present": pkg_ok}))
            continue
        task_types = set(scene.get("task_types") or [])
        semantic = sorted(task_types & set(OTV_SEMANTIC_TASKS))
        overlap = []
        if semantic:
            overlap.append("OTV_SEMANTIC_FAMILY_ABSENT")
        if scene.get("inout_type8"):
            overlap.append("OTV_TYPE8_UNSUPPORTED")
        if scene.get("resource_status") != "resource_ready":
            overlap.append("OTV_RESOURCE_PARTIAL")
        if scene.get("component") != 0:
            overlap.append("OTV_ENTRY_UNPROVEN")
        if semantic:
            owners = sorted({OTV_SEMANTIC_TASKS[t] for t in semantic})
            blocker = "OTV_SEMANTIC_FAMILY_ABSENT"
            detail = "current 52C5 frontend lacks task family: " + ",".join(semantic)
            owner = owners[0]
            readiness, runtime = "static_gap", "not_run"
        elif scene.get("inout_type8"):
            blocker = "OTV_TYPE8_UNSUPPORTED"
            detail = "Type8 remains unsupported; no fake visual"
            owner = "node5/124"
            readiness, runtime = "static_gap", "not_run"
        elif scene.get("resource_status") != "resource_ready":
            blocker = "OTV_RESOURCE_PARTIAL"
            detail = "resource_status=%s; resource producer package is current, asset subset not complete" % scene.get("resource_status")
            owner = "node5/122"
            readiness, runtime = "static_gap", "not_run"
        elif scene.get("component") != 0:
            blocker = "OTV_ENTRY_UNPROVEN"
            detail = "component=%s size=%s; non-main entry state unproven" % (scene.get("component"), scene.get("component_size"))
            owner = "node5/120"
            readiness, runtime = "static_gap", "not_run"
        elif not task_ok or not pkg_ok:
            blocker = "OTV_PAYLOAD_GAP"
            detail = "task=%s package_shard=%s" % (task_ok, pkg_ok)
            owner = "node5/120"
            readiness, runtime = "static_gap", "not_run"
        else:
            blocker = "OTV_BATCH_NOT_RUN"
            detail = "structure/current 463 package present; no actual batch run"
            owner = "node5/121"
            readiness, runtime = "structural_ready", "not_run"
        rows.append(unit(
            "OTV", sid, "scene", OTV_INDEX, task_sha, task, task_sha, task_ok,
            readiness, runtime, blocker, detail, owner, loc(OTV_INDEX),
            {"package_shard_present": pkg_ok, "overlap_blockers": overlap}))
    return rows, {
        "old_log_scenes": len(old_done), "new_log_scenes": len(new_done),
        "historical_25": list(old_done), "current_8": list(new_done),
        "actual_union": len(actual), "actual": list(actual),
        "note": "historical 25 is the archived runtime33 log, not the current runnable rate; "
                "current 8 is the 121 F2/body run; union 33 is evidence coverage only",
    }


def collect_otr(baseline: dict) -> list[dict]:
    data = read_json(OTR_MANIFEST)
    root = OTR_MANIFEST.parent
    source_root = Path(data.get("source_root", ""))
    rows = []
    for item in data.get("files", []):
        sid = Path(item.get("source", "")).stem
        bundle = root / item.get("bundle", "") / "r_scene_bundle_data.tjs"
        ok, why = payload(bundle)
        if sid == "s01_01a":
            rows.append(unit(
                "OTR", sid, "tob_source", OTR_MANIFEST, item.get("source_sha256", ""),
                bundle, "", ok, "runtime_partial", "partial",
                "R_FIRSTSCENE_INPUT_FIX_UNTESTED",
                "run32 visible classroom body/50-of-52 voice; input global-holder fix untested; natural boundary 0",
                "node3/117", "工程记录/2026-11-03_对于R真实首场画音与可见窗口闭环修复的修改.md"))
        else:
            rows.append(unit(
                "OTR", sid, "tob_source", OTR_MANIFEST, item.get("source_sha256", ""),
                bundle, "", ok, "structural_ready", "not_run",
                "R_MULTI_SCENE_HOST_ABSENT",
                "bundle exported; no public multi-scene host; scene_execution=not_run",
                "node3/117", loc(OTR_MANIFEST)))
    return rows


def resolution(old: str, new: str, actual: bool) -> str:
    if not old:
        return "baseline_missing"
    if old == new:
        return "unchanged"
    if actual and old != "NONE":
        return "old_gap_superseded_by_actual_run"
    if old == "OTV_UNKNOWN_TASK_FAMILY" and new != "OTV_SEMANTIC_FAMILY_ABSENT":
        return "old_family_fixed_by_current_52C5"
    if old == "OTV_UNSUPPORTED_MOVIE":
        return "movie_family_fixed_by_current_52C5"
    if old == "OTA_SCENE_RUNNER_ABSENT":
        return "advanced_from_runner_absence_to_native_abi"
    if old == "R_INPUT_CONTINUATION_UNRESOLVED":
        return "input_fix_in_source_pending_retest"
    if old == "OT_BATCH_RUNNER_ABSENT":
        return "owner_reassigned_capability_gap_unchanged"
    if old == "R_BATCH_SCENE_ENTRY_ABSENT":
        return "host_gap_unchanged"
    return "reclassified"


def _dim_status(value) -> str:
    if isinstance(value, dict):
        return str(value.get("status", "unknown")).lower()
    return str(value or "unknown").lower()


def _root_keys(row: dict) -> list[str]:
    return [str(key) for key in (row.get("root_causes") or [])]


def _map_owner(version: str, key: str, row: dict) -> str:
    if version == "OTR":
        if key in ("R_AUDIO_RESOLVER_STRING_REPLACE", "R_AUDIO_VOICE_CATALOG_FORMAL_SE_ONLY",
                   "R_INPUT_CALLBACK_ORIG_SCOPE", "R_RES_PIC_BG06_BG07_BASE_FRAME_UNPROVEN"):
            return "node3/117"
        if key.startswith("R_CAP_"):
            return "node3/117"
        if key.startswith("R_RUNTIME_"):
            return "node3/110"
        return "node3/117"
    if version == "OT":
        return "node6/130"
    if version == "OTA":
        return "node6/131"
    if version == "OTV":
        if key.startswith("CAPABILITY_UNIMPLEMENTED:"):
            return "node5/124" if key.endswith("SetSceneName") else "node5/123"
        if key == "CONTROL_EDGE_UNRESOLVED":
            return "node5/122"
        if key == "ENTRY_UNPROVEN":
            return "node5/120"
        if key.startswith("RESOURCE_"):
            return "node5/122"
        raw = str(row.get("owner", ""))
        return {"120": "node5/120", "122": "node5/122", "140": "node5/120"}.get(raw, "node5/120")
    return "node5/120"


def _primary_key(version: str, row: dict) -> str:
    keys = _root_keys(row)
    if not keys:
        return "NONE"
    if version == "OTR":
        for key in keys:
            if key in ("R_AUDIO_RESOLVER_STRING_REPLACE", "R_INPUT_CALLBACK_ORIG_SCOPE"):
                return key
        for key in keys:
            if key.startswith("R_CAP_"):
                return key
        for key in keys:
            if key.startswith("R_RUNTIME_"):
                return key
        return keys[0]
    if version == "OTV":
        for key in keys:
            if key.startswith("CAPABILITY_UNIMPLEMENTED:"):
                return key
        for key in keys:
            if key == "CONTROL_EDGE_UNRESOLVED":
                return key
        for key in keys:
            if key == "ENTRY_UNPROVEN":
                return key
        for key in keys:
            if key.startswith("RESOURCE_"):
                return key
        return keys[0]
    return keys[0]


def _readiness(version: str, row: dict) -> tuple[str, str]:
    s = _dim_status(row.get("structural"))
    c = _dim_status(row.get("capability"))
    r = _dim_status(row.get("resource"))
    t = _dim_status(row.get("runtime"))
    keys = _root_keys(row)
    if s not in ("ready", "present", "static_proven"):
        return "static_gap", "structural"
    if t in ("observed", "verified"):
        return "runtime_observed", "runtime"
    if t in ("ran_unverified", "partial", "runtime_partial"):
        return "runtime_partial", "runtime"
    if t in ("failed", "runtime_failed"):
        return "runtime_failed", "runtime"
    if version == "OTV":
        if c in ("partial", "unknown"):
            return "static_gap", "capability"
        if "ENTRY_UNPROVEN" in keys:
            return "entry_unproven", "entry"
        if r in ("binding_unclosed", "missing_file", "semantic_dependency"):
            return "static_gap", "resource"
        if "CONTROL_EDGE_UNRESOLVED" in keys:
            return "static_gap", "control"
        return "structural_ready", "none"
    if c in ("blocked", "unknown"):
        return "static_gap", "capability"
    if r in ("blocked", "missing_file"):
        return "static_gap", "resource"
    if r in ("unknown",):
        return "static_gap", "resource_unknown"
    if version == "OTR" and r in ("partial", "static_partial"):
        return "static_gap", "resource"
    if version == "OTA" and r == "partial":
        return "static_gap", "resource"
    if version == "OT" and r in ("partial", "resource_partial", "binding_unclosed"):
        return "static_gap", "resource"
    return "structural_ready", "none"


def _blocker_detail(version: str, key: str, row: dict, rc_lookup: dict) -> str:
    if key == "NONE":
        return ""
    rc = rc_lookup.get(key) or {}
    if rc.get("summary"):
        return str(rc["summary"])
    return "%s/%s/%s/%s" % (_dim_status(row.get("structural")), _dim_status(row.get("capability")),
                            _dim_status(row.get("resource")), _dim_status(row.get("runtime")))


def _report_unit(version: str, row: dict, report_path: Path, report_sha: str,
                 generated_at: str, scene_index: int, rc_lookup: dict) -> dict:
    sid = row.get("scene_id") or row.get("id")
    key = _primary_key(version, row)
    owner = _map_owner(version, key, row)
    readiness, dimension = _readiness(version, row)
    if readiness.startswith("runtime_"):
        if version == "OTR":
            owner = "node3/110"
        elif version == "OT":
            owner = "node6/130"
        elif version == "OTA":
            owner = "node6/131"
        elif version == "OTV":
            owner = "node5/120"
    structural = _dim_status(row.get("structural"))
    capability = _dim_status(row.get("capability"))
    resource = _dim_status(row.get("resource"))
    runtime = _dim_status(row.get("runtime"))
    keys = _root_keys(row)
    canonical = json.dumps({"v": version, "s": sid, "st": structural, "c": capability,
                            "r": resource, "t": runtime, "k": keys, "o": owner},
                           ensure_ascii=False, sort_keys=True)
    payload = row.get("source_path") or row.get("path") or ""
    return {
        "version": version,
        "scene_id": sid,
        "unit": "readiness_scene",
        "source_locator": loc(report_path) + "#scenes[%d]" % scene_index,
        "source_sha256": report_sha,
        "payload_locator": payload,
        "payload_sha256": row.get("source_sha256", "") or "",
        "payload_present": structural in ("ready", "present", "static_proven"),
        "readiness": readiness,
        "runtime_status": runtime,
        "av_status": "unverified",
        "blocker_code": key,
        "blocker_detail": _blocker_detail(version, key, row, rc_lookup),
        "owner": owner,
        "owner_domain": OWNER_DOMAIN.get(owner, ""),
        "evidence": loc(report_path),
        "input_sha": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        "structural_status": structural,
        "capability_status": capability,
        "resource_status": resource,
        "runtime_dimension": runtime,
        "readiness_dimension": dimension,
        "root_causes": keys,
        "scene_complete": False,
        "report_sha256": report_sha,
        "report_generated_at": generated_at,
        "freshness": "report:%s" % generated_at,
    }


def load_readiness_report(path: Path, expected_versions: tuple[str, ...],
                          expected_count: int) -> tuple[dict, dict]:
    data = read_json(path)
    if data.get("schema") != "apeiria.scene-readiness.v1":
        raise SystemExit("E_REPORT_SCHEMA %s %r" % (path, data.get("schema")))
    scenes = data.get("scenes") or []
    meta = {"path": loc(path), "sha256": sha256(path), "generated_at": data.get("generated_at", ""),
            "schema": data.get("schema"), "scene_count": len(scenes),
            "versions": list(expected_versions), "expected_count": expected_count,
            "ok": len(scenes) == expected_count}
    if not meta["ok"]:
        raise SystemExit("E_REPORT_COUNT %s %d != %d" % (path, len(scenes), expected_count))
    return data, meta


def _rc_lookup(data: dict) -> dict:
    return {str(rc.get("key")): rc for rc in (data.get("root_causes") or [])}


def collect_from_reports(r_path: Path = READINESS_R,
                         otota_path: Path = READINESS_OT_OTA,
                         otv_path: Path = READINESS_OTV) -> tuple[list[dict], dict]:
    r, r_meta = load_readiness_report(r_path, ("R",), 418)
    oto, oto_meta = load_readiness_report(otota_path, ("OT", "OTA"), 560)
    otv, otv_meta = load_readiness_report(otv_path, ("OTV",), 463)
    rows = []
    r_lookup = _rc_lookup(r)
    for index, scene in enumerate(r["scenes"]):
        rows.append(_report_unit("OTR", scene, r_path, r_meta["sha256"],
                                 r_meta["generated_at"], index, r_lookup))
    oto_lookup = _rc_lookup(oto)
    for index, scene in enumerate(oto["scenes"]):
        version = scene.get("version")
        if version not in ("OT", "OTA"):
            raise SystemExit("E_REPORT_VERSION %r" % version)
        rows.append(_report_unit(version, scene, otota_path, oto_meta["sha256"],
                                 oto_meta["generated_at"], index, oto_lookup))
    otv_lookup = _rc_lookup(otv)
    for index, scene in enumerate(otv["scenes"]):
        rows.append(_report_unit("OTV", scene, otv_path, otv_meta["sha256"],
                                 otv_meta["generated_at"], index, otv_lookup))
    expected = [s["scene_id"] for s in otv["scenes"]
                if _dim_status(s.get("structural")) == "present"
                and _dim_status(s.get("capability")) in ("supported", "supported_pending_consumption")
                and _dim_status(s.get("resource")) == "requestable"
                and "CONTROL_EDGE_UNRESOLVED" not in _root_keys(s)]
    reports = {"R": r_meta, "OT_OTA": oto_meta, "OTV": otv_meta,
               "otv_expected_scene_set": {"count": len(expected), "sha256":
                                          hashlib.sha256("\n".join(expected).encode()).hexdigest(),
                                          "note": "expected list only; not a runtime count"}}
    gates = [
        {"name": "readiness schema", "ok": all(m["schema"] == "apeiria.scene-readiness.v1"
                                               for m in (r_meta, oto_meta, otv_meta)),
         "detail": [r_meta["schema"], oto_meta["schema"], otv_meta["schema"]]},
        {"name": "R 418", "ok": r_meta["scene_count"] == 418, "detail": r_meta["scene_count"]},
        {"name": "OT+OTA 560", "ok": oto_meta["scene_count"] == 560, "detail": oto_meta["scene_count"]},
        {"name": "OTV 463", "ok": otv_meta["scene_count"] == 463, "detail": otv_meta["scene_count"]},
        {"name": "OTV expected scene set", "ok": len(expected) == 256, "detail": len(expected)},
        {"name": "version alias R->OTR", "ok": r.get("version") == "R"
         and (r.get("version_aliases") or {}).get("R") == "OTR",
         "detail": r.get("version_aliases")},
        gate("R event-control getter", G_R_EVENT, "d8b07733c6a8324b1aa2112176c6e429f1c0b80a3e8e4133343a3eaaaac46f97"),
        gate("R product session waiting poll", G_R_PRODUCT, "5b5ada274bd3eb03cdd4937c1ef7f43ee3068c3987565fa4afde95f1a2ea4f54"),
        gate("D58 OTA resource table", D58_TABLE, "b2647a7f4c17fa2528b553f3c626737597c3342a37cccf33a3f5a5c817de12d5"),
        gate("OT resource catalog", G_OT_RES, "6fdf14e2c0aac30b2ff209b3c6853f3aa4a53e20dc736563500bce4dacd9512a"),
        gate("OTV task frontend 52C5", G_OTV_FRONTEND, "52c51bbc934fe9c2a2523fb1c3c8804a8b3d6554aed536dceb58233cb98de086"),
        gate("OTV builder CA3B", G_OTV_BUILDER, "ca3b7d555c2316a1e87a4b50c65bb34e5251bd4fe2dd87ff0b41c257ce137b13"),
        gate("OTV formal host tool", OTV_TOOL, "631f6eb01127a811be5af4262e6249c2d6b3e29a9691f9ffdae421f5e8dac6e4"),
        gate("OTV 463 package index", OTV_PACKAGE / "otv_control_resource_map" / "index.tjs", "734ba20758ef0b3d897bcf87302d3fe28f5f77066faed680438c7f668383bb98"),
    ]
    actual = otv.get("denominators", {}).get("runtime", {})
    meta = {
        "reports": reports,
        "gates": gates,
        "baseline": {"available": False, "reason": "readiness reports are the current inputs"},
        "baseline_available": False,
        "old_gap_reconciliation": OLD_GAP_RECONCILIATION,
        "source_change_alerts": [],
        "otv_actual": {
            "current": actual.get("current_natural_8", 0),
            "historical": actual.get("historical_test_auto_muted_25", 0),
            "boundary_entry": actual.get("h121_boundary_entry", 0),
            "observed": actual.get("observed", 0),
            "not_run": actual.get("not_run", 0),
            "expected_scene_set": len(expected),
            "note": "observed 34 = 25 historical auto/muted + 8 natural + 1 entry-only; "
                    "expected 256 is a list, not 256 runs; no AV pass",
        },
        "stale_notes": [
            "Inputs are the three apeiria.scene-readiness.v1 reports, not the old 1441 manifest snapshot.",
            "R version R is normalized to OTR at the boundary; no second parser is used.",
            "OTV capability roots are current 120 report; old Jump_Tag/Quake/Movie labels are not re-dispatched.",
            "Scene observed/runtime is not scene completion and not AV.",
        ],
    }
    return rows, meta


def report_owner_packages(meta: dict, rows: list[dict]) -> list[dict]:
    packages = []
    for report_name, data, versions in (
            ("R", read_json(READINESS_R), ("OTR",)),
            ("OT+OTA", read_json(READINESS_OT_OTA), ("OT", "OTA")),
            ("OTV", read_json(READINESS_OTV), ("OTV",))):
        for rc in data.get("root_causes", []):
            key = str(rc.get("key"))
            counts = rc.get("counts")
            affected = []
            if isinstance(counts, dict) and counts:
                for version in versions:
                    value = counts.get(version)
                    if isinstance(value, dict):
                        amount = (value.get("affected_scenes") or value.get("not_run")
                                  or value.get("total") or 0)
                        affected.append((version, int(amount or 0)))
            elif rc.get("affected_scenes"):
                affected.append((versions[0], len(rc["affected_scenes"])))
            else:
                affected.append((versions[0], int(rc.get("affected_count", 0) or 0)))
            if key == "ota_native_abi_unbound":
                affected = [("OTA", 172)]
            affected = [(version, count) for version, count in affected if count]
            if not affected:
                continue
            if report_name == "OT+OTA":
                splits = affected
            else:
                splits = [(affected[0][0], sum(c for _, c in affected))]
            for version, count in splits:
                if report_name == "R":
                    owner = _map_owner("OTR", key, {})
                elif report_name == "OT+OTA":
                    owner = "node6/131" if version == "OTA" else "node6/130"
                else:
                    owner = _map_owner("OTV", key, {"owner": rc.get("owner", "120")})
                scene_ids = list(rc.get("affected_scenes") or rc.get("affected_scene_ids") or [])
                if not scene_ids:
                    scene_ids = [row["scene_id"] for row in rows
                                 if row["version"] == version and key in row.get("root_causes", [])]
                packages.append({
                    "package_id": "%s:%s:%s" % (owner.replace("/", "-"), key, version),
                    "owner": owner,
                    "owner_domain": OWNER_DOMAIN.get(owner, ""),
                    "report": report_name,
                    "root_cause": key,
                    "versions": [version],
                    "impact_units": count,
                    "per_version": {version: count},
                    "dimension": rc.get("dimension") or rc.get("category") or "unknown",
                    "status": rc.get("status") or "open",
                    "summary": rc.get("summary") or "",
                    "affected_scene_count": len(scene_ids),
                    "affected_scene_ids_sample": scene_ids[:20],
                    "module_files": OWNER_FILES.get(owner, []),
                    "depends_on": OWNER_DEPENDS.get(key, []),
                    "implementation_need": IMPLEMENTATION_NEED.get(key, "verify_or_prepare"),
                })
    packages.sort(key=lambda p: (-p["impact_units"], p["owner"], p["root_cause"]))
    return packages


def build_units(r_path: Path = READINESS_R, otota_path: Path = READINESS_OT_OTA,
                otv_path: Path = READINESS_OTV) -> tuple[list[dict], dict]:
    return collect_from_reports(r_path, otota_path, otv_path)


def build_units_legacy() -> tuple[list[dict], dict]:
    baseline, baseline_meta = load_baseline(BASELINE)
    rows = collect_ot(baseline) + collect_ota(baseline)
    otv_rows, otv_actual = collect_otv(baseline)
    rows += otv_rows + collect_otr(baseline)
    baseline_available = bool(baseline_meta.get("available"))
    for row in rows:
        if baseline_available:
            old_row = baseline.get((row["version"], row["scene_id"]), {})
            old_blocker = old_row.get("blocker_code", "")
            actual = row["readiness"] == "runtime_reached"
            row["old_blocker"] = old_blocker
            row["old_owner"] = old_row.get("owner", "")
            row["resolution"] = resolution(old_blocker, row["blocker_code"], actual)
            row["source_freshness"] = ("new" if not old_blocker else
                                       "unchanged" if old_blocker == row["blocker_code"] else
                                       "reclassified")
        else:
            row["old_blocker"] = ""
            row["old_owner"] = ""
            row["resolution"] = "group_level_reconciliation_only"
            row["source_freshness"] = "current_gate_verified"
    gates = [
        gate("R event-control getter", G_R_EVENT, "d8b07733c6a8324b1aa2112176c6e429f1c0b80a3e8e4133343a3eaaaac46f97"),
        gate("R product session waiting poll", G_R_PRODUCT, "5b5ada274bd3eb03cdd4937c1ef7f43ee3068c3987565fa4afde95f1a2ea4f54"),
        gate("D58 OTA resource table", D58_TABLE, "b2647a7f4c17fa2528b553f3c626737597c3342a37cccf33a3f5a5c817de12d5"),
        gate("OT resource catalog", G_OT_RES, "6fdf14e2c0aac30b2ff209b3c6853f3aa4a53e20dc736563500bce4dacd9512a"),
        gate("OTV task frontend 52C5", G_OTV_FRONTEND, "52c51bbc934fe9c2a2523fb1c3c8804a8b3d6554aed536dceb58233cb98de086"),
        gate("OTV builder CA3B", G_OTV_BUILDER, "ca3b7d555c2316a1e87a4b50c65bb34e5251bd4fe2dd87ff0b41c257ce137b13"),
        gate("OTV formal host tool", OTV_TOOL, "631f6eb01127a811be5af4262e6249c2d6b3e29a9691f9ffdae421f5e8dac6e4"),
        gate("OTV 463 package index", OTV_PACKAGE / "otv_control_resource_map" / "index.tjs", "734ba20758ef0b3d897bcf87302d3fe28f5f77066faed680438c7f668383bb98"),
    ]
    meta = {
        "baseline": baseline_meta,
        "baseline_available": baseline_available,
        "old_gap_reconciliation": OLD_GAP_RECONCILIATION,
        "source_change_alerts": [
            {"gate": "OTV formal host tool", "owner": "node5/120",
             "dispatch_expected": "aa77c4fb52d84acd548cfe25eea28e7ae797873a604da6838b9b57857583b6c1",
             "actual": "631f6eb01127a811be5af4262e6249c2d6b3e29a9691f9ffdae421f5e8dac6e4",
             "status": "working_tree_modified_includes_scene_set",
             "action": "owner 120 confirm/commit; this batch reads the current working tree and does not modify it"},
        ],
        "gates": gates,
        "otv_actual": otv_actual,
        "stale_notes": [
            "OTV old runtime_scene_index.json is a pre-120/122 scene-readiness snapshot; 27 loadable/436 blocked must not be re-dispatched as current families.",
            "Current 52C5 frontend handles Jump_Tag, SpriteQuake, FlagSwitch_Tag, BacklogMessage, MessageSwitch_Tag, MoviePlay/MovieStop; only SpritePriority/CharacterPriority/CharacterStop/SetSceneName remain absent by source check.",
            "Old owners 39/40/44/121 are historical; current owners are node3/117, node6/130/131, node5/120/121/122/123/124.",
            "R run32 is a visible one-frame 9203 successor; run39 is partial and must not be read as a single-offset pass/block.",
        ],
    }
    return rows, meta


def build_state(rows: list[dict], old_state: dict | None) -> dict:
    old_units = (old_state or {}).get("units", {})
    units = {}
    reused = 0
    for row in rows:
        key = row["version"] + ":" + row["scene_id"]
        prev = old_units.get(key)
        same = bool(prev) and prev.get("input_sha") == row["input_sha"]
        if same:
            reused += 1
        if row["readiness"] in ("runtime_observed", "runtime_reached"):
            status = "observed"
        elif row["readiness"] in ("runtime_partial", "runtime_attempted_unverified"):
            status = "partial_runtime"
        elif row["readiness"] == "runtime_failed":
            status = "failed_runtime"
        elif row["readiness"] == "entry_unproven":
            status = "blocked_entry"
        elif row["readiness"] == "static_gap":
            status = "blocked"
        else:
            status = "ready"
        units[key] = {
            "version": row["version"], "scene_id": row["scene_id"],
            "status": status, "readiness": row["readiness"],
            "blocker_code": row["blocker_code"], "owner": row["owner"],
            "input_sha": row["input_sha"], "processed": True,
            "scene_complete": False,
            "root_causes": row.get("root_causes", []),
            "reused": same, "attempts": (prev or {}).get("attempts", 0) + (0 if same else 1),
            "last_result": row["blocker_detail"], "updated_at": now_local(),
        }
    counts = Counter(entry["status"] for entry in units.values())
    return {
        "schema": "four-version-scene-batch-job/1",
        "generated_at": now_local(),
        "job_status": "batch_consumed",
        "job_complete": True,
        "scene_complete": 0,
        "scenes_total": len(units),
        "units_total": len(units),
        "processed_units": len(units),
        "unprocessed_units": 0,
        "reused_units": reused,
        "new_or_changed_units": len(units) - reused,
        "blocked_units": counts.get("blocked", 0) + counts.get("blocked_entry", 0),
        "counts": dict(counts),
        "cursor": 0,
        "runner_check": (old_state or {}).get("runner_check"),
        "units": units,
    }


def build_groups(rows: list[dict]) -> list[dict]:
    grouped: dict[tuple, list[dict]] = OrderedDict()
    for row in rows:
        if row["blocker_code"] == "NONE":
            continue
        grouped.setdefault((row["owner"], row["blocker_code"]), []).append(row)
    groups = []
    for (owner, blocker), members in grouped.items():
        groups.append({
            "owner": owner,
            "owner_domain": OWNER_DOMAIN.get(owner, ""),
            "blocker_code": blocker,
            "impact_units": len(members),
            "versions": sorted({m["version"] for m in members}),
            "readiness": sorted({m["readiness"] for m in members}),
            "detail_common": Counter(m["blocker_detail"] for m in members).most_common(1)[0][0],
            "unit_ids": [m["version"] + ":" + m["scene_id"] for m in members],
            "fix_once": True,
        })
    groups.sort(key=lambda g: (-g["impact_units"], g["owner"], g["blocker_code"]))
    return groups


def owner_packages(rows: list[dict], gates: list[dict], meta: dict) -> dict:
    evidence = []
    for owner, kind, path, note in OWNER_EVIDENCE:
        fact = file_fact(path)
        fact.update({"owner": owner, "kind": kind, "note": note})
        evidence.append(fact)
    packages = report_owner_packages(meta, rows)
    overlap = Counter()
    for row in rows:
        for key in row.get("root_causes", []):
            overlap[key] += 1
    first_wave = [p["package_id"] for p in packages
                  if p["implementation_need"] in ("consume_private_fix_formally",
                                                   "voice_catalog_formal_consume",
                                                   "implement_native_abi",
                                                   "implement_native_handler",
                                                   "resource_binding",
                                                   "implement_task_family")][:8]
    return {
        "schema": "four-version-scene-owner-packages/2",
        "generated_at": now_local(),
        "sort": "impact_units_desc",
        "source_gates": gates,
        "owner_evidence": evidence,
        "baseline": meta["baseline"],
        "old_gap_reconciliation": meta["old_gap_reconciliation"],
        "source_change_alerts": meta["source_change_alerts"],
        "stale_notes": meta["stale_notes"],
        "overlap_counts": dict(overlap),
        "first_wave_parallel": first_wave,
        "packages": packages,
    }


def otv_runner_check(out: Path) -> dict:
    output = out / "__runner_check_output_never_created"
    if not OTV_TOOL.is_file() or not OTV_CANDIDATE_121.is_dir():
        return {"ran": False, "ok": False, "reason": "runner or prepared candidate missing",
                "runner": loc(OTV_TOOL), "candidate": loc(OTV_CANDIDATE_121)}
    if output.exists():
        return {"ran": False, "ok": False, "reason": "check output path exists"}
    command = [
        sys.executable, "-B", str(OTV_TOOL),
        "--candidate", str(OTV_CANDIDATE_121),
        "--output", str(output),
        "--audio", "on",
        "--check",
    ]
    completed = subprocess.run(command, cwd=str(ROOT), capture_output=True,
                               text=True, encoding="utf-8", timeout=90)
    try:
        parsed = json.loads(completed.stdout)
    except json.JSONDecodeError:
        parsed = {"raw_head": completed.stdout[:400]}
    expected = []
    if READINESS_OTV.is_file():
        report = read_json(READINESS_OTV)
        expected = [s["scene_id"] for s in report.get("scenes", [])
                    if _dim_status(s.get("structural")) == "present"
                    and _dim_status(s.get("capability")) in ("supported", "supported_pending_consumption")
                    and _dim_status(s.get("resource")) == "requestable"
                    and "CONTROL_EDGE_UNRESOLVED" not in _root_keys(s)]
    result = {
        "ran": True,
        "ok": completed.returncode == 0 and bool(parsed) and parsed.get("ok") is True
              and not output.exists(),
        "returncode": completed.returncode,
        "output_created": output.exists(),
        "runner": loc(OTV_TOOL),
        "candidate": loc(OTV_CANDIDATE_121),
        "scene_set": {"report": loc(READINESS_OTV), "expected_count": len(expected),
                      "expected_sha256": hashlib.sha256("\n".join(expected).encode()).hexdigest(),
                      "owner_check": "node5/120 reused: --scene-set report --check RC0, expected 256"},
        "check": parsed,
    }
    write_json(out / "runner-check.json", result)
    return result


def discover_static_runs(out: Path) -> list[dict]:
    runs = []
    for path in sorted(out.glob("r-batch-run-*/batch_run_summary.json")):
        data = read_json(path)
        runs.append({
            "tool": "run_r_source_batch.py",
            "path": loc(path),
            "sources": data.get("sources"),
            "records": data.get("records"),
            "source_bytes": data.get("source_bytes"),
            "resource_reference_sites": data.get("resource_reference_sites"),
            "unique_resources": data.get("unique_resources"),
            "unresolved_resources": data.get("unresolved_resources"),
            "resource_binding_status": data.get("resource_binding_status"),
            "observed_opcodes": data.get("observed_opcodes"),
            "unmapped_high_opcodes": data.get("unmapped_high_opcodes"),
            "scene_execution": data.get("scene_execution"),
            "real_scene_full_run": data.get("real_scene_full_run"),
            "note": "existing R batch tool; no asset-root was supplied, so resource plan-only status is not a resource verdict",
        })
    return runs


def write_compat(rows: list[dict], groups: list[dict], meta: dict, state: dict, out: Path) -> dict:
    summary = {
        "thread": "Apeiria thread 140",
        "issue": "ISSUE-20261011-02",
        "generated_at": now_local(),
        "denominators": dict(Counter(row["version"] for row in rows)),
        "readiness": dict(Counter(row["readiness"] for row in rows)),
        "av_pass": 0,
        "runtime_current": meta["otv_actual"]["current"],
        "runtime_historical": meta["otv_actual"]["historical"],
        "runtime_observed": meta["otv_actual"]["observed"],
        "runtime_expected_scene_set": meta["otv_actual"]["expected_scene_set"],
        "runtime_current_note": "observed 34 = 25 historical auto/muted + 8 natural + 1 entry-only; "
                                "expected 256 is a list, not 256 runs; no AV pass",
        "scene_complete": 0,
        "job_status": state.get("job_status"),
        "blocker_overlap": {rc: sum(1 for row in rows if rc in row.get("root_causes", []))
                            for rc in sorted({k for row in rows for k in row.get("root_causes", [])})},
        "reused_units": state["reused_units"],
        "static_runs": state.get("static_runs", []),
        "source_gates_ok": all(g["ok"] for g in meta["gates"]),
    }
    result = {"schema": "four-version-scene-batch-results/3", "summary": summary,
              "reports": meta["reports"],
              "job": {"job_status": state.get("job_status"),
                      "job_complete": state.get("job_complete"),
                      "scene_complete": state.get("scene_complete"),
                      "processed_units": state.get("processed_units"),
                      "unprocessed_units": state.get("unprocessed_units"),
                      "reused_units": state.get("reused_units"),
                      "blocked_units": state.get("blocked_units")},
              "baseline": meta["baseline"],
              "old_gap_reconciliation": meta["old_gap_reconciliation"],
              "source_change_alerts": meta["source_change_alerts"],
              "gates": meta["gates"], "otv_actual": meta["otv_actual"], "rows": rows}
    write_json(out / "batch-results.json", result)
    columns = ["version", "scene_id", "unit", "readiness", "runtime_status", "av_status",
               "blocker_code", "owner", "source_locator", "payload_locator", "payload_present",
               "resolution", "old_blocker", "evidence"]
    lines = ["\t".join(columns)]
    for row in rows:
        lines.append("\t".join(str(row.get(c, "")).replace("\t", " ").replace("\n", " ") for c in columns))
    (out / "batch-results.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    write_json(out / "blocker-groups.json", {"schema": "four-version-scene-blocker-groups/2",
                                              "generated_at": summary["generated_at"],
                                              "groups": groups})
    checks = [
        {"id": "inputs_present", "ok": all(p.is_file() for p in (READINESS_R, READINESS_OT_OTA, READINESS_OTV)),
         "detail": [loc(READINESS_R), loc(READINESS_OT_OTA), loc(READINESS_OTV)]},
        {"id": "reports_schema_counts", "ok": all(g["ok"] for g in meta["gates"]
                                                 if g["name"] in ("readiness schema", "R 418", "OT+OTA 560", "OTV 463")),
         "detail": meta["reports"]},
        {"id": "denominators", "ok": Counter(row["version"] for row in rows) == Counter({"OT": 388, "OTA": 172, "OTV": 463, "OTR": 418}),
         "detail": dict(Counter(row["version"] for row in rows))},
        {"id": "payload_present", "ok": all(row["payload_present"] for row in rows
                                            if row["blocker_code"] != "ota_structural_invalid_tob"),
         "detail": {v: {"present": sum(1 for r in rows if r["version"] == v and r["payload_present"]),
                        "total": sum(1 for r in rows if r["version"] == v)}
                    for v in ("OT", "OTA", "OTV", "OTR")}},
        {"id": "otv_observed_expected", "ok": meta["otv_actual"]["observed"] == 34
                                                 and meta["otv_actual"]["current"] == 8
                                                 and meta["otv_actual"]["historical"] == 25
                                                 and meta["otv_actual"]["expected_scene_set"] == 256,
         "detail": meta["otv_actual"]},
        {"id": "source_gates", "ok": all(g["ok"] for g in meta["gates"]), "detail": meta["gates"]},
        {"id": "unique_units", "ok": len({(r["version"], r["scene_id"]) for r in rows}) == 1441,
         "detail": len(rows)},
        {"id": "av_pass_zero", "ok": all(r["av_status"] == "unverified" for r in rows), "detail": 0},
        {"id": "state_units", "ok": state["units_total"] == 1441 and state.get("scene_complete") == 0,
         "detail": state["counts"]},
        {"id": "static_batch_run", "ok": bool(state.get("static_runs")),
         "detail": state.get("static_runs", [])},
        {"id": "otv_runner_check", "ok": (out / "runner-check.json").is_file()
         and read_json(out / "runner-check.json").get("ok") is True,
         "detail": read_json(out / "runner-check.json") if (out / "runner-check.json").is_file() else "not run"},
        {"id": "no_pycache", "ok": not any(p.name == "__pycache__" for p in out.iterdir()), "detail": loc(out)},
    ]
    verification = {"schema": "four-version-scene-batch-verification/2",
                    "status": "pass" if all(c["ok"] for c in checks) else "fail",
                    "generated_at": summary["generated_at"], "checks": checks}
    write_json(out / "verification.json", verification)
    return verification


# ---------------------------------------------------------------------------
# Incremental mature consumption (thread 150)
#
# The legacy enumerate path above consumes three full readiness reports.  The
# consume path below consumes a manifest of current reports + owner deltas +
# actual owner receipts.  It never starts a game and never treats a source
# fix, a recipe, an observed frame or an owner receipt as a scene/AV pass.
# ---------------------------------------------------------------------------

QUEUE_STATES = ("ready", "pending", "inflight", "terminal")


def _as_path(raw) -> Path:
    path = Path(str(raw))
    return path if path.is_absolute() else (ROOT / path)


def load_mature_manifest(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit("E_MATURE_MANIFEST_MISSING %s" % path)
    data = read_json(path)
    if data.get("schema") != "four-version-mature-inputs/1":
        raise SystemExit("E_MATURE_MANIFEST_SCHEMA %s %r" % (path, data.get("schema")))
    if not data.get("sources"):
        raise SystemExit("E_MATURE_MANIFEST_SOURCES %s" % path)
    return data


def read_manifest_source(source: dict) -> dict:
    path = _as_path(source.get("path", ""))
    fact = file_fact(path)
    expected = str(source.get("sha256", "")).lower()
    fact.update({
        "id": str(source.get("id", "")),
        "role": str(source.get("role", "")),
        "version": str(source.get("version", "")),
        "group": str(source.get("group", "")),
        "expected_sha256": expected,
        "sha_ok": bool(fact["exists"] and (not expected or fact["sha256"].lower() == expected)),
        "source": source,
    })
    fact["data"] = read_json(path) if fact["sha_ok"] and path.suffix.lower() == ".json" else None
    return fact


def collect_from_manifest(manifest: dict) -> tuple[list[dict], dict]:
    facts = [read_manifest_source(s) for s in manifest["sources"]]
    full = {}
    for fact in facts:
        if fact["role"] == "readiness_full":
            full[fact["group"] or fact["version"]] = fact
    missing = [name for name in ("R", "OT_OTA", "OTV") if name not in full]
    if missing:
        raise SystemExit("E_MATURE_FULL_REPORT_MISSING %s" % ",".join(missing))
    rows = []
    reports = {}
    for group, expected_versions, count in (
            ("R", ("R",), 418),
            ("OT_OTA", ("OT", "OTA"), 560),
            ("OTV", ("OTV",), 463)):
        fact = full[group]
        if not fact["sha_ok"]:
            raise SystemExit("E_MATURE_FULL_REPORT_SHA %s" % fact["id"])
        data, report_meta = load_readiness_report(_as_path(fact["path"]), expected_versions, count)
        report_meta["source_id"] = fact["id"]
        reports[group] = report_meta
        rc_lookup = _rc_lookup(data)
        if group == "R":
            for index, scene in enumerate(data["scenes"]):
                rows.append(_report_unit("OTR", scene, _as_path(fact["path"]), fact["sha256"],
                                         fact["data"].get("generated_at", ""), index, rc_lookup))
        elif group == "OT_OTA":
            for index, scene in enumerate(data["scenes"]):
                version = scene.get("version")
                if version not in ("OT", "OTA"):
                    raise SystemExit("E_MATURE_OT_VERSION %r" % version)
                rows.append(_report_unit(version, scene, _as_path(fact["path"]), fact["sha256"],
                                         fact["data"].get("generated_at", ""), index, rc_lookup))
        else:
            for index, scene in enumerate(data["scenes"]):
                rows.append(_report_unit("OTV", scene, _as_path(fact["path"]), fact["sha256"],
                                         fact["data"].get("generated_at", ""), index, rc_lookup))
    otv_data = full["OTV"].get("data") or {}
    runtime_totals = ((otv_data.get("denominators") or {}).get("runtime") or {})
    observed_ids = [str(scene.get("scene_id")) for scene in otv_data.get("scenes") or []
                    if ((scene.get("runtime") or {}).get("status") == "observed")]
    meta = {
        "manifest_path": "",
        "reports": reports,
        "sources": [],
        "source_facts": facts,
        "layers": {},
        "otv_entry": {},
        "otv_actual": {
            "current": runtime_totals.get("current_natural_8", 0),
            "historical": runtime_totals.get("historical_test_auto_muted_25", 0),
            "boundary_entry": runtime_totals.get("h121_boundary_entry", 0),
            "observed": runtime_totals.get("observed", 0),
            "not_run": runtime_totals.get("not_run", 0),
            "expected_scene_set": reports["OTV"].get("scene_count", 0),
            "note": "observed rows are readiness observations; only exact accepted natural-stop receipts set scene_complete",
        },
        "otv_observed_scene_ids": observed_ids,
        "owner_receipts": [],
        "errors": [],
        "stale_notes": [
            "A source fix or an owner receipt is not a scene/AV pass.",
            "OT archive/cache/catalog readiness is tracked separately from runtime_consumable.",
            "A legal recipe is not a runtime observation; queue ready means legal to run, not passed.",
        ],
        "started_game": False,
        "selected_game": 0,
        "created_waiter": False,
    }
    return rows, meta


def _unit_map(rows: list[dict]) -> dict:
    return {(row["version"], row["scene_id"]): row for row in rows}


def _remove_root_key(unit: dict, key: str) -> bool:
    keys = unit.get("root_causes") or []
    if key not in keys:
        return False
    unit["root_causes"] = [item for item in keys if item != key]
    return True


def _add_source_fix(unit: dict, fix: dict) -> None:
    fixes = unit.setdefault("source_fixes", [])
    if not any(item.get("id") == fix.get("id") for item in fixes):
        fixes.append(fix)


def recompute_unit_readiness(unit: dict) -> None:
    row = {
        "structural": {"status": unit.get("structural_status")},
        "capability": {"status": unit.get("capability_status")},
        "resource": {"status": unit.get("resource_status")},
        "runtime": {"status": unit.get("runtime_dimension")},
        "root_causes": unit.get("root_causes") or [],
        "owner": unit.get("owner", ""),
    }
    readiness, dimension = _readiness(unit["version"], row)
    unit["readiness"] = readiness
    unit["readiness_dimension"] = dimension


def recompute_unit_sha(unit: dict) -> None:
    payload = {
        "v": unit["version"],
        "s": unit["scene_id"],
        "st": unit.get("structural_status"),
        "c": unit.get("capability_status"),
        "r": unit.get("resource_status"),
        "t": unit.get("runtime_dimension"),
        "k": unit.get("root_causes") or [],
        "o": unit.get("owner", ""),
        "fx": sorted(item.get("id", "") for item in (unit.get("source_fixes") or [])),
        "e": unit.get("entry_status", ""),
        "x": unit.get("execution_blocker", ""),
    }
    unit["input_sha"] = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def apply_r_root_cause_delta(unit_map: dict, fact: dict, meta: dict) -> list[str]:
    data = fact.get("data") or {}
    root = data.get("root_cause") or {}
    key = str(root.get("key") or "")
    if not key:
        meta["errors"].append("%s missing root_cause.key" % fact["id"])
        return []
    after = root.get("after") or {}
    machine = data.get("machine_delta") or {}
    scene_ids = set(machine.get("actual_runtime_impact_scene_ids") or [])
    if not scene_ids:
        scene_ids = {unit["scene_id"] for unit in unit_map.values()
                     if unit["version"] == "OTR" and key in (unit.get("root_causes") or [])}
    affected = []
    for unit in unit_map.values():
        if unit["version"] != "OTR" or unit["scene_id"] not in scene_ids:
            continue
        _remove_root_key(unit, key)
        _add_source_fix(unit, {
            "id": fact["id"], "kind": "root_cause_delta", "key": key,
            "status": after.get("status", ""), "source": fact["path"],
            "sha256": fact["sha256"], "runtime_verified": bool(after.get("runtime_verified", False)),
        })
        unit["source_fix_status"] = after.get("status", "")
        unit["source_fix_runtime_verified"] = bool(after.get("runtime_verified", False))
        recompute_unit_readiness(unit)
        recompute_unit_sha(unit)
        affected.append(unit["scene_id"])
    meta["layers"].setdefault("delta_application", {})[fact["id"]] = {
        "key": key, "status": after.get("status", ""),
        "affected_scene_ids": sorted(affected),
        "actual_runtime_impact_scene_count": machine.get("actual_runtime_impact_scene_count"),
        "potential_denominator": machine.get("potential_denominator"),
        "runtime_verified": bool(after.get("runtime_verified", False)),
    }
    return affected


def apply_r_frame_delta(unit_map: dict, fact: dict, meta: dict) -> list[str]:
    data = fact.get("data") or {}
    key = str(data.get("root_cause") or "")
    scene_delta = {row.get("scene_id"): row for row in (data.get("scene_delta") or [])}
    scene_ids = set(data.get("affected_scene_ids") or scene_delta)
    affected = []
    for unit in unit_map.values():
        if unit["version"] != "OTR" or unit["scene_id"] not in scene_ids:
            continue
        _remove_root_key(unit, key)
        row = scene_delta.get(unit["scene_id"]) or {}
        new_status = row.get("new_status")
        if new_status in ("static_available", "static_partial"):
            unit["resource_status"] = new_status
        unit["resource_family_bound"] = bool(new_status == "static_available")
        unit["frame_family"] = {
            "reference_sites": row.get("old_reference_sites"),
            "image_references": row.get("old_image_references"),
            "old_unresolved_references": row.get("old_unresolved_references") or [],
            "new_unresolved_references": row.get("new_unresolved_references") or [],
            "exact_frame_runtime_dependent": row.get("exact_frame_runtime_dependent", 1),
            "bindings": [
                {"reference": item.get("reference"), "family": item.get("family"),
                 "frame_count": item.get("frame_count"), "selector_ssa": item.get("selector_ssa")}
                for item in (row.get("bindings") or [])
            ],
        }
        _add_source_fix(unit, {
            "id": fact["id"], "kind": "resource_family_delta", "key": key,
            "status": "resolved_family_bound", "source": fact["path"],
            "sha256": fact["sha256"], "runtime_verified": False,
        })
        unit["source_fix_status"] = "resolved_family_bound"
        unit["source_fix_runtime_verified"] = False
        recompute_unit_readiness(unit)
        recompute_unit_sha(unit)
        affected.append(unit["scene_id"])
    meta["layers"].setdefault("delta_application", {})[fact["id"]] = {
        "key": key, "affected_scene_ids": sorted(affected),
        "scene_count": len(scene_ids),
        "frame_checks": len(data.get("frame_checks") or []),
        "runtime_verified": False,
    }
    return affected


def apply_ot_handler_delta(unit_map: dict, fact: dict, meta: dict) -> list[str]:
    data = fact.get("data") or {}
    scene_ids = set()
    handlers = []
    for handler in data.get("handlers") or []:
        modules = [Path(item).stem for item in (handler.get("modules") or [])]
        scene_ids.update(modules)
        handlers.append({"handler_va": handler.get("handler_va"),
                         "handler_indices": handler.get("handler_indices"),
                         "sites": handler.get("sites"), "modules": handler.get("modules"),
                         "new_status": handler.get("new_status"),
                         "new_family": handler.get("new_family")})
    affected = []
    for unit in unit_map.values():
        if unit["version"] != "OT" or unit["scene_id"] not in scene_ids:
            continue
        _remove_root_key(unit, "native_support_gap")
        unit["capability_status"] = "supported_source_pending_runtime"
        unit["source_fix_status"] = "implemented_source_pending_runtime"
        unit["source_fix_runtime_verified"] = False
        _add_source_fix(unit, {
            "id": fact["id"], "kind": "native_handler_source", "key": "native_support_gap",
            "status": "implemented_source_pending_runtime", "source": fact["path"],
            "sha256": fact["sha256"], "runtime_verified": False,
        })
        recompute_unit_readiness(unit)
        recompute_unit_sha(unit)
        affected.append(unit["scene_id"])
    meta["layers"].setdefault("delta_application", {})[fact["id"]] = {
        "key": "native_support_gap", "handlers": handlers,
        "affected_scene_ids": sorted(affected),
        "story_sites_covered": (data.get("counts") or {}).get("story_sites_covered"),
        "not_claimed": ["24-scene AV pass", "remaining system/library unknown sites"],
    }
    return affected


def apply_ot_operand_delta(fact: dict, meta: dict) -> int:
    data = fact.get("data") or {}
    after = data.get("after") or {}
    before = data.get("before") or {}
    breakdown = after.get("resolved_breakdown") or {}
    layer = {
        "before": {"unknown_operands": before.get("unknown_operands"),
                   "story_unknown_operands": before.get("story_unknown_operands"),
                   "affected_scenes": before.get("affected_scenes")},
        "after": {"unknown_operands": after.get("unknown_operands"),
                  "story_unknown_operands": after.get("story_unknown_operands"),
                  "affected_scenes": after.get("affected_scenes"),
                  "cleared_scenes": after.get("cleared_scenes")},
        "resolved": {"new_module_buffer_pointer": breakdown.get("resolved_module_buffer_pointer_new"),
                     "statically_unreachable_reused": breakdown.get("statically_unreachable_reclassified"),
                     "total": after.get("resolved_static")},
        "boundary": data.get("boundary") or [],
        "source": fact["path"], "sha256": fact["sha256"],
    }
    meta["layers"]["ot_operands"] = layer
    return int(after.get("unknown_operands") or 0)


def apply_ot_binding_delta(fact: dict, meta: dict) -> int:
    data = fact.get("data") or {}
    per_scene = data.get("per_scene") or []
    counts = data.get("counts") or data.get("denominators") or {}
    layers = data.get("layers") or {}
    scene_layers = {}
    for row in per_scene:
        scene_layers[row.get("scene_id")] = {
            "image_refs": row.get("image_refs"),
            "runtime_usable": row.get("runtime_usable"),
            "status": row.get("status"),
            "image_status": row.get("image_status"),
            "unbound_images": row.get("unbound_images") or [],
        }
    meta["ot_binding_by_scene"] = scene_layers
    meta["layers"]["ot_resource_binding"] = {
        "counts": counts, "layers": layers, "source": fact["path"],
        "sha256": fact["sha256"],
        "not_claimed": data.get("not_claimed") or [],
    }
    return len(per_scene)


def apply_ot_materialization(fact: dict, meta: dict) -> int:
    data = fact.get("data") or {}
    rows = data.get("rows") or []
    meta["layers"]["ot_materialization"] = {
        "schema": data.get("schema"), "rows": len(rows),
        "target_root": data.get("target_root"), "scope": data.get("scope"),
        "source": fact["path"], "sha256": fact["sha256"],
        "status": "pending_owner_149_materialization",
    }
    return len(rows)


def apply_ot_materialization_receipt(unit_map: dict, fact: dict, meta: dict) -> int:
    data = fact.get("data") or {}
    schema = str(data.get("schema") or "")
    if schema == "apeiria.ot-resource-binding-receipt/1":
        counts = data.get("counts") or {}
        layers = data.get("layers") or {}
        materialization = data.get("materialization") or {}
        meta["layers"]["ot_materialization"] = {
            "status": "completed_1311" if counts.get("archive_only") == 0 else "partial",
            "counts": counts,
            "layers": layers,
            "materialization_counts": materialization.get("counts") or {},
            "verification": data.get("verification") or {},
            "engine_representative": {
                "status": (data.get("engine_representative") or {}).get("status"),
                "launched": (data.get("engine_representative") or {}).get("launched"),
                "selected": (data.get("engine_representative") or {}).get("selected") or [],
            },
            "not_claimed": data.get("not_claimed") or [],
            "source": fact["path"], "sha256": fact["sha256"],
        }
        return int(counts.get("scenes") or 0)
    if schema == "apeiria.ot-image-current-readiness/1":
        rows = data.get("scenes") or []
        affected = []
        for row in rows:
            unit = unit_map.get(("OT", row.get("scene_id")))
            if not unit:
                continue
            status = row.get("status")
            if status == "image_bound":
                unit["resource_status"] = "static_available"
            elif status == "image_partial":
                unit["resource_status"] = "resource_partial"
            elif status == "image_unbound":
                unit["resource_status"] = "binding_unclosed"
            elif status == "no_image_refs":
                unit["resource_status"] = "not_applicable"
            unit["resource_layer"] = {
                "image_refs": row.get("image_refs"),
                "runtime_usable": row.get("runtime_usable"),
                "status": status,
                "image_status": row.get("image_status") or {},
                "unbound_images": row.get("unbound_images") or [],
            }
            recompute_unit_readiness(unit)
            recompute_unit_sha(unit)
            affected.append(unit["scene_id"])
        meta["layers"]["ot_resource_binding_after"] = {
            "totals": data.get("totals") or {},
            "layers": data.get("layers") or {},
            "scene_status_counts": dict(Counter(row.get("status") for row in rows)),
            "source": fact["path"], "sha256": fact["sha256"],
            "not_claimed": data.get("not_claimed") or [],
        }
        return len(affected)
    meta["errors"].append("ot_materialization_receipt_unknown_schema:%s:%s" % (fact["id"], schema))
    return 0


def apply_ota_consumer_delta(fact: dict, meta: dict) -> int:
    data = fact.get("data") or {}
    schema = str(data.get("schema") or "")
    entry = {"source": fact["path"], "sha256": fact["sha256"], "schema": schema}
    if schema.startswith("ota-scene-control-family"):
        denominator = data.get("denominator") or {}
        affected = data.get("affected") or {}
        entry.update({
            "scenes": denominator.get("distinct_scenes"),
            "records": denominator.get("records"),
            "owned_opcodes": data.get("owned_opcodes"),
            "blocked_before": affected.get("blocked_before"),
            "runtime_verified": (data.get("claims") or {}).get("runtime_verified", 0),
            "consumer_present": (data.get("claims") or {}).get("consumer_present", 0),
            "status": "source_consumer_pending_131_integration",
        })
    elif schema.startswith("ota-object-presentation"):
        scope = data.get("family_scope") or {}
        impact = data.get("machine_impact_set") or {}
        overlay = data.get("capability_overlay_estimate") or {}
        entry.update({
            "scenes": impact.get("scene_count") or scope.get("unique_scenes"),
            "records": scope.get("records"),
            "owned_opcodes": scope.get("opcodes"),
            "resolved_families": overlay.get("families_resolved_by_this_package"),
            "resolved_records": overlay.get("records_resolved_by_this_package"),
            "remaining_blocked_records": overlay.get("remaining_blocked_records"),
            "status": "source_consumer_pending_131_integration",
            "limits": data.get("limits") or [],
        })
    meta["layers"].setdefault("ota_consumer_deltas", []).append(entry)
    return int(entry.get("scenes") or 0)


def apply_otv_entry_catalog(unit_map: dict, catalog: dict, recipes: dict,
                            catalog_fact: dict, recipe_fact: dict,
                            sets_fact: dict | None, meta: dict) -> dict:
    classification = catalog.get("classification") or {}
    entries = recipes.get("entries") or {}
    observed = set(classification.get("observed_scene_ids") or [])
    # The catalog's classification does not duplicate the observed list; use
    # the current readiness report for the 34-scene evidence union.
    report = meta.get("reports", {}).get("OTV", {})
    report_data = report.get("data") if isinstance(report, dict) else None
    if report_data is None:
        # load_readiness_report meta intentionally omits the full scene list.
        try:
            report_data = read_json(_as_path(report.get("path", "")))
        except (OSError, ValueError):
            report_data = {"scenes": []}
    for scene in report_data.get("scenes") or []:
        if (scene.get("runtime") or {}).get("status") == "observed":
            observed.add(scene.get("scene_id"))
    changed = []
    counts = Counter()
    for sid, recipe in entries.items():
        unit = unit_map.get(("OTV", sid))
        if not unit:
            continue
        cls = str(recipe.get("entry_class") or "unknown")
        counts[cls] += 1
        unit["entry_status"] = cls
        unit["entry_recipe_status"] = recipe.get("status")
        unit["entry_execution"] = recipe.get("execution")
        unit["entry_path_edges"] = recipe.get("path_edges")
        unit["entry_scene"] = recipe.get("scene_id")
        if cls in ("state_proven_execution_ready", "observed_reference"):
            _remove_root_key(unit, "ENTRY_UNPROVEN")
        elif cls == "state_proven_execution_patch":
            unit["execution_blocker"] = "loader_patch_required"
        elif cls == "path_proven_post_clear":
            unit["execution_blocker"] = "postclear_state_required"
        else:
            unit["execution_blocker"] = "entry_semantics_blocked"
        _add_source_fix(unit, {
            "id": "otv-entry-recipes", "kind": "entry_recipe", "key": "ENTRY_UNPROVEN",
            "status": cls, "source": recipe_fact["path"],
            "sha256": recipe_fact["sha256"], "runtime_verified": False,
        })
        recompute_unit_readiness(unit)
        recompute_unit_sha(unit)
        changed.append(sid)
    blocked = []
    for entry in catalog.get("entries") or []:
        blocked_info = entry.get("blocked")
        if not blocked_info:
            continue
        sid = entry.get("scene_id")
        blocked.append({"scene_id": sid, "blocked": blocked_info})
        unit = unit_map.get(("OTV", sid))
        if unit:
            unit["entry_status"] = "blocked"
            unit["execution_blocker"] = "entry_semantics_blocked"
            unit["entry_blocked"] = blocked_info
            recompute_unit_readiness(unit)
            recompute_unit_sha(unit)
    meta["otv_entry"] = {
        "catalog_path": catalog_fact["path"], "catalog_sha256": catalog_fact["sha256"],
        "recipes_path": recipe_fact["path"], "recipes_sha256": recipe_fact["sha256"],
        "sets_path": (sets_fact or {}).get("path", ""),
        "sets_sha256": (sets_fact or {}).get("sha256", ""),
        "classification": classification,
        "class_counts": dict(counts),
        "observed_scene_ids": sorted(observed),
        "observed_count": len(observed),
        "blocked_scene_ids": [row["scene_id"] for row in blocked],
        "recipe_count": len(entries),
        "runtime_verified": False,
        "note": "classified recipe routes are legal execution definitions; they are not run or AV passes",
    }
    return {"changed": changed, "blocked": blocked}


def apply_manifest_sources(rows: list[dict], meta: dict, manifest: dict) -> None:
    unit_map = _unit_map(rows)
    facts = {fact["id"]: fact for fact in meta["source_facts"]}
    catalog_fact = next((fact for fact in facts.values() if fact["role"] == "otv_entry_catalog"), None)
    recipe_fact = next((fact for fact in facts.values() if fact["role"] == "otv_entry_recipes"), None)
    sets_fact = next((fact for fact in facts.values() if fact["role"] == "otv_entry_sets"), None)
    for source in manifest["sources"]:
        fact = facts.get(source.get("id")) or read_manifest_source(source)
        meta["sources"].append({
            "id": fact["id"], "role": fact["role"], "version": fact["version"],
            "group": fact["group"], "path": fact["path"], "exists": fact["exists"],
            "bytes": fact["bytes"], "sha256": fact["sha256"],
            "expected_sha256": fact["expected_sha256"], "sha_ok": fact["sha_ok"],
            "acceptance": (source.get("acceptance") or ""),
            "note": (source.get("note") or ""),
            "status": "consumed" if fact["sha_ok"] else "stale",
        })
        if not fact["sha_ok"]:
            meta["errors"].append("source_sha_mismatch:%s" % fact["id"])
            continue
        role = fact["role"]
        try:
            if role == "r_root_cause_delta":
                apply_r_root_cause_delta(unit_map, fact, meta)
            elif role == "r_frame_delta":
                apply_r_frame_delta(unit_map, fact, meta)
            elif role == "ot_handler_delta":
                apply_ot_handler_delta(unit_map, fact, meta)
            elif role == "ot_operand_delta":
                apply_ot_operand_delta(fact, meta)
            elif role == "ot_binding_delta":
                apply_ot_binding_delta(fact, meta)
            elif role == "ot_materialization_plan":
                apply_ot_materialization(fact, meta)
            elif role in ("ot_materialization_receipt", "ot_materialization_scene_layers"):
                apply_ot_materialization_receipt(unit_map, fact, meta)
            elif role == "ota_consumer_delta":
                apply_ota_consumer_delta(fact, meta)
            elif role == "readiness_full":
                pass
            elif role in ("otv_entry_catalog", "otv_entry_recipes", "otv_entry_sets"):
                pass
            elif role == "source_receipt":
                pass
            else:
                meta["errors"].append("unknown_role:%s:%s" % (fact["id"], role))
        except Exception as exc:  # keep the rest of the mature batch consumable
            meta["errors"].append("apply_error:%s:%s" % (fact["id"], exc))
    if catalog_fact and recipe_fact and catalog_fact["sha_ok"] and recipe_fact["sha_ok"]:
        try:
            apply_otv_entry_catalog(unit_map, catalog_fact["data"], recipe_fact["data"],
                                    catalog_fact, recipe_fact, sets_fact, meta)
        except Exception as exc:
            meta["errors"].append("apply_error:otv_entry:%s" % exc)


def load_baseline_state(manifest: dict, out: Path) -> tuple[dict | None, Path | None]:
    own = out / "job-state.json"
    if own.is_file():
        return read_json(own), own
    raw = manifest.get("baseline_state")
    if not raw:
        return None, None
    path = _as_path(raw)
    if not path.is_file():
        return None, path
    return read_json(path), path


def _otv_run_receipt(data: dict, entry: dict,
                     interruption: dict | None = None) -> tuple[str, str, dict, list[str]]:
    counts = data.get("counts") or {}
    owned = data.get("owned_process") or {}
    expected = list(entry.get("scene_ids") or [])
    done_rows = counts.get("scene_dones") or []
    done_ids = [str(row.get("id") or "") for row in done_rows]
    switches = [(str(row.get("from") or ""), str(row.get("to") or ""))
                for row in counts.get("scene_switches") or []]
    expected_switches = list(zip(expected, expected[1:]))
    done_chain_ok = bool(expected and done_ids == expected and len(done_rows) == len(expected))
    if done_chain_ok:
        done_chain_ok = all(str(done_rows[index].get("next") or "") == expected[index + 1]
                            for index in range(len(expected) - 1))
        done_chain_ok = done_chain_ok and str(done_rows[-1].get("next") or "") == str(
            (data.get("stop_detail") or {}).get("next") or "")
        done_chain_ok = done_chain_ok and str((data.get("stop_detail") or {}).get("scene_done") or "") == expected[-1]
    switch_chain_ok = switches == expected_switches
    selection = data.get("selection") or []
    results = counts.get("choice_results") or []
    choice_pairs = [(int(row.get("task", -1)), int(row.get("choice", -1))) for row in selection]
    result_pairs = [(int(row.get("task", -1)), int(row.get("choice", -1))) for row in results]
    choices_match = choice_pairs == result_pairs
    run_id = str(owned.get("run_id") or "")
    expected_run_id = str(entry.get("run_id") or run_id)
    natural = bool(
        data.get("schema") == "otv-continuous-scene-run/1"
        and data.get("status") == "stop_scene_reached"
        and data.get("exit_code") == 0
        and data.get("owned_process_stopped") is True
        and owned.get("owned") is True
        and run_id == expected_run_id
        and expected
        and str(data.get("stop_scene") or "").upper() == expected[-1].upper()
        and done_chain_ok and switch_chain_ok and choices_match
        and not (counts.get("blocks") or [])
        and not (counts.get("errors") or [])
        and not (counts.get("test_stops") or [])
    )
    facts = {
        "schema": data.get("schema"), "status": data.get("status"), "run_id": run_id,
        "process_identity": {"pid": owned.get("pid"),
                             "creation_filetime_exact": str(owned.get("creation_filetime_exact")
                                                             or owned.get("creation_time") or "")},
        "started_local": data.get("started_local"), "ended_local": data.get("ended_local"),
        "exit_code": data.get("exit_code"), "owned_process_stopped": data.get("owned_process_stopped"),
        "stop_scene": data.get("stop_scene"), "stop_detail": data.get("stop_detail") or {},
        "scene_done_ids": done_ids, "partial_scene_ids": done_ids,
        "incomplete_scene_ids": [sid for sid in expected if sid not in done_ids],
        "natural_scene_complete_ids": expected if natural else [],
        "entry_note": str(entry.get("source") or entry.get("note") or ""),
        "selection": selection, "choice_results": results,
        "selection_matches_choice_results": choices_match,
        "scene_done_chain_matches_manifest": done_chain_ok and switch_chain_ok,
        "audio": data.get("audio"), "no_more_for_run": False,
        "semantic_failure_confirmed": False, "resource_failure_confirmed": False,
    }
    errata_wrap = interruption or {}
    errata = errata_wrap.get("data") or {}
    interrupted = errata.get("interruption") or {}
    errata_run = errata.get("run") or {}
    classification = errata.get("classification") or {}
    interrupt_matches = bool(
        errata_wrap.get("sha_ok") is True
        and errata.get("schema") == "otv-scheduler-interruption-run-errata/1"
        and str(errata_run.get("run_id") or "") == run_id
        and str(entry.get("run_id") or "") == run_id
        and interrupted.get("pid") == owned.get("pid")
        and str(interrupted.get("creation_filetime_raw") or "")
            == str(owned.get("creation_filetime_exact") or owned.get("creation_time") or "")
        and errata_run.get("runner_status") == data.get("status")
        and interrupted.get("no_more") is True
        and interrupted.get("natural_completion") is False
        and classification.get("semantic_pass_or_fail_claim") is False
        and classification.get("voice_resource_or_consumer_fault_confirmed") is False
        and classification.get("voice_bug_confirmed") is False
        and classification.get("natural_run_completion") is False
    )
    if interrupt_matches:
        facts.update({
            "no_more_for_run": True,
            "interruption_cause": interrupted.get("cause"),
            "interrupted_local": interrupted.get("stopped_local"),
            "interruption_identity_matches": True,
            "interruption_evidence": {"path": errata_wrap.get("path"),
                                      "sha256": errata_wrap.get("sha256")},
        })
        return "terminal_interrupted", "otv_scheduler_interruption", facts, [
            "operator scheduler interruption; no semantic or resource fault established",
            "no_more applies only to this run ID and exact process identity",
            "partial SCENE_DONE events are not natural scene-completion evidence",
            "no AV pass claimed",
        ]
    if natural:
        return "terminal_observed", "otv_natural_scene_run", facts, [
            "natural stop accepted only for the exact ordered manifest scene IDs",
            "audio playback was not accepted as AV evidence",
        ]
    return "terminal_partial", "otv_actual_run_partial", facts, [
        "actual run did not meet natural-stop acceptance",
        "partial SCENE_DONE events are not promoted to scene_complete",
        "no AV pass claimed",
    ]


def _ot_run_closure_receipt(data: dict, entry: dict,
                            closure_correction: dict | None = None) -> tuple[str, str, dict, list[str]]:
    run = data.get("actual_run") or {}
    result = str(run.get("result") or "")
    module = str(run.get("last_scene_module") or "")
    partial_scene = Path(module).stem.lower() if module else ""
    target_module = str(run.get("stop_target") or "")
    target_scene = Path(target_module).stem.lower() if target_module else ""
    target_reached = run.get("target_reached")
    if target_reached is None and result == "incomplete: process exited before target":
        target_reached = False
    facts = {
        "schema": data.get("schema"), "run_id": data.get("run_id"), "result": result,
        "started_local": run.get("started_at_local"), "ended_local": run.get("ended_at_local"),
        "duration_sec": run.get("duration_sec"), "last_scene": run.get("last_scene"),
        "last_scene_module": module, "target_module": target_module, "target_scene": target_scene,
        "target_reached": target_reached, "done_seen": run.get("done_seen"),
        "stop_requested": run.get("stop_requested"),
        "partial_scene_ids": [partial_scene] if partial_scene and run.get("done_seen") else [],
        "incomplete_scene_ids": [target_scene] if target_scene and target_reached is False else [],
        "natural_scene_complete_ids": [], "process_state": run.get("process_state") or {},
        "raw_closure_marker_counts_untrusted": run.get("marker_counts") or {},
        "marker_counts_trust": "untrusted_for_body_voice_due_to_capture_counter_confusion",
        "capture_errors": [event for event in (run.get("events") or [])
                           if event.get("event") == "scene_capture_error"],
        "av_status": run.get("av_status"), "causality": run.get("causality"),
        "no_restart": data.get("no_restart"),
        "await_node_decision_before_repair_or_rerun": data.get("await_node_decision_before_repair_or_rerun"),
        "entry_note": str(entry.get("source") or entry.get("note") or ""),
    }
    correction = closure_correction or {}
    correction_data = correction.get("data") or {}
    progress = ((correction_data.get("root_cause") or {}).get("progress") or {})
    capture = ((correction_data.get("root_cause") or {}).get("capture") or {})
    correction_valid = bool(
        correction.get("sha_ok") is True
        and correction_data.get("schema") == "apeiria.ot-continuous-runner-repair-ready/1"
        and correction_data.get("thread") == "Apeiria thread 153"
        and correction_data.get("issue") == "ISSUE-20261011-02-original-fidelity"
        and str(correction.get("for_run_id") or "") == str(data.get("run_id") or "") == "live-153-01"
        and Path(str(progress.get("old_run_boundary_module") or "")).stem.lower() == partial_scene
        and progress.get("old_run_wait_input") == 52
        and progress.get("old_run_pace_advance") == 52
        and progress.get("old_run_pace_voice_end") == 50
        and progress.get("old_run_vm_done") == "status=vm_return"
        and str(progress.get("source_request") or "").startswith("scene_req=1/8")
        and "per-scene [OTK10] DONE" in str(progress.get("cause") or "")
        and capture.get("independent") is True
        and "GetDIBits" in str(capture.get("additional_capture_defect") or "")
        and "PrintWindow" in str(capture.get("api") or "")
    )
    diagnosis = {"path": correction.get("path"), "sha256": correction.get("sha256"),
                 "sha_ok": correction.get("sha_ok", False), "applied": correction_valid}
    if correction_valid:
        diagnosis.update({
            "run_id": data.get("run_id"), "root_cause": progress.get("cause"),
            "progress": {"wait_input": progress.get("old_run_wait_input"),
                         "advance": progress.get("old_run_pace_advance"),
                         "voice_end": progress.get("old_run_pace_voice_end"),
                         "vm_done": progress.get("old_run_vm_done"),
                         "host_status": progress.get("host_status"),
                         "source_request": progress.get("source_request"),
                         "boundary_module": progress.get("old_run_boundary_module")},
            "capture": {"independent": capture.get("independent"),
                        "additional_capture_defect": capture.get("additional_capture_defect"),
                        "exception": capture.get("exception"), "api": capture.get("api")},
            "repair_ready_status": correction_data.get("status"),
            "new_run_started": not bool(correction_data.get("no_game_started")),
        })
        facts["causality"] = (
            "old runner treated per-scene DONE as whole-run terminal and terminated before host continuation; "
            "PrintWindow/GetDIBits capture defects are independent"
        )
    facts["corrected_diagnosis"] = diagnosis
    return "terminal_partial", "ot_run_closure_partial", facts, [
        "process exited before the requested target; done_seen/SCENE_DONE is progress, not scene_complete",
        "old body/voice counters are not reliable due to capture counter confusion",
        "capture defects are independent of the old runner's global-terminal-on-scene-DONE exit",
        "AV remains pending human review; no pass claimed",
        "retain this partial run and await a new owned actual-run receipt after existing repair; do not replay it",
    ]


def _receipt_state_from_schema(data: dict, entry: dict | None = None,
                               interruption: dict | None = None,
                               closure_correction: dict | None = None) -> tuple[str, str, dict, list[str]]:
    schema = str(data.get("schema") or "")
    if schema == "otv-continuous-scene-run/1":
        return _otv_run_receipt(data, entry or {}, interruption)
    if schema == "apeiria.ot-continuous-choice-run-closure/2":
        return _ot_run_closure_receipt(data, entry or {}, closure_correction)
    if schema == "r-m1-scene-run-receipt/1":
        claims = data.get("claims") or {}
        scan = data.get("scan") or {}
        stop = str(data.get("stop_reason") or "")
        state = ("terminal_blocked" if stop in ("blocked", "failed", "timeout")
                 else "terminal_observed" if claims.get("scene_complete") or claims.get("natural_eof")
                 or claims.get("choice_pending") else "terminal_partial")
        facts = {
            "schema": schema, "stop_reason": stop, "exit_code": data.get("exit_code"),
            "claims": claims, "legal_initial_state": data.get("legal_initial_state"),
            "initial_state": data.get("initial_state"), "started_at": data.get("started_at"),
            "ended_at": data.get("ended_at"),
            "last_terminal": scan.get("last_terminal"), "last_offset": scan.get("last_offset"),
            "block_lines": scan.get("block_lines") or [],
            "target_9203_seen": scan.get("target_9203_seen"),
            "cross_source_switch": data.get("cross_source_switch"),
            "text_events": scan.get("text_events"), "voice_events": scan.get("voice_events"),
            "bgm_events": scan.get("bgm_events"), "se_events": scan.get("se_events"),
        }
        return state, "actual_run", facts, list(data.get("non_claims") or [])
    if schema == "ota-thread131-structured-log-summary/1":
        facts = {
            "schema": schema, "actual_return_903": data.get("actual_return_903"),
            "actual_return_903_marker": data.get("actual_return_903_marker"),
            "parent_body_linked": data.get("parent_body_linked"),
            "parent_body_consumed": data.get("parent_body_consumed"),
            "stop_reason": data.get("stop_reason"),
            "failure_source_offset": data.get("failure_source_offset"),
            "wait_count": data.get("wait_count"), "text_calls": data.get("text_calls"),
            "native_abi_unbound": data.get("native_abi_unbound"),
            "typed_blockers": data.get("typed_blockers"),
            "crash_capture": {
                "returncode": (data.get("crash_capture") or {}).get("returncode"),
                "first_chance_exceptions_count": (data.get("crash_capture") or {}).get("first_chance_exceptions_count"),
                "second_chance_exceptions_count": (data.get("crash_capture") or {}).get("second_chance_exceptions_count"),
            },
        }
        return "terminal_blocked", "actual_run", facts, []
    if schema == "otv-rootcause-wave-integration-verification/1":
        runs = data.get("runs") or []
        facts = {
            "schema": schema, "run_count": len(runs),
            "target_observed_runs": sum(1 for run in runs if run.get("target_observed")),
            "host_statuses": [run.get("host_status") for run in runs],
            "known_limits": data.get("known_limits") or [],
            "post_fix_retest": data.get("post_fix_retest") or {},
        }
        return "terminal_partial", "component_fixture_not_natural", facts, data.get("known_limits") or []
    if schema == "apeiria.scene-readiness.v1":
        facts = {"schema": schema, "generated_at": data.get("generated_at"),
                 "denominators": data.get("denominators") or {},
                 "version": data.get("version")}
        return "pending", "readiness_handoff", facts, data.get("limitations") or []
    if schema == "otv-entry-catalog/1":
        facts = {"schema": schema, "classification": data.get("classification") or {},
                 "entry_module_scenes": (data.get("classification") or {}).get("entry_module_scenes")}
        return "source_ready", "legal_entry_catalog", facts, ["not a runtime or AV pass"]
    if schema == "apeiria.ot-resource-binding-receipt/1":
        facts = {"schema": schema, "status": data.get("status"),
                 "counts": data.get("counts") or {}, "layers": data.get("layers") or {}}
        return "source_ready", "resource_binding_delivered", facts, data.get("not_claimed") or []
    if schema == "apeiria.ot-consumer-binding-capability-delta/1":
        facts = {"schema": schema, "layers": data.get("layers") or {},
                 "scenes": data.get("scenes") or {}, "gaps": data.get("gaps") or []}
        return "source_ready", "resource_binding_capability_delta", facts, data.get("not_claimed") or []
    if schema == "ot-native-support-gap-override/1":
        facts = {"schema": schema, "counts": data.get("counts") or {},
                 "handlers": data.get("handlers") or []}
        return "source_ready", "handler_source_implemented", facts, [
            "24-scene AV pass", "script choice-branch variable mapping",
            "remaining system/library unknown sites"]
    if schema == "r-frame-family-resource-delta/1":
        facts = {"schema": schema, "root_cause": data.get("root_cause"),
                 "affected_scene_ids": data.get("affected_scene_ids") or [],
                 "report_delta": data.get("report_delta") or {},
                 "checks": data.get("checks") or {},
                 "runtime_checks": data.get("runtime_checks") or {},
                 "not_claimed": data.get("not_claimed") or []}
        return "source_ready", "resource_family_delta", facts, data.get("not_claimed") or []
    if schema == "apeiria.scene-readiness.delta/1":
        facts = {"schema": schema, "root_cause": data.get("root_cause") or {},
                 "machine_delta": data.get("machine_delta") or {},
                 "denominators": data.get("denominators") or {}}
        return "source_ready", "root_cause_delta", facts, data.get("consumer_notes") or []
    if schema == "r-readiness-voice-catalog-delta/1":
        facts = {"schema": schema, "residual_issues": data.get("residual_issues") or {},
                 "voice_catalog": data.get("voice_catalog") or {},
                 "acceptance": data.get("acceptance") or {}}
        return "source_ready", "voice_catalog_delta", facts, ["runtime voice proof false", "human AV false"]
    if schema.startswith("ota-scene-control-family"):
        facts = {"schema": schema, "denominator": data.get("denominator") or {},
                 "claims": data.get("claims") or {}, "affected": data.get("affected") or {},
                 "residuals": data.get("residuals") or []}
        return "source_ready", "ota_consumer_source", facts, data.get("residuals") or []
    if schema.startswith("ota-object-presentation"):
        facts = {"schema": schema, "family_scope": data.get("family_scope") or {},
                 "capability_overlay_estimate": data.get("capability_overlay_estimate") or {},
                 "remaining_unknown": data.get("remaining_unknown") or [],
                 "limits": data.get("limits") or []}
        return "source_ready", "ota_consumer_source", facts, data.get("limits") or []
    if schema == "apeiria.ot-resource-materialization-plan/1":
        facts = {"schema": schema, "rows": len(data.get("rows") or []),
                 "target_root": data.get("target_root"), "scope": data.get("scope")}
        return "pending", "materialization_plan_frozen", facts, ["no decode performed"]
    if schema == "dsh-runtime-live-identity/1":
        facts = {"schema": schema, "state": data.get("state"), "label": data.get("label"),
                 "game_pid": data.get("game_pid"), "one_shot": data.get("one_shot")}
        return "inflight", "live_identity", facts, []
    if schema == "dsh-runtime-no-more/1":
        facts = {"schema": schema, "state": data.get("state"), "label": data.get("label"),
                 "game_pid": data.get("game_pid"), "actual_start": data.get("actual_start"),
                 "tvp_left": data.get("tvp_left"), "owner_left_running": data.get("owner_left_running")}
        return "terminal", "no_more", facts, []
    if "done_seen" in data or "reached_choice" in data:
        facts = {"schema": schema, "done_seen": data.get("done_seen"),
                 "text_lines": data.get("text_lines"), "reached_choice": data.get("reached_choice"),
                 "blocked_by": data.get("blocked_by"), "duration_sec": data.get("duration_sec"),
                 "console_log": data.get("console_log")}
        return ("terminal_blocked" if not data.get("reached_choice") and data.get("blocked_by")
                else "terminal_partial"), "actual_run", facts, ["choice/AV pass not claimed"]
    if "full_scene_result" in data:
        result = data.get("full_scene_result") or {}
        facts = {"schema": schema, "status": data.get("status"), "full_scene_result": result,
                 "implementation_aware": data.get("implementation_aware") or {},
                 "static_readiness": data.get("static_readiness") or {}}
        return ("terminal_blocked" if not result.get("reached_choice") else "terminal_partial",
                "actual_run", facts, data.get("not_claimed") or [])
    facts = {"schema": schema, "keys": sorted(data.keys())[:40]}
    return "source_ready", "generic_source", facts, []


def normalize_owner_receipts(manifest: dict) -> list[dict]:
    candidates = []
    corrections = {str(row.get("id")): row for row in manifest.get("h60_corrections") or []
                   if row.get("id")}
    for entry in manifest.get("receipts") or []:
        candidates.append((entry, _as_path(entry.get("path", ""))))
    for glob in manifest.get("receipt_globs") or []:
        pattern = str(glob.get("glob") or "")
        if not pattern:
            continue
        try:
            matches = sorted(ISSUE.glob(pattern))
        except (OSError, ValueError):
            matches = []
        for path in matches[:120]:
            if path.is_file():
                merged = dict(glob)
                merged["path"] = str(path)
                candidates.append((merged, path))
    seen = set()
    receipts = []
    for entry, path in candidates:
        key = str(path).lower()
        if key in seen:
            continue
        seen.add(key)
        fact = file_fact(path)
        data = None
        if fact["exists"] and path.suffix.lower() == ".json":
            try:
                data = read_json(path)
            except (OSError, ValueError) as exc:
                data = None
                fact["read_error"] = str(exc)
        if data is None:
            state, kind, facts, not_claimed = "pending", "unreadable_receipt", {}, []
        else:
            interruption = None
            correction = corrections.get(str(entry.get("interruption_correction_id") or ""))
            if correction:
                correction_path = _as_path(correction.get("evidence", ""))
                correction_fact = file_fact(correction_path)
                correction_sha = str(correction.get("sha256") or "").lower()
                correction_data = None
                if correction_fact["exists"] and correction_path.suffix.lower() == ".json":
                    try:
                        correction_data = read_json(correction_path)
                    except (OSError, ValueError):
                        correction_data = None
                interruption = {
                    "data": correction_data, "path": correction_fact["path"],
                    "sha256": correction_fact["sha256"],
                    "sha_ok": bool(correction_fact["exists"] and correction_data
                                   and (not correction_sha
                                        or correction_fact["sha256"].lower() == correction_sha)),
                }
            closure_correction = None
            correction_spec = entry.get("closure_correction") or {}
            if correction_spec:
                correction_path = _as_path(correction_spec.get("path", ""))
                correction_fact = file_fact(correction_path)
                correction_sha = str(correction_spec.get("sha256") or "").lower()
                correction_data = None
                if correction_fact["exists"] and correction_path.suffix.lower() == ".json":
                    try:
                        correction_data = read_json(correction_path)
                    except (OSError, ValueError):
                        correction_data = None
                closure_correction = {
                    "data": correction_data, "path": correction_fact["path"],
                    "sha256": correction_fact["sha256"],
                    "for_run_id": correction_spec.get("for_run_id"),
                    "sha_ok": bool(correction_fact["exists"] and correction_data
                                   and (not correction_sha
                                        or correction_fact["sha256"].lower() == correction_sha)),
                }
            state, kind, facts, not_claimed = _receipt_state_from_schema(
                data, entry, interruption, closure_correction)
            identity_spec = entry.get("process_identity_evidence") or {}
            if identity_spec:
                identity_path = _as_path(identity_spec.get("path", ""))
                identity_fact = file_fact(identity_path)
                identity_sha = str(identity_spec.get("sha256") or "").lower()
                identity_data = None
                if identity_fact["exists"] and identity_path.suffix.lower() == ".json":
                    try:
                        identity_data = read_json(identity_path)
                    except (OSError, ValueError):
                        identity_data = None
                owned = (identity_data or {}).get("owned_process") or {}
                process = facts.get("process_identity") or {}
                identity_sha_ok = bool(
                    identity_fact["exists"] and identity_data
                    and (not identity_sha or identity_fact["sha256"].lower() == identity_sha))
                identity_matches = bool(
                    identity_sha_ok
                    and (identity_data or {}).get("schema") == "otv-continuous-scene-owned-process/1"
                    and owned.get("owned") is True
                    and owned.get("run_id") == facts.get("run_id")
                    and owned.get("pid") == process.get("pid")
                    and str(owned.get("creation_filetime_exact") or owned.get("creation_time") or "")
                        == str(process.get("creation_filetime_exact") or "")
                )
                facts["owned_process_evidence"] = {
                    "path": identity_fact["path"], "sha256": identity_fact["sha256"],
                    "expected_sha256": identity_sha, "sha_ok": identity_sha_ok,
                    "run_id": owned.get("run_id"), "pid": owned.get("pid"),
                    "creation_filetime_exact": str(owned.get("creation_filetime_exact")
                                                    or owned.get("creation_time") or ""),
                    "started_local": owned.get("started_local"),
                    "identity_matches_receipt": identity_matches,
                }
        expected = str(entry.get("sha256", "")).lower()
        sha_ok = bool(fact["exists"] and (not expected or fact["sha256"].lower() == expected))
        receipt_id = str(entry.get("id") or (path.stem + "-" + fact["sha256"][:8]))
        scene_ids = entry.get("scene_ids") or []
        if str(data.get("schema") if data else "") == "otv-continuous-scene-run/1":
            scene_ids = list(dict.fromkeys((facts.get("natural_scene_complete_ids") or [])
                                           + (facts.get("partial_scene_ids") or [])
                                           + (facts.get("incomplete_scene_ids") or [])))
        elif str(data.get("schema") if data else "") == "apeiria.ot-continuous-choice-run-closure/2":
            scene_ids = facts.get("partial_scene_ids") or scene_ids
        elif not scene_ids and data:
            if data.get("scene_id"):
                scene_ids = [data.get("scene_id")]
            elif data.get("scene"):
                scene_ids = [data.get("scene")]
        receipts.append({
            "receipt_id": receipt_id,
            "owner": str(entry.get("owner") or ""),
            "version": str(entry.get("version") or ""),
            "kind": str(entry.get("kind") or kind),
            "adapter_kind": kind,
            "path": fact["path"], "bytes": fact["bytes"],
            "mtime": path.stat().st_mtime if path.is_file() else 0,
            "sha256": fact["sha256"], "expected_sha256": expected, "sha_ok": sha_ok,
            "state": state if sha_ok else "stale",
            "scene_ids": scene_ids,
            "facts": facts,
            "not_claimed": not_claimed,
            "source": entry.get("source") or "explicit_manifest",
        })
    # Pair dsh live identity files with their no-more file.  A live label with
    # no no-more file is a real inflight owner run; the queue must attach to it
    # instead of starting a duplicate game.
    for spec in manifest.get("runtime_identity_globs") or []:
        live_paths = sorted(ISSUE.glob(str(spec.get("live") or "")))
        done_paths = {path.name.replace("no-more", "live-identity").lower(): path
                      for path in ISSUE.glob(str(spec.get("done") or ""))}
        for path in live_paths[:120]:
            if not path.is_file():
                continue
            data = read_json(path)
            label = str(data.get("label") or "")
            done_key = path.name.replace("live-identity", "no-more").lower()
            done = done_paths.get(path.name.replace("live-identity", "no-more").lower())
            # The done naming is dsh-runtime-no-more-<label>.json; match by label.
            done = next((p for p in done_paths.values() if label and label in p.name), done)
            fact = file_fact(path)
            rid = "live-" + (label or path.stem)
            if rid in {row["receipt_id"] for row in receipts}:
                continue
            if done is not None and done.is_file():
                continue
            receipts.append({
                "receipt_id": rid,
                "owner": str(spec.get("owner") or ""),
                "version": str(spec.get("version") or ""),
                "kind": "runtime_identity",
                "adapter_kind": "live_identity",
                "path": fact["path"], "bytes": fact["bytes"],
                "mtime": path.stat().st_mtime,
                "sha256": fact["sha256"], "expected_sha256": "", "sha_ok": True,
                "state": "inflight",
                "scene_ids": list(spec.get("scene_ids") or []),
                "facts": {"schema": data.get("schema"), "state": data.get("state"),
                          "label": label, "game_pid": data.get("game_pid"),
                          "one_shot": data.get("one_shot")},
                "not_claimed": ["inflight identity is not a completed run"],
                "source": "runtime_identity_glob",
            })
    receipts.sort(key=lambda row: (row["owner"], row["version"], row["receipt_id"]))
    return receipts


def _otv_command(recipe: dict, candidate: str, output: Path) -> str:
    runner = recipe.get("runner") or {}
    stop = str(runner.get("stop_scene") or recipe.get("scene_id") or "")
    parts = [
        'py -3 -B "%s"' % OTV_TOOL,
        '--candidate "%s"' % candidate,
        '--output "%s"' % output,
        '--stop-scene "%s"' % stop,
        '--audio on',
    ]
    for item in runner.get("selection") or []:
        parts.append("--selection %s" % item)
    return " ".join(parts)


def _queue_item_base(queue_id: str, version: str, owner: str, kind: str,
                     state: str, scene_ids: list[str], priority: int) -> dict:
    return {
        "queue_id": queue_id, "version": version, "owner": owner, "kind": kind,
        "state": state, "substate": "", "scene_ids": list(scene_ids),
        "scene_count": len(scene_ids),
        "priority": priority, "recipe": {}, "command": "", "command_check": "",
        "command_after_dependency": "", "candidate": "", "output": "",
        "output_guard": "", "dependencies": [], "blocked_reason": "",
        "root_cause": "", "source_evidence": [], "last_receipt": None,
        "reuse": False, "do_not_replay": False, "notes": [],
    }


def _apply_receipt_to_item(item: dict, receipt: dict | None) -> None:
    if not receipt:
        return
    item["last_receipt"] = {
        "receipt_id": receipt["receipt_id"], "path": receipt["path"],
        "sha256": receipt["sha256"], "state": receipt["state"],
        "adapter_kind": receipt["adapter_kind"], "facts": receipt["facts"],
    }
    item["source_evidence"].append({
        "path": receipt["path"], "sha256": receipt["sha256"],
        "role": "owner_receipt:" + receipt["receipt_id"],
    })
    if receipt["state"] == "inflight":
        item["state"] = "inflight"
        item["substate"] = "live_owner_process"
        item["blocked_reason"] = "owner process is live; do not start a duplicate game"
    elif receipt["state"].startswith("terminal"):
        item["state"] = "terminal"
        item["substate"] = receipt["state"]
        item["blocked_reason"] = "terminal attempt; reuse the receipt and continue only the related common cause"
        item["do_not_replay"] = True
    elif receipt["state"] == "pending":
        item["state"] = "pending"
        item["substate"] = item["substate"] or receipt["adapter_kind"]


def _receipt_rel_match(path: str, pattern: str) -> bool:
    try:
        rel = Path(path).relative_to(ISSUE).as_posix()
    except ValueError:
        rel = Path(path).as_posix()
    try:
        return Path(rel).match(pattern)
    except ValueError:
        return False


def _apply_otv_runtime_receipt(item: dict, receipt: dict) -> None:
    facts = receipt.get("facts") or {}
    sid = (item.get("scene_ids") or [""])[0]
    if sid not in set(facts.get("natural_scene_complete_ids") or []) and \
            sid not in set(facts.get("partial_scene_ids") or []) and \
            sid not in set(facts.get("incomplete_scene_ids") or []):
        return
    item["last_receipt"] = {
        "receipt_id": receipt["receipt_id"], "path": receipt["path"],
        "sha256": receipt["sha256"], "state": receipt["state"],
        "adapter_kind": receipt["adapter_kind"], "facts": facts,
    }
    item["source_evidence"].append({
        "path": receipt["path"], "sha256": receipt["sha256"],
        "role": "owner_receipt:" + receipt["receipt_id"],
    })
    item["command"] = ""
    item["command_check"] = ""
    item["command_after_dependency"] = ""
    item["scene_complete"] = False
    if sid in set(facts.get("natural_scene_complete_ids") or []) and \
            receipt.get("state") == "terminal_observed":
        item["state"] = "terminal"
        item["substate"] = "natural_machine_scene_complete"
        item["scene_complete"] = True
        item["scene_complete_ids"] = [sid]
        item["reuse"] = True
        item["do_not_replay"] = True
        item["blocked_reason"] = "natural stop receipt accepted for this exact scene; no AV pass inferred"
        return
    item["reuse"] = True
    item["do_not_replay"] = True
    run_id = str(facts.get("run_id") or receipt["receipt_id"])
    if sid in set(facts.get("partial_scene_ids") or []):
        item["state"] = "terminal"
        item["substate"] = receipt.get("state")
        item["blocked_reason"] = (
            "partial SCENE_DONE retained as attempt evidence; not natural completion; do not replay this scene"
        )
        item.setdefault("notes", []).extend(receipt.get("not_claimed") or [])
    elif sid in set(facts.get("incomplete_scene_ids") or []):
        item["state"] = "pending"
        item["substate"] = ("interrupted_run_followup_receipt_required"
                             if receipt.get("state") == "terminal_interrupted"
                             else "partial_run_followup_receipt_required")
        item["dependencies"] = ["fresh-runtime-receipt:" + run_id]
        item["blocked_reason"] = (
            "%s ended before a natural stop; await a fresh receipt for this scene instead of replaying the attempt"
            % run_id
        )


def build_queue(rows: list[dict], meta: dict, receipts: list[dict],
                manifest: dict, out: Path) -> dict:
    items = []
    by_receipt = {row["receipt_id"]: row for row in receipts}
    by_scene = {}
    for receipt in receipts:
        for sid in receipt.get("scene_ids") or []:
            by_scene.setdefault((receipt.get("version"), sid), []).append(receipt)
    queue_cfg = manifest.get("queue") or {}
    for seed in queue_cfg.get("batch_items") or []:
        item = _queue_item_base(
            str(seed.get("id")), str(seed.get("version") or ""),
            str(seed.get("owner") or ""), str(seed.get("kind") or "batch"),
            str(seed.get("state") or "pending"), list(seed.get("scene_ids") or []),
            int(seed.get("priority") or 1000))
        item.update({
            "substate": str(seed.get("substate") or ""),
            "scene_count": int(seed.get("scene_count") or len(seed.get("scene_ids") or [])),
            "root_cause": str(seed.get("root_cause") or ""),
            "dependencies": list(seed.get("dependencies") or []),
            "blocked_reason": str(seed.get("blocked_reason") or ""),
            "command": str(seed.get("command") or ""),
            "command_check": str(seed.get("command_check") or ""),
            "command_after_dependency": str(seed.get("command_after_dependency") or ""),
            "candidate": str(seed.get("candidate") or ""),
            "output": str(seed.get("output") or ""),
            "output_guard": str(seed.get("output_guard") or ""),
            "reuse": bool(seed.get("reuse")),
            "do_not_replay": bool(seed.get("do_not_replay")),
            "notes": list(seed.get("notes") or []),
        })
        recipe_path = seed.get("recipe_path")
        if recipe_path:
            fact = file_fact(_as_path(recipe_path))
            expected = str(seed.get("recipe_sha256") or "").lower()
            item["recipe"] = {
                "path": fact["path"], "sha256": fact["sha256"], "bytes": fact["bytes"],
                "sha_ok": bool(fact["exists"] and (not expected or fact["sha256"].lower() == expected)),
            }
            item["source_evidence"].append({
                "path": fact["path"], "sha256": fact["sha256"], "role": "recipe",
            })
        for evidence in seed.get("source_evidence") or []:
            fact = file_fact(_as_path(evidence.get("path", "")))
            item["source_evidence"].append({
                "path": fact["path"], "sha256": fact["sha256"],
                "role": evidence.get("role") or "source",
            })
        receipt = None
        if seed.get("receipt_latest_glob"):
            matches = [row for row in receipts
                       if _receipt_rel_match(row["path"], str(seed.get("receipt_latest_glob")))]
            if matches:
                receipt = max(matches, key=lambda row: row.get("mtime", 0))
        if receipt is None and seed.get("receipt_latest_scene"):
            matches = by_scene.get((seed.get("version"), seed.get("receipt_latest_scene"))) or []
            preferred = [row for row in matches
                         if row.get("adapter_kind") in ("actual_run", "live_identity")]
            if preferred:
                matches = preferred
            if matches:
                receipt = max(matches, key=lambda row: row.get("mtime", 0))
        if receipt is None:
            receipt = by_receipt.get(str(seed.get("receipt_id") or ""))
        if receipt is None and seed.get("receipt_scene"):
            matches = by_scene.get((seed.get("version"), seed.get("receipt_scene"))) or []
            receipt = matches[-1] if matches else None
        _apply_receipt_to_item(item, receipt)
        items.append(item)

    otv = meta.get("otv_entry") or {}
    recipes_path = _as_path(otv.get("recipes_path", "")) if otv.get("recipes_path") else None
    catalog_path = _as_path(otv.get("catalog_path", "")) if otv.get("catalog_path") else None
    if recipes_path and recipes_path.is_file() and catalog_path and catalog_path.is_file():
        recipes = read_json(recipes_path)
        catalog = read_json(catalog_path)
        candidate = str(queue_cfg.get("otv_candidate") or "")
        observed = set(otv.get("observed_scene_ids") or [])
        observed.update(meta.get("otv_observed_scene_ids") or [])
        if observed:
            natural_scene_complete_ids = sorted({
                sid for receipt in receipts
                if receipt.get("state") == "terminal_observed"
                and receipt.get("adapter_kind") == "otv_natural_scene_run"
                for sid in ((receipt.get("facts") or {}).get("natural_scene_complete_ids") or [])
            })
            item = _queue_item_base(
                "otv-observed-34", "OTV", "node5/120", "observed_reuse",
                "terminal", sorted(observed), 5)
            item.update({
                "substate": "observed_reuse",
                "blocked_reason": "34 observed = 25 historical auto/muted + 8 natural + 1 entry; reuse, do not replay",
                "reuse": True, "do_not_replay": True,
                "scene_complete_ids": natural_scene_complete_ids,
                "source_evidence": [
                    {"path": otv.get("catalog_path", ""), "sha256": otv.get("catalog_sha256", ""),
                     "role": "entry_catalog"},
                    {"path": meta.get("reports", {}).get("OTV", {}).get("path", ""),
                     "sha256": meta.get("reports", {}).get("OTV", {}).get("sha256", ""),
                     "role": "current_readiness"},
                ],
                "notes": ["observed coverage is not scene_complete or AV pass"],
            })
            items.append(item)
        for sid, recipe in (recipes.get("entries") or {}).items():
            cls = str(recipe.get("entry_class") or "unknown")
            if cls == "observed_reference":
                continue
            item = _queue_item_base(
                "otv-entry-" + sid.lower(), "OTV", "node5/120", "legal_entry_recipe",
                "pending", [sid], 1000 + int(recipe.get("path_edges") or 0))
            item.update({
                "substate": cls,
                "recipe": {"path": loc(recipes_path), "sha256": file_fact(recipes_path)["sha256"],
                           "status": recipe.get("status"), "execution": recipe.get("execution")},
                "candidate": candidate,
                "output": str(out / "runs" / ("otv-" + sid.lower())),
                "output_guard": "new_or_empty",
                "source_evidence": [
                    {"path": loc(recipes_path), "sha256": file_fact(recipes_path)["sha256"],
                     "role": "entry_recipes"},
                    {"path": loc(catalog_path), "sha256": file_fact(catalog_path)["sha256"],
                     "role": "entry_catalog"},
                ],
                "notes": [recipe.get("runner", {}).get("note", "")],
            })
            command = _otv_command(recipe, candidate, Path(item["output"])) if candidate else ""
            item["command_after_dependency"] = command
            if cls == "state_proven_execution_ready" and candidate:
                item["state"] = "ready"
                item["substate"] = "legal_recipe_state_proven"
                item["command"] = command
                item["command_check"] = command + " --check"
                representative = {"S01_04L": 1, "S02_05E": 2, "S03_03I": 3,
                                  "S01_05A": 4, "S02_03G": 5}
                item["priority"] = representative.get(sid, 100 + int(recipe.get("path_edges") or 0))
            elif cls == "state_proven_execution_patch":
                item["substate"] = "loader_patch_required"
                item["dependencies"] = ["otv-loader-patch-142"]
                item["blocked_reason"] = "S04_03E branch-local loader patch not consumed by writer 120"
            elif cls == "path_proven_post_clear":
                item["substate"] = "postclear_state_required"
                item["dependencies"] = ["otv-postclear-state"]
                item["blocked_reason"] = "requires caller post-clear globals one_clear/two_clear/three_clear=1"
            else:
                item["substate"] = "entry_semantics_blocked"
                item["blocked_reason"] = "entry semantics/unknown initial state not proven"
            runtime_receipts = [receipt for receipt in by_scene.get(("OTV", sid), [])
                                if receipt.get("kind") == "actual_run"]
            if runtime_receipts:
                _apply_otv_runtime_receipt(item, max(runtime_receipts,
                                                     key=lambda row: row.get("mtime", 0)))
            items.append(item)
        for scene_id in otv.get("blocked_scene_ids") or []:
            item = _queue_item_base(
                "otv-blocked-" + scene_id.lower(), "OTV", "node5/120", "blocked_entry",
                "pending", [scene_id], 900)
            item.update({
                "substate": "entry_semantics_blocked",
                "blocked_reason": "P01_01B task 445 NextScene target is outside the 463 index; do not skip",
                "source_evidence": [{"path": otv.get("catalog_path", ""),
                                     "sha256": otv.get("catalog_sha256", ""), "role": "entry_catalog"}],
            })
            items.append(item)
    # Stable order: ready first (short routes first), then pending/terminal.
    state_rank = {"ready": 0, "inflight": 1, "pending": 2, "terminal": 3}
    items.sort(key=lambda item: (state_rank.get(item["state"], 9),
                                 int(item.get("priority") or 9999), item["queue_id"]))
    summary = Counter(item["state"] for item in items)
    by_owner = Counter(item["owner"] for item in items)
    by_version = Counter(item["version"] for item in items)
    scene_complete_ids = sorted({sid for item in items
                                 for sid in (item.get("scene_complete_ids") or [])})
    legal_recipe_ready = int((meta.get("otv_entry") or {}).get("class_counts", {})
                             .get("state_proven_execution_ready", 0))
    return {
        "schema": "four-version-scene-queue/1",
        "generated_at": now_local(),
        "source_manifest": loc(_as_path(meta.get("manifest_path", ""))) if meta.get("manifest_path") else "",
        "summary": {
            "items_total": len(items),
            "by_state": dict(summary),
            "by_owner": dict(by_owner),
            "by_version": dict(by_version),
            "ready": summary.get("ready", 0),
            "pending": summary.get("pending", 0),
            "inflight": summary.get("inflight", 0),
            "terminal": summary.get("terminal", 0),
            "candidate_note": "OTV ready commands use the proven 121 candidate; 120 may substitute its final candidate without changing recipe selection",
            "pending_scene_count": sum(int(item.get("scene_count") or 0)
                                        for item in items if item["state"] == "pending"),
            "ready_scene_count": sum(int(item.get("scene_count") or 0)
                                      for item in items if item["state"] == "ready"),
            "legal_recipe_ready": legal_recipe_ready,
            "scene_complete": len(scene_complete_ids),
            "scene_complete_ids": scene_complete_ids, "av_pass": 0,
        },
        "policy": {
            "ready": "registered legal recipe/command, dependencies satisfied; execution belongs to the owner",
            "pending": "legal work not executable yet: patch/state/resource/handoff or unknown semantics",
            "inflight": "live owner process; do not start a duplicate game",
            "terminal": "terminal attempt or observed reuse; do not replay unchanged evidence",
            "owner_execution_note": "node3 schedules <=2 games; this consumer does not start a game or waiter",
            "no_scheduler": True, "no_game_start": True, "no_waiter": True,
        },
        "items": items,
    }


def build_next_actions(queue: dict, root_causes: dict, limit: int = 20) -> dict:
    ready = [item for item in queue["items"] if item["state"] == "ready"]
    pending = [item for item in queue["items"] if item["state"] == "pending"]
    inflight = [item for item in queue["items"] if item["state"] == "inflight"]
    terminal = [item for item in queue["items"] if item["state"] == "terminal"]
    actions = []
    for item in ready[:limit]:
        actions.append({
            "queue_id": item["queue_id"], "version": item["version"],
            "owner": item["owner"], "scene_ids": item["scene_ids"],
            "command": item["command"], "command_check": item["command_check"],
            "recipe": item["recipe"], "source_evidence": item["source_evidence"][:4],
            "note": "ready means legal to run; not a pass",
        })
    pending_actions = []
    for item in pending:
        if item.get("command_after_dependency") or item.get("dependencies"):
            pending_actions.append({
                "queue_id": item["queue_id"], "version": item["version"],
                "owner": item["owner"], "scene_ids": item["scene_ids"],
                "substate": item["substate"], "dependencies": item["dependencies"],
                "blocked_reason": item["blocked_reason"],
                "command_after_dependency": item["command_after_dependency"],
            })
    return {
        "schema": "four-version-scene-next-actions/1",
        "generated_at": now_local(),
        "ready_total": len(ready),
        "actions": actions,
        "pending_with_command_total": len(pending_actions),
        "pending_with_command_sample": pending_actions[:limit],
        "inflight": [{"queue_id": item["queue_id"], "owner": item["owner"],
                      "blocked_reason": item["blocked_reason"]} for item in inflight],
        "terminal_reuse": [{"queue_id": item["queue_id"], "substate": item["substate"],
                            "scene_count": int(item.get("scene_count") or len(item["scene_ids"]))}
                           for item in terminal],
        "next_batch": root_causes.get("batches", []),
        "owner_execution_note": "node3 schedules <=2 games; priority 120 centralized representative then 131; this consumer does not start a game or waiter",
        "do_not": [
            "do not start a game/waiter from this entry",
            "do not replay terminal observed evidence",
            "do not mark recipe-ready scenes as runtime/AV pass",
            "do not launch all recipe commands as one batch; owner 120 runs a representative first under node3 slot policy",
            "do not skip pending legal recipes with unknown/patch/postclear state",
        ],
    }


def group_owner_packages(queue: dict) -> dict:
    groups = {}
    for item in queue["items"]:
        if item["state"] != "pending":
            continue
        key = (item["owner"], item["version"], item["root_cause"] or item["substate"])
        row = groups.setdefault(key, {
            "owner": item["owner"], "version": item["version"],
            "root_cause_or_substate": item["root_cause"] or item["substate"],
            "queue_ids": [], "scene_ids": [], "dependencies": [], "blocked_reasons": [],
            "scene_count": 0,
        })
        row["queue_ids"].append(item["queue_id"])
        row["scene_ids"].extend(item["scene_ids"])
        row["scene_count"] += int(item.get("scene_count") or len(item["scene_ids"]))
        row["dependencies"].extend(item["dependencies"])
        if item["blocked_reason"]:
            row["blocked_reasons"].append(item["blocked_reason"])
    result = []
    for row in groups.values():
        row["unique_scene_count"] = len(set(row["scene_ids"]))
        row["dependencies"] = sorted(set(row["dependencies"]))
        row["blocked_reasons"] = list(dict.fromkeys(row["blocked_reasons"]))
        result.append(row)
    result.sort(key=lambda row: (row["owner"], row["version"], row["root_cause_or_substate"]))
    return {"schema": "four-version-scene-owner-queue/1", "generated_at": now_local(),
            "groups": result}


def build_root_cause_batches(meta: dict, receipts: list[dict], manifest: dict) -> dict:
    batches = []
    for seed in (manifest.get("root_cause_batches") or []):
        batch = dict(seed)
        batch.setdefault("status", "pending")
        batch["evidence"] = list(seed.get("evidence") or [])
        for evidence in batch["evidence"]:
            fact = file_fact(_as_path(evidence.get("path", "")))
            evidence.update({"exists": fact["exists"], "bytes": fact["bytes"],
                             "sha256": fact["sha256"]})
        batches.append(batch)
    # Add receipt-derived common causes when the manifest did not register them.
    known = {batch.get("id") for batch in batches}
    covered_owner_version = {(batch.get("owner"), batch.get("version"))
                             for batch in batches
                             if str(batch.get("status", "")).startswith("terminal")}
    for receipt in receipts:
        if receipt["state"] != "terminal_blocked":
            continue
        # A manifest-registered common-cause batch for the same owner/version
        # already covers the repeated per-run attempts (e.g. run148-04..09 or
        # OTA run27/28/29).  Do not create one root-cause batch per attempt.
        if (receipt.get("owner"), receipt.get("version")) in covered_owner_version:
            continue
        facts = receipt.get("facts") or {}
        block = ""
        if facts.get("block_lines"):
            block = facts["block_lines"][0]
        elif facts.get("crash_capture") and facts.get("native_abi_unbound"):
            block = "native_abi_unbound:" + ",".join(facts["native_abi_unbound"])
        elif facts.get("blocked_by"):
            block = facts["blocked_by"]
        if not block:
            continue
        rid = "receipt-" + receipt["receipt_id"]
        if rid in known:
            continue
        known.add(rid)
        batches.append({
            "id": rid, "version": receipt.get("version", ""),
            "owner": receipt.get("owner", ""), "root_cause": block,
            "status": "terminal_blocked",
            "evidence": [{"path": receipt["path"], "sha256": receipt["sha256"],
                          "exists": True, "role": receipt["receipt_id"]}],
            "next": "owner continues only the related common cause; unchanged evidence is reused",
        })
    return {"schema": "four-version-scene-root-cause-batches/1",
            "generated_at": now_local(), "batches": batches}



def _check(checks: list[dict], check_id: str, ok: bool, detail) -> None:
    checks.append({"id": check_id, "ok": bool(ok), "detail": detail})


def verify_consume(rows: list[dict], meta: dict, state: dict, queue: dict,
                   receipts: list[dict], manifest: dict, next_actions: dict,
                   out: Path) -> dict:
    expect = manifest.get("expect") or {}
    versions = Counter(row["version"] for row in rows)
    readiness = Counter(row["readiness"] for row in rows)
    checks = []
    _check(checks, "sources_sha",
           all(row["sha_ok"] for row in meta["sources"]) and all(row["sha_ok"] for row in receipts),
           {"sources": [{"id": row["id"], "sha_ok": row["sha_ok"]} for row in meta["sources"]],
            "receipts": [{"id": row["receipt_id"], "sha_ok": row["sha_ok"]} for row in receipts]})
    _check(checks, "no_apply_errors", not meta["errors"], meta["errors"])
    _check(checks, "denominators", versions == Counter(expect.get("denominators", {})),
           dict(versions))
    _check(checks, "scene_units_1441",
           len(rows) == 1441 and len({(r["version"], r["scene_id"]) for r in rows}) == 1441,
           len(rows))
    _check(checks, "report_counts",
           all(meta["reports"][group]["scene_count"] == count
               for group, count in (("R", 418), ("OT_OTA", 560), ("OTV", 463))),
           {group: meta["reports"][group]["scene_count"] for group in meta["reports"]})

    delta = meta["layers"].get("delta_application") or {}
    r_frame = delta.get("r141-frame-family") or {}
    r_callback = delta.get("r117-callback-scope") or {}
    ot_handler = delta.get("ot130-handler-491-501") or {}
    _check(checks, "r_frame_family",
           len(r_frame.get("affected_scene_ids") or []) == int(expect.get("r_frame_scenes", 28))
           and r_frame.get("runtime_verified") is False,
           r_frame)
    _check(checks, "r_callback_scope",
           len(r_callback.get("affected_scene_ids") or []) == int(expect.get("r_callback_scenes", 1))
           and r_callback.get("runtime_verified") is False,
           r_callback)
    _check(checks, "ot_handler_491_501",
           len(ot_handler.get("affected_scene_ids") or []) == int(expect.get("ot_handler_scenes", 24)),
           ot_handler)

    operand = meta["layers"].get("ot_operands") or {}
    oe = expect.get("ot_operand") or {}
    _check(checks, "ot_operand_layers",
           (operand.get("before") or {}).get("unknown_operands") == oe.get("unknown_before")
           and (operand.get("after") or {}).get("unknown_operands") == oe.get("unknown_after")
           and (operand.get("after") or {}).get("story_unknown_operands") == oe.get("story_after")
           and (operand.get("resolved") or {}).get("new_module_buffer_pointer") == oe.get("new_pointer")
           and (operand.get("resolved") or {}).get("statically_unreachable_reused") == oe.get("unreachable"),
           operand)

    binding = meta["layers"].get("ot_resource_binding") or {}
    bc = binding.get("counts") or {}
    be = expect.get("ot_binding") or {}
    _check(checks, "ot_resource_layers",
           all(bc.get(key) == value for key, value in be.items()),
           {"counts": bc, "layers": binding.get("layers")})

    material = meta["layers"].get("ot_materialization") or {}
    _check(checks, "ot_materialization_completed",
           material.get("status") == expect.get("ot_materialization_status", "completed_1311")
           and (material.get("counts") or {}).get("archive_only") == 0
           and (material.get("materialization_counts") or {}).get("completed") ==
           int(expect.get("ot_materialization_rows", 1311)),
           material)
    after = meta["layers"].get("ot_resource_binding_after") or {}
    ae = expect.get("ot_resource_after") or {}
    _check(checks, "ot_resource_after",
           all((after.get("totals") or {}).get(key) == value for key, value in ae.items()),
           after)

    ota = meta["layers"].get("ota_consumer_deltas") or []
    ota_expect = expect.get("ota_consumer") or []
    _check(checks, "ota_consumer_source_deltas",
           len(ota) == len(ota_expect) and all(
               any(row.get("scenes") == item.get("scenes") and row.get("records") == item.get("records")
                   for row in ota)
               for item in ota_expect),
           ota)

    entry = meta.get("otv_entry") or {}
    ee = expect.get("otv_entry") or {}
    class_counts = entry.get("class_counts") or {}
    _check(checks, "otv_entry_classification",
           class_counts.get("state_proven_execution_ready") == ee.get("ready", 169)
           and class_counts.get("state_proven_execution_patch") == ee.get("patch", 142)
           and class_counts.get("path_proven_post_clear") == ee.get("postclear", 30)
           and len(entry.get("blocked_scene_ids") or []) == ee.get("blocked", 2)
           and entry.get("recipe_count") == ee.get("recipes", 350)
           and entry.get("runtime_verified") is False,
           {"class_counts": class_counts, "blocked": entry.get("blocked_scene_ids"),
            "recipe_count": entry.get("recipe_count")})

    _check(checks, "state_units",
           state.get("units_total") == 1441 and state.get("processed_units") == 1441
           and state.get("unprocessed_units") == 0,
           {"units_total": state.get("units_total"), "processed": state.get("processed_units"),
            "unprocessed": state.get("unprocessed_units")})
    _check(checks, "reuse_accounting",
           state.get("reused_units", 0) + state.get("new_or_changed_units", 0) == 1441,
           {"reused": state.get("reused_units"), "changed": state.get("new_or_changed_units")})
    first_pass = state.get("first_pass_from_baseline") or {}
    _check(checks, "first_pass_increment",
           not first_pass or (
               first_pass.get("reused_units", 0) + first_pass.get("changed_units", 0) == 1441
               and "thread150" in str(first_pass.get("baseline_state", ""))),
           first_pass)
    expected_complete_ids = sorted(expect.get("runtime_scene_complete_ids") or [])
    state_complete_ids = sorted(state.get("scene_complete_ids") or [])
    state_unit_complete_ids = sorted(
        unit.get("scene_id") for unit in state.get("units", {}).values()
        if unit.get("scene_complete")
    )
    _check(checks, "scene_complete_exact_receipt_scope",
           state_complete_ids == expected_complete_ids
           and state_unit_complete_ids == expected_complete_ids
           and state.get("scene_complete") == len(expected_complete_ids)
           and readiness.get("av_pass", 0) == 0,
           {"expected": expected_complete_ids, "state": state_complete_ids,
            "unit_state": state_unit_complete_ids,
            "scene_complete": state.get("scene_complete"), "av_pass": 0})
    live_receipts = [row for row in receipts if row["state"] == "inflight"]
    _check(checks, "queue_states",
           all(item["state"] in QUEUE_STATES for item in queue["items"])
           and queue["summary"].get("ready", 0) > 0
           and queue["summary"].get("legal_recipe_ready") == ee.get("ready", 200)
           and queue["summary"].get("pending", 0) > 0
           and queue["summary"].get("inflight", 0) == len(live_receipts)
           and all((item.get("last_receipt") or {}).get("adapter_kind") == "live_identity"
                   for item in queue["items"] if item["state"] == "inflight"),
           {"queue": queue["summary"], "live_receipts": len(live_receipts)})
    _check(checks, "queue_ready_only_otv_legal_recipe",
           all(item["version"] == "OTV" and item["kind"] == "legal_entry_recipe"
               for item in queue["items"] if item["state"] == "ready")
           and all(item.get("command") and item.get("recipe", {}).get("path")
                   for item in queue["items"] if item["state"] == "ready"),
           [item["queue_id"] for item in queue["items"] if item["state"] == "ready"][:5])
    _check(checks, "queue_pending_has_reason",
           all(item.get("blocked_reason") or item.get("dependencies")
               for item in queue["items"] if item["state"] == "pending"),
           [item["queue_id"] for item in queue["items"] if item["state"] == "pending"][:5])
    _check(checks, "queue_terminal_has_receipt_or_reuse",
           all(item.get("last_receipt") or item.get("reuse")
               for item in queue["items"] if item["state"] == "terminal"),
           [item["queue_id"] for item in queue["items"] if item["state"] == "terminal"][:5])

    receipt_by_id = {row["receipt_id"]: row for row in receipts}
    r148 = receipt_by_id.get("r148-run148-09") or {}
    r131 = receipt_by_id.get("ota131-run29") or {}
    r130 = receipt_by_id.get("ot130-full-s01_02c") or {}
    r120 = receipt_by_id.get("otv120-component-wave") or {}
    r120_natural = receipt_by_id.get("s01_02f2-run") or {}
    r120_interrupted = receipt_by_id.get("otv120-p01-interrupted-run") or {}
    r120_p03 = receipt_by_id.get("otv120-p03-void-run") or {}
    ot153 = receipt_by_id.get("ot153-live-153-01-closure") or {}
    _check(checks, "receipt_r148_terminal_blocked",
           r148.get("state") == "terminal_blocked"
           and (r148.get("facts") or {}).get("legal_initial_state") == 0
           and (r148.get("facts") or {}).get("stop_reason") == "blocked",
           {"state": r148.get("state"), "facts": r148.get("facts")})
    _check(checks, "receipt_ota131_actual903_false",
           r131.get("state") == "terminal_blocked"
           and (r131.get("facts") or {}).get("actual_return_903") is False,
           {"state": r131.get("state"), "facts": r131.get("facts")})
    r130_facts = r130.get("facts") or {}
    r130_reached = r130_facts.get("reached_choice")
    if r130_reached is None:
        r130_reached = (r130_facts.get("full_scene_result") or {}).get("reached_choice")
    _check(checks, "receipt_ot130_choice_not_reached",
           not r130 or r130_reached is False,
           {"state": r130.get("state"), "facts": r130_facts})
    _check(checks, "receipt_otv120_component_not_natural",
           not r120 or (r120.get("state") == "terminal_partial"
                        and (r120.get("facts") or {}).get("run_count", 0) >= 1),
           {"state": r120.get("state"), "facts": r120.get("facts")})
    natural_facts = r120_natural.get("facts") or {}
    _check(checks, "receipt_otv_natural_chain_exact",
           r120_natural.get("sha_ok") is True
           and r120_natural.get("state") == "terminal_observed"
           and r120_natural.get("adapter_kind") == "otv_natural_scene_run"
           and natural_facts.get("natural_scene_complete_ids") == expected_complete_ids
           and natural_facts.get("selection_matches_choice_results") is True
           and natural_facts.get("scene_done_chain_matches_manifest") is True
           and natural_facts.get("status") == "stop_scene_reached"
           and natural_facts.get("exit_code") == 0
           and natural_facts.get("owned_process_stopped") is True,
           {"state": r120_natural.get("state"), "adapter": r120_natural.get("adapter_kind"),
            "natural_ids": natural_facts.get("natural_scene_complete_ids"),
            "selection_matches": natural_facts.get("selection_matches_choice_results")})
    p01_facts = r120_interrupted.get("facts") or {}
    p01_items = {sid: item for item in queue["items"] if item.get("version") == "OTV"
                 for sid in item.get("scene_ids") or [] if sid.startswith("P01_01")}
    _check(checks, "receipt_6388_scoped_scheduler_interruption",
           r120_interrupted.get("sha_ok") is True
           and r120_interrupted.get("state") == "terminal_interrupted"
           and r120_interrupted.get("adapter_kind") == "otv_scheduler_interruption"
           and p01_facts.get("run_id") == "p01_01d-entryfix-02"
           and (p01_facts.get("process_identity") or {}).get("pid") == 6388
           and (p01_facts.get("process_identity") or {}).get("creation_filetime_exact") == "134381419043637626"
           and p01_facts.get("no_more_for_run") is True
           and p01_facts.get("semantic_failure_confirmed") is False
           and p01_facts.get("resource_failure_confirmed") is False
           and p01_facts.get("partial_scene_ids") == ["P01_01A", "P01_01B"]
           and all(p01_items.get(sid, {}).get("state") == "terminal"
                   and p01_items.get(sid, {}).get("scene_complete") is False
                   and p01_items.get(sid, {}).get("do_not_replay") is True
                   and not p01_items.get(sid, {}).get("command")
                   for sid in ("P01_01A", "P01_01B"))
           and all(p01_items.get(sid, {}).get("state") == "pending"
                   and not p01_items.get(sid, {}).get("command")
                   for sid in ("P01_01C", "P01_01D")),
           {"state": r120_interrupted.get("state"), "facts": p01_facts,
            "queue": {sid: p01_items.get(sid, {}).get("state") for sid in
                      ("P01_01A", "P01_01B", "P01_01C", "P01_01D")}})
    p03_facts = r120_p03.get("facts") or {}
    p03_items = {sid: item for item in queue["items"] if item.get("version") == "OTV"
                 for sid in item.get("scene_ids") or [] if sid.startswith("P03_01")}
    _check(checks, "receipt_p03_is_separate_run",
           r120_p03.get("sha_ok") is True
           and r120_p03.get("state") == "terminal_partial"
           and r120_p03.get("adapter_kind") == "otv_actual_run_partial"
           and p03_facts.get("run_id") == "p03_01c-entryfix"
           and (p03_facts.get("process_identity") or {}).get("pid") == 20184
           and (p03_facts.get("process_identity") or {}).get("creation_filetime_exact") == "134381422602780962"
           and (p03_facts.get("owned_process_evidence") or {}).get("identity_matches_receipt") is True
           and p03_facts.get("no_more_for_run") is False
           and p03_facts.get("natural_scene_complete_ids") == []
           and all(p03_items.get(sid, {}).get("state") == "terminal"
                   and p03_items.get(sid, {}).get("scene_complete") is False
                   and p03_items.get(sid, {}).get("do_not_replay") is True
                   and not p03_items.get(sid, {}).get("command")
                   for sid in ("P03_01A", "P03_01B"))
           and p03_items.get("P03_01C", {}).get("state") == "pending"
           and not p03_items.get("P03_01C", {}).get("command"),
           {"state": r120_p03.get("state"), "facts": p03_facts,
            "queue": {sid: p03_items.get(sid, {}).get("state") for sid in
                      ("P03_01A", "P03_01B", "P03_01C")}})
    ot153_facts = ot153.get("facts") or {}
    diagnosis = ot153_facts.get("corrected_diagnosis") or {}
    _check(checks, "receipt_ot153_early_exit_not_scene_complete",
           ot153.get("sha_ok") is True
           and ot153.get("state") == "terminal_partial"
           and ot153.get("adapter_kind") == "ot_run_closure_partial"
           and ot153_facts.get("run_id") == "live-153-01"
           and ot153_facts.get("target_reached") is False
           and ot153_facts.get("natural_scene_complete_ids") == []
           and ot153_facts.get("av_status") == "pending_human_review; no pass inferred"
           and diagnosis.get("sha256") == "9f9feb64d300e3ead205eedc5227b5989018341516111b8b4e1bd5ee17e57e23"
           and diagnosis.get("applied") is True
           and diagnosis.get("progress", {}).get("wait_input") == 52
           and diagnosis.get("progress", {}).get("advance") == 52
           and diagnosis.get("progress", {}).get("voice_end") == 50
           and diagnosis.get("capture", {}).get("independent") is True
           and ot153_facts.get("marker_counts_trust")
               == "untrusted_for_body_voice_due_to_capture_counter_confusion",
           {"state": ot153.get("state"), "facts": ot153_facts})
    _check(checks, "next_actions",
           next_actions.get("ready_total") == queue["summary"].get("ready")
           and len(next_actions.get("actions") or []) > 0,
           {"ready_total": next_actions.get("ready_total"),
            "actions": len(next_actions.get("actions") or [])})
    _check(checks, "no_game_started",
           meta.get("started_game") is False and meta.get("selected_game") == 0
           and not (out / "runs").exists(),
           {"started_game": meta.get("started_game"),
            "selected_game": meta.get("selected_game"),
            "runs_dir_exists": (out / "runs").exists()})
    _check(checks, "no_pycache",
           not any(path.name == "__pycache__" for path in out.rglob("__pycache__")),
           loc(out))
    return {
        "schema": "four-version-mature-consume-verification/1",
        "generated_at": now_local(),
        "status": "pass" if all(check["ok"] for check in checks) else "fail",
        "checks": checks,
    }


def write_freeze(out: Path, manifest_path: Path, meta: dict, state: dict,
                 queue: dict, receipts: list[dict], output_names: list[str],
                 verification: dict, thread_name: str) -> dict:
    inputs = []
    for fact in meta["source_facts"]:
        inputs.append({"id": fact["id"], "role": fact["role"], "path": fact["path"],
                       "sha256": fact["sha256"], "expected_sha256": fact["expected_sha256"],
                       "sha_ok": fact["sha_ok"]})
    for receipt in receipts:
        inputs.append({"id": receipt["receipt_id"], "role": "owner_receipt",
                       "path": receipt["path"], "sha256": receipt["sha256"],
                       "expected_sha256": receipt["expected_sha256"],
                       "sha_ok": receipt["sha_ok"]})
    outputs = {}
    for name in output_names:
        path = out / name
        if path.is_file():
            fact = file_fact(path)
            outputs[name] = {"path": fact["path"], "bytes": fact["bytes"], "sha256": fact["sha256"]}
    summary = {
        "denominators": dict(Counter(key.split(":")[0] for key in state["units"])),
        "reused_units": state.get("reused_units"),
        "changed_units": state.get("new_or_changed_units"),
        "unprocessed_units": state.get("unprocessed_units"),
        "queue": queue["summary"],
        "owner_receipts": dict(Counter(receipt["state"] for receipt in receipts)),
        "first_pass_from_baseline": state.get("first_pass_from_baseline"),
        "source_errors": meta["errors"],
        "verification_status": verification["status"],
        "scene_complete": state.get("scene_complete", 0),
        "scene_complete_ids": state.get("scene_complete_ids", []),
        "av_pass": 0,
    }
    freeze = {
        "schema": "thread150-mature-consume-freeze/1",
        "issue": "ISSUE-20261011-02",
        "thread": thread_name,
        "generated_at": now_local(),
        "status": "mature_incremental_consumed_queue_built",
        "manifest": {"path": loc(manifest_path),
                     "sha256": sha256(manifest_path) if manifest_path.is_file() else ""},
        "baseline_state": state.get("baseline_state"),
        "inputs": inputs,
        "outputs": outputs,
        "summary": summary,
        "git": {"commit": False, "merge": False, "checkout": False,
                "reset": False, "galgame_index_changed": False},
        "boundary": [
            "no game/TVP/GUI/ffmpeg started; no waiter created",
            "other-owner source/readiness/runner not modified",
            "only the exact natural-stop receipt scope is scene_complete; AV pass remains separate",
            "ready recipes are legal to run, not run",
        ],
    }
    write_json(out / "freeze.json", freeze)
    return freeze


def run_consume(args, out: Path) -> int:
    manifest_path = (args.mature_manifest or (out / "mature-inputs.json")).resolve()
    manifest = load_mature_manifest(manifest_path)
    if getattr(args, "baseline_state", None):
        manifest["baseline_state"] = str(args.baseline_state)
    rows, meta = collect_from_manifest(manifest)
    meta["manifest_path"] = str(manifest_path)
    apply_manifest_sources(rows, meta, manifest)
    baseline, baseline_path = load_baseline_state(manifest, out)
    state = build_state(rows, baseline)
    state["job_status"] = "mature_consumed"
    state["mature_consumed"] = True
    state["av_pass"] = 0
    state["baseline_state"] = loc(baseline_path) if baseline_path else ""
    state["changed_units"] = state["new_or_changed_units"]
    state["mature_sources"] = len(meta["sources"])
    state["source_errors"] = meta["errors"]
    receipts = normalize_owner_receipts(manifest)
    scene_complete_ids = sorted({
        sid for receipt in receipts
        if receipt.get("sha_ok") is True
        and receipt.get("state") == "terminal_observed"
        and receipt.get("adapter_kind") == "otv_natural_scene_run"
        for sid in ((receipt.get("facts") or {}).get("natural_scene_complete_ids") or [])
    })
    for scene_id in scene_complete_ids:
        unit = (state.get("units") or {}).get("OTV:" + scene_id)
        if unit is None:
            meta["errors"].append("runtime_scene_unit_missing:OTV:%s" % scene_id)
            continue
        unit["scene_complete"] = True
    state["scene_complete_ids"] = scene_complete_ids
    state["scene_complete"] = len(scene_complete_ids)
    queue = build_queue(rows, meta, receipts, manifest, out)
    root_causes = build_root_cause_batches(meta, receipts, manifest)
    next_actions = build_next_actions(queue, root_causes, limit=int(args.limit or 20))
    state["queue"] = queue["summary"]
    state["pending_units"] = sum(int(item.get("scene_count") or 0) for item in queue["items"]
                                 if item["state"] == "pending")
    state["terminal_units"] = sum(int(item.get("scene_count") or 0) for item in queue["items"]
                                  if item["state"] == "terminal")
    state["owner_receipts"] = len(receipts)
    first_pass_baseline = baseline
    first_pass_path = out / "job-state-first-pass.json"
    if first_pass_path.is_file():
        first_pass = read_json(first_pass_path)
        baseline_path = first_pass.get("baseline_state")
        if baseline_path:
            candidate = _as_path(baseline_path)
            if candidate.is_file():
                first_pass_baseline = read_json(candidate)
        by_version_first = {}
        for unit in (first_pass.get("units") or {}).values():
            version = unit.get("version", "")
            bucket = by_version_first.setdefault(version, {"reused": 0, "changed": 0})
            bucket["reused" if unit.get("reused") else "changed"] += 1
        state["first_pass_from_baseline"] = {
            "state": loc(first_pass_path),
            "baseline_state": first_pass.get("baseline_state", ""),
            "reused_units": first_pass.get("reused_units"),
            "changed_units": first_pass.get("new_or_changed_units"),
            "unprocessed_units": first_pass.get("unprocessed_units"),
            "by_version": by_version_first,
        }
    write_json(out / "job-state.json", state)
    write_json(out / "mature-input-index.json", {
        "schema": "four-version-mature-input-index/1",
        "generated_at": now_local(),
        "manifest": {"path": loc(manifest_path), "sha256": sha256(manifest_path)},
        "baseline_state": state["baseline_state"],
        "denominators": dict(Counter(row["version"] for row in rows)),
        "state": {"reused_units": state["reused_units"],
                  "changed_units": state["new_or_changed_units"],
                  "unprocessed_units": state["unprocessed_units"],
                  "scene_complete": state["scene_complete"],
                  "scene_complete_ids": scene_complete_ids, "av_pass": state["av_pass"],
                  "queue": queue["summary"]},
        "sources": meta["sources"],
        "layers": meta["layers"],
        "units": rows,
    })
    write_json(out / "batch-results.json", {
        "schema": "four-version-scene-batch-results/4",
        "generated_at": now_local(),
        "summary": {
            "denominators": dict(Counter(row["version"] for row in rows)),
            "readiness": dict(Counter(row["readiness"] for row in rows)),
            "scene_complete": state["scene_complete"],
            "scene_complete_ids": scene_complete_ids, "av_pass": 0,
            "job_status": state["job_status"],
            "reused_units": state["reused_units"],
            "changed_units": state["new_or_changed_units"],
            "queue": queue["summary"],
            "note": "mature incremental consumption; recipe-ready is not runtime/AV pass",
        },
        "sources": meta["sources"],
        "layers": meta["layers"],
        "rows": rows,
    })
    write_json(out / "blocker-groups.json", {
        "schema": "four-version-scene-blocker-groups/3",
        "generated_at": now_local(),
        "groups": build_groups(rows),
    })
    write_json(out / "owner-packages.json", group_owner_packages(queue))
    write_json(out / "owner-receipts.json", {
        "schema": "four-version-owner-receipts/1",
        "generated_at": now_local(),
        "summary": {
            "receipts": len(receipts),
            "by_state": dict(Counter(receipt["state"] for receipt in receipts)),
            "by_owner": dict(Counter(receipt["owner"] for receipt in receipts)),
            "by_version": dict(Counter(receipt["version"] for receipt in receipts)),
        },
        "receipts": receipts,
    })
    write_json(out / "queue.json", queue)
    write_json(out / "next-actions.json", next_actions)
    write_json(out / "root-cause-batches.json", root_causes)
    by_version = {}
    for version in ("OTR", "OT", "OTA", "OTV"):
        subset = [row for row in rows if row["version"] == version]
        by_version[version] = {
            "total": len(subset),
            "structural": dict(Counter(row["structural_status"] for row in subset)),
            "capability": dict(Counter(row["capability_status"] for row in subset)),
            "resource": dict(Counter(row["resource_status"] for row in subset)),
            "runtime": dict(Counter(row["runtime_dimension"] for row in subset)),
            "readiness": dict(Counter(row["readiness"] for row in subset)),
        }
    old_units = ((first_pass_baseline or {}).get("units") or {}).values()
    source_effects = {
        "r110-voice-catalog": {
            "changed_units": sum(1 for unit in old_units
                                 if unit.get("version") == "OTR"
                                 and "R_AUDIO_RESOLVER_STRING_REPLACE"
                                 in (unit.get("root_causes") or [])),
            "layer": "audio source catalog; runtime voice still 0",
        },
        "r117-callback-scope": {
            "changed_units": sum(1 for row in rows if any(
                fix.get("id") == "r117-callback-scope" for fix in (row.get("source_fixes") or []))),
            "layer": "input callback source; runtime still pending",
        },
        "r141-frame-family": {
            "changed_units": sum(1 for row in rows if any(
                fix.get("id") == "r141-frame-family" for fix in (row.get("source_fixes") or []))),
            "layer": "resource frame family; exact frame runtime-dependent",
        },
        "ot130-handler-491-501": {
            "changed_units": sum(1 for row in rows if any(
                fix.get("id") == "ot130-handler-491-501" for fix in (row.get("source_fixes") or []))),
            "layer": "capability handler source; resource/runtime separate",
        },
        "ot149-materialization": {
            "changed_units": sum(1 for row in rows
                                 if row["version"] == "OT" and row.get("resource_layer")),
            "layer": "149 cache 1440/runtime_usable 1440/archive_only 0; 28 format/11 missing/8 dynamic remain; runtime not verified",
        },
        "otv142-entry": {
            "changed_units": sum(1 for row in rows if row["version"] == "OTV" and row.get("entry_status")),
            "layer": "legal entry recipe counts: %s; legal readiness is not runtime pass" %
                     json.dumps((meta.get("otv_entry") or {}).get("class_counts", {}),
                                ensure_ascii=False, sort_keys=True),
        },
        "otv-base-readiness": {
            "changed_units": max(0, (state.get("first_pass_from_baseline") or {}).get("by_version", {})
                                 .get("OTV", {}).get("changed", 0)
                                 - sum(1 for row in rows if row["version"] == "OTV" and row.get("entry_status"))),
            "layer": "current OTV capability/resource readiness wave; not final freeze",
        },
        "group-only": [
            "ot143-operand-delta (static classification; cleared_scenes=0)",
            "ot146-resource-binding before 149 (archive 1440 / cache 129 / catalog_dims 1440 / runtime_consumable 129 / archive_only 1311)",
            "ot149 materialization completed 1311/1311 (cache 1440 / runtime_usable 1440 / archive_only 0); 28 format + 11 missing + 8 dynamic remain; runtime not verified",
            "ota144/145 consumer source deltas (131 central loader pending)",
            "ota131 readiness-after (not final completion)",
        ],
    }
    write_json(out / "mature-consumption.json", {
        "schema": "four-version-mature-consumption/1",
        "generated_at": now_local(),
        "thread": str(manifest.get("thread") or "Apeiria Thread 158"),
        "issue": "ISSUE-20261011-02",
        "mode": "incremental_mature_consume",
        "manifest": {"path": loc(manifest_path), "sha256": sha256(manifest_path)},
        "baseline_state": state["baseline_state"],
        "summary": {
            "denominators": dict(Counter(row["version"] for row in rows)),
            "readiness": dict(Counter(row["readiness"] for row in rows)),
            "structural": dict(Counter(row["structural_status"] for row in rows)),
            "capability": dict(Counter(row["capability_status"] for row in rows)),
            "resource": dict(Counter(row["resource_status"] for row in rows)),
            "runtime": dict(Counter(row["runtime_dimension"] for row in rows)),
            "entry": dict(Counter(row.get("entry_status", "") for row in rows
                                  if row["version"] == "OTV")),
            "reused_units": state["reused_units"],
            "changed_units": state["new_or_changed_units"],
            "unprocessed_units": state["unprocessed_units"],
            "queue": queue["summary"],
            "owner_receipts": dict(Counter(receipt["state"] for receipt in receipts)),
            "first_pass_from_baseline": state.get("first_pass_from_baseline"),
            "source_effects": source_effects,
            "scene_complete": state["scene_complete"],
            "scene_complete_ids": scene_complete_ids, "av_pass": 0,
        },
        "layers": {
            "by_version": by_version,
            "structural": dict(Counter(row["structural_status"] for row in rows)),
            "capability": dict(Counter(row["capability_status"] for row in rows)),
            "resource": dict(Counter(row["resource_status"] for row in rows)),
            "runtime": dict(Counter(row["runtime_dimension"] for row in rows)),
            "ot_operands": meta["layers"].get("ot_operands"),
            "ot_resource_binding": meta["layers"].get("ot_resource_binding"),
            "ot_materialization": meta["layers"].get("ot_materialization"),
            "ota_consumer_deltas": meta["layers"].get("ota_consumer_deltas"),
            "otv_entry": meta.get("otv_entry"),
            "delta_application": meta["layers"].get("delta_application"),
        },
        "sources": meta["sources"],
        "pending": [
            {"queue_id": item["queue_id"], "owner": item["owner"], "version": item["version"],
             "substate": item["substate"], "blocked_reason": item["blocked_reason"],
             "dependencies": item["dependencies"], "scene_count": len(item["scene_ids"])}
            for item in queue["items"] if item["state"] == "pending"
        ],
        "errors": meta["errors"],
        "boundaries": [
            "Structure/capability/resource/runtime are separate; recipe/entry readiness is not runtime.",
            "OT resource layers before 149: archive 1440 / cache 129 / catalog_dims 1440 / runtime_consumable 129 / archive-only 1311.",
            "OT after 149: cache 1440 / runtime_usable 1440 / archive-only 0; 130 scenes remain image_partial (28 format + 11 missing + 8 dynamic); runtime not verified.",
            "R voice catalog source gap closed; runtime voice 0, human AV 0.",
            "Only exact accepted natural-stop receipt IDs contribute to machine scene_complete; AV is separate.",
            "All terminal/observed receipts are reused; this consumer does not start a game.",
        ],
    })
    verification = verify_consume(rows, meta, state, queue, receipts, manifest, next_actions, out)
    write_json(out / "verification.json", verification)
    output_names = [
        "job-state.json", "job-state-first-pass.json", "mature-input-index.json", "batch-results.json",
        "blocker-groups.json", "owner-packages.json", "owner-receipts.json",
        "queue.json", "next-actions.json", "root-cause-batches.json",
        "mature-consumption.json", "verification.json",
    ]
    write_freeze(out, manifest_path, meta, state, queue, receipts, output_names, verification,
                 str(manifest.get("thread") or "Apeiria Thread 158"))
    print(json.dumps({
        "status": verification["status"],
        "denominators": dict(Counter(row["version"] for row in rows)),
        "readiness": dict(Counter(row["readiness"] for row in rows)),
        "scene_complete": state["scene_complete"],
        "scene_complete_ids": state["scene_complete_ids"],
        "av_pass": state["av_pass"],
        "reused_units": state["reused_units"],
        "changed_units": state["new_or_changed_units"],
        "queue": queue["summary"],
        "owner_receipts": dict(Counter(receipt["state"] for receipt in receipts)),
        "source_errors": meta["errors"],
        "outputs": [loc(out / name) for name in output_names] + [loc(out / "freeze.json")],
    }, ensure_ascii=False, indent=2))
    return 0 if verification["status"] == "pass" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", nargs="?", default="enumerate",
                        choices=("enumerate", "check", "plan", "status",
                                 "consume", "next", "queue"))
    parser.add_argument("--state-dir", type=Path, default=HERE)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--readiness-r", type=Path, default=READINESS_R)
    parser.add_argument("--readiness-ot-ota", type=Path, default=READINESS_OT_OTA)
    parser.add_argument("--readiness-otv", type=Path, default=READINESS_OTV)
    parser.add_argument("--mature-manifest", type=Path, default=None)
    parser.add_argument("--baseline-state", type=Path, default=None)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--queue-status", action="append", default=[])
    parser.add_argument("--owner", default="")
    args = parser.parse_args()
    out = (args.out_dir or args.state_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    state_path = out / "job-state.json"
    input_path = out / "input-index.json"
    packages_path = out / "owner-packages.json"

    if args.command == "status":
        if not state_path.is_file():
            print(json.dumps({"status": "no_state", "path": loc(state_path)}, ensure_ascii=False))
            return 0
        state = read_json(state_path)
        payload = {"schema": state["schema"], "job_status": state.get("job_status"),
                   "job_complete": state.get("job_complete"),
                   "scene_complete": state.get("scene_complete"),
                   "counts": state.get("counts"), "units_total": state.get("units_total"),
                   "reused_units": state.get("reused_units"),
                   "changed_units": state.get("new_or_changed_units"),
                   "baseline_state": state.get("baseline_state", ""),
                   "queue": state.get("queue", {})}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if args.command in ("next", "queue"):
        queue_path = out / "queue.json"
        if not queue_path.is_file():
            print(json.dumps({"status": "no_queue", "path": loc(queue_path),
                              "command": "py -3 -B %s consume --state-dir %s" % (loc(Path(__file__)), out)},
                             ensure_ascii=False, indent=2))
            return 2
        queue = read_json(queue_path)
        if args.command == "next":
            root_path = out / "root-cause-batches.json"
            root = read_json(root_path) if root_path.is_file() else {"batches": []}
            print(json.dumps(build_next_actions(queue, root, limit=max(0, int(args.limit))),
                             ensure_ascii=False, indent=2))
            return 0
        statuses = set(args.queue_status or [])
        selected = [item for item in queue["items"]
                    if (not statuses or item["state"] in statuses)
                    and (not args.owner or item["owner"] == args.owner)]
        payload = {"schema": queue["schema"], "generated_at": queue["generated_at"],
                   "summary": queue["summary"], "policy": queue["policy"],
                   "filter": {"status": sorted(statuses), "owner": args.owner},
                   "items": selected[:max(1, int(args.limit))]}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if args.command == "consume":
        return run_consume(args, out)

    rows, meta = build_units(args.readiness_r, args.readiness_ot_ota, args.readiness_otv)
    old_state = read_json(state_path) if state_path.is_file() else None
    state = build_state(rows, old_state)
    state["static_runs"] = discover_static_runs(out)
    write_json(input_path, {"schema": "four-version-scene-input-index/3", "generated_at": now_local(),
                            "denominators": dict(Counter(row["version"] for row in rows)),
                            "reports": meta["reports"], "source_gates": meta["gates"],
                            "stale_notes": meta["stale_notes"],
                            "job": {"job_status": state.get("job_status"),
                                    "job_complete": state.get("job_complete"),
                                    "scene_complete": state.get("scene_complete"),
                                    "processed_units": state.get("processed_units"),
                                    "unprocessed_units": state.get("unprocessed_units"),
                                    "reused_units": state.get("reused_units"),
                                    "blocked_units": state.get("blocked_units")},
                            "units": rows})
    write_json(state_path, state)
    if args.command == "check":
        stale = [k for k, v in state["units"].items() if not v["reused"]]
        runner = otv_runner_check(out)
        state["runner_check"] = runner
        write_json(state_path, state)
        print(json.dumps({"status": "pass", "units": state["units_total"],
                          "reused": state["reused_units"], "changed": len(stale),
                          "gates_ok": all(g["ok"] for g in meta["gates"]),
                          "otv_runner_check": runner.get("ok"),
                          "changed_sample": stale[:10]}, ensure_ascii=False, indent=2))
        return 0
    groups = build_groups(rows)
    write_json(packages_path, owner_packages(rows, meta["gates"], meta))
    verification = write_compat(rows, groups, meta, state, out)
    print(json.dumps({
        "status": verification["status"],
        "denominators": dict(Counter(row["version"] for row in rows)),
        "readiness": dict(Counter(row["readiness"] for row in rows)),
        "otv_actual": {"current": meta["otv_actual"]["current"],
                       "historical": meta["otv_actual"]["historical"],
                       "observed": meta["otv_actual"]["observed"],
                       "expected_scene_set": meta["otv_actual"]["expected_scene_set"]},
        "groups": len(groups),
        "owner_packages": len(read_json(packages_path)["packages"]),
        "reused_units": state["reused_units"],
        "gates_ok": all(g["ok"] for g in meta["gates"]),
        "outputs": [loc(out / name) for name in
                    ("input-index.json", "job-state.json", "owner-packages.json",
                     "batch-results.json", "batch-results.tsv", "blocker-groups.json", "verification.json")],
    }, ensure_ascii=False, indent=2))
    return 0 if verification["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
