#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only OT H4/H5 source probe for ORE_TUBA.EXE.

This inspects only the original PE and emits the selector tables, decoded
case bodies, direct app-state references, the base/derived app constructor
seeds, and H4/H5 call closures. It also statically checks the paired TJS
source/adapter contract. It never launches TVP/game code and does not write to
the original PE. The optional evidence output must be a new file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(r"E:\ZCode Workspace\Galgame")
PROJECT = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
GROUP = PROJECT / "编程组"
REVERSE = GROUP / "逆向引擎"
TOOLS = GROUP / "工具"
EXE = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
EXPECTED_EXE_SHA256 = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"
H4_VA = 0x00417F50
H4_TABLE = 0x00418180
H4_COUNT = 12
H4_DEFAULT = 0x00418179
H5_VA = 0x004181B0
H5_TABLE = 0x00418274
H5_COUNT = 14
H5_DEFAULT = 0x00418271
APP_CONSTRUCTOR_START = 0x00411720
APP_CONSTRUCTOR_END = 0x00411C23
BASE_APP_CONSTRUCTOR_START = 0x0047A1A0
BASE_APP_CONSTRUCTOR_END = 0x0047A554
APP_STATE_FIELDS = {
    0x0150, 0x0D07, 0x0D0A, 0x0D74, 0x0D75, 0x0D77, 0x0D80, 0x0D98,
    0x0E2D, 0x0E2F, 0x0E31, 0x0E33, 0x0E36, 0x0EE4, 0x0EE5,
    0x0EE6, 0x0EE7, 0x0EE8, 0x0EF0,
}
H4_IAT_TARGETS = {
    0x004ED304, 0x004ED364, 0x004ED38C, 0x004ED434, 0x004ED438,
}
NATIVE_TJS = (GROUP / "原作忠实层" / "OT" /
              "ot_source_app_state45_native.tjs")
ADAPTER_TJS = (GROUP / "原作忠实层" / "OT" /
               "ot_source_app_state45_adapter.tjs")

