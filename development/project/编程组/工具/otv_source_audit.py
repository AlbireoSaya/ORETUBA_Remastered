#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Structural-only OTV source audit; never prints or serializes story values."""
from __future__ import annotations

import argparse
import base64
import collections
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import otv_scene_frontend_base as BASE

SCHEMA = "otv-taskdsl-source-coverage/1"
CONTROL_FIELDS = {"NextScene", "NextTag", "JumpNextTag"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_source(path: Path, build_blocks):
    data = path.read_bytes()
    blocks = build_blocks(data)
    record_bytes = b"".join(base64.b64decode(row.get("raw_b64", ""))
                            for row in blocks["records"])
    if record_bytes != data:
        raise ValueError("E_SOURCE_ROW_BYTES:" + path.name)
    field_counts = collections.Counter()
    task_types = collections.Counter()
    duplicate_nodes = 0
    property_occurrences = 0
    control_fields = collections.Counter()
    for node in blocks["nodes"]:
        seen = set()
        duplicate = False
        task_type = ""
        for line in node.get("properties", []):
            row = blocks["records"][int(line) - 1]
            key = str(row.get("key", ""))
            field_counts[key] += 1
            property_occurrences += 1
            if key in CONTROL_FIELDS:
                control_fields[key] += 1
            if key in seen:
                duplicate = True
            seen.add(key)
            if key == "Tasktype":
                task_type = str(row.get("value_raw", "")).strip().strip('"')
        if duplicate:
            duplicate_nodes += 1
        task_types[task_type or "<missing>"] += 1
    row = {
        "name": path.name,
        "relative_path": path.name,
        "bytes": len(data),
        "sha256": sha256(data),
        "source_ref": "otv-source://%s#sha256=%s" % (path.name, sha256(data)),
        "records": len(blocks["records"]),
        "nodes": len(blocks["nodes"]),
        "property_occurrences": property_occurrences,
        "unique_property_keys": len(field_counts),
        "duplicate_property_nodes": duplicate_nodes,
        "unknown_occurrences": sum(len(n.get("unknowns", [])) for n in blocks["nodes"])
                               + len(blocks.get("root_unknowns", [])),
        "root_property_occurrences": len(blocks.get("root_properties", [])),
        "diagnostics": dict(collections.Counter(d.get("code", "")
                                                for d in blocks["diagnostics"])),
        "control_field_occurrences": dict(control_fields),
        "task_type_inventory": dict(task_types),
        "property_key_inventory": dict(field_counts),
        "byte_roundtrip": True,
    }
    return row


def audit_tree(source_root: Path, scene_index_path: Path) -> dict:
    build_blocks = BASE.load_parser()
    index_bytes = scene_index_path.read_bytes()
    index = json.loads(index_bytes.decode("utf-8"))
    scene_rows = index.get("scenes")
    if not isinstance(scene_rows, list):
        raise ValueError("E_SCENE_INDEX_ROWS")
    scene_by_name = {str(row["id"]).casefold(): row for row in scene_rows}
    files = sorted(p for p in source_root.rglob("*") if p.is_file())
    all_rows = [parse_source(path, build_blocks) for path in files]
    for row in all_rows:
        expected = scene_by_name.get(row["name"].casefold())
        row["role"] = "scene" if expected is not None else "non_scene_source"
        if expected is not None:
            row["scene_index_sha256"] = str(
                expected.get("source_sha256") or expected.get("scene_sha256", ""))
            row["scene_index_artifact_sha256"] = str(expected.get("scene_sha256", ""))
            row["scene_index_sha_match"] = row["sha256"] == row["scene_index_sha256"]
            if not row["scene_index_sha_match"]:
                raise ValueError("E_SCENE_SOURCE_SHA:" + row["name"])
    missing = sorted(set(scene_by_name) - {row["name"].casefold() for row in all_rows})
    if missing:
        raise ValueError("E_SCENE_SOURCE_MISSING:" + ",".join(missing[:8]))

    scene_only = [row for row in all_rows if row["role"] == "scene"]

    def totals(rows):
        diagnostics = collections.Counter()
        task_types = collections.Counter()
        property_keys = collections.Counter()
        control_fields = collections.Counter()
        for row in rows:
            diagnostics.update(row["diagnostics"])
            task_types.update(row["task_type_inventory"])
            property_keys.update(row["property_key_inventory"])
            control_fields.update(row["control_field_occurrences"])
        return {
            "files": len(rows),
            "bytes": sum(row["bytes"] for row in rows),
            "records": sum(row["records"] for row in rows),
            "nodes": sum(row["nodes"] for row in rows),
            "property_occurrences": sum(row["property_occurrences"] for row in rows),
            "root_property_occurrences": sum(row["root_property_occurrences"] for row in rows),
            "unknown_occurrences": sum(row["unknown_occurrences"] for row in rows),
            "duplicate_property_nodes": sum(row["duplicate_property_nodes"] for row in rows),
            "unique_property_keys": len(property_keys),
            "property_key_inventory": dict(property_keys),
            "task_type_inventory": dict(task_types),
            "control_field_occurrences": dict(control_fields),
            "diagnostics": dict(diagnostics),
            "byte_roundtrip_files": sum(1 for row in rows if row["byte_roundtrip"]),
        }

    return {
        "schema": SCHEMA,
        "source_root": str(source_root.resolve()),
        "scene_index": {
            "path": str(scene_index_path.resolve()),
            "sha256": sha256(index_bytes),
            "scene_rows": len(scene_rows),
            "base_loadable": int(index.get("counts", {}).get("loadable", 0)),
            "base_blocked": int(index.get("counts", {}).get("blocked", 0)),
            "overlay_loadable": int(index.get("counts", {}).get("production_overlay_loadable", 0)),
            "effective_loadable": int(index.get("counts", {}).get("effective_loadable", 0)),
            "loadability_evidence_scope": "existing index/candidate evidence; not a runtime claim",
        },
        "all_sources": totals(all_rows),
        "scenes": totals(scene_only),
        "non_scene_source_files": len(all_rows) - len(scene_only),
        "source_files": all_rows,
        "source_text_policy": "no decoded property values or story text are emitted",
        "scope_note": "Tasktype counts are an inventory only, not semantic coverage.",
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-root", required=True)
    ap.add_argument("--scene-index", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    report = audit_tree(Path(args.source_root), Path(args.scene_index))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    s = report["scenes"]
    print("[source-audit] files=%d scenes=%d bytes=%d records=%d nodes=%d properties=%d"
          % (report["all_sources"]["files"], s["files"], s["bytes"], s["records"],
             s["nodes"], s["property_occurrences"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
