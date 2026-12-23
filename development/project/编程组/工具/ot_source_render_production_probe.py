#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Focused production-closure probe for Apeiria thread 201.

Three independent checks:

1. Static TJS contract check for ot_source_render_production_native.tjs and
   ot_source_render_production_adapter.tjs (producer field order, clock
   selector rule, manager clear path, motion/layer binding API use).
2. Real host winmm!timeGetDevCaps observation on this machine.  The selector
   is derived with the original 0x438DC0 rule; no guessed selector is written.
3. Original-PE Unicorn guest:
   - executes the real owner factory 0x40F0A0 / initializer 0x476160 and
     records the produced 0xDC owner fields (+0x8C/+0x94/+0x98/+0x9C/+0xA0/
     +0xA4/+0xA8, vtable 0x4EDBDC, surface vtable 0x4EE290),
   - executes the real 0x50 context constructor 0x4574F0 and bind 0x4576D0 and
     records the proven interface fields (+0x20/+0x38/+0x4A),
   - executes the real H532 0x41FE60 -> 0x457E60 -> manager 0x47DEE0 with the
     real owner and a host-interface context, then H207, H209 and the real
     manager clear 0x47E210.

The guest never executes ORE_TUBA.EXE on Windows and never starts TVP/game/GUI.
Graphics internals (allocator, surface init/create, 0x441E20 raster helper,
free) are explicit fixtures; the evidence proves ABI/fields/order, not pixels.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import sys
from typing import Any

PROGRAM = Path(__file__).resolve().parents[1]
TOOLS = PROGRAM / "工具"
REVERSE = PROGRAM / "逆向引擎"
for module_path in (TOOLS, REVERSE):
    if str(module_path) not in sys.path:
        sys.path.insert(0, str(module_path))

EXE_PATH = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
EXPECTED_EXE_SHA256 = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"
NATIVE_TJS = PROGRAM / "原作忠实层" / "OT" / "ot_source_render_production_native.tjs"
ADAPTER_TJS = PROGRAM / "原作忠实层" / "OT" / "ot_source_render_production_adapter.tjs"
UNICORN_RUNTIME = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
    r"\dispatch-20261103-thread169-ot-family208\runtime")

MANAGER_GLOBAL = 0x00503214
CLOCK_SELECTOR = 0x00503869
MANAGER_CTOR = 0x00411A95
MANAGER_CTOR_DONE = 0x00411ACB
MANAGER_BIND = 0x0041356E
MANAGER_BIND_DONE = 0x0041358D
MANAGER_ADD = 0x0047DEE0
MANAGER_CLEAR = 0x0047E210
OWNER_FACTORY = 0x0040F0A0
OWNER_FACTORY_CLEANUP = 0x34
OWNER_INITIALIZER = 0x00476160
CONTEXT_CTOR = 0x004574F0
CONTEXT_BIND = 0x004576D0
CONTEXT_BIND_CLEANUP = 0x1C
H532 = 0x0041FE60
H532_CONSTRUCTOR = 0x00457E60
H207 = 0x00426540
H209 = 0x00426580
SURFACE_INIT = 0x0043F9E0
SURFACE_CREATE = 0x0043F850
SURFACE_HEIGHT = 0x004D0DC0
DESCRIPTOR_CLOSE = 0x00457F50
RENDER_HELPER = 0x00441E20
ALLOCATOR = 0x004DB99D
FREE = 0x00433C40
GETTICKCOUNT_IAT = 0x004ED234
TIMEGETTIME_IAT = 0x004ED468
CONTEXT_GATE_FORWARD = 0x00409E60
CONTEXT_DRAW = 0x004579E0

APP_BASE = 0x03000000
APP_SIZE = 0x00040000
STACK_POINTER = 0x02008000
SENTINEL = 0x0200F000

ALLOC_BASE = APP_BASE + 0x10000
ALLOC_END = APP_BASE + 0x30000
CONTAINER = APP_BASE + 0x30000
SOURCE = APP_BASE + 0x30100
CONTEXT = APP_BASE + 0x30200
FRAME = APP_BASE + 0x30300
H207_FRAME = APP_BASE + 0x30400
H209_FRAME = APP_BASE + 0x30500
HOST_CONTEXT = APP_BASE + 0x30600
HOST_CONTEXT_VTABLE = APP_BASE + 0x30700
HOST_CONTEXT_QUERY = APP_BASE + 0x30780
HOST_CONTEXT_GATE = APP_BASE + 0x30790
OWNER_OUT = APP_BASE + 0x30800
TEXTURE = APP_BASE + 0x30A00


def u32(uc: Any, address: int) -> int:
    return struct.unpack("<I", uc.mem_read(address, 4))[0]


def put32(uc: Any, address: int, value: int) -> None:
    uc.mem_write(address, struct.pack("<I", value & 0xFFFFFFFF))


def put8(uc: Any, address: int, value: int) -> None:
    uc.mem_write(address, bytes([value & 0xFF]))


def _extract_function(source: str, name: str) -> str:
    marker = f"function {name}("
    start = source.find(marker)
    if start < 0:
        raise AssertionError(f"missing function {name}")
    brace = source.find("{", start)
    if brace < 0:
        raise AssertionError(f"missing body for {name}")
    depth = 0
    for i in range(brace, len(source)):
        if source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
            if depth == 0:
                return source[start : i + 1]
    raise AssertionError(f"unclosed function {name}")


