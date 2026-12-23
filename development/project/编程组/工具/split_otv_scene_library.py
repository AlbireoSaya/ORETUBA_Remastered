#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the D59 production index for the frozen OTV all-463 scene library.

The 463 scene task files stay frozen under the H37 D root and are exposed
through one directory junction.  Only the generated index is written here.
The frozen all463 index has M09_01 still marked resource_semantic_dependency;
the H37 runtime index (the source used for the 27/436 production count) has
M09_01 re-enabled after the 09 Movie consumer was accepted.  This script
therefore derives the production index from runtime_scene_index.json, keeps
all 463 entries and records the 436 blocked reasons explicitly.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import subprocess
from pathlib import Path

WS = Path(r"E:\ZCode Workspace\Galgame")
G = WS / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组"
D37 = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261101-node5-otv-all-supported-scene-library")
D59 = Path(r"D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59")
SRC = D37 / "scene-library" / "all463"
DEFAULT_INDEX = G / "原作忠实层" / "OTV" / "runtime_scene_index.json"
DEFAULT_OUT = D59 / "data" / "otv_scene_library"
FROZEN_INDEX_SHA = "6c35b14f8703f08c7e360511f83150d67cac786fb657d94880e206b077a97474"
FROZEN_INDEX_BYTES = 55125
SCENE_BYTES = 292896544


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_supported_task_types(builder_path: Path) -> set:
    """Read the current builder's handler set; do not fork a second list."""
    spec = importlib.util.spec_from_file_location("otv_scene_candidate_supported", str(builder_path))
    if spec is None or spec.loader is None:
        raise SystemExit("E_SUPPORTED_IMPORT")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return set(mod.SUPPORTED_TASK_TYPES)


def parse_start_scenes(adapter_path: Path) -> list:
    """Read the five source StartScene ids from the public entry-state adapter."""
    text = adapter_path.read_text(encoding="utf-8")
    m = re.search(r"var OTV_ES_STARTS = \[(.*?)\];", text, re.S)
    if not m:
        raise SystemExit("E_ENTRY_STARTS_BLOCK")
    scenes = re.findall(r'%\[\s*index:\s*\d+,\s*scene:\s*"([^"]+)"', m.group(1))
    if len(scenes) != 5 or len(set(scenes)) != 5:
        raise SystemExit("E_ENTRY_STARTS_ROWS:%d" % len(scenes))
    return scenes


