#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reproducible OT full-corpus bulk pipeline.

Reuses the existing 413-file frozen structure, the existing lossless SOB
loader/IR and the existing ot_version_adapter.py converter.  It does not
re-unpack, re-parse, re-implement the VM or write any runtime core file.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ot_bulk_adapter as adapter  # noqa: E402
import ot_bulk_resource_map as resources  # noqa: E402

D_DEFAULT = adapter.D_ROOT
H_DEFAULT = HERE


def sha_file(path: Path) -> str:
    return adapter.sha_file(path)


def write_json(path: Path, value: Any) -> None:
    adapter.write_json(path, value)


def prepare_roots(run_id: str, out_root: Path, h_root: Path,
                  allow_existing: bool = False) -> Dict[str, Path]:
    converted = out_root / "converted" / run_id
    maps = out_root / "maps" / run_id
    evidence = out_root / "evidence" / run_id
    verify = out_root / "verify-run" / run_id
    for path in (converted, maps, evidence, verify):
        if path.exists() and any(path.iterdir()) and not allow_existing:
            raise SystemExit("run output already exists (no overwrite): %s" % path)
    for path in (converted, maps, evidence, verify):
        path.mkdir(parents=True, exist_ok=True)
    return {"converted": converted, "maps": maps, "evidence": evidence,
            "verify": verify, "h": h_root}


def load_scan(maps: Path) -> Dict[str, Any]:
    index = adapter.read_json(maps / "module_index.json")
    control = adapter.read_json(maps / "control_requests.json")
    return {
        "totals": index["totals"],
        "opcode_census": index.get("opcode_census", {}),
        "native_by_index": index.get("native_by_index", {}),
        "native_by_va": index.get("native_by_va", {}),
        "module_index": index["modules"],
        "control_rows": control["rows"],
        "paths": {
            "source_map": str(maps / "source_map.jsonl"),
            "native_sites": str(maps / "native_sites.jsonl"),
            "text_sites": str(maps / "text_sites.jsonl"),
            "push_sites": str(maps / "push_sites.jsonl"),
            "control_requests": str(maps / "control_requests.json"),
            "module_index": str(maps / "module_index.json"),
        },
    }


def build_all(run_id: str, roots: Dict[str, Path], classification: Dict[str, Any],
              corpus: Dict[str, Dict[str, Any]], profile: Dict[str, Any],
              only_modules: Optional[List[str]] = None) -> Dict[str, Any]:
    converter = adapter.load_converter()
    adapter.install_converter_shims(converter, corpus)
    modules = classification["code_containers"]
    if only_modules:
        wanted = set(only_modules)
        modules = [m for m in modules if m in wanted]
    results: Dict[str, Dict[str, Any]] = {}
    failures: List[Dict[str, Any]] = []
    started = time.time()
    for index, module in enumerate(modules, 1):
        role = adapter.module_role(module, classification)
        fmt = adapter.module_format(profile, module)
        out_dir = roots["converted"] / "bundles" / module[:-4]
        try:
            results[module] = adapter.build_one(converter, module, out_dir,
                                                roots["converted"], role, run_id, fmt)
        except Exception as exc:
            failures.append({
                "module": module,
                "role": role,
                "error": type(exc).__name__,
                "detail": str(exc)[:400],
                "trace": traceback.format_exc(limit=2)[-800:],
            })
        if index % 40 == 0 or index == len(modules):
            print("build %d/%d" % (index, len(modules)), flush=True)
    elapsed = time.time() - started
    payload = {
        "schema": "ot-bulk-build-results/1",
        "run_id": run_id,
        "attempted": len(modules),
        "built": len(results),
        "failed": len(failures),
        "elapsed_seconds": round(elapsed, 3),
        "results": results,
        "failures": failures,
    }
    write_json(roots["evidence"] / "build_results.json", payload)
    return payload


