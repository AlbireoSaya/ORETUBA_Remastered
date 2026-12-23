#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Self-check for the OT bulk run.

One meaningful check over the full 413-file set: denominators, bundle/source
integrity, source-map reconciliation against the existing IR, catalog
addressability, resource status separation and one representative consumer
equivalence with the already verified 40D bundle.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ot_bulk_adapter as adapter  # noqa: E402

D_DEFAULT = adapter.D_ROOT
H_DEFAULT = HERE


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def check(checks: List[Dict[str, Any]], name: str, passed: bool, detail: Any = None) -> None:
    checks.append({"name": name, "passed": bool(passed), "detail": detail})


def relocate_checksum(loader, container: Dict[str, Any], base: int, funcbase: int,
                      vectors: List[List[int]]) -> Dict[str, Any]:
    header = container["header"]
    body = container["data"][header:header + container["se"]]
    out, trace = loader.relocate_buffer(body, container["maps"], container["ss"],
                                        base, funcbase, vectors)
    return {
        "checksum32": sum(out) & 0xFFFFFFFF,
        "sha256": adapter.sha_bytes(bytes(out)),
        "bytes": len(out),
        "relocations": len(trace),
    }


def verify_run(run_id: str, out_root: Optional[Path] = None,
               h_root: Optional[Path] = None) -> Dict[str, Any]:
    out_root = Path(out_root or D_DEFAULT)
    h_root = Path(h_root or H_DEFAULT)
    converted = out_root / "converted" / run_id
    maps = out_root / "maps" / run_id
    evidence = out_root / "evidence" / run_id
    verify_dir = out_root / "verify-run" / run_id
    verify_dir.mkdir(parents=True, exist_ok=True)
    checks: List[Dict[str, Any]] = []
    facts: Dict[str, Any] = {}
    started = time.time()

    manifest_path = h_root / "batch_manifest.json"
    catalog_path = converted / "ot_bulk_scene_catalog.json"
    gaps_path = h_root / "support_gaps.json"
    resource_path = h_root / "resource_manifest.json"
    build_path = evidence / "build_results.json"
    index_path = maps / "module_index.json"
    for path in (manifest_path, catalog_path, gaps_path, resource_path, build_path, index_path):
        if not path.is_file():
            check(checks, "input_present:" + path.name, False, str(path))
            result = {"schema": "ot-bulk-verification/1", "run_id": run_id,
                      "passed": False, "checks": checks, "generated_at_unix": int(time.time())}
            adapter.write_json(h_root / "verification.json", result)
            return result
    batch = load(manifest_path)
    catalog = load(catalog_path)
    gaps = load(gaps_path)
    resource = load(resource_path)
    build = load(build_path)
    index = load(index_path)

    # 1. denominators
    counts = batch["denominators"]
    check(checks, "denominator_files_413", counts["files"] == 413, counts)
    check(checks, "denominator_code_412", counts["code_containers"] == 412, counts)
    check(checks, "denominator_declaration_1", counts["declarations"] == 1, counts)
    check(checks, "denominator_story_388", counts["story"] == 388, counts)
    check(checks, "denominator_system_24", counts["system"] == 24, counts)
    check(checks, "denominator_story_plus_system",
          counts["story"] + counts["system"] == counts["code_containers"], counts)
    check(checks, "build_all_412", build["attempted"] == 412 and build["built"] == 412
          and build["failed"] == 0, {"attempted": build["attempted"],
                                     "built": build["built"], "failed": build["failed"]})

    # 2. catalog addressability
    cat = catalog["counts"]
    check(checks, "catalog_entries_389", cat["entries"] == 389, cat)
    check(checks, "catalog_scene_requests_387", cat["scene_requests"] == 387, cat)
    check(checks, "catalog_story_modules_388", cat["story_modules"] == 388, cat)
    check(checks, "catalog_story_bundles_388", cat["story_modules_with_bundle"] == 388, cat)
    check(checks, "catalog_system_bundles_24", cat["system_modules_with_bundle"] == 24, cat)
    check(checks, "catalog_no_hash_collision", cat["hash_collisions"] == 0, cat)
    check(checks, "catalog_unresolved_2", cat["unresolved"] == 2, cat)
    hashes: Dict[str, str] = {}
    bad_entries: List[Dict[str, Any]] = []
    for key, entry in catalog["entries"].items():
        if key == "entry":
            continue
        if key != str(entry["request_hash"]):
            bad_entries.append({"key": key, "reason": "hash_key_mismatch"})
            continue
        if adapter.request_hash(entry["request"]) != int(key):
            bad_entries.append({"key": key, "reason": "request_hash_mismatch"})
        if key in hashes and hashes[key] != entry["request"]:
            bad_entries.append({"key": key, "reason": "duplicate_hash"})
        hashes[key] = entry["request"]
        bundle = converted / entry["bundle"]
        if not bundle.is_file():
            bad_entries.append({"key": key, "reason": "bundle_missing"})

    check(checks, "catalog_entries_addressable", not bad_entries, bad_entries[:10])
    story_modules = {row["module"] for row in batch["modules"] if row["role"] == "scene"}
    by_module = set(catalog["by_module"])
    check(checks, "catalog_covers_all_story_modules", story_modules <= by_module,
          sorted(story_modules - by_module)[:10])
    entry = catalog["entries"].get("entry", {})
    check(checks, "catalog_entry_s00_00", entry.get("module") == "s00_00.sob",
          entry)
    eye = catalog["entries"].get("9548934", {})
    check(checks, "catalog_observed_eyecatch", eye.get("module") == "eyecatch.sob"
          and eye.get("request") == "EyeCatch", eye)
    check(checks, "catalog_unresolved_dynamic",
          all(row.get("status") == "blocked_dynamic_target" for row in catalog["unresolved"]),
          catalog["unresolved"])

    # 3. bundle + contract integrity, relocation recomputation for all 412
    converter = adapter.load_converter()
    loader = converter.load_loader(adapter.TOOLS / "lucifen_sob_loader.py")
    registration = load(adapter.IR / "registration.json")
    native_vector = [int(row["handler_va"]) for row in registration["vector"]]
    decl_bytes = (adapter.SOURCE / "user_var.sob").read_bytes()
    declaration = loader.parse_sob1(decl_bytes)
    bound = loader.bind_sob1(declaration, converter.BASES["variable"], converter.BASES["array"])
    variable_addresses = [int(v) for v in bound["variable_addresses"]]
    symbols = [converter.BASES["symbol"], converter.BASES["symbol"] + 4,
               converter.BASES["symbol"] + 8]
    vectors = [variable_addresses, native_vector, symbols]
    func_container = loader.parse_container((adapter.SOURCE / "func_lib.sob").read_bytes(),
                                            "func_lib.sob")
    func_expected = relocate_checksum(loader, func_container, converter.BASES["func"],
                                      converter.BASES["func"], vectors)
    decl_expected = {
        "checksum32": sum(bytes(bound["data"])) & 0xFFFFFFFF,
        "sha256": adapter.sha_bytes(bytes(bound["data"])),
        "bytes": len(bytes(bound["data"])),
    }
    by_module = {row["module"]: row for row in batch["modules"]}
    bad_bundles: List[Dict[str, Any]] = []
    bad_contracts: List[Dict[str, Any]] = []
    for module, row in by_module.items():
        bundle = converted / "bundles" / module[:-4] / "ot_bundle.tjs"
        contract_path = converted / "bundles" / module[:-4] / "ot_contract.json"
        if not bundle.is_file() or not contract_path.is_file():
            bad_bundles.append({"module": module, "reason": "missing"})
            continue
        text = bundle.read_text(encoding="utf-8")
        if "var OTK10Bundle2 =" not in text or "global.OTK10BulkBundleId" not in text:
            bad_bundles.append({"module": module, "reason": "shape"})
        if adapter.sha_file(bundle) != row.get("bundle_sha256"):
            bad_bundles.append({"module": module, "reason": "sha"})
        contract = load(contract_path)
        source_ref = contract.get("source", {}).get("rechecked", {}).get("scene", {})
        if source_ref.get("sha256") != row.get("source_sha256"):
            bad_contracts.append({"module": module, "reason": "source_sha"})
        expected = contract.get("expected_runtime_checks", {})
        scene_container = loader.parse_container((adapter.SOURCE / module).read_bytes(), module)
        scene_expected = relocate_checksum(loader, scene_container, converter.BASES["module"],
                                           converter.BASES["func"], vectors)
        if expected.get("module_relocation") != scene_expected:
            bad_contracts.append({"module": module, "reason": "scene_relocation"})
        if expected.get("func_lib_relocation") != func_expected:
            bad_contracts.append({"module": module, "reason": "func_relocation"})
        if expected.get("declaration") != decl_expected:
            bad_contracts.append({"module": module, "reason": "declaration"})
        if expected.get("native_vector_count") != len(native_vector):
            bad_contracts.append({"module": module, "reason": "native_vector"})
    check(checks, "bundles_present_and_valid_412", not bad_bundles, bad_bundles[:10])
    check(checks, "contracts_relocation_412", not bad_contracts, bad_contracts[:10])
    facts["relocation_recomputed"] = len(by_module)

    # 4. source-map reconciliation against the existing IR
    sm_path = maps / "source_map.jsonl"
    ir_path = adapter.IR / "instructions.jsonl"
    module_set = set(by_module)
    per_module: Dict[str, Dict[str, Any]] = {}
    mismatches: List[Dict[str, Any]] = []
    hashers: Dict[str, Any] = {}
    total_sm = 0
    with sm_path.open("r", encoding="utf-8") as sm, ir_path.open("r", encoding="utf-8") as ir:
        sm_line = sm.readline()
        for ir_line in ir:
            if '"module":"' not in ir_line:
                continue
            ir_row = json.loads(ir_line)
            module = ir_row.get("module")
            if module not in module_set:
                continue
            if not sm_line:
                mismatches.append({"module": module, "reason": "source_map_truncated"})
                break
            sm_row = json.loads(sm_line)
            total_sm += 1
            if (sm_row.get("m"), sm_row.get("co"), sm_row.get("op"), sm_row.get("fo")) != (
                    module, ir_row.get("codeoffset"), ir_row.get("op"), ir_row.get("fileoffset")):
                mismatches.append({"module": module, "co": ir_row.get("codeoffset"),
                                   "reason": "row_mismatch"})
                if len(mismatches) > 20:
                    break
            bucket = per_module.setdefault(module, {"rows": 0, "op": {}})
            bucket["rows"] += 1
            bucket["op"][str(ir_row.get("op"))] = bucket["op"].get(str(ir_row.get("op")), 0) + 1
            if module not in hashers:
                hashers[module] = __import__("hashlib").sha256()
            hashers[module].update(sm_line.rstrip("\n").encode("utf-8"))
            sm_line = sm.readline()
        extra = sm.readline()
        if extra:
            mismatches.append({"reason": "source_map_extra_rows"})
    check(checks, "source_map_row_count_1050830", total_sm == 1050830, total_sm)
    check(checks, "source_map_ir_row_identity", not mismatches, mismatches[:10])
    bad_index = []
    for module, bucket in per_module.items():
        idx = index["modules"].get(module)
        if idx is None or idx.get("instructions") != bucket["rows"]:
            bad_index.append({"module": module, "reason": "row_count"})
        elif idx.get("rows_sha256") != hashers[module].hexdigest():
            bad_index.append({"module": module, "reason": "rows_sha"})
    check(checks, "source_map_module_index_412", len(per_module) == 412 and not bad_index,
          {"modules": len(per_module), "bad": bad_index[:10]})
    totals = index["totals"]
    check(checks, "source_map_unknown_preserved", totals["unknown_operands"] == 6860
          and totals["null_control_slots"] == 3, totals)
    check(checks, "source_map_controls", totals["control_targets"] == 186267
          and totals["unresolved_targets"] == 0, totals)
    facts["source_map"] = totals

    # 5. representative consumer equivalence with the already verified 40D bundle
    reference = (D_DEFAULT.parent / "dispatch-20261031-node5-ot-scene2-continuity"
                 / "candidate" / "game" / "ot_scene2_bundle.tjs")
    batch_bundle = converted / "bundles" / "s01_02a" / "ot_bundle.tjs"
    core_equal = False
    reference_core_sha = None
    batch_core_sha = None
    if reference.is_file() and batch_bundle.is_file():
        def core(path: Path) -> str:
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("var OTK10Bundle2 = "):
                    return line
            return ""
        a = core(batch_bundle)
        b = core(reference)
        core_equal = bool(a) and a == b
        batch_core_sha = adapter.sha_bytes(a.encode("utf-8"))
        reference_core_sha = adapter.sha_bytes(b.encode("utf-8"))
    check(checks, "representative_40d_bundle_core_equal", core_equal,
          {"batch_core_sha256": batch_core_sha, "reference_core_sha256": reference_core_sha,
           "reference": str(reference)})
    ref_log = (D_DEFAULT.parent / "dispatch-20261031-node5-ot-scene2-continuity"
               / "evidence" / "final_normal_s2b" / "console.stdout.txt")
    ref_line = None
    if ref_log.is_file():
        for line in ref_log.read_text(encoding="utf-8", errors="replace").splitlines():
            if "SCENE_REQUEST" in line and "hash=1757736023" in line:
                ref_line = line.strip()[-180:]
                break
    check(checks, "representative_40d_request_observed", ref_line is not None, ref_line)
    facts["reference"] = {
        "bundle": str(reference),
        "bundle_sha256": adapter.sha_file(reference) if reference.is_file() else None,
        "log": str(ref_log),
        "log_sha256": adapter.sha_file(ref_log) if ref_log.is_file() else None,
        "request_line": ref_line,
        "not_rerun": "40D 18/18 evidence reused; this batch did not rerun the old matrix",
    }

    # 6. resource status separation and no-copy policy
    rcounts = resource["counts"]
    check(checks, "resource_no_payload_copy", resource["no_copy_policy"]["payload_extracted"] is False
          and resource["no_copy_policy"]["assets_copied"] == 0, resource["no_copy_policy"])
    check(checks, "resource_existing_exports_reused",
          rcounts["referenced_existing_exports"] >= 200, rcounts)
    detail = load(Path(resource["detail"]))
    bad_res = []
    for row in detail["static_refs"] + detail["numeric_refs"] + detail["voice_refs"]:
        status = row.get("status")
        if status in ("exported", "archive_entry"):
            if not row.get("archive") or not row.get("entry"):
                bad_res.append({"status": status, "reason": "missing_archive_entry"})
            if status == "exported":
                ex = row.get("existing_export") or {}
                if not ex.get("exists") or not Path(ex.get("path", "")).is_file():
                    bad_res.append({"status": status, "reason": "export_missing"})
        if status == "archive_missing" and row.get("archive") and row.get("entry"):
            bad_res.append({"status": status, "reason": "contradictory_entry"})
    for row in detail.get("existing_export_map", []):
        if row.get("status") == "resolved" and (not row.get("archive") or not row.get("entry")):
            bad_res.append({"status": "existing_export_map", "reason": "missing_entry"})
    check(checks, "resource_status_separation", not bad_res, bad_res[:10])
    check(checks, "resource_export_cache_mapped",
          rcounts.get("existing_export_map_resolved", 0) >= 480, rcounts)
    check(checks, "resource_dynamic_patterns_recorded",
          rcounts["status"].get("dynamic_pattern", 0) > 0, rcounts["status"])
    facts["resources"] = rcounts

    # 7. unknown handling at the real call site
    bridge = adapter.NODE6 / "ot_scene_bridge.tjs"
    bridge_text = bridge.read_text(encoding="utf-8", errors="replace") if bridge.is_file() else ""
    check(checks, "unknown_native_throws_at_callsite",
          "OTK10_NATIVE_UNRESOLVED" in bridge_text, {"bridge": str(bridge)})
    check(checks, "catalog_has_no_catch_all",
          all(entry.get("module") for entry in catalog["entries"].values()), None)
    check(checks, "support_gap_unknown_handlers_recorded",
          gaps["denominators"]["unknown_handler_vas"] > 0, gaps["denominators"])

    passed = all(row["passed"] for row in checks)
    result = {
        "schema": "ot-bulk-verification/1",
        "run_id": run_id,
        "generated_at_unix": int(time.time()),
        "elapsed_seconds": round(time.time() - started, 3),
        "passed": passed,
        "summary": {
            "checks": len(checks),
            "passed": sum(1 for row in checks if row["passed"]),
            "failed": sum(1 for row in checks if not row["passed"]),
        },
        "checks": checks,
        "facts": facts,
        "limitations": [
            "static bundle/catalog integrity only; no full-route play or human AV",
            "40D 18/18 evidence is reused for the representative s01_02a consumer; not rerun",
            "state=2/3 dynamic requests remain unresolved except the observed EyeCatch key",
            "Win7/Win10 not run; only existing local evidence is referenced",
        ],
    }
    adapter.write_json(h_root / "verification.json", result)
    adapter.write_json(verify_dir / "verification.json", result)
    adapter.write_json(evidence / "verification.json", result)
    return result


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Verify an OT bulk run")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--out-root", type=Path, default=D_DEFAULT)
    parser.add_argument("--h-root", type=Path, default=H_DEFAULT)
    args = parser.parse_args()
    result = verify_run(args.run_id, args.out_root, args.h_root)
    print(json.dumps({"run_id": args.run_id, "passed": result["passed"],
                      "summary": result["summary"]}, ensure_ascii=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