def refresh_alternate_index(index: dict, readiness: dict, start_scenes: list,
                            supported: set) -> dict:
    """Refresh only component 1-4 rows and add the explicit alternate-entry gate.

    The base 27 loadable / 436 blocked decision is not rewritten.  Current
    readiness decides resource_status; current builder handlers decide
    unknown_task_types/unsupported.  entry_loadable is set only when the scene
    is on a source StartScene component chain, resource is requestable and no
    task type is unsupported.  P03_01D stays blocked (binding_unclosed).
    """
    ready = {s.get("scene_id"): s for s in readiness.get("scenes") or []}
    rows = index.get("scenes")
    if not isinstance(rows, list) or len(rows) != 463:
        raise SystemExit("E_RUNTIME_INDEX_ROWS")
    counts = index.setdefault("counts", {})
    before = (int(counts.get("loadable", -1)), int(counts.get("blocked", -1)))
    entry_count = 0
    by_component = {}
    notes = []
    for row in rows:
        comp = int(row.get("component", 0))
        if comp not in (1, 2, 3, 4):
            continue
        sid = str(row.get("id"))
        r = ready.get(sid)
        if not r:
            raise SystemExit("E_READINESS_SCENE:" + sid)
        res = str((r.get("resource") or {}).get("status") or "unknown")
        # The old index marker is not a current fact.  Keep a scene semantic
        # only when current readiness still carries the unresolved root cause;
        # otherwise the refreshed resource contract decides (P03_01D was the
        # stale case: MoviePlay/local binding is now requestable).
        cause_roots = [str(x) for x in (r.get("root_causes") or [])]
        if "RESOURCE_SEMANTIC_DEPENDENCY" in cause_roots:
            res = "semantic_dependency"
        cap = str((r.get("capability") or {}).get("status") or "unknown")
        bad = sorted({t for t in (row.get("task_types") or []) if t not in supported})
        reasons = []
        if res == "requestable":
            resource_status = "requestable"
        elif res == "missing_file":
            resource_status = "missing_file"
            reasons.append("resource_missing_file")
        elif res == "semantic_dependency":
            resource_status = "semantic_dependency"
            reasons.append("resource_semantic_dependency")
        elif res in ("binding_unclosed", "missing_binding"):
            resource_status = "partial"
            reasons.append("resource_partial")
        else:
            resource_status = "partial"
            reasons.append("resource_partial")
        reasons.extend("unknown_task_type=" + t for t in bad)
        if bad:
            reasons.append("unsupported=%d" % len(bad))
        # These are still static entry candidates, not observed runtime entries.
        reasons.append("entry_unproven")
        roots = [str(x) for x in (row.get("roots") or [])]
        on_start_chain = any(x in start_scenes for x in roots)
        legal = (res == "requestable" and cap in ("supported", "supported_pending_consumption")
                 and not bad and on_start_chain)
        row["resource_status"] = resource_status
        row["unknown_task_types"] = bad
        row["unsupported"] = len(bad)
        row["blocked_reasons"] = reasons
        row["entry_loadable"] = 1 if legal else 0
        row["entry_loadable_reason"] = (
            "" if legal else
            ("not_source_start_chain" if not on_start_chain else
             ("unknown_task_type" if bad else "resource_" + res)))
        if legal:
            entry_count += 1
            by_component[comp] = by_component.get(comp, 0) + 1
        else:
            notes.append({"scene": sid, "component": comp, "resource": res,
                          "capability": cap, "unknown_task_types": bad,
                          "entry_loadable_reason": row["entry_loadable_reason"]})
    if before != (27, 436):
        raise SystemExit("E_BASE_COUNTS_CHANGED:%s" % (before,))
    counts["entry_loadable"] = entry_count
    index["entry_loadable_scope"] = (
        "component 1-4 source StartScene chains only; base 27 loadable / 436 blocked unchanged")
    index["entry_loadable_counts"] = {"entry_loadable": entry_count,
                                      "by_component": {str(k): v for k, v in sorted(by_component.items())},
                                      "not_loadable": notes}
    return {"entry_loadable": entry_count,
            "by_component": {str(k): v for k, v in sorted(by_component.items())},
            "not_loadable": notes,
            "base_counts": {"loadable": before[0], "blocked": before[1]}}


def load_builder_on_demand(builder_path: Path):
    """Read the existing builder's on-demand rule; do not fork a second one."""
    spec = importlib.util.spec_from_file_location("otv_scene_candidate_on_demand", str(builder_path))
    if spec is None or spec.loader is None:
        raise SystemExit("E_ON_DEMAND_IMPORT")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.derive_on_demand