def batch_manifest(run_id: str, roots: Dict[str, Path], classification: Dict[str, Any],
                   manifest: Dict[str, Any], profile: Dict[str, Any], corpus: Dict[str, Dict[str, Any]],
                   build: Dict[str, Any], scan: Dict[str, Any], catalog: Dict[str, Any],
                   resource_summary: Dict[str, Any], gaps: Dict[str, Any]) -> Dict[str, Any]:
    modules = []
    source_bytes_by_module = {entry["module"]: entry["source_ref"]["bytes"]
                              for entry in manifest["code_containers"]}
    for module in classification["code_containers"]:
        built = build["results"].get(module)
        index = scan["module_index"].get(module, {})
        role = adapter.module_role(module, classification)
        row = {
            "module": module,
            "role": role,
            "format": adapter.module_format(profile, module),
            "source_sha256": index.get("sha256"),
            "source_bytes": source_bytes_by_module.get(module),
            "bundle_id": built.get("bundle_id") if built else None,
            "bundle": built.get("bundle_path") if built else None,
            "bundle_sha256": built.get("bundle_sha256") if built else None,
            "bundle_bytes": built.get("bundle_bytes") if built else None,
            "contract_sha256": built.get("contract_sha256") if built else None,
            "metadata_source": built.get("metadata_source") if built else None,
            "source_map_rows": index.get("instructions"),
            "source_map_sha256": index.get("rows_sha256"),
            "native_sites": index.get("native_sites"),
            "text_sites": index.get("text_sites"),
            "h1_static": index.get("h1_static"),
            "h1_dynamic": index.get("h1_dynamic"),
            "h0": index.get("h0"),
            "h2": index.get("h2"),
            "unknown_operands": index.get("unknown_operands"),
            "status": "built" if built else "failed",
        }
        modules.append(row)
    source_bytes = sum(entry["source_ref"]["bytes"] for entry in manifest["code_containers"])
    payload = {
        "schema": "ot-bulk-batch-manifest/1",
        "run_id": run_id,
        "generated_at_unix": int(time.time()),
        "roots": {key: str(value) for key, value in roots.items()},
        "source": {
            "root": str(adapter.SOURCE),
            "manifest": str(adapter.PROFILE / "source_manifest.json"),
            "manifest_sha256": sha_file(adapter.PROFILE / "source_manifest.json"),
            "profile": str(adapter.PROFILE / "version_profile.json"),
            "profile_sha256": sha_file(adapter.PROFILE / "version_profile.json"),
            "ir_manifest": str(adapter.IR / "manifest.json"),
            "ir_manifest_sha256": sha_file(adapter.IR / "manifest.json"),
            "converter": str(adapter.CONVERTER),
            "converter_sha256": sha_file(adapter.CONVERTER),
            "corpus": str(adapter.CORPUS),
            "corpus_sha256": sha_file(adapter.CORPUS),
            "declared_files": manifest.get("counts", {}).get("all_files"),
            "code_containers": manifest.get("counts", {}).get("code_containers"),
            "declarations": manifest.get("counts", {}).get("declarations"),
            "source_bytes": source_bytes,
        },
        "denominators": classification["counts"],
        "build": {
            "attempted": build["attempted"],
            "built": build["built"],
            "failed": build["failed"],
            "elapsed_seconds": build["elapsed_seconds"],
            "by_role": {
                "scene": sum(1 for row in modules if row["role"] == "scene" and row["status"] == "built"),
                "library": sum(1 for row in modules if row["role"] == "library" and row["status"] == "built"),
                "system": sum(1 for row in modules if row["role"] == "system" and row["status"] == "built"),
            },
        },
        "catalog": {
            **catalog["catalog"]["counts"],
            "json": catalog["catalog_path"],
            "tjs": catalog["catalog_tjs"],
        },
        "source_map": {
            "instructions": scan["totals"]["instructions"],
            "native_sites": scan["totals"]["native_sites"],
            "text_sites": scan["totals"]["text_sites"],
            "control_targets": scan["totals"]["control_targets"],
            "unknown_operands": scan["totals"]["unknown_operands"],
            "null_control_slots": scan["totals"]["null_control_slots"],
            "files": scan["paths"],
        },
        "resources": {
            "manifest": str(roots["h"] / "resource_manifest.json"),
            "counts": resource_summary.get("counts"),
        },
        "support_gaps": {
            "manifest": str(roots["h"] / "support_gaps.json"),
            "denominators": gaps.get("denominators"),
        },
        "modules": modules,
        "failures": build["failures"],
        "limitations": [
            "bundle compatibility is proven against the existing 40D s01_02a bundle and its 18/18 run; full-route play is not claimed",
            "static request graph covers h1 scene requests; state=2/3 requests remain dynamic except the observed EyeCatch key",
            "unknown native handlers still throw at the real call site; this batch does not patch the runtime",
            "resource payloads are indexed/mapped, not copied; only existing candidate exports are referenced",
            "no human audio/visual acceptance and no Win7/Win10 run in this batch",
        ],
    }
    write_json(roots["h"] / "batch_manifest.json", payload)
    write_json(roots["evidence"] / "batch_manifest.json", payload)
    return payload


