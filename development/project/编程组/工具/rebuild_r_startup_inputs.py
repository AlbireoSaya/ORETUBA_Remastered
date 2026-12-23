#!/usr/bin/env python3
"""Rebuild the current R startup inputs from formal modules and local inputs.

This stages only the manifest load-order TJS files. Original inputs and
observed snapshots remain local; no game executable, runtime, or GUI is used.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[4]
G = Path(__file__).resolve().parents[1]
R = G / "原作忠实层" / "R"
TOOLS = G / "工具"
TASK_H = ROOT / "子代理工作区" / "ISSUE-20261011-02" / "dispatch-20261102-thread115-startup-rebuild"
OUTPUT_ROOT = TASK_H / "output" / "rebuild-20261102-02"
GAME_OUT = OUTPUT_ROOT / "game"
GENERATED_OUT = OUTPUT_ROOT / "generated"
CLEAN_SOURCE = TASK_H / "clean-source" / "rebuild-20261102-02" / "modules"

MODULE_MANIFEST = R / "module-manifest-cross-source-control12.json"
BOOT_SEED = Path(
    r"D:\E盘暂存\codex借用\子代理工作区\ISSUE-20261011-02\dispatch-20261101-node3-r-first-scene-remaining-family\candidate\game\k09_boot.tjs"
)
CANDIDATE_GAME = BOOT_SEED.parent

APP_CONFIG_INPUT = (
    ROOT
    / "子代理工作区"
    / "ISSUE-20261011-02"
    / "dispatch-20261029-evening"
    / "system-app-config-provider-safe-facts.json"
)
ORIGINAL_PE = ROOT / "备份" / "我们没有翅膀R-安装介质" / "SET_UP" / "ORETUBAR.EXE"
SOB_SOURCE_DIR = ROOT / "工程" / "我们没有翅膀R" / "语料" / "R版SCRIPT"
COLD_SOURCE = SOB_SOURCE_DIR / "user_var.sob"
NATIVE_REGISTRY = (
    ROOT
    / "子代理工作区"
    / "ISSUE-20261011-02"
    / "r-native"
    / "r-registration-order-verification.json"
)
RUNTIME_SNAPSHOT = ROOT / "临时" / "v2-20261027" / "rbank-snapshot01" / "capture.json"
SPARSE_BUNDLE = ROOT / "临时" / "r-source-player-20261026-07"
SPARSE_LEDGER = (
    ROOT
    / "子代理工作区"
    / "ISSUE-20261011-02"
    / "r-local-return-and-conditional-20261019"
    / "d173-d164-record-source-ledger-root02"
    / "record_events.jsonl"
)
SPARSE_CAPTURE = Path(
    r"D:\E盘暂存\codex借用\临时\ISSUE-20261011-02\diagnostic-d164-night-original-20261025-01\events"
)
BATCH_MANIFEST = Path(
    r"D:\E盘暂存\codex借用\子代理工作区\ISSUE-20261011-02\dispatch-20261031-node3-r-batch-script-expansion\batch-candidates\full-418b\batch_manifest.json"
)

INPUT_CONTRACT = TASK_H / "input-contract.json"
COMMAND_RECORD = TASK_H / "rebuild-command.json"
PRODUCTION_RECEIPT = TASK_H / "production-receipt.json"
PRODUCTION_RECEIPT_05 = TASK_H / "production-receipt-05.json"
SOURCE_INVENTORY = TASK_H / "clean-source" / "module-inventory.json"

EXPECTED_GENERATED = {
    "r_scene_sparse_initial_memory.tjs": "observed_partial_scene_state",
    "cold_declaration_bank_data.tjs": "local_original_sob_declaration_stage_only",
    "r_scene_declared_native_slots_data.tjs": "static_constructor_order_not_runtime_vector",
    "r_runtime_result_bank_data.tjs": "observed_partial_snapshot_not_title_initial",
    "r_scene_bundle_catalog.tjs": "existing_418_manifest_metadata_only",
    "r_scene_system_sob_data.tjs": "local_original_sob_hex_provider_data",
    "system_app_config_observed_data.generated.tjs": "observed_sample_not_title_initial",
    "app_initial_data_f34.generated.tjs": "optional_pe_derived_sidecar",
}


class RebuildError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def file_info(path: Path) -> dict[str, Any]:
    resolved = path.resolve(strict=True)
    if not resolved.is_file():
        raise RebuildError("expected local input file: " + str(resolved))
    return {"path": str(resolved), "bytes": resolved.stat().st_size, "sha256": sha256_file(resolved)}


def directory_info(path: Path, suffix: str) -> dict[str, Any]:
    resolved = path.resolve(strict=True)
    if not resolved.is_dir():
        raise RebuildError("expected local input directory: " + str(resolved))
    files = sorted(
        (item for item in resolved.iterdir() if item.is_file() and item.suffix.lower() == suffix.lower()),
        key=lambda item: item.name.casefold(),
    )
    rows = [
        {
            "name_sha256": hashlib.sha256(item.name.encode("utf-8")).hexdigest(),
            "bytes": item.stat().st_size,
            "sha256": sha256_file(item),
        }
        for item in files
    ]
    canonical = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {
        "path": str(resolved),
        "file_suffix": suffix,
        "file_count": len(files),
        "inventory_sha256": hashlib.sha256(canonical).hexdigest(),
    }


def write_json_new(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
    except FileExistsError as exc:
        raise RebuildError("refusing to overwrite existing history: " + str(path)) from exc


def write_json_current(path: Path, value: Any) -> None:
    temp = path.with_name(path.name + ".refresh-tmp")
    try:
        with temp.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temp, path)
    except FileExistsError as exc:
        raise RebuildError("refusing to overwrite existing refresh temporary: " + str(temp)) from exc


def write_bytes_new(path: Path, value: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as handle:
            handle.write(value)
    except FileExistsError as exc:
        raise RebuildError("refusing to overwrite existing output: " + str(path)) from exc


def copy_verified(source: Path, target: Path) -> dict[str, Any]:
    source = source.resolve(strict=True)
    if not source.is_file():
        raise RebuildError("module source is not a file: " + str(source))
    if target.exists():
        raise RebuildError("refusing to overwrite staged output: " + str(target))
    before = sha256_file(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    after = sha256_file(source)
    copied = sha256_file(target)
    if before != after or copied != before:
        raise RebuildError("source changed during isolated copy: " + source.name)
    return {"path": str(source), "bytes": target.stat().st_size, "sha256": copied}


def stage_or_verify(source: Path, target: Path) -> dict[str, Any]:
    source = source.resolve(strict=True)
    if target.exists():
        if not target.is_file() or sha256_file(source) != sha256_file(target):
            raise RebuildError("existing staged file differs from its source: " + str(target))
        return {"path": str(source), "bytes": target.stat().st_size, "sha256": sha256_file(target)}
    return copy_verified(source, target)


def run_script(script: Path, arguments: Iterable[str], commands: list[dict[str, Any]]) -> None:
    script = script.resolve(strict=True)
    argv = [sys.executable, str(script), *[str(item) for item in arguments]]
    completed = subprocess.run(argv, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    commands.append(
        {
            "script": str(script),
            "script_sha256": sha256_file(script),
            "argv": argv,
            "exit_code": completed.returncode,
        }
    )
    if completed.returncode != 0:
        raise RebuildError("local generator failed: " + script.name + " exit=" + str(completed.returncode))


def load_module(script: Path, module_name: str) -> Any:
    spec = importlib.util.spec_from_file_location(module_name, script)
    if spec is None or spec.loader is None:
        raise RebuildError("cannot load formal generator module: " + script.name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def generate_system_sob_data(target: Path) -> dict[str, Any]:
    exporter_path = TOOLS / "export_r_system_sob.py"
    exporter = load_module(exporter_path, "_r_system_sob_export_for_startup_rebuild")
    loader_path = TOOLS / "lucifen_sob_loader.py"
    reference = exporter.load_reference(loader_path)
    inputs = sorted(
        (item for item in SOB_SOURCE_DIR.iterdir() if item.is_file() and item.suffix.lower() == ".sob"),
        key=lambda item: item.name.casefold(),
    )
    if len(inputs) != 23:
        raise RebuildError("system-SOB source set changed; expected the recorded 23 local inputs")
    entries: list[dict[str, Any]] = []
    for item in inputs:
        try:
            entries.append(exporter.parse_one(reference, item, item.read_bytes()))
        except Exception as exc:
            raise RebuildError("system-SOB source parse failed: " + type(exc).__name__) from None
    rendered = exporter.render_data_tjs(entries)
    if exporter.TJS_DATA_NAME != target.name:
        raise RebuildError("system-SOB exporter target name changed")
    write_bytes_new(target, rendered.encode("utf-8"))
    info = file_info(target)
    return {
        "path": info["path"],
        "bytes": info["bytes"],
        "sha256": info["sha256"],
        "input_file_count": len(inputs),
        "input_inventory_sha256": directory_info(SOB_SOURCE_DIR, ".sob")["inventory_sha256"],
        "generator": str(exporter_path.resolve()),
        "generator_sha256": sha256_file(exporter_path),
        "mode": "reused parse_one/render_data_tjs API; no raw source copies emitted",
    }


def resolve_manifest_source(manifest_path: Path, raw: str) -> Path:
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = manifest_path.parent / candidate
    return candidate.resolve()


def refresh_manifest_source_copy() -> int:
    receipt = json.loads(PRODUCTION_RECEIPT.read_text(encoding="utf-8"))
    input_contract = json.loads(INPUT_CONTRACT.read_text(encoding="utf-8"))
    command_record = json.loads(COMMAND_RECORD.read_text(encoding="utf-8"))
    module_inventory = json.loads(SOURCE_INVENTORY.read_text(encoding="utf-8"))
    old_receipt_sha256 = sha256_file(PRODUCTION_RECEIPT)
    old_manifest_sha256 = receipt["consumer_inputs"]["module_manifest_sha256"]
    manifest = json.loads(MODULE_MANIFEST.read_text(encoding="utf-8"))
    load_order = manifest.get("load_order")
    if not isinstance(load_order, list) or len(load_order) != receipt["load_order_count"]:
        raise RebuildError("manifest source-copy refresh found a changed load-order length")

    boot_path = GAME_OUT / "k09_boot.tjs"
    boot_text = boot_path.read_text(encoding="utf-8")
    boot_match = re.search(r"var K09BuildModules\s*=\s*\[(.*?)\];", boot_text, flags=re.S)
    if boot_match is None or re.findall(r"'([^']+)'", boot_match.group(1)) != load_order:
        raise RebuildError("manifest source-copy refresh cannot reuse boot with a changed load order")

    entry_by_target = {item.get("target"): item for item in manifest.get("entries", []) if isinstance(item, dict)}
    generated = receipt["generated_targets"]
    formal = {row["target"]: row for row in module_inventory["formal_sources"]}
    source_rows: list[dict[str, Any]] = []
    for target in load_order:
        entry = entry_by_target.get(target)
        raw_pointer = entry.get("source") if isinstance(entry, dict) else None
        if target in generated:
            source = Path(generated[target]["generated_source_path"]).resolve(strict=True)
            kind = "generated-local"
            staged = GAME_OUT / target
        else:
            source = (R / target).resolve(strict=True)
            kind = "formal-R"
            staged = GAME_OUT / target
            clean_copy = CLEAN_SOURCE / target
            if not clean_copy.is_file() or sha256_file(clean_copy) != sha256_file(source):
                raise RebuildError("formal source snapshot differs during manifest source-copy refresh: " + target)

        if not staged.is_file() or sha256_file(staged) != sha256_file(source):
            raise RebuildError("assembled module differs from its current source during refresh: " + target)
        resolved_pointer = resolve_manifest_source(MODULE_MANIFEST, raw_pointer) if isinstance(raw_pointer, str) and raw_pointer else None
        if resolved_pointer is not None and resolved_pointer != source:
            raise RebuildError("manifest source pointer differs from assembled source during refresh: " + target)
        if target not in generated and target not in formal:
            raise RebuildError("formal source inventory lacks current load-order target: " + target)
        source_rows.append({
            "target": target,
            "kind": kind,
            "manifest_source": raw_pointer,
            "resolved_source_path": str(source),
            "sha256": sha256_file(source),
        })

    manifest_hash = sha256_file(MODULE_MANIFEST)
    current_boot = Path(receipt["candidate_byte_comparison"]["candidate_game_path"]) / "k09_boot.tjs"
    consumer_boot = file_info(current_boot)
    rebuilt_boot = file_info(boot_path)
    previous_snapshot = receipt.get("pre_manifest_source_copy_refresh")
    if previous_snapshot is None:
        previous_snapshot = {
            "receipt_sha256": old_receipt_sha256,
            "manifest_sha256": old_manifest_sha256,
            "consumer_inputs": receipt.get("consumer_inputs"),
            "candidate_byte_comparison_before_owner_deployment": receipt.get("candidate_byte_comparison"),
        }
        receipt["pre_manifest_source_copy_refresh"] = previous_snapshot

    input_contract["inputs"]["module_manifest"] = {
        **file_info(MODULE_MANIFEST),
        "load_order_count": len(load_order),
    }
    input_contract["manifest_source_copy"] = {
        "manifest_sha256": manifest_hash,
        "load_order_count": len(load_order),
        "verified_loaded_source_count": len(source_rows),
        "sources": source_rows,
        "reused_existing_assembled_files": True,
        "generator_reexecution": False,
    }
    input_contract["consumer_boot"] = consumer_boot
    input_contract["rebuilt_boot"] = rebuilt_boot
    input_contract["generators"]["rebuild_r_startup_inputs.py"] = file_info(Path(__file__))
    input_contract["generators"]["templates/r_scene_sparse_initial_memory.tjs"] = file_info(
        TOOLS / "templates" / "r_scene_sparse_initial_memory.tjs"
    )

    module_inventory["module_manifest_sha256"] = manifest_hash
    module_inventory["manifest_source_copy"] = {
        "verified_loaded_source_count": len(source_rows),
        "sources": source_rows,
        "consumer_boot": consumer_boot,
        "rebuilt_boot": rebuilt_boot,
    }

    command_record["source_manifest_sha256"] = manifest_hash
    command_record["refreshed_boot_sha256"] = rebuilt_boot["sha256"]
    command_record["entrypoint_sha256"] = sha256_file(Path(__file__))
    command_record["manifest_source_copy_refresh"] = {
        "command": [sys.executable, str(Path(__file__).resolve()), "--refresh-manifest-source-copy"],
        "previous_manifest_sha256": old_manifest_sha256,
        "current_manifest_sha256": manifest_hash,
        "load_order_count": len(load_order),
        "verified_loaded_source_count": len(source_rows),
        "generator_reexecution": False,
        "consumer_boot_path": consumer_boot["path"],
        "consumer_boot_sha256": consumer_boot["sha256"],
        "rebuilt_boot_path": rebuilt_boot["path"],
        "rebuilt_boot_sha256": rebuilt_boot["sha256"],
    }

    receipt["consumer_inputs"]["module_manifest_path"] = str(MODULE_MANIFEST.resolve())
    receipt["consumer_inputs"]["module_manifest_sha256"] = manifest_hash
    receipt["consumer_inputs"]["k09_boot_path"] = consumer_boot["path"]
    receipt["consumer_inputs"]["k09_boot_sha256"] = consumer_boot["sha256"]
    receipt["consumer_inputs"]["load_order_count"] = len(load_order)
    receipt["rebuilt_outputs"] = {"k09_boot_path": rebuilt_boot["path"], "k09_boot_sha256": rebuilt_boot["sha256"]}
    receipt["candidate_byte_comparison"]["phase"] = "pre-Apeiria-thread-110-deployment snapshot"
    receipt["candidate_byte_comparison"]["not_current_after_deployment"] = True
    receipt["source_copy_refresh"] = {
        "manifest_sha256": manifest_hash,
        "verified_loaded_source_count": len(source_rows),
        "generator_reexecution": False,
        "consumer_boot": consumer_boot,
        "rebuilt_boot": rebuilt_boot,
    }

    write_json_current(INPUT_CONTRACT, input_contract)
    write_json_current(SOURCE_INVENTORY, module_inventory)
    write_json_current(COMMAND_RECORD, command_record)
    write_json_current(PRODUCTION_RECEIPT, receipt)
    return 0


def write_consumer_snapshot(consumer_boot: Path = BOOT_SEED) -> int:
    """Append the current manifest/boot pair without changing rebuild history."""
    manifest_path = MODULE_MANIFEST.resolve(strict=True)
    boot_path = consumer_boot.resolve(strict=True)
    source_receipt_path = PRODUCTION_RECEIPT_05.resolve(strict=True)
    source_receipt = json.loads(source_receipt_path.read_text(encoding="utf-8"))
    if source_receipt.get("schema") != "r-startup-rebuild-production-receipt/1":
        raise RebuildError("consumer snapshot source is not a production receipt")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    load_order = manifest.get("load_order")
    if (not isinstance(load_order, list) or not load_order
            or any(not isinstance(item, str) or not item for item in load_order)
            or len(load_order) != len(set(load_order))):
        raise RebuildError("consumer snapshot manifest load_order is invalid")

    boot_text = boot_path.read_text(encoding="utf-8")
    boot_match = re.search(r"var K09BuildModules\s*=\s*\[(.*?)\];", boot_text, flags=re.S)
    if boot_match is None or re.findall(r"'([^']+)'", boot_match.group(1)) != load_order:
        raise RebuildError("consumer snapshot boot module list differs from the current manifest")

    manifest_hash = sha256_file(manifest_path)
    boot_hash = sha256_file(boot_path)
    consumer_inputs = {
        "module_manifest_path": str(manifest_path),
        "module_manifest_sha256": manifest_hash,
        "k09_boot_path": str(boot_path),
        "k09_boot_sha256": boot_hash,
        "load_order_count": len(load_order),
    }
    source_receipt = {
        "path": str(source_receipt_path),
        "sha256": sha256_file(source_receipt_path),
    }
    snapshot = {
        "schema": "r-startup-rebuild-consumer-snapshot/1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "runtime_status": "not_run",
        "gui_status": "not_run",
        "rni_status": "not_run",
        "source_production_receipt": source_receipt,
        "consumer_inputs": consumer_inputs,
        "producer": file_info(Path(__file__)),
        "scope": "current consumer hash pair only; no generators, module copy, or runtime execution",
    }
    output = TASK_H / "consumer-receipts" / (manifest_hash + ".json")
    if output.exists():
        existing = json.loads(output.read_text(encoding="utf-8"))
        if (existing.get("schema") == snapshot["schema"]
                and existing.get("consumer_inputs") == consumer_inputs
                and existing.get("source_production_receipt") == source_receipt):
            print("CONSUMER_SNAPSHOT_PATH=" + str(output.resolve()))
            print("CONSUMER_SNAPSHOT_SHA256=" + sha256_file(output))
            print("CONSUMER_SNAPSHOT_STATUS=already_present_same_inputs")
            return 0
        raise RebuildError("consumer snapshot path already exists with different inputs: " + str(output))

    write_json_new(output, snapshot)
    print("CONSUMER_SNAPSHOT_PATH=" + str(output.resolve()))
    print("CONSUMER_SNAPSHOT_SHA256=" + sha256_file(output))
    print("CONSUMER_SNAPSHOT_STATUS=created")
    return 0


def main() -> int:
    if sys.argv[1:] == ["--refresh-manifest-source-copy"]:
        return refresh_manifest_source_copy()
    if sys.argv[1:] == ["--write-consumer-snapshot"]:
        return write_consumer_snapshot()
    if (len(sys.argv) == 4 and sys.argv[1] == "--write-consumer-snapshot"
            and sys.argv[2] == "--consumer-boot"):
        return write_consumer_snapshot(Path(sys.argv[3]))
    if sys.argv[1:]:
        raise RebuildError("unsupported command-line arguments; consumer snapshot accepts --consumer-boot PATH")
    for required in (MODULE_MANIFEST, BOOT_SEED, APP_CONFIG_INPUT, ORIGINAL_PE, COLD_SOURCE,
                     NATIVE_REGISTRY, RUNTIME_SNAPSHOT, SPARSE_LEDGER, BATCH_MANIFEST):
        if not required.exists():
            raise RebuildError("required input missing: " + str(required))
    if not SPARSE_BUNDLE.is_dir() or not SPARSE_CAPTURE.is_dir() or not SOB_SOURCE_DIR.is_dir():
        raise RebuildError("required local input directory missing")
    for reserved in (INPUT_CONTRACT, COMMAND_RECORD, PRODUCTION_RECEIPT, SOURCE_INVENTORY):
        if reserved.exists():
            raise RebuildError("refusing to overwrite existing output/history: " + str(reserved))

    resume_build = OUTPUT_ROOT.exists()
    if resume_build:
        if not GENERATED_OUT.is_dir() or not GAME_OUT.is_dir() or not CLEAN_SOURCE.is_dir():
            raise RebuildError("existing partial output is not resumable; preserving it without overwrite")
    elif CLEAN_SOURCE.exists():
        raise RebuildError("refusing to reuse pre-existing clean-source snapshot: " + str(CLEAN_SOURCE))

    manifest_before = sha256_file(MODULE_MANIFEST)
    manifest = json.loads(MODULE_MANIFEST.read_text(encoding="utf-8"))
    load_order = manifest.get("load_order")
    entries = manifest.get("entries")
    if not isinstance(load_order, list) or not load_order or not all(isinstance(item, str) for item in load_order):
        raise RebuildError("canonical module manifest has no valid load_order")
    if not isinstance(entries, list):
        raise RebuildError("canonical module manifest has no entries array")
    entry_by_target = {item.get("target"): item for item in entries if isinstance(item, dict)}

    output_parent = OUTPUT_ROOT.parent
    output_parent.mkdir(parents=True, exist_ok=True)
    if not resume_build:
        OUTPUT_ROOT.mkdir(exist_ok=False)
        (OUTPUT_ROOT / "generated").mkdir()
        GAME_OUT.mkdir()
        CLEAN_SOURCE.mkdir(parents=True)

    sparse_out = GENERATED_OUT / "sparse"
    cold_out = GENERATED_OUT / "cold"
    slots_out = GENERATED_OUT / "native_slots"
    runtime_out = GENERATED_OUT / "runtime_result"
    for path in (sparse_out, cold_out, slots_out, runtime_out):
        path.parent.mkdir(parents=True, exist_ok=True)

    catalog_out = GENERATED_OUT / "bundle_catalog" / "r_scene_bundle_catalog.tjs"
    app_config_out = GENERATED_OUT / "app_config" / "system_app_config_observed_data.generated.tjs"
    app_initial_out = GENERATED_OUT / "app_initial_data" / "app_initial_data_f34.generated.tjs"
    system_sob_out = GENERATED_OUT / "system_sob" / "r_scene_system_sob_data.tjs"
    for path in (catalog_out, app_config_out, app_initial_out, system_sob_out):
        path.parent.mkdir(parents=True, exist_ok=True)

    commands: list[dict[str, Any]] = []
    if resume_build:
        generated_sources = {
            "r_scene_sparse_initial_memory.tjs": sparse_out / "r_scene_sparse_initial_memory.tjs",
            "cold_declaration_bank_data.tjs": cold_out / "cold_declaration_bank_data.tjs",
            "r_scene_declared_native_slots_data.tjs": slots_out / "r_scene_declared_native_slots_data.tjs",
            "r_runtime_result_bank_data.tjs": runtime_out / "r_runtime_result_bank_data.tjs",
            "r_scene_bundle_catalog.tjs": catalog_out,
            "r_scene_system_sob_data.tjs": system_sob_out,
            "system_app_config_observed_data.generated.tjs": app_config_out,
            "app_initial_data_f34.generated.tjs": app_initial_out,
        }
        for source in generated_sources.values():
            if not source.is_file():
                raise RebuildError("partial output lacks a prior generated target; preserving it without overwrite: " + str(source))
        prior_generator_commands = [
            ("build_r_scene_initial_state.py", ["--bundle", SPARSE_BUNDLE, "--ledger", SPARSE_LEDGER, "--capture", SPARSE_CAPTURE, "--out", sparse_out, "--workspace", ROOT, "--json"]),
            ("build_r_cold_declaration_bank.py", ["--source", COLD_SOURCE, "--out", cold_out, "--workspace", ROOT, "--loader", TOOLS / "lucifen_sob_loader.py", "--expect-declaration-count", "768"]),
            ("build_r_declared_native_slots.py", ["--registry", NATIVE_REGISTRY, "--exe", ORIGINAL_PE, "--out", slots_out]),
            ("capture_r_result_bank.py", ["--snapshot", RUNTIME_SNAPSHOT, "--out", runtime_out]),
            ("r_scene_bundle_registry_catalog.py", ["--manifest", BATCH_MANIFEST, "--out", catalog_out]),
            ("export_r_system_app_config_data.py", [APP_CONFIG_INPUT, "--out", app_config_out]),
            ("prepare_r_app_initial_data.py", ["--pe", ORIGINAL_PE, "--out", app_initial_out]),
        ]
        for name, arguments in prior_generator_commands:
            path = TOOLS / name
            commands.append({
                "script": str(path.resolve()),
                "script_sha256": sha256_file(path),
                "argv": [sys.executable, str(path.resolve()), *[str(item) for item in arguments]],
                "status": "completed_before_resumable_source-copy_failure",
                "evidence": "the previous invocation reached module-copy validation; every earlier run_script call raises on nonzero exit",
            })
        commands.append({
            "script": str((TOOLS / "export_r_system_sob.py").resolve()),
            "script_sha256": sha256_file(TOOLS / "export_r_system_sob.py"),
            "method": "load_reference + parse_one for 23 local .sob files + render_data_tjs",
            "output": str(system_sob_out.resolve()),
            "status": "completed_before_resumable_source-copy_failure",
            "evidence": "the previous invocation reached module-copy validation after this API returned and the generated target was staged",
        })
        sob_info = file_info(system_sob_out)
        system_sob_info = {
            **sob_info,
            "input_file_count": 23,
            "input_inventory_sha256": directory_info(SOB_SOURCE_DIR, ".sob")["inventory_sha256"],
            "generator": str((TOOLS / "export_r_system_sob.py").resolve()),
            "generator_sha256": sha256_file(TOOLS / "export_r_system_sob.py"),
            "mode": "reused parse_one/render_data_tjs API; no raw source copies emitted",
        }
    else:
        run_script(
            TOOLS / "build_r_scene_initial_state.py",
            ["--bundle", SPARSE_BUNDLE, "--ledger", SPARSE_LEDGER, "--capture", SPARSE_CAPTURE,
             "--out", sparse_out, "--workspace", ROOT, "--json"],
            commands,
        )
        run_script(
            TOOLS / "build_r_cold_declaration_bank.py",
            ["--source", COLD_SOURCE, "--out", cold_out, "--workspace", ROOT,
             "--loader", TOOLS / "lucifen_sob_loader.py", "--expect-declaration-count", "768"],
            commands,
        )
        run_script(
            TOOLS / "build_r_declared_native_slots.py",
            ["--registry", NATIVE_REGISTRY, "--exe", ORIGINAL_PE, "--out", slots_out],
            commands,
        )
        run_script(
            TOOLS / "capture_r_result_bank.py",
            ["--snapshot", RUNTIME_SNAPSHOT, "--out", runtime_out],
            commands,
        )
        run_script(
            TOOLS / "r_scene_bundle_registry_catalog.py",
            ["--manifest", BATCH_MANIFEST, "--out", catalog_out],
            commands,
        )
        run_script(
            TOOLS / "export_r_system_app_config_data.py",
            [APP_CONFIG_INPUT, "--out", app_config_out],
            commands,
        )
        run_script(
            TOOLS / "prepare_r_app_initial_data.py",
            ["--pe", ORIGINAL_PE, "--out", app_initial_out],
            commands,
        )
        system_sob_info = generate_system_sob_data(system_sob_out)
        generated_sources = {
            "r_scene_sparse_initial_memory.tjs": sparse_out / "r_scene_sparse_initial_memory.tjs",
            "cold_declaration_bank_data.tjs": cold_out / "cold_declaration_bank_data.tjs",
            "r_scene_declared_native_slots_data.tjs": slots_out / "r_scene_declared_native_slots_data.tjs",
            "r_runtime_result_bank_data.tjs": runtime_out / "r_runtime_result_bank_data.tjs",
            "r_scene_bundle_catalog.tjs": catalog_out,
            "r_scene_system_sob_data.tjs": system_sob_out,
            "system_app_config_observed_data.generated.tjs": app_config_out,
            "app_initial_data_f34.generated.tjs": app_initial_out,
        }

    generated_sources = {
        "r_scene_sparse_initial_memory.tjs": sparse_out / "r_scene_sparse_initial_memory.tjs",
        "cold_declaration_bank_data.tjs": cold_out / "cold_declaration_bank_data.tjs",
        "r_scene_declared_native_slots_data.tjs": slots_out / "r_scene_declared_native_slots_data.tjs",
        "r_runtime_result_bank_data.tjs": runtime_out / "r_runtime_result_bank_data.tjs",
        "r_scene_bundle_catalog.tjs": catalog_out,
        "r_scene_system_sob_data.tjs": system_sob_out,
        "system_app_config_observed_data.generated.tjs": app_config_out,
        "app_initial_data_f34.generated.tjs": app_initial_out,
    }
    generated_info: dict[str, dict[str, Any]] = {}
    for target, source in generated_sources.items():
        info = stage_or_verify(source, GAME_OUT / target)
        generated_info[target] = {
            **info,
            "kind": EXPECTED_GENERATED[target],
            "generated_source_path": str(source.resolve()),
        }

    source_rows: list[dict[str, Any]] = []
    copied_names: set[str] = set()
    for target in load_order:
        if target in copied_names:
            continue
        copied_names.add(target)
        if target in generated_info:
            continue
        source = R / target
        if not source.is_file():
            entry = entry_by_target.get(target)
            raw = entry.get("source") if isinstance(entry, dict) else None
            resolved = resolve_manifest_source(MODULE_MANIFEST, raw) if isinstance(raw, str) and raw else None
            if resolved is None or not resolved.is_file() or R not in resolved.parents:
                raise RebuildError("loaded module lacks a formal R source or local generation recipe: " + target)
            source = resolved
        copied = stage_or_verify(source, CLEAN_SOURCE / target)
        output_copy = stage_or_verify(source, GAME_OUT / target)
        if copied["sha256"] != output_copy["sha256"]:
            raise RebuildError("isolated source and game module differ: " + target)
        source_rows.append({"target": target, **copied})

        entry = entry_by_target.get(target)
        if isinstance(entry, dict) and isinstance(entry.get("source"), str):
            pointer = resolve_manifest_source(MODULE_MANIFEST, entry["source"])
            if pointer != source.resolve():
                raise RebuildError("manifest source pointer does not resolve to formal R target: " + target)

    stage_or_verify(BOOT_SEED, GAME_OUT / "k09_boot.tjs")
    run_script(
        TOOLS / "build_first_scene_product_session.py",
        ["refresh-k09-boot", "--workspace", ROOT, "--candidate-game", GAME_OUT,
         "--module-manifest", MODULE_MANIFEST],
        commands,
    )

    boot_path = GAME_OUT / "k09_boot.tjs"
    boot_text = boot_path.read_text(encoding="utf-8")
    boot_match = re.search(r"var K09BuildModules\s*=\s*\[(.*?)\];", boot_text, flags=re.S)
    if boot_match is None:
        raise RebuildError("refreshed boot has no K09BuildModules array")
    boot_order = re.findall(r"'([^']+)'", boot_match.group(1))
    if boot_order != load_order:
        raise RebuildError("refreshed boot module order differs from canonical manifest")
    if sha256_file(MODULE_MANIFEST) != manifest_before:
        raise RebuildError("canonical module manifest changed during rebuild")

    module_inventory = {
        "schema": "r-startup-clean-source-module-inventory/1",
        "module_manifest_path": str(MODULE_MANIFEST.resolve()),
        "module_manifest_sha256": manifest_before,
        "load_order_count": len(load_order),
        "formal_source_count": len(source_rows),
        "formal_sources": source_rows,
        "generated_targets": generated_info,
        "boot_seed": file_info(BOOT_SEED),
        "boot_output": file_info(boot_path),
    }
    write_json_new(SOURCE_INVENTORY, module_inventory)

    candidate_comparison: dict[str, Any] = {"candidate_game_path": str(CANDIDATE_GAME), "matches": 0,
                                            "mismatches": [], "missing": []}
    for target in [*dict.fromkeys(load_order), "k09_boot.tjs", "app_initial_data_f34.generated.tjs"]:
        output = GAME_OUT / target
        candidate = CANDIDATE_GAME / target
        if not candidate.is_file():
            candidate_comparison["missing"].append(target)
            continue
        out_hash = sha256_file(output)
        candidate_hash = sha256_file(candidate)
        if out_hash == candidate_hash:
            candidate_comparison["matches"] += 1
        else:
            candidate_comparison["mismatches"].append(
                {"target": target, "rebuilt_sha256": out_hash, "candidate_sha256": candidate_hash}
            )

    inputs = {
        "module_manifest": {**file_info(MODULE_MANIFEST), "load_order_count": len(load_order)},
        "boot_seed": file_info(BOOT_SEED),
        "observed_app_config_sample": file_info(APP_CONFIG_INPUT),
        "original_pe": file_info(ORIGINAL_PE),
        "user_var_sob": file_info(COLD_SOURCE),
        "native_registry": file_info(NATIVE_REGISTRY),
        "runtime_observed_snapshot": file_info(RUNTIME_SNAPSHOT),
        "sparse_scene_bundle_manifest": file_info(SPARSE_BUNDLE / "manifest.json"),
        "sparse_record_ledger": file_info(SPARSE_LEDGER),
        "sparse_observed_capture_events": directory_info(SPARSE_CAPTURE, ".jsonl"),
        "existing_418_batch_manifest": file_info(BATCH_MANIFEST),
        "system_sob_local_original_inputs": directory_info(SOB_SOURCE_DIR, ".sob"),
    }
    generators = {}
    for name in (
        "build_r_scene_initial_state.py", "build_r_cold_declaration_bank.py",
        "build_r_declared_native_slots.py", "capture_r_result_bank.py",
        "r_scene_bundle_registry_catalog.py", "export_r_system_app_config_data.py",
        "prepare_r_app_initial_data.py", "export_r_system_sob.py",
        "build_first_scene_product_session.py", "lucifen_sob_loader.py",
    ):
        path = TOOLS / name
        generators[name] = file_info(path)

    input_contract = {
        "schema": "r-startup-input-contract/1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "repository_root": str(ROOT),
        "formal_module_root": str(R),
        "inputs": inputs,
        "generated_targets": generated_info,
        "generators": generators,
        "provenance_rules": {
            "system_app_config_observed_data.generated.tjs": "observed sample only; not original title initial state",
            "cold_declaration_bank_data.tjs": "original SOB declaration data only; declaration stage is not a full cold boot",
            "r_runtime_result_bank_data.tjs": "observed_partial snapshot; not title initial state",
            "r_scene_sparse_initial_memory.tjs": "observed_partial scene snapshot; unknown bytes remain unknown",
            "r_scene_declared_native_slots_data.tjs": "static constructor-order table; runtime vector remains unobserved",
            "app_initial_data_f34.generated.tjs": "optional single PE-derived sidecar; not a complete initial-state model",
            "r_scene_bundle_catalog.tjs": "metadata generated from the already existing 418/418 manifest; no bundle re-export",
            "r_scene_system_sob_data.tjs": "hex payload generated locally from 23 original SOB inputs; excluded from Git and external reporting",
        },
    }
    write_json_new(INPUT_CONTRACT, input_contract)

    command_record = {
        "schema": "r-startup-rebuild-command/1",
        "entrypoint": str(Path(__file__).resolve()),
        "argv": [sys.executable, str(Path(__file__).resolve())],
        "working_directory": str(ROOT),
        "python_version": sys.version.split()[0],
        "generator_commands": commands,
        "source_manifest_sha256": manifest_before,
        "refreshed_boot_sha256": sha256_file(boot_path),
        "load_order_count": len(load_order),
        "prior_attempts": [
            {
                "output_root": str((TASK_H / "output" / "rebuild-20261102-01").resolve()),
                "status": "partial_failed_preserved",
                "failed_generator": "export_r_system_app_config_data.py",
                "exit_code": 2,
                "input_schema_correction": "use system-app-config-provider-safe-facts.json (formal exporter contract), not runtime samples.json (g0/g1/g2 observation shape)",
            },
            {
                "status": "preflight_stopped_before_generation",
                "reason": "first attempt had already created an empty clean-source/modules directory; this run uses a versioned clean-source subtree and preserves the empty directory",
            },
            {
                "output_root": str(OUTPUT_ROOT.resolve()),
                "status": "generators_completed_then_source-copy_stopped_preserved",
                "failed_target": "r_scene_cold_declaration_bank.tjs",
                "reason": "manifest source pointer referenced an older H copy; formal R and D candidate matched each other, and thread 110 has since canonicalized the eight stale pointers to formal R basenames",
            },
        ],
    }
    write_json_new(COMMAND_RECORD, command_record)

    receipt = {
        "schema": "r-startup-rebuild-production-receipt/1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "rebuild_status": "local_module_rebuild_complete",
        "runtime_status": "not_run",
        "gui_status": "not_run",
        "rni_status": "not_run",
        "source_inventory_path": str(SOURCE_INVENTORY.resolve()),
        "input_contract_path": str(INPUT_CONTRACT.resolve()),
        "rebuild_command_path": str(COMMAND_RECORD.resolve()),
        "output_game_path": str(GAME_OUT.resolve()),
        "formal_source_module_count": len(source_rows),
        "generated_target_count": len(generated_info),
        "load_order_count": len(load_order),
        "consumer_inputs": {
            "module_manifest_path": str(MODULE_MANIFEST.resolve()),
            "module_manifest_sha256": manifest_before,
            "k09_boot_path": str(boot_path.resolve()),
            "k09_boot_sha256": sha256_file(boot_path),
            "load_order_count": len(load_order),
        },
        "candidate_byte_comparison": candidate_comparison,
        "generated_targets": generated_info,
        "limitations": [
            "This is a source/input rebuild and boot refresh, not a game, RNI, GUI, or runtime pass.",
            "The profile seed is the existing generated K09 boot; its profile inputs remain owned by the existing builder flow.",
            "Observed and declaration-stage data are labelled by provenance and are not asserted to be the original full initial state.",
        ],
    }
    write_json_new(PRODUCTION_RECEIPT, receipt)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RebuildError as exc:
        print("R_STARTUP_REBUILD_BLOCKED:" + str(exc), file=sys.stderr)
        raise SystemExit(2)
