#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Focused source-bound Unicorn probe for OT handlers 510/511/526/527/528/532/533.

The original PE is mapped only as a Unicorn guest. This probe validates the
static constructor-order vector, selected func_lib relocation sites, and
native branches whose effects do not require initialized host objects.
Non-null host-object paths are reported as blocked, never replaced by stubs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

PROGRAM = Path(__file__).resolve().parents[1]
REVERSE = PROGRAM / "逆向引擎"
TOOLS = PROGRAM / "工具"
SEMANTICS = PROGRAM / "原作语义片段"
for item in (REVERSE, TOOLS, SEMANTICS):
    if str(item) not in sys.path:
        sys.path.insert(0, str(item))

import native_contracts as nc  # noqa: E402
from lucifen_cdecl_probe import invoke_cdecl  # noqa: E402
from lucifen_vm_micro import map_pe  # noqa: E402
from pe_min import DUMP_PATH  # noqa: E402
from unicorn import UC_PROT_ALL  # noqa: E402

ISSUE = "ISSUE-20261011-02-original-fidelity"
EXE_SHA = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"
FUNC_LIB = Path(r"E:\ZCode Workspace\Galgame\临时\ISSUE-20261011-02\four-source-preservation-20261025-01\OT-roundtrip\func_lib.sob")
FUNC_LIB_SHA = "cf164153e49b20668dd365c054ecc3af2e22b28f4c2ebe9ef0f06dc31a55338c"
OUTPUT_ROOT = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread172-ot-family510\resume-luna\evidence")
SCRATCH = 0x3000000
SCRATCH_SIZE = 0x10000

TARGETS = {
    510: 0x41F580,
    511: 0x41F5A0,
    526: 0x41FBE0,
    527: 0x41FC00,
    528: 0x41FBA0,
    532: 0x41FE60,
    533: 0x41FF80,
}
FUNC_LIB_SITES = {
    510: [56680],
    511: [56304, 138412, 138536],
    526: [37892, 38296],
    527: [80308, 80712],
    528: [81316, 81564, 90312, 90764],
    532: [23584],
    533: [92304, 92528],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def parse_maps(path: Path):
    raw = path.read_bytes()
    if raw[:4] not in (b"SOB0", b"SOB2"):
        raise ValueError("func_lib magic mismatch")
    table_size = struct.unpack_from("<I", raw, 4)[0]
    table_end = 8 + table_size
    if table_end + 8 > len(raw):
        raise ValueError("func_lib table outside source")
    cursor = 8
    maps = []
    for _ in range(6):
        count = struct.unpack_from("<I", raw, cursor)[0]
        cursor += 4
        current = {}
        for _ in range(count):
            key, value = struct.unpack_from("<II", raw, cursor)
            cursor += 8
            current[key] = value
        maps.append(current)
    if cursor != table_end:
        raise ValueError("func_lib relocation table size mismatch")
    return raw, maps


def mapped_pe_sha(uc, pe) -> str:
    return sha256_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))


def run_case(pe, label: str, index: int, payload_words: list[int], expected: int,
             reference: str) -> dict:
    uc = map_pe(pe)
    uc.mem_map(SCRATCH, SCRATCH_SIZE, UC_PROT_ALL)
    if any(not isinstance(word, int) or isinstance(word, bool) or
           word < 0 or word > 0xFFFFFFFF for word in payload_words):
        raise ValueError("payload words must be u32")
    if payload_words:
        uc.mem_write(SCRATCH, struct.pack("<" + "I" * len(payload_words),
                                          *payload_words))
    before = mapped_pe_sha(uc, pe)
    error = None
    eax = None
    try:
        eax = invoke_cdecl(uc, TARGETS[index], [SCRATCH])
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    after = mapped_pe_sha(uc, pe)
    return {
        "case": label,
        "handler_index": index,
        "handler_va": f"0x{TARGETS[index]:08X}",
        "payload_words_u32": payload_words,
        "reference_contract": reference,
        "expected_eax_u32": expected,
        "observed_eax_u32": eax,
        "cdecl_return_checked": error is None,
        "mapped_pe_sha256_before": before,
        "mapped_pe_sha256_after": after,
        "mapped_pe_unchanged": before == after,
        "error": error,
        "passed": error is None and eax == expected and before == after,
    }


