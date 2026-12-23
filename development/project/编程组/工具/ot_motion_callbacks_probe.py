#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Focused original-PE guest proof for OT h217 non-null motion callbacks.

The read-only ORE_TUBA.EXE is mapped into the existing Unicorn guest. It is
never launched on the host. This probe calls only the source callback/parser,
their source factories, and their source ticks using controlled source-shaped
objects. Guest vtable stubs supply the host-owned target boundary; they are not
claimed to be the candidate renderer or original application manager.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

WORKSPACE = Path(r"E:\ZCode Workspace\Galgame")
PROGRAM = WORKSPACE / "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组"
REVERSE = PROGRAM / "逆向引擎"
TOOLS = PROGRAM / "工具"
for path in (REVERSE, TOOLS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

EXE = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
EXE_SHA256 = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"
EXE_SIZE = 1_101_824
FUNC_LIB = WORKSPACE / "临时/ISSUE-20261011-02/four-source-preservation-20261025-01/OT-roundtrip/func_lib.sob"
FUNC_LIB_SHA256 = "cf164153e49b20668dd365c054ecc3af2e22b28f4c2ebe9ef0f06dc31a55338c"
REGISTRY_NATIVE = PROGRAM / "原作忠实层/OT/ot_string_callback_registry_native.tjs"
REGISTRY_ADAPTER = PROGRAM / "原作忠实层/OT/ot_string_callback_registry_adapter.tjs"
NATIVE_TJS = PROGRAM / "原作忠实层/OT/ot_motion_callbacks_native.tjs"
ADAPTER_TJS = PROGRAM / "原作忠实层/OT/ot_motion_callbacks_adapter.tjs"

H_ROOT = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread183-ot-motion-callbacks")
RUNTIME = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread169-ot-family208\runtime")
DLL_DIR = RUNTIME / "unicorn/lib"
os.environ["LIBUNICORN_PATH"] = str(DLL_DIR)
_dll_directory = os.add_dll_directory(str(DLL_DIR))
sys.path.insert(0, str(RUNTIME))

from pe_min import PE  # noqa: E402
from lucifen_vm_micro import map_pe  # noqa: E402
from lucifen_cdecl_probe import invoke_cdecl  # noqa: E402
from lucifen_win32_guest import install_win32_x86_thread_abi  # noqa: E402
from unicorn.x86_const import (  # noqa: E402
    UC_X86_REG_EAX,
    UC_X86_REG_ECX,
    UC_X86_REG_EIP,
    UC_X86_REG_ESP,
)

BASE = 0x01010000
CODE_STUB = 0x02001000
ALLOC_TASK = 0x01018000
ALLOC_BG_TASK = 0x01018100
SP_TARGET = 0x01019000
SP_STATE = 0x01019100
SP_VTABLE = 0x01019200
SP_CONTEXT_HOLDER = 0x01019300
SP_CONTEXT = 0x01019400
SP_CONTEXT_OBJECT = 0x01019420
SP_CONTEXT_VTABLE = 0x01019500
BG_TARGET = 0x0101A000
BG_MANAGER = 0x0101A100
BG_MANAGER_VTABLE = 0x0101A200
BG_VIEWPORT = 0x0101A300
BG_VIEWPORT_VTABLE = 0x0101A400
BG_VALUE = 0x0101A500
BG_VALUE_VTABLE = 0x0101A600
BG_WRAPPER30 = BG_VALUE + 0x30
BG_WRAPPER50 = BG_VALUE + 0x50
BG_WRAPPER_VTABLE = 0x0101A700
TOKEN = 0x0101B000
OUT_X = 0x0101B100
OUT_Y = 0x0101B104
OUT_INT = 0x0101B108
OUT_BYTE = 0x0101B10C
SP_CAPTURE = 0x0101B200
TASK_RECORDS = 0x0101C000

TOKEN_CASES = {
    "": (640, 480),
    "c": (350, 275),
    "l": (150, 275),
    "r": (550, 275),
    "!l": (-100, 275),
    "!r": (800, 275),
    "!c": (350, 600),
    "<2": (590, 480),
    ">2": (690, 480),
    "-2": (640, 430),
    "+2": (640, 530),
    "u": (640, 0),
    "d": (640, -550),
    "l<2": (100, 275),
    "$": (640, 480),
    "%": (640, 480),
    "[": (640, 480),
    "]": (640, 480),
    "^": (640, 480),
    "_": (640, 480),
    "a+1.25": (640, 480),
    "L": (640, 480),
}
BG_TOKEN_CASES = {
    "": (640, 480),
    "c": (350, 275),
    "l": (0, 480),
    "r": (700, 480),
    "!l": (-100, 480),
    "!r": (800, 480),
    "!c": (0, 50),
    "<2": (590, 480),
    ">2": (690, 480),
    "-2": (640, 430),
    "+2": (640, 530),
    "u": (640, 0),
    "d": (640, 550),
    "l<2": (-50, 480),
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def u32(uc, address: int) -> int:
    return struct.unpack("<I", uc.mem_read(address, 4))[0]


def i32(uc, address: int) -> int:
    return struct.unpack("<i", uc.mem_read(address, 4))[0]


def put_u32(uc, address: int, value: int) -> None:
    uc.mem_write(address, struct.pack("<I", value & 0xFFFFFFFF))


def put_i32(uc, address: int, value: int) -> None:
    uc.mem_write(address, struct.pack("<i", value))


def read_va(pe: PE, va: int, size: int) -> bytes:
    offset = pe.rva_to_off(va - pe.image_base)
    if offset is None:
        raise ValueError(f"unmapped original VA {va:#x}")
    return bytes(pe.data[offset:offset + size])


def make_guest(pe: PE):
    uc = map_pe(pe)
    install_win32_x86_thread_abi(
        uc, stack_limit=0x02000000, stack_base=0x02010000)
    return uc


def add_const_method(uc, address: int, value: int, cleanup: int = 0) -> None:
    code = b"\xB8" + struct.pack("<I", value & 0xFFFFFFFF)
    code += b"\xC2" + struct.pack("<H", cleanup) if cleanup else b"\xC3"
    uc.mem_write(address, code)


def add_dynamic_getter(uc, address: int, displacement: int) -> None:
    # mov eax,[ecx+disp8]; ret
    uc.mem_write(address, b"\x8B\x41" + bytes([displacement]) + b"\xC3")


def add_position_setter(uc, address: int, object_base: int,
                        x_disp: int, y_disp: int) -> None:
    # thiscall setter(x,y): write the two words then ret 8.
    code = (
        b"\x8B\x44\x24\x04" + b"\x89\x41" + bytes([x_disp]) +
        b"\x8B\x44\x24\x08" + b"\x89\x41" + bytes([y_disp]) +
        b"\x31\xC0\xC2\x08\x00"
    )
    uc.mem_write(address, code)


def call_this_u32(uc, address: int, this_pointer: int, argument: int) -> tuple[int, int]:
    esp = 0x02008000
    sentinel = 0x0200F000
    uc.mem_write(esp, struct.pack("<II", sentinel, argument & 0xFFFFFFFF))
    uc.reg_write(UC_X86_REG_ECX, this_pointer)
    uc.reg_write(UC_X86_REG_ESP, esp)
    uc.emu_start(address, sentinel, timeout=1_000_000, count=2_000_000)
    if uc.reg_read(UC_X86_REG_EIP) != sentinel or uc.reg_read(UC_X86_REG_ESP) != esp + 8:
        raise RuntimeError("thiscall-u32 return/stack check failed")
    return uc.reg_read(UC_X86_REG_EAX), esp


def init_sp_callback_fixture(uc) -> int:
    put_u32(uc, SP_TARGET, SP_VTABLE)
    put_u32(uc, SP_TARGET + 0x18, SP_CONTEXT_HOLDER)
    put_u32(uc, SP_CONTEXT_HOLDER + 0x0C, SP_CONTEXT)
    put_u32(uc, SP_CONTEXT + 8, SP_CONTEXT_OBJECT)
    put_u32(uc, SP_CONTEXT_OBJECT, SP_CONTEXT_VTABLE)
    put_u32(uc, SP_CONTEXT_VTABLE + 8, CODE_STUB + 0x20)
    put_u32(uc, SP_CONTEXT_VTABLE + 12, CODE_STUB + 0x40)
    add_const_method(uc, CODE_STUB + 0x20, 800)
    add_const_method(uc, CODE_STUB + 0x40, 600)

    # Source-shaped target virtuals: +14/+18 current position, +24/+28 bitmap
    # size, +2C true selects the centered target-context branch, +38 setter.
    for address, value in ((CODE_STUB + 0x100, 640),
                           (CODE_STUB + 0x120, 480),
                           (CODE_STUB + 0x140, 100),
                           (CODE_STUB + 0x160, 50)):
        add_const_method(uc, address, value)
    put_u32(uc, SP_VTABLE + 0x14, CODE_STUB + 0x100)
    put_u32(uc, SP_VTABLE + 0x18, CODE_STUB + 0x120)
    put_u32(uc, SP_VTABLE + 0x24, CODE_STUB + 0x140)
    put_u32(uc, SP_VTABLE + 0x28, CODE_STUB + 0x160)
    put_u32(uc, SP_VTABLE + 0x2C, CODE_STUB + 0x180)
    add_const_method(uc, CODE_STUB + 0x180, 1)
    # The source callback calls the target vtable +38 with (x,y).
    setter = CODE_STUB + 0x1A0
    put_u32(uc, SP_VTABLE + 0x38, setter)
    # Setter is a capture stub. It does not claim the fixture is an original
    # class; the virtual getters above provide controlled source metrics.
    code = (
        b"\x8B\x44\x24\x04" + b"\xA3" + struct.pack("<I", SP_CAPTURE) +
        b"\x8B\x44\x24\x08" + b"\xA3" + struct.pack("<I", SP_CAPTURE + 4) +
        b"\x31\xC0\xC2\x08\x00"
    )
    uc.mem_write(setter, code)
    return SP_TARGET


def reset_sp_state(uc) -> None:
    put_u32(uc, SP_CAPTURE, 0xDEADBEEF)
    put_u32(uc, SP_CAPTURE + 4, 0xDEADBEEF)


def run_sp_callback_cases(pe: PE) -> dict:
    uc = make_guest(pe)
    target = init_sp_callback_fixture(uc)
    rows = []
    for token, expected in TOKEN_CASES.items():
        reset_sp_state(uc)
        uc.mem_write(TOKEN, token.encode("ascii") + b"\0")
        put_u32(uc, OUT_X, 0)
        put_u32(uc, OUT_Y, 0)
        put_u32(uc, OUT_INT, 0xDEADBEEF)
        put_u32(uc, OUT_BYTE, 0xDEADBEEF)
        args = [1, target, TOKEN, OUT_X, OUT_Y, OUT_INT, OUT_BYTE]
        uc.mem_write(BASE, struct.pack("<7I", *args))
        result = invoke_cdecl(uc, 0x4033A0, [BASE])
        actual = (i32(uc, SP_CAPTURE), i32(uc, SP_CAPTURE + 4))
        if result != 0 or actual != expected:
            raise AssertionError(f"sp_move {token!r}: result={result:#x}, actual={actual}, expected={expected}")
        rows.append({"token": token, "result": result, "x": actual[0], "y": actual[1]})

    flag_rows = []
    for token, expected_int, expected_byte in (("o", 0, 0), ("i", 255, 0),
                                                ("f", -1, 1), ("b", -1, 2)):
        reset_sp_state(uc)
        uc.mem_write(TOKEN, token.encode("ascii") + b"\0")
        uc.mem_write(BASE, struct.pack("<7I", 1, target, TOKEN, 0, 0, OUT_INT, OUT_BYTE))
        result = invoke_cdecl(uc, 0x4033A0, [BASE])
        got_int = i32(uc, OUT_INT)
        got_byte = uc.mem_read(OUT_BYTE, 1)[0]
        if result != 0 or (got_int, got_byte) != (expected_int, expected_byte):
            raise AssertionError(f"sp_move flag {token!r}: {result:#x}, {got_int}, {got_byte}")
        flag_rows.append({"token": token, "aux_int": got_int, "aux_byte": got_byte})
    return {"cases": rows, "count": len(rows), "aux_flag_cases": flag_rows}


def init_bg_fallback_fixture(uc) -> int:
    put_u32(uc, BG_TARGET + 8, BG_MANAGER)
    put_u32(uc, BG_TARGET + 0x44, BG_VIEWPORT)
    put_u32(uc, BG_TARGET + 0x58, 0)
    put_u32(uc, BG_MANAGER, BG_MANAGER_VTABLE)
    put_u32(uc, BG_VIEWPORT, BG_VIEWPORT_VTABLE)
    for off, val, codeoff in ((8, 100, 0x200), (12, 50, 0x220)):
        put_u32(uc, BG_MANAGER_VTABLE + off, CODE_STUB + codeoff)
        add_const_method(uc, CODE_STUB + codeoff, val)
    for off, val, codeoff in ((8, 800, 0x240), (12, 600, 0x260)):
        put_u32(uc, BG_VIEWPORT_VTABLE + off, CODE_STUB + codeoff)
        add_const_method(uc, CODE_STUB + codeoff, val)
    return BG_TARGET


def reset_bg_state(uc, x: int = 640, y: int = 480) -> None:
    put_i32(uc, BG_TARGET + 0x48, x)
    put_i32(uc, BG_TARGET + 0x4C, y)


def run_bg_parser_cases(pe: PE) -> dict:
    uc = make_guest(pe)
    target = init_bg_fallback_fixture(uc)
    rows = []
    for token, expected in BG_TOKEN_CASES.items():
        reset_bg_state(uc)
        uc.mem_write(TOKEN, token.encode("ascii") + b"\0")
        put_i32(uc, OUT_X, -99999)
        put_i32(uc, OUT_Y, -99999)
        result = invoke_cdecl(uc, 0x402970,
            [TOKEN, OUT_X, OUT_Y, 0, target, 0, 0])
        actual = (i32(uc, OUT_X), i32(uc, OUT_Y))
        if result != 0 or actual != expected:
            raise AssertionError(f"bg parser {token!r}: result={result:#x}, actual={actual}, expected={expected}")
        rows.append({"token": token, "result": result, "x": actual[0], "y": actual[1]})
    return {"cases": rows, "count": len(rows)}


def init_bg_value_fixture(uc, source_type: int) -> None:
    put_u32(uc, BG_VALUE, BG_VALUE_VTABLE)
    type_method = CODE_STUB + 0x300
    add_const_method(uc, type_method, source_type)
    put_u32(uc, BG_VALUE_VTABLE + 4, type_method)
    put_u32(uc, BG_WRAPPER30, BG_WRAPPER_VTABLE)
    put_u32(uc, BG_WRAPPER50, BG_WRAPPER_VTABLE)
    target_method = CODE_STUB + 0x320
    add_const_method(uc, target_method, BG_TARGET)
    put_u32(uc, BG_WRAPPER_VTABLE + 0x0C, target_method)


def run_bg_callback_cases(pe: PE) -> dict:
    rows = []
    for source_type in (7, 8, 9, 10):
        # One guest per type avoids stale translated blocks while the type
        # virtual is replaced with a different source return value.
        uc = make_guest(pe)
        init_bg_fallback_fixture(uc)
        init_bg_value_fixture(uc, source_type)
        reset_bg_state(uc, 350, 275)  # c is a no-op, so source skips 0x43B3B0.
        expected_unwrap = BG_WRAPPER50 if source_type == 8 else BG_WRAPPER30
        unwrapped = invoke_cdecl(uc, 0x43CD70, [BG_VALUE])
        if unwrapped != expected_unwrap:
            raise AssertionError(f"43CD70 type {source_type}: {unwrapped:#x} != {expected_unwrap:#x}")
        uc.mem_write(TOKEN, b"c\0")
        put_i32(uc, OUT_X, -1)
        put_i32(uc, OUT_Y, -1)
        args = [BG_VALUE, TOKEN, OUT_X, OUT_Y]
        uc.mem_write(BASE, struct.pack("<4I", *args))
        result = invoke_cdecl(uc, 0x403AC0, [BASE])
        actual = (i32(uc, OUT_X), i32(uc, OUT_Y))
        if result != 0 or actual != (350, 275):
            raise AssertionError(f"bg_move type {source_type}: {result:#x}, {actual}")
        if (i32(uc, BG_TARGET + 0x48), i32(uc, BG_TARGET + 0x4C)) != (350, 275):
            raise AssertionError("bg_move same-destination path mutated source target")
        rows.append({"source_type": source_type, "unwrapped": unwrapped,
                     "result": result, "x": actual[0], "y": actual[1],
                     "retarget_called": False})
    return {"cases": rows, "count": len(rows)}


def init_task_target(uc, target: int, vtable: int, x_disp: int, y_disp: int,
                     setter_address: int, start_x: int, start_y: int) -> None:
    put_u32(uc, target, vtable)
    put_i32(uc, target + x_disp, start_x)
    put_i32(uc, target + y_disp, start_y)
    x_get = CODE_STUB + 0x400
    y_get = CODE_STUB + 0x420
    add_dynamic_getter(uc, x_get, x_disp)
    add_dynamic_getter(uc, y_get, y_disp)
    put_u32(uc, vtable + 0x14, x_get)
    put_u32(uc, vtable + 0x18, y_get)
    add_position_setter(uc, setter_address, target, x_disp, y_disp)
    put_u32(uc, vtable + 0x38, setter_address)


def run_native_task_ticks(pe: PE) -> dict:
    rows = {}
    times = (100, 105, 110, 115, 119, 120)
    for kind, factory, tick, task, target, vtable, x_disp, y_disp, start, destination in (
        ("sp", 0x402F50, 0x403190, ALLOC_TASK, SP_TARGET,
         SP_VTABLE, 0x14, 0x18, (100, 50), (150, 50)),
        ("bg", 0x4037D0, 0x403900, ALLOC_BG_TASK, BG_TARGET,
         BG_MANAGER_VTABLE, 0x48, 0x4C, (0, 0), (50, 0)),
    ):
        uc = make_guest(pe)
        # The original allocator API is a guest-only synthetic task allocator.
        add_const_method(uc, 0x4DB99D, task)
        allocated = invoke_cdecl(uc, factory, [])
        if allocated != task:
            raise AssertionError(f"{kind} factory did not return guest allocation")
        if u32(uc, task) != (0x4ED498 if kind == "sp" else 0x4ED570):
            raise AssertionError(f"{kind} factory source vtable/header differs")
        init_task_target(uc, target, vtable, x_disp, y_disp,
                         CODE_STUB + 0x500, start[0], start[1])
        put_u32(uc, task + 0x28, 1)
        put_u32(uc, task + 0x2C, TASK_RECORDS)
        put_u32(uc, task + 0x30, target)
        put_u32(uc, task + 0x34, 20)
        put_u32(uc, task + 0x38, 0)
        put_u32(uc, task + 0x3C, 0)
        uc.mem_write(TASK_RECORDS, bytes(0x20))
        put_u32(uc, TASK_RECORDS + 0x10, destination[0] - start[0])
        put_u32(uc, TASK_RECORDS + 0x14, destination[1] - start[1])
        if kind == "sp":
            uc.mem_write(task + 0x58, bytes(8))  # zero x87 easing
        else:
            put_u32(uc, task + 0x60, destination[0])
            put_u32(uc, task + 0x64, destination[1])
            uc.mem_write(task + 0x68, bytes(8))  # zero x87 easing
            put_u32(uc, target + 8, 0)  # source 0x43B3B0's manager-null return

        trace = []
        for now in times:
            result, _ = call_this_u32(uc, tick, task, now)
            position = (i32(uc, target + x_disp), i32(uc, target + y_disp))
            trace.append({"source_tick": now, "return": result,
                          "x": position[0], "y": position[1]})
        if kind == "sp":
            expected_returns = [0, 0, 0, 0, 0, 1]
            expected_x = [100, 112, 125, 137, 150, 150]
        else:
            expected_returns = [0, 0, 0, 0, 0, 1]
            expected_x = [0, 12, 25, 37, 50, 50]
        if [item["return"] for item in trace] != expected_returns:
            raise AssertionError(f"{kind} tick return trace differs: {trace}")
        if [item["x"] for item in trace] != expected_x:
            raise AssertionError(f"{kind} tick interpolation differs: {trace}")
        if any(item["y"] != start[1] for item in trace):
            raise AssertionError(f"{kind} tick changed stationary y: {trace}")
        rows[kind] = {
            "factory_va": factory, "tick_va": tick,
            "factory_object": task, "target": target,
            "record_count": 1, "record_type": 0, "duration": 20,
            "record_delta": [destination[0] - start[0], destination[1] - start[1]],
            "trace": trace,
            "terminal_semantics": "returns 0 on terminal update; bg calls 0x4040F0 on the following tick that returns 1",
        }
    return rows


def source_model_position(token: str, metrics: dict, kind: str) -> tuple[int, int]:
    """Small independent coordinate model compared with original callback/parser."""
    x, y = metrics["x"], metrics["y"]
    width, height = metrics["object_width"], metrics["object_height"]
    vw, vh = metrics["viewport_width"], metrics["viewport_height"]
    cx, cy = (vw - width) >> 1, (vh - height) >> 1
    data = token.encode("ascii")
    i = 0
    while i < len(data):
        c = data[i]
        if c == 32:
            i += 1
        elif c == ord("c"):
            x, y = cx, cy; i += 1
        elif c == ord("l"):
            x = 0 if kind == "bg" else cx - (vw >> 2)
            y = y if kind == "bg" else cy
            i += 1
        elif c == ord("r"):
            x = vw - width if kind == "bg" else cx + (vw >> 2)
            y = y if kind == "bg" else cy
            i += 1
        elif c == ord("u"):
            y = 0; i += 1
        elif c == ord("d"):
            y = vh - height if kind == "bg" else height - vh
            i += 1
        elif c == ord("!"):
            i += 1
            if i == len(data):
                raise ValueError("incomplete bang")
            mode = data[i]; i += 1
            if mode == ord("l"):
                x = -width
                if kind == "sp": y = cy
            elif mode == ord("r"):
                x = vw
                if kind == "sp": y = cy
            elif mode == ord("c"):
                x, y = (0, height) if kind == "bg" else (cx, vh)
            else: raise ValueError("unsupported bang token")
        elif c in (ord("<"), ord(">"), ord("-"), ord("+")):
            j = i + 1
            n = 0
            while j < len(data) and ord("0") <= data[j] <= ord("9"):
                n = n * 10 + data[j] - ord("0"); j += 1
            step = 25 * (n if j > i + 1 else 1)
            if c == ord("<"): x -= step
            elif c == ord(">"): x += step
            elif c == ord("-"): y -= step
            else: y += step
            i = j if j > i + 1 else i + 1
        elif c in b"$%[]^_":
            i += 1
            while i < len(data) and ord("0") <= data[i] <= ord("9"): i += 1
        elif c == ord("a"):
            i += 1
            if i < len(data) and data[i] in (ord("+"), ord("-")): i += 1
            while i < len(data) and ord("0") <= data[i] <= ord("9"): i += 1
            if i < len(data) and data[i] == ord("."):
                i += 1
                while i < len(data) and ord("0") <= data[i] <= ord("9"): i += 1
        elif c in b"oifbL":
            i += 1
        else:
            raise ValueError(f"unsupported source parser byte {c:#x}")
    return x, y


def check_source_files() -> dict:
    files = (REGISTRY_NATIVE, REGISTRY_ADAPTER, NATIVE_TJS, ADAPTER_TJS)
    for path in files:
        if not path.is_file():
            raise FileNotFoundError(path)
    native = NATIVE_TJS.read_text(encoding="utf-8")
    adapter = ADAPTER_TJS.read_text(encoding="utf-8")
    required_native = (
        "function OTK10MotionParsePosition", "function OTK10MotionInvokeSpMove",
        "function OTK10MotionInvokeBgMove", "function OTK10MotionRegisterSingleTask",
        "function OTK10MotionTaskTick", "sourceType == 8", "0x403190", "0x403900",
    )
    required_adapter = (
        "OTK10MotionCallbacksH217", "OTK10StringCallbackRegistryH217",
        "OTK10MotionInvokeSpMove", "OTK10MotionInvokeBgMove", "0x426720",
    )
    if any(term not in native for term in required_native):
        raise AssertionError("motion native source is missing a required contract symbol")
    if any(term not in adapter for term in required_adapter):
        raise AssertionError("motion adapter source is missing a required wrapper contract")
    return {str(path.relative_to(WORKSPACE)): {"bytes": path.stat().st_size,
        "sha256": sha256(path)} for path in files}


def rel32_call_targets(pe: PE, call_va: int) -> int:
    raw = read_va(pe, call_va, 5)
    if raw[0] != 0xE8:
        raise AssertionError(f"expected x86 rel32 call at {call_va:#x}")
    displacement = struct.unpack("<i", raw[1:])[0]
    return (call_va + 5 + displacement) & 0xFFFFFFFF


def check_native_source_contract(pe: PE) -> dict:
    contracts = {
        "sp_factory_to_tick": (0x4ED498 + 8, 0x403190),
        "bg_factory_to_tick": (0x4ED570 + 8, 0x403900),
    }
    for label, (slot, expected) in contracts.items():
        actual = struct.unpack("<I", read_va(pe, slot, 4))[0]
        if actual != expected:
            raise AssertionError(f"{label}: vtable slot points {actual:#x}, expected {expected:#x}")
    calls = {
        "bg_callback_unwrap": (0x403ACA, 0x43CD70),
        "bg_callback_retarget": (0x403B23, 0x43B3B0),
        "bg_tick_end": (0x403915, 0x4040F0),
        "bg_end_retarget": (0x40414C, 0x43B3B0),
        "bg_final_destination_retarget": (0x40416D, 0x43B3B0),
    }
    call_targets = {}
    for label, (call_va, expected) in calls.items():
        actual = rel32_call_targets(pe, call_va)
        if actual != expected:
            raise AssertionError(f"{label}: call points {actual:#x}, expected {expected:#x}")
        call_targets[label] = {"call_va": call_va, "target_va": actual}
    # Pin the two callback stores of bg destination coordinates before the
    # conditional task-manager retarget call.
    destination_stores = read_va(pe, 0x403B1B, 13)
    if destination_stores != bytes.fromhex(
            "89 4E 48 8B CE 89 46 4C E8 88 78 03 00"):
        raise AssertionError(f"bg destination stores changed: {destination_stores.hex()}")
    # The source bg end method writes task +60/+64 to target +48/+4C.
    end_writes = read_va(pe, 0x404157, 0x1B)
    if end_writes != bytes.fromhex(
            "8B 56 64 8B 46 60 39 41 48 75 05 39 51 4C 74 0B "
            "89 41 48 89 51 4C E8 3E 72 03 00"):
        raise AssertionError(f"bg end destination contract changed: {end_writes.hex()}")
    return {"vtable_slots": {k: {"slot_va": slot, "target_va": target}
                for k, (slot, target) in contracts.items()},
            "calls": call_targets,
            "bg_destination_store_bytes_403B1B": destination_stores.hex(),
            "bg_end_destination_bytes_404157": end_writes.hex(),
            "status": "pinned-source-contracts-match-original-PE"}


def run_probe(output: Path) -> dict:
    if not EXE.is_file() or sha256(EXE) != EXE_SHA256:
        raise ValueError("wrongbuild: original ORE_TUBA.EXE identity/hash mismatch")
    pe = PE(str(EXE))
    if len(pe.data) != EXE_SIZE or pe.machine != 0x14C or pe.magic != 0x10B or pe.image_base != 0x400000:
        raise ValueError("wrongbuild: expected original 32-bit ORE_TUBA.EXE")
    if not FUNC_LIB.is_file() or sha256(FUNC_LIB) != FUNC_LIB_SHA256:
        raise ValueError("wrongbuild: func_lib.sob source handoff hash mismatch")

    native_sources = check_source_files()
    native_contract = check_native_source_contract(pe)
    sp = run_sp_callback_cases(pe)
    bg = run_bg_parser_cases(pe)
    bg_callback = run_bg_callback_cases(pe)
    ticks = run_native_task_ticks(pe)

    sp_metrics = {"x": 640, "y": 480, "object_width": 100, "object_height": 50,
                  "viewport_width": 800, "viewport_height": 600}
    bg_metrics = dict(sp_metrics)
    for row in sp["cases"]:
        if source_model_position(row["token"], sp_metrics, "sp") != (row["x"], row["y"]):
            raise AssertionError(f"host parser model differs from sp oracle: {row}")
    for row in bg["cases"]:
        if source_model_position(row["token"], bg_metrics, "bg") != (row["x"], row["y"]):
            raise AssertionError(f"host parser model differs from bg oracle: {row}")

    output.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "status": "pass",
        "scope": "original-PE guest callbacks/parser/factory/tick; candidate TJS source contract checked statically",
        "host_launch": False,
        "source_identity": {"ore_tuba_sha256": EXE_SHA256, "ore_tuba_size": len(pe.data),
            "func_lib_sha256": FUNC_LIB_SHA256},
        "reused_wheels": {
            "pe": str(REVERSE / "pe_min.py"),
            "map_pe": str(TOOLS / "lucifen_vm_micro.py"),
            "cdecl": str(TOOLS / "lucifen_cdecl_probe.py"),
            "win32_thread_abi": str(TOOLS / "lucifen_win32_guest.py"),
            "unicorn_runtime": str(RUNTIME),
        },
        "candidate_source_files": native_sources,
        "pinned_source_contract": native_contract,
        "source_callbacks": {
            "sp_move_nonnull": sp,
            "bg_move_parser_fallback": bg,
            "bg_move_value_unwrap_and_nonnull_noop": bg_callback,
        },
        "native_tasks": ticks,
        "source_model_comparison": {
            "sp_position_tokens": len(sp["cases"]),
            "bg_position_tokens": len(bg["cases"]),
            "status": "all modeled parser coordinates match source guest outputs",
        },
        "limits": [
            "Guest source objects use controlled vtable stubs; no original heap, window, sprite manager, or game process is started.",
            "bg_move callback source comparison uses a no-change destination, so the original 0x43B3B0 manager body is not exercised.",
            "Task proof is one positive 0x20-byte record with zero x87 easing and a caller-supplied absolute u32 tick.",
            "Candidate TJS files were source-contract checked but no TJS engine/153 integration or scene AV run was invoked.",
        ],
    }
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=H_ROOT / "evidence/oracle-run-01.json")
    args = parser.parse_args()
    report = run_probe(args.out)
    print(json.dumps({"status": report["status"], "out": str(args.out),
        "sp_tokens": report["source_callbacks"]["sp_move_nonnull"]["count"],
        "bg_tokens": report["source_callbacks"]["bg_move_parser_fallback"]["count"],
        "bg_types": report["source_callbacks"]["bg_move_value_unwrap_and_nonnull_noop"]["count"],
        "ticks": {kind: len(value["trace"]) for kind, value in report["native_tasks"].items()}},
        ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
