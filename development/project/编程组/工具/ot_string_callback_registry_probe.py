#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Focused source/Unicorn comparison for OT native index 217.

Reuses the existing PE and guest-only wheels:
  * 逆向引擎/pe_min.py
  * 工具/lucifen_vm_micro.py::map_pe
  * 工具/lucifen_cdecl_probe.py::invoke_cdecl

The original executable is read as PE data and mapped into Unicorn only. It is
never started as a host process. Callback bodies are replaced by tiny guest
stubs for the dispatch-contract cases; this probe does not claim to implement
or run the original presentation callbacks.
"""
from __future__ import annotations

import argparse
import hashlib
import json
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
H_ROOT = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread181-ot-string-registry")

REGISTRATION_ROWS = [
    {"key": "sp_move", "key_slot": 0x4FB22C, "key_ptr": 0x4FB284,
     "kind_va": 0x4ED490, "kind": 1, "call_va": 0x41D569,
     "factory_va": 0x402F50, "factory_push_va": 0x41D564,
     "wrapper_va": 0x41D6D0, "wrapper_push_va": 0x41D557,
     "callback_va": 0x4033A0, "callback_push_va": 0x41D550,
     "extra": 0, "extra_push_va": 0x41D54F,
     "kind_load_va": 0x41D543, "kind_push_va": 0x41D55C,
     "key_load_va": 0x41D55D, "key_push_va": 0x41D563},
    {"key": "bg_move", "key_slot": 0x4FB230, "key_ptr": 0x4FB27C,
     "kind_va": 0x4ED491, "kind": 0, "call_va": 0x41D592,
     "factory_va": 0x4037D0, "factory_push_va": 0x41D58D,
     "wrapper_va": 0x41D6E0, "wrapper_push_va": 0x41D580,
     "callback_va": 0x403AC0, "callback_push_va": 0x41D579,
     "extra": 0, "extra_push_va": 0x41D578,
     "kind_load_va": 0x41D56C, "kind_push_va": 0x41D585,
     "key_load_va": 0x41D586, "key_push_va": 0x41D58C},
    {"key": "quake", "key_slot": 0x4FB234, "key_ptr": 0x4FB274,
     "kind_va": 0x4ED492, "kind": 3, "call_va": 0x41D5B3,
     "factory_va": 0x404180, "factory_push_va": 0x41D5AE,
     "wrapper_va": 0, "wrapper_push_va": 0x41D5A5,
     "callback_va": 0, "callback_push_va": 0x41D5A2,
     "extra": 0, "extra_push_va": 0x41D5A1,
     "kind_load_va": 0x41D595, "kind_push_va": 0x41D5A6,
     "key_load_va": 0x41D5A7, "key_push_va": 0x41D5AD},
    {"key": "noise", "key_slot": 0x4FB238, "key_ptr": 0x4FB26C,
     "kind_va": 0x4ED493, "kind": 3, "call_va": 0x41D5DA,
     "factory_va": 0x404A80, "factory_push_va": 0x41D5D5,
     "wrapper_va": 0, "wrapper_push_va": 0x41D5CC,
     "callback_va": 0, "callback_push_va": 0x41D5C9,
     "extra": 0, "extra_push_va": 0x41D5C8,
     "kind_load_va": 0x41D5BC, "kind_push_va": 0x41D5CD,
     "key_load_va": 0x41D5CE, "key_push_va": 0x41D5D4},
    {"key": "paper", "key_slot": 0x4FB23C, "key_ptr": 0x4FB264,
     "kind_va": 0x4ED494, "kind": 3, "call_va": 0x41D601,
     "factory_va": 0x405060, "factory_push_va": 0x41D5FC,
     "wrapper_va": 0, "wrapper_push_va": 0x41D5EB,
     "callback_va": 0, "callback_push_va": 0x41D5EA,
     "extra": 0, "extra_push_va": 0x41D5E9,
     "kind_load_va": 0x41D5DD, "kind_push_va": 0x41D5EC,
     "key_load_va": 0x41D5ED, "key_push_va": 0x41D5FB},
    {"key": "light", "key_slot": 0x4FB240, "key_ptr": 0x4FB25C,
     "kind_va": 0x4ED495, "kind": 3, "call_va": 0x41D628,
     "factory_va": 0x405E80, "factory_push_va": 0x41D623,
     "wrapper_va": 0, "wrapper_push_va": 0x41D612,
     "callback_va": 0, "callback_push_va": 0x41D611,
     "extra": 0, "extra_push_va": 0x41D610,
     "kind_load_va": 0x41D604, "kind_push_va": 0x41D613,
     "key_load_va": 0x41D614, "key_push_va": 0x41D622},
    {"key": "snow", "key_slot": 0x4FB244, "key_ptr": 0x4FB254,
     "kind_va": 0x4ED496, "kind": 3, "call_va": 0x41D64F,
     "factory_va": 0x406DA0, "factory_push_va": 0x41D64A,
     "wrapper_va": 0, "wrapper_push_va": 0x41D639,
     "callback_va": 0, "callback_push_va": 0x41D638,
     "extra": 0, "extra_push_va": 0x41D637,
     "kind_load_va": 0x41D62B, "kind_push_va": 0x41D63A,
     "key_load_va": 0x41D63B, "key_push_va": 0x41D649},
    {"key": "rain", "key_slot": 0x4FB248, "key_ptr": 0x4FB24C,
     "kind_va": 0x4ED497, "kind": 3, "call_va": 0x41D676,
     "factory_va": 0x407A50, "factory_push_va": 0x41D671,
     "wrapper_va": 0, "wrapper_push_va": 0x41D660,
     "callback_va": 0, "callback_push_va": 0x41D65F,
     "extra": 0, "extra_push_va": 0x41D65E,
     "kind_load_va": 0x41D652, "kind_push_va": 0x41D661,
     "key_load_va": 0x41D662, "key_push_va": 0x41D670},
]

MANAGER = 0x01001000
VECTOR = 0x01002000
ENTRY_BASE = 0x01003000
KEY_BASE = 0x01004000
FRAME = 0x01005000
CAPTURE = 0x01006000
HIT_COUNT = CAPTURE + 4
STUB_A = 0x02001000
STUB_B = 0x02001100
STUB_MINUS_ONE = 0x02001200
STUB_ERROR = 0x02001300
FRAME_TAIL = (0x00000000, 0x11223344, 0xAABBCCDD, 0x00000000)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_va(pe, va: int, size: int) -> bytes:
    off = pe.rva_to_off(va - pe.image_base)
    if off is None:
        raise ValueError(f"unmapped original VA {va:#x}")
    return bytes(pe.data[off:off + size])


def u32_va(pe, va: int) -> int:
    return struct.unpack("<I", read_va(pe, va, 4))[0]


def cstring_va(pe, va: int, limit: int = 64) -> bytes:
    data = read_va(pe, va, limit)
    end = data.find(b"\0")
    if end < 0:
        raise ValueError(f"unterminated static registration key at {va:#x}")
    return data[:end]


def one_instruction(md, pe, va: int):
    raw = read_va(pe, va, 15)
    ins = next(md.disasm(raw, va, count=1), None)
    if ins is None:
        raise ValueError(f"cannot decode original instruction at {va:#x}")
    return ins


def expect_push(md, pe, va: int, value: int) -> None:
    ins = one_instruction(md, pe, va)
    if ins.mnemonic != "push":
        raise ValueError(f"expected push at {va:#x}; got {ins.mnemonic} {ins.op_str}")
    if value == 0:
        if ins.op_str != "edi":
            raise ValueError(f"expected zeroed edi push at {va:#x}; got {ins.op_str}")
    elif not ins.operands or ins.operands[0].type != 2 or ins.operands[0].imm != value:
        raise ValueError(f"expected push {value:#x} at {va:#x}; got {ins.op_str}")


def expect_mov_memory(md, pe, va: int, dst_register: str, source_va: int,
                      source_width: int) -> None:
    ins = one_instruction(md, pe, va)
    if ins.mnemonic != "mov" or len(ins.operands) != 2:
        raise ValueError(f"expected static mov at {va:#x}; got {ins.mnemonic} {ins.op_str}")
    dst, src = ins.operands
    if ins.reg_name(dst.reg) != dst_register or src.type != 3:
        raise ValueError(f"unexpected static mov operands at {va:#x}: {ins.op_str}")
    if src.mem.disp != source_va or src.size != source_width:
        raise ValueError(f"unexpected static source at {va:#x}: {ins.op_str}")


def expect_call_vtable(md, pe, va: int) -> None:
    ins = one_instruction(md, pe, va)
    if (ins.mnemonic != "call" or not ins.operands or ins.operands[0].type != 3 or
            ins.operands[0].mem.disp != 0xC):
        raise ValueError(f"expected call [eax+0xC] at {va:#x}; got {ins.mnemonic} {ins.op_str}")


def static_registration_contract(pe):
    import capstone
    from capstone.x86_const import X86_OP_IMM, X86_OP_MEM, X86_OP_REG

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    md.detail = True
    if sha256(EXE) != EXE_SHA256:
        raise ValueError("wrongbuild: ORE_TUBA.EXE SHA-256 changed")
    if len(pe.data) != EXE_SIZE or pe.machine != 0x14C or pe.image_base != 0x400000:
        raise ValueError("wrongbuild: incompatible 32-bit OT executable identity")

    # Original application constructor stores the embedded registry in the
    # global; its class vtable's +0xC method is the static add routine.
    global_store = one_instruction(md, pe, 0x413557)
    if (global_store.mnemonic != "mov" or len(global_store.operands) != 2 or
            global_store.operands[0].type != X86_OP_MEM or
            global_store.operands[0].mem.disp != 0x503220 or
            global_store.reg_name(global_store.operands[1].reg) != "eax"):
        raise ValueError("registry global publication differs from pinned source")
    if u32_va(pe, 0x4EDCE4 + 0x0C) != 0x47E610:
        raise ValueError("registry vtable add-method target changed")
    ctor_vtable = one_instruction(md, pe, 0x411B2E)
    if (ctor_vtable.mnemonic != "mov" or len(ctor_vtable.operands) != 2 or
            ctor_vtable.operands[0].type != X86_OP_MEM or
            ctor_vtable.operands[0].mem.disp != 0 or
            ctor_vtable.operands[1].type != X86_OP_IMM or
            ctor_vtable.operands[1].imm != 0x4EDCE4):
        raise ValueError("registry constructor vtable store changed")
    startup_call = one_instruction(md, pe, 0x417C04)
    if (startup_call.mnemonic != "call" or not startup_call.operands or
            startup_call.operands[0].type != X86_OP_IMM or
            startup_call.operands[0].imm != 0x41D480):
        raise ValueError("static registry initializer call changed")

    # Constructor 0x47D690 writes the three vector pointers to zero. The
    # callback vector is then appended to by 0x47E610 through 0x425410.
    for va, displacement in ((0x47D69C, 4), (0x47D69F, 8), (0x47D6A2, 0x0C)):
        ins = one_instruction(md, pe, va)
        if (ins.mnemonic != "mov" or len(ins.operands) != 2 or
                ins.operands[0].type != X86_OP_MEM or
                ins.operands[0].mem.disp != displacement or
                ins.reg_name(ins.operands[1].reg) != "ecx"):
            raise ValueError(f"registry vector empty initialization changed at {va:#x}")
    append_call = one_instruction(md, pe, 0x47E6AF)
    if (append_call.mnemonic != "call" or not append_call.operands or
            append_call.operands[0].type != X86_OP_IMM or
            append_call.operands[0].imm != 0x425410):
        raise ValueError("registry vector append target changed")

    # Check the field mapping in the real 0x47E610 producer.
    field_assignments = (
        (0x47E67E, 4, "edi"),       # key pointer
        (0x47E684, 8, "ecx"),       # factory
        (0x47E68D, 0x0C, "eax"),    # invoke wrapper
        (0x47E699, 0x10, "edx"),    # callback returned by 0x47EBD0
        (0x47E666, 0x14, "esi"),    # zero initialized
        (0x47E6A2, 0x18, "eax"),    # extra
    )
    for va, displacement, source_register in field_assignments:
        ins = one_instruction(md, pe, va)
        if (ins.mnemonic != "mov" or len(ins.operands) != 2 or
                ins.operands[0].type != X86_OP_MEM or
                ins.operands[0].mem.disp != displacement or
                ins.reg_name(ins.operands[1].reg) != source_register):
            raise ValueError(f"registry entry field store changed at {va:#x}")

    rows = []
    for ordinal, row in enumerate(REGISTRATION_ROWS):
        key_ptr = u32_va(pe, row["key_slot"])
        key_bytes = cstring_va(pe, key_ptr)
        if key_ptr != row["key_ptr"] or key_bytes.decode("ascii") != row["key"]:
            raise ValueError(f"static key slot changed for registration {ordinal}")
        if read_va(pe, row["kind_va"], 1)[0] != row["kind"]:
            raise ValueError(f"static kind byte changed for registration {ordinal}")
        expect_mov_memory(md, pe, row["kind_load_va"], "dl", row["kind_va"], 1)
        expect_mov_memory(md, pe, row["key_load_va"], "edx", row["key_slot"], 4)
        kind_push = one_instruction(md, pe, row["kind_push_va"])
        if kind_push.op_str != "edx":
            raise ValueError(f"kind argument push changed for {row['key']}")
        key_push = one_instruction(md, pe, row["key_push_va"])
        if key_push.mnemonic != "push" or key_push.op_str != "edx":
            raise ValueError(f"key argument push changed for {row['key']}")
        expect_push(md, pe, row["factory_push_va"], row["factory_va"])
        expect_push(md, pe, row["wrapper_push_va"], row["wrapper_va"])
        expect_push(md, pe, row["callback_push_va"], row["callback_va"])
        expect_push(md, pe, row["extra_push_va"], row["extra"])
        expect_call_vtable(md, pe, row["call_va"])
        rows.append({
            "ordinal": ordinal,
            "key": row["key"],
            "key_ascii_hex": key_bytes.hex(),
            "kind": row["kind"],
            "key_pointer_slot_va": row["key_slot"],
            "key_pointer_va": key_ptr,
            "registration_call_va": row["call_va"],
            "entry_stride": 0x1C,
            "entry_fields": {
                "kind_byte": row["kind"],
                "key_pointer": key_ptr,
                "factory_va": row["factory_va"],
                "invoke_wrapper_va": row["wrapper_va"],
                "callback_va": row["callback_va"],
                "zero_at_0x14": 0,
                "extra_at_0x18": row["extra"],
            },
            "evidence_instructions": {
                "kind_load": row["kind_load_va"],
                "key_load": row["key_load_va"],
                "extra_push": row["extra_push_va"],
                "callback_push": row["callback_push_va"],
                "wrapper_push": row["wrapper_push_va"],
                "factory_push": row["factory_push_va"],
                "registration_call": row["call_va"],
            },
        })

    return {
        "registry_global_va": 0x503220,
        "registry_vtable_va": 0x4EDCE4,
        "add_method_va": 0x47E610,
        "vector_append_va": 0x425410,
        "lookup_helper_va": 0x47EBD0,
        "native_handler_va": 0x426720,
        "initial_vector": "constructor writes begin/end/capacity to zero",
        "post_bootstrap_vector": "eight ordered entry pointers if all allocations and registrations return normally",
        "registration_count": len(rows),
        "rows": rows,
        "runtime_status": "static-source-proven; original runtime vector not observed",
    }


def run05_source_key_contract():
    if sha256(FUNC_LIB) != FUNC_LIB_SHA256:
        raise ValueError("wrongbuild: locked OT func_lib.sob hash changed")
    sys.path.insert(0, str(REVERSE))
    from xvseg import Seg

    segment = Seg(str(FUNC_LIB))
    key = segment.strat(0x2AF59)
    observed_pointer = 0x5102AF59
    base = 0x51000000
    if key != "bg_move" or observed_pointer != base + 0x2AF59:
        raise ValueError("run05 h217 key pointer no longer maps to bg_move literal")
    return {
        "func_lib_sha256": FUNC_LIB_SHA256,
        "literal_offset": 0x2AF59,
        "literal_key": key,
        "observed_run05_arg0": observed_pointer,
        "observed_module_base": base,
        "observed_arg4": 0,
        "callsite": "s01_02b.sob+1648 > func_lib.sob+67932",
        "native_handler_va": 0x426720,
        "source_status": "literal-pointer-match; runtime callback effects remain unverified",
    }


def static_row_copy(row):
    return {
        "key": row["key"],
        "key_bytes": row["key"].encode("ascii"),
        "kind": row["kind"],
        "factory_va": row["factory_va"],
        "wrapper_va": row["wrapper_va"],
        "callback_va": row["callback_va"],
        "extra": row["extra"],
    }


def write_callback_stub(uc, address: int, return_value: int) -> None:
    # Capture the single cdecl argument pointer, increment one counter, then
    # return a raw EAX value. This is guest fixture code, not original code.
    code = (b"\x8B\x44\x24\x04" +                 # mov eax,[esp+4]
            b"\xA3" + struct.pack("<I", CAPTURE) + # mov [CAPTURE],eax
            b"\xFF\x05" + struct.pack("<I", HIT_COUNT) + # inc [HIT_COUNT]
            b"\xB8" + struct.pack("<I", return_value & 0xFFFFFFFF) +
            b"\xC3")
    uc.mem_write(address, code)


def guest_entry_bytes(record, key_pointer: int, callback_pointer: int) -> bytes:
    out = bytearray(0x1C)
    out[0] = record["kind"] & 0xFF
    struct.pack_into("<I", out, 4, key_pointer)
    struct.pack_into("<I", out, 8, record["factory_va"])
    struct.pack_into("<I", out, 0x0C, record["wrapper_va"])
    struct.pack_into("<I", out, 0x10, callback_pointer & 0xFFFFFFFF)
    struct.pack_into("<I", out, 0x14, 0)
    struct.pack_into("<I", out, 0x18, record["extra"])
    return bytes(out)


def create_guest(pe, records, key: bytes | None, callback_mode: dict[str, tuple[int, int]],
                 *, callback_stub_returns: dict[int, int] | None = None,
                 frame_tail: tuple[int, int, int, int] | None = None,
                 empty_vector: bool = False, null_manager: bool = False):
    import lucifen_vm_micro

    uc = lucifen_vm_micro.map_pe(pe)
    vector_entries = []
    key_pointers = {}
    for index, record in enumerate(records):
        key_ptr = KEY_BASE + index * 0x40
        key_pointers[index] = key_ptr
        uc.mem_write(key_ptr, record["key_bytes"] + b"\0")
        callback_pointer = record["callback_va"]
        if "guest_callback_pointer" in record:
            callback_pointer = record["guest_callback_pointer"]
        elif record["key"] in callback_mode:
            callback_pointer = callback_mode[record["key"]][0]
        entry_ptr = ENTRY_BASE + index * 0x20
        uc.mem_write(entry_ptr, guest_entry_bytes(record, key_ptr, callback_pointer))
        vector_entries.append(entry_ptr)
    if vector_entries:
        uc.mem_write(VECTOR, b"".join(struct.pack("<I", p) for p in vector_entries))
    begin = VECTOR
    end = VECTOR + len(vector_entries) * 4
    if empty_vector:
        end = begin
    uc.mem_write(MANAGER + 8, struct.pack("<I", begin))
    uc.mem_write(MANAGER + 0x0C, struct.pack("<I", end))
    uc.mem_write(0x503220, struct.pack("<I", 0 if null_manager else MANAGER))
    uc.mem_write(FRAME, struct.pack("<I", 0 if key is None else KEY_BASE + 0x400))
    if key is not None:
        uc.mem_write(KEY_BASE + 0x400, key + b"\0")
    if frame_tail is None:
        frame_tail = FRAME_TAIL
    uc.mem_write(FRAME + 4, struct.pack("<4I", *frame_tail))
    uc.mem_write(CAPTURE, b"\0" * 8)
    uc.mem_write(0x5031A0, struct.pack("<I", 0x13572468))
    uc.mem_write(0x5031AC, struct.pack("<I", 0x24681357))

    returns = dict(callback_stub_returns or {})
    returns.update({address: result for address, result in callback_mode.values()})
    for address, result in returns.items():
        write_callback_stub(uc, address, result)
    return uc, {
        "manager": 0 if null_manager else MANAGER,
        "vector_begin": begin,
        "vector_end": end,
        "entry_ptrs": vector_entries,
        "key_pointers": key_pointers,
        "entry_region": (ENTRY_BASE, ENTRY_BASE + max(1, len(records)) * 0x20),
        "vector_region": (VECTOR, VECTOR + max(1, len(records)) * 4),
    }


def registry_snapshot(uc, layout) -> bytes:
    if layout["manager"] == 0:
        return b""
    chunks = [bytes(uc.mem_read(MANAGER + 8, 8))]
    for pointer in layout["entry_ptrs"]:
        chunks.append(bytes(uc.mem_read(pointer, 0x1C)))
    return b"".join(chunks)


def run_native_case(pe, spec):
    from lucifen_cdecl_probe import invoke_cdecl
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP

    records = spec.get("records") or [static_row_copy(row) for row in REGISTRATION_ROWS]
    uc, layout = create_guest(
        pe, records, spec.get("key"), spec.get("callback_mode", {}),
        callback_stub_returns=spec.get("callback_stub_returns"),
        frame_tail=spec.get("frame_tail"),
        empty_vector=spec.get("empty_vector", False),
        null_manager=spec.get("null_manager", False))
    callback_addresses = set()
    for record in records:
        pointer = record.get("guest_callback_pointer", record["callback_va"])
        if record["key"] in spec.get("callback_mode", {}) and "guest_callback_pointer" not in record:
            pointer = spec["callback_mode"][record["key"]][0]
        if pointer:
            callback_addresses.add(pointer)
    callback_entries = []

    def on_callback_entry(_uc, address, _size, _user_data):
        if address in callback_addresses:
            argument_pointer = struct.unpack(
                "<I", _uc.mem_read(_uc.reg_read(UC_X86_REG_ESP) + 4, 4))[0]
            callback_entries.append({"va": address,
                                     "argument_pointer": argument_pointer})

    uc.hook_add(UC_HOOK_CODE, on_callback_entry)
    before = registry_snapshot(uc, layout)
    row = {
        "case_id": spec["case_id"],
        "input_key_hex": None if spec.get("key") is None else spec["key"].hex(),
        "fixture": spec.get("fixture", "static-eight-entry-registry; callback pointer replaced by guest stub where non-null"),
        "expected_behavior": spec["expected_behavior"],
        "registry_entry_count": len(records),
    }
    try:
        row["eax"] = invoke_cdecl(uc, 0x426720, [FRAME], count=200000, timeout=1000000) & 0xFFFFFFFF
        row["returned"] = True
    except Exception as exc:  # guest fault is a tested native outcome
        row["returned"] = False
        row["error"] = f"{type(exc).__name__}: {exc}"
        row["eip"] = uc.reg_read(UC_X86_REG_EIP)
        row["eax"] = uc.reg_read(UC_X86_REG_EAX) & 0xFFFFFFFF
    row["captured_callback_args_pointer"] = struct.unpack("<I", uc.mem_read(CAPTURE, 4))[0]
    row["callback_hits"] = struct.unpack("<I", uc.mem_read(HIT_COUNT, 4))[0]
    row["native_callback_entries"] = callback_entries
    row["native_callback_entry_count"] = len(callback_entries)
    row["native_callback_args_pointer"] = (
        callback_entries[0]["argument_pointer"] if callback_entries else 0)
    row["sp_move_global_0x5031A0"] = struct.unpack("<I", uc.mem_read(0x5031A0, 4))[0]
    row["sp_move_global_0x5031AC"] = struct.unpack("<I", uc.mem_read(0x5031AC, 4))[0]
    row["registry_unchanged"] = before == registry_snapshot(uc, layout)
    row["expected_callback_args_pointer"] = FRAME + 4
    return row


def model_outcome(spec):
    if spec.get("null_manager") or spec.get("key") is None:
        return {"returned": False, "fault_expected": True,
                "callback_hits": 0, "captured_callback_args_pointer": 0}
    if spec.get("empty_vector"):
        return {"returned": True, "eax": 0xFFFFFFFF,
                "callback_hits": 0, "captured_callback_args_pointer": 0}
    records = spec.get("records") or [static_row_copy(row) for row in REGISTRATION_ROWS]
    wanted = spec["key"]
    match = next((record for record in records
                  if record["key_bytes"] == wanted), None)
    if match is None or match["callback_va"] == 0:
        return {"returned": True, "eax": 0xFFFFFFFF,
                "callback_hits": 0, "captured_callback_args_pointer": 0}
    common_original_state = {
        "sp_move_global_0x5031A0": 0x13572468,
        "sp_move_global_0x5031AC": 0x24681357,
    }
    source_case = spec.get("source_callback_case")
    if source_case == "bg_move-null-target":
        return {"returned": True, "eax": 0xFFFFFFFF,
                "callback_hits": 0, "captured_callback_args_pointer": 0,
                "native_callback_entry_count": 1,
                "native_callback_args_pointer": FRAME + 4,
                **common_original_state}
    if source_case == "sp_move-defaults":
        tail = spec["frame_tail"]
        return {"returned": True, "eax": 0,
                "callback_hits": 0, "captured_callback_args_pointer": 0,
                "native_callback_entry_count": 1,
                "native_callback_args_pointer": FRAME + 4,
                "sp_move_global_0x5031A0": tail[1],
                "sp_move_global_0x5031AC": tail[2]}
    if source_case in ("sp_move-null-object", "sp_move-null-token"):
        return {"returned": True, "eax": 1,
                "callback_hits": 0, "captured_callback_args_pointer": 0,
                "native_callback_entry_count": 1,
                "native_callback_args_pointer": FRAME + 4,
                **common_original_state}
    mode = spec.get("callback_mode", {}).get(match["key"])
    callback_pointer = match.get("guest_callback_pointer", match["callback_va"])
    if mode is not None and "guest_callback_pointer" not in match:
        callback_pointer = mode[0]
    stub_returns = dict(spec.get("callback_stub_returns") or {})
    if mode is not None:
        stub_returns[mode[0]] = mode[1]
    if callback_pointer not in stub_returns:
        return {"returned": False, "fault_expected": True,
                "callback_hits": 0, "captured_callback_args_pointer": 0}
    result = stub_returns[callback_pointer]
    return {"returned": True, "eax": result & 0xFFFFFFFF,
            "callback_hits": 1, "captured_callback_args_pointer": FRAME + 4,
            "native_callback_entry_count": 1,
            "native_callback_args_pointer": FRAME + 4,
            **common_original_state,
            "stub_va": callback_pointer}


def make_cases():
    return [
        {"case_id": "sp_move-source-defaults-write", "key": b"sp_move",
         "callback_mode": {}, "source_callback_case": "sp_move-defaults",
         "frame_tail": (0, 0x11223344, 0xAABBCCDD, 0),
         "expected_behavior": "actual 0x4033A0 mode-zero branch writes args[1]/args[2] to process globals and returns zero"},
        {"case_id": "sp_move-source-null-object", "key": b"sp_move",
         "callback_mode": {}, "source_callback_case": "sp_move-null-object",
         "frame_tail": (1, 0, 0x01004000, 0),
         "expected_behavior": "actual 0x4033A0 returns one for a null object before parser entry"},
        {"case_id": "sp_move-source-null-token", "key": b"sp_move",
         "callback_mode": {}, "source_callback_case": "sp_move-null-token",
         "frame_tail": (1, 0x01003000, 0, 0),
         "expected_behavior": "actual 0x4033A0 reaches 0x402970; a null token returns parser status one"},
        {"case_id": "bg_move-source-null-target-value", "key": b"bg_move",
         "callback_mode": {}, "source_callback_case": "bg_move-null-target",
         "frame_tail": (0, 0x01004000, 0, 0),
         "expected_behavior": "actual 0x403AC0 calls 0x43CD70 with null then returns FFFFFFFF without target/task effects"},
        {"case_id": "sp_move-registered-callback", "key": b"sp_move",
         "callback_mode": {"sp_move": (STUB_A, 0x12345678)},
         "expected_behavior": "first registered non-null callback called once; raw EAX returned"},
        {"case_id": "bg_move-registered-callback", "key": b"bg_move",
         "callback_mode": {"bg_move": (STUB_B, 0x87654321)},
         "expected_behavior": "source-request key resolves to callback; framePtr+4 passed once"},
        {"case_id": "quake-registered-null-callback", "key": b"quake",
         "expected_behavior": "registered key has null +0x10 callback; native returns FFFFFFFF"},
        {"case_id": "rain-registered-null-callback", "key": b"rain",
         "expected_behavior": "registered key has null +0x10 callback; native returns FFFFFFFF"},
        {"case_id": "unknown-key", "key": b"unregistered",
         "expected_behavior": "no key match; native returns FFFFFFFF"},
        {"case_id": "case-sensitive-key", "key": b"BG_MOVE",
         "expected_behavior": "case mismatch; exact-byte lookup misses and returns FFFFFFFF"},
        {"case_id": "callback-raw-minus-one", "key": b"sp_move",
         "callback_mode": {"sp_move": (STUB_MINUS_ONE, 0xFFFFFFFF)},
         "expected_behavior": "callback is called despite raw return matching miss sentinel"},
        {"case_id": "callback-raw-error-code", "key": b"bg_move",
         "callback_mode": {"bg_move": (STUB_ERROR, 0xDEADBEEF)},
         "expected_behavior": "callback error-like raw code is passed through unchanged"},
        {"case_id": "empty-initialized-vector", "key": b"bg_move",
         "empty_vector": True,
         "expected_behavior": "initialized begin=end vector misses; not the expected post-bootstrap state"},
        {"case_id": "null-registry-global", "key": b"bg_move",
         "null_manager": True,
         "expected_behavior": "uninitialized global faults while helper reads registry fields"},
        {"case_id": "null-key-pointer", "key": None,
         "expected_behavior": "nonempty registry with null key pointer faults; not a legal miss"},
        {"case_id": "duplicate-first-match", "key": b"bg_move",
         "records": [
             {**static_row_copy(REGISTRATION_ROWS[1]), "guest_callback_pointer": STUB_A},
             {**static_row_copy(REGISTRATION_ROWS[1]), "ordinal": 8,
              "guest_callback_pointer": STUB_B},
         ],
         "callback_mode": {},
         "callback_stub_returns": {STUB_A: 0x0BADC0DE, STUB_B: 0xFACEB00C},
         "fixture": "synthetic duplicate names; verifies source-order first-match behavior",
         "expected_behavior": "lookup uses first matching entry; no dedup or sort"},
    ]


def check_case(actual, expected):
    if actual["returned"] != expected["returned"]:
        return False
    if expected.get("fault_expected"):
        return (not actual["returned"] and actual["callback_hits"] == 0 and
                actual["native_callback_entry_count"] == 0)
    fields = ("eax", "callback_hits", "captured_callback_args_pointer",
              "native_callback_entry_count", "native_callback_args_pointer",
              "sp_move_global_0x5031A0", "sp_move_global_0x5031AC")
    return (all(actual.get(field) == expected[field]
                for field in fields if field in expected) and
            actual["registry_unchanged"] is True)


def run_probe():
    from pe_min import PE

    pe = PE(str(EXE))
    static = static_registration_contract(pe)
    source_key = run05_source_key_contract()
    cases = []
    for spec in make_cases():
        actual = run_native_case(pe, spec)
        expected = model_outcome(spec)
        actual["expected"] = expected
        actual["match"] = check_case(actual, expected)
        cases.append(actual)
    passed = sum(1 for row in cases if row["match"])
    return {
        "schema": "apeiria.ot-string-callback-registry-217.probe/2",
        "exe": {"path": str(EXE), "sha256": EXE_SHA256, "bytes": EXE_SIZE,
                "execution": "PE mapped in Unicorn guest only; no host process"},
        "component": {
            "native_index": 217,
            "handler_va": 0x426720,
            "registry_global_va": 0x503220,
            "helper_va": 0x47EBD0,
            "source_key": source_key,
            "registration_contract": static,
            "dispatch_contract": {
                "key": "NUL-terminated bytes; exact case-sensitive compare",
                "entry_range": "[registry+8, registry+0xC), pointer stride 4",
                "callback_field": "entry+0x10",
                "callback_argument": "single cdecl pointer framePtr+4",
                "miss_or_null_callback_eax": 0xFFFFFFFF,
                "callback_return": "raw EAX passthrough",
                "registry_side_effect": "none in h217/helper; callback owns effects",
            },
            "native_callback_oracle": {
                "sp_move_va": 0x4033A0,
                "sp_move_mode_zero": {
                    "input": "callbackArgs[0]=0",
                    "writes": {"0x5031A0": "callbackArgs[1]",
                               "0x5031AC": "callbackArgs[2]"},
                    "result": 0,
                },
                "sp_move_early_results": {
                    "callbackArgs[0]!=0 and callbackArgs[1]==0": 1,
                    "callbackArgs[2]==0 after non-null object": "parser result 1",
                },
                "bg_move_va": 0x403AC0,
                "bg_move_null_value": {
                    "input": "callbackArgs[0]=0",
                    "callee_va": 0x43CD70,
                    "result": 0xFFFFFFFF,
                    "target_or_task_writes": 0,
                },
                "untested_nonnull": [
                    "sp_move target vtable parser +0x38 setter and host sprite service",
                    "bg_move variant value type 7..10 unwrapping, parser, and task scheduler",
                ],
            },
        },
        "cases": cases,
        "pass": passed,
        "total": len(cases),
        "limitations": [
            "The post-bootstrap eight-entry vector is reconstructed from static initializer and producer code; no original-process registry snapshot was observed.",
            "Unicorn executed the original 0x4033A0 mode-zero, null-object, and null-token branches and 0x403AC0 null-value branch. Non-null move/parser/sprite setter/task-scheduler paths remain typed gaps.",
            "The adapter now binds source-proven callback branches; it does not claim non-null bg_move/sp_move rendering or time progression.",
            "No game, GUI, audio/video device, desktop input, or original host executable was launched.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    h_root = H_ROOT.resolve()
    if not out.is_relative_to(h_root):
        parser.error("--out must stay inside the authorized thread181 H directory")
    if out.exists():
        parser.error(f"refusing to overwrite existing evidence: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    result = run_probe()
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print(f"PASS {result['pass']}/{result['total']} -> {out}")
    return 0 if result["pass"] == result["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
