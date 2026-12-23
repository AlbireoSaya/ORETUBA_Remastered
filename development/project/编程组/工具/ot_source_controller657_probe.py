# -*- coding: utf-8 -*-
"""Source probe for OT native vector index 657 (VA 0x431910).

Read-only against the original PE and the existing source IR.  The original
EXE is executed only as a Unicorn x86 guest; it is never launched on the host.
No GUI, game, desktop input, or live audio is used.

The probe proves, in three separate lanes:

  source     original PE: registration vector, push/call, vtable, type,
             constructor/bind/tick/close/destructor, guest state transitions
  component  the two private TJS files and the adapter key/ABI
  live       not run (no GUI/game/live AV)

Usage:
  python -B -X utf8 ot_source_controller657_probe.py \
      --out <evidence.json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

ROOT = Path(r"E:\ZCode Workspace\Galgame")
TOOLS = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具"
REVERSE = TOOLS.parent / "逆向引擎"
RUNTIME = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread169-ot-family208\runtime")
IR = ROOT / "子代理工作区" / "ISSUE-20261010-06" / "module-b0" / "ir-final-01"
REGISTRATION = IR / "registration.json"
NATIVE = TOOLS.parent / "原作忠实层" / "OT" / "ot_source_controller657_native.tjs"
ADAPTER = TOOLS.parent / "原作忠实层" / "OT" / "ot_source_controller657_adapter.tjs"
EXE = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
FUNC_LIB = ROOT / "临时" / "ISSUE-20261011-02" / "four-source-preservation-20261025-01" / "OT-roundtrip" / "func_lib.sob"

for p in (str(TOOLS), str(REVERSE), str(RUNTIME)):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ["LIBUNICORN_PATH"] = str(RUNTIME / "unicorn" / "lib")
if hasattr(os, "add_dll_directory"):
    os.add_dll_directory(str(RUNTIME / "unicorn" / "lib"))

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_PROT_ALL, UC_HOOK_CODE, UcError
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EIP,
                               UC_X86_REG_ESP)
from pe_min import PE
from lucifen_vm_micro import map_pe
from lucifen_win32_guest import install_win32_x86_thread_abi

H657 = 0x431910
VECTOR_INDEX = 657
CTOR = 0x4BA410
BIND = 0x4BA570
TICK = 0x4BA450
CLOSE = 0x4BA820
DTOR = 0x4BAF40
VTABLE = 0x4F0164
TYPE_GETTER = 0x4BB120
TYPE_ID = 0x2711
OBJECT_SIZE = 0x44
MANAGER = 0x50010000
SENT = MANAGER + 0x20
AUDIO = 0x50011000
STREAM_A = AUDIO + 0x04
STREAM_B = AUDIO + 0xF0
GUARD = 0x50011500
VT_STREAM = 0x50014000
VT_GUARD = 0x50014100
VT_MANAGER = 0x50014200
STUB = 0x50015000
HEAP = 0x50020000
FRAME = 0x50021000
PATH_A = 0x50030000
PATH_B = 0x50030100
STR_A = 0x50030200
STR_B = 0x50030300
CLOCK_WORD = 0x50022000
CLOCK_STUB = 0x50016000
IAT_STRCMP = 0x4ED0CC
IAT_STRLEN = 0x4ED0FC
IAT_STRCPY = 0x4ED100
OPEN = 0x48FFD0
SCRATCH = 0x50000000
SCRATCH_SIZE = 0x200000
STACK_LIMIT = 0x02000000
STACK_BASE = 0x02010000
SP = 0x02008000
SENTINEL = 0x0200F000


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def u32(data: bytes, off: int) -> int:
    return struct.unpack_from("<I", data, off)[0]


class Checker:
    def __init__(self, pe: PE):
        self.pe = pe
        self.checks = []

    def check(self, name: str, ok: bool, detail=""):
        self.checks.append({"name": name, "ok": bool(ok), "detail": detail})
        return bool(ok)

    def u32(self, va: int) -> int:
        off = self.pe.rva_to_off(va - self.pe.image_base)
        if off is None:
            raise ValueError("unmapped %08x" % va)
        return u32(self.pe.data, off)

    def bytes_at(self, va: int, n: int) -> bytes:
        off = self.pe.rva_to_off(va - self.pe.image_base)
        if off is None:
            raise ValueError("unmapped %08x" % va)
        return self.pe.data[off:off + n]

    def disasm(self, va: int, n: int = 80):
        from capstone import Cs, CS_ARCH_X86, CS_MODE_32
        md = Cs(CS_ARCH_X86, CS_MODE_32)
        out = []
        for ins in md.disasm(self.bytes_at(va, n), va):
            out.append((ins.address, ins.mnemonic, ins.op_str))
        return out

    def contains_call(self, va: int, target: int, span: int = 0x400) -> bool:
        for a, m, o in self.disasm(va, span):
            if m == "call":
                try:
                    if int(o, 0) == target:
                        return True
                except ValueError:
                    pass
        return False

    def contains_mov_vtable(self, va: int, vtable: int, span: int = 0x120) -> bool:
        needle = b"\xc7\x00" + struct.pack("<I", vtable)
        return needle in self.bytes_at(va, span)


class Harness:
    def __init__(self, pe: PE):
        self.pe = pe
        self.uc = map_pe(pe)
        self.uc.mem_map(SCRATCH, SCRATCH_SIZE, UC_PROT_ALL)
        self.abi = install_win32_x86_thread_abi(
            self.uc, stack_limit=STACK_LIMIT, stack_base=STACK_BASE)
        self.alloc_next = HEAP
        self.alloc_log = []
        self.free_log = []
        self.clock = 1000
        self.calls = []
        self.events = []
        self.stub = {}
        self.alive = {0: 1, 1: 1}
        self.open_result = 0
        self._write_stubs()
        self._build_fixtures()
        self._install_hooks()

    def _w(self, addr, data):
        if isinstance(data, int):
            data = struct.pack("<I", data & 0xFFFFFFFF)
        self.uc.mem_write(addr, data)

    def _r(self, addr, size=4):
        return int.from_bytes(self.uc.mem_read(addr, size), "little")

    def _ws(self, addr, text):
        self.uc.mem_write(addr, text.encode("latin1") + b"\x00")

    def _cs(self, addr):
        out = bytearray()
        while True:
            b = self.uc.mem_read(addr + len(out), 1)[0]
            if b == 0:
                break
            out.append(b)
            if len(out) > 4096:
                break
        return bytes(out).decode("latin1")

    def _code_stub(self, name, code):
        addr = STUB
        used = set(self.stub.values())
        while addr in used:
            addr += 0x40
        self.stub[name] = addr
        self._w(addr, code)
        return addr

    def _write_stubs(self):
        self._code_stub("ret0", b"\x31\xc0\xc3")
        self._code_stub("ret1", b"\xb8\x01\x00\x00\x00\xc3")
        self._code_stub("ret1_4", b"\xb8\x01\x00\x00\x00\xc2\x04\x00")
        self._code_stub("ret1_8", b"\xb8\x01\x00\x00\x00\xc2\x08\x00")
        self._code_stub("ret1_16", b"\xb8\x01\x00\x00\x00\xc2\x10\x00")
        self._code_stub("ret4", b"\x8b\x44\x24\x04\xc2\x04\x00")
        self._code_stub("alive8", b"\xb0\x01\xc2\x08\x00")
        self._code_stub("strcmp", b"\x31\xc0\xc2\x08\x00")
        self._code_stub("strlen", b"\x31\xc0\xc3")
        self._code_stub("strcpy", b"\x8b\x44\x24\x04\xc3")
        self._w(CLOCK_STUB, b"\xa1" + struct.pack("<I", CLOCK_WORD) + b"\xc3")
        self.stub["stop"] = self.stub["ret0"]
        self.stub["play_once"] = self.stub["ret0"]
        self.stub["play_loop"] = self.stub["ret0"]
        self.stub["setvol"] = self.stub["ret4"]
        self.stub["prepare"] = self.stub["ret1_4"]
        self.stub["guard"] = self.stub["ret0"]

    def _vtable(self, base, entries, default="ret0"):
        for i in range(64):
            self._w(base + i * 4, self.stub.get(entries.get(i, default),
                                                self.stub[default]))

    def _build_fixtures(self):
        self._w(MANAGER, VT_MANAGER)
        self._w(MANAGER + 0x04, 0)
        self._w(MANAGER + 0x08, SENT)
        self._w(MANAGER + 0x0C, 0)
        self._w(MANAGER + 0x210, VT_GUARD)
        self._w(SENT, SENT)
        self._w(SENT + 4, SENT)

        def pe_u32(va):
            return u32(self.pe.data, self.pe.rva_to_off(va - self.pe.image_base))

        self._pe_u32 = pe_u32
        for i in range(12):
            self._w(VT_MANAGER + i * 4, pe_u32(0x4EDD34 + i * 4))
        self._w(GUARD, VT_GUARD)
        self._w(AUDIO + 0x1E0, 0x100)
        self._w(AUDIO + 0x1E4, 0)
        self._w(AUDIO + 0x1E8, 0)
        self._w(AUDIO + 0x1DC, STREAM_A)
        self._w(AUDIO + 0x200, 1)
        self._w(AUDIO + 0x204, 0)
        self._w(AUDIO + 0x208, 0)
        self._w(AUDIO + 0x20C, 0)
        self._w(AUDIO + 0x210, VT_GUARD)
        for base in (STREAM_A, STREAM_B):
            for off in range(0, 0xEC, 4):
                self._w(base + off, 0)
            self._w(base, VT_STREAM)
            self._w(base + 0xE0, 100)
        self._vtable(VT_STREAM, {
            0x10 // 4: "stop",
            0x14 // 4: "play_once",
            0x18 // 4: "play_loop",
            0x38 // 4: "alive8",
            0x3C // 4: "setvol",
            0x40 // 4: "prepare",
        })
        self._vtable(VT_GUARD, {1: "guard", 2: "guard"})
        self._w(0x503218, MANAGER)
        self._w(0x503630, AUDIO)
        self.uc.mem_write(0x503869, b"\x00")
        self._w(0x4ED234, CLOCK_STUB)
        self._w(CLOCK_WORD, self.clock)
        self._w(IAT_STRCMP, self.stub["strcmp"])
        self._w(IAT_STRLEN, self.stub["strlen"])
        self._w(IAT_STRCPY, self.stub["strcpy"])
        self._ws(PATH_A, "BGM\\BGM01.OGG")
        self._ws(PATH_B, "BGM\\BGM01B.OGG")

    def _install_hooks(self):
        uc = self.uc
        hooks = {
            self.stub["strcmp"]: self._h_strcmp,
            self.stub["strlen"]: self._h_strlen,
            self.stub["strcpy"]: self._h_strcpy,
            self.stub["stop"]: lambda u, a: self._h_stream_method("stop")(u, a),
            self.stub["play_once"]: lambda u, a: self._h_stream_method("play_once")(u, a),
            self.stub["play_loop"]: lambda u, a: self._h_stream_method("play_loop")(u, a),
            self.stub["setvol"]: lambda u, a: self._h_stream_method("setvol")(u, a),
            self.stub["prepare"]: lambda u, a: self._h_stream_method("prepare")(u, a),
            self.stub["alive8"]: lambda u, a: self._h_stream_method("alive")(u, a),
        }

        def on_code(uc_, addr, size, ud):
            self.calls.append(addr)
            if addr == 0x4DB99D:
                size_arg = self._r(uc_.reg_read(UC_X86_REG_ESP) + 4)
                aligned = (size_arg + 15) & ~15
                blk = self.alloc_next
                self.alloc_next += aligned
                self.alloc_log.append({"size": size_arg, "addr": blk})
                self._w(blk, b"\x00" * aligned)
                uc_.reg_write(UC_X86_REG_EAX, blk)
                self._ret(uc_)
            elif addr == 0x433C40:
                self.free_log.append(self._r(uc_.reg_read(UC_X86_REG_ESP) + 4))
                self._ret(uc_)
            elif addr == 0x4ED234:
                uc_.reg_write(UC_X86_REG_EAX, self.clock)
                self._ret(uc_)
            elif addr == 0x4390A0:
                self._popn(uc_, 4)
            elif addr == 0x4390C0:
                self._ret(uc_)
            elif addr == OPEN:
                self.events.append({
                    "event": "open",
                    "this": uc_.reg_read(UC_X86_REG_ECX),
                    "a1": self._r(uc_.reg_read(UC_X86_REG_ESP) + 4),
                    "a2": self._r(uc_.reg_read(UC_X86_REG_ESP) + 8),
                })
                uc_.reg_write(UC_X86_REG_EAX, self.open_result)
                self._popn(uc_, 8)
            elif addr in hooks:
                hooks[addr](uc_, addr)
        uc.hook_add(UC_HOOK_CODE, on_code)

    def _ret(self, uc):
        ret = self._r(uc.reg_read(UC_X86_REG_ESP))
        uc.reg_write(UC_X86_REG_ESP, uc.reg_read(UC_X86_REG_ESP) + 4)
        uc.reg_write(UC_X86_REG_EIP, ret)

    def _popn(self, uc, n):
        ret = self._r(uc.reg_read(UC_X86_REG_ESP))
        uc.reg_write(UC_X86_REG_ESP, uc.reg_read(UC_X86_REG_ESP) + 4 + n)
        uc.reg_write(UC_X86_REG_EIP, ret)

    def _h_strcmp(self, uc, addr):
        a = self._r(uc.reg_read(UC_X86_REG_ESP) + 4)
        b = self._r(uc.reg_read(UC_X86_REG_ESP) + 8)
        sa = self._cs(a) if a else None
        sb = self._cs(b) if b else None
        uc.reg_write(UC_X86_REG_EAX, 0 if sa == sb else
                     (1 if (sa or "") > (sb or "") else 0xFFFFFFFF))
        self._popn(uc, 8)

    def _h_strlen(self, uc, addr):
        a = self._r(uc.reg_read(UC_X86_REG_ESP) + 4)
        uc.reg_write(UC_X86_REG_EAX, len(self._cs(a)) if a else 0)
        self._popn(uc, 4)

    def _h_strcpy(self, uc, addr):
        dst = self._r(uc.reg_read(UC_X86_REG_ESP) + 4)
        src = self._r(uc.reg_read(UC_X86_REG_ESP) + 8)
        if src:
            self._ws(dst, self._cs(src))
        else:
            self.uc.mem_write(dst, b"\x00")
        uc.reg_write(UC_X86_REG_EAX, dst)
        self._popn(uc, 8)

    def _h_stream_method(self, name):
        def hook(uc, addr):
            this = uc.reg_read(UC_X86_REG_ECX)
            arg = self._r(uc.reg_read(UC_X86_REG_ESP) + 4)
            idx = 0 if this == STREAM_A else (1 if this == STREAM_B else -1)
            if name == "alive":
                self.events.append({"event": "alive", "stream": idx,
                                    "value": self.alive.get(idx, 0)})
                uc.reg_write(UC_X86_REG_EAX, 1 if self.alive.get(idx, 0) else 0)
                self._popn(uc, 8)
            else:
                self.events.append({"event": name, "stream": idx, "arg": arg})
                if name == "setvol":
                    uc.reg_write(UC_X86_REG_EAX, arg)
                    self._popn(uc, 4)
                elif name == "prepare":
                    uc.reg_write(UC_X86_REG_EAX, 1)
                    self._popn(uc, 4)
                else:
                    uc.reg_write(UC_X86_REG_EAX, 0)
                    self._ret(uc)
        return hook

    def invoke_cdecl(self, addr, args):
        self._w(SP, SENTINEL)
        self.uc.mem_write(SP + 4, b"".join(struct.pack("<I", a) for a in args))
        self.uc.reg_write(UC_X86_REG_ESP, SP)
        self.uc.emu_start(addr, SENTINEL, timeout=2000000, count=400000)
        if self.uc.reg_read(UC_X86_REG_EIP) != SENTINEL:
            raise RuntimeError("no return")
        return self.uc.reg_read(UC_X86_REG_EAX) & 0xFFFFFFFF

    def invoke_thiscall(self, addr, this, args):
        self._w(SP, SENTINEL)
        self.uc.mem_write(SP + 4, b"".join(struct.pack("<I", a) for a in args))
        self.uc.reg_write(UC_X86_REG_ECX, this)
        self.uc.reg_write(UC_X86_REG_ESP, SP)
        self.uc.emu_start(addr, SENTINEL, timeout=2000000, count=400000)
        if self.uc.reg_read(UC_X86_REG_EIP) != SENTINEL:
            raise RuntimeError("no return")
        return self.uc.reg_read(UC_X86_REG_EAX) & 0xFFFFFFFF

    def wrapper(self):
        for a in self.alloc_log:
            if a["size"] == OBJECT_SIZE:
                return a["addr"]
        return None

    def dump_wrapper(self, w):
        out = {
            "vtable": self._r(w),
            "b14": self._r(w + 0x14, 1),
            "d18": self._r(w + 0x18),
            "end": self._r(w + 0x20),
            "span": self._r(w + 0x24),
            "delay": self._r(w + 0x28),
            "target_vol": self._r(w + 0x2C),
            "initial_vol": self._r(w + 0x30),
            "start": self._r(w + 0x34),
            "state": self._r(w + 0x38, 1),
            "claimed": self._r(w + 0x39, 1),
            "fade_flag": self._r(w + 0x3A, 1),
            "audio_mgr": self._r(w + 0x3C),
            "stream": self._r(w + 0x40),
        }
        return out

    def frame(self, values):
        for i, v in enumerate(values):
            self._w(FRAME + i * 4, v & 0xFFFFFFFF)

    def run_case(self, name, args, ticks, alive=None, manager_add_fail=False,
                 audio200=1, pre_paths=None, null_context=False,
                 null_audio=False, open_result=0, alive_at_tick=None):
        self.clock = 1000
        self._w(CLOCK_WORD, self.clock)
        self.open_result = open_result
        self._w(0x503218, MANAGER)
        self._w(0x503630, AUDIO)
        if null_context:
            self._w(0x503218, 0)
        if null_audio:
            self._w(0x503630, 0)
        self._w(MANAGER + 0x08, SENT)
        self._w(MANAGER + 0x0C, 0)
        self._w(SENT, SENT)
        self._w(SENT + 4, SENT)
        self._w(AUDIO + 0x1DC, STREAM_A)
        self._w(AUDIO + 0x1E8, 0)
        self._w(AUDIO + 0x200, audio200)
        self._w(AUDIO + 0x204, 0)
        self._w(AUDIO + 0x1E0, 0x100)
        self.alloc_log.clear()
        self.free_log.clear()
        self.events.clear()
        self.calls.clear()
        if alive:
            self.alive = dict(alive)
        if manager_add_fail:
            self._w(VT_MANAGER + 4, self.stub["ret1_16"])
        else:
            self._w(VT_MANAGER + 4, self._pe_u32(0x4EDD34 + 4))
        for base in (STREAM_A, STREAM_B):
            self._w(base + 0xD8, 0)
            self._w(base + 0xDC, 0)
            self._w(base + 0xE0, 100)
            self._w(base + 0xE4, 0)
            self._w(base + 0xE8, 0)
        if pre_paths:
            idx, pa, pb = pre_paths
            base = STREAM_A if idx == 0 else STREAM_B
            self._ws(STR_A, pa)
            if pb:
                self._ws(STR_B, pb)
            self._w(base + 0xD8, STR_A)
            self._w(base + 0xDC, STR_B if pb else 0)
        self.frame(args)
        out = {"case": name, "args": [
            hex(a) if a > 0x10000 else a for a in args]}
        try:
            status = self.invoke_cdecl(H657, [FRAME])
            out["status"] = status
            if alive_at_tick is not None:
                self.alive = dict(alive_at_tick)
            w = self.wrapper()
            out["wrapper"] = w
            out["manager_count"] = self._r(MANAGER + 0x0C)
            out["audio_active"] = "A" if self._r(AUDIO + 0x1DC) == STREAM_A else "B"
            out["audio_1e8"] = self._r(AUDIO + 0x1E8)
            out["audio_204"] = self._r(AUDIO + 0x204)
            if w and w not in self.free_log:
                out["fields"] = self.dump_wrapper(w)
                out["streamA"] = self._stream_view(STREAM_A)
                out["streamB"] = self._stream_view(STREAM_B)
                out["ticks"] = []
                for t in ticks:
                    if w in self.free_log:
                        break
                    self.clock = t
                    self._w(CLOCK_WORD, t)
                    self.invoke_thiscall(0x47E280, MANAGER, [t])
                    row = {
                        "t": t,
                        "count": self._r(MANAGER + 0x0C),
                        "active": "A" if self._r(AUDIO + 0x1DC) == STREAM_A else "B",
                        "volA": self._r(STREAM_A + 0xE0),
                        "volB": self._r(STREAM_B + 0xE0),
                        "freed": w in self.free_log,
                    }
                    if not row["freed"]:
                        row.update({
                            "state": self._r(w + 0x38, 1),
                            "claimed": self._r(w + 0x39, 1),
                            "start": self._r(w + 0x34),
                            "stream": self._r(w + 0x40),
                        })
                    out["ticks"].append(row)
            out["events"] = list(self.events)
            out["alloc"] = list(self.alloc_log)
            out["free"] = list(self.free_log)
        except UcError as e:
            out["uc_error"] = str(e)
            out["eip"] = hex(self.uc.reg_read(UC_X86_REG_EIP))
            out["esp"] = hex(self.uc.reg_read(UC_X86_REG_ESP))
            out["alloc"] = list(self.alloc_log)
            out["last_calls"] = [hex(x) for x in self.calls[-12:]]
        return out

    def _stream_view(self, base):
        return {
            "d8": self._cs(self._r(base + 0xD8)) if self._r(base + 0xD8) else None,
            "dc": self._cs(self._r(base + 0xDC)) if self._r(base + 0xDC) else None,
            "e0": self._r(base + 0xE0),
            "e8": self._r(base + 0xE8),
        }


def static_source_checks(pe: PE, registration: dict):
    c = Checker(pe)
    vec = registration.get("vector", [])
    c.check("registration.vector.count", len(vec) == 798, "count=%d" % len(vec))
    row = vec[VECTOR_INDEX] if len(vec) > VECTOR_INDEX else {}
    c.check("registration.vector[657].handler_va",
            row.get("handler_va") == H657,
            "value=%s" % hex(row.get("handler_va", 0)))
    c.check("registration.vector[657].push_va",
            row.get("push_va") == 0x41750D,
            "value=%s" % hex(row.get("push_va", 0)))
    c.check("registration.vector[657].call_va",
            row.get("call_va") == 0x417514,
            "value=%s" % hex(row.get("call_va", 0)))
    c.check("registration.vector[657].fileoffset",
            row.get("call_fileoffset") == 95508,
            "value=%s" % row.get("call_fileoffset"))
    push = c.bytes_at(0x41750D, 5)
    c.check("pe.push_431910", push == b"\x68" + struct.pack("<I", H657),
            push.hex())
    call = c.disasm(0x417514, 8)
    c.check("pe.call_422730", any(m == "call" and o == "0x422730"
                                  for _, m, o in call), str(call[:2]))
    c.check("pe.vtable_ctor", c.u32(VTABLE + 0x00) == DTOR,
            hex(c.u32(VTABLE + 0x00)))
    c.check("pe.vtable_type", c.u32(VTABLE + 0x04) == TYPE_GETTER,
            hex(c.u32(VTABLE + 0x04)))
    c.check("pe.vtable_tick", c.u32(VTABLE + 0x08) == TICK,
            hex(c.u32(VTABLE + 0x08)))
    c.check("pe.vtable_close", c.u32(VTABLE + 0x0C) == 0x4BA560,
            hex(c.u32(VTABLE + 0x0C)))
    c.check("pe.type_getter_2711",
            c.bytes_at(TYPE_GETTER, 6) == b"\xb8\x11\x27\x00\x00\xc3",
            c.bytes_at(TYPE_GETTER, 6).hex())
    c.check("pe.ctor_vtable_4f0164",
            c.contains_mov_vtable(CTOR, VTABLE, 0x40),
            c.bytes_at(CTOR, 0x40).hex())
    c.check("pe.ctor_ret_8", b"\xc2\x08\x00" in c.bytes_at(CTOR, 0x40),
            "")
    c.check("pe.handler_alloc_44",
            c.bytes_at(0x431944, 2) == b"\x6a\x44", c.bytes_at(0x431944, 2).hex())
    c.check("pe.bind_calls_toggle", c.contains_call(BIND, 0x453120),
            "0x453120")
    c.check("pe.bind_calls_volume", c.contains_call(BIND, 0x452D00),
            "0x452D00")
    c.check("pe.bind_calls_open", c.contains_call(BIND, OPEN),
            "0x48FFD0")
    c.check("pe.tick_calls_toggle", c.contains_call(TICK, 0x453120),
            "0x453120")
    c.check("pe.tick_calls_close", c.contains_call(TICK, CLOSE),
            "0x4BA820")
    c.check("pe.close_calls_stop", c.contains_call(CLOSE, 0x453010),
            "0x453010")
    c.check("pe.close_calls_toggle", c.contains_call(CLOSE, 0x453120),
            "0x453120")
    c.check("pe.dtor_frees", c.contains_call(DTOR, 0x433C40),
            "0x433C40")
    return c.checks


def tjs_balance(text: str):
    """Rough TJS brace/paren/bracket balance outside strings and comments."""
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j + 1
            continue
        if ch == "/" and nxt == "*":
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if ch == '"':
            i += 1
            escape = False
            while i < n:
                c = text[i]
                if escape:
                    escape = False
                elif c == "\\":
                    escape = True
                elif c == '"':
                    i += 1
                    break
                i += 1
            continue
        if ch in "([{":
            stack.append(ch)
        elif ch in ")]}":
            if not stack or stack[-1] != pairs[ch]:
                return False, "mismatch " + ch
            stack.pop()
        i += 1
    if stack:
        return False, "unclosed " + "".join(stack)
    return True, ""


def component_checks():
    checks = []
    native = NATIVE.read_text(encoding="utf-8", errors="replace")
    adapter = ADAPTER.read_text(encoding="utf-8", errors="replace")

    def add(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    ok, detail = tjs_balance(native)
    add("native.balanced", ok, detail)
    ok, detail = tjs_balance(adapter)
    add("adapter.balanced", ok, detail)

    for name in ("OTK10SourceController657Info",
                 "OTK10SourceController657Create",
                 "OTK10SourceController657Bind",
                 "OTK10SourceController657Tick",
                 "OTK10SourceController657Close",
                 "OTK10SourceController657Destroy"):
        add("native." + name, ("function " + name) in native)
    for name in ("OTK10SourceController657AdapterInstall",
                 "OTK10SourceController657AdapterBindHost",
                 "OTK10SourceController657H657",
                 "OTK10SourceController657AdapterTick",
                 "OTK10SourceController657AdapterStatus",
                 "OTK10SourceController657AdapterBindSoundBuffers"):
        add("adapter." + name, ("function " + name) in adapter)
    add("adapter.replaces_4397328",
        'OTK10SourceController657AdapterReplacedKey = "4397328"' in adapter)
    add("adapter.installs_handler",
        "table[OTK10SourceController657AdapterReplacedKey] =\n        OTK10SourceController657H657" in adapter or
        "table[OTK10SourceController657AdapterReplacedKey] = OTK10SourceController657H657" in adapter)
    add("native.no_character_factory", "OTK10CharacterCreate" not in native)
    add("native.no_synthetic_600f", "0x600F0000" not in native)
    add("adapter.no_character_factory", "OTK10CharacterCreate" not in adapter)
    add("adapter.no_synthetic_600f", "0x600F0000" not in adapter)
    add("adapter.host_gap",
        "OTK10_SOURCE_CONTROLLER657_HOST_GAP:host_not_bound" in adapter)
    add("native.null_audio_status_1",
        "record.last_status = 1" in native and "null-context-or-audio-manager" in native)
    add("native.status_2", "record.last_status = 2" in native)
    add("native.status_3", "record.last_status = 3" in native)
    add("native.status_minus1", "record.last_status = -1" in native)
    add("native.status_minus2", "record.last_status = -2" in native)
    add("native.frame_six",
        all(("framePtr + %d" % i) in adapter for i in (4, 8, 12, 16, 20)))
    add("native.returns_integer",
        "return status;" in adapter and "return record;" not in adapter)
    add("adapter.two_buffers", "buffers.count < 2" in adapter)
    add("adapter.secondary_gap", "secondary-path-chain" in adapter)
    add("native.type_2711", "type_id: 0x2711" in native)
    add("native.vtable_4f0164", "vtable: 0x4F0164" in native)
    add("native.handler_431910", "handler_va: 0x431910" in native)
    add("native.object_44", "object_size: 0x44" in native)
    return checks


def guest_matrix(pe: PE):
    specs = [
        dict(name="happy_loop", args=[1000, PATH_A, 1, PATH_B, 1000, -1],
             ticks=[1000, 1500, 2000]),
        dict(name="once_vol50", args=[1000, PATH_A, 0, 0, 1000, 50],
             ticks=[1000, 1500, 2000]),
        dict(name="null_context", args=[1000, PATH_A, 1, PATH_B, 1000, -1],
             ticks=[], null_context=True),
        dict(name="null_audio", args=[1000, PATH_A, 1, PATH_B, 1000, -1],
             ticks=[], null_audio=True),
        dict(name="duplicate", args=[1000, PATH_A, 1, PATH_B, 1000, -1],
             ticks=[], pre_paths=(0, "BGM\\BGM01.OGG", "BGM\\BGM01B.OGG")),
        dict(name="open_fail", args=[1000, PATH_A, 1, PATH_B, 1000, -1],
             ticks=[], open_result=1),
        dict(name="add_fail", args=[1000, PATH_A, 1, PATH_B, 1000, -1],
             ticks=[], manager_add_fail=True),
        dict(name="immediate", args=[1000, PATH_A, 1, PATH_B, 1000, -1],
             ticks=[], audio200=0),
        dict(name="dead_at_tick", args=[1000, PATH_A, 1, PATH_B, 1000, -1],
             ticks=[1000], alive_at_tick={0: 0, 1: 0}),
        dict(name="fadeout_overlap",
             args=[1000, PATH_A, 1, PATH_B, 250, -1],
             ticks=[1000, 1500, 1800, 2000, 2250, 2300, 2800]),
        dict(name="zero_span", args=[0, PATH_A, 1, PATH_B, 0, -1],
             ticks=[1000]),
        dict(name="sentinel_defaults",
             args=[1000, PATH_A, 0xFFFF, 0, 0xFFFF, -1],
             ticks=[1000, 1500, 2000]),
    ]
    cases = []
    for spec in specs:
        h = Harness(pe)
        cases.append(h.run_case(**spec))
    return cases


def expect_cases(cases):
    by_name = {c["case"]: c for c in cases}
    checks = []

    def add(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    for c in cases:
        add("guest.%s.no_uc_error" % c["case"], "uc_error" not in c,
            c.get("uc_error", ""))
    c = by_name["happy_loop"]
    add("guest.happy_loop.status", c.get("status") == 0, c.get("status"))
    add("guest.happy_loop.scheduled", c.get("manager_count") == 1, c.get("manager_count"))
    add("guest.happy_loop.vtable", c.get("fields", {}).get("vtable") == VTABLE,
        c.get("fields", {}).get("vtable"))
    add("guest.happy_loop.type_fields",
        c.get("fields", {}).get("span") == 1000 and
        c.get("fields", {}).get("delay") == 0 and
        c.get("fields", {}).get("end") == 1000,
        str(c.get("fields")))
    add("guest.happy_loop.prepared_child",
        c.get("streamB", {}).get("d8") == "BGM\\BGM01.OGG" and
        c.get("streamB", {}).get("dc") == "BGM\\BGM01B.OGG" and
        c.get("streamB", {}).get("e8") == 1,
        json.dumps(c.get("streamB"), ensure_ascii=False))
    ticks = c.get("ticks", [])
    add("guest.happy_loop.tick_count", len(ticks) == 3, len(ticks))
    if len(ticks) == 3:
        add("guest.happy_loop.tick1",
            ticks[0].get("state") == 1 and ticks[0].get("claimed") == 1 and
            ticks[0].get("freed") is False and ticks[0].get("volA") == 100,
            json.dumps(ticks[0], ensure_ascii=False))
        add("guest.happy_loop.tick2",
            ticks[1].get("volA") == 50 and ticks[1].get("volB") == 50,
            json.dumps(ticks[1], ensure_ascii=False))
        add("guest.happy_loop.tick3",
            ticks[2].get("freed") is True and ticks[2].get("count") == 0,
            json.dumps(ticks[2], ensure_ascii=False))
    c = by_name["once_vol50"]
    add("guest.once_vol50.status", c.get("status") == 0, c.get("status"))
    add("guest.once_vol50.target", c.get("fields", {}).get("target_vol") == 50,
        c.get("fields", {}).get("target_vol"))
    t = c.get("ticks", [])
    add("guest.once_vol50.ramp", len(t) >= 2 and t[1].get("volB") == 25,
        json.dumps(t[:2], ensure_ascii=False))
    add("guest.null_context.status", by_name["null_context"].get("status") == 1,
        by_name["null_context"].get("status"))
    add("guest.null_audio.status", by_name["null_audio"].get("status") == 1,
        by_name["null_audio"].get("status"))
    add("guest.duplicate.status",
        by_name["duplicate"].get("status") == 0xFFFFFFFF,
        by_name["duplicate"].get("status"))
    add("guest.open_fail.status", by_name["open_fail"].get("status") == 2,
        by_name["open_fail"].get("status"))
    add("guest.add_fail.status", by_name["add_fail"].get("status") == 3,
        by_name["add_fail"].get("status"))
    add("guest.immediate.status",
        by_name["immediate"].get("status") == 0xFFFFFFFE,
        by_name["immediate"].get("status"))
    add("guest.dead_at_tick.closed",
        by_name["dead_at_tick"].get("ticks") and
        by_name["dead_at_tick"]["ticks"][0].get("freed") is True,
        json.dumps(by_name["dead_at_tick"].get("ticks"), ensure_ascii=False))
    c = by_name["fadeout_overlap"]
    add("guest.fadeout_overlap.fields",
        c.get("fields", {}).get("delay") == 750 and
        c.get("fields", {}).get("end") == 1750 and
        c.get("fields", {}).get("span") == 1000,
        str(c.get("fields")))
    t = c.get("ticks", [])
    add("guest.fadeout_overlap.before_start",
        len(t) >= 3 and t[0].get("claimed") == 0 and
        t[1].get("claimed") == 0 and t[2].get("claimed") == 1,
        json.dumps(t[:3], ensure_ascii=False))
    add("guest.fadeout_overlap.closed",
        len(t) >= 7 and t[6].get("freed") is True and t[6].get("count") == 0,
        json.dumps(t[-1], ensure_ascii=False))
    add("guest.zero_span.closed",
        by_name["zero_span"].get("ticks") and
        by_name["zero_span"]["ticks"][0].get("freed") is True,
        json.dumps(by_name["zero_span"].get("ticks"), ensure_ascii=False))
    c = by_name["sentinel_defaults"]
    add("guest.sentinel_defaults.status", c.get("status") == 0, c.get("status"))
    add("guest.sentinel_defaults.fields",
        c.get("fields", {}).get("delay") == 0 and
        c.get("fields", {}).get("end") == 1000,
        str(c.get("fields")))
    add("guest.sentinel_defaults.closed",
        c.get("ticks") and c["ticks"][-1].get("freed") is True,
        json.dumps(c.get("ticks", []), ensure_ascii=False))
    return checks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(
        Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
             r"\dispatch-20261103-thread188-ot-controller657"
             r"\evidence\controller657-source-01.json")))
    args = ap.parse_args()
    out_path = Path(args.out)

    if not REGISTRATION.is_file():
        print("MISSING_REGISTRATION=" + str(REGISTRATION))
        return 2
    registration = json.loads(REGISTRATION.read_text(encoding="utf-8"))
    exe_before = sha256(EXE)
    func_before = sha256(FUNC_LIB)
    pe = PE(str(EXE))

    source_checks = static_source_checks(pe, registration)
    component = component_checks()
    cases = guest_matrix(pe)
    guest = expect_cases(cases)
    exe_after = sha256(EXE)
    func_after = sha256(FUNC_LIB)

    source_ok = all(x["ok"] for x in source_checks)
    component_ok = all(x["ok"] for x in component)
    guest_ok = all(x["ok"] for x in guest)
    hashes_ok = exe_before == exe_after and func_before == func_after
    passed = source_ok and component_ok and guest_ok and hashes_ok

    out = {
        "schema": "apeiria.ot188.source-controller657-probe/1",
        "issue": "ISSUE-20261011-02",
        "thread": 188,
        "branch": "issue/ISSUE-20261011-02-original-fidelity",
        "source": {
            "original_exe": str(EXE),
            "exe_sha256_before": exe_before,
            "exe_sha256_after": exe_after,
            "func_lib": str(FUNC_LIB),
            "func_lib_sha256_before": func_before,
            "func_lib_sha256_after": func_after,
            "registration_vector": str(REGISTRATION),
            "host_launched": False,
            "executed_only_as_unicorn_guest": True,
        },
        "identity": {
            "index": VECTOR_INDEX,
            "handler_va": hex(H657),
            "handler_key_decimal": str(H657),
            "vtable": hex(VTABLE),
            "type_getter_va": hex(TYPE_GETTER),
            "type_id": hex(TYPE_ID),
            "object_size": hex(OBJECT_SIZE),
            "constructor_va": hex(CTOR),
            "bind_va": hex(BIND),
            "tick_va": hex(TICK),
            "close_va": hex(CLOSE),
            "destructor_va": hex(DTOR),
            "source_class": "ot.source.bgm.timed-crossfade-controller",
            "is_character": 0,
            "is_render_object": 0,
            "is_chr_factory": 0,
        },
        "source_checks": source_checks,
        "component_checks": component,
        "guest_cases": cases,
        "guest_checks": guest,
        "component": {
            "native": str(NATIVE),
            "adapter": str(ADAPTER),
            "native_sha256": sha256(NATIVE),
            "adapter_sha256": sha256(ADAPTER),
            "adapter_replaced_key": "4397328",
        },
        "live": {
            "status": "not-run",
            "gui": False,
            "game": False,
            "desktop_input": False,
            "live_av": False,
            "reason": "source/component only; 153 owns the real runner and live scene/AV",
        },
        "gaps": [
            "No GUI/game/live scene/AV was run in this probe.",
            "The host contract's KRKR secondary-path chaining is not proven; the adapter raises a typed gap instead of faking it.",
            "The adapter's loop mapping requires WaveSoundBuffer.loop; otherwise it raises OTK10_SOURCE_CONTROLLER657_GAP:loop-mode.",
            "153 must bind the real audio manager and frame timer; the probe does not hot-plug the live runner.",
        ],
        "hashes_unchanged": hashes_ok,
        "source_passed": source_ok,
        "component_passed": component_ok,
        "guest_passed": guest_ok,
        "passed": passed,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8", newline="\n")
    print("passed=%s source=%s component=%s guest=%s hashes=%s" % (
        passed, source_ok, component_ok, guest_ok, hashes_ok))
    print("out=" + str(out_path))
    for group in (source_checks, component, guest):
        for item in group:
            if not item["ok"]:
                print("FAIL %s %s" % (item["name"], item.get("detail", "")))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
