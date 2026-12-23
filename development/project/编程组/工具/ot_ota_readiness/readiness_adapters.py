#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Thin OT/OTA adapters for apeiria.scene-readiness.v1.

Only reads existing manifests, bulk source/resource maps, candidate catalogs
and the frozen H130/H131 evidence. It never writes source scripts or assets.
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(r"E:\ZCode Workspace\Galgame")
I = ROOT / "子代理工作区" / "ISSUE-20261011-02"
HELPER_DIR = Path(__file__).resolve().parent
G = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
RES_TOOLS = G / "资源组" / "工具"

sys.path.insert(0, str(RES_TOOLS))
sys.path.insert(0, str(HELPER_DIR))
import resource_lookahead as legacy  # noqa: E402

sha256_file = legacy.sha256_file
read_json = legacy.read_json
write_json = legacy.write_json
parse_assignments = legacy.parse_assignments

OT_SOURCE = ROOT / "临时" / "ISSUE-20261011-02" / "four-source-preservation-20261025-01" / "OT-roundtrip"
OTA_SOURCE = ROOT / "临时" / "ISSUE-20261011-02" / "four-source-preservation-20261025-01" / "OTA-roundtrip"
OT_PROFILE = (I / "r-local-return-and-conditional-20261019" / "real32-new-provider-20261025-01"
              / "85-v2-ot-source-profile-20261027" / "real-profile-root01")
OTA_PROFILE = (I / "r-local-return-and-conditional-20261019" / "real32-new-provider-20261025-01"
               / "86-v2-ota-source-profile-20261027" / "real-profile-root01")
OT_MAPS = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node6-ot-bulk\maps\ot-bulk-20261101-01")
OT_EVID = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node6-ot-bulk\evidence\ot-bulk-20261101-01")
OTA_MAPS = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node6-ota-bulk\maps\bulk-20261031-01")
OTA_EVID = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node6-ota-bulk\evidence\bulk-20261031-01")
D59_GAME = Path(r"D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59\candidate\ot\game")
D58_GAME = Path(r"D:\E盘暂存\codex借用\临时\ota-audio-completion-production-20261101-58\candidate\game")
H130 = I / "dispatch-20261101-thread130-ot-system-successor" / "successor-source-production-20261102"
H130_RECEIPT = H130 / "evidence" / "live-succ-08" / "runtime_receipt.json"
H130_SUMMARY = H130 / "evidence" / "live-succ-08" / "log_summary.json"
H131 = I / "dispatch-20261101-thread131-ota-real-return"
H131_RECEIPT = H131 / "runtime_receipt-24.json"
H131_SUMMARY = H131 / "log_summary-24.json"
OT_ARCHIVE = Path(r"D:\Gal\[Navel]我们没有翅膀")
OTA_ARCHIVE = Path(r"D:\Gal\[Navel]我们没有翅膀 ~ AfterStory ~(GPT-4o translate)")

VERSION_ORDER = ("OT", "OTA")


class InputRegistry:
    def __init__(self):
        self.rows = []
        self.by_key = {}
        self._by_path = {}

    def add(self, key, path, scope, hash_file=True):
        path = Path(path)
        if str(path) in self._by_path:
            rec = self._by_path[str(path)]
            self.by_key.setdefault(key, rec)
            return rec
        exists = path.is_file()
        size = path.stat().st_size if exists else None
        mtime = path.stat().st_mtime if exists else None
        rec = {
            "path": str(path),
            "sha256": sha256_file(path) if exists and hash_file else None,
            "bytes": size,
            "date": datetime.fromtimestamp(mtime).strftime("%Y-%m-%d") if mtime else None,
            "scope": scope,
            "exists": exists,
        }
        self.rows.append(rec)
        self._by_path[str(path)] = rec
        self.by_key[key] = rec
        return rec

    def evidence(self, key, locator=None):
        rec = self.by_key.get(key)
        if rec is None:
            return {"path": None, "sha256": None, "date": None, "scope": key, "locator": locator}
        out = {"path": rec["path"], "sha256": rec["sha256"], "date": rec["date"],
               "scope": rec["scope"]}
        if locator:
            out["locator"] = locator
        return out


