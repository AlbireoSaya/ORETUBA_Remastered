#!/usr/bin/env python3
"""Aggregate observed R opcodes into diagnostic dependency families.

Consumes only the formal batch manifest.  Bucket labels are diagnostic, not
verified business semantics; exact high opcodes and counts are preserved.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

BUCKETS = (
    ("opcode_0_31", 0, 31),
    ("opcode_32_63", 32, 63),
    ("opcode_64_95", 64, 95),
    ("opcode_96_127", 96, 127),
    ("opcode_128_plus", 128, 10**9),
)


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
    args = ap.parse_args()
    batch_path = args.batch_manifest.expanduser().resolve()
    out = args.out.expanduser().resolve()
    if out.exists():
        raise SystemExit("refusing existing family output: %s" % out)
    batch = read_json(batch_path)
    observed = batch.get("observed_opcodes", {})
    counts = {int(key): int(value) for key, value in observed.items()}
    high = batch.get("runtime_high_opcodes_need_native_mapping", [])
    high_counts = {int(row["opcode"]): int(row["record_count"]) for row in high}
    families: List[Dict[str, Any]] = []
    for name, low, high_bound in BUCKETS:
        members = [
            {"opcode": opcode, "record_count": count,
             "native_mapping_status": ("unmapped_high" if opcode in high_counts else "not_flagged_high")}
            for opcode, count in sorted(counts.items())
            if low <= opcode <= high_bound
        ]
        families.append({
            "family": name,
            "range": [low, high_bound],
            "opcode_count": len(members),
            "record_count": sum(row["record_count"] for row in members),
            "opcodes": members,
            "semantic_status": "diagnostic_bucket_only",
        })
    unknown_variants = batch.get("unknown_variants", [])
    result = {
        "schema": "r-batch-semantic-families/1",
        "batch_manifest": str(batch_path),
        "batch_manifest_sha256": sha256_file(batch_path),
        "summary": {
            "source_file_count": batch.get("source_file_count"),
            "record_count": sum(counts.values()),
            "observed_opcode_count": len(counts),
            "unmapped_high_opcode_count": len(high_counts),
            "unmapped_high_record_count": sum(high_counts.values()),
            "unknown_variant_count": len(unknown_variants),
            "semantic_pass": False,
            "scene_execution": batch.get("scene_execution"),
            "real_scene_full_run": batch.get("real_scene_full_run"),
        },
        "families": families,
        "unmapped_high_opcodes": high,
        "unknown_variants": unknown_variants,
        "owner_interfaces": {
            "high_dispatch": "K03 R source player / canonical VM dispatch",
            "business_actions": "K04/K05/K06/K07 business providers and native table",
            "structural_unknowns": "K02 exporter (currently zero unknown segments)",
        },
        "semantic_status": "diagnostic_only_not_scene_or_semantic_pass",
    }
    out.mkdir(parents=True)
    write_json(out / "semantic_families.json", result)
    verification = {
        "schema": "r-batch-semantic-families-verification/1",
        "passed": sum(row["record_count"] for row in families) == sum(counts.values()),
        "record_count": sum(counts.values()),
        "family_record_sum": sum(row["record_count"] for row in families),
        "observed_opcode_count": len(counts),
        "unmapped_high_opcode_count": len(high_counts),
        "unknown_variant_count": len(unknown_variants),
        "semantic_pass": False,
    }
    write_json(out / "semantic_families_verification.json", verification)
    print(json.dumps({
        "status": "ok",
        "semantic_families": str(out / "semantic_families.json"),
        "records": sum(counts.values()),
        "opcodes": len(counts),
        "unmapped_high_opcodes": len(high_counts),
        "semantic_pass": False,
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
