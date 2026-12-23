#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ot_family208_probe.py -- read-only probe for OT native family 207..213.

Reuses, without modifying:
  * 逆向引擎/pe_min.py                 PE/rva mapping
  * 逆向引擎/xreg.py                   static 798-entry registration enumeration
  * 原作语义片段/native_contracts.py   registration()/cfg()/location()
  * 工具/lucifen_vm_micro.py           Unicorn PE mapping (guest only)
  * 工具/lucifen_cdecl_probe.py        cdecl return check

The original EXE/DLL are never started as host processes.

Usage:
  python -B -X utf8 ot_family208_probe.py dump --lo 195 --hi 262 --out <json>
  python -B -X utf8 ot_family208_probe.py registry --out <json>
  python -B -X utf8 ot_family208_probe.py emulate --out <json>
  python -B -X utf8 ot_family208_probe.py run --index 208 --va 0x426560 --arg 0x1000800 --out <json>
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
SNIPPET = PROGRAM / "原作语义片段"
TOOLS = PROGRAM / "工具"
for _p in (str(REVERSE), str(SNIPPET), str(TOOLS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

EXE = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
SHA = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"

import capstone  # noqa: E402
from pe_min import PE  # noqa: E402
import native_contracts as nc  # noqa: E402


def checked_pe(path: Path = EXE) -> PE:
    pe = PE(str(path))
    digest = hashlib.sha256(pe.data).hexdigest()
    if digest.lower() != SHA:
        raise ValueError("wrongbuild: " + digest)
    if len(pe.data) != 1101824 or pe.machine != 0x14C or pe.image_base != 0x400000:
        raise ValueError("wrongbuild: incompatible PE identity")
    return pe


def registry_rows():
    return nc.registration(checked_pe())


def _insn_row(ins):
    return {"va": ins["va"], "hex": ins["bytes"],
            "mnemonic": ins["mnemonic"], "operands": ins["operands"],
            "memory": ins["memory"]}


def dump_one(pe: PE, index: int, va: int):
    c = nc.cfg(pe, va)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    calls = []
    for call in c["calls"]:
        target = call["target"]
        row = dict(call)
        if target is not None:
            off = pe.rva_to_off(target - pe.image_base)
            if off is not None:
                seq = []
                for i in md.disasm(pe.data[off:off + 32], target):
                    seq.append("%s %s" % (i.mnemonic, i.op_str))
                    if len(seq) >= 3:
                        break
                row["target_first"] = " ; ".join(seq)
                row["target_bytes"] = pe.data[off:off + 32].hex()
        calls.append(row)
    return {"index": index, "va": va, "va_hex": "0x%08X" % va,
            "instruction_count": len(c["instructions"]),
            "instructions": [_insn_row(i) for i in c["instructions"]],
            "edges": c["edges"], "calls": calls,
            "unresolved_targets": c["unresolved_targets"],
            "switch_tables": c["switch_tables"],
            "normal_cfg_complete": c["normal_cfg_complete"]}


def cmd_dump(args):
    pe = checked_pe()
    by_index = {r["handler_index"]: r["handler_va"] for r in registry_rows()}
    out = {"schema": "apeiria.ot169.family208.dump/1", "exe_sha256": SHA,
           "registration_count": len(by_index),
           "domain": "ot-static-constructor-order",
           "runtime_vector": "runtime-unverified", "rows": []}
    for index in range(args.lo, args.hi + 1):
        if index in by_index:
            out["rows"].append(dump_one(pe, index, by_index[index]))
    text = json.dumps(out, ensure_ascii=False, indent=1)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print("EMITTED", args.out, "rows", len(out["rows"]))
    else:
        print(text)


def cmd_registry(args):
    rows = registry_rows()
    out = {"schema": "apeiria.ot169.family208.registry/1", "exe_sha256": SHA,
           "count": len(rows),
           "vector": [{"index": r["handler_index"],
                       "handler_va": r["handler_va"],
                       "handler_va_hex": "0x%08X" % r["handler_va"],
                       "callsite_va": r["va"], "push_va": r["push_va"]}
                      for r in rows],
           "runtime_vector": "runtime-unverified"}
    text = json.dumps(out, ensure_ascii=False, indent=1)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print("EMITTED", args.out)
    else:
        print(text)


def _u32(b, off=0):
    return struct.unpack_from("<I", b, off)[0]


# ---- guest component harness (Unicorn only) -------------------------------
STUB_BASE = 0x3000000
COUNTER_BASE = 0x3000500
MGR = 0x1000000
SENTINEL = 0x1000100
NODE_BASE = 0x1000200
LAYER_BASE = 0x1000400
OBJ_BASE = 0x1000A00
PAYLOAD = 0x1000800
ARG_BLOCK = 0x1000900

STUB_DTOR = 0x3000000
STUB_GETID = 0x3000010
STUB_CLOSE = 0x3000020
STUB_TICK = 0x3000040
STUB_PULSE = 0x3000060
STUB_LAYER_TICK = 0x30000A0
STUB_LAYER_PULSE = 0x30000C0
STUB_NOW = 0x3000080
LAYER_VTABLE = 0x3000100
OBJ_VTABLE = 0x3000140
REAL_MANAGER_VTABLE = 0x4EDD34  # *[0x503214] vtable, from 0x411AC5


def _guest_setup(uc, objects):
    """Lay out a manager list + wrapper records + object tokens.

    objects: list of (object_token, closing_flag). Each list node points at a
    wrapper whose [+0] is its vtable, [+4] is the object token and [+0x14] is
    the closing flag. Single tick/pulse dispatches on the object token's
    vtable; all tick/pulse dispatches on the wrapper vtable.
    """
    from unicorn import UC_PROT_ALL, UcError

    try:
        uc.mem_map(STUB_BASE, 0x10000, UC_PROT_ALL)
    except UcError:
        pass  # mapped by an earlier case
    # layer dtor: mov eax,1; ret 4
    uc.mem_write(STUB_DTOR, bytes.fromhex("b801000000c20400"))
    # layer getId: mov eax,[ecx+4]; ret
    uc.mem_write(STUB_GETID, bytes.fromhex("8b4104c3"))
    # layer close: inc [counter+0]; xor eax,eax; ret
    uc.mem_write(STUB_CLOSE, bytes.fromhex("a10005000340a30005000333c0c3"))
    # id-object tick virtual: inc [counter+4]; save tick at +0x14; ret 4
    uc.mem_write(STUB_TICK, bytes.fromhex(
        "a10405000340a3040500038b442404a314050003c20400"))
    # id-object pulse virtual: inc [counter+8]; save arg at +0x18; ret 4
    uc.mem_write(STUB_PULSE, bytes.fromhex(
        "a10805000340a3080500038b442404a318050003c20400"))
    # wrapper tick: inc [counter+0xC]; save tick at +0x1C; ret 4
    uc.mem_write(STUB_LAYER_TICK, bytes.fromhex(
        "a10c05000340a30c0500038b442404a31c050003c20400"))
    # wrapper pulse: inc [counter+0x10]; save arg at +0x20; ret 4
    uc.mem_write(STUB_LAYER_PULSE, bytes.fromhex(
        "a11005000340a3100500038b442404a320050003c20400"))
    # clock stub: mov eax,0x1234; ret
    uc.mem_write(STUB_NOW, bytes.fromhex("b834120000c3"))
    uc.mem_write(LAYER_VTABLE, struct.pack(
        "<9I", STUB_DTOR, STUB_GETID, 0, STUB_CLOSE, 0, 0, 0,
        STUB_LAYER_TICK, STUB_LAYER_PULSE))
    uc.mem_write(OBJ_VTABLE, struct.pack(
        "<9I", 0, 0, 0, 0, 0, 0, 0, STUB_TICK, STUB_PULSE))

    uc.mem_write(MGR, b"\0" * 0x2000)
    # The manager's own vtable is the real one, so the real manager methods
    # (0x47DF90 etc.) run; only the layer and object virtuals are stubs.
    uc.mem_write(MGR, struct.pack("<I", REAL_MANAGER_VTABLE))
    uc.mem_write(0x503214, struct.pack("<I", MGR))
    uc.mem_write(0x503869, b"\0")                       # GetTickCount branch
    uc.mem_write(0x4ED234, struct.pack("<I", STUB_NOW))  # GetTickCount IAT
    uc.mem_write(0x4ED468, struct.pack("<I", STUB_NOW))  # timeGetTime IAT

    nodes = []
    for i, (token, closing) in enumerate(objects):
        layer = LAYER_BASE + i * 0x40
        obj = OBJ_BASE + i * 0x40
        node = NODE_BASE + i * 0x20
        nodes.append((node, layer))
        uc.mem_write(obj, struct.pack("<I", OBJ_VTABLE))
        uc.mem_write(layer, struct.pack("<II", LAYER_VTABLE, token))
        uc.mem_write(layer + 0x14, bytes([closing]))
        uc.mem_write(node, struct.pack("<I", SENTINEL))
        uc.mem_write(node + 8, struct.pack("<I", layer))
    uc.mem_write(SENTINEL, struct.pack("<I", nodes[0][0] if nodes else SENTINEL))
    for i in range(len(nodes) - 1):
        uc.mem_write(nodes[i][0], struct.pack("<I", nodes[i + 1][0]))
    uc.mem_write(MGR + 8, struct.pack("<I", SENTINEL))


def _model_call(state, counters, handler, arg):
    """Python transcription of ot_family208_native.tjs manager contract.

    Single tick/pulse (210/212) dispatch on the object vtable; the all
    variants (211/213) dispatch on the wrapper vtable (native 0x47E100 /
    0x47E1B0 load ecx from the list node, unlike 0x47E0B0 / 0x47E160).
    """
    out = {"eax": 0, "fault": False}
    signed = arg - 0x100000000 if arg >= 0x80000000 else arg
    if handler == 207:
        out["eax"] = 1 if any(r["id"] == arg for r in state) else 0
    elif handler == 208:
        if arg == 0:
            out["fault"] = True
            return out
        for rec in state:
            if rec["id"] == arg and rec["closing"] == 0:
                rec["closing"] = 1
                counters["close_calls"] += 1
                out["eax"] = 1
                break
    elif handler == 209:
        for rec in state:
            if rec["id"] == arg and rec["closing"] == 0:
                rec["closing"] = 1
                counters["close_calls"] += 1
    elif handler == 210:
        for rec in state:
            if rec["id"] == arg:
                counters["tick_object"] += 1
                out["eax"] = 1
                break
    elif handler == 211:
        for rec in state:
            if signed < 0 or rec["id"] == arg:
                counters["tick_layer"] += 1
    elif handler == 212:
        for rec in state:
            if rec["id"] == arg:
                counters["pulse_object"] += 1
                out["eax"] = 1
                break
    elif handler == 213:
        for rec in state:
            if signed < 0 or rec["id"] == arg:
                counters["pulse_layer"] += 1
    return out


def cmd_emulate(args):
    import lucifen_vm_micro as vm
    from lucifen_cdecl_probe import invoke_cdecl
    from unicorn.x86_const import UC_X86_REG_EIP

    uc = vm.map_pe(checked_pe())
    reg = {r["handler_index"]: r["handler_va"] for r in registry_rows()}
    tokens = [OBJ_BASE, OBJ_BASE + 0x40, OBJ_BASE + 0x80]
    layers = [(tokens[0], 0), (tokens[1], 0), (tokens[2], 0)]
    missing = 0x0BADF00D
    cases = [
        (207, tokens[0], 1), (207, missing, 1),
        (208, tokens[0], 2), (208, missing, 1),
        (209, tokens[0], 1),
        (210, tokens[1], 1), (210, missing, 1),
        (211, 0xFFFFFFFF, 1), (211, tokens[0], 1),
        (212, tokens[1], 1), (213, 0xFFFFFFFF, 1),
    ]
    rows = []
    for handler, arg, repeat in cases:
        _guest_setup(uc, layers)
        if handler == 208:
            # payload[0] is a pointer to a u32 slot; the slot holds the token.
            slots = [PAYLOAD + i * 0x40 for i in range(repeat)]
            slot_tokens = [tokens[0], tokens[2]][:repeat]
            for slot, token in zip(slots, slot_tokens):
                uc.mem_write(slot, struct.pack("<I", token))
            call_blocks = []
            for i, slot in enumerate(slots):
                block = ARG_BLOCK + i * 0x10
                uc.mem_write(block, struct.pack("<I", slot))
                call_blocks.append(block)
        else:
            slots = [PAYLOAD]
            uc.mem_write(PAYLOAD, struct.pack("<I", arg))
            call_blocks = [PAYLOAD]
        uc.mem_write(COUNTER_BASE, b"\0" * 20)
        result = {"handler": handler, "arg": arg, "arg_hex": "0x%08X" % arg,
                  "repeat": repeat, "slots": ["0x%08X" % s for s in slots]}
        try:
            eaxes = [invoke_cdecl(uc, reg[handler], [b], count=200000,
                                  timeout=1000000) for b in call_blocks]
            counters = struct.unpack("<9I", uc.mem_read(COUNTER_BASE, 36))
            result.update({
                "native_eax": eaxes,
                "native_slots": [_u32(uc.mem_read(s, 4)) for s in slots],
                "native_flags": [uc.mem_read(LAYER_BASE + i * 0x40 + 0x14, 1)[0]
                                 for i in range(len(layers))],
                "native_close_calls": counters[0],
                "native_tick_object": counters[1],
                "native_pulse_object": counters[2],
                "native_tick_layer": counters[3],
                "native_pulse_layer": counters[4],
                "native_last_object_tick": counters[5],
                "native_last_object_pulse": counters[6],
                "native_last_layer_tick": counters[7],
                "native_last_layer_pulse": counters[8],
                "native_fault": False})
            state = [{"id": lid, "closing": flag} for lid, flag in layers]
            mc = {"close_calls": 0, "tick_object": 0, "pulse_object": 0,
                  "tick_layer": 0, "pulse_layer": 0}
            if handler == 208:
                expected_eax = [_model_call(state, mc, handler, token)["eax"]
                                for token in slot_tokens]
            else:
                expected_eax = [_model_call(state, mc, handler, arg)["eax"]
                                for _ in call_blocks]
            expected_slots = [0 if handler == 208 else arg for _ in slots]
            ok = (eaxes == expected_eax and
                  result["native_slots"] == expected_slots and
                  result["native_flags"] == [r["closing"] for r in state] and
                  result["native_close_calls"] == mc["close_calls"] and
                  result["native_tick_object"] == mc["tick_object"] and
                  result["native_pulse_object"] == mc["pulse_object"] and
                  result["native_tick_layer"] == mc["tick_layer"] and
                  result["native_pulse_layer"] == mc["pulse_layer"])
            if mc["tick_object"] > 0:
                ok = ok and result["native_last_object_tick"] == 0x1234
            if mc["tick_layer"] > 0:
                ok = ok and result["native_last_layer_tick"] == 0x1234
            if mc["pulse_object"] > 0:
                ok = ok and result["native_last_object_pulse"] == 0x1234
            if mc["pulse_layer"] > 0:
                ok = ok and result["native_last_layer_pulse"] == 0x1234
            result["model_eax"] = expected_eax
            result["model_flags"] = [r["closing"] for r in state]
            result["model_counters"] = mc
            result["match"] = 1 if ok else 0
        except Exception as exc:  # noqa: BLE001 - native fault is evidence
            result.update({"native_fault": True,
                           "native_error": "%s: %s" % (type(exc).__name__, exc),
                           "native_eip": "0x%08X" % uc.reg_read(UC_X86_REG_EIP),
                           "match": 0})
        rows.append(result)

    # 208 with a null slot address: native dereferences address 0.
    _guest_setup(uc, layers)
    uc.mem_write(ARG_BLOCK, struct.pack("<I", 0))
    uc.mem_write(COUNTER_BASE, b"\0" * 36)
    null_case = {"handler": 208, "arg": 0, "arg_hex": "0x00000000",
                 "repeat": 1, "slots": ["0x%08X" % ARG_BLOCK]}
    try:
        invoke_cdecl(uc, reg[208], [ARG_BLOCK], count=200000, timeout=1000000)
        null_case["native_fault"] = False
        null_case["match"] = 0
    except Exception as exc:  # noqa: BLE001
        null_case["native_fault"] = True
        null_case["native_error"] = "%s: %s" % (type(exc).__name__, exc)
        null_case["native_eip"] = "0x%08X" % uc.reg_read(UC_X86_REG_EIP)
        null_case["match"] = 1
    null_case["model_fault"] = True
    rows.append(null_case)

    out = {"schema": "apeiria.ot169.family208.emulate/1", "exe_sha256": SHA,
           "domain": "ot-static-constructor-order",
           "runtime_vector": "runtime-unverified",
           "harness": "unicorn guest only; real manager vtable 0x4EDD34; "
                      "synthetic wrapper and id-object virtual targets",
           "layers": layers,
           "clock": "stub GetTickCount/timeGetTime returns 0x1234",
           "cases": rows,
           "pass": sum(1 for r in rows if r.get("match") == 1),
           "total": len(rows)}
    text = json.dumps(out, ensure_ascii=False, indent=1)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print("EMITTED", args.out, "PASS", out["pass"], "/", out["total"])
    else:
        print(text)


def cmd_run(args):
    import lucifen_vm_micro as vm
    from lucifen_cdecl_probe import invoke_cdecl
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP

    uc = vm.map_pe(checked_pe())
    payload = args.payload
    uc.mem_write(payload, b"".join(struct.pack("<I", v) for v in args.arg))
    result = {"schema": "apeiria.ot169.family208.run/1", "index": args.index,
              "va": "0x%08X" % args.va, "payload": "0x%08X" % payload,
              "args": ["0x%08X" % v for v in args.arg]}
    try:
        result["eax"] = invoke_cdecl(uc, args.va, [payload], count=args.count,
                                     timeout=args.timeout)
        result["eax_hex"] = "0x%08X" % result["eax"]
        result["returned"] = True
    except Exception as exc:  # noqa: BLE001
        result["returned"] = False
        result["error"] = "%s: %s" % (type(exc).__name__, exc)
        result["eip"] = "0x%08X" % uc.reg_read(UC_X86_REG_EIP)
        result["eax"] = uc.reg_read(UC_X86_REG_EAX)
    if args.read:
        mem = {}
        for spec in args.read:
            addr_s, size_s = spec.split(":")
            addr, size = int(addr_s, 0), int(size_s, 0)
            try:
                mem[spec] = uc.mem_read(addr, size).hex()
            except Exception as exc:  # noqa: BLE001
                mem[spec] = "ERR:%s" % exc
        result["read"] = mem
    text = json.dumps(result, ensure_ascii=False, indent=1)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print("EMITTED", args.out)
    else:
        print(text)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("dump")
    d.add_argument("--lo", type=int, default=195)
    d.add_argument("--hi", type=int, default=262)
    d.add_argument("--out")
    d.set_defaults(func=cmd_dump)

    r = sub.add_parser("registry")
    r.add_argument("--out")
    r.set_defaults(func=cmd_registry)

    e = sub.add_parser("emulate")
    e.add_argument("--out")
    e.set_defaults(func=cmd_emulate)

    q = sub.add_parser("run")
    q.add_argument("--index", type=int, required=True)
    q.add_argument("--va", type=lambda s: int(s, 0), required=True)
    q.add_argument("--arg", type=lambda s: int(s, 0), action="append", required=True)
    q.add_argument("--payload", type=lambda s: int(s, 0), default=0x2008000)
    q.add_argument("--count", type=int, default=200000)
    q.add_argument("--timeout", type=int, default=1000000)
    q.add_argument("--read", action="append")
    q.add_argument("--out")
    q.set_defaults(func=cmd_run)

    a = ap.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
