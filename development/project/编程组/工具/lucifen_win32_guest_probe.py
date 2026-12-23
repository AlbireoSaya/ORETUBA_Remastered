#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run the frozen OT H532 null-second-pointer case as an x86 Unicorn guest."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
from typing import Any


TOOLS = Path(__file__).resolve().parent
REVERSE = TOOLS.parent / "逆向引擎"
for _path in (TOOLS, REVERSE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

DEFAULT_RUNTIME = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread169-ot-family208\runtime"
)
DEFAULT_CASE = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread172-ot-family510\resume-luna\evidence\probe-172.json"
)
DEFAULT_OUTPUT = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread182-win32-guest-reuse\evidence\h532-frozen-case-182-rerun.json"
)

TARGET_INDEX = 532
TARGET_VA = 0x0041FE60
TARGET_CASE = "h532.null_second_pointer_returns_0"
SCRATCH = 0x03000000
SCRATCH_SIZE = 0x10000
STACK_LIMIT = 0x02000000
STACK_BASE = 0x02010000
STACK_POINTER = 0x02008000
RETURN_SENTINEL = 0x0200F000
EXPECTED_EXE_SHA256 = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"
EXPECTED_MAPPED_PE_SHA256 = "35bea2d7f38aae21b82c7a3759e9ae35412f1aa03507d4b6e5028bfb72636733"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load_frozen_case(case_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    report = json.loads(case_path.read_text(encoding="utf-8-sig"))
    source_identity = report["source_identity"]
    cases = report["component_cases"]["cases"]
    case = next((row for row in cases if row.get("case") == TARGET_CASE), None)
    if case is None:
        raise ValueError(f"frozen case {TARGET_CASE!r} is absent")
    if case.get("handler_index") != TARGET_INDEX or int(case["handler_va"], 16) != TARGET_VA:
        raise ValueError("frozen case does not target the registered H532 address")
    if case.get("payload_words_u32") != [50332160, 0] or case.get("expected_eax_u32") != 0:
        raise ValueError("frozen H532 case parameters differ from the authorized case")
    return source_identity, case


def _configure_runtime(runtime: Path):
    runtime = runtime.resolve(strict=True)
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    library_dir = runtime / "unicorn" / "lib"
    dll_cookie = None
    if os.name == "nt":
        if not library_dir.is_dir():
            raise FileNotFoundError(f"Unicorn library directory not found: {library_dir}")
        os.environ["LIBUNICORN_PATH"] = str(library_dir)
        if hasattr(os, "add_dll_directory"):
            dll_cookie = os.add_dll_directory(str(library_dir))
    return runtime, library_dir, dll_cookie


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unicorn-runtime", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--case-file", type=Path, default=DEFAULT_CASE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--source", type=Path, help="optional source PE override; SHA must still match the frozen source")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    runtime, library_dir, dll_cookie = _configure_runtime(args.unicorn_runtime)

    from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_MODE_32, UC_PROT_ALL, Uc, __version__
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP

    from lucifen_cdecl_probe import invoke_cdecl
    from lucifen_vm_micro import map_pe
    from pe_min import PE
    from lucifen_win32_guest import install_win32_x86_thread_abi

    case_path = args.case_file.resolve(strict=True)
    frozen_source, frozen_case = _load_frozen_case(case_path)
    source_path = (args.source or Path(frozen_source["original_exe"])).resolve(strict=True)
    source_before = _sha256_file(source_path)
    expected_source = frozen_source.get("original_exe_sha256_expected", EXPECTED_EXE_SHA256)
    if expected_source != EXPECTED_EXE_SHA256 or source_before != EXPECTED_EXE_SHA256:
        raise ValueError("source PE SHA-256 does not match the frozen OT source")

    pe = PE(str(source_path))
    if pe.machine != 0x014C or pe.magic != 0x010B:
        raise ValueError("source PE is not x86 PE32")
    uc = map_pe(pe)
    uc.mem_map(SCRATCH, SCRATCH_SIZE, UC_PROT_ALL)
    payload_words = frozen_case["payload_words_u32"]
    uc.mem_write(SCRATCH, struct.pack("<2I", *payload_words))
    abi = install_win32_x86_thread_abi(
        uc,
        stack_limit=STACK_LIMIT,
        stack_base=STACK_BASE,
    )

    teb_before = bytes(uc.mem_read(abi["teb_base"], abi["teb_size"]))
    payload_before = bytes(uc.mem_read(SCRATCH, 8))
    mapped_pe_before = _sha256(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    if mapped_pe_before != EXPECTED_MAPPED_PE_SHA256:
        raise ValueError("mapped PE image hash differs from the frozen H532 probe")

    trace: list[int] = []
    writes: list[dict[str, Any]] = []

    def on_code(_uc, address, _size, _user_data):
        trace.append(address)

    def on_write(_uc, _access, address, size, value, _user_data):
        mask = (1 << (8 * size)) - 1
        writes.append({
            "eip": _uc.reg_read(UC_X86_REG_EIP),
            "address": address,
            "size": size,
            "value": value & mask,
        })

    uc.hook_add(UC_HOOK_CODE, on_code)
    uc.hook_add(UC_HOOK_MEM_WRITE, on_write)
    error = None
    eax = None
    try:
        # Match the existing 172 probe: one cdecl argument points at its two-word payload.
        eax = invoke_cdecl(uc, TARGET_VA, [SCRATCH])
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"

    teb_after = bytes(uc.mem_read(abi["teb_base"], abi["teb_size"]))
    payload_after = bytes(uc.mem_read(SCRATCH, 8))
    mapped_pe_after = _sha256(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    source_after = _sha256_file(source_path)
    teb_write_events = [event for event in writes if event["address"] == abi["teb_base"]]
    outside_expected_regions = [
        event for event in writes
        if not (
            STACK_LIMIT <= event["address"]
            and event["address"] + event["size"] <= STACK_BASE
        ) and not (
            event["address"] == abi["teb_base"] and event["size"] == 4
        )
    ]

    trace_set = set(trace)
    branch_index = trace.index(0x0041FE8D) if 0x0041FE8D in trace else -1
    null_branch_taken = (
        branch_index >= 0
        and branch_index + 1 < len(trace)
        and trace[branch_index + 1] == 0x0041FE8F
        and 0x0041FEA0 not in trace_set
    )
    expected_seh_path = all(address in trace_set for address in (0x0041FE6A, 0x0041FE71, 0x0041FE92))
    no_constructor_or_allocator = not any(address in trace_set for address in (0x00457E60, 0x004DB99D))
    fs0_before = struct.unpack_from("<I", teb_before, 0)[0]
    fs0_after = struct.unpack_from("<I", teb_after, 0)[0]
    teb_writes_restored = len(teb_write_events) == 2 and teb_write_events[-1]["value"] == 0xFFFFFFFF
    eip_after = uc.reg_read(UC_X86_REG_EIP)
    esp_after = uc.reg_read(UC_X86_REG_ESP)
    eax_after = None if eax is None else eax & 0xFFFFFFFF

    checks = {
        "cdecl_return_checked": error is None and eip_after == RETURN_SENTINEL and esp_after == STACK_POINTER + 4,
        "return_value_matches_frozen_case": eax_after == frozen_case["expected_eax_u32"],
        "seh_read_install_restore_path_reached": expected_seh_path,
        "null_second_pointer_branch_reached": null_branch_taken,
        "constructor_and_allocator_not_entered": no_constructor_or_allocator,
        "teb_restored_after_seh_epilogue": teb_before == teb_after and fs0_before == 0xFFFFFFFF and fs0_after == 0xFFFFFFFF and teb_writes_restored,
        "payload_unchanged": payload_before == payload_after,
        "mapped_pe_unchanged": mapped_pe_before == mapped_pe_after,
        "original_source_unchanged": source_before == source_after,
        "guest_writes_limited_to_stack_and_teb_fs0": not outside_expected_regions,
    }
    passed = error is None and all(checks.values())
    result = {
        "schema": "apeiria.ot182.win32-guest-h532-evidence/1",
        "thread": "Apeiria thread 182",
        "issue": "ISSUE-20261011-02-original-fidelity",
        "status": "pass_null_second_pointer_branch" if passed else "failed",
        "passed": passed,
        "baseline": {
            "case": frozen_case["case"],
            "previous_error": frozen_case.get("error"),
            "previous_status": "failed_before_null_branch_due_to_unmapped_FS_0",
        },
        "runtime": {
            "python": sys.version.split()[0],
            "python_executable": sys.executable,
            "unicorn_version": __version__,
            "unicorn_runtime": str(runtime),
            "unicorn_library_dir": str(library_dir),
            "dll_directory_registered": dll_cookie is not None,
        },
        "source": {
            "original_exe": str(source_path),
            "sha256_before": source_before,
            "sha256_after": source_after,
            "host_launched": False,
            "original_dll_loaded_by_host": False,
            "executed_only_as_unicorn_guest": True,
        },
        "frozen_input": {
            "evidence_file": str(case_path),
            "case": frozen_case["case"],
            "handler_index": TARGET_INDEX,
            "handler_va": f"0x{TARGET_VA:08X}",
            "payload_words_u32": payload_words,
            "cdecl_arguments_u32": [SCRATCH],
            "expected_eax_u32": frozen_case["expected_eax_u32"],
            "mapped_pe_sha256_frozen": EXPECTED_MAPPED_PE_SHA256,
            "mapped_pe_sha256_before": mapped_pe_before,
            "mapped_pe_sha256_after": mapped_pe_after,
        },
        "thread_abi": {
            "model": "minimal mapped 32-bit NT_TIB + protected-mode flat DS/ES/SS and FS-to-TEB selectors",
            "teb_base": f"0x{abi['teb_base']:08X}",
            "gdt_base": f"0x{abi['gdt_base']:08X}",
            "emulator_cpl": abi["emulator_cpl"],
            "fs_selector": f"0x{abi['fs_selector']:04X}",
            "flat_data_selector": f"0x{abi['flat_data_selector']:04X}",
            "ds_selector": f"0x{abi['ds_selector']:04X}",
            "es_selector": f"0x{abi['es_selector']:04X}",
            "ss_selector": f"0x{abi['ss_selector']:04X}",
            "exception_list_before": f"0x{fs0_before:08X}",
            "exception_list_after": f"0x{fs0_after:08X}",
            "stack_limit": f"0x{STACK_LIMIT:08X}",
            "stack_base": f"0x{STACK_BASE:08X}",
            "teb_page_sha256_before": _sha256(teb_before),
            "teb_page_sha256_after": _sha256(teb_after),
        },
        "guest_execution": {
            "error": error,
            "eax_u32": eax_after,
            "eip_after": f"0x{eip_after:08X}",
            "esp_after": f"0x{esp_after:08X}",
            "instruction_addresses": [f"0x{address:08X}" for address in trace],
            "seh_fs0_writes": [
                {
                    "eip": f"0x{event['eip']:08X}",
                    "address": f"0x{event['address']:08X}",
                    "size": event["size"],
                    "value": f"0x{event['value']:08X}",
                }
                for event in teb_write_events
            ],
            "guest_memory_write_count": len(writes),
            "unexpected_guest_writes": outside_expected_regions,
        },
        "checks": checks,
        "remaining_gap": (
            "Non-null context paths remain blocked on actual application state: valid object vtable+0x0C query, "
            "initialized manager 0x503214, native allocator 0x4DB99D, and constructor 0x457E60. "
            "No object, allocator result, API return, or app state was synthesized."
        ),
    }
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite historical evidence: {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