def refresh_entry_consumer(index: dict, readiness: dict, supported: set,
                           resource_index: dict, scope: list, derive_on_demand) -> dict:
    """Close stale component-5 task-type/semantic blockers with current evidence.

    This does not change the base 27 loadable / 436 blocked decision.  It only
    removes the old unknown_task_type/unsupported/semantic labels when the
    current RFP readiness is requestable/supported, the scene has no InOut
    Type 8 binding, and the resource entry is not a file sentinel or missing.
    The existing builder on-demand rule is then re-run to keep the declared
    counts consistent with the refreshed index.
    """
    ready = {s.get("scene_id"): s for s in readiness.get("scenes") or []}
    res_scenes = {s.get("id"): s for s in resource_index.get("scenes") or []}
    rows = index.get("scenes")
    if not isinstance(rows, list) or len(rows) != 463:
        raise SystemExit("E_RUNTIME_INDEX_ROWS")
    by_id = {str(r.get("id")): r for r in rows}
    report = {"schema": "otv-entry-consumer-refresh/1", "scope": list(scope),
              "scenes": [], "skipped": []}
    for sid in scope:
        row = by_id.get(sid)
        if row is None:
            raise SystemExit("E_ENTRY_SCOPE_SCENE:" + sid)
        r = ready.get(sid) or {}
        roots = [str(x) for x in (r.get("root_causes") or [])]
        cap = str((r.get("capability") or {}).get("status") or "")
        resource = str((r.get("resource") or {}).get("status") or "")
        rs = res_scenes.get(sid) or {}
        bad = sorted(t for t in (row.get("task_types") or []) if t not in supported)
        reasons = []
        if bool(row.get("loadable")):
            reasons.append("already_loadable")
        if int(row.get("component", -1)) != 5:
            reasons.append("not_component5")
        if bool(row.get("inout_type8")):
            reasons.append("inout_type8_unknown")
        if bad:
            reasons.append("unsupported_task_type=" + ",".join(bad))
        if cap not in ("supported", "supported_pending_consumption"):
            reasons.append("capability=" + cap)
        if resource != "requestable":
            reasons.append("resource=" + resource)
        if "RESOURCE_SEMANTIC_DEPENDENCY" in roots:
            reasons.append("semantic_dependency")
        if "RESOURCE_MISSING_FILE" in roots:
            reasons.append("missing_file")
        if rs.get("resource_state") not in ("files_ready_local", "files_ready_on_demand"):
            reasons.append("resource_state=" + str(rs.get("resource_state")))
        before = {k: row.get(k) for k in
                  ("unknown_task_types", "unsupported", "resource_status",
                   "blocked_reasons", "inout_type8", "loadable", "entry_loadable")}
        if reasons:
            # The old unknown_task_type/unsupported labels are not a current
            # fact even for a scene that stays pending for Type8/missing.  Write
            # the current truth but keep the real blocker; do not admit it.
            row["unknown_task_types"] = bad
            row["unsupported"] = len(bad)
            kept = []
            for reason in (row.get("blocked_reasons") or []):
                text = str(reason)
                if text.startswith("unknown_task_type=") or text.startswith("unsupported="):
                    continue
                if text.startswith("missing="):
                    continue
                kept.append(text)
            if "RESOURCE_SEMANTIC_DEPENDENCY" in roots                     and "resource_semantic_dependency" not in kept:
                kept.append("resource_semantic_dependency")
            if "RESOURCE_MISSING_FILE" in roots                     and "resource_missing_file" not in kept:
                kept.append("resource_missing_file")
            if bad:
                kept.append("unknown_task_type=" + ",".join(bad))
                kept.append("unsupported=%d" % len(bad))
            if "entry_unproven" not in kept:
                kept.append("entry_unproven")
            row["blocked_reasons"] = kept
            report["skipped"].append({
                "scene": sid, "reasons": reasons,
                "task_type_truth": {"unknown_task_types": bad,
                                    "unsupported": len(bad)},
                "before": before,
                "after": {k: row.get(k) for k in
                          ("unknown_task_types", "unsupported", "blocked_reasons",
                           "consumer_state")},
            })
            continue
        row["unknown_task_types"] = []
        row["unsupported"] = 0
        row["resource_status"] = "requestable"
        row["blocked_reasons"] = ["entry_unproven"]
        row["consumer_state"] = "on_demand_ready"
        row["consumer_evidence"] = {
            "rule": "rfp_requestable + all_task_types_in_current_builder_handlers + "
                    "component5 + no_inout_type8 + no_semantic_or_missing_root_cause",
            "before_blocked_reasons": before["blocked_reasons"],
            "before_resource_status": before["resource_status"],
        }
        report["scenes"].append({"scene": sid, "before": before,
                                 "after": {k: row.get(k) for k in
                                           ("unknown_task_types", "unsupported",
                                            "resource_status", "blocked_reasons",
                                            "inout_type8", "loadable", "entry_loadable",
                                            "consumer_state")}})
    eligible, edges, blocked = derive_on_demand(index, resource_index)
    counts = index.setdefault("counts", {})
    counts["on_demand_eligible"] = len(eligible)
    counts["on_demand_edges"] = len(edges)
    counts["on_demand_excluded"] = len(blocked)
    report["derived"] = {"eligible": len(eligible), "edges": len(edges),
                         "excluded": len(blocked)}
    index["entry_consumer_refresh"] = report
    return report


