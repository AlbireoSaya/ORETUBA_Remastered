#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One source-grounded OT H729 null-branch guest probe.

The probe reuses the existing PE reader and Unicorn mapper.  It executes only
the original PE function at 0x4210F0 as an x86 guest with the observed
frame[0] == 0 shape; it does not run the original executable on Windows, start
TVP/game/GUI, build a second VM, or repeat existing H525/H727/op40 evidence.
It also records only the relevant current r13 runtime-dispatch lines.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
from typing import Any

ROOT = Path(r"E:\ZCode Workspace\Galgame")
G = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组"
TOOLS = G / "工具"
REVERSE = G / "逆向引擎"
EXE = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
EXPECTED_EXE_SHA256 = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"
UNICORN_RUNTIME = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread169-ot-family208\runtime"
)
H_ROOT = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261104-thread207-ot-native729-family"
)
R13_LOG = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261104-thread153-scheduler-terminal-visible\runs\scheduler-terminal-visible-r13-01\logs\console.stdout.txt"
)
R13_RECEIPT = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261104-thread153-scheduler-terminal-visible\runs\scheduler-terminal-visible-r13-01\receipt.json"
)
NATIVE_TJS = G / "原作忠实层" / "OT" / "ot_source_native729_family_native.tjs"
ADAPTER_TJS = G / "原作忠实层" / "OT" / "ot_source_native729_family_adapter.tjs"

IMAGE_BASE = 0x00400000
H729 = 0x004210F0
H729_NULL_TARGET = 0x004211C0
RETURN_SENTINEL = 0x0200F000
STACK = 0x02008000
FRAME = 0x02009000

