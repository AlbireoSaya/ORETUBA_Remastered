#!/usr/bin/env python3
"""Assemble traceable R batch bundles into a static source map.

Consumes the existing formal r_batch_scene_export.py output.  It does not
re-parse TOB bytes, run a scene, or claim semantic/runtime acceptance.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

EXPECTED_SOURCES = 418
EXPECTED_RECORDS = 218615


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8-sig") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError("expected JSON object: %s" % path)
    return value


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--batch-manifest", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--expect-sources", type=int, default=EXPECTED_SOURCES)
    ap.add_argument("--expect-records", type=int, default=EXPECTED_RECORDS)
    args = ap.parse_args()

    batch_path = args.batch_manifest.expanduser().resolve()
    out = args.out.expanduser().resolve()
    if out.exists():
        raise SystemExit("refusing existing assembly output: %s" % out)
    batch = read_json(batch_path)
    files = batch.get("files")
    if not isinstance(files, list) or batch.get("source_file_count") != len(files):
        raise SystemExit("batch manifest files/source_file_count mismatch")
    if len(files) != args.expect_sources:
        raise SystemExit("expected %d sources, got %d" % (args.expect_sources, len(files)))
    bundle_root = batch_path.parent / "bundles"
    out.mkdir(parents=True)
    entries: List[Dict[str, Any]] = []
    records_total = 0
    bytes_total = 0
    missing: List[str] = []
    duplicates = set()
    seen_sources = set()
    source_map_entries: List[Dict[str, Any]] = []
    for item in sorted(files, key=lambda row: str(row.get("source", "")).casefold()):
        source_name = str(item.get("source", ""))
        bundle_rel = str(item.get("bundle", ""))
        if not source_name or source_name in seen_sources:
            duplicates.add(source_name)
        seen_sources.add(source_name)
        bundle_dir = (batch_path.parent / bundle_rel).resolve()
        records_path = bundle_dir / "records.json"
        manifest_path = bundle_dir / "manifest.json"
        if not records_path.is_file() or not manifest_path.is_file():
            missing.append(source_name)
            raise SystemExit("missing bundle data for %s" % source_name)
        records_doc = read_json(records_path)
        bundle_manifest = read_json(manifest_path)
        records = records_doc.get("records", [])
        if not isinstance(records, list) or len(records) != records_doc.get("record_count"):
            raise SystemExit("record count mismatch for %s" % source_name)
        source_sha = str(records_doc.get("source_sha256", ""))
        if source_sha != str(item.get("source_sha256", "")):
            raise SystemExit("source sha mismatch for %s" % source_name)
        if bundle_manifest.get("source", {}).get("sha256") != source_sha:
            raise SystemExit("bundle manifest source sha mismatch for %s" % source_name)
        mapped = []
        for record in records:
            mapped.append({
                "ordinal": record.get("ordinal"),
                "start": record.get("start"),
                "end": record.get("end"),
                "opcode": record.get("opcode"),
                "raw_sha256": record.get("raw_sha256"),
            })
        source_map_entries.append({
            "source": source_name,
            "source_sha256": source_sha,
            "source_bytes": int(item.get("source_bytes", 0) or 0),
            "bundle": bundle_rel,
            "record_count": len(mapped),
            "records": mapped,
        })
        entries.append({
            "source": source_name,
            "source_sha256": source_sha,
            "bundle": bundle_rel,
            "record_count": len(mapped),
            "coverage_ok": bool(item.get("coverage_ok")),
            "structural_complete": bool(item.get("structural_complete")),
        })
        records_total += len(mapped)
        bytes_total += int(item.get("source_bytes", 0) or 0)
    if records_total != args.expect_records:
        raise SystemExit("expected %d records, got %d" % (args.expect_records, records_total))
    source_map_path = out / "source_map.json"
    write_json(source_map_path, {
        "schema": "r-batch-source-map/1",
        "batch_manifest": str(batch_path),
        "batch_manifest_sha256": sha256_file(batch_path),
        "bundle_root": str(bundle_root),
        "source_count": len(source_map_entries),
        "record_count": records_total,
        "sources": source_map_entries,
    })
    assembly = {
        "schema": "r-batch-static-assembly/1",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "batch_manifest": str(batch_path),
        "batch_manifest_sha256": sha256_file(batch_path),
        "bundle_root": str(bundle_root),
        "source_map": str(source_map_path),
        "source_map_sha256": sha256_file(source_map_path),
        "source_count": len(entries),
        "record_count": records_total,
        "source_bytes": bytes_total,
        "missing_bundle_count": len(missing),
        "duplicate_source_count": len(duplicates),
        "sources": entries,
        "runtime": {
            "player": batch.get("runtime_script"),
            "host": batch.get("host_script"),
            "load_order": ["r_scene_bundle_data.tjs", "r_scene_engine_host.tjs", "r_scene_source_player.tjs"],
        },
        "status": "static_assembly_complete",
        "semantic_pass": False,
        "real_scene_full_run": "BLOCKED",
        "fullscene": False,
        "scope": "lossless structural bundle/source map only; no scene execution or semantic pass",
    }
    write_json(out / "assembly_manifest.json", assembly)
    verification = {
        "schema": "r-batch-assembly-verification/1",
        "passed": len(missing) == 0 and len(duplicates) == 0 and records_total == args.expect_records,
        "source_count": len(entries),
        "record_count": records_total,
        "source_bytes": bytes_total,
        "missing_bundle_count": len(missing),
        "duplicate_source_count": len(duplicates),
        "bundle_root": str(bundle_root),
        "source_map_sha256": sha256_file(source_map_path),
        "assembly_manifest_sha256": sha256_file(out / "assembly_manifest.json"),
        "scene_execution": "not_run",
        "real_scene_full_run": "BLOCKED",
        "fullscene": False,
    }
    write_json(out / "assembly_verification.json", verification)
    print(json.dumps({
        "status": "ok",
        "assembly": str(out / "assembly_manifest.json"),
        "source_map": str(source_map_path),
        "sources": len(entries),
        "records": records_total,
        "source_bytes": bytes_total,
        "verification": verification["passed"],
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
