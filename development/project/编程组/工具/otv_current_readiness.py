#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline OTV 463-scene current-readiness refresh.

Reuses the official 463 package/projection for enumeration, the current
runtime scene index for source task metadata, the current frontend/builder
handler set, and a fixed read-only runtime-history file.  It does not read a
live 140 aggregate output, parse original TaskDSL text, build or run a game,
and emits only IDs, types, resource keys/counts, statuses and hashes.
"""
from __future__ import annotations

import argparse
import ast
import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path

WS = Path(r"E:\ZCode Workspace\Galgame")
G = WS / r"工程\我们没有翅膀——格雷塔迦露德与柳木原\编程组"
D_PKG = Path(r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02\dispatch-20261103-thread120-entrywave\control-map\package")
D_PROJ = Path(r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02\dispatch-20261103-thread120-entrywave\control-map\projection")
H122 = Path(r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02\dispatch-20261103-thread122-control-edges5")
RES_INDEX = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261101-node5-otv-resource-demand-production\index\resource_binding_index.json")
HISTORY = G / r"工具\otv_readiness_runtime_history.json"


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def date_of(path: Path) -> str:
    return dt.datetime.fromtimestamp(path.stat().st_mtime).astimezone().date().isoformat()


def known_non_file_group_counts(text: str) -> tuple[int, int]:
    """Return proven no-file groups and the empty-sentinel subset.

    The current runtime projection serializes each such group with an exact
    status/source-class pair.  This does not promote an unknown or deferred
    group; it only tells resource readiness that these entries require no
    file request.  The second count covers empty EyeCatch 0,-1 sentinels.
    """
    group_marker = 'status: "known_non_file",'
    empty_marker = (
        'status: "known_non_file", keys: [], '
        'source_classes: ["known_non_file"], can_request: false, entries: []'
    )
    return text.count(group_marker), text.count(empty_marker)


def type8_non_file_group_counts(text: str) -> tuple[int, int]:
    """Return Type8 groups that are semantic selectors, not file requests.

    InOut Type=8 has no standalone media file.  The current map deliberately
    keeps the native/renderer semantics unresolved, but that is a semantic
    dimension, not a missing resource entry.  Subtract only this exact group
    shape from the file-request counters and retain a semantic root cause.
    """
    group_marker = 'status: "unknown_type8_semantics_no_alias",'
    empty_marker = (
        'status: "unknown_type8_semantics_no_alias", keys: [], '
        'source_classes: ["unknown_type8_no_alias"], can_request: false, entries: []'
    )
    return text.count(group_marker), text.count(empty_marker)


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def parse_supported(builder: Path) -> set[str]:
    text = builder.read_text(encoding="utf-8")
    m = re.search(r"SUPPORTED_TASK_TYPES\s*=\s*(\{.*?\n\})", text, re.S)
    if not m:
        raise SystemExit("E_SUPPORTED_TASK_TYPES")
    return set(ast.literal_eval(m.group(1)))


def runtime_history(path: Path):
    doc = load(path)
    if doc.get("schema") != "otv-readiness-runtime-history/1":
        raise SystemExit("E_RUNTIME_HISTORY_SCHEMA")
    sources = doc.get("sources") or {}
    for key in ("historical_test_auto_muted", "current_natural_8",
                "current_cd_20261104", "current_p01_20261104",
                "current_p02_20261104", "current_p04_20261104"):
        item = sources.get(key) or {}
        if not item.get("path") or not item.get("sha256") or not item.get("date"):
            raise SystemExit("E_RUNTIME_HISTORY_SOURCE:" + key)
    coverage = {}
    historical, current, boundary, current_cd, p01, p02, p04 = [], [], [], [], [], [], []
    p01_done, p02_done, p04_done = [], [], []
    for item in doc.get("scenes") or []:
        sid = item.get("scene_id")
        cov = set(item.get("coverage") or [])
        entry_only = bool(item.get("entry_only"))
        if not sid or not cov:
            raise SystemExit("E_RUNTIME_HISTORY_SCENE")
        coverage.setdefault(sid, set()).update(cov)
        if "historical_test_auto_muted" in cov:
            historical.append(sid)
        if "current_natural_8" in cov:
            current.append(sid)
        if "h121_f2_natural_boundary_entry_only" in cov:
            boundary.append(sid)
        if "current_cd_20261104" in cov:
            current_cd.append(sid)
        if "current_p01_20261104" in cov:
            p01.append(sid)
            if not entry_only:
                p01_done.append(sid)
        if "current_p02_20261104" in cov:
            p02.append(sid)
            if not entry_only:
                p02_done.append(sid)
        if "current_p04_20261104" in cov:
            p04.append(sid)
            if not entry_only:
                p04_done.append(sid)
    if (len(historical) != 25 or len(current) != 8 or len(boundary) != 1
            or len(current_cd) != 2 or len(p01) != 4 or len(p02) != 5
            or len(p01_done) != 4 or len(p02_done) != 5
            or len(p04) < 1 or len(coverage) < 45
            or len(coverage) != len({row.get("scene_id") for row in (doc.get("scenes") or [])})):
        raise SystemExit("E_RUNTIME_HISTORY_COUNTS")
    return (coverage, historical, current, boundary, current_cd, p01, p02, p04,
            p01_done, p02_done, p04_done, doc)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--scene-index", type=Path,
                    default=G / r"原作忠实层\OTV\runtime_scene_index.json")
    ap.add_argument("--projection", type=Path, default=D_PROJ / "runtime-index.json")
    ap.add_argument("--package", type=Path, default=D_PKG)
    ap.add_argument("--frontend", type=Path,
                    default=G / r"原作忠实层\OTV\otv_task_scene_frontend.tjs")
    ap.add_argument("--builder", type=Path,
                    default=G / r"工具\build_otv_scene_candidate.py")
    ap.add_argument("--runtime-history", type=Path, default=HISTORY,
                    help="fixed read-only runtime-history JSON; no live 140 aggregate")
    ap.add_argument("--resource-index", type=Path, default=RES_INDEX,
                    help="pinned resource binding index; scene file_ready/gaps coverage")
    ap.add_argument("--runner", type=Path,
                    default=G / r"工具\run_otv_continuous_scene.py")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    scene_index = load(args.scene_index)
    projection = load(args.projection)
    resource_index = load(args.resource_index)
    index_scenes = {row["id"]: row for row in (resource_index.get("scenes") or [])}
    if len(index_scenes) != 463:
        raise SystemExit("E_RESOURCE_INDEX_SCENES")
    package_manifest = load(args.package / "package-manifest.json")
    counts = package_manifest.get("counts") or {}
    if counts.get("scenes") != 463:
        raise SystemExit("E_PACKAGE_MANIFEST_SCENES")
    meta = {s["id"]: s for s in (scene_index.get("scenes") or [])}
    proj_rows = projection.get("scenes") or []
    if len(meta) != 463 or len(proj_rows) != 463 or set(meta) != {s["id"] for s in proj_rows}:
        raise SystemExit("E_SCENE_DENOMINATOR")
    if (counts.get("control_edges") != 1599 or counts.get("unresolved_control_edges") != 0
            or counts.get("resource_binding_groups") != 44326):
        raise SystemExit("E_PACKAGE_MANIFEST_COUNTS")
    if projection.get("control_edge_count") != 1599 or projection.get("unresolved_control_edge_count") != 0:
        raise SystemExit("E_CONTROL_DENOMINATOR")
    if projection.get("resource_binding_count") != 44326:
        raise SystemExit("E_BINDING_DENOMINATOR")
    supported = parse_supported(args.builder)
    coverage, historical, current, boundary, current_cd, p01, p02, p04, \
        p01_done, p02_done, p04_done, history = \
        runtime_history(args.runtime_history)
    shard_root = args.package / "otv_control_resource_map" / "shards"

    root_map = {}
    out_scenes = []
    cap_counts = {"supported": 0, "supported_pending_consumption": 0, "partial": 0, "unknown": 0}
    res_counts = {"requestable": 0, "binding_unclosed": 0, "missing_binding": 0, "missing_file": 0}
    runtime_counts = {"observed": 0, "not_run": 0}
    entry_counts = {"proven": 0, "unproven": 0}
    structural_counts = {"present": 0, "partial": 0, "missing": 0}
    control_scenes = []
    tasks_total = 0

    def add_root(key, category, sid, owner, evidence):
        entry = root_map.setdefault(key, {
            "key": key, "category": category, "affected_scenes": [],
            "owner": owner, "evidence": evidence,
        })
        entry["affected_scenes"].append(sid)
        return key

    for row in sorted(proj_rows, key=lambda s: s["id"]):
        sid = row["id"]
        scene = meta[sid]
        shard = shard_root / (sid + ".tjs")
        text = shard.read_text(encoding="utf-8", errors="replace") if shard.is_file() else ""
        shard_ok = bool(row and shard.is_file() and sha(shard) == row.get("sha256"))
        source_ok = bool(scene.get("source_scene") or scene.get("source_bundle"))
        if shard_ok and row and source_ok:
            structural = "present"
        elif shard.is_file() or row:
            structural = "partial"
        else:
            structural = "missing"
        structural_counts[structural] += 1
        tasks_total += int(scene.get("tasks") or 0)

        task_types = list(scene.get("task_types") or [])
        unknown = sorted(t for t in task_types if t not in supported)
        observed = sid in coverage
        executed = (sid in historical or sid in current or sid in current_cd
                    or sid in p01_done or sid in p02_done or sid in p04_done)
        if unknown:
            cap = "partial"
            cap_reason = "unknown_current=" + ",".join(unknown)
        elif executed:
            cap = "supported"
            cap_reason = "all_task_types_in_current_handlers; runtime_executed"
        else:
            cap = "supported_pending_consumption"
            cap_reason = ("all_task_types_in_current_handlers; observed_entry_only"
                          if observed else
                          "all_task_types_in_current_handlers; no_observed_runtime")
        cap_counts[cap] += 1

        groups = int((row or {}).get("binding_count") or 0)
        refs = int(scene.get("refs") or 0)
        old_missing = int(scene.get("missing") or 0)
        semantic = int(scene.get("semantic") or 0)
        idx_row = index_scenes.get(sid) or {}
        index_ready = bool(idx_row.get("file_ready")) and not (idx_row.get("gaps") or [])
        legacy_semantic = bool(semantic or scene.get("resource_status") == "semantic_dependency")
        can_false = text.count("can_request: false")
        empty_entries = text.count("entries: []")
        empty_keys = text.count("keys: []")
        known_non_file, known_non_file_empty = known_non_file_group_counts(text)
        type8_non_file, type8_non_file_empty = type8_non_file_group_counts(text)
        if (known_non_file + type8_non_file > can_false
                or known_non_file_empty + type8_non_file_empty > empty_entries
                or known_non_file_empty + type8_non_file_empty > empty_keys):
            raise SystemExit("E_KNOWN_NON_FILE_PROJECTION_SHAPE:" + sid)
        can_false -= known_non_file + type8_non_file
        empty_entries -= known_non_file_empty + type8_non_file_empty
        empty_keys -= known_non_file_empty + type8_non_file_empty
        ambiguous = "ambiguous_keys" in text
        deferred = "deferred_alias" in text
        missing_mode = bool(re.search(r'mode:\s*"(?:missing|absent)"', text)) or \
            bool(re.search(r'status:\s*"[^"]*missing[^"]*"', text, re.I))
        if missing_mode:
            res = "missing_file"
        elif can_false or empty_entries or empty_keys or ambiguous or deferred:
            res = "binding_unclosed"
        elif groups == 0 and refs > 0 and not index_ready:
            res = "binding_unclosed"
        elif legacy_semantic and not index_ready:
            res = "binding_unclosed"
        elif old_missing:
            res = "missing_binding"
        else:
            res = "requestable"
        res_counts[res] += 1
        res_evidence = ("groups=%d;refs=%d;known_non_file=%d;type8_non_file=%d;"
                        "can_request_false=%d;empty_entries=%d;"
                        "empty_keys=%d;ambiguous=%d;deferred=%d;missing_mode=%d;"
                        "old_missing=%d;semantic=%d;legacy_semantic=%d;index_ready=%d") % (
            groups, refs, known_non_file, type8_non_file, can_false, empty_entries,
            empty_keys, int(ambiguous), int(deferred), int(missing_mode), old_missing,
            semantic, int(legacy_semantic), int(index_ready))
        if res == "binding_unclosed":
            add_root("RESOURCE_BINDING_UNCLOSED", "resource", sid, "120",
                     "formal package binding group has false request/empty/ambiguous/deferred/semantic")
        elif res == "missing_binding":
            add_root("RESOURCE_MISSING_BINDING", "resource", sid, "120",
                     "formal package has no closed binding group for scene refs")
        elif res == "missing_file":
            add_root("RESOURCE_MISSING_FILE", "resource", sid, "120",
                     "formal package availability reports missing/absent")
        if type8_non_file:
            add_root("RESOURCE_SEMANTIC_DEPENDENCY", "resource", sid, "120",
                     "InOut Type8 is a non-file transition selector; native/renderer semantics remain unknown")
        elif legacy_semantic and not index_ready:
            add_root("RESOURCE_SEMANTIC_DEPENDENCY", "resource", sid, "120",
                     "legacy scene semantic flag remains blocked by the resource index")

        if shard_ok and "target_resolved: false" in text:
            nfalse = text.count("target_resolved: false")
            if nfalse:
                control_scenes.append(sid)
                add_root("CONTROL_EDGE_UNRESOLVED", "control", sid, "122",
                         "formal shard target_resolved=false count=%d" % nfalse)

        if observed:
            rt = "observed"
            rt_evidence = "coverage=" + ",".join(sorted(coverage[sid]))
        else:
            rt = "not_run"
            rt_evidence = "no observed fixed runtime-history coverage"
        runtime_counts[rt] += 1
        entry = "proven" if observed else "unproven"
        entry_counts[entry] += 1

        scene_roots = []
        if unknown:
            for typ in unknown:
                scene_roots.append(add_root(
                    "CAPABILITY_UNIMPLEMENTED:" + typ, "capability", sid, "120",
                    "current SUPPORTED_TASK_TYPES lacks type; parser_known_only=%s" % typ))
        if res == "binding_unclosed":
            scene_roots.append("RESOURCE_BINDING_UNCLOSED")
        elif res == "missing_binding":
            scene_roots.append("RESOURCE_MISSING_BINDING")
        elif res == "missing_file":
            scene_roots.append("RESOURCE_MISSING_FILE")
        if type8_non_file or (legacy_semantic and not index_ready):
            scene_roots.append("RESOURCE_SEMANTIC_DEPENDENCY")
        if shard_ok and "target_resolved: false" in text:
            scene_roots.append("CONTROL_EDGE_UNRESOLVED")
        if (not observed and cap in ("supported", "supported_pending_consumption")
                and res == "requestable" and "CONTROL_EDGE_UNRESOLVED" not in scene_roots):
            scene_roots.append(add_root(
                "ENTRY_UNPROVEN", "entry", sid, "140",
                "capability/resource ready; no observed runtime entry"))
        scene_roots = sorted(set(scene_roots))
        if "CAPABILITY_UNIMPLEMENTED" in " ".join(scene_roots) or any(
                x.startswith("CAPABILITY_UNIMPLEMENTED:") for x in scene_roots):
            owner = "120"
        elif "CONTROL_EDGE_UNRESOLVED" in scene_roots:
            owner = "122"
        elif any(x.startswith("RESOURCE_") for x in scene_roots):
            owner = "120"
        elif "ENTRY_UNPROVEN" in scene_roots:
            owner = "140"
        else:
            owner = "120"

        out_scenes.append({
            "scene_id": sid,
            "structural": {"status": structural,
                           "evidence": "package_shard=%s;binding_groups=%d;source_scene=%s"
                                       % (shard_ok, groups, scene.get("source_scene", ""))},
            "capability": {"status": cap, "evidence": cap_reason},
            "resource": {"status": res, "evidence": res_evidence},
            "runtime": {"status": rt, "coverage": sorted(coverage.get(sid, [])),
                        "evidence": rt_evidence},
            "root_causes": scene_roots,
            "owner": owner,
        })

    for item in root_map.values():
        item["affected_scenes"] = sorted(set(item["affected_scenes"]))
        item["affected_count"] = len(item["affected_scenes"])
    root_causes = sorted(root_map.values(), key=lambda x: x["key"])

    inputs = []
    for path, scope in (
        (args.scene_index, "current runtime scene index: source-derived task metadata; not scene enumeration"),
        (args.projection, "official 463 projection rows; scene-id enumeration"),
        (args.package / "otv_control_resource_map" / "index.tjs", "122 formal package TJS index"),
        (args.package / "package-manifest.json", "official 463 package manifest; enumeration/denominators"),
        (args.package / "package-evidence.json", "122 formal package evidence"),
        (H122 / "handoff.json", "122 formal handoff"),
        (H122 / "consumer-readiness.json", "122 consumer readiness"),
        (args.frontend, "current OTV frontend"),
        (args.builder, "current supported task handler set"),
        (args.runtime_history, "fixed read-only runtime history; 25 historical test-auto-muted + 8 current natural + 1 boundary entry + 2 C/D natural end + 4 P01 scenes (4 done incl. D natural End) + 5 P02 done + actual P04 terminal rows; no live 140 aggregate"),
        (args.resource_index, "pinned resource binding index; scene file_ready/gaps coverage and known-non-file refs"),
        (args.runner, "current continuous scene host tool"),
    ):
        inputs.append({"path": str(path), "sha256": sha(path), "date": date_of(path), "scope": scope})

    report = {
        "schema": "apeiria.scene-readiness.v1",
        "version": "OTV",
        "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "inputs": inputs,
        "denominators": {
            "scenes_total": len(out_scenes),
            "tasks_total": tasks_total,
            "control_edges": projection.get("control_edge_count"),
            "unresolved_control_edges": projection.get("unresolved_control_edge_count"),
            "resource_binding_groups": projection.get("resource_binding_count"),
            "structural": structural_counts,
            "capability": cap_counts,
            "resource": res_counts,
            "runtime": {
                "observed": runtime_counts["observed"],
                "not_run": runtime_counts["not_run"],
                "current_natural_8": len(current),
                "historical_test_auto_muted_25": len(historical),
                "h121_boundary_entry": len(boundary),
                "current_cd_20261104": len(current_cd),
                "current_p01_20261104": len(p01),
                "current_p02_20261104": len(p02),
                "current_p04_20261104": len(p04),
                "current_p01_done": len(p01_done),
                "current_p02_done": len(p02_done),
                "current_p04_done": len(p04_done),
                "observed_union": len(coverage),
            },
            "entry": entry_counts,
            "root_cause_groups": len(root_causes),
            "control_unresolved_scenes": len(control_scenes),
        },
        "scenes": out_scenes,
        "root_causes": root_causes,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8", newline="\n")
    print(json.dumps({"ok": True, "out": str(args.out), "scenes": len(out_scenes),
                      "denominators": report["denominators"],
                      "root_causes": [(x["key"], x["affected_count"]) for x in root_causes]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