def u32_plus_8(value: int) -> int:
    return (value + 8) & 0xFFFFFFFF


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, help="fresh JSON output under the authorized D evidence directory")
    args = parser.parse_args()
    out = Path(args.out).resolve()
    evidence_root = OUTPUT_ROOT.resolve()
    try:
        out.relative_to(evidence_root)
    except ValueError as exc:
        raise SystemExit("output must stay under the authorized resume-luna evidence directory") from exc
    if out.exists():
        raise SystemExit("refusing to overwrite probe evidence: " + str(out))

    exe_path = Path(DUMP_PATH)
    exe_before = sha256_file(exe_path)
    if exe_before != EXE_SHA:
        raise SystemExit("wrongbuild: original PE SHA256 mismatch")
    pe = nc.checked_pe(exe_path)
    registration = nc.registration(pe)
    by_index = {row["handler_index"]: row["handler_va"] for row in registration}
    registry_ok = all(by_index.get(index) == va for index, va in TARGETS.items())

    func_before = sha256_file(FUNC_LIB)
    if func_before != FUNC_LIB_SHA:
        raise SystemExit("func_lib source SHA256 mismatch")
    func_raw, maps = parse_maps(FUNC_LIB)
    observed_sites = []
    sites_ok = True
    for index, offsets in FUNC_LIB_SITES.items():
        rows = []
        for code_offset in offsets:
            mapped_index = maps[1].get(code_offset + 4)
            rows.append({"code_offset_decimal": code_offset,
                         "relocation_index": code_offset + 4,
                         "native_index": mapped_index,
                         "matches_expected": mapped_index == index})
            sites_ok = sites_ok and mapped_index == index
        observed_sites.append({"handler_index": index, "sites": rows})

    cases = []
    for value in (0, 1, 0x12345678, 0xFFFFFFF8, 0xFFFFFFFF):
        cases.append(run_case(
            pe, f"h533.pointer_plus_8.{value:08X}", 533, [value],
            u32_plus_8(value), "u32(payload[0] + 8); native add wraps at 32 bits"))
    cases.extend([
        run_case(pe, "h511.null_slot_returns_1", 511, [0], 1,
                 "payload[0] == 0 -> EAX=1; no list or task manager access"),
        run_case(pe, "h526.null_receiver_returns_0", 526, [0, 0x12345678], 0,
                 "payload[0] == 0 -> skip 0x4763A0; xor eax,eax"),
        run_case(pe, "h527.null_receiver_returns_0", 527, [0, 0x12345678], 0,
                 "payload[0] == 0 -> skip 0x4765D0; xor eax,eax"),
        run_case(pe, "h528.null_slot_returns_1", 528, [0], 1,
                 "payload[0] == 0 -> EAX=1; no manager or task access"),
    ])

    exe_after = sha256_file(exe_path)
    func_after = sha256_file(FUNC_LIB)
    passed_cases = sum(1 for row in cases if row["passed"])
    all_passed = registry_ok and sites_ok and passed_cases == len(cases) and \
                 exe_after == exe_before == EXE_SHA and func_after == func_before == FUNC_LIB_SHA
    result = {
        "schema": "apeiria.ot172.family510.unicorn-probe/1",
        "thread": "Apeiria thread 172",
        "issue": ISSUE,
        "generated_at_local": "2026-11-03 Asia/Shanghai",
        "status": "source_subset_pass_with_host_state_gaps" if all_passed else "failed",
        "source_identity": {
            "original_exe": str(exe_path),
            "original_exe_bytes": len(pe.data),
            "original_exe_sha256_expected": EXE_SHA,
            "original_exe_sha256_before": exe_before,
            "original_exe_sha256_after": exe_after,
            "original_exe_unchanged": exe_before == exe_after == EXE_SHA,
            "func_lib": str(FUNC_LIB),
            "func_lib_bytes": len(func_raw),
            "func_lib_sha256_expected": FUNC_LIB_SHA,
            "func_lib_sha256_before": func_before,
            "func_lib_sha256_after": func_after,
            "func_lib_unchanged": func_before == func_after == FUNC_LIB_SHA,
        },
        "registration": {
            "static_constructor_order_count": len(registration),
            "runtime_vector": "not observed",
            "target_rows": [
                {"handler_index": index, "handler_va": f"0x{va:08X}",
                 "matches_static_registration": by_index.get(index) == va}
                for index, va in TARGETS.items()
            ],
            "all_target_rows_match": registry_ok,
        },
        "func_lib_relocation_sites": {
            "map_index": 1,
            "rows": observed_sites,
            "all_sites_match": sites_ok,
        },
        "component_cases": {
            "executed_only_as_unicorn_guest": True,
            "original_exe_host_launched": False,
            "dll_loaded_by_host": False,
            "case_count": len(cases),
            "passed_count": passed_cases,
            "all_passed": passed_cases == len(cases),
            "cases": cases,
        },
        "probe_context_gaps": [
            {"handler_index": 532, "case": "h532.null_second_pointer_returns_0",
             "status": "not_run",
             "reason": "0x41FE60 SEH prologue reads/writes FS:[0]; existing Unicorn helper maps the PE and scratch stack but supplies no Win32 TEB/exception chain. One initial attempt faulted with UC_ERR_READ_UNMAPPED before the null-argument branch. No synthetic FS/null-page sentinel was installed."}
        ],
        "host_state_paths_not_executed": [
            {"handler_index": 510, "status": "blocked",
             "boundary": "0x40E220 + 0x46F170/0x46F290; initialized global manager at 0x503508; allocates/registers a native handle"},
            {"handler_index": 511, "status": "blocked_non_null",
             "boundary": "0x41F530 task lookup (type 0x3A98, object+0xAC) plus 0x410C70 removal from manager 0x503508"},
            {"handler_index": 526, "status": "blocked_non_null",
             "boundary": "0x4763A0 mutates receiver vectors at +0xB0/+0xC0"},
            {"handler_index": 527, "status": "blocked_non_null",
             "boundary": "0x4765D0 mutates receiver vectors at +0xB0/+0xC0"},
            {"handler_index": 528, "status": "blocked_non_null",
             "boundary": "0x41FA30 removes task types 0x32C9/0x32CA by object+0x20, then 0x410C70 on manager 0x5034D0"},
            {"handler_index": 532, "status": "blocked_non_null",
             "boundary": "object vtable+0x0C query, 0x4DB99D allocation, 0x457E60 constructor with manager 0x503214"},
            {"handler_index": 533, "status": "fully_proven_pointer_operation",
             "boundary": "returns payload[0]+8 modulo 2^32"},
        ],
        "interpretation": {
            "scope": "native branches above only; not a runtime-vector, TJS-runtime, host-object, or scene proof",
            "tjs_runtime_executed": False,
            "scene_runtime_executed": False,
            "remaining_native_host_state": "blocked until thread 153 supplies real initialized objects/services for non-null paths",
        },
        "passed": bool(all_passed),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": result["status"],
        "registry_ok": registry_ok,
        "func_lib_sites_ok": sites_ok,
        "component_cases": f"{passed_cases}/{len(cases)}",
        "source_exe_unchanged": result["source_identity"]["original_exe_unchanged"],
        "func_lib_unchanged": result["source_identity"]["func_lib_unchanged"],
        "evidence": str(out),
    }, ensure_ascii=False))
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())