def check_tjs_structure(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    out: list[str] = []
    i = 0
    n = len(text)
    in_str: str | None = None
    in_line = False
    in_block = False
    while i < n:
        c = text[i]
        if in_line:
            if c == "\n":
                in_line = False
                out.append(c)
            else:
                out.append(" ")
            i += 1
            continue
        if in_block:
            if text[i : i + 2] == "*/":
                out.append("  ")
                i += 2
                in_block = False
                continue
            out.append("\n" if c == "\n" else " ")
            i += 1
            continue
        if in_str:
            if c == "\\":
                out.append("  ")
                i += 2
                continue
            if c == in_str:
                in_str = None
            out.append(" " if c != "\n" else "\n")
            i += 1
            continue
        if text[i : i + 2] == "//":
            in_line = True
            out.append("  ")
            i += 2
            continue
        if text[i : i + 2] == "/*":
            in_block = True
            out.append("  ")
            i += 2
            continue
        if c in ('"', "'"):
            in_str = c
            out.append(" ")
            i += 1
            continue
        out.append(c)
        i += 1
    cleaned = "".join(out)
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[tuple[str, int]] = []
    line = 1
    for c in cleaned:
        if c == "\n":
            line += 1
        elif c in "([{":
            stack.append((c, line))
        elif c in ")]}":
            if not stack:
                return {"path": str(path), "balanced": False,
                        "error": f"unmatched {c} at line {line}"}
            top, top_line = stack.pop()
            if top != pairs[c]:
                return {"path": str(path), "balanced": False,
                        "error": f"{c} at line {line} closes {top} from line {top_line}"}
    if stack:
        top, top_line = stack[-1]
        return {"path": str(path), "balanced": False,
                "error": f"unclosed {top} at line {top_line}"}
    return {"path": str(path), "balanced": True, "lines": line,
            "bytes": len(text)}


def check_tjs_contract() -> dict[str, Any]:
    native = NATIVE_TJS.read_text(encoding="utf-8")
    adapter = ADAPTER_TJS.read_text(encoding="utf-8")
    names = [
        "OTK10SRPSelectorFromCaps", "OTK10SRPWriteOwnerRecord",
        "OTK10SRPWriteContextRecord", "OTK10SRPCreate",
        "OTK10SRPDestroyAll", "OTK10SRPApplyOwner", "OTK10SRPRetarget",
        "OTK10SRPContextFlush", "OTK10SRPConstructDescriptor",
        "OTK10SRPConstructDescriptor532Dispatch",
    ]
    bodies = {name: _extract_function(native, name) for name in names}
    install = _extract_function(native, "OTK10SRPInstall")
    bind = _extract_function(native, "OTK10SRPBindClock")
    adapter_install = _extract_function(
        adapter, "OTK10SourceRenderProductionAdapterInstall")

    checks = {
        "owner_vtable_is_4edbdc": "0x4EDBDC" in native,
        "owner_size_is_dc": "owner_size: 0xDC" in native,
        "surface_vtable_is_4ee290": "owner_surface_vtable: 0x4EE290" in native,
        "surface_query_is_4d0dc0": "owner_surface_query_0c: 0x4D0DC0" in native,
        "owner_factory_is_40f0a0": "owner_factory_va: 0x40F0A0" in native,
        "owner_initializer_is_476160": "owner_initializer_va: 0x476160" in native,
        "context_ctor_is_4574f0": "context_ctor_va: 0x4574F0" in native,
        "context_bind_is_4576d0": "context_bind_va: 0x4576D0" in native,
        "manager_clear_is_184_api": (
            "OTK10SourceManagerOwnerDestroyAll(" in bodies["OTK10SRPDestroyAll"]),
        "value_bind_precedes_publish": (
            bodies["OTK10SRPCreate"].find("OTK10SourceRenderAdapterBindValue(") >= 0
            and bodies["OTK10SRPCreate"].find("OTK10SourceRenderAdapterBindValue(")
            < bodies["OTK10SRPCreate"].find("OTK10SRPConstructDescriptor(")),
        "context_flush_reads_child_list": (
            "OTK10Read32(row.owner + 0xD8)" in bodies["OTK10SRPContextFlush"]),
        "install_validates_185_apis": (
            "REQUIRED_API_UNBOUND" in install and "OTK10SourceRenderAdapterCreateLayerTarget" in install),
        "adapter_binds_install_clock": (
            "OTK10SRPBindClock(clock" in adapter_install),
        "owner_8c_from_factory_argument": (
            "OTK10Write32(owner + 0x8C" in bodies["OTK10SRPWriteOwnerRecord"]),
        "owner_a8_draw_context": (
            "OTK10Write32(owner + 0xA8" in bodies["OTK10SRPWriteOwnerRecord"]),
        "surface_0c_width_projection": (
            "OTK10Write32(owner + 0x0C, width);" in bodies["OTK10SRPWriteOwnerRecord"]),
        "surface_10_height_query": (
            "OTK10Write32(owner + 0x10, height);" in bodies["OTK10SRPWriteOwnerRecord"]),
        "context_4a_active": (
            "OTK10Write8(context + 0x4A, 1);" in bodies["OTK10SRPWriteContextRecord"]),
        "context_20_owner": (
            "OTK10Write32(context + 0x20, owner);" in bodies["OTK10SRPWriteContextRecord"]),
        "selector_caps_rule": (
            "return (periodMin < 10) ? 1 : 0;" in bodies["OTK10SRPSelectorFromCaps"]),
        "selector_error_is_zero": (
            "if (capsOk == 0) return 0;" in bodies["OTK10SRPSelectorFromCaps"]),
        "clock_observation_required": (
            "CLOCK_OBSERVATION_MISSING" in bind and "observed_from" in bind),
        "h532_construct_used": (
            "OTK10SRPConstructDescriptor(" in bodies["OTK10SRPCreate"]),
        "h532_host_constructor_mirrors_185": all(fragment in bodies["OTK10SRPConstructDescriptor"] for fragment in (
            'OTK10SourceRenderAllocGuest(',
            '"h532-descriptor-4edec4"',
            "OTK10Write32(descriptor + 0x24, ownerQuery);",
            "boundContext.methods.vtable38(",
            "OTK10SourceManagerPublishNativeWrapper(",
            "OTK10Write32(descriptor + 0x04, descriptor);",
            "managerRecord.native_manager.deadline",
            "managerRecord.native_manager.argument_c",
            "managerRecord.native_manager.argument_10")),
        "h532_host_constructor_avoids_unmapped_manager_global": (
            "OTK10Read32(0x503214)" not in bodies["OTK10SRPConstructDescriptor"]
            and "OTK10Read32(managerGlobalVA)" not in bodies["OTK10SRPConstructDescriptor"]),
        "h532_host_constructor_skips_null_manager_sentinel": (
            "managerPointer" not in bodies["OTK10SRPConstructDescriptor"]),
        "h532_dispatch_override_installed": (
            "OTK10F510Host.constructDescriptor532 =" in install
            and "OTK10SRPConstructDescriptor532Dispatch" in install),
        "h532_dispatch_uses_bound_rows": (
            "OTK10SourceRenderOwnerByPointer(ownerPointer)" in
            bodies["OTK10SRPConstructDescriptor532Dispatch"]
            and "OTK10SourceRenderContextByPointer(contextPointer)" in
            bodies["OTK10SRPConstructDescriptor532Dispatch"]),
        "h532_dispatch_returns_zero_on_gap": (
            "H532_DISPATCH" in bodies["OTK10SRPConstructDescriptor532Dispatch"]
            and "return 0;" in bodies["OTK10SRPConstructDescriptor532Dispatch"]),
        "manager_global_503214": "manager_global: 0x503214" in native,
        "layer_target_185_api": (
            "OTK10SourceRenderAdapterCreateLayerTarget(" in bodies["OTK10SRPCreate"]),
        "motion_target_bound_by_185": (
            "OTK10SourceRenderAdapterCreateLayerTarget" in bodies["OTK10SRPCreate"]),
        "value_binding_two_paths": (
            "OTK10SourceRenderAdapterBindValue(" in bodies["OTK10SRPCreate"]
            and "OTK10SourceRenderAdapterCreateValueView(" in bodies["OTK10SRPCreate"]),
        "manager_clear_184_api": (
            "OTK10SourceManagerOwnerDestroyAll(" in bodies["OTK10SRPDestroyAll"]),
        "destroy_scope_checked": (
            "DESTROY_SCOPE_MISMATCH" in bodies["OTK10SRPDestroyAll"]),
        "mode_1_is_real_hide": (
            "layer.visible = false;" in bodies["OTK10SRPApplyOwner"]),
        "mode_0_reported_as_projection": (
            "mode-0-tiling-projected-as-real-clip" in bodies["OTK10SRPApplyOwner"]),
        "retarget_reports_host_mode": (
            "host-reregistered-remaining-" in bodies["OTK10SRPRetarget"]),
        "adapter_installs_185": (
            "OTK10SourceRenderAdapterInstall(" in adapter_install),
        "adapter_one_call_install": (
            "OTK10SourceRenderProductionAdapterInstall" in adapter),
        "no_fake_owner_fallback": (
            "owner-factory" not in native or "OWNER_ROW_MISSING" in native),
        "no_h672_or_body_alias": (
            "0x4F01D0" not in native and "4ED950" not in native and "0x6E" not in native),
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise AssertionError("TJS contract check failed: " + ", ".join(failed))
    structure = [check_tjs_structure(NATIVE_TJS),
                 check_tjs_structure(ADAPTER_TJS)]
    for row in structure:
        if not row["balanced"]:
            raise AssertionError("TJS structure check failed: " + row["error"])
    return {
        "passed": True,
        "checks": checks,
        "structure": structure,
        "native_sha256": hashlib.sha256(native.encode("utf-8")).hexdigest(),
        "adapter_sha256": hashlib.sha256(adapter.encode("utf-8")).hexdigest(),
        "tjs_runtime_executed": False,
        "reason": "no TVP/game/GUI is started by this probe",
    }


def read_host_time_caps() -> dict[str, Any]:
    from lucifen_host_time_caps import TIMECAPS, MMSYSERR_NOERROR
    winmm = ctypes.WinDLL("winmm", use_last_error=True)
    caps = TIMECAPS()
    result = winmm.timeGetDevCaps(ctypes.byref(caps), ctypes.sizeof(TIMECAPS))
    ok = (result == MMSYSERR_NOERROR)
    period_min = int(caps.wPeriodMin)
    period_max = int(caps.wPeriodMax)
    selector = 1 if (ok and 0 < period_min < 10) else 0
    return {
        "ok": ok,
        "mmresult": int(result),
        "period_min": period_min,
        "period_max": period_max,
        "selector": selector,
        "mode": "timeGetTime" if selector == 1 else "GetTickCount",
        "source_rule": (
            "0x438DC0: timeGetDevCaps error -> 0; success and wPeriodMin>=10 -> 0; "
            "success and wPeriodMin<10 -> 1 (timeBeginPeriod called)"
        ),
        "observed_on_this_host": True,
        "generated_at": None,
    }


class GuestFault(RuntimeError):
    pass


def run_original_guest(runtime: Path = UNICORN_RUNTIME) -> dict[str, Any]:
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    from lucifen_vm_micro import map_pe
    from lucifen_win32_guest import install_win32_x86_thread_abi
    from unicorn import UC_HOOK_CODE, UC_PROT_ALL
    from unicorn.x86_const import (
        UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EIP,
        UC_X86_REG_ESP, UC_X86_REG_ESI,
    )

    from pe_min import PE

    pe = PE(str(EXE_PATH))
    uc = map_pe(pe)
    uc.mem_map(APP_BASE, APP_SIZE, UC_PROT_ALL)
    abi = install_win32_x86_thread_abi(
        uc,
        stack_limit=0x02000000,
        stack_base=0x02010000,
        teb_base=0x03100000,
        gdt_base=0x03101000,
    )
    uc.mem_write(APP_BASE, bytes(APP_SIZE))
    uc.mem_write(STACK_POINTER - 0x1000, bytes(0x2000))

    # Clock fixtures: original manager Add selects [0x503869]=0 (GetTickCount)
    # and calls the IAT; both imports point at the controlled 0x1234 stub.
    clock_stub = APP_BASE + 0x30B00
    uc.mem_write(clock_stub, b"\xB8\x34\x12\x00\x00\xC3")
    put32(uc, GETTICKCOUNT_IAT, clock_stub)
    put32(uc, TIMEGETTIME_IAT, clock_stub)
    put8(uc, CLOCK_SELECTOR, 0)

    alloc_cursor = {"value": ALLOC_BASE}
    allocations: list[dict[str, Any]] = []
    frees: list[int] = []
    calls: dict[str, Any] = {
        "owner_factory": 0, "owner_initializer": 0,
        "context_ctor": 0, "context_bind": 0, "context_bind_manager": [],
        "h532": 0, "h532_context_query": 0, "h532_context_gate_forward": 0,
        "descriptor_ctor": 0, "render_helper": [], "descriptor_close": 0,
        "manager_add": [], "h207": 0, "h209": 0, "manager_clear": 0,
        "surface_init": 0, "surface_create": 0, "free": 0,
    }
    phase = {"name": "setup"}
    owner_pointer = {"value": 0}
    trace: list[int] = []

    def zero(address: int, size: int) -> None:
        uc.mem_write(address, bytes(size))

    def alloc(size: int) -> int:
        address = alloc_cursor["value"]
        aligned = (size + 0x0F) & ~0x0F
        if address + aligned > ALLOC_END:
            raise GuestFault("fixture allocator exhausted")
        zero(address, aligned)
        alloc_cursor["value"] = address + aligned
        allocations.append({
            "size": size, "address": f"0x{address:08X}", "phase": phase["name"],
            "scope": "harness allocation; original allocator call site executed",
        })
        return address

    def ret_stub(cleanup: int, eax: int = 0) -> None:
        sp = uc.reg_read(UC_X86_REG_ESP)
        return_address = u32(uc, sp)
        uc.reg_write(UC_X86_REG_EAX, eax & 0xFFFFFFFF)
        uc.reg_write(UC_X86_REG_ESP, sp + 4 + cleanup)
        uc.reg_write(UC_X86_REG_EIP, return_address)

    def on_code(_uc: Any, address: int, _size: int, _user_data: Any) -> None:
        trace.append(address)
        if len(trace) > 64:
            del trace[:32]
        if address == ALLOCATOR:
            sp = _uc.reg_read(UC_X86_REG_ESP)
            return_address = u32(_uc, sp)
            size = u32(_uc, sp + 4)
            result = alloc(size)
            _uc.reg_write(UC_X86_REG_EAX, result)
            _uc.reg_write(UC_X86_REG_ESP, sp + 4)
            _uc.reg_write(UC_X86_REG_EIP, return_address)
        elif address == FREE:
            sp = _uc.reg_read(UC_X86_REG_ESP)
            pointer = u32(_uc, sp + 4)
            frees.append(pointer)
            calls["free"] += 1
            ret_stub(0, 0)
        elif address == OWNER_FACTORY:
            calls["owner_factory"] += 1
        elif address == OWNER_INITIALIZER:
            calls["owner_initializer"] += 1
        elif address == SURFACE_INIT:
            calls["surface_init"] += 1
            this = _uc.reg_read(UC_X86_REG_ECX)
            owner = this - 8
            put32(_uc, owner + 0x0C, 800)
            put32(_uc, owner + 0x10, 600)
            put32(_uc, owner + 0x14, 800)
            ret_stub(0x10, 0)
        elif address == SURFACE_CREATE:
            calls["surface_create"] += 1
            ret_stub(0x10, 0)
        elif address == RENDER_HELPER:
            sp = _uc.reg_read(UC_X86_REG_ESP)
            return_address = u32(_uc, sp)
            args = [u32(_uc, sp + 4 + 4 * i) for i in range(5)]
            rect_pointer = args[3]
            rect = [u32(_uc, rect_pointer + 4 * i) for i in range(4)] \
                if rect_pointer != 0 else [0, 0, 0, 0]
            calls["render_helper"].append({
                "phase": phase["name"],
                "ecx_renderer": f"0x{_uc.reg_read(UC_X86_REG_ECX) & 0xFFFFFFFF:08X}",
                "texture": f"0x{args[0]:08X}",
                "args_1_2_4": [args[1], args[2], args[4]],
                "source_rect_ltrb": rect,
                "stubbed_at_entry": True,
                "scope": "controlled raster return; no pixels asserted",
            })
            ret_stub(0x14, 0)
        elif address == H532:
            calls["h532"] += 1
        elif address == H532_CONSTRUCTOR:
            calls["descriptor_ctor"] += 1
        elif address == DESCRIPTOR_CLOSE:
            calls["descriptor_close"] += 1
        elif address == MANAGER_ADD:
            sp = _uc.reg_read(UC_X86_REG_ESP)
            calls["manager_add"].append({
                "phase": phase["name"],
                "ecx_manager": f"0x{_uc.reg_read(UC_X86_REG_ECX) & 0xFFFFFFFF:08X}",
                "raw_stack_arguments": [
                    f"0x{u32(_uc, sp + 4 + 4 * i):08X}" for i in range(4)
                ],
                "guest_function_body_executed": True,
            })
        elif address == H207:
            calls["h207"] += 1
        elif address == H209:
            calls["h209"] += 1
        elif address == MANAGER_CLEAR:
            calls["manager_clear"] += 1
        elif address == CONTEXT_CTOR:
            calls["context_ctor"] += 1
        elif address == CONTEXT_BIND:
            calls["context_bind"] += 1
        elif address == CONTEXT_DRAW:
            calls["h532_context_query"] += 1
        elif address == CONTEXT_GATE_FORWARD:
            # Negative probe: the 0x50 object's vtable +0x38 forwards to +0x180.
            calls["h532_context_gate_forward"] += 1
            raise GuestFault(
                "H532 context +0x38 reached 0x409E60, which requires context+0x180; "
                "the 0x50 constructor object is not the H532 context")

    def invoke(address: int, args: list[int], cleanup: int = 0,
               ecx: int | None = None, count: int = 4_000_000,
               timeout: int = 4_000_000) -> int:
        sp = STACK_POINTER
        payload = struct.pack("<I", SENTINEL) + b"".join(
            struct.pack("<I", value & 0xFFFFFFFF) for value in args)
        uc.mem_write(sp, payload)
        uc.reg_write(UC_X86_REG_ESP, sp)
        if ecx is not None:
            uc.reg_write(UC_X86_REG_ECX, ecx)
        try:
            uc.emu_start(address, SENTINEL, timeout=timeout, count=count)
        except Exception as fault:
            eip = uc.reg_read(UC_X86_REG_EIP)
            esp = uc.reg_read(UC_X86_REG_ESP)
            ecx_value = uc.reg_read(UC_X86_REG_ECX)
            eax_value = uc.reg_read(UC_X86_REG_EAX)
            raise GuestFault(
                f"invoke 0x{address:08X} faulted at eip=0x{eip:08X} "
                f"esp=0x{esp:08X} ecx=0x{ecx_value:08X} "
                f"eax=0x{eax_value:08X}: {fault}; "
                f"trace=" + ",".join(f"0x{a:08X}" for a in trace[-24:])) from fault
        observed_eip = uc.reg_read(UC_X86_REG_EIP)
        observed_esp = uc.reg_read(UC_X86_REG_ESP)
        if observed_eip != SENTINEL:
            raise GuestFault(
                f"invoke 0x{address:08X} did not return: eip=0x{observed_eip:08X} "
                f"esp=0x{observed_esp:08X}")
        expected_esp = sp + 4 + cleanup
        if observed_esp != expected_esp:
            raise GuestFault(
                f"invoke 0x{address:08X} stack cleanup mismatch: "
                f"esp=0x{observed_esp:08X} expected=0x{expected_esp:08X}")
        return uc.reg_read(UC_X86_REG_EAX)

    uc.hook_add(UC_HOOK_CODE, on_code)

    # ---- manager: original constructor + global bind -----------------------
    uc.reg_write(UC_X86_REG_ESI, APP_BASE)
    uc.reg_write(UC_X86_REG_ESP, STACK_POINTER)
    uc.reg_write(UC_X86_REG_EIP, MANAGER_CTOR)
    uc.emu_start(MANAGER_CTOR, MANAGER_CTOR_DONE,
                 timeout=2_000_000, count=200_000)
    if uc.reg_read(UC_X86_REG_EIP) != MANAGER_CTOR_DONE:
        raise GuestFault("original manager constructor did not reach its done address")
    uc.reg_write(UC_X86_REG_ESI, APP_BASE)
    uc.reg_write(UC_X86_REG_ESP, STACK_POINTER)
    uc.reg_write(UC_X86_REG_EIP, MANAGER_BIND)
    uc.emu_start(MANAGER_BIND, MANAGER_BIND_DONE,
                 timeout=2_000_000, count=20_000)
    if uc.reg_read(UC_X86_REG_EIP) != MANAGER_BIND_DONE:
        raise GuestFault("original manager global bind did not reach its done address")
    manager = u32(uc, MANAGER_GLOBAL)
    if manager != APP_BASE + 0x19B8:
        raise GuestFault("original manager pointer differs from the proven address")
    if u32(uc, manager + 0x0C) != 0:
        raise GuestFault("manager is not empty before the producer")

    # ---- real owner factory 0x40F0A0 ---------------------------------------
    phase["name"] = "owner_factory"
    zero(CONTAINER, 0x200)
    sentinel = CONTAINER + 0x100
    put32(uc, CONTAINER + 0x08, sentinel)  # head sentinel node
    put32(uc, CONTAINER + 0x0C, 0)         # count
    put32(uc, sentinel + 0x00, sentinel)   # next = self
    put32(uc, sentinel + 0x04, sentinel)   # prev = self
    # factory args: out, then the twelve initializer inputs.
    zero(TEXTURE, 0x100)
    put8(uc, TEXTURE + 0x40, 8)  # source surface format byte read by 0x476351
    owner_args = [
        OWNER_OUT,   # out pointer
        1,           # initializer arg1: required nonzero
        1,           # initializer arg2: divisor (single tile)
        0x201,       # initializer arg3 -> +0x8C (required nonzero)
        0,           # initializer arg4: source object pointer, absent
        TEXTURE,     # initializer arg5 -> +0x94 texture object
        17,          # initializer arg6 -> +0x98 x
        29,          # initializer arg7 -> +0x9C y
        0,           # initializer arg8 -> +0x90 byte
        2,           # initializer arg9 -> +0xA0 mode 2 (direct)
        0,           # initializer arg10
        0,           # initializer arg11 (surface init branch)
        0xFFFFFFFF,  # initializer arg12 (color -1)
    ]
    owner_result = invoke(OWNER_FACTORY, owner_args, cleanup=OWNER_FACTORY_CLEANUP,
                          ecx=CONTAINER)
    owner = u32(uc, OWNER_OUT)
    owner_pointer["value"] = owner
    if owner == 0:
        raise GuestFault(f"owner factory returned zero; eax=0x{owner_result:08X}")
    owner_fields = {
        "pointer": f"0x{owner:08X}",
        "vtable": f"0x{u32(uc, owner):08X}",
        "subobject_vtable": f"0x{u32(uc, owner + 8):08X}",
        "offset_04": u32(uc, owner + 0x04),
        "offset_0c": u32(uc, owner + 0x0C),
        "offset_10": u32(uc, owner + 0x10),
        "offset_14": u32(uc, owner + 0x14),
        "offset_88": u32(uc, owner + 0x88),
        "offset_8c": u32(uc, owner + 0x8C),
        "offset_90": uc.mem_read(owner + 0x90, 1)[0],
        "offset_91": uc.mem_read(owner + 0x91, 1)[0],
        "offset_94": f"0x{u32(uc, owner + 0x94):08X}",
        "offset_98": u32(uc, owner + 0x98),
        "offset_9c": u32(uc, owner + 0x9C),
        "offset_a0": u32(uc, owner + 0xA0),
        "offset_a4": u32(uc, owner + 0xA4),
        "offset_a8": f"0x{u32(uc, owner + 0xA8):08X}",
        "offset_d8": u32(uc, owner + 0xD8),
        "container_count": u32(uc, CONTAINER + 0x0C),
        "surface_height_query": u32(uc, owner + 0x10),
    }
    owner_expected = {
        "vtable": 0x004EDBDC, "subobject_vtable": 0x004EE290,
        "offset_0c": 800, "offset_10": 600, "offset_14": 800,
        "offset_88": 1, "offset_8c": 0x201, "offset_90": 0, "offset_91": 0,
        "offset_94": TEXTURE, "offset_98": 17, "offset_9c": 29,
        "offset_a0": 2, "offset_a4": 800, "offset_d8": 0,
        "container_count": 1,
    }
    for key, expected in owner_expected.items():
        observed = owner_fields[key]
        if isinstance(observed, str):
            observed = int(observed, 16)
        if observed != expected:
            raise GuestFault(
                f"owner field {key}={observed!r} expected {expected!r}")
    if int(owner_fields["offset_a8"], 16) == 0:
        raise GuestFault("owner +0xA8 draw context was not allocated")

    # ---- real 0x50 context constructor 0x4574F0 ----------------------------
    phase["name"] = "context_ctor"
    zero(CONTEXT, 0x50)
    context_result = invoke(CONTEXT_CTOR, [], cleanup=0, ecx=CONTEXT,
                            count=400_000)
    if context_result != CONTEXT:
        raise GuestFault(f"context constructor returned 0x{context_result:08X}")
    context_before_bind = {
        "pointer": f"0x{CONTEXT:08X}",
        "vtable": f"0x{u32(uc, CONTEXT):08X}",
        "offset_14": uc.mem_read(CONTEXT + 0x14, 1)[0],
        "offset_18": u32(uc, CONTEXT + 0x18),
        "offset_34": u32(uc, CONTEXT + 0x34),
        "offset_49": uc.mem_read(CONTEXT + 0x49, 1)[0],
        "offset_4a": uc.mem_read(CONTEXT + 0x4A, 1)[0],
        "offset_20": u32(uc, CONTEXT + 0x20),
    }

    # ---- fixture context manager for 0x4576D0 ------------------------------
    # 0x4576D0 registers the context through arg1 vtable +4.  The fixture
    # manager provides that callable entry and returns 0.
    CONTEXT_MANAGER = APP_BASE + 0x30900
    CONTEXT_MANAGER_VTABLE = APP_BASE + 0x30980
    zero(CONTEXT_MANAGER, 0x40)
    put32(uc, CONTEXT_MANAGER, CONTEXT_MANAGER_VTABLE)
    put32(uc, CONTEXT_MANAGER_VTABLE + 0x04, APP_BASE + 0x309C0)
    uc.mem_write(APP_BASE + 0x309C0, b"\x31\xC0\xC2\x10\x00")  # xor eax,eax; ret 0x10

    phase["name"] = "context_bind"
    bind_result = invoke(CONTEXT_BIND,
                         [CONTEXT_MANAGER, owner, 0, 0, 0, 0, 0x00503638],
                         cleanup=CONTEXT_BIND_CLEANUP, ecx=CONTEXT,
                         count=2_000_000)
    context_after_bind = {
        "result": bind_result,
        "offset_20": f"0x{u32(uc, CONTEXT + 0x20):08X}",
        "offset_24": uc.mem_read(CONTEXT + 0x24, 1)[0],
        "offset_28": u32(uc, CONTEXT + 0x28),
        "offset_2c": u32(uc, CONTEXT + 0x2C),
        "offset_30": u32(uc, CONTEXT + 0x30),
        "offset_38": u32(uc, CONTEXT + 0x38),
        "offset_4a": uc.mem_read(CONTEXT + 0x4A, 1)[0],
    }
    if context_after_bind["offset_20"] != owner_fields["pointer"]:
        raise GuestFault("context bind did not store the real owner at +0x20")
    if context_after_bind["offset_38"] != 600:
        raise GuestFault("context bind did not store the real owner height at +0x38")
    if context_after_bind["offset_4a"] != 0:
        raise GuestFault("0x50 context +0x4A is expected to remain zero")

    # ---- the real 0x50 object is not the H532 context ----------------------
    # H532 -> 0x457E60 requires context+0x4A != 0 before it calls +0x38.  The
    # real 0x50 constructor/bind leaves +0x4A at zero, and its vtable +0x38
    # resolves to 0x409E60, which forwards through context+0x180.  Both facts
    # are read from the source-executed object and the PE image, not asserted
    # by starting the object inside H532.
    context_gate_entry = u32(
        uc, u32(uc, CONTEXT) + 0x38) if u32(uc, CONTEXT) else 0
    negative = {
        "attempted": False,
        "reason": (
            "0x457E60 rejects context+0x4A==0 before the +0x38 gate; the real "
            "0x50 context keeps +0x4A=0 and its +0x38 entry forwards through "
            "context+0x180, so it is not the H532 context"),
        "context_4a": context_after_bind["offset_4a"],
        "context_gate_entry": f"0x{context_gate_entry:08X}",
        "context_gate_requires_offset": 0x180,
    }
    if context_after_bind["offset_4a"] != 0:
        raise GuestFault("0x50 context +0x4A unexpectedly became nonzero")
    if context_gate_entry != CONTEXT_GATE_FORWARD:
        raise GuestFault(
            f"0x50 context +0x38 entry 0x{context_gate_entry:08X} differs from "
            f"0x{CONTEXT_GATE_FORWARD:08X}")
    if u32(uc, manager + 0x0C) != 0:
        raise GuestFault("context constructor path changed manager count")

    # ---- host-interface context (the production module's projection) ------
    phase["name"] = "h532_with_host_context"
    zero(HOST_CONTEXT, 0x50)
    put32(uc, HOST_CONTEXT, HOST_CONTEXT_VTABLE)
    put32(uc, HOST_CONTEXT_VTABLE + 0x0C, HOST_CONTEXT_QUERY)
    put32(uc, HOST_CONTEXT_VTABLE + 0x38, HOST_CONTEXT_GATE)
    uc.mem_write(HOST_CONTEXT_QUERY, b"\xB8\x00\x00\x00\x00\xC3")  # mov eax,0; ret
    # context+0x38 is called with two arguments; the source vtable slot uses
    # callee cleanup, so the stub must pop them as well.
    uc.mem_write(HOST_CONTEXT_GATE,
                 b"\xB8\x01\x00\x00\x00\xC2\x08\x00")  # mov eax,1; ret 8
    put32(uc, HOST_CONTEXT + 0x20, owner)
    put32(uc, HOST_CONTEXT + 0x38, 600)
    put8(uc, HOST_CONTEXT + 0x4A, 1)
    put32(uc, FRAME, owner)
    put32(uc, FRAME + 4, HOST_CONTEXT)
    h532_result = invoke(H532, [FRAME], cleanup=0, count=3_000_000)
    if not calls["manager_add"]:
        raise GuestFault("H532 did not reach the original manager Add")
    descriptor = int(calls["manager_add"][-1]["raw_stack_arguments"][0], 16)
    descriptor_fields = {
        "pointer": f"0x{descriptor:08X}",
        "vtable": f"0x{u32(uc, descriptor):08X}",
        "manager_id_self": f"0x{u32(uc, descriptor + 4):08X}",
        "offset_0c": u32(uc, descriptor + 0x0C),
        "offset_10": u32(uc, descriptor + 0x10),
        "closing_14": uc.mem_read(descriptor + 0x14, 1)[0],
        "offset_18": u32(uc, descriptor + 0x18),
        "owner_20": f"0x{u32(uc, descriptor + 0x20):08X}",
        "owner_query_24": u32(uc, descriptor + 0x24),
        "sentinel_28": u32(uc, descriptor + 0x28),
        "context_2c": f"0x{u32(uc, descriptor + 0x2C):08X}",
    }
    if h532_result != descriptor:
        raise GuestFault(
            f"H532 returned 0x{h532_result:08X} expected descriptor 0x{descriptor:08X}")
    expected_descriptor = {
        "vtable": 0x004EDEC4, "manager_id_self": descriptor,
        "offset_0c": 0x201, "offset_10": 0, "closing_14": 0,
        "offset_18": 0, "owner_20": owner, "owner_query_24": 600,
        "sentinel_28": 0xFFFFFFFF, "context_2c": HOST_CONTEXT,
    }
    for key, expected in expected_descriptor.items():
        observed = descriptor_fields[key]
        if isinstance(observed, str):
            observed = int(observed, 16)
        if observed != expected:
            raise GuestFault(
                f"descriptor {key}={observed!r} expected {expected!r}")
    if u32(uc, manager + 0x0C) != 1:
        raise GuestFault("real manager Add did not append exactly one wrapper")

    # ---- H207 has / H209 close --------------------------------------------
    phase["name"] = "H207"
    put32(uc, H207_FRAME, descriptor)
    h207_result = invoke(H207, [H207_FRAME], cleanup=0, count=400_000)
    if (h207_result & 0xFF) != 1:
        raise GuestFault(f"H207 returned {h207_result} expected 1")
    phase["name"] = "H209"
    put32(uc, H209_FRAME, 0x32CA)
    h209_result = invoke(H209, [H209_FRAME], cleanup=0, count=2_000_000)
    closing_after_h209 = uc.mem_read(descriptor + 0x14, 1)[0]
    if closing_after_h209 != 1:
        raise GuestFault("H209 did not set the descriptor closing byte to 1")
    if u32(uc, manager + 0x0C) != 1:
        raise GuestFault("H209 removed the wrapper instead of keeping list membership")

    # ---- real manager clear 0x47E210 --------------------------------------
    phase["name"] = "manager_clear"
    clear_result = invoke(MANAGER_CLEAR, [], cleanup=0, ecx=manager,
                          count=2_000_000)
    if u32(uc, manager + 0x0C) != 0:
        raise GuestFault("manager clear did not empty the list")
    head = u32(uc, manager + 8)
    if u32(uc, head) != head:
        raise GuestFault("manager sentinel is not self-linked after clear")
    if calls["descriptor_close"] < 1:
        raise GuestFault("manager clear did not enter the descriptor close target")
    if calls["free"] < 1:
        raise GuestFault("manager clear did not reach the deleting destructor free")

    return {
        "scenario": (
            "real 0x40F0A0 owner factory + 0x476160 initializer; real 0x4574F0 "
            "context constructor and 0x4576D0 bind; H532 0x41FE60 -> 0x457E60 -> "
            "0x47DEE0; H207; H209; real manager clear 0x47E210"),
        "fixture_only": True,
        "native_exe_sha256": hashlib.sha256(pe.data).hexdigest(),
        "guest_abi": abi,
        "calls": calls,
        "allocations": allocations,
        "frees": frees,
        "owner": owner_fields,
        "owner_expected": owner_expected,
        "context_50_before_bind": context_before_bind,
        "context_50_after_bind": context_after_bind,
        "negative_50_context_as_h532_context": negative,
        "host_context": {
            "pointer": f"0x{HOST_CONTEXT:08X}",
            "vtable": f"0x{HOST_CONTEXT_VTABLE:08X}",
            "offset_20": f"0x{owner:08X}",
            "offset_38": 600,
            "offset_4a": uc.mem_read(HOST_CONTEXT + 0x4A, 1)[0],
            "interface": "proven +0x0C query / +0x38 gate / +0x4A active; original class unidentified",
        },
        "descriptor": descriptor_fields,
        "manager": {
            "pointer": f"0x{manager:08X}",
            "count_after_h532": 1,
            "count_after_h209": 1,
            "count_after_clear": u32(uc, manager + 0x0C),
            "sentinel_self_linked_after_clear": u32(uc, u32(uc, manager + 8)) == u32(uc, manager + 8),
            "clear_result": clear_result,
        },
        "h207_result": h207_result,
        "h209_result": h209_result,
        "interpretation": (
            "The owner class identity, allocation size, field offsets and the "
            "H532/manager sequence are source-executed. The 0x50 context constructor "
            "is source-executed, but its vtable +0x38 forwards to context+0x180, so "
            "the proven 0x50 object is not the H532 context; the host-interface "
            "context implements only the observed interface. Raster helper, allocator, "
            "free and surface init/create are controlled fixtures; no pixels asserted."),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--unicorn-runtime", type=Path, default=UNICORN_RUNTIME)
    args = parser.parse_args()

    exe_hash = hashlib.sha256(EXE_PATH.read_bytes()).hexdigest()
    if exe_hash != EXPECTED_EXE_SHA256:
        raise SystemExit(f"source EXE hash mismatch: {exe_hash}")

    tjs = check_tjs_contract()
    caps = read_host_time_caps()
    guest = run_original_guest(args.unicorn_runtime)
    import datetime
    caps["generated_at"] = datetime.datetime.now().astimezone().isoformat()
    install_snippet = (
        'OTK10SourceRenderProductionAdapterInstall(%[\n'
        '    source: "candidate-source-render-production201",\n'
        f'    clock: %[caps_ok: {1 if caps["ok"] else 0}, period_min: {caps["period_min"]},\n'
        f'        observed_from: "winmm!timeGetDevCaps {caps["generated_at"]}; '
        'selector-rule=0x438DC0",\n'
        '        timeGetTime: function() { return 0 + System.getTickCount(); },\n'
        '        GetTickCount: function() {\n'
        '            throw new Exception("OTK10_SOURCE_RENDER_PRODUCTION_GAP:" +\n'
        '                "CLOCK_GETTICKCOUNT_UNAVAILABLE:host"); } ]\n'
        ']);'
    )
    payload = {
        "schema": "apeiria.ot201.source-render-production/1",
        "issue": "ISSUE-20261011-02",
        "thread": 201,
        "source_exe": {
            "path": str(EXE_PATH),
            "sha256": exe_hash,
            "execution": "Unicorn guest only; never host executed",
        },
        "host_time_caps": caps,
        "install_snippet": install_snippet,
        "component": guest,
        "tjs_static_contract": tjs,
        "tjs_runtime": {
            "executed": False,
            "reason": "probe does not start TVP/game/GUI; consumption hunk is for thread 153",
        },
        "scene_av": {
            "executed": False,
            "reason": "no TVP/game/GUI start; scene/AV remain thread 153 consumption evidence",
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    print(json.dumps({
        "passed": True,
        "output": str(args.out),
        "host_caps_ok": caps["ok"],
        "host_period_min": caps["period_min"],
        "selector": caps["selector"],
        "owner_vtable": guest["owner"]["vtable"],
        "owner_8c": guest["owner"]["offset_8c"],
        "owner_a4": guest["owner"]["offset_a4"],
        "owner_query": guest["owner"]["surface_height_query"],
        "h532_descriptor": guest["descriptor"]["pointer"],
        "manager_count_after_clear": guest["manager"]["count_after_clear"],
        "negative_50_context_reason": guest["negative_50_context_as_h532_context"]["reason"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
