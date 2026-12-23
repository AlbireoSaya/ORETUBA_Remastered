#!/usr/bin/env python3
"""Prepare the H18 referenced-asset cache and consumable R catalogs.

Inputs are the frozen H19 resource plan (text-item path references) and an
existing decoded R asset root produced by the mature ELG/audio toolchain.
Only the 2,031 referenced keys are considered; resolved bytes are copied to the
D task root, unresolved keys are retained with their exact reason.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any, Dict

from r_batch_asset_catalog import (
    build_binding,
    read_json,
    sha256_file,
    write_audio_catalog,
    write_elg_catalog,
    write_json,
)

EXPECTED_PLAN_SHA = "BA556B548E83BF85ADBA8ED11A17724A7FB3395161742823267646422D2F85F9"
EXPECTED_BATCH_SHA = "98683fac54c0f43c63a341538e0b93ae91ca1745d863a3af601cd4b87d73d652"
EXPECTED_UNIQUE = 2031
EXPECTED_SITES = 24215


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--resource-plan", required=True, type=Path)
    ap.add_argument("--asset-root", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--catalog-dir", required=True, type=Path)
    args = ap.parse_args()

    plan_path = args.resource_plan.expanduser().resolve()
    asset_root = args.asset_root.expanduser().resolve()
    out = args.out.expanduser().resolve()
    catalog_dir = args.catalog_dir.expanduser().resolve()
    plan = read_json(plan_path)
    plan_sha = sha256_file(plan_path).upper()
    if plan_sha != EXPECTED_PLAN_SHA:
        raise SystemExit("unexpected H19 resource plan SHA-256: " + plan_sha)
    summary = plan.get("summary", {})
    if int(summary.get("unique_references", -1)) != EXPECTED_UNIQUE:
        raise SystemExit("unexpected resource plan unique count")
    if int(summary.get("reference_sites", -1)) != EXPECTED_SITES:
        raise SystemExit("unexpected resource plan site count")
    if str(plan.get("batch_manifest_sha256", "")).lower() != EXPECTED_BATCH_SHA.lower():
        raise SystemExit("unexpected batch manifest SHA-256 in resource plan")
    if out.exists() and any(out.iterdir()):
        raise SystemExit("refusing non-empty H18 output root: %s" % out)

    export_report_path = asset_root / "elg_assets" / "export_report.json"
    export_report = read_json(export_report_path) if export_report_path.is_file() else None
    cache_root = out / "resource-cache"
    binding = build_binding(plan, asset_root, cache_root, catalog_dir, export_report)
    catalog_dir.mkdir(parents=True, exist_ok=True)
    catalogs = out / "catalogs"
    binding_plan_dir = out / "binding-plan"
    evidence = out / "evidence"
    for directory in (catalogs, binding_plan_dir, evidence, out / "logs"):
        directory.mkdir(parents=True, exist_ok=True)

    elg_path = catalog_dir / "r_scene_elg_catalog.tjs"
    audio_path = catalog_dir / "r_scene_audio_catalog.tjs"
    write_elg_catalog(elg_path, binding["image_catalog_rows"], plan_sha, cache_root)
    write_audio_catalog(audio_path, binding["audio_catalog_rows"], plan_sha)
    shutil.copy2(elg_path, catalogs / elg_path.name)
    shutil.copy2(audio_path, catalogs / audio_path.name)

    binding_plan = {
        "schema": "r-batch-resource-binding-plan/1",
        "source_plan": str(plan_path),
        "source_plan_sha256": plan_sha,
        "batch_manifest_sha256": EXPECTED_BATCH_SHA,
        "asset_root": str(asset_root),
        "cache_root": str(cache_root),
        "catalog": {
            "image": str(elg_path),
            "image_sha256": sha256_file(elg_path).lower(),
            "audio": str(audio_path),
            "audio_sha256": sha256_file(audio_path).lower(),
            "image_count": len(binding["image_catalog_rows"]),
            "audio_count": len(binding["audio_catalog_rows"]),
        },
        "summary": binding["summary"],
        "resolved": binding["resolved"],
        "unresolved": binding["unresolved"],
    }
    write_json(binding_plan_dir / "binding_plan.json", binding_plan)
    write_json(binding_plan_dir / "summary.json", binding["summary"])
    write_json(binding_plan_dir / "unresolved.json", {
        "schema": "r-batch-resource-unresolved/1",
        "count": len(binding["unresolved"]),
        "items": binding["unresolved"],
    })
    write_json(evidence / "cache_manifest.json", {
        "schema": "r-batch-resource-cache-manifest/1",
        "cache_root": str(cache_root),
        "count": len(binding["cache_manifest"]),
        "files": binding["cache_manifest"],
    })

    evidence_summary = {
        "schema": "r-batch-resource-binding-evidence/1",
        "source_plan": str(plan_path),
        "source_plan_sha256": plan_sha,
        "asset_root": str(asset_root),
        "cache_root": str(cache_root),
        "summary": binding["summary"],
        "unresolved": [{
            "reference": item["reference"],
            "kind": item["kind"],
            "reason": item["reason"],
            "detail": item.get("detail", ""),
            "family_note": item.get("family_note", ""),
            "sites_count": item["sites_count"],
            "source_count": item["source_count"],
            "sources": item["sources"][:20],
        } for item in binding["unresolved"]],
        "limits": [
            "Only H19 text-item path references are covered; undecoded expressions are not scanned.",
            "The six missing PIC BG06/BG07 base entries are retained unresolved; no base-to-frame alias was fabricated.",
            "Catalog paths are relative to the resource-cache/game root; ELG path_candidates also carries the absolute D cache path.",
            "Static binding is not scene execution, semantic/provider coverage or full-route validation.",
        ],
    }
    write_json(evidence / "binding-summary.json", evidence_summary)
    verification = {
        **binding["summary"],
        "schema": "r-batch-resource-binding-verification/1",
        "passed": (binding["summary"]["unresolved_unique_references"] == 6
                   and binding["summary"]["resolved_unique_references"] == 2025
                   and len(binding["image_catalog_rows"]) == 1589
                   and len(binding["audio_catalog_rows"]) == 436),
        "catalog_image_path": str(elg_path),
        "catalog_image_sha256": sha256_file(elg_path).lower(),
        "catalog_audio_path": str(audio_path),
        "catalog_audio_sha256": sha256_file(audio_path).lower(),
        "binding_plan": str(binding_plan_dir / "binding_plan.json"),
        "binding_plan_sha256": sha256_file(binding_plan_dir / "binding_plan.json").lower(),
        "cache_manifest": str(evidence / "cache_manifest.json"),
        "cache_manifest_sha256": sha256_file(evidence / "cache_manifest.json").lower(),
        "scene_execution": "not_run",
        "semantic_pass": False,
    }
    write_json(catalog_dir / "verification.json", verification)
    print(json.dumps({
        "ok": verification["passed"],
        "resolved": binding["summary"]["resolved_unique_references"],
        "unresolved": binding["summary"]["unresolved_unique_references"],
        "images": len(binding["image_catalog_rows"]),
        "audio": len(binding["audio_catalog_rows"]),
        "cache_files": binding["summary"]["cache_files"],
        "cache_bytes": binding["summary"]["cache_bytes"],
        "out": str(out),
    }, ensure_ascii=False, sort_keys=True))
    return 0 if verification["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
