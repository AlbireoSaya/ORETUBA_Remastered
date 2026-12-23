#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only source/guest probe for the OT native168 null-wrapper family.

It proves, from the original ORE_TUBA.EXE and the original SOB containers:

  H168 0x425B40  frame[0] == 0 -> -1
  H746 0x421730  frame[0] == 0 -> 0
  H777 0x422050  frame[0] == 0 -> 4
  H747 0x421780  frame[0] == 0 -> 0

and it executes the original PE functions as Unicorn x86 guests with the same
minimal Win32 TEB/GDT/stack ABI established by thread 182.  The actual H168
call is func_lib.sob offset 684 (0x2AC) with frame [0, 22]; the call chain is
s01_02c.sob+15880 -> func_lib 0x68C0 -> 0x6988 -> 0x1D4 -> H168.

This is not a game/scene/AV runner.  It never starts the original EXE on the
host, never loads an original DLL in the host process, and never writes the
original EXE or the original SCRIPT containers.  Evidence is written only to
the authorized H directory; an existing output is never overwritten.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys
from typing import Any

ROOT = Path(r"E:\ZCode Workspace\Galgame")
REVERSE = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "逆向引擎"
TOOLS = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具"
for _path in (TOOLS, REVERSE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
NATIVE_TJS = (ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" /
              "原作忠实层" / "OT" / "ot_source_native168_native.tjs")
ADAPTER_TJS = (ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" /
               "原作忠实层" / "OT" / "ot_source_native168_adapter.tjs")
EXE = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
FUNC_LIB = ROOT / "工程" / "我们没有翅膀" / "解包" / "SCRIPT" / "func_lib.sob"
SCENE = ROOT / "工程" / "我们没有翅膀" / "解包" / "SCRIPT" / "s01_02c.sob"
R6_LOG = Path(r"D:\E盘暂存\codex借用\D153\ot-next-natural-prefix-153-20261104-r6\runs\fast-av-r6-01\logs\console.stdout.txt")
DEFAULT_RUNTIME = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread169-ot-family208\runtime")
DEFAULT_OUTPUT = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261104-thread198-ot-native168-family\evidence\native168-family-source.json")

EXPECTED_EXE_SHA256 = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"
SCRATCH = 0x03000000
SCRATCH_SIZE = 0x10000
STACK_LIMIT = 0x02000000
STACK_BASE = 0x02010000

HANDLERS = {
    "H168": {
        "index": 168,
        "va": 0x425B40,
        "null_return": 0xFFFFFFFF,
        "instructions": [
            ("mov", "eax, dword ptr [esp + 4]"),
            ("mov", "ecx, dword ptr [eax]"),
            ("test", "ecx, ecx"),
            ("jne", "0x425b4e"),
            ("or", "eax, 0xffffffff"),
            ("ret", ""),
            ("mov", "eax, dword ptr [eax + 4]"),
            ("mov", "edx, dword ptr [ecx]"),
            ("push", "eax"),
            ("call", "dword ptr [edx + 0x18]"),
            ("ret", ""),
        ],
        "null_trace": [0x425B40, 0x425B44, 0x425B46, 0x425B48,
                       0x425B4A, 0x425B4D],
        "must_not": [0x425B4E, 0x425B54],
    },
    "H746": {
        "index": 746,
        "va": 0x421730,
        "null_return": 0,
        "instructions": [
            ("mov", "eax, dword ptr [esp + 4]"),
            ("push", "esi"),
            ("mov", "esi, dword ptr [eax]"),
            ("test", "esi, esi"),
            ("jne", "0x42173f"),
            ("xor", "eax, eax"),
            ("pop", "esi"),
            ("ret", ""),
            ("mov", "edx, dword ptr [esi]"),
            ("mov", "ecx, esi"),
            ("call", "dword ptr [edx + 4]"),
            ("sub", "eax, 5"),
        ],
        "null_trace": [0x421730, 0x421734, 0x421735, 0x421737,
                       0x421739, 0x42173B, 0x42173D, 0x42173E],
        "must_not": [0x42173F],
    },
    "H777": {
        "index": 777,
        "va": 0x422050,
        "null_return": 4,
        "instructions": [
            ("push", "esi"),
            ("mov", "esi, dword ptr [esp + 8]"),
            ("push", "edi"),
            ("mov", "edi, dword ptr [esi]"),
            ("test", "edi, edi"),
            ("je", "0x4220b2"),
            ("mov", "eax, dword ptr [edi]"),
            ("mov", "ecx, edi"),
            ("call", "dword ptr [eax + 4]"),
        ],
        "null_trace": [0x422050, 0x422051, 0x422055, 0x422056,
                       0x422058, 0x42205A, 0x4220B2, 0x4220B3,
                       0x4220B8, 0x4220B9],
        "must_not": [0x42205C],
    },
    "H747": {
        "index": 747,
        "va": 0x421780,
        "null_return": 0,
        "instructions": [
            ("sub", "esp, 8"),
            ("push", "esi"),
            ("mov", "esi, dword ptr [esp + 0x10]"),
            ("push", "edi"),
            ("mov", "edi, dword ptr [esi]"),
            ("test", "edi, edi"),
            ("jne", "0x421797"),
            ("pop", "edi"),
            ("xor", "eax, eax"),
        ],
        "null_trace": [0x421780, 0x421783, 0x421784, 0x421788,
                       0x421789, 0x42178B, 0x42178D, 0x42178F,
                       0x421790, 0x421793, 0x421796],
        "must_not": [0x421797],
    },
}

CASES = [
    ("h168_null_actual_frame", "H168", [0, 22]),
    ("h168_null_arg0", "H168", [0, 0]),
    ("h168_null_arg_max", "H168", [0, 0xFFFFFFFF]),
    ("h746_null_actual_shape", "H746", [0]),
    ("h746_null_extra_words", "H746", [0, 1, 2, 3, 4]),
    ("h777_null_actual_shape", "H777", [0, 0, 0, 0, 0, 0, 0]),
    ("h777_null_choice_index", "H777", [0, 1, 0, 0, 0, 0, 0]),
    ("h747_null_actual_shape", "H747", [0, 0, 0, 0, 0]),
    ("h747_null_extra_words", "H747", [0, 1, 2, 3, 4]),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def configure_runtime(runtime: Path):
    runtime = runtime.resolve(strict=True)
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    library_dir = runtime / "unicorn" / "lib"
    cookie = None
    if os.name == "nt":
        if not library_dir.is_dir():
            raise FileNotFoundError(f"Unicorn library directory not found: {library_dir}")
        os.environ["LIBUNICORN_PATH"] = str(library_dir)
        if hasattr(os, "add_dll_directory"):
            cookie = os.add_dll_directory(str(library_dir))
    return runtime, library_dir, cookie


def code_word(container: dict[str, Any], offset: int) -> int:
    return struct.unpack_from("<I", container["data"], container["header"] + offset)[0]


def disassemble(pe, start_va: int, count: int):
    from capstone import CS_ARCH_X86, CS_MODE_32, Cs
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    off = pe.rva_to_off(start_va - pe.image_base)
    if off is None:
        raise ValueError(f"unmapped VA 0x{start_va:08X}")
    text = pe.data[off:off + max(64, count * 16)]
    return list(md.disasm(text, start_va))[:count]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unicorn-runtime", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--source", type=Path, default=EXE)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: Any = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    source_before = sha256_file(args.source)
    add("source_exe_sha256", source_before == EXPECTED_EXE_SHA256, source_before)

    runtime, library_dir, cookie = configure_runtime(args.unicorn_runtime)
    from unicorn import (UC_ARCH_X86, UC_HOOK_CODE, UC_HOOK_MEM_WRITE,
                         UC_MODE_32, UC_PROT_ALL, Uc, __version__)
    from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EIP,
                                   UC_X86_REG_ESP)
    from lucifen_cdecl_probe import invoke_cdecl
    from lucifen_vm_micro import map_pe
    from lucifen_win32_guest import install_win32_x86_thread_abi
    from pe_min import PE

    sys.path.insert(0, str(TOOLS))
    from lucifen_sob_loader import parse_container

    pe = PE(str(args.source))
    add("source_pe32_x86", pe.machine == 0x014C and pe.magic == 0x010B,
        {"machine": pe.machine, "magic": pe.magic,
         "image_base": f"0x{pe.image_base:08X}"})

    # ---- source bytes: exact null-branch prefixes -------------------------
    disasm_facts: dict[str, Any] = {}
    for name, spec in HANDLERS.items():
        ins = disassemble(pe, spec["va"], len(spec["instructions"]))
        got = [(item.mnemonic, item.op_str) for item in ins]
        add(f"{name}_source_bytes_match",
            got == spec["instructions"],
            {"va": f"0x{spec['va']:08X}", "got": got})
        disasm_facts[name] = {
            "va": f"0x{spec['va']:08X}",
            "index": spec["index"],
            "instructions": [
                {"va": f"0x{item.address:08X}",
                 "bytes": item.bytes.hex(),
                 "mnemonic": item.mnemonic,
                 "op_str": item.op_str}
                for item in ins
            ],
        }
    add("h168_null_branch_has_no_virtual_call",
        "call" not in [item.mnemonic for item in
                       disassemble(pe, 0x425B40, 6)],
        "first six instructions are the null guard")
    h168_all = disassemble(pe, 0x425B40, 11)
    add("h168_non_null_branch_calls_vtable_18",
        h168_all[9].mnemonic == "call" and
        h168_all[9].op_str == "dword ptr [edx + 0x18]",
        {"va": f"0x{h168_all[9].address:08X}",
         "text": f"{h168_all[9].mnemonic} {h168_all[9].op_str}"})
    add("h168_non_null_thiscall_callee_cleans_arg",
        h168_all[10].mnemonic == "ret" and
        not any(item.mnemonic == "add" and "esp" in item.op_str
                for item in h168_all),
        {"after_call": f"{h168_all[10].mnemonic} {h168_all[10].op_str}",
         "ecx_is_object": True,
         "pushed_arg": "frame[1]",
         "callee_cleans_arg": True})

    # ---- original SOB call sites -----------------------------------------
    func_lib = parse_container(FUNC_LIB.read_bytes(), "func_lib.sob")
    scene = parse_container(SCENE.read_bytes(), "s01_02c.sob")
    add("func_lib_sob2_layout",
        func_lib["magic"] == "SOB2" and func_lib["header"] == 102120 and
        func_lib["ss"] == 175052 and func_lib["se"] == 177978,
        {"magic": func_lib["magic"], "header": func_lib["header"],
         "ss": func_lib["ss"], "se": func_lib["se"]})

    h168_site = 684
    add("func_lib_h168_opcode",
        code_word(func_lib, h168_site) == 0x05,
        {"offset": h168_site, "word": f"0x{code_word(func_lib, h168_site):08X}"})
    add("func_lib_h168_handler_index",
        func_lib["maps"][1].get(h168_site + 4) == 168,
        {"reloc_site": h168_site + 4,
         "maps1": func_lib["maps"][1].get(h168_site + 4)})
    add("func_lib_h168_arg_word_zero",
        code_word(func_lib, h168_site + 8) == 0,
        {"arg_word": code_word(func_lib, h168_site + 8)})
    add("func_lib_h168_dest_relocated",
        (h168_site + 12) in func_lib["maps"][4],
        {"dest_site": h168_site + 12,
         "maps4": func_lib["maps"][4].get(h168_site + 12)})
    pushes = {
        "push0_op": code_word(func_lib, 668),
        "push0_arg": code_word(func_lib, 672),
        "push22_op": code_word(func_lib, 676),
        "push22_arg": code_word(func_lib, 680),
        "op5": code_word(func_lib, 684),
    }
    add("func_lib_h168_frame_is_0_and_22",
        pushes == {"push0_op": 8, "push0_arg": 0,
                   "push22_op": 8, "push22_arg": 22, "op5": 5},
        pushes)

    closure_sites = {
        "H497": (0x1F4, 4, 1, 497),
        "H746": (0x3B4, 4, 1, 746),
        "H777": (0x544, 4, 1, 777),
        "H721": (0x700, 4, 1, 721),
        "H747": (0x6AA4, 4, 1, 747),
    }
    closure_facts = {}
    for name, (site, op_off, table, value) in closure_sites.items():
        op = code_word(func_lib, site)
        reloc = func_lib["maps"][table].get(site + 4)
        closure_facts[name] = {"site": site, "op": op, "maps": table,
                               "value": reloc}
        add(f"func_lib_{name.lower()}_call_site",
            op == 0x05 and reloc == value,
            closure_facts[name])

    add("func_lib_procedure_0x1d4_contains_closure",
        0x1D4 <= h168_site < 0x724 and
        0x1D4 <= 0x3B4 < 0x724 and
        0x1D4 <= 0x544 < 0x724 and
        0x1D4 <= 0x700 < 0x724,
        "H168/H746/H777/H721 are inside the same 0x1D4..0x724 procedure")

    scene_call_site = 15880
    add("s01_02c_call_opcode",
        code_word(scene, scene_call_site) == 0x04,
        {"offset": scene_call_site,
         "word": code_word(scene, scene_call_site)})
    add("s01_02c_call_target_0x68c0",
        scene["maps"][3].get(scene_call_site + 4) == 0x68C0,
        {"reloc_site": scene_call_site + 4,
         "maps3": scene["maps"][3].get(scene_call_site + 4)})
    add("func_lib_0x68c0_calls_0x1d4_at_0x6988",
        code_word(func_lib, 0x6988) == 0x04 and
        func_lib["maps"][4].get(0x698C) == 0x1D4,
        {"op": code_word(func_lib, 0x6988),
         "maps4": func_lib["maps"][4].get(0x698C)})

    # ---- r6 consumer log: the actual choice frontier ----------------------
    lines = R6_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
    h491 = [line for line in lines if "H491_CHOICE_SET" in line and "count=2" in line]
    h497 = [line for line in lines if "NATIVE va=4400352" in line or
            "index=497" in line or "indices=497" in line]
    h168 = [line for line in lines if "indices=168" in line or
            "handler_index=168" in line or
            ("arg0=0" in line and "arg4=22" in line) or
            ("FIRST_BLOCK" in line and "OTK10_NATIVE_UNRESOLVED" in line)]
    h721 = [line for line in lines if "index=721" in line and
            "NATIVE_HANDLED" in line]
    h721_null = [line for line in h721 if "result=0" in line]
    h721_nonzero = [line for line in h721
                    if "H721_OBJECT" in line or "result=1" in line]
    add("r6_h491_choice_set_count2", bool(h491), h491[:2])
    add("r6_h497_result2", any("result=2" in line for line in h497), h497[:4])
    add("r6_h168_args_0_22",
        any("arg0=0" in line and "arg4=22" in line for line in h168),
        [line for line in h168 if "arg0=0" in line][:2])
    add("r6_h721_all_observed_objects_null",
        len(h721) > 0 and len(h721_nonzero) == 0,
        {"h721_handled": len(h721), "h721_null": len(h721_null),
         "h721_nonzero": len(h721_nonzero)})
    add("r6_run_stops_at_blocked_first_native",
        any("DONE status=blocked_first_native" in line for line in lines),
        [line for line in lines if "DONE status=blocked_first_native" in line][:2])

    # ---- TJS module/adaptor contract (syntax/keys, not runtime proof) ----
    native_text = NATIVE_TJS.read_text(encoding="utf-8")
    adapter_text = ADAPTER_TJS.read_text(encoding="utf-8")
    for name in ("H168", "H746", "H777", "H747"):
        add(f"tjs_native_function_{name.lower()}",
            f"function OTK10Native168{name}(framePtr)" in native_text, name)
    add("tjs_native_typed_gap",
        "OTK10_SOURCE_NATIVE168_OBJECT_UNPROVEN" in native_text, "")
    add("tjs_native_supported_returns",
        all(token in native_text for token in (
            "h168_null_object_returns_minus1: 1",
            "h746_null_object_returns_0: 1",
            "h777_null_object_returns_4: 1",
            "h747_null_object_returns_0: 1")), "")
    add("tjs_adapter_keys",
        all(key in adapter_text for key in
            ("4348736", "4331312", "4333648", "4331392")), "")
    add("tjs_adapter_collision_guard",
        "OTK10_SOURCE_NATIVE168_COLLISION" in adapter_text, "")
    add("tjs_adapter_install_call",
        "OTK10Native168AdapterInstall();" in adapter_text, "")
    add("tjs_adapter_function_check_handles_closure",
        "function OTK10Native168IsFunction" in adapter_text and
        'value instanceof "Function"' in adapter_text and
        "OTK10Native168IsFunction(OTK10Read32)" in adapter_text and
        'typeof OTK10Read32 != "Function"' not in adapter_text,
        "TJS2 user closures are not reliably typeof 'Function'; use instanceof first")
    add("tjs_no_quoted_dict_keys",
        "%[ \"" not in native_text and '%["' not in native_text and
        "%[ \"" not in adapter_text and '%["' not in adapter_text, "")
    add("tjs_no_known_bad_helpers",
        not any(token in native_text + adapter_text for token in
                ("Math.floor", ".replace(", ".lastIndexOf(", ".substring(")), "")
    add("tjs_no_trailing_container_comma",
        not re.search(r",\s*[\]\}]", native_text) and
        not re.search(r",\s*[\]\}]", adapter_text), "")

    # ---- original PE guest: exact null branches ---------------------------
    uc = map_pe(pe)
    uc.mem_map(SCRATCH, SCRATCH_SIZE, UC_PROT_ALL)
    abi = install_win32_x86_thread_abi(
        uc, stack_limit=STACK_LIMIT, stack_base=STACK_BASE)
    mapped_pe_before = sha256_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))

    trace: list[int] = []
    writes: list[dict[str, Any]] = []

    def on_code(_uc, address, _size, _user_data):
        trace.append(address)

    def on_write(_uc, _access, address, size, value, _user_data):
        mask = (1 << (8 * size)) - 1
        writes.append({"eip": _uc.reg_read(UC_X86_REG_EIP),
                       "address": address, "size": size,
                       "value": value & mask})

    uc.hook_add(UC_HOOK_CODE, on_code)
    uc.hook_add(UC_HOOK_MEM_WRITE, on_write)

    guest_cases: list[dict[str, Any]] = []
    guest_ok = True
    for case_name, handler_name, words in CASES:
        spec = HANDLERS[handler_name]
        frame = struct.pack("<%dI" % len(words), *words)
        uc.mem_write(SCRATCH, frame)
        trace.clear()
        writes.clear()
        error = None
        eax = None
        try:
            eax = invoke_cdecl(uc, spec["va"], [SCRATCH]) & 0xFFFFFFFF
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        frame_after = bytes(uc.mem_read(SCRATCH, len(frame)))
        trace_set = set(trace)
        missing = [f"0x{va:08X}" for va in spec["null_trace"] if va not in trace_set]
        forbidden = [f"0x{va:08X}" for va in spec["must_not"] if va in trace_set]
        outside = [event for event in writes if not (
            STACK_LIMIT <= event["address"] and
            event["address"] + event["size"] <= STACK_BASE)]
        case_ok = (
            error is None and eax == spec["null_return"] and
            not missing and not forbidden and not outside and
            frame_after == frame
        )
        guest_ok = guest_ok and case_ok
        guest_cases.append({
            "case": case_name,
            "handler": handler_name,
            "va": f"0x{spec['va']:08X}",
            "frame_words_u32": words,
            "expected_eax_u32": spec["null_return"],
            "eax_u32": eax,
            "error": error,
            "null_trace_present": [f"0x{va:08X}" for va in spec["null_trace"]
                                   if va in trace_set],
            "null_trace_missing": missing,
            "forbidden_branch_entered": forbidden,
            "frame_unchanged": frame_after == frame,
            "guest_writes": len(writes),
            "guest_writes_outside_stack": outside,
            "ok": case_ok,
        })
    add("guest_null_cases", guest_ok,
        {"cases": len(guest_cases),
         "passed": sum(1 for case in guest_cases if case["ok"])})

    # ---- optional synthetic non-null test: wrapper forwards frame[1] -----
    # This is explicitly synthetic and only tests H168's virtual-call shape.
    # It is not a production object, manager, app state or method semantic.
    object_addr = SCRATCH + 0x100
    vtable_addr = SCRATCH + 0x200
    stub_addr = SCRATCH + 0x300
    # thiscall stub: ECX is the object; the single stack argument is frame[1].
    # The source's virtual target must clean that argument (ret 4), because
    # H168 itself has no add esp,4 after the call.
    uc.mem_write(stub_addr, b"\x8B\x44\x24\x04\xC2\x04\x00")  # mov eax,[esp+4]; ret 4
    uc.mem_write(vtable_addr, struct.pack("<I", 0))
    uc.mem_write(vtable_addr + 0x18, struct.pack("<I", stub_addr))
    uc.mem_write(object_addr, struct.pack("<I", vtable_addr))
    frame = struct.pack("<2I", object_addr, 22)
    uc.mem_write(SCRATCH, frame)
    trace.clear()
    writes.clear()
    synthetic_error = None
    synthetic_eax = None
    try:
        synthetic_eax = invoke_cdecl(uc, 0x425B40, [SCRATCH]) & 0xFFFFFFFF
    except Exception as exc:
        synthetic_error = f"{type(exc).__name__}: {exc}"
    synthetic_trace = set(trace)
    synthetic_ok = (
        synthetic_error is None and synthetic_eax == 22 and
        0x425B4E in synthetic_trace and 0x425B51 in synthetic_trace and
        0x425B54 in synthetic_trace and stub_addr in synthetic_trace
    )
    add("guest_h168_synthetic_nonnull_forwards_arg", synthetic_ok,
        {"eax_u32": synthetic_eax, "error": synthetic_error,
         "object": f"0x{object_addr:08X}",
         "vtable": f"0x{vtable_addr:08X}",
         "stub": f"0x{stub_addr:08X}",
         "synthetic_only": True})

    mapped_pe_after = sha256_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    source_after = sha256_file(args.source)
    add("mapped_pe_unchanged", mapped_pe_before == mapped_pe_after,
        {"before": mapped_pe_before, "after": mapped_pe_after})
    add("original_source_unchanged", source_before == source_after,
        {"before": source_before, "after": source_after})

    passed = all(check["ok"] for check in checks)
    result = {
        "schema": "apeiria.ot198.native168-family-source/1",
        "thread": "Apeiria thread 198",
        "issue": "ISSUE-20261011-02-original-fidelity",
        "status": "pass" if passed else "failed",
        "passed": passed,
        "scope": (
            "Null-object branches of H168/H746/H777/H747 on the real "
            "s01_02c choice frontier, plus H168 call-site/frame source facts. "
            "Non-null object methods remain typed unknowns."
        ),
        "source": {
            "original_exe": str(args.source),
            "sha256_before": source_before,
            "sha256_after": source_after,
            "host_launched": False,
            "original_dll_loaded_by_host": False,
            "executed_only_as_unicorn_guest": True,
        },
        "runtime": {
            "python": sys.version.split()[0],
            "python_executable": sys.executable,
            "unicorn_version": __version__,
            "unicorn_runtime": str(runtime),
            "unicorn_library_dir": str(library_dir),
            "dll_directory_registered": cookie is not None,
        },
        "thread_abi": {
            "model": "minimal mapped 32-bit NT_TIB + flat DS/ES/SS + FS-to-TEB",
            "teb_base": f"0x{abi['teb_base']:08X}",
            "gdt_base": f"0x{abi['gdt_base']:08X}",
            "fs_selector": f"0x{abi['fs_selector']:04X}",
            "flat_data_selector": f"0x{abi['flat_data_selector']:04X}",
            "stack_limit": f"0x{STACK_LIMIT:08X}",
            "stack_base": f"0x{STACK_BASE:08X}",
        },
        "source_facts": {
            "handler_table": {
                name: {"index": spec["index"], "va": f"0x{spec['va']:08X}"}
                for name, spec in HANDLERS.items()
            },
            "disassembly": disasm_facts,
            "func_lib": {
                "path": str(FUNC_LIB),
                "sha256": func_lib["hash"],
                "header": func_lib["header"],
                "ss": func_lib["ss"],
                "se": func_lib["se"],
                "h168_site": h168_site,
                "h168_file_offset": func_lib["header"] + h168_site,
                "h168_frame_pushes": pushes,
                "closure_sites": closure_facts,
                "procedure_0x1d4": "0x1D4..0x724",
            },
            "scene": {
                "path": str(SCENE),
                "sha256": scene["hash"],
                "call_site": scene_call_site,
                "call_target": "0x68C0",
                "inner_call_site": "func_lib+0x6988 -> 0x1D4",
            },
            "consumer_log": {
                "path": str(R6_LOG),
                "h491_lines": h491[:2],
                "h497_lines": h497[:4],
                "h168_lines": [line for line in h168 if "index=168" in line or
                               "handler_index=168" in line][:4],
                "h721_handled": len(h721),
                "h721_null": len(h721_null),
                "h721_nonzero": len(h721_nonzero),
            },
        },
        "semantics": {
            "H168": {
                "null_object": "frame[0] == 0 -> -1",
                "non_null": "call object[0]->vtable+0x18(frame[1]); return EAX",
                "actual_frame": [0, 22],
                "actual_result": -1,
                "actual_initialization_required": "none for the null branch",
            },
            "H746": {"null_object": "frame[0] == 0 -> 0",
                      "non_null": "vtable+4 type; 5/0x6E -> +0xA8, 6 -> +0x74"},
            "H777": {"null_object": "frame[0] == 0 -> 4",
                      "non_null": "vtable+4 type 6; vtable+0x78(frame[0..6])"},
            "H747": {"null_object": "frame[0] == 0 -> 0",
                      "non_null": "vtable+4 type; 6 -> vtable+0x90"},
        },
        "guest_cases": guest_cases,
        "tjs_contract": {
            "native": str(NATIVE_TJS),
            "adapter": str(ADAPTER_TJS),
            "native_sha256": sha256_file(NATIVE_TJS),
            "adapter_sha256": sha256_file(ADAPTER_TJS),
            "handler_keys": ["4348736", "4331312", "4333648", "4331392"],
            "install_api": "OTK10Native168AdapterInstall()",
            "contract_api": "OTK10Native168AdapterContract()",
            "syntax_runtime_proof": False,
            "note": "TJS files were checked for the known dictionary/helper pitfalls only; TVP load/run is thread 153/193's fixed-ready gate.",
        },
        "downstream_not_this_module": [
            {"index": 574, "va": "0x41B150",
             "reason": "app+0x150 / 0x44A390 app-state call; not a null wrapper"},
            {"index": 5, "va": "0x4181B0",
             "reason": "selector dispatcher; selector 0 reads app+0xD74; separate app/input domain"},
        ],
        "checks": checks,
    }

    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite historical evidence: {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(json.dumps({
        "status": result["status"],
        "passed": passed,
        "checks": len(checks),
        "failed_checks": [check["name"] for check in checks if not check["ok"]],
        "guest_cases": len(guest_cases),
        "guest_passed": sum(1 for case in guest_cases if case["ok"]),
        "output": str(args.output),
        "output_sha256": sha256_file(args.output),
    }, ensure_ascii=False, indent=2))
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
