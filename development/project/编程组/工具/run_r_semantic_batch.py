#!/usr/bin/env python3
"""Run the existing R semantic-coverage scanner over the H19 418 batch.

Only a composition input adapter is produced: the missing catalog source is
replaced by a real caller-supplied ELG catalog.  No catalog is generated here,
no TOB is re-exported, and no scene is executed.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
G = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组"
COVERAGE = G / "工具" / "r_scene_semantic_coverage.py"
DEFAULT_BATCH = Path(r"D:\E盘暂存\codex借用\子代理工作区\ISSUE-20261011-02\dispatch-20261031-node3-r-batch-script-expansion\batch-candidates\full-418b\batch_manifest.json")
DEFAULT_COMPOSITION = ROOT / "子代理工作区" / "ISSUE-20261011-02" / "r-local-return-and-conditional-20261019" / "real32-new-provider-20261025-01" / "120-v2-cross-source-audio-composition-20261028" / "module-manifest-cross-source-control12.json"
DEFAULT_NATIVE = DEFAULT_COMPOSITION.with_name("native-all-source-dependencies03.json")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8-sig") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError("expected JSON object: %s" % path)
    return value


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--batch-manifest", type=Path, default=DEFAULT_BATCH)
    ap.add_argument("--composition-manifest", type=Path, default=DEFAULT_COMPOSITION)
    ap.add_argument("--native-dependencies", type=Path, default=DEFAULT_NATIVE)
    ap.add_argument("--elg-catalog", required=True, type=Path,
                    help="real non-empty r_scene_elg_catalog.tjs; H20 may supply it")
    ap.add_argument("--out-root", required=True, type=Path)
    ap.add_argument("--coverage-out", required=True, type=Path,
                    help="existing tool requires output under E workspace; put here")
    ap.add_argument("--h20-resource-plan", type=Path, default=None,
                    help="optional H20 published resource binding JSON; metadata only")
    args = ap.parse_args()
    batch_path = args.batch_manifest.expanduser().resolve()
    comp_path = args.composition_manifest.expanduser().resolve()
    native_path = args.native_dependencies.expanduser().resolve()
    catalog_path = args.elg_catalog.expanduser().resolve()
    out = args.out_root.expanduser().resolve()
    if out.exists():
        raise SystemExit("refusing existing output root: %s" % out)
    if not catalog_path.is_file():
        raise SystemExit("missing ELG catalog: %s" % catalog_path)
    catalog_text = catalog_path.read_text(encoding="utf-8-sig", errors="replace")
    if "RSceneELGAssetCatalog" not in catalog_text or len(catalog_text) < 1024:
        raise SystemExit("ELG catalog is empty/not a generated real catalog: %s" % catalog_path)
    comp = read_json(comp_path)
    entries = comp.get("entries")
    if not isinstance(entries, list):
        raise SystemExit("composition manifest has no entries")
    changed = 0
    for entry in entries:
        if entry.get("target") == "r_scene_elg_catalog.tjs":
            entry["source"] = str(catalog_path)
            changed += 1
    if changed != 1:
        raise SystemExit("composition catalog target count is %d, expected 1" % changed)
    out.mkdir(parents=True)
    (out / "composition").mkdir()
    adapter_path = out / "composition" / "module-manifest-cross-source-control12.adapter.json"
    write_json(adapter_path, comp)
    coverage_out = args.coverage_out.expanduser().resolve()
    if coverage_out.exists():
        raise SystemExit("refusing existing coverage output: %s" % coverage_out)
    command = [
        sys.executable, "-X", "utf8", "-B", str(COVERAGE),
        "--batch-manifest", str(batch_path),
        "--composition-manifest", str(adapter_path),
        "--native-dependencies", str(native_path),
        "--out-dir", str(coverage_out),
    ]
    result = subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    if result.stdout.strip():
        print(result.stdout.rstrip())
    if result.returncode != 0:
        if result.stderr.strip():
            print(result.stderr.rstrip(), file=sys.stderr)
        raise SystemExit("semantic coverage failed: %s" % result.returncode)
    coverage_json = coverage_out / "r-scene-semantic-coverage.json"
    coverage = read_json(coverage_json)
    h20 = None
    if args.h20_resource_plan:
        hp = args.h20_resource_plan.expanduser().resolve()
        if hp.is_file():
            h20 = {"path": str(hp), "sha256": sha256_file(hp), "summary": read_json(hp).get("summary")}
    summary = {
        "schema": "r-batch-semantic-composition/1",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "batch_manifest": str(batch_path),
        "batch_manifest_sha256": sha256_file(batch_path),
        "composition_source": str(comp_path),
        "composition_adapter": str(adapter_path),
        "catalog": {"path": str(catalog_path), "bytes": catalog_path.stat().st_size,
                    "sha256": sha256_file(catalog_path),
                    "provenance": "caller-supplied existing real generated catalog; not H20 binding"},
        "coverage": {
            "path": str(coverage_json),
            "sha256": sha256_file(coverage_json),
            "summary": coverage.get("summary"),
            "classification_totals": coverage.get("classification_totals"),
            "provider_contracts": coverage.get("provider_contracts"),
            "native_dependencies": coverage.get("native_dependencies"),
            "top_gaps": coverage.get("top_gaps"),
        },
        "h20_resource_plan": h20,
        "semantic_static_only": True,
        "runtime_verified": False,
        "scene_execution": "not_run",
        "real_scene_full_run": "BLOCKED",
        "fullscene": False,
        "scope": "static composition scan over H19 source map/bundles; no runtime handler behavior",
    }
    write_json(out / "semantic_batch_summary.json", summary)
    print(json.dumps({
        "status": "ok",
        "summary": str(out / "semantic_batch_summary.json"),
        "sources": coverage["summary"]["source_count"],
        "records": coverage["summary"]["record_count"],
        "business_provider_records": coverage["summary"]["business_provider_record_count"],
        "unproven_records": coverage["summary"]["unproven_record_count"],
        "catalog_sha256": summary["catalog"]["sha256"],
        "semantic_static_only": True,
        "runtime_verified": False,
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