for path in (TOOLS, REVERSE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from pe_min import PE  # noqa: E402
from capstone import CS_ARCH_X86, CS_MODE_32, Cs  # noqa: E402


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hex32(value: int) -> str:
    return "0x%08X" % (value & 0xFFFFFFFF)


def disasm(pe: PE, va: int, size: int) -> list[dict[str, Any]]:
    off = pe.rva_to_off(va - pe.image_base)
    if off is None:
        raise ValueError("VA not mapped: " + hex32(va))
    code = pe.data[off:off + size]
    engine = Cs(CS_ARCH_X86, CS_MODE_32)
    rows = []
    for ins in engine.disasm(code, va):
        rows.append({
            "va": hex32(ins.address),
            "bytes": ins.bytes.hex(),
            "mnemonic": ins.mnemonic,
            "op_str": ins.op_str,
        })
    return rows


def tracked_member_ops(pe: PE, va: int, size: int,
                       fields: set[int]) -> list[dict[str, Any]]:
    off = pe.rva_to_off(va - pe.image_base)
    if off is None:
        raise ValueError("VA not mapped: " + hex32(va))
    engine = Cs(CS_ARCH_X86, CS_MODE_32)
    engine.detail = True
    rows = []
    for ins in engine.disasm(pe.data[off:off + size], va):
        for index, operand in enumerate(ins.operands):
            if operand.type != 3 or operand.mem.disp not in fields:
                continue
            rows.append({
                "va": hex32(ins.address),
                "mnemonic": ins.mnemonic,
                "op_str": ins.op_str,
                "field_offset": hex(operand.mem.disp),
                "base_reg": ins.reg_name(operand.mem.base),
                "width_bits": operand.size * 8,
                "access": ("write" if index == 0 and ins.mnemonic in
                           {"mov", "movzx", "movsx", "and", "or", "add",
                            "sub", "inc", "dec", "xchg", "xadd"}
                           else "read"),
            })
    return rows


def tjs_source_contract() -> dict[str, Any]:
    native = NATIVE_TJS.read_bytes()
    adapter = ADAPTER_TJS.read_bytes()
    native_text = native.decode("utf-8")
    adapter_text = adapter.decode("utf-8")
    native_needles = [
        "OTK10SourceAppState45H4(framePtr)",
        "OTK10SourceAppState45H5(framePtr)",
        "OTK10SourceAppState45H4VA = 0x417F50",
        "OTK10SourceAppState45H5VA = 0x4181B0",
        'OTK10SourceAppState45SeedField(0x0D07, 2,',
        'OTK10SourceAppState45SeedField(0x0D0A, 1,',
        'OTK10SourceAppState45SeedField(0x0D74, 1,',
        'OTK10SourceAppState45SeedField(0x0D75, 0,',
        'OTK10SourceAppState45SeedField(0x0D77, 0,',
        'else if (selector == 12) offset = 0x0EF0;',
        'OTK10_SOURCE_APP_STATE45_TYPED_GAP',
    ]
    adapter_needles = [
        'table[OTK10SourceAppState45AdapterKeys[0]] = OTK10SourceAppState45H4',
        'table[OTK10SourceAppState45AdapterKeys[1]] = OTK10SourceAppState45H5',
        'bundle.native.vector',
    ]
    missing = (["native:" + needle for needle in native_needles
                if needle not in native_text] +
               ["adapter:" + needle for needle in adapter_needles
                if needle not in adapter_text])
    expected_keys = ('OTK10SourceAppState45AdapterKeys = ["%d", "%d"]' %
                     (H4_VA, H5_VA))
    if expected_keys not in adapter_text:
        missing.append("adapter:" + expected_keys)
    if "4290384" in adapter_text:
        missing.append("adapter:stale incorrect H4 key 4290384")
    if missing:
        raise AssertionError("TJS source/adapter contract mismatch: " +
                             "; ".join(missing))
    return {
        "static_contract": "pass",
        "native": {"path": str(NATIVE_TJS), "sha256": sha256(native),
                   "bytes": len(native)},
        "adapter": {"path": str(ADAPTER_TJS), "sha256": sha256(adapter),
                    "bytes": len(adapter)},
        "asserted": {
            "native_needles": len(native_needles),
            "adapter_needles": len(adapter_needles),
            "mapping": {"index4_va": hex32(H4_VA),
                        "index5_va": hex32(H5_VA),
                        "keys": [str(H4_VA), str(H5_VA)]},
            "stale_key_rejected": "4290384",
            "seeded_base_ctor_fields": ["0xD07=2", "0xD0A=1",
                                        "0xD74=1", "0xD75=0", "0xD77=0"],
            "unresolved_source_initial_field": "app+0xEF0",
        },
        "limit": "Static contract check only; it does not parse or execute TJS.",
    }


def jump_targets(pe: PE, table_va: int, count: int) -> list[int]:
    off = pe.rva_to_off(table_va - pe.image_base)
    if off is None:
        raise ValueError("table not mapped: " + hex32(table_va))
    return list(struct.unpack_from("<%dI" % count, pe.data, off))


def case_rows(pe: PE, targets: list[int], default_va: int) -> list[dict[str, Any]]:
    boundaries = sorted(set(targets) | {default_va})
    rows = []
    for selector, target in enumerate(targets):
        later = [boundary for boundary in boundaries if boundary > target]
        end = min(later) if later else default_va
        body = disasm(pe, target, end - target)
        rows.append({
            "selector": selector,
            "entry_va": hex32(target),
            "end_exclusive_va": hex32(end),
            "instructions": body,
        })
    return rows


def scan_d74(pe: PE) -> list[dict[str, str]]:
    engine = Cs(CS_ARCH_X86, CS_MODE_32)
    rows = []
    for section in pe.sections:
        if section["rawsize"] == 0:
            continue
        va = pe.image_base + section["vaddr"]
        data = pe.data[section["rawptr"]:section["rawptr"] + section["rawsize"]]
        for ins in engine.disasm(data, va):
            text = (ins.mnemonic + " " + ins.op_str).lower()
            if "0xd74" not in text:
                continue
            first = ins.op_str.split(",", 1)[0].strip().lower()
            access = "write" if "ptr [" in first else "read-or-address"
            rows.append({
                "va": hex32(ins.address),
                "access": access,
                "mnemonic": ins.mnemonic,
                "op_str": ins.op_str,
            })
    return rows


def scan_app_state_fields(pe: PE) -> dict[str, list[dict[str, str]]]:
    engine = Cs(CS_ARCH_X86, CS_MODE_32)
    engine.detail = True
    fields = {hex32(offset): [] for offset in sorted(APP_STATE_FIELDS)}
    write_ops = {"mov", "movzx", "movsx", "and", "or", "add", "sub",
                 "inc", "dec", "xchg", "xadd"}
    for section in pe.sections:
        if section["rawsize"] == 0:
            continue
        va = pe.image_base + section["vaddr"]
        data = pe.data[section["rawptr"]:section["rawptr"] + section["rawsize"]]
        for ins in engine.disasm(data, va):
            for index, operand in enumerate(ins.operands):
                if operand.type != 3 or operand.mem.disp not in APP_STATE_FIELDS:
                    continue
                offset = operand.mem.disp
                access = "write" if index == 0 and ins.mnemonic in write_ops else "read"
                fields[hex32(offset)].append({
                    "va": hex32(ins.address),
                    "access": access,
                    "mnemonic": ins.mnemonic,
                    "op_str": ins.op_str,
                    "base_reg": ins.reg_name(operand.mem.base),
                    "width_bits": operand.size * 8,
                })
    return fields


def direct_call_refs(pe: PE, targets: set[int]) -> dict[str, list[str]]:
    engine = Cs(CS_ARCH_X86, CS_MODE_32)
    engine.detail = True
    found = {hex32(target): [] for target in targets}
    for section in pe.sections:
        if section["rawsize"] == 0:
            continue
        va = pe.image_base + section["vaddr"]
        data = pe.data[section["rawptr"]:section["rawptr"] + section["rawsize"]]
        for ins in engine.disasm(data, va):
            if ins.mnemonic != "call" or not ins.operands:
                continue
            operand = ins.operands[0]
            if operand.type == 2 and operand.imm in targets:
                found[hex32(operand.imm)].append(hex32(ins.address))
    return found


def direct_call_refs_in_range(pe: PE, start: int, end: int) -> list[dict[str, str]]:
    engine = Cs(CS_ARCH_X86, CS_MODE_32)
    engine.detail = True
    found = []
    for section in pe.sections:
        if section["rawsize"] == 0:
            continue
        va = pe.image_base + section["vaddr"]
        data = pe.data[section["rawptr"]:section["rawptr"] + section["rawsize"]]
        for ins in engine.disasm(data, va):
            if ins.mnemonic != "call" or not ins.operands:
                continue
            operand = ins.operands[0]
            if operand.type == 2 and start <= operand.imm < end:
                found.append({"call_va": hex32(ins.address),
                              "target_va": hex32(operand.imm)})
    return found


def address_refs(pe: PE, targets: set[int]) -> dict[str, list[str]]:
    engine = Cs(CS_ARCH_X86, CS_MODE_32)
    found = {hex32(target): [] for target in targets}
    for section in pe.sections:
        if section["rawsize"] == 0:
            continue
        va = pe.image_base + section["vaddr"]
        data = pe.data[section["rawptr"]:section["rawptr"] + section["rawsize"]]
        for ins in engine.disasm(data, va):
            op_str = ins.op_str.lower()
            for target in targets:
                if hex(target).lower() in op_str:
                    found[hex32(target)].append(hex32(ins.address))
    return found


def iat_symbols(pe: PE, targets: set[int]) -> dict[str, dict[str, str]]:
    if len(pe.ddirs) < 2:
        return {}
    import_rva, import_size = pe.ddirs[1]
    off = pe.rva_to_off(import_rva)
    if off is None:
        return {}
    wanted = set(targets)
    found: dict[str, dict[str, str]] = {}
    cursor = off
    while cursor + 20 <= len(pe.data):
        ilt, timestamp, forwarder, name_rva, iat_rva = struct.unpack_from(
            "<IIIII", pe.data, cursor)
        if not any((ilt, timestamp, forwarder, name_rva, iat_rva)):
            break
        dll_data = pe.read_rva(name_rva, 256) or b""
        dll = dll_data.split(b"\0", 1)[0].decode("ascii", errors="replace")
        lookup_off = pe.rva_to_off(ilt or iat_rva)
        index = 0
        if lookup_off is not None:
            while lookup_off + index * 4 + 4 <= len(pe.data):
                value = struct.unpack_from("<I", pe.data, lookup_off + index * 4)[0]
                if value == 0:
                    break
                if value & 0x80000000:
                    symbol = "#" + str(value & 0xFFFF)
                else:
                    symbol_data = pe.read_rva(value + 2, 256) or b""
                    symbol = symbol_data.split(b"\0", 1)[0].decode(
                        "ascii", errors="replace")
                iat_va = pe.image_base + iat_rva + index * 4
                if iat_va in wanted:
                    found[hex32(iat_va)] = {"dll": dll, "symbol": symbol}
                index += 1
        cursor += 20
        if import_size and cursor - off >= import_size:
            break
    return found


def run_guest_component(pe: PE) -> dict[str, Any]:
    unicorn_root = ROOT / "工具" / "unicorn-2.1.4-py314"
    sys.path.insert(0, str(unicorn_root))
    sys.path.insert(0, str(TOOLS))
    from unicorn import UC_HOOK_CODE, UC_PROT_ALL  # noqa: E402
    from unicorn.x86_const import UC_X86_REG_ESP  # noqa: E402
    from lucifen_vm_micro import map_pe  # noqa: E402
    from lucifen_cdecl_probe import invoke_cdecl  # noqa: E402

    app = 0x01001000
    frame = 0x01004000
    iat_stubs = {
        0x004ED304: (0x03000100, "IsWindow", 1, 4),
        0x004ED364: (0x03000120, "DrawMenuBar", 1, 4),
        0x004ED38C: (0x03000140, "EnableMenuItem", 0, 12),
        0x004ED434: (0x03000160, "GetWindowLongA", 0x00010000, 8),
        0x004ED438: (0x03000180, "SetWindowLongA", 0x00010000, 12),
    }
    uc = map_pe(pe)
    uc.mem_map(0x03000000, 0x1000, UC_PROT_ALL)
    uc.mem_write(app, b"\xCC" * 0x2000)
    uc.mem_write(0x00503248, struct.pack("<I", app))

    def w8(address: int, value: int) -> None:
        uc.mem_write(address, bytes((value & 0xFF,)))

    def w16(address: int, value: int) -> None:
        uc.mem_write(address, struct.pack("<H", value & 0xFFFF))

    def w32(address: int, value: int) -> None:
        uc.mem_write(address, struct.pack("<I", value & 0xFFFFFFFF))

    def r8(address: int) -> int:
        return uc.mem_read(address, 1)[0]

    def r16(address: int) -> int:
        return struct.unpack("<H", uc.mem_read(address, 2))[0]

    def r32(address: int) -> int:
        return struct.unpack("<I", uc.mem_read(address, 4))[0]

    # These fixture values are the independently disassembled base/derived
    # app-constructor writes. All other bytes remain a conspicuous 0xCC fixture
    # sentinel; this does not execute either constructor.
    for offset, value in ((0x0E2D, 0), (0x0E2F, 1), (0x0E31, 1),
                          (0x0E36, 1), (0x0EE4, 1), (0x0EE5, 0),
                          (0x0EE6, 0), (0x0EE7, 0), (0x0EE8, 1),
                          (0x0D07, 2), (0x0D0A, 1), (0x0D74, 1),
                          (0x0D77, 0)):
        w8(app + offset, value)
    w16(app + 0x0D75, 0)
    w16(app + 0x0E33, 0x0200)

    api_trace: list[dict[str, Any]] = []
    for iat, (stub, name, result, pop_bytes) in iat_stubs.items():
        code = b"\xB8" + struct.pack("<I", result) + b"\xC2" + struct.pack("<H", pop_bytes)
        uc.mem_write(stub, code)
        w32(iat, stub)

    stub_by_va = {item[0]: (name, pop_bytes) for item in iat_stubs.values()
                  for name, pop_bytes in [(item[1], item[3])]}

    def on_stub(machine, address, _size, _user_data):
        spec = stub_by_va.get(address)
        if spec is None:
            return
        name, _pop_bytes = spec
        sp = machine.reg_read(UC_X86_REG_ESP)
        argc = {"IsWindow": 1, "DrawMenuBar": 1, "EnableMenuItem": 3,
                "GetWindowLongA": 2, "SetWindowLongA": 3}[name]
        args = list(struct.unpack("<%dI" % argc,
                                  machine.mem_read(sp + 4, argc * 4)))
        api_trace.append({"api": name, "args_u32": args})

    uc.hook_add(UC_HOOK_CODE, on_stub)

    def frame_call(address: int, selector: int, value: int = 0) -> int:
        uc.mem_write(frame, struct.pack("<II", selector & 0xFFFFFFFF,
                                        value & 0xFFFFFFFF))
        return invoke_cdecl(uc, address, [frame]) & 0xFFFFFFFF

    source_ctor_h5_initial = []
    for selector, expected in ((0, 1), (2, 0), (3, 0), (11, 1)):
        actual = frame_call(H5_VA, selector)
        if actual != expected:
            raise AssertionError(
                "H5 constructor-seeded selector %d mismatch: got=%x expected=%x" %
                (selector, actual, expected))
        source_ctor_h5_initial.append({"selector": selector,
                                       "observed": actual,
                                       "expected": expected})
    if r8(app + 0x0D07) != 2 or r8(app + 0x0D0A) != 1:
        raise AssertionError("base constructor selector gates were not seeded")

    source_ctor_h4_idempotent = []
    for selector, value in ((7, 1), (11, 1)):
        before_trace = len(api_trace)
        if frame_call(H4_VA, selector, value) != 0:
            raise AssertionError("H4 constructor-state selector did not return 0")
        if len(api_trace) != before_trace:
            raise AssertionError("H4 constructor-state no-op called host APIs")
        source_ctor_h4_idempotent.append({"selector": selector,
                                          "input": value,
                                          "api_calls": []})

    h4_rows = []
    h4_expected: dict[int, tuple[int, int, int]] = {
        0: (0x0D74, 1, 0xA5),
        1: (0x0E2D, 1, 0x12345678),
        2: (0x0D77, 1, 0x5A),
        3: (0x0D75, 2, 0xBEEF),
        4: (0x0E2F, 1, 0x66),
        5: (0x0E31, 1, 0x77),
        6: (0x0E33, 2, 0xABCD),
        8: (0x0EE5, 1, 0x11),
        9: (0x0EE6, 1, 0x22),
        10: (0x0EE7, 1, 0x33),
    }
    for selector, (offset, width, value) in h4_expected.items():
        before_trace = len(api_trace)
        ret = frame_call(H4_VA, selector, value)
        actual = r8(app + offset) if width == 1 else r16(app + offset)
        expected = ((1 if value != 0 else 0) if selector == 1 else
                    ((value & 0xFF) if width == 1 else (value & 0xFFFF)))
        if selector == 1:
            actual_aux = r8(app + 0x194E)
            if actual_aux != 1:
                raise AssertionError("H4 selector 1 did not mirror normalized flag to app+0x194E")
        if selector == 6 and r16(0x004FC500) != expected:
            raise AssertionError("H4 selector 6 did not update external word 0x4FC500")
        if ret != 0 or actual != expected:
            raise AssertionError("H4 selector %d mismatch: ret=%d actual=%x expected=%x" %
                                 (selector, ret, actual, expected))
        h4_rows.append({"selector": selector, "return": ret,
                        "field_offset": hex(offset), "width_bytes": width,
                        "input": hex(value), "observed": hex(actual),
                        "api_calls": api_trace[before_trace:]})

    # H4 selector 1 booleanizes a full dword. H4 selector 7 has an idempotent
    # branch and a changed branch whose menu closure is supplied by IAT stubs.
    frame_call(H4_VA, 1, 0)
    if r8(app + 0x0E2D) != 0 or r8(app + 0x194E) != 0:
        raise AssertionError("H4 selector 1 zero did not normalize both flags")
    before_trace = len(api_trace)
    if frame_call(H4_VA, 7, 1) != 0 or len(api_trace) != before_trace:
        raise AssertionError("H4 selector 7 idempotent branch made side-effect calls")
    w32(app + 0x0D98, 0)
    if frame_call(H4_VA, 7, 0) != 0 or r8(app + 0x0EE4) != 0:
        raise AssertionError("H4 selector 7 no-menu update mismatch")
    before_trace = len(api_trace)
    w32(app + 0x0D98, 0x2222)
    w32(app + 0x0150, 0x3333)
    if frame_call(H4_VA, 7, 1) != 0 or r8(app + 0x0EE4) != 1:
        raise AssertionError("H4 selector 7 menu update mismatch")
    selector7_calls = api_trace[before_trace:]
    if [row["api"] for row in selector7_calls] != [
            "EnableMenuItem", "EnableMenuItem", "DrawMenuBar"]:
        raise AssertionError("H4 selector 7 API closure mismatch")

    # H4 selector 11 is gated by app+0xD07, updates the style/window/menu,
    # and conditionally touches the secondary window when the gate is 2.
    w32(app + 0x0D07, 0)
    w8(app + 0x0EE8, 1)
    before_trace = len(api_trace)
    if frame_call(H4_VA, 11, 0) != 0 or r8(app + 0x0EE8) != 1 or len(api_trace) != before_trace:
        raise AssertionError("H4 selector 11 disabled gate mismatch")
    w32(app + 0x0D07, 1)
    before_trace = len(api_trace)
    if frame_call(H4_VA, 11, 0) != 0 or r8(app + 0x0EE8) != 0:
        raise AssertionError("H4 selector 11 main window update mismatch")
    selector11_calls = api_trace[before_trace:]
    if [row["api"] for row in selector11_calls] != [
            "GetWindowLongA", "SetWindowLongA", "EnableMenuItem", "DrawMenuBar"]:
        raise AssertionError("H4 selector 11 main-window API closure mismatch")
    w8(app + 0x0EE8, 1)
    w32(app + 0x0D07, 2)
    w32(app + 0x0D0A, 1)
    w32(app + 0x0D80, 0x4444)
    before_trace = len(api_trace)
    if frame_call(H4_VA, 11, 0) != 0 or r8(app + 0x0EE8) != 0:
        raise AssertionError("H4 selector 11 secondary-window update mismatch")
    selector11_secondary_calls = api_trace[before_trace:]
    if [row["api"] for row in selector11_secondary_calls] != [
            "GetWindowLongA", "SetWindowLongA", "EnableMenuItem", "DrawMenuBar",
            "IsWindow", "GetWindowLongA", "SetWindowLongA"]:
        raise AssertionError("H4 selector 11 secondary-window API closure mismatch")
    if frame_call(H4_VA, 12, 0xDEADBEEF) != 0:
        raise AssertionError("H4 out-of-range selector did not return 0")

    # H5 selector table is a direct read family with one D07 conditional gate.
    h5_fields = [
        (0x0D74, 1), (0x0E2D, 1), (0x0D77, 1), (0x0D75, 2),
        (0x0E2F, 1), (0x0E31, 1), (0x0E33, 2), (0x0EE4, 1),
        (0x0EE5, 1), (0x0EE6, 1), (0x0EE7, 1), (0x0EE8, 1),
        (0x0EF0, 1), (0x0E36, 1),
    ]
    for selector, (offset, width) in enumerate(h5_fields):
        value = (0x31 + selector * 7) & (0xFFFF if width == 2 else 0xFF)
        if width == 1:
            w8(app + offset, value)
        else:
            w16(app + offset, value)
    w8(app + 0x0D07, 1)
    for selector, (offset, width) in enumerate(h5_fields):
        actual = frame_call(H5_VA, selector)
        expected = r8(app + offset) if width == 1 else r16(app + offset)
        if actual != expected:
            raise AssertionError("H5 selector %d mismatch: actual=%x expected=%x" %
                                 (selector, actual, expected))
    w8(app + 0x0D07, 0)
    if frame_call(H5_VA, 11) != 0:
        raise AssertionError("H5 selector 11 zero-gate return mismatch")
    if frame_call(H5_VA, 14) != 0 or frame_call(H5_VA, 0xFFFFFFFF) != 0:
        raise AssertionError("H5 out-of-range selector did not return 0")

    return {
        "schema": "apeiria.ot209.app-state45-unicorn/1",
        "execution": "original ORE_TUBA.EXE PE functions as an x86 Unicorn guest; no host process/game/TVP started",
        "fixture": {
            "app_address": hex32(app),
            "global_app_slot": hex32(0x00503248),
            "unknown_bytes_prefilled": "0xCC; fixture sentinel, not claimed original initial state",
            "constructor_values_prefilled_from_static_evidence": {
                "byte_offsets": {hex(offset): value for offset, value in
                                 ((0x0E2D, 0), (0x0E2F, 1), (0x0E31, 1),
                                  (0x0E36, 1), (0x0EE4, 1), (0x0EE5, 0),
                                  (0x0EE6, 0), (0x0EE7, 0), (0x0EE8, 1),
                                  (0x0D07, 2), (0x0D0A, 1), (0x0D74, 1),
                                  (0x0D77, 0))},
                "word_offsets": {"0xd75": 0, "0xe33": 0x200},
            },
        },
        "h4": {"selector_count": H4_COUNT, "data_and_boolean_cases": h4_rows,
               "constructor_state_idempotent_cases": source_ctor_h4_idempotent,
               "selector7_menu_calls": selector7_calls,
               "selector11_main_calls": selector11_calls,
               "selector11_secondary_calls": selector11_secondary_calls,
               "default_selector12_return": 0},
        "h5": {"selector_count": H5_COUNT,
               "constructor_seeded_initial_cases": source_ctor_h5_initial,
               "all_selector_returns_match_field_reads": True,
               "selector11_disabled_gate_return": 0,
               "default_selectors_14_and_u32_max_return": 0},
        "import_stubs": {hex(iat): {"name": name, "stub_va": hex(stub)}
                         for iat, (stub, name, _result, _pop) in iat_stubs.items()},
        "limit": "Unicorn validates original handler semantics and call closure using a synthetic app buffer prefilled from static base/derived ctor evidence; it does not execute constructors or establish candidate app-memory availability or runtime selector frequency",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    pe = PE(str(EXE))
    digest = sha256(pe.data)
    if digest != EXPECTED_EXE_SHA256:
        raise ValueError("wrong PE build: " + digest)
    if pe.machine != 0x14C or pe.image_base != 0x00400000:
        raise ValueError("unexpected PE machine/image base")

    h4_targets = jump_targets(pe, H4_TABLE, H4_COUNT)
    h5_targets = jump_targets(pe, H5_TABLE, H5_COUNT)
    h4_rows = case_rows(pe, h4_targets, H4_DEFAULT)
    h5_rows = case_rows(pe, h5_targets, H5_DEFAULT)
    guest = run_guest_component(pe)
    source_contract = tjs_source_contract()
    d74_refs = scan_d74(pe)
    app_fields = scan_app_state_fields(pe)
    constructor_rows = disasm(
        pe, APP_CONSTRUCTOR_START,
        APP_CONSTRUCTOR_END - APP_CONSTRUCTOR_START)
    base_constructor_rows = disasm(
        pe, BASE_APP_CONSTRUCTOR_START,
        BASE_APP_CONSTRUCTOR_END - BASE_APP_CONSTRUCTOR_START)
    tracked_constructor_fields = {
        0x0D07, 0x0D0A, 0x0D74, 0x0D75, 0x0D77, 0x0D80, 0x0D98,
        0x0E2D, 0x0E2F, 0x0E31, 0x0E33, 0x0E36,
        0x0EE4, 0x0EE5, 0x0EE6, 0x0EE7, 0x0EE8, 0x0EF0,
    }
    base_member_ops = tracked_member_ops(
        pe, BASE_APP_CONSTRUCTOR_START,
        BASE_APP_CONSTRUCTOR_END - BASE_APP_CONSTRUCTOR_START,
        tracked_constructor_fields)
    derived_member_ops = tracked_member_ops(
        pe, APP_CONSTRUCTOR_START,
        APP_CONSTRUCTOR_END - APP_CONSTRUCTOR_START,
        tracked_constructor_fields)
    expected_constructor_ops = {
        "0x0047A1BC": "mov esi, ecx",
        "0x0047A1CF": "xor ebx, ebx",
        "0x0047A2E8": "mov byte ptr [esi + 0xd0a], 1",
        "0x0047A2F6": "mov byte ptr [esi + 0xd07], 2",
        "0x0047A414": "mov byte ptr [esi + 0xd74], 1",
        "0x0047A41B": "mov word ptr [esi + 0xd75], bx",
        "0x0047A422": "mov byte ptr [esi + 0xd77], bl",
        "0x0041173B": "mov esi, ecx",
        "0x00411742": "call 0x47a1a0",
        "0x0041176A": "mov byte ptr [esi + 0xe2d], bl",
        "0x00411777": "mov byte ptr [esi + 0xe2f], 1",
        "0x00411785": "mov byte ptr [esi + 0xe31], 1",
        "0x00411792": "mov word ptr [esi + 0xe33], 0x200",
        "0x004117A2": "mov byte ptr [esi + 0xe36], 1",
        "0x00411A3D": "mov byte ptr [esi + 0xee4], 1",
        "0x00411A44": "mov byte ptr [esi + 0xee5], bl",
        "0x00411A4A": "mov byte ptr [esi + 0xee6], bl",
        "0x00411A50": "mov byte ptr [esi + 0xee7], bl",
        "0x00411A56": "mov byte ptr [esi + 0xee8], 1",
        "0x00411B97": "mov dword ptr [0x503248], esi",
    }
    code_by_va = {
        row["va"]: row["mnemonic"] + " " + row["op_str"]
        for row in base_constructor_rows + constructor_rows
    }
    mismatched_constructor_ops = {
        va: {"expected": expected, "observed": code_by_va.get(va)}
        for va, expected in expected_constructor_ops.items()
        if code_by_va.get(va) != expected
    }
    if mismatched_constructor_ops:
        raise AssertionError("constructor source evidence mismatch: " +
                             json.dumps(mismatched_constructor_ops,
                                        sort_keys=True))
    h4_iat = iat_symbols(pe, H4_IAT_TARGETS)

    output = {
        "schema": "apeiria.ot209.app-state45-source-probe/1",
        "thread": "Apeiria thread 209",
        "issue": "ISSUE-20261011-02-original-fidelity",
        "source": {
            "path": str(EXE),
            "sha256": digest,
            "bytes": len(pe.data),
            "machine": hex(pe.machine),
            "image_base": hex(pe.image_base),
        },
        "dispatchers": {
            "H4": {
                "index": 4,
                "va": hex32(H4_VA),
                "selector_count": H4_COUNT,
                "selector_frame_word": 0,
                "value_frame_offset": "+4",
                "table_va": hex32(H4_TABLE),
                "default_va": hex32(H4_DEFAULT),
                "targets": [hex32(v) for v in h4_targets],
                "cases": h4_rows,
            },
            "H5": {
                "index": 5,
                "va": hex32(H5_VA),
                "selector_count": H5_COUNT,
                "selector_frame_word": 0,
                "table_va": hex32(H5_TABLE),
                "default_va": hex32(H5_DEFAULT),
                "targets": [hex32(v) for v in h5_targets],
                "cases": h5_rows,
            },
        },
        "app_state_d74": {
            "direct_pe_references": d74_refs,
            "section_scan_direct_write_hits": sum(
                row["access"] == "write" for row in d74_refs),
            "known_verified_direct_write_sites": [
                {"va": "0x0047A414", "role": "base app constructor seed",
                 "instruction": "mov byte ptr [esi + 0xd74], 1",
                 "effect": "initial value 1"},
                {"va": "0x00417F74", "role": "H4 selector 0 setter",
                 "instruction": "mov byte ptr [esi + 0xd74], al",
                 "effect": "runtime value from frame+4"},
            ],
            "static_scan_scope": "linear disassembly of PE sections; direct 0xD74 operands only; this can miss unaligned function starts and is not a complete unique-writer proof",
            "correction": "r14 focused app-D74 scan reported H4 as sole writer; base app ctor store at 0x47A414 disproves uniqueness",
        },
        "app_state45_direct_field_references": app_fields,
        "app_constructor": {
            "start": hex32(APP_CONSTRUCTOR_START),
            "end_exclusive": hex32(APP_CONSTRUCTOR_END),
            "instructions": constructor_rows,
            "global_app_store_va": "0x00411B97",
            "base_app_constructor_va": hex32(BASE_APP_CONSTRUCTOR_START),
            "base_app_constructor_call_va": "0x00411742",
            "base_app_constructor_call_refs": direct_call_refs(
                pe, {BASE_APP_CONSTRUCTOR_START}),
            "tracked_direct_member_ops": derived_member_ops,
            "source_seed_chain": {
                "base_fields": [
                    {"offset": "0xD0A", "value": 1,
                     "instruction": "0x0047A2E8 mov byte ptr [esi + 0xd0a], 1"},
                    {"offset": "0xD07", "value": 2,
                     "instruction": "0x0047A2F6 mov byte ptr [esi + 0xd07], 2"},
                    {"offset": "0xD74", "value": 1,
                     "instruction": "0x0047A414 mov byte ptr [esi + 0xd74], 1"},
                    {"offset": "0xD75", "value": 0, "width_bytes": 2,
                     "instruction": "0x0047A41B mov word ptr [esi + 0xd75], bx; bx=0 from 0x0047A1CF"},
                    {"offset": "0xD77", "value": 0, "width_bytes": 1,
                     "instruction": "0x0047A422 mov byte ptr [esi + 0xd77], bl; bl=0 from 0x0047A1CF"},
                ],
                "derived_fields": [
                    {"offset": "0xE2D", "value": 0, "instruction_va": "0x0041176A"},
                    {"offset": "0xE2F", "value": 1, "instruction_va": "0x00411777"},
                    {"offset": "0xE31", "value": 1, "instruction_va": "0x00411785"},
                    {"offset": "0xE33", "value": 512, "width_bytes": 2, "instruction_va": "0x00411792"},
                    {"offset": "0xE36", "value": 1, "instruction_va": "0x004117A2"},
                    {"offset": "0xEE4", "value": 1, "instruction_va": "0x00411A3D"},
                    {"offset": "0xEE5", "value": 0, "instruction_va": "0x00411A44"},
                    {"offset": "0xEE6", "value": 0, "instruction_va": "0x00411A4A"},
                    {"offset": "0xEE7", "value": 0, "instruction_va": "0x00411A50"},
                    {"offset": "0xEE8", "value": 1, "instruction_va": "0x00411A56"},
                ],
                "all_seed_rows_validated": True,
            },
            "known_limit": "explicit base/derived stores establish the listed constructor values; untouched app members and host-created window/menu fields remain unproven",
        },
        "base_app_constructor": {
            "start": hex32(BASE_APP_CONSTRUCTOR_START),
            "end_exclusive": hex32(BASE_APP_CONSTRUCTOR_END),
            "instructions": base_constructor_rows,
            "tracked_direct_member_ops": base_member_ops,
            "this_register_prologue": base_constructor_rows[:13],
            "known_limit": "records direct member accesses in the base ctor body; it does not claim allocator bytes or transitive helper effects for untouched fields",
        },
        "app_constructor_caller": {
            "va": "0x004116F0",
            "instructions": disasm(pe, 0x004116F0, 0x24),
            "constructor_refs": direct_call_refs(pe, {APP_CONSTRUCTOR_START}),
            "scope": "the wrapper passes a stack-relative object address to the derived constructor; this does not determine untouched bytes in the object",
        },
        "field_initialization_windows": [
            {"start": hex32(0x004116F0), "end_exclusive": hex32(0x00411800),
             "instructions": disasm(pe, 0x004116F0, 0x110)},
            {"start": hex32(0x00411A20), "end_exclusive": hex32(0x00411C23),
             "instructions": disasm(pe, 0x00411A20, 0x203)},
            {"start": hex32(0x00412E40), "end_exclusive": hex32(0x00412E70),
             "instructions": disasm(pe, 0x00412E40, 0x30)},
            {"start": hex32(0x004131C0), "end_exclusive": hex32(0x004131E0),
             "instructions": disasm(pe, 0x004131C0, 0x20)},
        ],
        "h5_call_closure": {
            "status": "H5 selector bodies are direct app-field reads; no helper or indirect call in selectors 0..13",
            "default_selector_path": "index > 13 -> EAX=0",
        },
        "h4_side_effect_call_closure": {
            "selectors_with_external_calls": [7, 11],
            "call_targets": {hex32(v): v in H4_IAT_TARGETS for v in sorted(H4_IAT_TARGETS)},
            "iat_symbols": h4_iat,
            "static_instruction_refs": address_refs(pe, H4_IAT_TARGETS),
            "known_limit": "selector 7 and 11 side effects need target-window/menu APIs; unsupported changed-state path must stay typed",
        },
        "tjs_source_contract": source_contract,
        "guest": guest,
        "runtime_scope": "static PE source probe only; no original EXE process, game, TVP, or scene started",
    }

    encoded = json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        path = args.out.resolve()
        if path.exists():
            raise FileExistsError("refusing to overwrite: " + str(path))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(encoded, encoding="utf-8")
        print(json.dumps({"out": str(path), "sha256": sha256(encoded.encode("utf-8")),
                          "bytes": len(encoded.encode("utf-8")),
                          "H4_selectors": len(h4_rows), "H5_selectors": len(h5_rows),
                          "D74_known_verified_direct_writes": len(
                              output["app_state_d74"]["known_verified_direct_write_sites"]),
                          "D74_section_scan_hits": output["app_state_d74"][
                              "section_scan_direct_write_hits"]},
                         ensure_ascii=False, indent=2))
    else:
        print(encoded, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
