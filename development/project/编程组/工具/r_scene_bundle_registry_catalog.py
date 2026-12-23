#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a stable, source-map-verified catalog for lazily loaded R bundles.

The per-scene TJS payload stays separate. With --source-map, this command
checks the existing batch/source-map/bundle chain and emits a compact
traceability sidecar. It never exports TOB files or claims semantic execution.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path, PurePosixPath
from typing import Any, Dict, Iterator, List, Optional, Tuple


REPO = Path(__file__).resolve().parents[4]
DEFAULT_STORAGE_PREFIX = "bundles"
SUCCESS_STATUSES = {"exported", "exported_with_unknowns"}
MAP_FIELDS = ("ordinal", "start", "end", "opcode", "raw_sha256")
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def tjs_string(value: str) -> str:
    # JSON quoted strings are valid TJS2 string literals for generated metadata.
    return json.dumps(value, ensure_ascii=True)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a stable TJS catalog and optional K02 source-map traceability sidecar."
    )
    parser.add_argument("--manifest", required=True, type=Path,
                        help="batch_manifest.json produced by r_batch_scene_export.py")
    parser.add_argument("--source-map", type=Path, default=None,
                        help="existing source_map.json from the static batch assembler")
    parser.add_argument("--out", required=True, type=Path,
                        help="output r_scene_bundle_catalog.tjs path")
    parser.add_argument("--storage-prefix", default=DEFAULT_STORAGE_PREFIX,
                        help="runtime storage root containing the referenced bundle folders")
    return parser.parse_args(argv)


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


def _safe_relative(value: str, label: str) -> PurePosixPath:
    normalized = value.replace("\\", "/")
    path = PurePosixPath(normalized)
    if (not normalized or path.is_absolute() or
            any(part in ("", ".", "..") for part in normalized.split("/"))):
        raise ValueError("unsafe %s path: %s" % (label, value))
    return path


def _storage_path(bundle: PurePosixPath, storage_prefix: PurePosixPath) -> str:
    if bundle.parts[0].casefold() != "bundles" or len(bundle.parts) < 2:
        raise ValueError("bundle path must be under bundles/: %s" % bundle.as_posix())
    return storage_prefix.joinpath(*bundle.parts[1:], "r_scene_bundle_data.tjs").as_posix()


def build_rows(manifest: Dict[str, Any], storage_prefix: str) -> List[Dict[str, Any]]:
    files = manifest.get("files")
    if not isinstance(files, list):
        raise ValueError("batch manifest has no files list")
    prefix = _safe_relative(storage_prefix.strip("/\\"), "storage prefix")

    rows: List[Dict[str, Any]] = []
    seen = set()
    for item in files:
        if not isinstance(item, dict):
            raise ValueError("batch entry is not an object")
        source = str(item.get("source", ""))
        source_path = _safe_relative(source, "source")
        source_name = source_path.name
        source_id = PurePosixPath(source_name).stem
        bundle = _safe_relative(str(item.get("bundle", "")), "bundle")
        source_sha256 = str(item.get("source_sha256", ""))
        if not source_id or not source_name.casefold().endswith(".tob"):
            raise ValueError("batch entry has no .tob source identifier: %s" % source)
        if not SHA256_RE.fullmatch(source_sha256):
            raise ValueError("batch entry has no full source SHA-256: %s" % source_name)
        source_sha256 = source_sha256.lower()
        key = source_id.casefold()
        if key in seen:
            raise ValueError("duplicate scene identifier: %s" % source_id)
        seen.add(key)
        runtime_id = source_id + "-" + source_sha256[:12]
        rows.append({
            "id": runtime_id,
            "source_id": source_id,
            "source": source_name,
            "source_path": source_path.as_posix(),
            "bundle": bundle.as_posix(),
            "storage": _storage_path(bundle, prefix),
            "source_sha256": source_sha256,
            "source_bytes": int(item.get("source_bytes", 0) or 0),
            "record_count": int(item.get("record_count", 0) or 0),
            "unknown_segment_count": int(item.get("unknown_segment_count", 0) or 0),
            "status": str(item.get("status", "unknown")),
        })
    rows.sort(key=lambda row: (row["source_id"].casefold(), row["id"]))
    return rows