def delivery_manifest(run_id: str, roots: Dict[str, Path], h_root: Path) -> Dict[str, Any]:
    files: List[Dict[str, Any]] = []
    h_names = ["ot_bulk_pipeline.py", "ot_bulk_adapter.py", "ot_bulk_resource_map.py",
               "verify_ot_bulk.py", "run_bulk.cmd", "README.md", "batch_manifest.json",
               "resource_manifest.json", "support_gaps.json", "verification.json",
               "integration.patch", "delivery_manifest.json"]
    for name in h_names:
        path = h_root / name
        if not path.is_file():
            files.append({"path": str(path), "kind": "h", "missing": True})
            continue
        if name == "delivery_manifest.json":
            files.append({"path": str(path), "kind": "h", "self": True,
                          "sha256": None, "bytes": path.stat().st_size})
            continue
        files.append({"path": str(path), "kind": "h", "sha256": sha_file(path),
                      "bytes": path.stat().st_size})
    h_evidence = h_root / "evidence"
    if h_evidence.is_dir():
        for path in sorted(h_evidence.rglob("*")):
            if not path.is_file():
                continue
            files.append({
                "path": str(path),
                "kind": "h-evidence",
                "relative": str(path.relative_to(h_root)).replace("\\", "/"),
                "sha256": sha_file(path),
                "bytes": path.stat().st_size,
            })
    for key in ("converted", "maps", "evidence", "verify"):
        root = roots[key]
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            files.append({
                "path": str(path),
                "kind": key,
                "relative": str(path.relative_to(root)).replace("\\", "/"),
                "sha256": sha_file(path),
                "bytes": path.stat().st_size,
            })
    payload = {
        "schema": "ot-bulk-delivery-manifest/1",
        "run_id": run_id,
        "generated_at_unix": int(time.time()),
        "counts": {
            "files": len(files),
            "h": sum(1 for f in files if f.get("kind") == "h"),
            "h_evidence": sum(1 for f in files if f.get("kind") == "h-evidence"),
            "converted": sum(1 for f in files if f.get("kind") == "converted"),
            "maps": sum(1 for f in files if f.get("kind") == "maps"),
            "evidence": sum(1 for f in files if f.get("kind") == "evidence"),
            "verify": sum(1 for f in files if f.get("kind") == "verify"),
            "total_bytes": sum(int(f.get("bytes") or 0) for f in files),
        },
        "files": files,
        "note": "delivery_manifest.json is self-excluded from its own SHA-256 field",
    }
    write_json(h_root / "delivery_manifest.json", payload)
    return payload


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="OT full-corpus bulk pipeline")
    parser.add_argument("--run-id", default="ot-bulk-20261101-01")
    parser.add_argument("--out-root", type=Path, default=D_DEFAULT)
    parser.add_argument("--h-root", type=Path, default=H_DEFAULT)
    parser.add_argument("--modules", default=None,
                        help="comma-separated module subset for a controlled debug run")
    parser.add_argument("--reuse", action="store_true",
                        help="continue the same run from build_results/module_index; never overwrites bundles")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--skip-scan", action="store_true")
    parser.add_argument("--skip-resource", action="store_true")
    parser.add_argument("--skip-verify", action="store_true")
    args = parser.parse_args(argv)
    run_id = args.run_id
    roots = prepare_roots(run_id, args.out_root, args.h_root, args.reuse)
    manifest = adapter.load_manifest()
    profile = adapter.load_profile()
    corpus = adapter.load_corpus_meta()
    classification = adapter.classify(manifest, corpus)
    handlers = adapter.load_handler_meta()
    only = [x.strip() for x in args.modules.split(",") if x.strip()] if args.modules else None
    plan = {
        "schema": "ot-bulk-plan/1",
        "run_id": run_id,
        "roots": {key: str(value) for key, value in roots.items()},
        "source": {
            "manifest_sha256": sha_file(adapter.PROFILE / "source_manifest.json"),
            "profile_sha256": sha_file(adapter.PROFILE / "version_profile.json"),
            "ir_manifest_sha256": sha_file(adapter.IR / "manifest.json"),
            "converter_sha256": sha_file(adapter.CONVERTER),
            "corpus_sha256": sha_file(adapter.CORPUS),
        },
        "classification": classification["counts"],
        "only_modules": only,
        "policy": {
            "reuse": ["413-file structure", "lossless IR", "SOB loader", "ot_version_adapter.py", "shared VM"],
            "not_done": ["no re-unpack", "no new parser/IR/VM", "no runtime core write", "no Git"],
        },
    }
    write_json(roots["evidence"] / "plan.json", plan)
    build_file = roots["evidence"] / "build_results.json"
    if not args.skip_build:
        if args.reuse and build_file.is_file():
            build = adapter.read_json(build_file)
            print("reuse build_results: %d built / %d failed" % (build["built"], build["failed"]), flush=True)
        else:
            build = build_all(run_id, roots, classification, corpus, profile, only)
    else:
        build = adapter.read_json(build_file)
    if build["failed"]:
        print("build failures: %d" % build["failed"], flush=True)
    if not args.skip_scan:
        if args.reuse and (roots["maps"] / "module_index.json").is_file():
            scan = load_scan(roots["maps"])
            print("reuse module_index: %d instructions" % scan["totals"]["instructions"], flush=True)
        else:
            scan = adapter.scan_ir(roots["maps"], manifest, profile, classification, handlers)
    else:
        if not args.reuse:
            raise SystemExit("--skip-scan requires --reuse with an existing module_index")
        scan = load_scan(roots["maps"])
        print("reuse module_index (skip-scan): %d instructions" % scan["totals"]["instructions"], flush=True)
    write_json(roots["evidence"] / "scan_summary.json", {
        "totals": scan.get("totals"),
        "paths": scan.get("paths"),
    })
    resource_summary: Dict[str, Any] = {}
    if not args.skip_resource:
        if args.reuse and (roots["h"] / "resource_manifest.json").is_file():
            resource_summary = adapter.read_json(roots["h"] / "resource_manifest.json")
            print("reuse resource_manifest", flush=True)
        else:
            resources.main(roots["maps"], roots["h"] / "resource_manifest.json")
            resource_summary = adapter.read_json(roots["h"] / "resource_manifest.json")
    elif (roots["h"] / "resource_manifest.json").is_file():
        resource_summary = adapter.read_json(roots["h"] / "resource_manifest.json")
    catalog = adapter.build_catalog(roots["converted"], classification, scan,
                                    build["results"], corpus, run_id)
    gaps = adapter.build_support_gaps(roots["maps"], scan, handlers, classification)
    write_json(roots["h"] / "support_gaps.json", gaps)
    write_json(roots["evidence"] / "support_gaps.json", gaps)
    batch = batch_manifest(run_id, roots, classification, manifest, profile, corpus,
                           build, scan, catalog, resource_summary, gaps)
    print(json.dumps({"run_id": run_id, "built": build["built"], "failed": build["failed"],
                      "catalog_entries": catalog["catalog"]["counts"]["entries"],
                      "unknown_handler_vas": gaps["denominators"]["unknown_handler_vas"],
                      "resource_status": resource_summary.get("counts", {}).get("status")},
                     ensure_ascii=False), flush=True)
    if not args.skip_verify:
        try:
            import verify_ot_bulk
            result = verify_ot_bulk.verify_run(run_id, args.out_root, args.h_root)
            print(json.dumps({"verify_passed": result.get("passed"),
                              "checks": result.get("summary")}, ensure_ascii=False), flush=True)
        except Exception as exc:
            print("verify failed to run: %s: %s" % (type(exc).__name__, exc), flush=True)
    delivery_manifest(run_id, roots, args.h_root)
    print("delivery_manifest written", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