def _stem(source_ref):
    return Path(str(source_ref).replace("\\", "/")).name.rsplit(".", 1)[0]


def _count_files(path):
    if not path.is_dir():
        return {"exists": False, "files": 0, "bytes": 0}
    files = 0
    total = 0
    for entry in os.scandir(path):
        if entry.is_file():
            files += 1
            total += entry.stat().st_size
    return {"exists": True, "files": files, "bytes": total}


def _catalog_summary(path, prefix):
    if not path.is_file():
        return {"path": str(path), "exists": False, "entries": 0, "files_existing": 0}
    entries = parse_assignments(path, prefix)
    existing = 0
    for rel in entries.values():
        if (path.parent / rel).is_file():
            existing += 1
    return {
        "path": str(path),
        "exists": True,
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size,
        "entries": len(entries),
        "files_existing": existing,
    }


def _archive_check(archive_path, entries, game):
    try:
        import lpk_media as media
        lp = media.load(str(archive_path), game=game)
        names = {name.lower() for name in media.names(lp)}
        return {entry: (entry.lower() in names) for entry in entries}
    except Exception as exc:  # read-only best effort; absence of check is explicit
        return {"_error": "%s: %s" % (type(exc).__name__, exc)}


def _status_counts(rows, dim):
    return dict(sorted(Counter(row[dim]["status"] for row in rows).items()))