def render_catalog(rows: List[Dict[str, Any]]) -> str:
    lines = [
        "// Generated from batch_manifest.json; scene payloads stay separate.",
        "global.RSceneBundleRegistryCatalog = [];",
        "global.RSceneBundleRegistryCatalogCount = %d;" % len(rows),
    ]
    for row in rows:
        lines.append(
            "global.RSceneBundleRegistryCatalog.push(%%[id:%s,source_id:%s,source:%s,storage:%s,source_sha256:%s,status:%s]);"
            % (tjs_string(row["id"]), tjs_string(row["source_id"]), tjs_string(row["source"]),
               tjs_string(row["storage"]), tjs_string(row["source_sha256"]),
               tjs_string(row["status"]))
        )
    return "\n".join(lines) + "\n"


def _source_map_header(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8-sig") as stream:
        prefix = stream.read(65536)
    marker = prefix.find('"sources"')
    if marker < 0:
        raise ValueError("source map has no sources array header")
    header_text = prefix[:marker].rstrip().rstrip(",") + "}"
    header = json.loads(header_text)
    if not isinstance(header, dict):
        raise ValueError("source map header is not an object")
    return header


def _iter_source_map_rows(path: Path) -> Iterator[Dict[str, Any]]:
    decoder = json.JSONDecoder()
    with path.open("r", encoding="utf-8-sig") as stream:
        buffer = ""
        while True:
            marker = buffer.find('"sources"')
            if marker >= 0:
                array_start = buffer.find("[", marker)
                if array_start >= 0:
                    buffer = buffer[array_start + 1:]
                    break
            more = stream.read(65536)
            if not more:
                raise ValueError("source map sources array is missing")
            buffer += more

        while True:
            buffer = buffer.lstrip()
            if not buffer:
                more = stream.read(65536)
                if not more:
                    raise ValueError("source map sources array is truncated")
                buffer = more
                continue
            if buffer.startswith(","):
                buffer = buffer[1:]
                continue
            if buffer.startswith("]"):
                return
            try:
                value, consumed = decoder.raw_decode(buffer)
            except json.JSONDecodeError:
                more = stream.read(65536)
                if not more:
                    raise ValueError("source map source row is truncated")
                buffer += more
                continue
            if not isinstance(value, dict):
                raise ValueError("source map row is not an object")
            yield value
            buffer = buffer[consumed:]


def _project_records(records: Any, source: str) -> List[Dict[str, Any]]:
    if not isinstance(records, list):
        raise ValueError("source map records are missing: %s" % source)
    projected = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("source map record is not an object: %s" % source)
        projected.append({field: record.get(field) for field in MAP_FIELDS})
    return projected


def _verify_bundle_row(batch_root: Path, batch_item: Dict[str, Any],
                       map_item: Dict[str, Any], runtime_id: str) -> Dict[str, Any]:
    source = str(batch_item["source"])
    bundle_rel = _safe_relative(str(batch_item["bundle"]), "bundle")
    bundle_dir = batch_root.joinpath(*bundle_rel.parts)
    bundle_manifest_path = bundle_dir / "manifest.json"
    records_path = bundle_dir / "records.json"
    data_path = bundle_dir / "r_scene_bundle_data.tjs"
    source_name = PurePosixPath(source.replace("\\", "/")).name
    source_copy_path = bundle_dir / "source" / source_name
    if (not bundle_manifest_path.is_file() or not records_path.is_file() or
            not data_path.is_file() or not source_copy_path.is_file()):
        raise ValueError("bundle generation artifact missing: %s" % source)

    bundle_manifest = read_json(bundle_manifest_path)
    source_meta = bundle_manifest.get("source") or {}
    source_sha256 = str(batch_item.get("source_sha256", "")).lower()
    if (str(source_meta.get("name", "")) != source_name or
            str(source_meta.get("sha256", "")).lower() != source_sha256 or
            int(source_meta.get("size", -1)) != int(batch_item.get("source_bytes", -2))):
        raise ValueError("bundle manifest source identity mismatch: %s" % source)
    if str(bundle_manifest.get("bundle_id", "")) != runtime_id:
        raise ValueError("bundle runtime identifier mismatch: %s" % source)

    parse_meta = bundle_manifest.get("parse") or {}
    record_count = int(batch_item.get("record_count", 0) or 0)
    if int(parse_meta.get("record_count", -1)) != record_count:
        raise ValueError("bundle manifest record count mismatch: %s" % source)

    declared_files = bundle_manifest.get("files")
    if not isinstance(declared_files, list):
        raise ValueError("bundle manifest file hashes missing: %s" % source)
    file_hashes = {str(row.get("path", "")): str(row.get("sha256", "")).lower()
                   for row in declared_files if isinstance(row, dict)}
    expected_tjs_sha = file_hashes.get("r_scene_bundle_data.tjs", "")
    if not SHA256_RE.fullmatch(expected_tjs_sha):
        raise ValueError("bundle manifest TJS hash missing: %s" % source)
    actual_tjs_sha = sha256_file(data_path)
    if actual_tjs_sha != expected_tjs_sha:
        raise ValueError("generated TJS hash mismatch: %s" % source)
    expected_records_sha = file_hashes.get("records.json", "")
    if not SHA256_RE.fullmatch(expected_records_sha):
        raise ValueError("bundle manifest records hash missing: %s" % source)
    actual_records_sha = sha256_file(records_path)
    if actual_records_sha != expected_records_sha:
        raise ValueError("generated records hash mismatch: %s" % source)
    if sha256_file(source_copy_path) != source_sha256:
        raise ValueError("bundle source copy hash mismatch: %s" % source)

    records_doc = read_json(records_path)
    records = records_doc.get("records")
    if (str(records_doc.get("source_sha256", "")).lower() != source_sha256 or
            int(records_doc.get("record_count", -1)) != record_count or
            not isinstance(records, list) or len(records) != record_count):
        raise ValueError("records bundle metadata mismatch: %s" % source)
    map_records = _project_records(map_item.get("records"), source)
    if len(map_records) != record_count:
        raise ValueError("source map record count mismatch: %s" % source)
    for index, (map_record, bundle_record) in enumerate(zip(map_records, records)):
        if not isinstance(bundle_record, dict):
            raise ValueError("bundle record is not an object: %s[%d]" % (source, index))
        projected = {field: bundle_record.get(field) for field in MAP_FIELDS}
        if projected != map_record:
            raise ValueError("source map record mismatch: %s[%d]" % (source, index))

    return {
        "source": source.replace("\\", "/"),
        "bundle": bundle_rel.as_posix(),
        "runtime_id": runtime_id,
        "source_sha256": source_sha256,
        "source_bytes": int(batch_item.get("source_bytes", 0) or 0),
        "record_count": record_count,
        "unknown_segment_count": int(batch_item.get("unknown_segment_count", 0) or 0),
        "records_file_sha256": actual_records_sha,
        "bundle_manifest_sha256": sha256_file(bundle_manifest_path),
        "bundle_tjs_sha256": actual_tjs_sha,
    }


def verify_source_map(batch_path: Path, batch: Dict[str, Any], source_map_path: Path,
                      rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    header = _source_map_header(source_map_path)
    batch_sha256 = sha256_file(batch_path)
    source_map_sha256 = sha256_file(source_map_path)
    expected_items = {
        str(item.get("source", "")).casefold(): item
        for item in batch.get("files", [])
        if isinstance(item, dict) and item.get("status") in SUCCESS_STATUSES
    }
    expected_count = len(expected_items)
    expected_records = sum(int(item.get("record_count", 0) or 0)
                           for item in expected_items.values())
    if (int(header.get("source_count", -1)) != expected_count or
            int(header.get("record_count", -1)) != expected_records or
            str(header.get("batch_manifest_sha256", "")).lower() != batch_sha256):
        raise ValueError("source map header does not match the batch manifest")

    batch_by_source = {str(item.get("source", "")).casefold(): item
                       for item in batch.get("files", []) if isinstance(item, dict)}
    row_by_source = {row["source_path"].casefold(): row for row in rows}
    seen = set()
    trace_entries = []
    record_total = 0
    for map_item in _iter_source_map_rows(source_map_path):
        source = str(map_item.get("source", "")).replace("\\", "/")
        key = source.casefold()
        if key in seen or key not in expected_items:
            raise ValueError("source map has duplicate or unexpected source: %s" % source)
        seen.add(key)
        batch_item = batch_by_source[key]
        row = row_by_source.get(key)
        if row is None:
            raise ValueError("source map source has no registry row: %s" % source)
        for field in ("source_sha256", "source_bytes", "bundle", "record_count"):
            left = map_item.get(field)
            right = batch_item.get(field)
            if field == "source_sha256":
                left, right = str(left or "").lower(), str(right or "").lower()
            elif field == "bundle":
                left = _safe_relative(str(left or ""), "source-map bundle").as_posix()
                right = _safe_relative(str(right or ""), "batch bundle").as_posix()
            else:
                left, right = int(left or 0), int(right or 0)
            if left != right:
                raise ValueError("source map %s mismatch: %s" % (field, source))
        trace_entries.append(_verify_bundle_row(batch_path.parent, batch_item, map_item, row["id"]))
        record_total += int(map_item.get("record_count", 0) or 0)

    if seen != set(expected_items) or len(seen) != expected_count or record_total != expected_records:
        raise ValueError("source map coverage does not match exported batch entries")
    trace_entries.sort(key=lambda item: (item["source"].casefold(), item["runtime_id"]))
    return {
        "batch_manifest_sha256": batch_sha256,
        "source_map_sha256": source_map_sha256,
        "source_count": expected_count,
        "record_count": expected_records,
        "entries": trace_entries,
    }


def render_json(value: Dict[str, Any]) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def write_if_changed(path: Path, data: bytes) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.read_bytes() == data:
        return False
    temporary = path.with_name(path.name + ".%d.tmp" % os.getpid())
    temporary.write_bytes(data)
    os.replace(str(temporary), str(path))
    return True


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    manifest_path = args.manifest.expanduser().resolve()
    out_path = args.out.expanduser().resolve()
    manifest = read_json(manifest_path)
    rows = build_rows(manifest, args.storage_prefix)
    catalog_text = render_catalog(rows)
    catalog_bytes = catalog_text.encode("utf-8")
    catalog_sha256 = hashlib.sha256(catalog_bytes).hexdigest()

    traceability: Optional[Dict[str, Any]] = None
    if args.source_map:
        traceability = verify_source_map(
            manifest_path, manifest, args.source_map.expanduser().resolve(), rows)
        traceability.update({
            "schema": "r-scene-bundle-catalog-traceability/1",
            "catalog_sha256": catalog_sha256,
            "catalog_row_count": len(rows),
            "unmapped_runtime_opcodes": manifest.get("runtime_high_opcodes_need_native_mapping", []),
            "semantic_pass": False,
            "scene_execution": "not_run",
            "real_scene_full_run": "BLOCKED",
            "fullscene": False,
        })

    status_counts: Dict[str, int] = {}
    for row in rows:
        status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
    traceability_path = out_path.with_name("r_scene_bundle_catalog_traceability.json")
    traceability_sha256 = ""
    if traceability is not None:
        traceability_bytes = render_json(traceability)
        traceability_sha256 = hashlib.sha256(traceability_bytes).hexdigest()
        write_if_changed(traceability_path, traceability_bytes)

    summary = {
        "schema": "r-scene-bundle-catalog-summary/2",
        "source_file_count": len(rows),
        "status_counts": dict(sorted(status_counts.items())),
        "storage_prefix": args.storage_prefix.replace("\\", "/").strip("/"),
        "catalog_sha256": catalog_sha256,
        "traceability_verified": traceability is not None,
        "traceability_sha256": traceability_sha256,
        "source_count": traceability["source_count"] if traceability else None,
        "record_count": traceability["record_count"] if traceability else None,
        "unmapped_runtime_opcode_count": len(
            manifest.get("runtime_high_opcodes_need_native_mapping", [])),
        "semantic_pass": False,
        "scene_execution": "not_run",
        "real_scene_full_run": "BLOCKED",
        "fullscene": False,
    }
    summary_path = out_path.with_suffix(".summary.json")
    write_if_changed(summary_path, render_json(summary))
    catalog_changed = write_if_changed(out_path, catalog_bytes)
    print(json.dumps({
        "catalog_rows": len(rows),
        "catalog_sha256": catalog_sha256,
        "catalog_updated": catalog_changed,
        "traceability_verified": traceability is not None,
        "source_count": summary["source_count"],
        "record_count": summary["record_count"],
        "semantic_pass": False,
        "scene_execution": "not_run",
        "fullscene": False,
    }, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print("ERROR: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        raise SystemExit(2)