def is_junction(path: Path) -> bool:
    try:
        return bool(getattr(path, "is_junction", lambda: False)())
    except OSError:
        return False


def link_junction(link: Path, target: Path) -> None:
    if link.exists():
        if is_junction(link):
            if Path(os.path.realpath(link)) == Path(os.path.realpath(target)):
                return
            raise SystemExit("E_JUNCTION_TARGET:" + str(link))
        raise SystemExit("E_JUNCTION_EXISTS:" + str(link))
    link.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit("E_JUNCTION_FAILED:" + (p.stderr or p.stdout))


def validate_sources(src: Path, index_path: Path) -> dict:
    short_index = src / "index.tjs"
    scenes = src / "scenes"
    if not short_index.is_file() or not scenes.is_dir():
        raise SystemExit("E_SOURCE_LAYOUT:" + str(src))
    if short_index.stat().st_size != FROZEN_INDEX_BYTES:
        raise SystemExit("E_FROZEN_INDEX_BYTES")
    if sha_file(short_index) != FROZEN_INDEX_SHA:
        raise SystemExit("E_FROZEN_INDEX_SHA")
    files = sorted(scenes.glob("*.tjs"))
    total = sum(p.stat().st_size for p in files)
    if len(files) != 463 or total != SCENE_BYTES:
        raise SystemExit("E_SCENE_COUNT_BYTES:%d:%d" % (len(files), total))
    idx = json.loads(index_path.read_text(encoding="utf-8"))
    rows = idx.get("scenes")
    if not isinstance(rows, list) or len(rows) != 463:
        raise SystemExit("E_RUNTIME_INDEX_ROWS")
    counts = idx.get("counts", {})
    for key, value in (("nodes", 463), ("edges", 514), ("components", 6),
                       ("scene_files", 463), ("loadable", 27), ("blocked", 436)):
        if int(counts.get(key, -1)) != value:
            raise SystemExit("E_INDEX_COUNT:%s" % key)
    by_id = {}
    for row in rows:
        sid = row.get("id")
        p = scenes / (sid + ".tjs")
        if not p.is_file():
            raise SystemExit("E_SCENE_MISSING:" + str(sid))
        if int(p.stat().st_size) != int(row.get("bytes", p.stat().st_size)):
            # runtime index has no bytes field; don't reject in that case
            pass
        if sha_file(p) != row.get("scene_sha256"):
            raise SystemExit("E_SCENE_SHA:" + str(sid))
        by_id[sid] = row
    if len(by_id) != 463:
        raise SystemExit("E_SCENE_IDS")
    return {"index": idx, "rows": rows, "scenes": files, "bytes": total}


def build_index(rows: list) -> str:
    out = ["// production index generated from runtime_scene_index.json",
           "// scene files stay in the frozen H37 D root via the scenes junction",
           "OTV_LIB_INDEX = %[ schema: \"otv-scene-library/1\", scenes: ["]
    loadable = 0
    blocked = 0
    for row in rows:
        sid = str(row["id"])
        if not all(c.isalnum() or c in "_-" for c in sid):
            raise SystemExit("E_SCENE_ID:" + sid)
        comp = int(row.get("component", 0))
        ok = bool(row.get("loadable"))
        source_sha = str(row.get("source_sha256") or row.get("scene_sha256", ""))
        if len(source_sha) != 64:
            raise SystemExit("E_SCENE_SOURCE_SHA:" + sid)
        source_ref = str(row.get("source_ref") or
                         ("otv-source://%s#sha256=%s" % (sid, source_sha)))
        if ok:
            loadable += 1
            reason = ""
        else:
            blocked += 1
            reasons = row.get("blocked_reasons") or []
            reason = str(reasons[0]) if reasons else "entry_unproven"
        out.append("  %%[ id: %s, path: %s, component: %d, loadable: %d, reason: %s, "
                   "entry_loadable: %d, entry_loadable_reason: %s, "
                   "source_ref: %s, source_sha256: %s, source_task_count: %d, "
                   "source_run_count: %d, source_exec_count: %d ],"
                   % (tjs_str(sid), tjs_str("scene_library/scenes/%s.tjs" % sid),
                      comp, 1 if ok else 0, tjs_str(reason),
                      1 if bool(row.get("entry_loadable")) else 0,
                      tjs_str(row.get("entry_loadable_reason", "")),
                      tjs_str(source_ref), tjs_str(source_sha),
                      int(row.get("source_task_count", row.get("tasks", 0))),
                      int(row.get("source_run_count", row.get("run", 0))),
                      int(row.get("source_exec_count", row.get("exec", 0)))))
    if loadable != 27 or blocked != 436:
        raise SystemExit("E_INDEX_LOADABLE:%d:%d" % (loadable, blocked))
    out.append("] ];")
    out.append("")
    return "\n".join(out)