def ot_adapter(inputs: InputRegistry, workers: int = 4):
    manifest = read_json(OT_PROFILE / "source_manifest.json")
    profile = read_json(OT_PROFILE / "version_profile.json")
    module_index = read_json(OT_MAPS / "module_index.json")
    support_gaps = read_json(OT_EVID / "support_gaps.json")
    resources = read_json(OT_MAPS / "resource_refs.json")
    inputs.add("ot_source_manifest", OT_PROFILE / "source_manifest.json",
               "OT source manifest / 413 files")
    inputs.add("ot_version_profile", OT_PROFILE / "version_profile.json",
               "OT version profile / parser+IR contract")
    inputs.add("ot_module_index", OT_MAPS / "module_index.json",
               "OT bulk module index / roles+decode counts")
    inputs.add("ot_source_map", OT_MAPS / "source_map.jsonl",
               "OT bulk source map / 1.05M instructions")
    inputs.add("ot_native_sites", OT_MAPS / "native_sites.jsonl",
               "OT bulk native call sites")
    inputs.add("ot_resources", OT_MAPS / "resource_refs.json",
               "OT bulk resource refs / static+voice")
    inputs.add("ot_support_gaps", OT_EVID / "support_gaps.json",
               "OT native handler support gaps")
    inputs.add("h130_receipt", H130_RECEIPT, "H130 live-succ-08 runtime receipt")
    inputs.add("h130_summary", H130_SUMMARY, "H130 live-succ-08 log summary")

    handler_status = {}
    for key, status in (("implemented_handlers", "implemented"),
                        ("approximate_handlers", "approximate"),
                        ("unknown_handlers", "unknown")):
        for handler in support_gaps.get(key) or []:
            for idx in handler.get("handler_indices") or []:
                handler_status[idx] = status

    native = defaultdict(Counter)
    with (OT_MAPS / "native_sites.jsonl").open("r", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            native[row["m"]][handler_status.get(row["idx"], "unclassified")] += 1

    per_res = defaultdict(Counter)
    missing = defaultdict(list)
    for key in ("static_refs", "voice_refs"):
        for ref in resources.get(key) or []:
            status = ref.get("status", "unknown")
            for module, count in (ref.get("modules") or {}).items():
                per_res[module][status] += count
                if status == "archive_missing":
                    missing[module].append({
                        "ref": ref.get("path") or ref.get("token"),
                        "status": status,
                        "reason": ref.get("reason"),
                    })

    source_by_module = {item["module"]: item.get("source_ref") or {}
                        for item in manifest.get("code_containers") or []}
    modules = module_index["modules"]
    scene_modules = sorted(name for name, row in modules.items() if row.get("role") == "scene")

    def make_row(module):
        row = modules[module]
        ref = source_by_module.get(module) or {}
        cap = native[module]
        res = per_res[module]
        if "archive_missing" in res:
            resource_status = "blocked"
        elif any(key in res for key in ("dynamic_pattern", "format_fragment", "non_archive")):
            resource_status = "partial"
        elif sum(res.values()) > 0:
            resource_status = "ready"
        else:
            resource_status = "unknown"
        if cap.get("unknown", 0):
            capability_status = "blocked"
        elif cap.get("approximate", 0):
            capability_status = "partial"
        else:
            capability_status = "ready"
        decode = row.get("decode_status") or {}
        decoded = int(decode.get("decoded", 0)) if isinstance(decode, dict) else 0
        instructions = int(row.get("instructions") or 0)
        structural_status = "ready" if instructions and decoded == instructions else (
            "partial" if decoded else "unknown")
        scene_id = module[:-4] if module.endswith(".sob") else module
        runtime = runtime_ot(scene_id, inputs)
        causes = []
        if cap.get("unknown", 0) or cap.get("approximate", 0):
            causes.append("native_support_gap")
        if int(row.get("unknown_operands") or 0) > 0:
            causes.append("static_operand_unknown")
        if res.get("archive_missing"):
            causes.append("resource_unmapped")
        if runtime["status"] == "not_run":
            causes.append("runtime_not_run")
        return {
            "version": "OT",
            "scene_id": scene_id,
            "structural": {
                "status": structural_status,
                "evidence": {
                    "source_ref": ref.get("path") or module,
                    "source_sha256": ref.get("sha256") or row.get("sha256"),
                    "bytes": ref.get("bytes"),
                    "format": row.get("format"),
                    "instructions": instructions,
                    "decode_status": decode,
                    "unknown_operands": int(row.get("unknown_operands") or 0),
                    "source": "OT source_manifest + bulk module_index",
                },
            },
            "capability": {
                "status": capability_status,
                "evidence": {
                    "native_sites": int(row.get("native_sites") or 0),
                    "implemented": cap.get("implemented", 0),
                    "approximate": cap.get("approximate", 0),
                    "unknown": cap.get("unknown", 0),
                    "unclassified": cap.get("unclassified", 0),
                    "unknown_operands": int(row.get("unknown_operands") or 0),
                    "h1_static": int(row.get("h1_static") or 0),
                    "h1_dynamic": int(row.get("h1_dynamic") or 0),
                    "static_dispatch_only": True,
                    "source": "OT support_gaps + native_sites + module_index",
                },
            },
            "resource": {
                "status": resource_status,
                "evidence": {
                    "refs": sum(res.values()),
                    "by_status": dict(sorted(res.items())),
                    "missing_refs": missing.get(module, [])[:8],
                    "character_prefix_scope": "version-level only; not expanded per scene",
                    "source": "OT resource_refs static+voice",
                },
            },
            "runtime": runtime,
            "root_causes": causes,
        }

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        scenes = list(pool.map(make_row, scene_modules))

    denominators = {
        "files": 413,
        "code_containers": 412,
        "declarations": 1,
        "scenes": len(scenes),
        "system_modules": 23,
        "library_modules": 1,
        "processed_scenes": len(scenes),
        "structural": _status_counts(scenes, "structural"),
        "capability": _status_counts(scenes, "capability"),
        "resource": _status_counts(scenes, "resource"),
        "runtime": _status_counts(scenes, "runtime"),
        "pending_resource_scenes": sum(1 for row in scenes if row["resource"]["status"] != "ready"),
        "pending_runtime_scenes": sum(1 for row in scenes if row["runtime"]["status"] in ("not_run", "failed", "blocked")),
        "unknown_scenes": sum(1 for row in scenes if any(row[d]["status"] == "unknown"
                                                         for d in ("structural", "capability", "resource"))),
        "note": "388 story scenes; 23 system + 1 library modules are not counted as scenes.",
    }
    unknown_operands = sum(int(row.get("unknown_operands") or 0) for row in modules.values())
    story_unknown_operands = sum(int(row.get("unknown_operands") or 0)
                                 for row in modules.values() if row.get("role") == "scene")
    scene_set = set(scene_modules)
    story_unknown_handlers = []
    for handler in support_gaps.get("unknown_handlers") or []:
        if any(module in scene_set for module in handler.get("modules") or []):
            story_unknown_handlers.append({
                "handler_va": handler.get("handler_va"),
                "handler_indices": handler.get("handler_indices"),
                "sites": handler.get("sites"),
            })
    story_unknown_sites = sum(row["capability"]["evidence"]["unknown"] for row in scenes)
    root_causes = [
        {
            "key": "native_support_gap",
            "owner": "Apeiria 130 / current OT runtime",
            "status": "open",
            "versions": ["OT"],
            "counts": {"OT": {
                "distinct_handler_vas": support_gaps.get("denominators", {}).get("unknown_handler_vas"),
                "unknown_sites": support_gaps.get("denominators", {}).get("unknown_sites"),
                "approximate_sites": support_gaps.get("denominators", {}).get("approximate_sites"),
                "story_unknown_sites": story_unknown_sites,
                "story_unknown_handlers": story_unknown_handlers,
                "affected_scenes": denominators["capability"].get("blocked", 0) + denominators["capability"].get("partial", 0),
                "scope": "24 story scenes have 2 unknown sites each (handler 491/501); the rest of the 2,127 unknown sites are system/library modules",
            }},
            "summary": "OT native handler table has 267 unknown VAs; 48 sites in 24 story scenes remain unknown (handler indices 491/501), and the remainder is concentrated in system/library modules.",
            "evidence": [inputs.evidence("ot_support_gaps")],
        },
        {
            "key": "static_operand_unknown",
            "owner": "Apeiria 130 / 139 IR",
            "status": "open",
            "versions": ["OT"],
            "counts": {"OT": {
                "unknown_operands": unknown_operands,
                "story_unknown_operands": story_unknown_operands,
                "affected_scenes": sum(1 for row in scenes if row["capability"]["evidence"]["unknown_operands"] > 0),
            }},
            "summary": "OT IR decodes all instructions but leaves push/operand classification unresolved; this is separate from native dispatch coverage.",
            "evidence": [inputs.evidence("ot_module_index"), inputs.evidence("ot_support_gaps")],
        },
        {
            "key": "resource_unmapped",
            "owner": "Apeiria 130 / OT resource map",
            "status": "open",
            "versions": ["OT"],
            "counts": {"OT": {
                "archive_missing_refs": sum(len(v) for v in missing.values()),
                "affected_scenes": sum(1 for row in scenes if row["resource"]["status"] == "blocked"),
            }},
            "summary": "One OT static SE path is absent from the archive map: SE\\SE23.OGG in s04_13b.",
            "evidence": [inputs.evidence("ot_resources")],
        },
        {
            "key": "runtime_not_run",
            "owner": "Apeiria 130 / 140",
            "status": "open",
            "versions": ["OT"],
            "counts": {"OT": {
                "not_run": denominators["runtime"].get("not_run", 0),
                "observed": sum(v for k, v in denominators["runtime"].items() if k != "not_run"),
                "total": len(scenes),
            }},
            "summary": "Only the three live-succ-08 scenes have scene-specific runtime evidence; 385 story scenes remain not run.",
            "evidence": [inputs.evidence("h130_receipt"), inputs.evidence("h130_summary")],
        },
    ]
    local_cache = {
        "candidate_root": str(D59_GAME),
        "catalogs": {
            "assets": _catalog_summary(D59_GAME / "ot_resource_assets.tjs", "OTK10AssetCatalog"),
            "bgm": _catalog_summary(D59_GAME / "ot_bgm_catalog.tjs", "OTK10BgmCatalog"),
            "se": _catalog_summary(D59_GAME / "ot_se_catalog.tjs", "OTK10SeCatalog"),
            "voice": _catalog_summary(D59_GAME / "ot_voice_catalog.tjs", "OTK10VoiceCatalog"),
        },
        "archive_missing_check": _archive_check(OT_ARCHIVE / "SE.LPK", ["se23.ogg"], "Ore-tachi ni Tsubasa wa Nai"),
        "note": "Local catalog entries are counted only; no asset payload is copied or decoded.",
    }
    for key, path, scope in (
            ("d59_assets", D59_GAME / "ot_resource_assets.tjs", "D59 OT asset catalog"),
            ("d59_bgm", D59_GAME / "ot_bgm_catalog.tjs", "D59 OT BGM catalog"),
            ("d59_se", D59_GAME / "ot_se_catalog.tjs", "D59 OT SE catalog"),
            ("d59_voice", D59_GAME / "ot_voice_catalog.tjs", "D59 OT voice catalog")):
        inputs.add(key, path, scope)
    inputs.add("ot_se_archive", OT_ARCHIVE / "SE.LPK", "OT original SE.LPK (index check only)", hash_file=False)
    return {
        "version": "OT",
        "scenes": scenes,
        "denominators": denominators,
        "root_causes": root_causes,
        "local_cache": local_cache,
        "notes": [
            "OT uses the existing SOB0 source_ir/bulk IR; no re-decode was run.",
            "System/library modules are counted in files but not emitted as scenes.",
        ],
    }


RUNTIME_OT = {
    "s01_01a": {
        "status": "ran_unverified",
        "evidence": {
            "run_id": "live-succ-08",
            "marker": "PACE_SCENE_BEGIN scene=1 module=s01_01a.sob",
            "note": "natural entry reached 52 lines in live-succ-08; no picture/audio acceptance",
        },
    },
    "s01_02a": {
        "status": "ran_unverified",
        "evidence": {
            "run_id": "live-succ-08",
            "marker": "TERMINAL step=436312 module=s01_02a.sob offset=52316 code=RET_SENTINEL_ZERO",
            "note": "natural return reached; 416 H462_DISPLAY / 196 VOICE_PLAY; no picture/audio acceptance",
        },
    },
    "s01_02b": {
        "status": "failed",
        "evidence": {
            "run_id": "live-succ-08",
            "marker": "OTK10_ASSET_UNMAPPED:1294954710 at func_lib.sob offset=119548",
            "note": "resource blocker in run08; post-snapshot catalog/dims were added, but no new run was performed",
        },
    },
}


def runtime_ot(scene_id, inputs):
    if scene_id in RUNTIME_OT:
        row = dict(RUNTIME_OT[scene_id])
        row["evidence"] = dict(row["evidence"])
        row["evidence"]["source"] = "H130 live-succ-08 receipt/log summary"
        row["evidence"]["receipt"] = inputs.evidence("h130_receipt")["path"]
        return row
    return {
        "status": "not_run",
        "evidence": {
            "reason": "no scene-specific runtime evidence in this module",
            "source": "readiness static scan",
        },
    }


def ota_adapter(inputs: InputRegistry, workers: int = 4):
    manifest = read_json(OTA_PROFILE / "source_manifest.json")
    profile = read_json(OTA_PROFILE / "version_profile.json")
    source_map = read_json(OTA_MAPS / "source_map.json")
    resources = read_json(OTA_MAPS / "resource_map.json")
    gaps = read_json(OTA_MAPS / "support_gaps.json")
    inputs.add("ota_source_manifest", OTA_PROFILE / "source_manifest.json",
               "OTA source manifest / 193 files")
    inputs.add("ota_version_profile", OTA_PROFILE / "version_profile.json",
               "OTA version profile / TOB0 producer contract")
    inputs.add("ota_source_map", OTA_MAPS / "source_map.json",
               "OTA bulk source map / 72,881 records")
    inputs.add("ota_resources", OTA_MAPS / "resource_map.json",
               "OTA bulk resource map / 19,092 occurrences")
    inputs.add("ota_support_gaps", OTA_MAPS / "support_gaps.json",
               "OTA opcode support gaps")
    inputs.add("ota_opcode_index", OTA_MAPS / "opcode_index.json",
               "OTA opcode index / 79 observed")
    inputs.add("h131_receipt", H131_RECEIPT, "H131 run24 runtime receipt")
    inputs.add("h131_summary", H131_SUMMARY, "H131 run24 structured log summary")
    inputs.add("ota_object_resource_data", D58_GAME / "ota_object_resource_data.tjs",
               "D58 OTA object resource table")
    inputs.add("ota_bundle_catalog", D58_GAME / "r_scene_bundle_catalog.tjs",
               "D58 OTA scene bundle catalog")

    files = [row for row in manifest.get("files") or [] if row.get("category") == "tob_source"]
    by_scene = {_stem(row.get("source_ref")): row for row in files}
    unmapped_opcodes = {int(row["opcode"]) for row in gaps.get("unmapped") or []}
    records = Counter()
    unmapped_records = Counter()
    observed_opcodes = defaultdict(set)
    for record in source_map.get("records") or []:
        scene = _stem(record.get("source_ref"))
        records[scene] += 1
        observed_opcodes[scene].add(int(record.get("opcode")))
        if int(record.get("opcode")) in unmapped_opcodes:
            unmapped_records[scene] += 1

    dynamic = {_stem(key): int(value) for key, value in
               (resources.get("dynamic", {}).get("sources") or {}).items()}
    per_res = defaultdict(Counter)
    missing = defaultdict(list)
    for ref in resources.get("refs") or []:
        status = ref.get("status", "unknown")
        for loc in ref.get("locations") or []:
            scene = _stem(loc.get("source_ref"))
            per_res[scene][status] += 1
            if status == "missing":
                missing[scene].append({
                    "ref": ref.get("ref_id") or ref.get("entry"),
                    "archive": ref.get("archive"),
                    "match_kind": ref.get("match_kind"),
                    "reason": ref.get("reason"),
                    "occurrences": ref.get("occurrences"),
                })

    def make_row(scene):
        source = by_scene[scene]
        counts = source.get("counts") or {}
        structural_ok = (source.get("parse_status") == "lossless_structural"
                         and bool(counts.get("structural_complete")))
        structural_status = "ready" if structural_ok else "blocked"
        if structural_status == "blocked" or records[scene] == 0:
            capability_status = "unknown"
        elif unmapped_records[scene]:
            capability_status = "blocked"
        elif dynamic.get(scene, 0):
            capability_status = "partial"
        else:
            capability_status = "ready"
        res = per_res[scene]
        if res.get("missing"):
            resource_status = "blocked"
        elif res.get("resolved_unsupported") or dynamic.get(scene, 0):
            resource_status = "partial"
        elif sum(res.values()) > 0:
            resource_status = "ready"
        else:
            resource_status = "unknown"
        causes = []
        if structural_status == "blocked":
            causes.append("ota_structural_invalid_tob")
        if unmapped_records[scene]:
            causes.append("native_support_gap")
        if dynamic.get(scene, 0):
            causes.append("static_operand_unknown")
        if res.get("missing"):
            causes.append("resource_unmapped")
        causes.append("runtime_not_run")
        return {
            "version": "OTA",
            "scene_id": scene,
            "structural": {
                "status": structural_status,
                "evidence": {
                    "source_ref": source.get("source_ref"),
                    "source_sha256": source.get("sha256"),
                    "bytes": source.get("size"),
                    "format": "TOB0",
                    "records": counts.get("record_count"),
                    "segments": counts.get("segments"),
                    "standalone_expressions": counts.get("standalone_expressions"),
                    "unknown_segments": counts.get("unknown_segments"),
                    "parse_status": source.get("parse_status"),
                    "first_structural_blocker": counts.get("first_structural_blocker"),
                    "source": "OTA source_manifest TOB0 partition",
                },
            },
            "capability": {
                "status": capability_status,
                "evidence": {
                    "records": records[scene],
                    "observed_opcodes": len(observed_opcodes[scene]),
                    "unmapped_records": unmapped_records[scene],
                    "dynamic_expression_sites": dynamic.get(scene, 0),
                    "static_dispatch_only": True,
                    "source": "OTA source_map + support_gaps + resource_map.dynamic",
                },
            },
            "resource": {
                "status": resource_status,
                "evidence": {
                    "refs": sum(res.values()),
                    "by_status": dict(sorted(res.items())),
                    "missing_refs": missing.get(scene, [])[:8],
                    "dynamic_expression_sites": dynamic.get(scene, 0),
                    "source": "OTA resource_map refs/locations",
                },
            },
            "runtime": {
                "status": "not_run",
                "evidence": {
                    "reason": "no scene-specific runtime evidence in this module",
                    "version_runtime": "H131 run24 system eyecatch resume blocked at OTA_NATIVE_ABI_UNBOUND:4302864; not a story-scene pass",
                    "source": "H131 run24 receipt/log summary",
                },
            },
            "root_causes": causes,
        }

    scenes = [make_row(scene) for scene in sorted(by_scene)]
    denominators = {
        "files": 193,
        "scenes": len(scenes),
        "system_sob": 15,
        "asset_files": 6,
        "processed_scenes": len(scenes),
        "structural": _status_counts(scenes, "structural"),
        "capability": _status_counts(scenes, "capability"),
        "resource": _status_counts(scenes, "resource"),
        "runtime": _status_counts(scenes, "runtime"),
        "pending_resource_scenes": sum(1 for row in scenes if row["resource"]["status"] != "ready"),
        "pending_runtime_scenes": sum(1 for row in scenes if row["runtime"]["status"] in ("not_run", "failed", "blocked")),
        "unknown_scenes": sum(1 for row in scenes if any(row[d]["status"] == "unknown"
                                                         for d in ("structural", "capability", "resource"))),
        "note": "172 TOB0 story scenes; 15 SOB system/shared scripts + 6 asset files are not counted as scenes.",
    }
    root_causes = [
        {
            "key": "native_support_gap",
            "owner": "Apeiria 131 / 137 OTA native",
            "status": "open",
            "versions": ["OTA"],
            "counts": {"OTA": {
                "unmapped_opcodes": len(unmapped_opcodes),
                "unmapped_records": sum(unmapped_records.values()),
                "affected_scenes": sum(1 for row in scenes if row["capability"]["status"] == "blocked"),
            }},
            "summary": "OTA has 26 observed opcodes without a current consumer; 362 records are unmapped across 100 story scenes.",
            "evidence": [inputs.evidence("ota_support_gaps"), inputs.evidence("ota_source_map")],
        },
        {
            "key": "static_operand_unknown",
            "owner": "Apeiria 131 / 139 OTA resource/IR",
            "status": "open",
            "versions": ["OTA"],
            "counts": {"OTA": {
                "dynamic_expression_sites": int(resources.get("totals", {}).get("dynamic_expression_sites") or 0),
                "unresolved_conditions": int(resources.get("totals", {}).get("unresolved_conditions") or 0),
                "affected_scenes": sum(1 for row in scenes if row["capability"]["evidence"]["dynamic_expression_sites"] > 0),
            }},
            "summary": "OTA keeps 363 dynamic expression sites and 24 unresolved conditions as unknown; target values are not inferred.",
            "evidence": [inputs.evidence("ota_resources"), inputs.evidence("ota_support_gaps")],
        },
        {
            "key": "resource_unmapped",
            "owner": "Apeiria 131 / 139 OTA resource map",
            "status": "open",
            "versions": ["OTA"],
            "counts": {"OTA": {
                "missing_refs": len(resources.get("missing") or []),
                "missing_occurrences": sum(per_res[scene].get("missing", 0) for scene in per_res),
                "affected_scenes": sum(1 for row in scenes if row["resource"]["status"] == "blocked"),
            }},
            "summary": "OTA resource map has 8 CHR sprite candidates missing from CHR.LPK (co255.elg and sc_04..sc_10); some may be control-string false positives.",
            "evidence": [inputs.evidence("ota_resources")],
        },
        {
            "key": "ota_structural_invalid_tob",
            "owner": "Apeiria 131",
            "status": "open",
            "versions": ["OTA"],
            "counts": {"OTA": {
                "files": 1,
                "affected_scenes": sum(1 for row in scenes if row["structural"]["status"] == "blocked"),
            }},
            "summary": "sr.tob has an invalid TOB0 header (R_TOB_HEADER_INVALID); it remains opaque and is not counted as a parsable story scene.",
            "evidence": [inputs.evidence("ota_source_manifest")],
        },
        {
            "key": "ota_native_abi_unbound",
            "owner": "Apeiria 137 / 131 OTA native input",
            "status": "open",
            "versions": ["OTA"],
            "counts": {"OTA": {
                "abi": "4302864/0x41A810",
                "run": 24,
                "stage": "system eyecatch resume",
                "actual_return_903": False,
                "parent_body_consumed": False,
            }},
            "summary": "H131 run24 reached OTA_NATIVE_ABI_UNBOUND:4302864 at system eyecatch resume; parent body remained linked but unconsumed and text calls stayed 0.",
            "evidence": [inputs.evidence("h131_receipt"), inputs.evidence("h131_summary")],
        },
        {
            "key": "runtime_not_run",
            "owner": "Apeiria 131 / 140",
            "status": "open",
            "versions": ["OTA"],
            "counts": {"OTA": {
                "not_run": denominators["runtime"].get("not_run", 0),
                "total": len(scenes),
            }},
            "summary": "No OTA story scene has a scene-specific runtime pass in the available evidence.",
            "evidence": [inputs.evidence("h131_receipt"), inputs.evidence("h131_summary")],
        },
    ]
    ota_entries = ["co255.elg"] + ["sc_%02d.elg" % i for i in range(4, 11)]
    archive_check = _archive_check(OTA_ARCHIVE / "CHR.LPK", ota_entries, "Ore-tachi ni Tsubasa wa Nai")
    local_cache = {
        "candidate_root": str(D58_GAME),
        "ota_assets": _count_files(D58_GAME / "ota_assets"),
        "story_assets": _count_files(D58_GAME / "story_assets"),
        "ota_object_resource_data": {
            "path": str(D58_GAME / "ota_object_resource_data.tjs"),
            "sha256": sha256_file(D58_GAME / "ota_object_resource_data.tjs"),
            "bytes": (D58_GAME / "ota_object_resource_data.tjs").stat().st_size,
            "source_entry_lines": (D58_GAME / "ota_object_resource_data.tjs").read_text(
                encoding="utf-8", errors="replace").count("path:"),
        },
        "bundle_catalog": _catalog_summary(D58_GAME / "r_scene_bundle_catalog.tjs", "RSceneBundleCatalog"),
        "archive_missing_check": archive_check,
        "note": "D58 object table + bundle catalog are counted; no OTA asset payload is copied or decoded.",
    }
    for key, path, scope in (
            ("d58_object_table", D58_GAME / "ota_object_resource_data.tjs", "D58 OTA object resource table"),
            ("d58_bundle_catalog", D58_GAME / "r_scene_bundle_catalog.tjs", "D58 OTA scene bundle catalog")):
        inputs.add(key, path, scope)
    inputs.add("ota_chr_archive", OTA_ARCHIVE / "CHR.LPK", "OTA original CHR.LPK (index check only)", hash_file=False)
    return {
        "version": "OTA",
        "scenes": scenes,
        "denominators": denominators,
        "root_causes": root_causes,
        "local_cache": local_cache,
        "notes": [
            "OTA uses the existing TOB0 source_manifest/exporter partition; OT SOB0 IR was not applied to OTA.",
            "sr.tob is explicitly opaque and excluded from parsable scene claims.",
        ],
    }