EXPECTED_NULL_TRACE = [
    0x004210F0, 0x004210F1, 0x004210F2, 0x004210F6,
    0x004210F8, 0x004210FA, 0x004211C0, 0x004211C1,
    0x004211C4, 0x004211C5,
]
EXPECTED_DISPATCH = [
    ("push", "esi"),
    ("push", "edi"),
    ("mov", "edi, dword ptr [esp + 0xc]"),
    ("mov", "esi, dword ptr [edi]"),
    ("test", "esi, esi"),
    ("je", "0x4211c0"),
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def configure_unicorn(runtime: Path) -> tuple[Path, Any]:
    runtime = runtime.resolve(strict=True)
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    library_dir = runtime / "unicorn" / "lib"
    dll_cookie = None
    if os.name == "nt":
        if not library_dir.is_dir():
            raise FileNotFoundError(f"Unicorn runtime library missing: {library_dir}")
        os.environ["LIBUNICORN_PATH"] = str(library_dir)
        if hasattr(os, "add_dll_directory"):
            dll_cookie = os.add_dll_directory(str(library_dir))
    from unicorn import (  # imported after selecting the repository's runtime
        UC_ARCH_X86, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_MODE_32, UC_PROT_ALL,
        Uc, __version__,
    )
    return runtime, (UC_ARCH_X86, UC_HOOK_CODE, UC_HOOK_MEM_READ,
                     UC_MODE_32, UC_PROT_ALL, Uc, __version__, dll_cookie)


def read_r13_dispatch(log_path: Path, receipt_path: Path) -> dict[str, Any]:
    log_lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    selectors = {
        "native_call": "[OTK10] NATIVE va=4329712 indices=729 arg_ptr=",
        "first_block": "[OTK10] FIRST_BLOCK code=OTK10_NATIVE_UNRESOLVED",
        "first_pos": "[OTK10] FIRST_POS module=func_lib.sob offset=143804",
        "first_handler": "[OTK10] FIRST_HANDLER opcode=5 handler_index=729 handler_va=4329712",
        "first_args": "[OTK10] FIRST_ARGS arg_ptr=1610874924 arg0=0 arg4=0",
        "call_chain": "[OTK10] CALLCHAIN s01_02c.sob+15880>func_lib.sob+27168",
    }
    selected: dict[str, dict[str, Any]] = {}
    for label, marker in selectors.items():
        hits = [(index + 1, line) for index, line in enumerate(log_lines)
                if marker in line]
        if len(hits) != 1:
            raise AssertionError(f"r13 expected exactly one {label} line, got {len(hits)}")
        number, line = hits[0]
        selected[label] = {"line": number, "text": line}

    native_args_index = selected["native_call"]["line"]
    native_args_line = log_lines[native_args_index]
    if "[OTK10] NATIVE_ARGS arg0=0 arg4=0" not in native_args_line:
        raise AssertionError("r13 H729 NATIVE_ARGS is not the immediately following line")
    selected["native_args"] = {"line": native_args_index + 1,
                               "text": native_args_line}

    # These are the two words explicitly printed by the current runtime logger.
    # It does not print word[1]; do not infer it from arg4.
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    return {
        "log_path": str(log_path),
        "log_sha256": sha256_file(log_path),
        "receipt_path": str(receipt_path),
        "receipt_sha256": sha256_file(receipt_path),
        "selected_lines": selected,
        "observed_argument_words": {"word_0": 0, "word_4": 0, "word_1": "unobserved"},
        "frame_pointer": 1610874924,
        "receipt_terminal": {
            "run_status": receipt.get("run_status"),
            "terminal_reason": receipt.get("terminal_reason"),
            "last_scene_module": receipt.get("last_scene_module"),
            "target_reached": receipt.get("target_reached"),
            "clicked_choices": receipt.get("clicked_choices"),
            "runtime_error_marker": receipt.get("runtime_error_marker"),
        },
        "original_handler_return_observed_in_candidate": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=EXE)
    parser.add_argument("--unicorn-runtime", type=Path, default=UNICORN_RUNTIME)
    parser.add_argument("--r13-log", type=Path, default=R13_LOG)
    parser.add_argument("--r13-receipt", type=Path, default=R13_RECEIPT)
    parser.add_argument(
        "--output", type=Path,
        default=H_ROOT / "evidence" / "native729-null-branch-guest.json",
    )
    args = parser.parse_args()

    if args.output.exists():
        raise FileExistsError(f"refuse to overwrite evidence: {args.output}")
    if not str(args.output.resolve()).startswith(str(H_ROOT.resolve()) + os.sep):
        raise ValueError("output must stay inside the owned thread207 H root")
    args.output.parent.mkdir(parents=True, exist_ok=True)

    for required in (args.source, args.r13_log, args.r13_receipt,
                     NATIVE_TJS, ADAPTER_TJS):
        if not required.is_file():
            raise FileNotFoundError(required)

    source_sha = sha256_file(args.source)
    if source_sha != EXPECTED_EXE_SHA256:
        raise AssertionError(f"source PE SHA mismatch: {source_sha}")

    sys.path.insert(0, str(TOOLS))
    sys.path.insert(0, str(REVERSE))
    runtime, uc_api = configure_unicorn(args.unicorn_runtime)
    (UC_ARCH_X86, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_MODE_32,
     UC_PROT_ALL, Uc, unicorn_version, dll_cookie) = uc_api
    from pe_min import PE
    from lucifen_vm_micro import map_pe
    from capstone import CS_ARCH_X86, CS_MODE_32, Cs

    pe = PE(str(args.source))
    if pe.machine != 0x014C or pe.magic != 0x010B or pe.image_base != IMAGE_BASE:
        raise AssertionError("unexpected source PE32 image contract")

    disassembler = Cs(CS_ARCH_X86, CS_MODE_32)

    def disasm_range(start: int, size: int) -> list[dict[str, Any]]:
        offset = pe.rva_to_off(start - pe.image_base)
        if offset is None:
            raise AssertionError(f"unmapped source VA: 0x{start:08X}")
        return [
            {"va": f"0x{ins.address:08X}", "bytes": ins.bytes.hex(),
             "mnemonic": ins.mnemonic, "operands": ins.op_str}
            for ins in disassembler.disasm(pe.data[offset:offset + size], start)
        ]

    dispatch = disasm_range(H729, 0x28)
    dispatch_prefix = [(item["mnemonic"], item["operands"])
                       for item in dispatch[:len(EXPECTED_DISPATCH)]]
    if dispatch_prefix != EXPECTED_DISPATCH:
        raise AssertionError(f"H729 source dispatch prefix mismatch: {dispatch_prefix}")

    jump_table_va = 0x004211C8
    jump_table_offset = pe.rva_to_off(jump_table_va - pe.image_base)
    if jump_table_offset is None:
        raise AssertionError("H729 type jump table is unmapped")
    jump_targets = list(struct.unpack_from("<9I", pe.data, jump_table_offset))
    expected_targets = [
        0x00421118, 0x004211C0, 0x00421133, 0x00421144, 0x00421152,
        0x004211C0, 0x004211C0, 0x004211C0, 0x004211B2,
    ]
    if jump_targets != expected_targets:
        raise AssertionError("H729 type jump table differs from the source contract")

    uc = map_pe(pe)
    if uc.mem_regions() is None:
        raise AssertionError("Unicorn PE mapping not available")
    frame_words = [0, 0]
    uc.mem_write(FRAME, struct.pack("<2I", *frame_words))
    uc.mem_write(STACK, struct.pack("<2I", RETURN_SENTINEL, FRAME))
    uc.reg_write(__import__("unicorn.x86_const", fromlist=["UC_X86_REG_ESP"]).UC_X86_REG_ESP,
                 STACK)

    trace: list[int] = []
    memory_reads: list[dict[str, int]] = []

    def on_code(_uc, address, _size, _user_data):
        trace.append(address)

    def on_mem_read(_uc, _access, address, size, _value, _user_data):
        memory_reads.append({"address": address, "size": size})

    uc.hook_add(UC_HOOK_CODE, on_code)
    uc.hook_add(UC_HOOK_MEM_READ, on_mem_read)
    uc.emu_start(H729, RETURN_SENTINEL, timeout=1_000_000, count=1_000)
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP
    eax = uc.reg_read(UC_X86_REG_EAX)
    eip = uc.reg_read(UC_X86_REG_EIP)
    esp = uc.reg_read(UC_X86_REG_ESP)
    if trace != EXPECTED_NULL_TRACE:
        raise AssertionError(f"H729 null trace mismatch: {[hex(x) for x in trace]}")
    if eax != 0xFFFFFFFF or eip != RETURN_SENTINEL:
        raise AssertionError(f"H729 null return mismatch: EAX={eax:#x} EIP={eip:#x}")
    frame_reads = [item for item in memory_reads
                   if FRAME <= item["address"] < FRAME + 8]
    if frame_reads != [{"address": FRAME, "size": 4}]:
        raise AssertionError(f"H729 must read only frame[0] on null path: {frame_reads}")

    runtime_call = read_r13_dispatch(args.r13_log, args.r13_receipt)
    result = {
        "schema": "apeiria.ot207.native729-null-branch-guest/1",
        "status": "passed",
        "source": {
            "path": str(args.source),
            "sha256": source_sha,
            "machine": f"0x{pe.machine:04X}",
            "magic": f"0x{pe.magic:04X}",
            "image_base": f"0x{pe.image_base:08X}",
            "read_only": True,
            "execution": "Unicorn x86 guest only; no host PE execution",
        },
        "probe": {
            "python": sys.executable,
            "unicorn_runtime": str(runtime),
            "unicorn_version": unicorn_version,
            "source_function": "H729 / 0x004210F0",
            "synthetic_direct_guest_frame": frame_words,
            "synthetic_frame_is_not_the_live_frame": True,
            "trace": [f"0x{address:08X}" for address in trace],
            "frame_memory_reads": frame_reads,
            "eax_unsigned": eax,
            "eax_signed": -1,
            "eip_return_sentinel": eip == RETURN_SENTINEL,
            "esp_after_cdecl_return": f"0x{esp:08X}",
            "null_branch_target": f"0x{H729_NULL_TARGET:08X}",
        },
        "static_handler_semantics": {
            "dispatch_prefix": dispatch,
            "null_source_path": "frame[0] == 0 -> 0x4211C0 -> EAX -1 -> ret",
            "frame_word_1_read_on_null_path": False,
            "type_getter": "non-null object vtable+0x04; EAX type decremented then bounds checked 1..9",
            "type_jump_table_va": f"0x{jump_table_va:08X}",
            "type_jump_table_targets": [f"0x{target:08X}" for target in jump_targets],
            "non_null_known_direct_targets": {
                "type_1": "0x421118: vtable+0x8C with bool(frame[1] != 0), low-byte result",
                "type_3": "0x421133: vtable+0xA0(frame[1])",
                "type_4": "0x421144: vtable+0x78(frame[1])",
                "type_5": "0x421152: frame[1] byte/CRLF scan using vtable+0xB4 and +0xB0",
                "type_9": "0x4211B2: helper 0x498900(this=object, frame[1])",
                "type_2_6_7_8": "0x4211C0: EAX -1",
            },
            "unmodeled_non_null_object_methods": True,
        },
        "current_r13_runtime": runtime_call,
        "registration_boundary": {
            "current_candidate_live_mapping": "r13 log resolves dynamic call index 729 to VA 4329712 before unresolved-handler stop",
            "original_static_registration_vector": "reused H205 r2 static registration derivation; 798-entry vector; not re-executed here",
            "original_full_registration_population": "not executed or claimed",
        },
        "claims": {
            "proves_original_pe_null_branch_result": True,
            "proves_current_candidate_received_frame_word_0_zero": True,
            "proves_current_candidate_received_frame_word_1": False,
            "proves_scene_resume_after_return": False,
            "proves_scene_or_av": False,
        },
        "input_sha256": {
            "native_tjs": sha256_file(NATIVE_TJS),
            "adapter_tjs": sha256_file(ADAPTER_TJS),
            "probe_script": sha256_file(Path(__file__).resolve()),
        },
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8", newline="\n")
    print(json.dumps({
        "status": result["status"],
        "output": str(args.output),
        "source_sha256": source_sha,
        "guest_eax_signed": -1,
        "live_r13_word0": 0,
        "live_r13_word1": "unobserved",
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