def tjs_str(value) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def build_supplement(index: dict, overlay_root: Path) -> str:
    """Build the explicit production-overlay supplement, not a new base index."""
    ov = index.get("production_overlay")
    if not isinstance(ov, dict):
        raise SystemExit("E_OVERLAY_MISSING")
    if ov.get("schema") != "otv-production-overlay/1":
        raise SystemExit("E_OVERLAY_SCHEMA")
    overlay_loadable = int(ov.get("overlay_loadable", -1))
    effective_loadable = int(ov.get("effective_loadable", -1))
    if overlay_loadable <= 0 or effective_loadable != 27 + overlay_loadable:
        raise SystemExit("E_OVERLAY_COUNTS")
    base = ov.get("base_counts") or {}
    if int(base.get("scenes", -1)) != 463 or int(base.get("loadable", -1)) != 27 \
            or int(base.get("blocked", -1)) != 436:
        raise SystemExit("E_OVERLAY_BASE_COUNTS")
    rows = ov.get("scenes")
    if not isinstance(rows, list) or len(rows) != overlay_loadable:
        raise SystemExit("E_OVERLAY_ROWS")
    by_id = {r.get("id"): r for r in index.get("scenes") or []}
    seen = set()
    out = ["// production overlay supplement generated from runtime_scene_index.json",
           "// base 463/27 index is not rewritten; only these explicit scenes are overridden",
           "OTV_LIB_SUPPLEMENT = %[",
           "  schema: \"otv-scene-library-supplement/1\",",
           "  base_counts: %[ scenes: 463, loadable: 27, blocked: 436 ],",
           "  resource_root: %s," % tjs_str(ov.get("resource_root", "otv_scene_overlay")),
           "  scenes: ["]
    parts = []
    for row in rows:
        sid = str(row.get("id"))
        if sid in seen:
            raise SystemExit("E_OVERLAY_DUP:" + sid)
        seen.add(sid)
        b = by_id.get(sid)
        if b is None:
            raise SystemExit("E_OVERLAY_UNKNOWN:" + sid)
        if bool(b.get("loadable")):
            raise SystemExit("E_OVERLAY_BASE_LOADABLE:" + sid)
        p = overlay_root / str(row.get("path"))
        if not p.is_file():
            raise SystemExit("E_OVERLAY_FILE:" + str(p))
        if p.stat().st_size != int(row.get("prepared_bytes", -1)):
            raise SystemExit("E_OVERLAY_BYTES:" + sid)
        if sha_file(p) != row.get("prepared_sha256"):
            raise SystemExit("E_OVERLAY_SHA:" + sid)
        if not row.get("source_scene_sha256"):
            raise SystemExit("E_OVERLAY_SOURCE_SHA:" + sid)
        artifact_sha = str(row.get("source_scene_sha256", ""))
        if artifact_sha != str(b.get("scene_sha256", "")):
            raise SystemExit("E_OVERLAY_SOURCE_MISMATCH:" + sid)
        source_sha = str(b.get("source_sha256") or artifact_sha)
        source_ref = str(b.get("source_ref") or
                         ("otv-source://%s#sha256=%s" % (sid, source_sha)))
        # No trailing comma inside the TJS array literal: TJS would append a
        # void element and the loop would dereference it.
        parts.append(
            "    %%[ id: %s, path: %s, component: %d, loadable: 1, reason: \"\", "
            "source_ref: %s, source_sha256: %s, prepared_bytes: %d, "
            "prepared_sha256: %s, source_scene_sha256: %s, "
            "source_task_count: %d, source_run_count: %d, source_exec_count: %d, "
            "entry_state: %s, resource_state: %s ]"
            % (tjs_str(sid), tjs_str(row.get("path")), int(row.get("component", 0)),
               tjs_str(source_ref), tjs_str(source_sha), int(row.get("prepared_bytes")),
               tjs_str(row.get("prepared_sha256")),
               tjs_str(artifact_sha),
               int(b.get("source_task_count", b.get("tasks", 0))),
               int(b.get("source_run_count", b.get("run", 0))),
               int(b.get("source_exec_count", b.get("exec", 0))),
               tjs_str(row.get("entry_state", "")),
               tjs_str(row.get("resource_state", ""))))
    out.append(",\n".join(parts))
    out.append("  ]")
    out.append("];")
    out.append("")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=str(SRC))
    ap.add_argument("--index", default=str(DEFAULT_INDEX))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--report", default="")
    ap.add_argument("--overlay-root", default="")
    ap.add_argument("--supplement-out", default="")
    ap.add_argument("--supplement-only", action="store_true")
    ap.add_argument("--refresh-alternate", action="store_true",
                    help="refresh component 1-4 resource/entry fields from current readiness and "
                         "add the explicit source StartScene entry gate")
    ap.add_argument("--refresh-entry-consumer", action="store_true",
                    help="refresh the explicit component-5 entry-consumer scope from current RFP "
                         "readiness and the existing builder on-demand rule; base 27/436 unchanged")
    ap.add_argument("--entry-scope", default="",
                    help="comma-separated scene ids for --refresh-entry-consumer")
    ap.add_argument("--resource-index", default="",
                    help="resource_binding_index.json for the on-demand count refresh")
    ap.add_argument("--readiness", default="")
    ap.add_argument("--adapter", default="")
    ap.add_argument("--builder", default="")
    ap.add_argument("--index-out", default="")
    args = ap.parse_args()
    src = Path(args.source).resolve()
    index_path = Path(args.index).resolve()
    out = Path(args.out).resolve()
    refresh_result = None
    if args.refresh_alternate:
        if not args.readiness or not args.adapter or not args.builder:
            raise SystemExit("E_REFRESH_INPUTS")
        readiness = json.loads(Path(args.readiness).read_text(encoding="utf-8"))
        start_scenes = parse_start_scenes(Path(args.adapter).resolve())
        supported = load_supported_task_types(Path(args.builder).resolve())
        index = json.loads(index_path.read_text(encoding="utf-8"))
        refresh_result = refresh_alternate_index(index, readiness, start_scenes, supported)
        target = Path(args.index_out).resolve() if args.index_out else index_path
        target.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8", newline="\n")
        index_path = target
        refresh_result["index"] = str(target)
        refresh_result["index_sha256"] = sha_file(target)
        refresh_result["start_scenes"] = start_scenes
    entry_refresh = None
    if args.refresh_entry_consumer:
        if not args.entry_scope or not args.resource_index or not args.readiness:
            raise SystemExit("E_ENTRY_REFRESH_INPUTS")
        if not args.builder:
            raise SystemExit("E_ENTRY_REFRESH_BUILDER")
        scope = [x.strip() for x in args.entry_scope.split(",") if x.strip()]
        if not scope or len(scope) != len(set(scope)):
            raise SystemExit("E_ENTRY_REFRESH_SCOPE")
        resource_index = json.loads(Path(args.resource_index).resolve().read_text(encoding="utf-8"))
        readiness = json.loads(Path(args.readiness).resolve().read_text(encoding="utf-8"))
        supported = load_supported_task_types(Path(args.builder).resolve())
        derive = load_builder_on_demand(Path(args.builder).resolve())
        index = json.loads(index_path.read_text(encoding="utf-8"))
        entry_refresh = refresh_entry_consumer(index, readiness, supported,
                                               resource_index, scope, derive)
        target = Path(args.index_out).resolve() if args.index_out else index_path
        target.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8", newline="\n")
        index_path = target
        entry_refresh["index"] = str(target)
        entry_refresh["index_sha256"] = sha_file(target)
    if str(out).lower().startswith(str(WS).lower()):
        raise SystemExit("E_OUT_IN_GIT_WORKSPACE")
    if args.supplement_out:
        sp = Path(args.supplement_out).resolve()
        if str(sp).lower().startswith(str(WS).lower()):
            raise SystemExit("E_SUPPLEMENT_IN_GIT_WORKSPACE")
        if not args.overlay_root:
            raise SystemExit("E_OVERLAY_ROOT_REQUIRED")
        overlay_root = Path(args.overlay_root).resolve()
    else:
        sp = None
        overlay_root = None
    data = validate_sources(src, index_path)
    supplement_text = ""
    if sp is not None:
        supplement_text = build_supplement(data["index"], overlay_root)
        if args.check:
            if not sp.is_file() or sp.read_text(encoding="utf-8") != supplement_text:
                raise SystemExit("E_SUPPLEMENT_MISMATCH")
        else:
            sp.parent.mkdir(parents=True, exist_ok=True)
            sp.write_text(supplement_text, encoding="utf-8", newline="\n")
    if args.supplement_only:
        if sp is None:
            raise SystemExit("E_SUPPLEMENT_OUT_REQUIRED")
        result = {
            "schema": "otv-scene-library-production-data/59",
            "action": "supplement_checked" if args.check else "supplement_written",
            "base_index": str(index_path),
            "base_scenes": 463,
            "base_loadable": 27,
            "base_blocked": 436,
            "overlay_root": str(overlay_root),
            "supplement": str(sp),
            "supplement_bytes": sp.stat().st_size if sp.is_file() else 0,
            "supplement_sha256": sha_file(sp) if sp.is_file() else "",
            "overlay_loadable": int(
                (data["index"].get("production_overlay") or {}).get(
                    "overlay_loadable", 0)),
        }
        if args.report:
            rp = Path(args.report)
            rp.parent.mkdir(parents=True, exist_ok=True)
            rp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8", newline="\n")
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0
    text = build_index(data["rows"])
    if args.check:
        p = out / "index.tjs"
        if not p.is_file() or p.read_text(encoding="utf-8") != text:
            raise SystemExit("E_INDEX_MISMATCH")
        action = "checked"
    else:
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.tjs").write_text(text, encoding="utf-8", newline="\n")
        link_junction(out / "scenes", src / "scenes")
        action = "index_written_scenes_linked"
    result = {
        "schema": "otv-scene-library-production-data/59",
        "action": action,
        "source": str(src),
        "out": str(out),
        "scenes": 463,
        "scene_bytes": data["bytes"],
        "scenes_junction": str(out / "scenes"),
        "scenes_junction_target": str(src / "scenes"),
        "loadable": 27,
        "blocked": 436,
        "entry_loadable": sum(1 for r in data["rows"] if bool(r.get("entry_loadable"))),
        "edges": 514,
        "components": 6,
        "m09_01_loadable": 1,
        "refresh": refresh_result,
        "entry_consumer_refresh": entry_refresh,
        "index_bytes": (out / "index.tjs").stat().st_size
        if (out / "index.tjs").is_file() else 0,
        "index_sha256": sha_file(out / "index.tjs")
        if (out / "index.tjs").is_file() else "",
        "frozen_short_index_sha256": FROZEN_INDEX_SHA,
        "correction": "M09_01 re-enabled from runtime_scene_index; frozen short index line kept as source fact; "
                      "component 1-4 entry_loadable is an additive source StartScene gate, base 27/436 unchanged",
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
