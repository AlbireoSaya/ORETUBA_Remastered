#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Thin public scene-player entry / contract for the unified Navel product.

This is a *catalog + legal-entry planner* plus a checkpoint-to-metadata-to-193
restore connector, not a second scheduler, save format, or game host.  It reads
the existing scene libraries/manifests, the OTV entry catalog/recipes, the
existing runners, and caller-supplied real checkpoint/producer metadata.  It
never starts a game unless a caller explicitly passes either
`start --ready-request ... --execute --grant-ref ...` or
`restore ... --execute --grant-ref ...`; the default is always a plan or an
offline 193 derivation/validation.  `restore --helper-work-root ...` invokes the
parameterized 148-family helper into a caller-provided new root, then consumes
its family-binding/ready; it never invokes the original hardcoded helper.

The product scope is narrower than the historical inventory denominators:

  OT   388  all main-trunk scenes (all-ages + R18 main scope)
  OTA  172  After Story scenes
  OTV   27  only the Misaki (M##) route; S##/P## are shared OT material
  OTR   55  only the Ai (s03c) route; other R scenes are shared
  NP    28  NavelPlus Asuka short story (source-level catalog; no runner yet)

The old OT388 / OTA172 / OTV463 / OTR418 are inventory/coverage denominators,
not a playable-route plan.  Expected paths are never reported as actual paths.

Schema: scene-player/1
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
from typing import Any, Dict, Iterable, List, Optional, Tuple

SCHEMA = "scene-player/1"
START_SCHEMA = "scene-player-start-plan/1"
STATE_SCHEMA = "scene-player-state/1"
SELFCHECK_SCHEMA = "scene-player-selfcheck/1"
RESTORE_SCHEMA = "scene-player-restore/1"

ROOT = Path(r"E:\ZCode Workspace\Galgame")
G = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
GT = G / "编程组" / "工具"
OT_DIR = G / "编程组" / "原作忠实层" / "OT"
OTA_DIR = G / "编程组" / "原作忠实层" / "OTA"
OTV_DIR = G / "编程组" / "原作忠实层" / "OTV"
ISSUE = ROOT / "子代理工作区" / "ISSUE-20261011-02"
D_BORROW = Path(r"D:\E盘暂存\codex借用")

OT_MANIFEST = ISSUE / "dispatch-20261031-node6-ot-bulk" / "batch_manifest.json"
OTA_MANIFEST = ISSUE / "dispatch-20261031-node6-ota-bulk" / "batch_manifest.json"
OTV_INDEX = OTV_DIR / "runtime_scene_index.json"
OTR_MANIFEST = ROOT / "临时" / "r-full-scene-bundles-20261028-01" / "batch_manifest.json"
OTV_SCENE_ROOT = (D_BORROW / "ISSUE-20261011-02"
                  / "dispatch-20261101-node5-otv-all-supported-scene-library"
                  / "scene-library" / "all463" / "scenes")

OTV_ENTRY_DIR = ISSUE / "dispatch-20261103-thread120-entrywave" / "entry"
OTV_CATALOG = OTV_ENTRY_DIR / "entry-catalog.json"
OTV_RECIPES = OTV_ENTRY_DIR / "entry-recipes.json"
OTV_RECIPE_PIN = "0818cc287d05b01ca787c60db99acafe62b08b729a171e19db890a1b8b94eb42"

OT_RUNNER = GT / "run_ot_scene_candidate.py"
OTV_RUNNER = GT / "run_otv_continuous_scene.py"
OTR_RUNNER = GT / "run_r_m1_scene.py"
READY_TASK = GT / "run_authorized_ready_task.py"
READY_ATTEMPT = GT / "run_authorized_ready_attempt.py"

NP_DIR = ROOT / "工程" / "涅布＊普拉斯"
NP_SCRIPT_DIR = NP_DIR / "素材提取" / "脚本"
NP_CORPUS = NP_DIR / "语料" / "明日香线_原文.json"
NP_FILES = [
    "a01_a0", "a01_b0", "a01_c0",
    "a02_a0", "a02_b0",
    "a03_a0", "a03_b0",
    "a04_a0", "a04_a1", "a04_a2", "a04_a3", "a04_a4", "a04_b0",
    "a05_a0", "a05_b0", "a05_b1", "a05_c0", "a05_c1", "a05_d0", "a05_e0",
    "a06_a0", "a06_b1", "a06_b2", "a06_b3", "a06_b4", "a06_c0",
    "start_oretuba", "end_oretuba",
]

# Known explicit evidence state.  The CLI only hashes and describes; it never
# parses a version save/checkpoint format and never claims that a nearby
# checkpoint proves a whole scene or AV.
OTV_CHECKPOINT = (D_BORROW / "子代理工作区" / "ISSUE-20261011-02"
                  / "thread142-full-consumer-wave02-20261104" / "runs"
                  / "natural-prefix-capture-wave02-01" / "instance" / "savedata"
                  / "otv_prefix_checkpoint.tjs")
OTV_CHECKPOINT_SHA = "2DD2CA6E9EA2E050B8BD8739355AEDAEBB7406C4C3B96EF02B4582973980CDC2"
OTV_CHECKPOINT_BYTES = 6986
OTV_CHECKPOINT_RECEIPT = OTV_CHECKPOINT.parents[2] / "run-receipt.json"
OTV_CHECKPOINT_CANONICAL = OTV_CHECKPOINT.parents[2] / "checkpoint" / "otv-prefix-checkpoint.tjs"

R_NEARPOINT_CARD_CAPTURE = (ISSUE / "dispatch-20261104-thread214-r-nearpoint-retest"
                            / "manifest" / "ready-nearpoint-capture-01.json")
R_NEARPOINT_CARD_RESTORE = (ISSUE / "dispatch-20261104-thread214-r-nearpoint-retest"
                            / "manifest" / "ready-nearpoint-restore-01.json")
R_NEARPOINT_HANDOFF = (ISSUE / "dispatch-20261104-thread214-r-nearpoint-retest"
                       / "handoff-to-148-nearpoint-01.md")

DEFAULT_OTV_CANDIDATE = (D_BORROW / "子代理工作区" / "ISSUE-20261011-02"
                         / "thread142-wave02-public-consumer-20261104"
                         / "candidate" / "otv-wave02-public-03")

WORK_ORDER = ["OT", "OTA", "OTV", "OTR", "NP"]
WORK_META = OrderedDict([
    ("OT", {
        "label": "我们没有翅膀（2008 PC 原作）",
        "scope_label": "OT 全部（全年龄+R18）主干",
        "route_id": "main",
        "route_label": "主干",
        "inventory": 388,
        "catalog": OT_MANIFEST,
        "catalog_kind": "ot-bulk-batch_manifest",
        "source_note": "388 role=scene modules; 412 total modules including system",
    }),
    ("OTA", {
        "label": "我们没有翅膀 After Story",
        "scope_label": "OTA 全部（After Story）",
        "route_id": "after_story",
        "route_label": "After Story",
        "inventory": 172,
        "catalog": OTA_MANIFEST,
        "catalog_kind": "ota-bulk-batch_manifest",
        "source_note": "172 category=tob_source entries; sr.tob is a declared invalid source and remains a gap",
    }),
    ("OTV", {
        "label": "我们没有翅膀（PS Vita）",
        "scope_label": "OTV 仅林田美咲独有线（M##）",
        "route_id": "misaki",
        "route_label": "林田美咲",
        "inventory": 463,
        "catalog": OTV_INDEX,
        "catalog_kind": "otv-all-supported-scene-library",
        "source_note": "463 scene_library/scenes/<Scene>.tjs; only M## is the Misaki line, S##/P## are shared OT material",
    }),
    ("OTR", {
        "label": "我们没有翅膀R",
        "scope_label": "OTR 仅香田亚衣独有线（s03c_*）",
        "route_id": "ai",
        "route_label": "香田亚衣",
        "inventory": 418,
        "catalog": OTR_MANIFEST,
        "catalog_kind": "r-batch-scene-export",
        "source_note": "418 exported .tob bundles; s03c_* = 55 Ai-route scenes; route entry s03_09a2 is a connector, not a counted scene",
    }),
    ("NP", {
        "label": "涅布＊普拉斯（Navel * Plus）",
        "scope_label": "NavelPlus 仅渡来明日香相关短剧情",
        "route_id": "asuka_short",
        "route_label": "渡来明日香",
        "inventory": 28,
        "catalog": NP_SCRIPT_DIR,
        "catalog_kind": "source-only-script-list",
        "source_note": "28 existing scripts a01-a06 + start/end; no public per-scene runtime runner; offsets from existing corpus",
    }),
])

STATE_REGISTRY: List[Dict[str, Any]] = [
    {
        "id": "otv-s01_02e-wave02-01",
        "work": "OTV",
        "scene_id": "S01_02E",
        "scope": "shared",
        "kind": "scene_entry_checkpoint",
        "format": "otv-story-route-checkpoint/1",
        "format_owner": "OTV public runner / otv_normal_entry_state; this CLI does not parse it",
        "path": str(OTV_CHECKPOINT),
        "canonical_copy": str(OTV_CHECKPOINT_CANONICAL),
        "sha256": OTV_CHECKPOINT_SHA,
        "bytes": OTV_CHECKPOINT_BYTES,
        "run_receipt": str(OTV_CHECKPOINT_RECEIPT),
        "restore_verified": True,
        "restore_scope": "normal + story digest consistent; actual NG01 from S01_02E starts with A/B replay=0",
        "boundaries": [
            "not a playing-seek state",
            "not whole-scene/AV proof",
            "S01_02E is shared S## material, not the Misaki M## route",
        ],
        "source": "user-provided thread142 wave02-01 normal checkpoint",
    },
    {
        "id": "otr-nearpoint-14614",
        "work": "OTR",
        "scene_id": "s01_02a",
        "scope": "shared",
        "kind": "r-nearpoint-checkpoint",
        "format": "RSceneSaveRestoreCapture/1 (pending)",
        "format_owner": "R core owner 214/148; this CLI does not parse or synthesize it",
        "path": str(D_BORROW / "子代理工作区" / "ISSUE-20261011-02"
                    / "dispatch-20261104-thread214-r-nearpoint-retest"
                    / "runs" / "run214-01-nearpoint-capture" / "logs" / "rnp_checkpoint.txt"),
        "sha256": None,
        "bytes": None,
        "status": "pending",
        "restore_verified": False,
        "reason": ("R near-point restore is pending: thread214 has only candidate + two ordered ready "
                   "cards and no actual capture/restore run; the R restore interface remains pending."),
        "ready_cards": [str(R_NEARPOINT_CARD_CAPTURE), str(R_NEARPOINT_CARD_RESTORE)],
        "handoff": str(R_NEARPOINT_HANDOFF),
        "boundaries": [
            "not a generated checkpoint",
            "not a restorable new state",
            "do not infer R whole-scene/AV from the 14614/14626 causal boundary",
        ],
        "source": "thread214 outbox-02 / handoff-to-148-nearpoint-01",
    },
]


class PlayerError(Exception):
    def __init__(self, code: str, detail: Any = "", exit_code: int = 2):
        super().__init__(code)
        self.code = code
        self.detail = detail
        self.exit_code = exit_code


def now_local() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest().upper()


def read_json(path: Path) -> Any:
    if not path.is_file():
        raise PlayerError("E_CATALOG_MISSING", str(path), 3)
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def file_fact(path: Optional[Path], with_sha: bool = False) -> Dict[str, Any]:
    if path is None:
        return {"path": None, "exists": False, "bytes": None, "sha256": None}
    p = Path(path)
    try:
        st = p.stat()
        exists = p.is_file()
    except OSError:
        return {"path": str(p), "exists": False, "bytes": None, "sha256": None}
    return {
        "path": str(p),
        "exists": bool(exists),
        "bytes": int(st.st_size) if exists else None,
        "sha256": sha256_file(p) if (exists and with_sha) else None,
    }


def _norm(sid: str) -> str:
    return (sid or "").strip()


def chapter_for(work: str, sid: str) -> str:
    s = _norm(sid)
    if work == "OTV":
        m = re.match(r"^([A-Z]+\d+)_", s)
        return m.group(1) if m else s.split("_")[0]
    if work == "OT":
        m = re.match(r"^s(\d+)([a-z])?_", s)
        if m:
            return "S" + m.group(1) + (m.group(2).upper() if m.group(2) else "")
        return s
    if work == "OTR":
        m = re.match(r"^s(\d+)([a-z])_", s)
        if m:
            return "S" + m.group(1) + m.group(2).upper()
        m = re.match(r"^s(\d+)_", s)
        return "S" + m.group(1) if m else s
    if work == "OTA":
        m = re.match(r"^(\d+)_", s)
        if m:
            return m.group(1)
        m = re.match(r"^([a-z]+)_", s)
        if m:
            return m.group(1).upper()
        if s == "sr":
            return "SR"
        return s
    if work == "NP":
        if s in ("start_oretuba", "end_oretuba"):
            return "START" if s.startswith("start") else "END"
        m = re.match(r"^a(\d+)_", s)
        return "A" + m.group(1) if m else s
    return s


def scope_for(work: str, sid: str) -> Tuple[str, str]:
    if work in ("OT", "OTA", "NP"):
        return "in_scope", WORK_META[work]["scope_label"]
    if work == "OTV":
        if sid.startswith("M"):
            return "in_scope", "OTV M## = 林田美咲独有线"
        return "shared", "OTV S##/P## = 公共剧情，复用OT成果，不计独立独有线路"
    if work == "OTR":
        if sid.startswith("s03c"):
            return "in_scope", "OTR s03c_* = 香田亚衣独有线"
        return "shared", "OTR 非 s03c 场景 = 公共/必要背景，不计亚衣独有线"
    return "unknown", ""


def route_for(work: str, sid: str) -> Dict[str, Any]:
    if work == "OTV" and not sid.startswith("M"):
        return {"id": "shared_main", "label": "公共剧情（OT复用）", "source": "entered by scope rule; not a unique route label"}
    if work == "OTR" and not sid.startswith("s03c"):
        return {"id": "shared_main", "label": "公共/必要背景", "source": "entered by scope rule; not a unique route label"}
    if work == "NP" and sid in ("start_oretuba", "end_oretuba"):
        return {"id": "asuka_short", "label": "渡来明日香短剧情", "role": "entry" if sid.startswith("start") else "end"}
    return {
        "id": WORK_META[work]["route_id"],
        "label": WORK_META[work]["route_label"],
        "source": "existing work skill / manifest / scope rule",
    }


def role_for(work: str, sid: str) -> str:
    if work == "NP" and sid == "start_oretuba":
        return "entry"
    if work == "NP" and sid == "end_oretuba":
        return "end"
    return "scene"


def _catalog_ot() -> List[Dict[str, Any]]:
    data = read_json(OT_MANIFEST)
    source_root = Path(data.get("source", {}).get("root", ""))
    out: List[Dict[str, Any]] = []
    for m in data.get("modules", []):
        if m.get("role") != "scene":
            continue
        sid = Path(m.get("module", "")).stem
        src = source_root / m.get("module", "") if source_root else None
        bundle = Path(m["bundle"]) if m.get("bundle") else None
        out.append(_base_record(
            "OT", sid, source=src, bundle=bundle,
            source_sha=m.get("source_sha256"), bundle_sha=m.get("bundle_sha256"),
            source_bytes=m.get("source_bytes"), bundle_bytes=m.get("bundle_bytes"),
            catalog=OT_MANIFEST, catalog_kind="ot-bulk-batch_manifest",
            source_relative=m.get("module"),
            offset=None, offset_source="absent",
        ))
    return out


def _catalog_ota() -> List[Dict[str, Any]]:
    data = read_json(OTA_MANIFEST)
    source_root = Path(data.get("source_root", ""))
    bundle_dir = Path(data.get("bundles", {}).get("dir", ""))
    out: List[Dict[str, Any]] = []
    for s in data.get("sources", []):
        if s.get("category") != "tob_source":
            continue
        sid = s.get("source_id") or Path(s.get("file", "")).stem
        storage = s.get("storage") or ""
        bundle = (bundle_dir.parent / storage) if storage else None
        src = source_root / s.get("file", "") if s.get("file") else None
        lpk = s.get("lpk_entry") or {}
        out.append(_base_record(
            "OTA", sid, source=src, bundle=bundle,
            source_sha=s.get("sha256"), bundle_sha=s.get("bundle_sha256"),
            source_bytes=s.get("size"), bundle_bytes=s.get("bundle_bytes"),
            catalog=OTA_MANIFEST, catalog_kind="ota-bulk-batch_manifest",
            source_relative=s.get("file"),
            offset=lpk.get("data_offset"), offset_source="lpk_entry.data_offset",
            extra={"lpk_entry": lpk, "parse_status": s.get("parse_status"),
                   "status": s.get("status"), "storage": storage},
        ))
    return out


def _catalog_otv() -> List[Dict[str, Any]]:
    data = read_json(OTV_INDEX)
    out: List[Dict[str, Any]] = []
    for s in data.get("scenes", []):
        sid = s.get("id", "")
        path = OTV_SCENE_ROOT / (sid + ".tjs")
        out.append(_base_record(
            "OTV", sid, source=path, bundle=None,
            source_sha=s.get("scene_sha256"), bundle_sha=None,
            source_bytes=None, bundle_bytes=None,
            catalog=OTV_INDEX, catalog_kind="otv-all-supported-scene-library",
            source_relative=s.get("path"), offset=None, offset_source="absent",
            extra={"component": s.get("component"), "loadable": s.get("loadable"),
                   "entry_state": s.get("entry_state"), "resource_status": s.get("resource_status"),
                   "blocked_reasons": s.get("blocked_reasons") or [],
                   "task_types": s.get("task_types") or [],
                   "inout_type8": s.get("inout_type8"), "exec": s.get("exec")},
        ))
    return out


def _catalog_otr() -> List[Dict[str, Any]]:
    data = read_json(OTR_MANIFEST)
    source_root = Path(data.get("source_root", ""))
    out: List[Dict[str, Any]] = []
    for f in data.get("files", []):
        sid = Path(f.get("source", "")).stem
        src = source_root / f.get("source", "") if f.get("source") else None
        bundle = (OTR_MANIFEST.parent / f.get("bundle", "") / "r_scene_bundle_data.tjs"
                  if f.get("bundle") else None)
        out.append(_base_record(
            "OTR", sid, source=src, bundle=bundle,
            source_sha=f.get("source_sha256"), bundle_sha=None,
            source_bytes=f.get("source_bytes"), bundle_bytes=None,
            catalog=OTR_MANIFEST, catalog_kind="r-batch-scene-export",
            source_relative=f.get("source"), offset=None, offset_source="absent",
            extra={"record_count": f.get("record_count"), "structural_complete": f.get("structural_complete"),
                   "real_scene_full_run": f.get("real_scene_full_run")},
        ))
    return out


def _catalog_np() -> List[Dict[str, Any]]:
    offsets: Dict[str, Dict[str, Optional[int]]] = {}
    corpus_rows: Dict[str, int] = {}
    if NP_CORPUS.is_file():
        try:
            corpus = read_json(NP_CORPUS)
            for row in corpus:
                f = row.get("file")
                if not f:
                    continue
                off = row.get("offset")
                d = offsets.setdefault(f, {"min": None, "max": None})
                if isinstance(off, int):
                    d["min"] = off if d["min"] is None else min(d["min"], off)
                    d["max"] = off if d["max"] is None else max(d["max"], off)
                corpus_rows[f] = corpus_rows.get(f, 0) + 1
        except Exception:
            offsets = {}
            corpus_rows = {}
    out: List[Dict[str, Any]] = []
    for sid in NP_FILES:
        path = NP_SCRIPT_DIR / sid
        off = offsets.get(sid, {"min": None, "max": None})
        out.append(_base_record(
            "NP", sid, source=path, bundle=None,
            source_sha=None, bundle_sha=None,
            source_bytes=None, bundle_bytes=None,
            catalog=NP_SCRIPT_DIR, catalog_kind="source-only-script-list",
            source_relative=sid,
            offset=off.get("min"), offset_source="corpus.offset_min" if off.get("min") is not None else "absent",
            extra={"offset_max": off.get("max"), "corpus_rows": corpus_rows.get(sid, 0)},
        ))
    return out


def _base_record(work: str, sid: str, *, source: Optional[Path], bundle: Optional[Path],
                 source_sha: Optional[str], bundle_sha: Optional[str],
                 source_bytes: Optional[int], bundle_bytes: Optional[int],
                 catalog: Path, catalog_kind: str, source_relative: Optional[str],
                 offset: Optional[int], offset_source: str,
                 extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    scope, scope_reason = scope_for(work, sid)
    rec: Dict[str, Any] = {
        "schema": SCHEMA,
        "work": work,
        "scene_id": sid,
        "chapter": chapter_for(work, sid),
        "scope": scope,
        "scope_reason": scope_reason,
        "route": route_for(work, sid),
        "role": role_for(work, sid),
        "source": {
            "version": work,
            "path": str(source) if source else None,
            "relative_path": source_relative,
            "bundle": str(bundle) if bundle else None,
            "sha256": source_sha,
            "bundle_sha256": bundle_sha,
            "bytes": source_bytes,
            "bundle_bytes": bundle_bytes,
            "offset": offset,
            "offset_source": offset_source,
        },
        "catalog": {"path": str(catalog), "kind": catalog_kind},
    }
    if extra:
        rec["facts"] = extra
    if work == "OTR" and sid.startswith("s03c"):
        rec["chapter_meta"] = {
            "route_entry_scene": "s03_09a2",
            "route_entry_note": "existing skill/H route mark; the connector is not counted as one of the 55 s03c scenes",
        }
    return rec


_CATALOG_CACHE: Dict[str, List[Dict[str, Any]]] = {}
_OTV_RECIPE_CACHE: Optional[Dict[str, Any]] = None
_OTV_CATALOG_CACHE: Optional[Dict[str, Any]] = None


def records(work: str) -> List[Dict[str, Any]]:
    if work not in WORK_META:
        raise PlayerError("E_WORK_UNKNOWN", work, 2)
    if work not in _CATALOG_CACHE:
        if work == "OT":
            _CATALOG_CACHE[work] = _catalog_ot()
        elif work == "OTA":
            _CATALOG_CACHE[work] = _catalog_ota()
        elif work == "OTV":
            _CATALOG_CACHE[work] = _catalog_otv()
        elif work == "OTR":
            _CATALOG_CACHE[work] = _catalog_otr()
        elif work == "NP":
            _CATALOG_CACHE[work] = _catalog_np()
    return _CATALOG_CACHE[work]


def find_record(work: str, sid: str) -> Dict[str, Any]:
    for rec in records(work):
        if rec["scene_id"] == sid:
            return rec
    raise PlayerError("E_SCENE_NOT_FOUND", "%s:%s" % (work, sid), 4)


def otv_recipes() -> Dict[str, Any]:
    global _OTV_RECIPE_CACHE
    if _OTV_RECIPE_CACHE is None:
        data = read_json(OTV_RECIPES)
        if data.get("schema") != "otv-entry-recipes/1":
            raise PlayerError("E_RECIPE_SCHEMA", data.get("schema"), 3)
        _OTV_RECIPE_CACHE = data
    return _OTV_RECIPE_CACHE


def otv_catalog() -> Dict[str, Any]:
    global _OTV_CATALOG_CACHE
    if _OTV_CATALOG_CACHE is None:
        data = read_json(OTV_CATALOG)
        if data.get("schema") != "otv-legal-entry-catalog/1":
            raise PlayerError("E_CATALOG_SCHEMA", data.get("schema"), 3)
        _OTV_CATALOG_CACHE = data
    return _OTV_CATALOG_CACHE


def entry_for(rec: Dict[str, Any]) -> Dict[str, Any]:
    work = rec["work"]
    sid = rec["scene_id"]
    if work == "OTV":
        recipe = (otv_recipes().get("entries") or {}).get(sid)
        if not recipe:
            return {
                "status": "pending_no_legal_recipe",
                "legal": False,
                "mode": None,
                "reason": "no entry recipe for this scene; catalog lists %d recipes, not every scene" % len(otv_recipes().get("entries") or {}),
                "runner": str(OTV_RUNNER),
                "expected_is_actual": False,
                "actual_path": None,
            }
        cls = recipe.get("entry_class") or ""
        execution = recipe.get("execution") or ""
        path_scenes = recipe.get("path_scenes") or []
        base = {
            "recipe": str(OTV_RECIPES),
            "recipe_sha256": OTV_RECIPE_PIN,
            "entry_class": cls,
            "execution": execution,
            "state_source": recipe.get("state_source"),
            "checkpoint_compatible": recipe.get("checkpoint_compatible"),
            "checkpoint_blocker": recipe.get("checkpoint_blocker") or "",
            "expected_scene_count": len(path_scenes),
            "expected_sample": (path_scenes[:3] + path_scenes[-3:]) if len(path_scenes) > 6 else path_scenes,
            "expected_entry_boundary": (recipe.get("runner") or {}).get("expected_entry_boundary"),
            "expected_is_actual": False,
            "actual_path": None,
            "runner": str(OTV_RUNNER),
        }
        if cls == "state_proven_execution_ready" and execution == "ready":
            base.update({"status": "legal_recipe_ready", "legal": True,
                         "mode": "otv_entry_recipe",
                         "reason": "existing OTV recipe is state-proven execution-ready; 193/owner still starts it, not this CLI"})
        elif execution == "requires_run_expansion" or cls.endswith("_patch"):
            base.update({"status": "pending_run_expansion", "legal": False,
                         "mode": "otv_entry_recipe_patch",
                         "reason": "recipe exists but requires run expansion/patch; no legal cold start for this scene yet"})
        elif cls == "observed_reference":
            base.update({"status": "evidence_only", "legal": False,
                         "mode": "observed_reference",
                         "reason": "observed reference only; not a legal cold start"})
        else:
            base.update({"status": "pending_recipe_state", "legal": False,
                         "mode": "otv_entry_recipe",
                         "reason": "recipe class/execution is not execution-ready"})
        return base

    if work == "OT":
        proven = sid == "s01_01a"
        return {
            "status": "builder_ready_proven" if proven else "builder_unproven",
            "legal": bool(proven),
            "mode": "ot_builder_run" if proven else "ot_builder_unproven",
            "reason": ("existing run_ot_scene_candidate.py has a proven s01_01a build/run; "
                       "other OT scenes have bundles but no per-scene cold-start proof and no fixed ready card"
                       if not proven else
                       "existing run_ot_scene_candidate.py s01_01a build/run; prior 14-step evidence; not a fixed 193 ready card"),
            "runner": str(OT_RUNNER),
            "expected_is_actual": False,
            "actual_path": None,
            "cold_start_proven": bool(proven),
        }
    if work == "OTA":
        return {
            "status": "no_public_scene_runner",
            "legal": False,
            "mode": None,
            "reason": "only the existing bulk table/action pipeline is available; no public per-scene runner; run24 is blocked at 0x41A810 and actual903=false",
            "runner": None,
            "expected_is_actual": False,
            "actual_path": None,
        }
    if work == "OTR":
        return {
            "status": "pending_r_restore_interface",
            "legal": False,
            "mode": None,
            "reason": ("R has exported 418 bundles but no public multi-scene host; the default R state/"
                       "restore service is still 148/214-owned and pending. A checkpoint-driven "
                       "`restore` entry is available only with a real checkpoint plus 148-produced "
                       "metadata; do not cold-start an arbitrary s03c scene."),
            "runner": str(OTR_RUNNER),
            "expected_is_actual": False,
            "actual_path": None,
            "restore_interface_pending": True,
            "restore_entry_available": True,
            "restore_entry": ("run_scene_player.py restore --checkpoint <real> --source-card <148-ready> "
                              "--output <new> --attempt-id <id> [--plan-only]"),
        }
    return {
        "status": "source_only_no_runner",
        "legal": False,
        "mode": None,
        "reason": "source-level catalog only; no public per-scene runtime runner for NavelPlus Asuka short story",
        "runner": None,
        "expected_is_actual": False,
        "actual_path": None,
    }


def state_for(rec: Dict[str, Any], check: bool = True) -> Dict[str, Any]:
    for s in STATE_REGISTRY:
        if s["work"] == rec["work"] and s["scene_id"] == rec["scene_id"]:
            item = dict(s)
            item["schema"] = STATE_SCHEMA
            path = Path(item["path"])
            if item.get("status") == "pending":
                item.update({
                    "state_status": "pending",
                    "exists": False,
                    "resume_available": False,
                    "format_parsed_by_this_cli": False,
                })
                if rec["work"] == "OTR":
                    item["restore_entry_available"] = True
                    item["restore_entry"] = (
                        "run_scene_player.py restore --checkpoint <real> --source-card <148-ready> "
                        "--output <new> --attempt-id <id> [--plan-only]")
                    item["reason"] = ("no fixed checkpoint registered; use the checkpoint-driven restore "
                                      "entry with a real checkpoint and 148-produced metadata. The default "
                                      "R state/restore service remains 148/214-owned.")
                return item
            fact = file_fact(path, with_sha=check)
            item.update({
                "exists": fact["exists"],
                "actual_bytes": fact["bytes"],
                "actual_sha256": fact["sha256"],
                "sha_match": (fact["sha256"].upper() == item["sha256"].upper()) if fact["sha256"] else None,
                "format_parsed_by_this_cli": False,
            })
            if not fact["exists"]:
                item["state_status"] = "missing_state"
            elif fact["sha256"] and fact["sha256"].upper() != item["sha256"].upper():
                item["state_status"] = "sha_mismatch"
            else:
                item["state_status"] = "verified"
            item["resume_available"] = bool(item["state_status"] == "verified" and item.get("restore_verified"))
            return item
    return {
        "schema": STATE_SCHEMA,
        "work": rec["work"],
        "scene_id": rec["scene_id"],
        "state_status": "missing_state",
        "exists": False,
        "resume_available": False,
        "restore_verified": False,
        "reason": "no registered checkpoint/state for this scene",
        "format_parsed_by_this_cli": False,
    }


def compact(rec: Dict[str, Any]) -> Dict[str, Any]:
    e = entry_for(rec)
    s = state_for(rec, check=False)
    return {
        "schema": SCHEMA,
        "work": rec["work"],
        "scene_id": rec["scene_id"],
        "chapter": rec["chapter"],
        "scope": rec["scope"],
        "role": rec["role"],
        "route": rec["route"],
        "entry": {"status": e["status"], "legal": e["legal"]},
        "state": {"status": s["state_status"], "resume": bool(s.get("resume_available"))},
        "source": {"path": rec["source"]["path"], "sha256": rec["source"]["sha256"],
                   "offset": rec["source"]["offset"], "offset_source": rec["source"]["offset_source"]},
    }


def detailed(rec: Dict[str, Any], include_shared: bool = False) -> Dict[str, Any]:
    if rec["scope"] == "shared" and not include_shared:
        raise PlayerError("E_NOT_IN_SCOPE",
                          "scene %s:%s is shared scope; pass --include-shared to inspect it" % (rec["work"], rec["scene_id"]), 4)
    out = dict(rec)
    out["source"] = dict(rec["source"])
    manifest_sha = rec["source"].get("sha256")
    manifest_bytes = rec["source"].get("bytes")
    out["source"].update(file_fact(Path(rec["source"]["path"]) if rec["source"]["path"] else None,
                                   with_sha=True))
    out["source"]["manifest_sha256"] = manifest_sha
    out["source"]["manifest_bytes"] = manifest_bytes
    actual_sha = out["source"].get("sha256")
    out["source"]["sha_match"] = ((actual_sha.upper() == manifest_sha.upper())
                                  if (actual_sha and manifest_sha) else None)
    if rec["source"].get("bundle"):
        out["source"]["bundle_fact"] = file_fact(Path(rec["source"]["bundle"]))
    out["entry"] = entry_for(rec)
    out["state"] = state_for(rec, check=True)
    out["catalog_status"] = file_fact(Path(rec["catalog"]["path"]))["exists"]
    out["game_started"] = False
    return out


def _summary_for_work(work: str) -> Dict[str, Any]:
    try:
        rs = records(work)
    except PlayerError as exc:
        return {"work": work, "catalog_status": "missing", "error": exc.code,
                "detail": exc.detail, "inventory": WORK_META[work]["inventory"]}
    scope_counts = Counter(r["scope"] for r in rs)
    chapter_ids = list(OrderedDict.fromkeys(r["chapter"] for r in rs))
    entry_counts = Counter(entry_for(r)["status"] for r in rs)
    state_counts = Counter(state_for(r, check=False)["state_status"] for r in rs)
    in_scope_entry_ready = sum(1 for r in rs if r["scope"] == "in_scope" and entry_for(r)["legal"])
    shared_entry_ready = sum(1 for r in rs if r["scope"] == "shared" and entry_for(r)["legal"])
    in_scope_state_known = sum(1 for r in rs if r["scope"] == "in_scope"
                               and state_for(r, check=False)["state_status"] in ("verified", "pending"))
    shared_state_known = sum(1 for r in rs if r["scope"] == "shared"
                             and state_for(r, check=False)["state_status"] in ("verified", "pending"))
    return {
        "work": work,
        "label": WORK_META[work]["label"],
        "scope_label": WORK_META[work]["scope_label"],
        "catalog_status": "ok",
        "catalog": str(WORK_META[work]["catalog"]),
        "catalog_kind": WORK_META[work]["catalog_kind"],
        "inventory": len(rs),
        "in_scope": scope_counts.get("in_scope", 0),
        "shared": scope_counts.get("shared", 0),
        "chapter_count": len(chapter_ids),
        "chapter_ids": chapter_ids,
        "in_scope_entry_ready": in_scope_entry_ready,
        "shared_entry_ready": shared_entry_ready,
        "in_scope_state_known": in_scope_state_known,
        "shared_state_known": shared_state_known,
        "entry_status_counts": dict(entry_counts),
        "state_status_counts": dict(state_counts),
    }


def cmd_works(args: argparse.Namespace) -> int:
    out = {"schema": SCHEMA, "command": "works", "generated_at": now_local(),
           "works": [_summary_for_work(w) for w in WORK_ORDER],
           "game_started": False}
    emit(out, args.json, table=("works", ["work", "catalog_status", "inventory", "in_scope",
                                          "shared", "chapter_count", "in_scope_entry_ready",
                                          "shared_entry_ready"]))
    return 0


def cmd_chapters(args: argparse.Namespace) -> int:
    rs = records(args.work)
    scope = args.scope
    rows = []
    groups: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
    for r in rs:
        if scope == "in_scope" and r["scope"] != "in_scope":
            continue
        if scope == "shared" and r["scope"] != "shared":
            continue
        c = groups.setdefault(r["chapter"], {"chapter": r["chapter"], "scenes": 0,
                                            "in_scope": 0, "shared": 0,
                                            "entry_ready": 0, "state_known": 0,
                                            "first_scene": r["scene_id"], "last_scene": r["scene_id"]})
        c["scenes"] += 1
        if r["scope"] == "in_scope":
            c["in_scope"] += 1
        if r["scope"] == "shared":
            c["shared"] += 1
        if entry_for(r)["legal"]:
            c["entry_ready"] += 1
        if state_for(r, check=False)["state_status"] in ("verified", "pending"):
            c["state_known"] += 1
        c["last_scene"] = r["scene_id"]
    rows = list(groups.values())
    out = {"schema": SCHEMA, "command": "chapters", "work": args.work, "scope": scope,
           "chapters": rows, "count": len(rows), "game_started": False}
    emit(out, args.json, table=("chapters", ["chapter", "scenes", "in_scope", "shared", "entry_ready", "state_known", "first_scene", "last_scene"]))
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    rs = records(args.work)
    if args.chapter:
        rs = [r for r in rs if r["chapter"].lower() == args.chapter.lower()]
    if args.scope == "in_scope":
        rs = [r for r in rs if r["scope"] == "in_scope"]
    elif args.scope == "shared":
        rs = [r for r in rs if r["scope"] == "shared"]
    total = len(rs)
    if args.offset:
        rs = rs[args.offset:]
    if args.limit:
        rs = rs[:args.limit]
    rows = [compact(r) for r in rs]
    out = {"schema": SCHEMA, "command": "list", "work": args.work, "scope": args.scope,
           "chapter": args.chapter, "total": total, "count": len(rows), "scenes": rows,
           "game_started": False}
    emit(out, args.json, table=("scenes", ["scene_id", "chapter", "scope", "role", "entry.status", "entry.legal", "state.status", "state.resume"]))
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    rec = find_record(args.work, args.scene)
    out = detailed(rec, include_shared=args.include_shared)
    out["command"] = "show"
    out["generated_at"] = now_local()
    emit(out, args.json)
    return 0


def all_states() -> List[Dict[str, Any]]:
    out = []
    for s in STATE_REGISTRY:
        item = dict(s)
        item["schema"] = STATE_SCHEMA
        if item.get("status") == "pending":
            item.update({"state_status": "pending", "exists": False, "resume_available": False,
                         "format_parsed_by_this_cli": False})
            if item.get("work") == "OTR":
                item["restore_entry_available"] = True
                item["restore_entry"] = (
                    "run_scene_player.py restore --checkpoint <real> --source-card <148-ready> "
                    "--output <new> --attempt-id <id> [--plan-only]")
                item["reason"] = ("no fixed checkpoint registered; use the checkpoint-driven restore "
                                  "entry with a real checkpoint and 148-produced metadata. The default "
                                  "R state/restore service remains 148/214-owned.")
        else:
            fact = file_fact(Path(item["path"]), with_sha=True)
            item.update({"exists": fact["exists"], "actual_bytes": fact["bytes"],
                         "actual_sha256": fact["sha256"],
                         "sha_match": (fact["sha256"].upper() == item["sha256"].upper()) if fact["sha256"] else None,
                         "format_parsed_by_this_cli": False})
            if not fact["exists"]:
                item["state_status"] = "missing_state"
            elif fact["sha256"] and fact["sha256"].upper() != item["sha256"].upper():
                item["state_status"] = "sha_mismatch"
            else:
                item["state_status"] = "verified"
            item["resume_available"] = bool(item["state_status"] == "verified" and item.get("restore_verified"))
        out.append(item)
    return out


def cmd_states(args: argparse.Namespace) -> int:
    states = all_states()
    if args.work:
        states = [s for s in states if s["work"] == args.work]
    if args.scene:
        states = [s for s in states if s["scene_id"] == args.scene]
        if not states:
            rec = None
            try:
                rec = find_record(args.work, args.scene) if args.work else None
            except PlayerError:
                rec = None
            out = {"schema": SCHEMA, "command": "states", "work": args.work,
                   "scene": args.scene, "state_status": "missing_state", "states": [],
                   "resume_available": False,
                   "reason": "no registered checkpoint/state for this scene",
                   "scene_record": compact(rec) if rec else None,
                   "game_started": False}
            emit(out, args.json)
            return 0
    out = {"schema": SCHEMA, "command": "states", "work": args.work, "scene": args.scene,
           "states": states, "count": len(states), "game_started": False}
    emit(out, args.json, table=("states", ["id", "work", "scene_id", "scope", "kind", "state_status", "resume_available", "sha_match"]))
    return 0


def _same_path(a: Any, b: Any) -> bool:
    if not a or not b:
        return False
    try:
        return (os.path.normcase(os.path.abspath(str(a)))
                == os.path.normcase(os.path.abspath(str(b))))
    except (OSError, ValueError):
        return False


def _is_within(path: Any, root: Any) -> bool:
    try:
        p = os.path.normcase(os.path.abspath(str(path)))
        r = os.path.normcase(os.path.abspath(str(root)))
        return os.path.commonpath([p, r]) == r
    except (OSError, ValueError):
        return False


def _command_value(command: Any, flags: Tuple[str, ...]) -> str:
    if not isinstance(command, list):
        return ""
    for index, token in enumerate(command):
        if not isinstance(token, str):
            continue
        if token in flags and index + 1 < len(command):
            return str(command[index + 1])
        for flag in flags:
            if token.startswith(flag + "="):
                return token.split("=", 1)[1]
    return ""


def _set_command_option(command: List[str], flag: str, value: Optional[str] = None) -> List[str]:
    """Replace one runner option without changing the rest of its argv."""
    result: List[str] = []
    index = 0
    while index < len(command):
        token = command[index]
        if token == flag:
            index += 1
            if value is not None and index < len(command) and not command[index].startswith("--"):
                index += 1
            continue
        if token.startswith(flag + "="):
            index += 1
            continue
        result.append(token)
        index += 1
    result.append(flag)
    if value is not None:
        result.append(value)
    return result


def _meta_dict(obj: Any, key: str, code: str) -> Dict[str, Any]:
    value = obj.get(key) if isinstance(obj, dict) else None
    if not isinstance(value, dict):
        raise PlayerError(code, "%s must be an object" % key, 4)
    return value


def _meta_int(value: Any, label: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        raise PlayerError("E_METADATA_INT", "%s must be an integer: %r" % (label, value), 4)


def _helper_invoke_or_plan(args: argparse.Namespace) -> Dict[str, Any]:
    """Invoke the known parameterized checkpoint-family helper into a new root.

    Plan-only never writes: it only prints the helper command.  The original
    148 helper's hardcoded main is refused because it does not expose the three
    explicit output-root arguments; this is a write-boundary check, not a second
    helper/parser implementation.
    """
    if args.binding or args.source_card:
        raise PlayerError("E_HELPER_METADATA_CONFLICT",
                          "--helper-work-root cannot be combined with --binding/--source-card", 2)
    if not args.helper:
        raise PlayerError("E_HELPER_REQUIRED", "--helper-work-root requires --helper", 2)
    if not args.checkpoint:
        raise PlayerError("E_CHECKPOINT_MISSING", "--helper-work-root requires --checkpoint", 2)
    if args.audio_after_restore and not args.audio_capture:
        raise PlayerError("E_RUNNER_AUDIO_OPTIONS", "--audio-after-restore requires --audio-capture", 2)
    if args.audio_duration is not None and not args.audio_capture:
        raise PlayerError("E_RUNNER_AUDIO_OPTIONS", "--audio-duration requires --audio-capture", 2)
    if args.audio_duration is not None and args.audio_duration <= 0:
        raise PlayerError("E_RUNNER_AUDIO_OPTIONS", "--audio-duration must be positive", 2)
    if bool(args.scene_runner_previous_sha256) != bool(args.scene_runner_sha256):
        raise PlayerError("E_SCENE_RUNNER_PIN_ARGS",
                          "--scene-runner-previous-sha256 and --scene-runner-sha256 must be supplied together", 2)
    for option, value in (("--scene-runner-previous-sha256", args.scene_runner_previous_sha256),
                          ("--scene-runner-sha256", args.scene_runner_sha256)):
        if value and not re.fullmatch(r"[0-9a-fA-F]{64}", value):
            raise PlayerError("E_SCENE_RUNNER_PIN_FORMAT", {"option": option, "value": value}, 2)

    root = Path(args.helper_work_root).resolve()
    if root.exists():
        raise PlayerError("E_HELPER_ROOT_EXISTS",
                          {"path": str(root), "reason": "new exclusive helper work root is required"}, 4)
    if not any(_is_within(root, allowed) for allowed in (ROOT, D_BORROW)):
        raise PlayerError("E_HELPER_ROOT_OUTSIDE", str(root), 4)
    if _is_within(root, G):
        raise PlayerError("E_HELPER_ROOT_PUBLIC", str(root), 4)
    helper = Path(args.helper).resolve()
    helper_fact = file_fact(helper, with_sha=True)
    if not helper_fact["exists"]:
        raise PlayerError("E_HELPER_MISSING", str(helper), 4)
    if args.helper_sha256 and (helper_fact["sha256"] or "").upper() != args.helper_sha256.upper():
        raise PlayerError("E_HELPER_SHA",
                          {"actual": helper_fact["sha256"], "expected": args.helper_sha256}, 4)
    source = b""
    if helper_fact["bytes"] and helper_fact["bytes"] <= 2_000_000:
        source = helper.read_bytes()
    missing = [flag for flag in ("--attempt-e", "--attempt-d", "--manifest")
               if flag.encode("ascii") not in source]
    if missing:
        raise PlayerError("E_HELPER_NOT_PARAMETERIZED", {
            "helper": str(helper),
            "missing_args": missing,
            "detail": ("the original hardcoded helper is refused because it would write its fixed 148 "
                       "attempt paths; pass a parameterized helper that exposes explicit work roots"),
        }, 4)

    formal_flags = ("--overlay", "--base-card", "--base-recipe", "--base-wrapper")
    formal_present = [flag for flag in formal_flags if flag.encode("ascii") in source]
    formal = len(formal_present) == len(formal_flags)
    if formal_present and not formal:
        raise PlayerError("E_HELPER_INTERFACE_UNKNOWN", {
            "helper": str(helper),
            "present_formal_args": formal_present,
            "missing_formal_args": [flag for flag in formal_flags if flag not in formal_present],
        }, 4)
    if args.post_restore_summary and (not formal or b"--post-restore-summary" not in source):
        raise PlayerError("E_HELPER_POST_RESTORE_SUMMARY_UNSUPPORTED", {
            "helper": str(helper),
            "formal_interface": formal,
            "flag_present": b"--post-restore-summary" in source,
        }, 4)

    formal_inputs: Optional[Dict[str, Any]] = None
    if formal:
        required_inputs = {
            "overlay": args.overlay,
            "base_card": args.base_card,
            "base_recipe": args.base_recipe,
            "base_wrapper": args.base_wrapper,
        }
        absent = [name for name, value in required_inputs.items() if not value]
        if absent:
            raise PlayerError("E_HELPER_FORMAL_INPUTS", {
                "missing": absent,
                "detail": "the formal 148 helper requires explicit --overlay/--base-card/--base-recipe/--base-wrapper",
            }, 2)
        overlay = Path(args.overlay).resolve()
        game = overlay / "game"
        pins = ("k09_boot.tjs", "r_nearpoint_retest.tjs", "r_scene_save_restore.tjs",
                "r_media_object_state.tjs", "r_scene_route_state.tjs")
        if not overlay.is_dir() or not game.is_dir():
            raise PlayerError("E_HELPER_FORMAL_INPUTS", {"overlay": str(overlay), "game": str(game)}, 4)
        missing_pins = [name for name in pins if not (game / name).is_file()]
        if missing_pins:
            raise PlayerError("E_HELPER_FORMAL_INPUTS", {
                "overlay": str(overlay), "missing_game_files": missing_pins,
            }, 4)
        base_card = Path(args.base_card).resolve()
        base_recipe = Path(args.base_recipe).resolve()
        base_wrapper = Path(args.base_wrapper).resolve()
        base_facts = {
            "card": file_fact(base_card, with_sha=True),
            "recipe": file_fact(base_recipe, with_sha=True),
            "wrapper": file_fact(base_wrapper, with_sha=True),
        }
        absent_base = [name for name, fact in base_facts.items() if not fact["exists"]]
        if absent_base:
            raise PlayerError("E_HELPER_FORMAL_INPUTS", {"missing_base": absent_base}, 4)
        formal_inputs = {
            "overlay": {"path": str(overlay), "game": str(game), "pins_checked": len(pins)},
            "base_card": base_facts["card"],
            "base_recipe": base_facts["recipe"],
            "base_wrapper": base_facts["wrapper"],
        }
    elif any((args.overlay, args.base_card, args.base_recipe, args.base_wrapper)):
        raise PlayerError("E_HELPER_ARG_UNSUPPORTED", {
            "detail": "this helper does not expose the formal --overlay/--base-* interface; remove those inputs",
        }, 2)

    label = (args.helper_label or "").strip()
    if not label:
        label = "r216-helper-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    if not re.match(r"^[A-Za-z0-9._-]{1,80}$", label):
        raise PlayerError("E_HELPER_LABEL", label, 2)

    attempt_e = root / "e"
    attempt_d = root / "d"
    manifest = attempt_e / "manifest" / "overlay.json"
    checkpoint = Path(args.checkpoint).resolve()
    checkpoint_fact = file_fact(checkpoint, with_sha=True)
    if not checkpoint_fact["exists"]:
        raise PlayerError("E_CHECKPOINT_NOT_FOUND", str(checkpoint), 4)
    command = [
        sys.executable, "-X", "utf8", "-B", str(helper), str(checkpoint),
        "--attempt-e", str(attempt_e), "--attempt-d", str(attempt_d),
        "--manifest", str(manifest),
    ]
    if formal:
        command += [
            "--overlay", str(Path(args.overlay).resolve()),
            "--base-card", str(Path(args.base_card).resolve()),
            "--base-recipe", str(Path(args.base_recipe).resolve()),
            "--base-wrapper", str(Path(args.base_wrapper).resolve()),
        ]
    command += [
        "--label", label,
        "--chain", args.chain,
        "--chain-end", str(args.chain_end),
        "--timeout", str(args.timeout),
        "--interval", str(args.interval),
    ]
    if args.post_restore_summary:
        command.append("--post-restore-summary")
    expected_binding = attempt_e / "family-binding.json"
    expected_ready = attempt_e / ("ready-" + label + ".json")
    expected_recipe = attempt_e / "recipe" / (label + ".json")
    runner_options = {
        "audio_capture": bool(args.audio_capture),
        "audio_after_restore": bool(args.audio_after_restore),
        "audio_duration_seconds": args.audio_duration,
        "desktop": "private" if args.audio_capture else None,
        "no_mute": True if args.audio_capture else None,
        "capture_root": str(attempt_d / (label + "-capture")) if args.audio_capture else None,
    }
    runner_pin_requested = None
    if args.scene_runner_sha256:
        runner_fact = file_fact(OTR_RUNNER, with_sha=True)
        if not runner_fact["exists"]:
            raise PlayerError("E_SCENE_RUNNER_MISSING", str(OTR_RUNNER), 4)
        if str(runner_fact["sha256"]).upper() != args.scene_runner_sha256.upper():
            raise PlayerError("E_SCENE_RUNNER_SHA", {
                "path": str(OTR_RUNNER),
                "expected": args.scene_runner_sha256,
                "actual": runner_fact["sha256"],
            }, 4)
        runner_pin_requested = {
            "name": "thread148-scene-runner",
            "path": str(OTR_RUNNER),
            "previous_sha256": args.scene_runner_previous_sha256.lower(),
            "requested_sha256": args.scene_runner_sha256.lower(),
            "actual_sha256": str(runner_fact["sha256"]).lower(),
            "source": "explicit caller pins; live runner must match requested SHA",
        }
    helper_call: Dict[str, Any] = {
        "invoked": False,
        "writes": False,
        "path": str(helper),
        "bytes": helper_fact["bytes"],
        "sha256": helper_fact["sha256"],
        "work_root": str(root),
        "attempt_e": str(attempt_e),
        "attempt_d": str(attempt_d),
        "manifest": str(manifest),
        "label": label,
        "expected_binding": str(expected_binding),
        "expected_ready": str(expected_ready),
        "expected_recipe": str(expected_recipe),
        "formal_interface": formal,
        "formal_inputs": formal_inputs,
        "helper_parameters": {
            "chain": args.chain,
            "chain_end": args.chain_end,
            "timeout_seconds": args.timeout,
            "interval_seconds": args.interval,
            "post_restore_summary": bool(args.post_restore_summary),
        },
        "runner_options_requested": runner_options,
        "scene_runner_pin_requested": runner_pin_requested,
        "command": command,
        "command_text": subprocess.list2cmdline(command),
        "parameterized_args_verified": True,
        "original_hardcoded_helper_rejected": True,
        "payload_printed": False,
    }
    checkpoint_block = {
        "path": str(checkpoint),
        "bytes": checkpoint_fact["bytes"],
        "sha256": checkpoint_fact["sha256"],
        "payload_inspected": False,
        "content_printed": False,
    }
    if args.plan_only:
        return {
            "schema": RESTORE_SCHEMA, "command": "restore", "ok": True, "legal": True,
            "status": "helper_planned", "plan_only": True,
            "checkpoint": checkpoint_block, "helper_call": helper_call, "generated": None,
            "next": {
                "note": "rerun without --plan-only to generate binding/ready and then invoke 193 validate",
                "connector_default": "task",
            },
            "game_started": False,
        }

    try:
        proc = subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=300)
    except subprocess.TimeoutExpired:
        raise PlayerError("E_HELPER_TIMEOUT", {"command": command, "timeout_s": 300}, 4)
    except OSError as exc:
        raise PlayerError("E_HELPER_SPAWN", str(exc)[:500], 4)
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        payload = {}
    if proc.returncode != 0 or not payload.get("ok"):
        raise PlayerError("E_HELPER_CALL", {
            "helper": str(helper),
            "exit_code": proc.returncode,
            "error": payload.get("error"),
            "stderr_tail": (proc.stderr or "")[-1500:],
            "stdout_tail": (proc.stdout or "")[-1500:],
            "work_root": str(root),
        }, 4)

    binding_path = Path(payload.get("binding") or expected_binding)
    ready_path = Path(payload.get("card") or expected_ready)
    recipe_path = Path(payload.get("recipe") or expected_recipe)
    if (not _is_within(binding_path, root) or not _is_within(ready_path, root)
            or not _is_within(recipe_path, root)):
        raise PlayerError("E_HELPER_OUTPUT_ESCAPE",
                          {"binding": str(binding_path), "ready": str(ready_path),
                           "recipe": str(recipe_path), "root": str(root)}, 4)
    binding_fact = file_fact(binding_path, with_sha=True)
    ready_fact = file_fact(ready_path, with_sha=True)
    recipe_fact = file_fact(recipe_path, with_sha=True)
    if not binding_fact["exists"] or not ready_fact["exists"] or not recipe_fact["exists"]:
        raise PlayerError("E_HELPER_OUTPUT_MISSING",
                          {"binding": binding_fact, "ready": ready_fact,
                           "recipe": recipe_fact}, 4)

    producer_card_sha = str(payload.get("card_sha256") or "")
    if producer_card_sha and producer_card_sha.upper() != str(ready_fact["sha256"]).upper():
        raise PlayerError("E_HELPER_OUTPUT_SHA", {
            "artifact": "ready card",
            "payload_sha256": producer_card_sha,
            "actual_sha256": ready_fact["sha256"],
        }, 4)
    recipe = read_json(recipe_path)
    if not isinstance(recipe, dict):
        raise PlayerError("E_HELPER_RECIPE", str(recipe_path), 4)
    recipe_nearpoint = _meta_dict(recipe, "nearpoint", "E_HELPER_RECIPE")
    binding = read_json(binding_path)
    if not isinstance(binding, dict) or binding.get("schema") != "r-nearpoint-family-binding/1":
        raise PlayerError("E_HELPER_BINDING_SCHEMA", str(binding_path), 4)
    binding_artifacts = _meta_dict(binding, "artifacts", "E_HELPER_BINDING_SHAPE")
    if (not _same_path(binding_artifacts.get("card"), ready_path)
            or not _same_path(binding_artifacts.get("recipe"), recipe_path)):
        raise PlayerError("E_HELPER_BINDING_ARTIFACT_PATH", {
            "card": binding_artifacts.get("card"), "ready": str(ready_path),
            "recipe": binding_artifacts.get("recipe"), "actual_recipe": str(recipe_path),
        }, 4)
    if (str(binding_artifacts.get("card_sha256") or "").upper()
            != str(ready_fact["sha256"]).upper()
            or str(binding_artifacts.get("recipe_sha256") or "").upper()
            != str(recipe_fact["sha256"]).upper()):
        raise PlayerError("E_HELPER_BINDING_ARTIFACT_SHA", {
            "card_sha256": binding_artifacts.get("card_sha256"),
            "ready_sha256": ready_fact["sha256"],
            "recipe_sha256": binding_artifacts.get("recipe_sha256"),
            "actual_recipe_sha256": recipe_fact["sha256"],
        }, 4)
    post_restore_summary_checks: Optional[Dict[str, Any]] = None
    if args.post_restore_summary:
        card = read_json(ready_path)
        if not isinstance(card, dict):
            raise PlayerError("E_HELPER_READY_CARD", str(ready_path), 4)
        binding_derived = _meta_dict(binding, "derived", "E_HELPER_BINDING_SHAPE")
        wrapper_path = Path(binding_artifacts.get("wrapper") or "").resolve()
        if not _is_within(wrapper_path, root):
            raise PlayerError("E_HELPER_POST_RESTORE_WRAPPER_PATH", {
                "wrapper": str(wrapper_path), "helper_work_root": str(root),
            }, 4)
        wrapper_fact = file_fact(wrapper_path, with_sha=True)
        if not wrapper_fact["exists"]:
            raise PlayerError("E_HELPER_POST_RESTORE_WRAPPER_MISSING", wrapper_fact, 4)
        wrapper_binding_sha = str(binding_artifacts.get("wrapper_sha256") or "")
        assembly = _meta_dict(recipe, "central_assembly", "E_HELPER_RECIPE")
        card_nearpoint = _meta_dict(card, "nearpoint", "E_HELPER_READY_CARD")
        post_capture = _meta_dict(card, "post_restore_capture", "E_HELPER_READY_CARD")
        wrapper_text = wrapper_path.read_text(encoding="utf-8")
        wrapper_summary_bound = bool(re.search(
            r"(?m)^\s*post_restore_summary\s*:\s*1\s*,?\s*$", wrapper_text))
        recipe_summary = recipe_nearpoint.get("post_restore_summary")
        binding_summary = binding.get("post_restore_summary")
        binding_derived_summary = binding_derived.get("post_restore_summary")
        card_summary = card_nearpoint.get("post_restore_summary")
        summary_ok = (
            recipe_summary == 1
            and binding_summary == 1
            and binding_derived_summary == 1
            and card_summary == 1
            and post_capture.get("mode") == "summary"
            and post_capture.get("summary_enabled") is True
            and post_capture.get("content_schema") == "r-nearpoint-post-readback/1"
            and post_capture.get("independent_schema") == "r-nearpoint-independent-readback/1"
            and post_capture.get("sparse_unknown_bytes_remain_unknown") is True
            and _same_path(binding.get("post_restore_output"), post_capture.get("output"))
            and _same_path(binding.get("independent_readback_path"),
                           post_capture.get("independent_readback"))
            and _same_path(Path(str(binding.get("post_restore_output") or "") + ".independent"),
                           binding.get("independent_readback_path"))
            and binding.get("post_restore_output_schema") == post_capture.get("content_schema")
            and binding.get("independent_readback_schema") == post_capture.get("independent_schema")
            and _same_path(recipe.get("startup"), wrapper_path)
            and _same_path(assembly.get("startup_wrapper"), wrapper_path)
            and str(assembly.get("startup_wrapper_sha256") or "").upper()
                == str(wrapper_fact["sha256"] or "").upper()
            and wrapper_binding_sha.upper() == str(wrapper_fact["sha256"] or "").upper()
            and wrapper_summary_bound
        )
        post_restore_summary_checks = {
            "requested": True,
            "recipe_nearpoint": recipe_summary,
            "binding": binding_summary,
            "binding_derived": binding_derived_summary,
            "ready_nearpoint": card_summary,
            "ready_capture": {
                "mode": post_capture.get("mode"),
                "summary_enabled": post_capture.get("summary_enabled"),
                "content_schema": post_capture.get("content_schema"),
                "independent_schema": post_capture.get("independent_schema"),
                "sparse_unknown_bytes_remain_unknown": post_capture.get("sparse_unknown_bytes_remain_unknown"),
            },
            "wrapper": {
                "path": str(wrapper_path),
                "sha256": wrapper_fact["sha256"],
                "binding_sha256": wrapper_binding_sha,
                "recipe_sha256": assembly.get("startup_wrapper_sha256"),
                "post_restore_summary_bound": wrapper_summary_bound,
            },
            "independent_is_separate": (
                binding.get("independent_readback_schema") == "r-nearpoint-independent-readback/1"
                and _same_path(binding.get("independent_readback_path"), post_capture.get("independent_readback"))
            ),
            "ok": summary_ok,
        }
        if not summary_ok:
            raise PlayerError("E_HELPER_POST_RESTORE_SUMMARY_DROPPED",
                              post_restore_summary_checks, 4)
    recipe_checks = {
        "chain": str(recipe_nearpoint.get("continue_chain") or ""),
        "chain_end": _meta_int(recipe_nearpoint.get("continue_to_offset"),
                                "recipe.nearpoint.continue_to_offset"),
        "timeout_seconds": _meta_int(recipe.get("timeout_s"), "recipe.timeout_s"),
        "interval_seconds": float(recipe.get("interval_s")),
    }
    if post_restore_summary_checks is not None:
        recipe_checks["post_restore_summary"] = post_restore_summary_checks["recipe_nearpoint"]
    binding_checks = {
        "chain": str(binding.get("continue_chain") or ""),
        "chain_end": _meta_int(binding.get("continue_to_offset"),
                                "binding.continue_to_offset"),
    }
    if post_restore_summary_checks is not None:
        binding_checks["post_restore_summary"] = post_restore_summary_checks["binding"]
        binding_checks["derived_post_restore_summary"] = post_restore_summary_checks["binding_derived"]
    if (recipe_checks["chain"] != args.chain
            or recipe_checks["chain_end"] != args.chain_end
            or recipe_checks["timeout_seconds"] != args.timeout
            or recipe_checks["interval_seconds"] != float(args.interval)
            or binding_checks["chain"] != args.chain
            or binding_checks["chain_end"] != args.chain_end):
        raise PlayerError("E_HELPER_PARAMETERS_DROPPED", {
            "requested": helper_call["helper_parameters"],
            "generated_recipe": recipe_checks,
            "generated_binding": binding_checks,
        }, 4)

    producer_recipe_sha = str(recipe_fact["sha256"])
    final_recipe_sha = producer_recipe_sha
    recipe_bytes: Optional[bytes] = None
    runner_pin_rebind: Optional[Dict[str, Any]] = None
    if runner_pin_requested:
        external_files = recipe.get("external_expected_files")
        if not isinstance(external_files, list):
            raise PlayerError("E_SCENE_RUNNER_EXTERNAL_PINS", {
                "recipe": str(recipe_path), "field": "external_expected_files",
            }, 4)
        matches = [entry for entry in external_files
                   if isinstance(entry, dict) and entry.get("name") == "thread148-scene-runner"]
        if len(matches) != 1:
            raise PlayerError("E_SCENE_RUNNER_EXTERNAL_PIN_COUNT", {
                "recipe": str(recipe_path), "matches": len(matches),
            }, 4)
        runner_entry = matches[0]
        if not _same_path(runner_entry.get("path"), OTR_RUNNER):
            raise PlayerError("E_SCENE_RUNNER_EXTERNAL_PIN_PATH", {
                "expected_path": str(OTR_RUNNER), "actual_path": runner_entry.get("path"),
            }, 4)
        previous_runner_sha = str(runner_entry.get("sha256") or "")
        if previous_runner_sha.upper() != args.scene_runner_previous_sha256.upper():
            raise PlayerError("E_SCENE_RUNNER_PREVIOUS_SHA", {
                "path": str(OTR_RUNNER),
                "expected_previous_sha256": args.scene_runner_previous_sha256,
                "recipe_previous_sha256": previous_runner_sha,
                "requested_sha256": args.scene_runner_sha256,
            }, 4)
        runner_pin_changed = previous_runner_sha.upper() != args.scene_runner_sha256.upper()
        if runner_pin_changed:
            runner_entry["sha256"] = args.scene_runner_sha256.lower()
            recipe_bytes = (json.dumps(recipe, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            final_recipe_sha = hashlib.sha256(recipe_bytes).hexdigest().upper()
            binding_artifacts["recipe_sha256"] = final_recipe_sha
        runner_pin_rebind = {
            **runner_pin_requested,
            "producer_expected_sha256": previous_runner_sha,
            "final_expected_sha256": str(runner_entry["sha256"]),
            "changed": runner_pin_changed,
        }
        recipe_checks["external_runner_sha256"] = str(runner_entry["sha256"])

    consumer_adjustment: Optional[Dict[str, Any]] = None
    if args.audio_capture:
        card = read_json(ready_path)
        if not isinstance(card, dict):
            raise PlayerError("E_HELPER_READY_CARD", str(ready_path), 4)
        card_command = card.get("command")
        if not isinstance(card_command, list) or not card_command or not all(
                isinstance(value, str) for value in card_command):
            raise PlayerError("E_HELPER_READY_COMMAND", str(ready_path), 4)
        desktop = _command_value(card_command, ("--desktop",))
        capture_root = _command_value(card_command, ("--capture-root",))
        if desktop != "private" or "--no-mute" not in card_command:
            raise PlayerError("E_HELPER_AUDIO_BOUNDARY", {
                "desktop": desktop,
                "no_mute": "--no-mute" in card_command,
                "detail": "audio restore requires the generated private desktop and no-mute runner settings",
            }, 4)
        if not capture_root or not _is_within(capture_root, root):
            raise PlayerError("E_HELPER_AUDIO_CAPTURE_ROOT", {
                "capture_root": capture_root, "helper_work_root": str(root),
            }, 4)
        if not _same_path(binding_artifacts.get("card"), ready_path):
            raise PlayerError("E_HELPER_BINDING_CARD_PATH", {
                "binding_card": binding_artifacts.get("card"), "ready_card": str(ready_path),
            }, 4)
        binding_card_sha = str(binding_artifacts.get("card_sha256") or "")
        if binding_card_sha and binding_card_sha.upper() != str(ready_fact["sha256"]).upper():
            raise PlayerError("E_HELPER_BINDING_CARD_SHA", {
                "binding_sha256": binding_card_sha, "ready_sha256": ready_fact["sha256"],
            }, 4)
        producer_binding_sha = str(binding_fact["sha256"])
        original_card_sha = str(ready_fact["sha256"])
        card_command = _set_command_option(card_command, "--audio-capture")
        if args.audio_after_restore:
            card_command = _set_command_option(card_command, "--audio-after-restore")
        if args.audio_duration is not None:
            card_command = _set_command_option(card_command, "--audio-duration", str(args.audio_duration))
        if _meta_int(_command_value(card_command, ("--timeout",)), "runner.timeout") != args.timeout:
            raise PlayerError("E_HELPER_RUNNER_TIMEOUT", {
                "requested": args.timeout, "runner": _command_value(card_command, ("--timeout",)),
            }, 4)
        try:
            runner_interval = float(_command_value(card_command, ("--interval",)))
        except (TypeError, ValueError):
            runner_interval = -1.0
        if runner_interval != float(args.interval):
            raise PlayerError("E_HELPER_RUNNER_INTERVAL", {
                "requested": args.interval, "runner": _command_value(card_command, ("--interval",)),
            }, 4)
        card["command"] = card_command
        card_bytes = (json.dumps(card, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        card_sha = hashlib.sha256(card_bytes).hexdigest().upper()
        binding_artifacts["card_sha256"] = card_sha
        binding_bytes = (json.dumps(binding, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        binding_sha = hashlib.sha256(binding_bytes).hexdigest().upper()
        if recipe_bytes is not None:
            recipe_path.write_bytes(recipe_bytes)
        ready_path.write_bytes(card_bytes)
        binding_path.write_bytes(binding_bytes)
        consumer_adjustment = {
            "kind": "explicit_runner_command_and_external_pin_update",
            "chain_recipe_changed": False,
            "producer_card_sha256": original_card_sha,
            "producer_recipe_sha256": producer_recipe_sha,
            "producer_binding_sha256": producer_binding_sha,
            "final_card_sha256": card_sha,
            "final_recipe_sha256": final_recipe_sha,
            "final_binding_sha256": binding_sha,
            "scene_runner_pin": runner_pin_rebind,
            "runner_options": {
                "desktop": desktop,
                "no_mute": True,
                "audio_capture": True,
                "audio_after_restore": bool(args.audio_after_restore),
                "audio_duration_seconds": args.audio_duration,
                "capture_root": capture_root,
            },
        }
        binding_fact = file_fact(binding_path, with_sha=True)
        ready_fact = file_fact(ready_path, with_sha=True)
        recipe_fact = file_fact(recipe_path, with_sha=True)
    elif recipe_bytes is not None:
        producer_binding_sha = str(binding_fact["sha256"])
        binding_bytes = (json.dumps(binding, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        binding_sha = hashlib.sha256(binding_bytes).hexdigest().upper()
        recipe_path.write_bytes(recipe_bytes)
        binding_path.write_bytes(binding_bytes)
        consumer_adjustment = {
            "kind": "explicit_external_pin_update",
            "chain_recipe_changed": False,
            "producer_recipe_sha256": producer_recipe_sha,
            "producer_binding_sha256": producer_binding_sha,
            "final_recipe_sha256": final_recipe_sha,
            "final_binding_sha256": binding_sha,
            "scene_runner_pin": runner_pin_rebind,
            "runner_options": None,
        }
        binding_fact = file_fact(binding_path, with_sha=True)
        recipe_fact = file_fact(recipe_path, with_sha=True)

    result = {key: payload.get(key) for key in (
        "ok", "checkpoint", "checkpoint_sha256", "source_key", "wait",
        "card", "card_sha256", "binding", "ext_tags", "recipe",
    ) if key in payload}
    args.binding = str(binding_path)
    args.source_card = ""
    args._helper_invoked = True
    args._helper_command = command
    args._helper_result = result
    helper_call.update({
        "invoked": True,
        "writes": True,
        "result": result,
        "generated_recipe": recipe_checks,
        "generated_binding": binding_checks,
        "post_restore_summary_checks": post_restore_summary_checks,
        "consumer_adjustment": consumer_adjustment,
    })
    return {
        "schema": RESTORE_SCHEMA, "command": "restore", "ok": True, "legal": True,
        "status": "helper_generated", "plan_only": False,
        "checkpoint": checkpoint_block, "helper_call": helper_call,
        "generated": {"binding": binding_fact, "ready": ready_fact, "recipe": recipe_fact,
                      "runner_command": card_command if args.audio_capture else None},
        "game_started": False,
    }


def _restore_metadata(args: argparse.Namespace) -> Dict[str, Any]:
    """Read caller-supplied real-checkpoint metadata.  Never parse payload."""
    helper: Optional[Dict[str, Any]] = None
    if args.helper:
        helper_path = Path(args.helper)
        helper_fact = file_fact(helper_path, with_sha=True)
        if not helper_fact["exists"]:
            raise PlayerError("E_HELPER_MISSING", str(helper_path), 4)
        if args.helper_sha256 and (helper_fact["sha256"] or "").upper() != args.helper_sha256.upper():
            raise PlayerError("E_HELPER_SHA",
                              {"actual": helper_fact["sha256"], "expected": args.helper_sha256}, 4)
        invoked = bool(getattr(args, "_helper_invoked", False))
        helper = {
            "path": str(helper_path),
            "bytes": helper_fact["bytes"],
            "sha256": helper_fact["sha256"],
            "invoked": invoked,
            "command": getattr(args, "_helper_command", None),
            "result": getattr(args, "_helper_result", None),
            "note": ("parameterized helper invoked by this CLI into a new exclusive work root; "
                     "the emitted family-binding/ready is then consumed by 193"
                     if invoked else
                     "prepare_checkpoint_family.py writes fixed 148 H/D attempt paths and has no "
                     "--output-root; this CLI consumes its family-binding/ready output instead of "
                     "invoking it."),
        }

    binding: Optional[Dict[str, Any]] = None
    binding_fact: Optional[Dict[str, Any]] = None
    if args.binding:
        binding_path = Path(args.binding)
        binding_fact = file_fact(binding_path, with_sha=True)
        if not binding_fact["exists"]:
            raise PlayerError("E_BINDING_MISSING", str(binding_path), 4)
        binding = read_json(binding_path)
        if not isinstance(binding, dict) or binding.get("schema") != "r-nearpoint-family-binding/1":
            raise PlayerError("E_BINDING_SCHEMA", str(binding_path), 4)
        binding_fact["schema"] = binding.get("schema")

    binding_cp: Dict[str, Any] = {}
    binding_derived: Dict[str, Any] = {}
    binding_artifacts: Dict[str, Any] = {}
    if binding is not None:
        binding_cp = _meta_dict(binding, "checkpoint", "E_BINDING_SHAPE")
        binding_derived = _meta_dict(binding, "derived", "E_BINDING_SHAPE")
        binding_artifacts = _meta_dict(binding, "artifacts", "E_BINDING_SHAPE")

    card_path_value = args.source_card or binding_artifacts.get("card")
    if args.source_card and binding_artifacts.get("card") \
            and not _same_path(args.source_card, binding_artifacts.get("card")):
        raise PlayerError("E_METADATA_PATH_MISMATCH",
                          {"source_card": args.source_card,
                           "binding_card": binding_artifacts.get("card")}, 4)
    if not card_path_value:
        raise PlayerError("E_PRODUCER_METADATA_REQUIRED", {
            "helper": helper,
            "gap": ("prepare_checkpoint_family.py has no --output-root/--attempt-root; its write "
                    "targets are fixed under 148 H3 (E) and D. run_scene_player.py will not invoke "
                    "it because that would write 148-owned paths. Run it under 148/8 ownership and "
                    "pass --binding <family-binding.json> or --source-card <ready.json>."),
        }, 4)

    card_path = Path(card_path_value)
    card_fact = file_fact(card_path, with_sha=True)
    if not card_fact["exists"]:
        raise PlayerError("E_SOURCE_CARD_MISSING", str(card_path), 4)
    card = read_json(card_path)
    if not isinstance(card, dict) or card.get("schema") != "apeiria-thread-ready-request/1":
        raise PlayerError("E_SOURCE_CARD_SCHEMA", str(card_path), 4)
    nearpoint = _meta_dict(card, "nearpoint", "E_CARD_NEARPOINT")
    if str(nearpoint.get("mode") or "") != "restore":
        raise PlayerError("E_NOT_RESTORE_CARD",
                          {"source_card": str(card_path), "mode": nearpoint.get("mode")}, 4)
    command = card.get("command")
    if not isinstance(command, list) or not command or not all(isinstance(x, str) for x in command):
        raise PlayerError("E_SOURCE_CARD_COMMAND", str(card_path), 4)

    card_cp = card.get("checkpoint") if isinstance(card.get("checkpoint"), dict) else {}
    checkpoint_values = [
        ("--checkpoint", args.checkpoint),
        ("binding.checkpoint.path", binding_cp.get("path")),
        ("card.checkpoint.path", card_cp.get("path")),
        ("card.nearpoint.checkpoint_storage", nearpoint.get("checkpoint_storage")),
    ]
    checkpoint_path = next((value for _, value in checkpoint_values if value), "")
    if not checkpoint_path:
        raise PlayerError("E_CHECKPOINT_MISSING", "no checkpoint path in args or metadata", 4)
    for label, value in checkpoint_values:
        if value and not _same_path(value, checkpoint_path):
            raise PlayerError("E_METADATA_PATH_MISMATCH",
                              {"checkpoint": checkpoint_path, "field": label, "value": value}, 4)

    expected_sha = (args.checkpoint_sha256 or binding_cp.get("sha256")
                    or card_cp.get("sha256") or "")
    if not expected_sha:
        raise PlayerError("E_CHECKPOINT_SHA_REQUIRED",
                          "pass --checkpoint-sha256 or use metadata with checkpoint.sha256", 4)
    expected_bytes = binding_cp.get("bytes") or card_cp.get("bytes")
    checkpoint_fact = file_fact(Path(checkpoint_path), with_sha=True)
    if not checkpoint_fact["exists"]:
        raise PlayerError("E_CHECKPOINT_NOT_FOUND", str(checkpoint_path), 4)
    if expected_bytes is not None and int(expected_bytes) != int(checkpoint_fact["bytes"]):
        raise PlayerError("E_CHECKPOINT_BYTES",
                          {"actual": checkpoint_fact["bytes"], "expected": int(expected_bytes)}, 4)
    if str(checkpoint_fact["sha256"]).upper() != str(expected_sha).upper():
        raise PlayerError("E_CHECKPOINT_SHA",
                          {"actual": checkpoint_fact["sha256"], "expected": expected_sha}, 4)

    expected_card_sha = args.source_sha256 or binding_artifacts.get("card_sha256") or ""
    if expected_card_sha and str(card_fact["sha256"]).upper() != str(expected_card_sha).upper():
        raise PlayerError("E_SOURCE_CARD_SHA",
                          {"actual": card_fact["sha256"], "expected": expected_card_sha}, 4)

    checks: List[Dict[str, Any]] = [
        {"id": "checkpoint_exists", "ok": True, "detail": str(checkpoint_path)},
        {"id": "checkpoint_bytes", "ok": True, "detail": checkpoint_fact["bytes"]},
        {"id": "checkpoint_sha256", "ok": True, "detail": checkpoint_fact["sha256"]},
        {"id": "source_card_exists", "ok": True, "detail": str(card_path)},
        {"id": "source_card_sha256", "ok": bool(card_fact["sha256"]), "detail": card_fact["sha256"]},
        {"id": "payload_not_parsed", "ok": True, "detail": "only stat + sha256; no checkpoint content output"},
    ]

    def check(cid: str, ok: bool, detail: Any) -> None:
        if not ok:
            raise PlayerError("E_METADATA_MISMATCH", {"check": cid, "detail": detail}, 4)
        checks.append({"id": cid, "ok": True, "detail": detail})

    if binding is not None:
        check("binding.checkpoint_path", _same_path(binding_cp.get("path"), checkpoint_path),
              binding_cp.get("path"))
        if binding_cp.get("sha256"):
            check("binding.checkpoint_sha256",
                  str(binding_cp["sha256"]).upper() == str(checkpoint_fact["sha256"]).upper(),
                  binding_cp["sha256"])
        if binding_cp.get("bytes") is not None:
            check("binding.checkpoint_bytes", int(binding_cp["bytes"]) == int(checkpoint_fact["bytes"]),
                  binding_cp["bytes"])
        if binding_artifacts.get("card"):
            check("binding.card_path", _same_path(binding_artifacts["card"], card_path),
                  binding_artifacts["card"])
        if binding_artifacts.get("card_sha256"):
            check("binding.card_sha256",
                  str(binding_artifacts["card_sha256"]).upper() == str(card_fact["sha256"]).upper(),
                  binding_artifacts["card_sha256"])

    if card_cp:
        if card_cp.get("path"):
            check("card.checkpoint_path", _same_path(card_cp["path"], checkpoint_path), card_cp["path"])
        if card_cp.get("sha256"):
            check("card.checkpoint_sha256",
                  str(card_cp["sha256"]).upper() == str(checkpoint_fact["sha256"]).upper(),
                  card_cp["sha256"])
        if card_cp.get("bytes") is not None:
            check("card.checkpoint_bytes", int(card_cp["bytes"]) == int(checkpoint_fact["bytes"]),
                  card_cp["bytes"])

    required_nearpoint = ("target_bundle_id", "target_source_sha256", "target_source_key",
                          "target_wait_offset", "checkpoint_storage")
    missing_np = [key for key in required_nearpoint if not nearpoint.get(key)]
    if missing_np:
        raise PlayerError("E_CARD_NEARPOINT_FIELDS", missing_np, 4)
    if _meta_int(nearpoint.get("target_wait_offset"), "nearpoint.target_wait_offset") <= 0:
        raise PlayerError("E_CARD_NEARPOINT_FIELDS", "target_wait_offset must be positive", 4)

    if binding_derived:
        check("bundle_id", str(binding_derived.get("bundle_id") or "") == str(nearpoint["target_bundle_id"]),
              {"binding": binding_derived.get("bundle_id"), "card": nearpoint["target_bundle_id"]})
        check("source_sha256",
              str(binding_derived.get("source_sha256") or "").lower() == str(nearpoint["target_source_sha256"]).lower(),
              {"binding": binding_derived.get("source_sha256"), "card": nearpoint["target_source_sha256"]})
        check("source_key", str(binding_derived.get("source_key") or "") == str(nearpoint["target_source_key"]),
              {"binding": binding_derived.get("source_key"), "card": nearpoint["target_source_key"]})
        check("wait_offset",
              _meta_int(binding_derived.get("wait_offset"), "binding.derived.wait_offset")
              == _meta_int(nearpoint["target_wait_offset"], "nearpoint.target_wait_offset"),
              {"binding": binding_derived.get("wait_offset"), "card": nearpoint["target_wait_offset"]})
        card_resume = _meta_int(nearpoint.get("target_wait_resume_offset") or 0,
                                "nearpoint.target_wait_resume_offset")
        if card_resume:
            check("wait_resume_offset",
                  _meta_int(binding_derived.get("wait_resume_offset"), "binding.derived.wait_resume_offset")
                  == card_resume,
                  {"binding": binding_derived.get("wait_resume_offset"), "card": card_resume})
        if nearpoint.get("capture_run") and binding_derived.get("capture_run"):
            check("capture_run",
                  str(nearpoint["capture_run"]) == str(binding_derived["capture_run"]),
                  {"binding": binding_derived["capture_run"], "card": nearpoint["capture_run"]})

    old_label = _command_value(command, ("--run", "--label", "--run-label"))
    derived = {
        "bundle_id": str(binding_derived.get("bundle_id") or nearpoint.get("target_bundle_id") or ""),
        "source_sha256": str(binding_derived.get("source_sha256") or nearpoint.get("target_source_sha256") or ""),
        "source_key": str(binding_derived.get("source_key") or nearpoint.get("target_source_key") or ""),
        "wait_offset": _meta_int(binding_derived.get("wait_offset") or nearpoint.get("target_wait_offset"),
                                 "wait_offset"),
        "wait_resume_offset": _meta_int(binding_derived.get("wait_resume_offset")
                                        or nearpoint.get("target_wait_resume_offset") or 0,
                                        "wait_resume_offset"),
        "capture_run": str(binding_derived.get("capture_run") or nearpoint.get("capture_run") or ""),
    }
    return {
        "binding": binding,
        "binding_fact": binding_fact,
        "card": card,
        "card_path": card_path,
        "card_fact": card_fact,
        "nearpoint": nearpoint,
        "checkpoint_path": str(checkpoint_path),
        "checkpoint_fact": checkpoint_fact,
        "derived": derived,
        "checks": checks,
        "old_label": old_label,
        "helper": helper,
        "resume_unconstrained": (_meta_int(nearpoint.get("target_wait_resume_offset") or 0,
                                           "nearpoint.target_wait_resume_offset") == 0),
    }


def _restore_plan(args: argparse.Namespace) -> Tuple[Dict[str, Any], List[str]]:
    if args.execute and args.plan_only:
        raise PlayerError("E_PLAN_EXECUTE_CONFLICT", "--plan-only and --execute are mutually exclusive", 2)
    if args.execute and not (args.grant_ref or "").strip():
        raise PlayerError("E_GRANT_REQUIRED", "--execute requires --grant-ref", 2)
    meta = _restore_metadata(args)
    connector_mode = args.connector
    output_arg = Path(args.output).resolve() if args.output else None

    attempt_id = (args.attempt_id or "").strip()
    label = (args.label or "").strip()
    task_note = ""

    if connector_mode == "attempt":
        if not READY_ATTEMPT.is_file():
            raise PlayerError("E_CONNECTOR_MISSING", str(READY_ATTEMPT), 4)
        if output_arg is None:
            raise PlayerError("E_OUTPUT_REQUIRED", "--connector attempt requires --output", 2)
        output = output_arg
        if output.exists() and (output.is_file() or any(output.iterdir())):
            raise PlayerError("E_OUTPUT_NOT_EMPTY", str(output), 4)
        if not attempt_id:
            attempt_id = "r216-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        if not re.match(r"^[A-Za-z0-9._-]{1,64}$", attempt_id):
            raise PlayerError("E_ATTEMPT_ID", attempt_id, 2)
        label = label or (attempt_id + "-restore")
        if not re.match(r"^[A-Za-z0-9._-]{1,80}$", label):
            raise PlayerError("E_LABEL", label, 2)
        if meta["old_label"] and label == meta["old_label"]:
            raise PlayerError("E_LABEL_UNCHANGED", label, 2)
        control_dir = (Path(args.control_dir).resolve() if args.control_dir
                       else Path(str(output) + ".control"))
        command = [
            sys.executable, "-B", "-X", "utf8", str(READY_ATTEMPT), "run",
            "--source", str(meta["card_path"]),
            "--source-sha256", str(meta["card_fact"]["sha256"]),
            "--output", str(output),
            "--attempt-id", attempt_id,
            "--label", label,
        ]
        if args.control_dir:
            command += ["--control-dir", str(control_dir)]
        if (args.grant_ref or "").strip():
            command += ["--grant-ref", args.grant_ref.strip()]
        if args.execute:
            command += ["--execute"]
        connector = {
            "path": str(READY_ATTEMPT),
            "sha256": sha256_file(READY_ATTEMPT),
            "mode": "same-source derive+validate" if not args.execute else "same-source derive+execute",
        }
        attempt = {
            "mode": "attempt",
            "id": attempt_id,
            "label": label,
            "output": str(output),
            "control_dir": str(control_dir),
            "card_default": str(output) + ".attempt" + os.sep + "ready-" + attempt_id + ".json",
            "output_is_source_card": False,
        }
    else:
        if not READY_TASK.is_file():
            raise PlayerError("E_CONNECTOR_MISSING", str(READY_TASK), 4)
        card_output = (meta["card"].get("output")
                       or _command_value(meta["card"].get("command"), ("--output",)))
        if not card_output:
            raise PlayerError("E_CARD_OUTPUT", "source card has no output/--output", 4)
        output = Path(card_output).resolve()
        if output_arg is not None and not _same_path(output_arg, output):
            raise PlayerError("E_TASK_OUTPUT_FIXED",
                              {"card_output": str(output), "cli_output": str(output_arg)}, 2)
        control_dir = (Path(args.control_dir).resolve() if args.control_dir
                       else Path(str(output) + ".control"))
        if control_dir.exists() and (control_dir.is_file() or any(control_dir.iterdir())):
            raise PlayerError("E_CONTROL_NOT_EMPTY", str(control_dir), 4)
        action = "run" if args.execute else "validate"
        command = [sys.executable, "-B", "-X", "utf8", str(READY_TASK), action,
                   "--ready-request", str(meta["card_path"]),
                   "--control-dir", str(control_dir)]
        if args.execute:
            command += ["--execute", "--grant-ref", args.grant_ref.strip()]
        connector = {
            "path": str(READY_TASK),
            "sha256": sha256_file(READY_TASK),
            "mode": "task run+execute" if args.execute else "task validate",
        }
        attempt = {
            "mode": "task",
            "id": attempt_id or None,
            "label": label or None,
            "output": str(output),
            "control_dir": str(control_dir),
            "card_default": str(meta["card_path"]),
            "output_is_source_card": True,
        }
        task_note = "task mode uses the source card output/control; --output, if supplied, must match it"

    plan: Dict[str, Any] = {
        "schema": RESTORE_SCHEMA,
        "command": "restore",
        "ok": True,
        "legal": True,
        "status": "restore_planned",
        "checkpoint": {
            "path": meta["checkpoint_path"],
            "bytes": meta["checkpoint_fact"]["bytes"],
            "sha256": meta["checkpoint_fact"]["sha256"],
            "format": str(meta["nearpoint"].get("checkpoint_format")
                          or meta["card"].get("checkpoint_format") or ""),
            "payload_inspected": False,
            "content_printed": False,
        },
        "producer": {
            "binding": meta["binding_fact"],
            "source_card": meta["card_fact"],
            "helper": meta["helper"],
            "metadata_authority": "148 producer; this CLI consumed emitted metadata, did not parse checkpoint payload",
            "helper_gap": ("prepare_checkpoint_family.py has no --output-root/--attempt-root; its writes are "
                           "fixed 148 H/E and D paths. Run it under 148/8 ownership and pass --binding or "
                           "--source-card."),
        },
        "derived": meta["derived"],
        "checks": meta["checks"],
        "source_card": {
            "path": str(meta["card_path"]),
            "sha256": meta["card_fact"]["sha256"],
            "bytes": meta["card_fact"]["bytes"],
            "old_label": meta["old_label"],
            "status": meta["card"].get("status"),
        },
        "output": str(output),
        "control_dir": str(control_dir),
        "attempt": attempt,
        "connector": connector,
        "connector_command": command,
        "connector_command_text": subprocess.list2cmdline(command),
        "plan_only": bool(args.plan_only),
        "execute_requested": bool(args.execute),
        "execute_requires_grant": True,
        "restore_started": False,
        "game_started": False,
        "business_pass": None,
        "resume_unconstrained": bool(meta["resume_unconstrained"]),
        "task_note": task_note,
        "non_claims": [
            "checkpoint metadata is caller-supplied and is not a substitute for a real restore run",
            "193 derivation/validation does not start a game unless --execute and a valid grant are supplied",
            "expected/derived bindings are not actual restore success; business_pass stays null",
        ],
    }
    return plan, command


def cmd_restore(args: argparse.Namespace) -> int:
    if args.plan_only and args.execute:
        raise PlayerError("E_PLAN_EXECUTE_CONFLICT", "--plan-only and --execute are mutually exclusive", 2)
    if args.execute and not (args.grant_ref or "").strip():
        raise PlayerError("E_GRANT_REQUIRED", "--execute requires --grant-ref", 2)
    if ((args.audio_capture or args.audio_after_restore or args.audio_duration is not None
         or args.scene_runner_previous_sha256 or args.scene_runner_sha256)
            and not args.helper_work_root):
        raise PlayerError("E_RUNNER_AUDIO_HELPER_REQUIRED",
                          "runner command/pin options are only applied to this invocation's helper-generated outputs", 2)
    helper_info = None
    if args.helper_work_root:
        helper_info = _helper_invoke_or_plan(args)
        if args.plan_only:
            emit(helper_info, args.json)
            return 0
        if not args.connector:
            args.connector = "task"
    if not args.connector:
        args.connector = "attempt"
    plan, command = _restore_plan(args)
    if helper_info is not None:
        plan["helper_call"] = helper_info.get("helper_call")
        plan["generated"] = helper_info.get("generated")
    if args.plan_only:
        emit(plan, args.json)
        return 0
    timeout = 3600 if args.execute else 300
    try:
        proc = subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise PlayerError("E_CONNECTOR_TIMEOUT", {"command": command, "timeout_s": timeout}, 4)
    except OSError as exc:
        raise PlayerError("E_CONNECTOR_SPAWN", str(exc)[:500], 4)
    try:
        connector = json.loads(proc.stdout)
    except json.JSONDecodeError:
        connector = {
            "ok": False,
            "error": "E_CONNECTOR_OUTPUT",
            "detail": (proc.stderr or proc.stdout or "")[-1000:],
        }
    plan["connector_result"] = {
        key: connector.get(key) for key in (
            "ok", "status", "executed", "attempt_id", "card", "card_sha256",
            "output", "control_dir", "validation", "receipt", "pins_checked_files",
            "pins_unverified_count", "source_sha256", "non_claims",
        )
        if key in connector
    }
    plan["connector_exit_code"] = proc.returncode
    plan["ok"] = bool(connector.get("ok")) and proc.returncode == 0
    if connector.get("status"):
        plan["status"] = connector.get("status")
    elif connector.get("executed"):
        plan["status"] = "restore_executed"
    else:
        plan["status"] = "restore_failed" if proc.returncode else "restore_validated"
    plan["executed"] = bool(connector.get("executed"))
    plan["restore_started"] = bool(connector.get("executed"))
    plan["game_started"] = None if args.execute else False
    plan["business_pass"] = None
    if not plan["ok"]:
        plan["error"] = connector.get("error") or "E_CONNECTOR"
        plan["detail"] = connector.get("detail") or (proc.stderr or "")[-1000:]
        emit(plan, args.json)
        return 2
    emit(plan, args.json)
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    works = [_summary_for_work(w) for w in WORK_ORDER]
    total_in_scope = sum(w.get("in_scope", 0) for w in works)
    total_inventory = sum(w.get("inventory", 0) for w in works)
    four_version_inventory = sum(w.get("inventory", 0) for w in works if w["work"] in ("OT", "OTA", "OTV", "OTR"))
    out = {
        "schema": SCHEMA, "command": "status", "generated_at": now_local(),
        "works": works,
        "product_in_scope_scenes": total_in_scope,
        "catalog_inventory_scenes": total_inventory,
        "four_version_inventory_denominator": four_version_inventory,
        "otv_recipe_catalog": None,
        "otv_secondary_validation": None,
        "restore_entry": {
            "command": "restore",
            "requires": ["real checkpoint", "148-produced family-binding or ready card",
                         "new exclusive output", "new attempt id"],
            "plan_only_default": False,
            "default_mode": "193 same-source derive+validate (no game)",
            "validate_without_game": True,
            "execute_requires_grant": True,
            "game_started_by_default": False,
        },
        "global_pending": [
            ("R default state/restore service pending (214/148); `restore` entry is available only "
             "with a real checkpoint + 148-produced metadata; no fixed R checkpoint registered"),
            "OTV Misaki M## has no execution-ready recipe except M09_02 (requires run expansion)",
            "OT only s01_01a has a proven per-scene builder/run; other 387 have no fixed ready card",
            "OTA has no public per-scene runner (bulk pipeline only; 0x41A810 block)",
            "NavelPlus is a source-level catalog only; no public per-scene runner",
        ],
        "game_started": False,
    }
    try:
        cat = otv_catalog()
        classif = cat.get("classification") or {}
        out["otv_recipe_catalog"] = {
            "path": str(OTV_CATALOG),
            "sha256": sha256_file(OTV_CATALOG),
            "classification": classif,
        }
    except PlayerError as exc:
        out["otv_recipe_catalog"] = {"error": exc.code, "detail": exc.detail}
    manifest_142 = ISSUE / "dispatch-20261104-thread142-entry-consumer" / "manifest.json"
    if manifest_142.is_file():
        try:
            m142 = read_json(manifest_142)
            part = (m142.get("class_partition") or {}).get("state_proven_execution_ready") or {}
            out["otv_secondary_validation"] = {
                "path": str(manifest_142),
                "sha256": sha256_file(manifest_142),
                "source_sha256": (m142.get("baseline", {}).get("entry_recipes") or {}).get("sha256"),
                "static_ready": part.get("static_ready"),
                "pending": part.get("pending"),
                "note": "thread142 revalidation of the same recipe set; static-ready is not a run pass",
            }
        except Exception as exc:
            out["otv_secondary_validation"] = {"path": str(manifest_142),
                                               "error": type(exc).__name__ + ":" + str(exc)[:200]}
    emit(out, args.json, table=("works", ["work", "catalog_status", "inventory", "in_scope", "shared", "chapter_count", "in_scope_entry_ready", "shared_entry_ready"]))
    return 0


def _ready_request_plan(path: Path, work: str, sid: str, grant_ref: str) -> Dict[str, Any]:
    data = read_json(path)
    blockers: List[str] = []
    if data.get("requires_merge"):
        blockers.append("requires_merge")
    if data.get("requires_candidate_rebuild"):
        blockers.append("requires_candidate_rebuild")
    status = str(data.get("status") or "")
    if status in ("blocked", "pending") or "not_executable" in status:
        blockers.append("status:" + status)
    entry_obj = data.get("entry") or {}
    card_scenes: List[str] = []
    for candidate in (entry_obj.get("scene"), entry_obj.get("capture_scene"),
                      data.get("operation_scene"), data.get("target_scene")):
        if candidate and candidate not in card_scenes:
            card_scenes.append(candidate)
    card_scene = next((s for s in card_scenes if s == sid), "")
    if card_scenes and not card_scene:
        raise PlayerError("E_READY_SCENE_MISMATCH",
                          "ready card scenes %r do not include requested %r" % (card_scenes, sid), 4)
    command = data.get("command") or []
    if not isinstance(command, list) or not command:
        blockers.append("command_missing")
    legal = not blockers
    runner_exists = False
    for item in command:
        if isinstance(item, str) and item.lower().endswith(".py"):
            runner_exists = Path(item).is_file()
            break
    if command and not runner_exists:
        blockers.append("runner_missing")
        legal = False
    ready_task_command = [sys.executable, "-B", str(READY_TASK), "run",
                          "--ready-request", str(path), "--execute"]
    if grant_ref:
        ready_task_command += ["--grant-ref", grant_ref]
    return {
        "schema": START_SCHEMA,
        "work": work,
        "scene_id": sid,
        "scope": "fixed_ready_request",
        "legal": legal,
        "status": "legal_ready_request" if legal else "pending_ready_request",
        "mode": "fixed_ready_request",
        "reason": "fixed 193 ready request" if legal else "ready request is not executable yet: " + ",".join(blockers),
        "blockers": blockers,
        "ready_request": {"path": str(path), "sha256": sha256_file(path), "bytes": path.stat().st_size,
                          "card_scene": card_scene, "card_scenes": card_scenes, "card_status": status,
                          "requires_merge": bool(data.get("requires_merge")),
                          "requires_candidate_rebuild": bool(data.get("requires_candidate_rebuild"))},
        "game_command": command,
        "ready_task_command": ready_task_command,
        "execute_supported": legal,
        "expected_is_actual": False,
        "actual_path": None,
        "game_started": False,
    }


def _otv_plan(rec: Dict[str, Any], candidate: Optional[Path], output: Optional[Path],
              include_shared: bool) -> Dict[str, Any]:
    e = entry_for(rec)
    plan = {
        "schema": START_SCHEMA, "work": "OTV", "scene_id": rec["scene_id"],
        "scope": rec["scope"], "legal": False, "status": e["status"],
        "mode": e.get("mode"), "reason": e.get("reason"),
        "entry": e, "expected_is_actual": False, "actual_path": None,
        "game_started": False, "execute_supported": False,
    }
    if not e["legal"]:
        return plan
    cand = candidate
    if cand is None and DEFAULT_OTV_CANDIDATE.is_dir():
        cand = DEFAULT_OTV_CANDIDATE
    if cand is None or not cand.is_dir() or not (cand / "game").is_dir():
        plan.update({"status": "pending_candidate", "legal": False,
                     "reason": "legal recipe exists, but no existing OTV candidate was supplied/found"})
        return plan
    out = output
    if out is None:
        plan.update({"status": "pending_output", "legal": False,
                     "reason": "legal recipe exists, but --output is required (must be a new/empty run directory)"})
        plan["candidate"] = str(cand)
        return plan
    if out.exists() and (out.is_file() or any(out.iterdir())):
        plan.update({"status": "pending_output", "legal": False,
                     "reason": "output exists and is not empty; refusing to reuse it"})
        plan["candidate"] = str(cand)
        plan["output"] = str(out)
        return plan
    cmd = [sys.executable, "-X", "utf8", "-B", str(OTV_RUNNER),
           "--candidate", str(cand), "--output", str(out),
           "--entry-recipes", str(OTV_RECIPES), "--entry", rec["scene_id"],
           "--audio", "on"]
    plan.update({"status": "legal_recipe_ready", "legal": True,
                 "candidate": str(cand), "output": str(out),
                 "command": cmd, "command_text": subprocess.list2cmdline(cmd),
                 "reason": "existing OTV runner + pinned entry recipe; 193/owner executes, this CLI only plans"})
    return plan


def _ot_plan(rec: Dict[str, Any], candidate: Optional[Path]) -> Dict[str, Any]:
    e = entry_for(rec)
    plan = {"schema": START_SCHEMA, "work": "OT", "scene_id": rec["scene_id"],
            "scope": rec["scope"], "legal": bool(e["legal"]), "status": e["status"],
            "mode": e.get("mode"), "reason": e.get("reason"), "entry": e,
            "expected_is_actual": False, "actual_path": None, "game_started": False,
            "execute_supported": False}
    if not e["legal"]:
        return plan
    if candidate is None:
        plan.update({"status": "pending_candidate", "legal": False,
                     "reason": "proven builder needs a new candidate root (--candidate)"})
        return plan
    build = [sys.executable, "-X", "utf8", "-B", str(OT_RUNNER), "build",
             "--candidate", str(candidate), "--scene", rec["scene_id"]]
    run = [sys.executable, "-X", "utf8", "-B", str(OT_RUNNER), "run",
           "--candidate", str(candidate)]
    plan.update({"candidate": str(candidate), "commands": {"build": build, "run": run},
                 "commands_text": {"build": subprocess.list2cmdline(build),
                                   "run": subprocess.list2cmdline(run)},
                 "reason": "existing OT builder/run; cold start proven only for s01_01a"})
    return plan


def plan_start(work: str, sid: str, include_shared: bool = False,
               candidate: Optional[Path] = None, output: Optional[Path] = None,
               ready_request: Optional[Path] = None, grant_ref: str = "") -> Dict[str, Any]:
    rec = find_record(work, sid)
    if rec["scope"] == "shared" and not include_shared:
        raise PlayerError("E_NOT_IN_SCOPE",
                          "scene %s:%s is shared scope; pass --include-shared to plan it" % (work, sid), 4)
    if ready_request:
        return _ready_request_plan(ready_request, work, sid, grant_ref)
    if work == "OTV":
        return _otv_plan(rec, candidate, output, include_shared)
    if work == "OT":
        return _ot_plan(rec, candidate)
    e = entry_for(rec)
    return {"schema": START_SCHEMA, "work": work, "scene_id": sid, "scope": rec["scope"],
            "legal": False, "status": e["status"], "mode": e.get("mode"),
            "reason": e.get("reason"), "entry": e,
            "expected_is_actual": False, "actual_path": None,
            "game_started": False, "execute_supported": False}


def cmd_start(args: argparse.Namespace) -> int:
    if args.execute and not args.ready_request:
        raise PlayerError("E_EXECUTE_REQUIRES_READY_REQUEST",
                          "this thin entry does not launch arbitrary scenes; --execute is only for a fixed 193 ready request", 2)
    plan = plan_start(args.work, args.scene, include_shared=args.include_shared,
                      candidate=Path(args.candidate) if args.candidate else None,
                      output=Path(args.output) if args.output else None,
                      ready_request=Path(args.ready_request) if args.ready_request else None,
                      grant_ref=args.grant_ref or "")
    plan["cli_command"] = "start"
    if args.execute:
        if not plan.get("legal"):
            raise PlayerError("E_NOT_LEGAL", plan.get("reason") or plan.get("status"), 5)
        if not args.grant_ref:
            raise PlayerError("E_GRANT_REQUIRED", "--execute requires --grant-ref", 2)
        cmd = plan["ready_task_command"]
        proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        plan["executed"] = True
        plan["execute_attempted"] = True
        plan["execute_exit_code"] = proc.returncode
        plan["execute_stdout_tail"] = (proc.stdout or "")[-4000:]
        plan["execute_stderr_tail"] = (proc.stderr or "")[-2000:]
        plan["game_started"] = None
        plan["business_pass"] = None
        plan["execute_note"] = "193 receipt/owned/terminal decides actual start/pass; CLI exit is not business pass"
        emit(plan, args.json)
        return proc.returncode
    if args.require_legal and not plan.get("legal"):
        emit(plan, args.json)
        return 5
    emit(plan, args.json)
    return 0


def cmd_selfcheck(args: argparse.Namespace) -> int:
    checks: List[Dict[str, Any]] = []
    warnings: List[str] = []

    def add(cid: str, ok: bool, detail: Any) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    counts: Dict[str, Any] = {}
    for work, expected in (("OT", 388), ("OTA", 172), ("OTV", 463), ("OTR", 418), ("NP", 28)):
        try:
            rs = records(work)
            counts[work] = len(rs)
            add("%s_count" % work, len(rs) == expected, {"actual": len(rs), "expected": expected})
        except PlayerError as exc:
            counts[work] = None
            add("%s_count" % work, False, {"error": exc.code, "detail": exc.detail})

    try:
        otv = records("OTV")
        m = [r for r in otv if r["scene_id"].startswith("M")]
        s = [r for r in otv if r["scene_id"].startswith("S")]
        p = [r for r in otv if r["scene_id"].startswith("P")]
        counts["OTV_M"] = len(m)
        counts["OTV_S"] = len(s)
        counts["OTV_P"] = len(p)
        add("OTV_M_27", len(m) == 27, len(m))
        scene_files = list(OTV_SCENE_ROOT.glob("*.tjs")) if OTV_SCENE_ROOT.is_dir() else []
        counts["OTV_scene_files"] = len(scene_files)
        add("OTV_scene_files_463", len(scene_files) == 463, len(scene_files))
        add("OTV_M_files_present", all((OTV_SCENE_ROOT / (r["scene_id"] + ".tjs")).is_file() for r in m),
            {"checked": len(m)})
    except PlayerError as exc:
        add("OTV_M_27", False, {"error": exc.code, "detail": exc.detail})

    try:
        otr = records("OTR")
        s03c = [r for r in otr if r["scene_id"].startswith("s03c")]
        counts["OTR_s03c"] = len(s03c)
        add("OTR_s03c_55", len(s03c) == 55, len(s03c))
        add("OTR_route_entry_s03_09a2", any(r["scene_id"] == "s03_09a2" for r in otr), "connector present in 418 inventory")
    except PlayerError as exc:
        add("OTR_s03c_55", False, {"error": exc.code, "detail": exc.detail})

    try:
        np = records("NP")
        counts["NP"] = len(np)
        add("NP_28", len(np) == 28, len(np))
        add("NP_scripts_present", all((NP_SCRIPT_DIR / r["scene_id"]).is_file() for r in np), {"checked": len(np)})
    except PlayerError as exc:
        add("NP_28", False, {"error": exc.code, "detail": exc.detail})

    # scope arithmetic
    try:
        in_scope = sum(1 for w in ("OT", "OTA", "OTV", "OTR", "NP") for r in records(w) if r["scope"] == "in_scope")
        counts["product_in_scope"] = in_scope
        add("product_in_scope_670", in_scope == 670, in_scope)
        four = sum(len(records(w)) for w in ("OT", "OTA", "OTV", "OTR"))
        counts["four_version_inventory"] = four
        add("four_version_inventory_1441", four == 1441, four)
    except PlayerError as exc:
        add("product_in_scope_670", False, {"error": exc.code, "detail": exc.detail})

    # OTV recipe/catalog pins
    try:
        recipes = otv_recipes()
        n = len(recipes.get("entries") or {})
        pin = sha256_file(OTV_RECIPES)
        counts["OTV_recipes"] = n
        add("OTV_recipe_pin", pin.upper() == OTV_RECIPE_PIN.upper(), {"actual": pin, "expected": OTV_RECIPE_PIN})
        add("OTV_recipe_count_393", n == 393, n)
        cat = otv_catalog()
        cls = cat.get("classification") or {}
        counts["OTV_catalog_classification"] = cls
        add("OTV_catalog_463", cls.get("scenes_total") == 463, cls.get("scenes_total"))
        mrecipes = [k for k in (recipes.get("entries") or {}) if k.startswith("M")]
        counts["OTV_M_recipes"] = len(mrecipes)
        add("OTV_M_recipe_boundary", len(mrecipes) == 1 and mrecipes[0] == "M09_02",
            {"m_recipes": mrecipes, "expected": ["M09_02"]})
        add("OTV_M_no_legal_cold_start", all(not entry_for(r)["legal"] for r in records("OTV") if r["scene_id"].startswith("M")),
            {"checked": len([r for r in records("OTV") if r["scene_id"].startswith("M")])})
    except PlayerError as exc:
        add("OTV_recipe_pin", False, {"error": exc.code, "detail": exc.detail})

    # checkpoint verification
    try:
        fact = file_fact(OTV_CHECKPOINT, with_sha=True)
        counts["OTV_checkpoint_bytes"] = fact["bytes"]
        add("OTV_checkpoint_exists", fact["exists"], fact["path"])
        add("OTV_checkpoint_bytes", fact["bytes"] == OTV_CHECKPOINT_BYTES,
            {"actual": fact["bytes"], "expected": OTV_CHECKPOINT_BYTES})
        add("OTV_checkpoint_sha", bool(fact["sha256"]) and fact["sha256"].upper() == OTV_CHECKPOINT_SHA,
            {"actual": fact["sha256"], "expected": OTV_CHECKPOINT_SHA})
        s = state_for(find_record("OTV", "S01_02E"), check=True)
        add("OTV_state_verified", s.get("state_status") == "verified" and bool(s.get("resume_available")), s.get("state_status"))
        add("OTV_state_not_whole_scene", s.get("restore_verified") is True and "not whole-scene/AV proof" in (s.get("boundaries") or []), s.get("boundaries"))
    except PlayerError as exc:
        add("OTV_checkpoint_exists", False, {"error": exc.code, "detail": exc.detail})

    try:
        rec = read_json(OTV_CHECKPOINT_RECEIPT)
        cap = (rec.get("prefix") or {}).get("capture_scene")
        counts["OTV_checkpoint_capture_scene"] = cap
        add("OTV_checkpoint_receipt_scene", cap == "S01_02E", cap)
        add("OTV_checkpoint_receipt_not_av", rec.get("normal_av") is False and rec.get("story_pass") is False,
            {"normal_av": rec.get("normal_av"), "story_pass": rec.get("story_pass")})
    except Exception as exc:
        add("OTV_checkpoint_receipt_scene", False, type(exc).__name__ + ":" + str(exc)[:200])

    # R pending
    try:
        rstate = state_for(find_record("OTR", "s01_02a"), check=True)
        add("R_restore_pending", rstate.get("state_status") == "pending" and not rstate.get("restore_verified"), rstate.get("reason"))
        add("R_nearpoint_cards_present", all(p.is_file() for p in (R_NEARPOINT_CARD_CAPTURE, R_NEARPOINT_CARD_RESTORE)),
            {"capture": R_NEARPOINT_CARD_CAPTURE.is_file(), "restore": R_NEARPOINT_CARD_RESTORE.is_file()})
    except PlayerError as exc:
        add("R_restore_pending", False, {"error": exc.code, "detail": exc.detail})

    # start planner assertions: no fake arbitrary cold start
    try:
        p1 = plan_start("OTV", "M01_01", include_shared=True)
        add("start_M01_01_pending", p1.get("legal") is False and p1.get("status") == "pending_no_legal_recipe", p1.get("status"))
        import uuid
        p2 = plan_start("OTV", "S01_04L", include_shared=True,
                        candidate=DEFAULT_OTV_CANDIDATE,
                        output=Path(str(args.state_dir)) / ("_selfcheck_never_created_" + uuid.uuid4().hex)
                        if getattr(args, "state_dir", None) else
                        Path(__file__).resolve().parent / ("_selfcheck_never_created_" + uuid.uuid4().hex))
        add("start_S01_04L_legal_recipe", p2.get("legal") is True and p2.get("mode") == "otv_entry_recipe",
            {"status": p2.get("status"), "candidate": p2.get("candidate")})
        p3 = plan_start("OT", "s01_01a",
                        candidate=Path(__file__).resolve().parent / "_selfcheck_ot_candidate_never_created")
        add("start_OT_s01_01a_builder_ready", p3.get("legal") is True and p3.get("status") == "builder_ready_proven", p3.get("status"))
        p4 = plan_start("OT", "s01_02a")
        add("start_OT_s01_02a_pending", p4.get("legal") is False and p4.get("status") == "builder_unproven", p4.get("status"))
        p5 = plan_start("OTR", "s03c_01a")
        add("start_OTR_s03c_pending", p5.get("legal") is False and p5.get("status") == "pending_r_restore_interface", p5.get("status"))
        p6 = plan_start("NP", "a01_a0")
        add("start_NP_pending", p6.get("legal") is False and p6.get("status") == "source_only_no_runner", p6.get("status"))
    except PlayerError as exc:
        add("start_planner", False, {"error": exc.code, "detail": exc.detail})

    # runner existence
    for name, p in (("OT_runner", OT_RUNNER), ("OTV_runner", OTV_RUNNER),
                    ("OTR_runner", OTR_RUNNER), ("ready_task_193", READY_TASK)):
        add(name, p.is_file(), str(p))

    # catalog sources
    for name, p in (("OT_manifest", OT_MANIFEST), ("OTA_manifest", OTA_MANIFEST),
                    ("OTV_index", OTV_INDEX), ("OTR_manifest", OTR_MANIFEST),
                    ("NP_script_dir", NP_SCRIPT_DIR), ("OTV_entry_catalog", OTV_CATALOG),
                    ("OTV_entry_recipes", OTV_RECIPES)):
        add(name, p.exists(), str(p))

    warnings.extend([
        "OTV catalog has 200 execution_ready recipes; thread142 revalidated 154 static-ready and 46 pending; neither is a run pass",
        "OTV M## has only M09_02 recipe (requires run expansion), so no Misaki-route scene is legally cold-startable yet",
        "OT only s01_01a has a proven builder/run; the other 387 are catalog-only",
        "R restore/entry interface is pending; no R checkpoint is generated or restorable",
        "NavelPlus is source-only (28 scripts); no public per-scene runner",
        "No game/TVP/GUI/AV was started by this selfcheck",
    ])
    out = {
        "schema": SELFCHECK_SCHEMA, "generated_at": now_local(),
        "ok": all(c["ok"] for c in checks),
        "checks": checks, "check_count": len(checks),
        "passed": sum(1 for c in checks if c["ok"]),
        "failed": sum(1 for c in checks if not c["ok"]),
        "counts": counts, "warnings": warnings,
        "game_started": False, "tvp_started": False, "gui_started": False,
    }
    emit(out, args.json)
    return 0 if out["ok"] else 1


def _fmt(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "-"
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def print_table(rows: List[Dict[str, Any]], headers: List[str]) -> None:
    if not rows:
        print("(empty)")
        return
    widths = {h: len(h) for h in headers}
    for r in rows:
        for h in headers:
            widths[h] = max(widths[h], len(_fmt(_get_path(r, h))))
    print("  ".join(h.ljust(widths[h]) for h in headers))
    print("  ".join("-" * widths[h] for h in headers))
    for r in rows:
        print("  ".join(_fmt(_get_path(r, h)).ljust(widths[h]) for h in headers))


def _get_path(obj: Dict[str, Any], dotted: str) -> Any:
    cur: Any = obj
    for part in dotted.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


def emit(obj: Dict[str, Any], as_json: bool, table: Optional[Tuple[str, List[str]]] = None) -> None:
    if as_json:
        print(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=False))
        return
    if table and isinstance(obj.get(table[0]), list):
        print_table(obj[table[0]], table[1])
        return
    # fallback human form: a compact header plus JSON for detail commands
    print(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=False))


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="machine-readable JSON")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)

    w = sub.add_parser("works", parents=[common], help="list product works and scope counts")
    w.set_defaults(func=cmd_works)

    c = sub.add_parser("chapters", parents=[common], help="list chapters derived from existing scene ids")
    c.add_argument("--work", required=True, choices=WORK_ORDER)
    c.add_argument("--scope", choices=("in_scope", "shared", "all"), default="in_scope")
    c.set_defaults(func=cmd_chapters)

    l = sub.add_parser("list", parents=[common], help="list scenes")
    l.add_argument("--work", required=True, choices=WORK_ORDER)
    l.add_argument("--chapter", default="")
    l.add_argument("--scope", choices=("in_scope", "shared", "all"), default="in_scope")
    l.add_argument("--limit", type=int, default=0)
    l.add_argument("--offset", type=int, default=0)
    l.set_defaults(func=cmd_list)

    s = sub.add_parser("show", parents=[common], help="show one scene contract record")
    s.add_argument("--work", required=True, choices=WORK_ORDER)
    s.add_argument("--scene", required=True)
    s.add_argument("--include-shared", action="store_true")
    s.set_defaults(func=cmd_show)

    st = sub.add_parser("states", parents=[common], help="list/verify known states; missing_state is explicit")
    st.add_argument("--work", choices=WORK_ORDER)
    st.add_argument("--scene")
    st.set_defaults(func=cmd_states)

    stat = sub.add_parser("status", parents=[common], help="product/capability summary")
    stat.set_defaults(func=cmd_status)

    restore = sub.add_parser(
        "restore", parents=[common],
        help="consume a real R checkpoint + 148-produced metadata; 193 derive/validate (no game unless --execute with grant)")
    restore.add_argument("--checkpoint", default="", help="real R checkpoint path")
    restore.add_argument("--checkpoint-sha256", default="", help="expected checkpoint SHA-256")
    restore.add_argument("--source-card", default="", help="existing 148 ready card (read-only source)")
    restore.add_argument("--source-sha256", default="", help="expected source card SHA-256")
    restore.add_argument("--binding", default="", help="148 prepare_checkpoint_family family-binding.json")
    restore.add_argument("--helper", default="", help="parameterized helper path; invoked only with --helper-work-root")
    restore.add_argument("--helper-sha256", default="", help="expected producer helper SHA-256")
    restore.add_argument("--helper-work-root", default="",
                         help="new exclusive root; invoke the parameterized helper there, then consume its binding/ready")
    restore.add_argument("--helper-label", default="", help="label for helper-generated ready/recipe")
    restore.add_argument("--chain", default="",
                         help="helper chain offsets, passed through unchanged")
    restore.add_argument("--chain-end", type=int, default=0,
                         help="helper chain terminal offset (default: 0)")
    restore.add_argument("--timeout", type=int, default=60,
                         help="checkpoint-family helper wait budget in seconds (default: 60)")
    restore.add_argument("--interval", type=float, default=2.5,
                         help="checkpoint-family helper polling interval in seconds (default: 2.5)")
    restore.add_argument("--post-restore-summary", action="store_true",
                         help="request the helper's compact post-restore summary while retaining the separate independent readback")
    restore.add_argument("--audio-capture", action="store_true",
                         help="add the existing R runner audio-capture option to the new helper card")
    restore.add_argument("--audio-after-restore", action="store_true",
                         help="capture only after this run's RNP restore-continue marker")
    restore.add_argument("--audio-duration", type=int, default=None,
                         help="existing R runner audio capture duration in seconds")
    restore.add_argument("--scene-runner-previous-sha256", default="",
                         help="exact current recipe pin that the caller authorizes replacing")
    restore.add_argument("--scene-runner-sha256", default="",
                         help="explicit new SHA-256 for the existing thread148-scene-runner pin")
    restore.add_argument("--overlay", default="",
                         help="formal helper candidate overlay root (read-only; must contain game/)")
    restore.add_argument("--base-card", default="", help="formal helper published base ready card (read-only)")
    restore.add_argument("--base-recipe", default="", help="formal helper published base recipe (read-only)")
    restore.add_argument("--base-wrapper", default="", help="formal helper published base startup wrapper (read-only)")
    restore.add_argument("--connector", choices=("", "attempt", "task"), default="",
                         help="attempt = same-source new output from a terminal card; task = validate/run the fresh source card directly; empty=task for helper-generated, else attempt")
    restore.add_argument("--output", default="",
                         help="new exclusive output for attempt mode; task mode may omit or must match the source card output")
    restore.add_argument("--control-dir", default="",
                         help="task mode control dir (default source output.control)")
    restore.add_argument("--attempt-id", default="", help="new 193 same-source attempt id (attempt mode)")
    restore.add_argument("--label", default="", help="new --label/--run value (attempt mode)")
    restore.add_argument("--grant-ref", default="", help="node authorization reference; required with --execute")
    restore.add_argument("--execute", action="store_true", help="invoke 193 once with --execute and the grant")
    restore.add_argument("--plan-only", action="store_true",
                         help="no writes; helper mode prints the helper command only, otherwise prints the 193 plan")
    restore.set_defaults(func=cmd_restore)

    start = sub.add_parser("start", parents=[common], help="plan a legal start; never starts a scene unless fixed 193 ready --execute")
    start.add_argument("--work", required=True, choices=WORK_ORDER)
    start.add_argument("--scene", required=True)
    start.add_argument("--include-shared", action="store_true")
    start.add_argument("--candidate")
    start.add_argument("--output")
    start.add_argument("--ready-request")
    start.add_argument("--grant-ref", default="")
    start.add_argument("--execute", action="store_true")
    start.add_argument("--require-legal", action="store_true")
    start.set_defaults(func=cmd_start)

    sc = sub.add_parser("selfcheck", parents=[common], help="offline contract/catalog/state selfcheck")
    sc.add_argument("--state-dir", default="")
    sc.set_defaults(func=cmd_selfcheck)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except PlayerError as exc:
        payload = {"schema": SCHEMA, "ok": False, "error": exc.code, "detail": exc.detail,
                   "game_started": False}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return exc.exit_code
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
