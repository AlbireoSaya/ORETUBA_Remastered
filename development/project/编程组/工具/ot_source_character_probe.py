#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OT native vector index 672 source-object probe.

The dispatch-authorized filenames use "source character", but the original
class is an audio fade-out controller. This probe proves the class identity,
the 0x3C-byte object contract, the 0x4F01D0 vtable/0x2714 type, the manager
scheduling path, and the create/tick/close lifecycle against the original
ORE_TUBA.EXE used only as a Unicorn guest.

Modes:
  static  parse PE/vtable/manager contracts and the legacy misbinding
  guest   run H672 create/tick/close and failure branches in Unicorn
  all     both (default)

No host process is launched. The original EXE is read-only and is never
executed by the host. Guest fixtures are explicitly labelled.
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


TOOLS = Path(__file__).resolve().parent
REVERSE = TOOLS.parent / "逆向引擎"
for _path in (TOOLS, REVERSE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

DEFAULT_EXE = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
EXPECTED_EXE_SHA256 = (
    "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"
)
DEFAULT_RUNTIME = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
    r"\dispatch-20261103-thread169-ot-family208\runtime"
)
DEFAULT_REGISTRATION = Path(
    r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261010-06"
    r"\module-b0\ir-final-01\registration.json"
)
DEFAULT_OUTPUT = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
    r"\dispatch-20261103-thread186-ot-source-character-contract"
    r"\evidence\source-character-guest-01.json"
)

H672_INDEX = 672
H672_VA = 0x00431CA0
H672_REGISTER_PUSH_VA = 0x004175C1
H672_REGISTER_CALL_VA = 0x004175C8
H672_REGISTER_FILE_OFFSET = 95688
H672_CTOR_VA = 0x004BAF20
H672_ATTACH_VA = 0x004BAFE0
H672_TICK_VA = 0x004BAF60
H672_CLOSE_VA = 0x004BB0D0
H672_VTABLE = 0x004F01D0
H672_TYPE_GETTER_VA = 0x004BB130
H672_TYPE_ID = 0x2714
CONTEXT_GLOBAL = 0x00503218
AUDIO_GLOBAL = 0x00503630
MANAGER_VTABLE = 0x004EDD34
MANAGER_ADD_VA = 0x0047DEE0
MANAGER_SCHEDULE_VA = 0x0047E280
AUDIO_SLOT_COUNT = 0x1EC
AUDIO_SLOT_VECTOR = 0x1F0

SCRATCH = 0x50000000
SCRATCH_SIZE = 0x100000
STACK_LIMIT = 0x02000000
STACK_BASE = 0x02010000
SP = 0x02008000
SENTINEL = 0x0200F000

MANAGER = 0x50010000
AUDIO_MGR = 0x50011000
VECTOR = 0x50011100
SLOT = 0x50012000
PRIMARY = 0x50013000
VT_PRIMARY = 0x50014100
VT_SUB = 0x50014200
STUB = 0x50015000
CLOCK_STUB = 0x50015200
HEAP = 0x50020000
FRAME = 0x50021000
CLOCK_WORD = 0x50022000


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class StaticProbe:
    def __init__(self, exe: Path):
        from pe_min import PE
        self.path = exe
        self.pe = PE(str(exe))
        self.data = self.pe.data
        self.md = None
        try:
            from capstone import Cs, CS_ARCH_X86, CS_MODE_32
            self.md = Cs(CS_ARCH_X86, CS_MODE_32)
            self.md.detail = False
        except Exception:
            self.md = None

    def read(self, va: int, size: int) -> bytes:
        off = self.pe.rva_to_off(va - self.pe.image_base)
        if off is None:
            raise ValueError(f"VA not mapped: 0x{va:08X}")
        return self.data[off:off + size]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def code_range(self) -> tuple[int, int]:
        for section in self.pe.sections:
            if section["name"] == ".text":
                return (
                    self.pe.image_base + section["vaddr"],
                    self.pe.image_base + section["vaddr"] + section["vsize"],
                )
        raise ValueError(".text not found")

    def disasm(self, va: int, count: int = 120) -> list[dict[str, Any]]:
        if self.md is None:
            return []
        code = self.read(va, 0x800)
        rows = []
        for insn in self.md.disasm(code, va):
            rows.append({
                "va": f"0x{insn.address:08X}",
                "bytes": insn.bytes.hex(),
                "mnemonic": insn.mnemonic,
                "operands": insn.op_str,
            })
            if len(rows) >= count or insn.mnemonic == "ret":
                break
        return rows

    def disasm_text(self, va: int, count: int = 120) -> str:
        rows = self.disasm(va, count)
        return "\n".join(
            f"{row['mnemonic']} {row['operands']}" for row in rows
        )

    def disasm_ranges(self, ranges: list[tuple[int, int]]) -> str:
        rows: list[str] = []
        for va, count in ranges:
            rows.append(self.disasm_text(va, count))
        return "\n".join(row for row in rows if row)

    def vtable(self, va: int, entries: int = 24) -> list[int]:
        return [self.u32(va + i * 4) for i in range(entries)]

    def is_text_pointer(self, value: int) -> bool:
        start, end = self.code_range()
        return start <= value < end

    def registration_vector(self) -> dict[str, Any]:
        if not DEFAULT_REGISTRATION.is_file():
            return {"available": False, "path": str(DEFAULT_REGISTRATION)}
        raw = DEFAULT_REGISTRATION.read_bytes()
        payload = json.loads(raw.decode("utf-8-sig"))
        vector = payload.get("vector") or []
        row = None
        if len(vector) > H672_INDEX:
            row = vector[H672_INDEX]
        return {
            "available": True,
            "path": str(DEFAULT_REGISTRATION),
            "sha256": sha256_bytes(raw),
            "registration_count": payload.get("registration_count"),
            "vector_count": len(vector),
            "row": row,
        }

    def run(self) -> dict[str, Any]:
        checks: dict[str, bool] = {}
        evidence: dict[str, Any] = {}

        vt = self.vtable(H672_VTABLE, 16)
        evidence["vtable_4f01d0"] = {
            f"+0x{i * 4:02X}": f"0x{value:08X}" for i, value in enumerate(vt)
        }
        checks["vtable_type_getter_is_4bb130"] = vt[1] == H672_TYPE_GETTER_VA
        checks["vtable_entry_0x38_is_not_callable_data"] = (
            vt[0x38 // 4] == 0x00FFFFFF
            and not self.is_text_pointer(vt[0x38 // 4])
        )
        checks["vtable_entry_0x2c_is_255_float"] = vt[0x2C // 4] == 0x437F0000

        getter_text = self.disasm_text(H672_TYPE_GETTER_VA, 8)
        evidence["type_getter"] = getter_text
        checks["type_getter_returns_2714"] = (
            "mov eax, 0x2714" in getter_text and "ret" in getter_text
        )

        ctor_text = self.disasm_text(H672_CTOR_VA, 40)
        evidence["constructor_4baf20"] = ctor_text
        checks["constructor_writes_vtable_4f01d0"] = (
            "mov dword ptr [eax], 0x4f01d0" in ctor_text
        )
        checks["constructor_sets_duration_field_2c"] = (
            "mov dword ptr [eax + 0x2c], ecx" in ctor_text
        )

        attach_text = self.disasm_ranges([
            (H672_ATTACH_VA, 35),
            (0x004BB061, 25),
            (0x004BB092, 12),
        ])
        evidence["attach_4bafe0"] = attach_text
        checks["attach_registers_through_manager_vtable_4"] = (
            "call dword ptr [edx + 4]" in attach_text
        )
        checks["attach_sets_slot_controller_144"] = (
            "dword ptr [esi + 0x144], edi" in attach_text
        )

        tick_text = self.disasm_ranges([
            (H672_TICK_VA, 45),
            (0x004BAFB8, 10),
        ])
        evidence["tick_4baf60"] = tick_text
        checks["tick_uses_start_38_duration_2c_initial_30"] = (
            "dword ptr [esi + 0x38]" in tick_text
            and "dword ptr [esi + 0x2c]" in tick_text
            and "dword ptr [esi + 0x30]" in tick_text
        )
        checks["tick_applies_volume_through_453440"] = "0x453440" in tick_text
        checks["tick_calls_close_4bb0d0_on_completion"] = "0x4bb0d0" in tick_text

        close_text = self.disasm_text(H672_CLOSE_VA, 80)
        evidence["close_4bb0d0"] = close_text
        checks["close_stops_4538e0_restores_453440_clears_4539a0"] = (
            "0x4538e0" in close_text
            and "0x453440" in close_text
            and "0x4539a0" in close_text
        )

        handler_text = self.disasm_text(H672_VA, 120)
        evidence["handler_431ca0"] = handler_text
        checks["handler_allocates_0x3c"] = "push 0x3c" in handler_text
        checks["handler_calls_ctor_and_attach"] = (
            "0x4baf20" in handler_text and "0x4bafe0" in handler_text
        )
        checks["handler_returns_attach_status"] = (
            "mov eax, edi" in handler_text
        )
        checks["handler_reads_context_and_audio_globals"] = (
            "dword ptr [0x503218]" in handler_text
            and "dword ptr [0x503630]" in handler_text
        )

        add_text = self.disasm_ranges([
            (MANAGER_ADD_VA, 8),
            (0x0047DF0D, 55),
        ])
        evidence["manager_add_47dee0"] = add_text
        checks["manager_add_sets_self_deadline_arguments"] = (
            "dword ptr [edi + 4], edi" in add_text
            and "dword ptr [edi + 8], eax" in add_text
            and "dword ptr [edi + 0xc], edx" in add_text
            and "dword ptr [edi + 0x10], eax" in add_text
        )

        sched_text = self.disasm_text(MANAGER_SCHEDULE_VA, 100)
        evidence["manager_schedule_47e280"] = sched_text
        checks["manager_schedule_calls_wrapper_vtable_8"] = (
            "call dword ptr [edx + 8]" in sched_text
        )
        checks["manager_schedule_uses_suspend_18_and_closing_14"] = (
            "dword ptr [esi + 0x18]" in sched_text
            and "byte ptr [esi + 0x14]" in sched_text
        )

        reg_push = self.disasm_text(H672_REGISTER_PUSH_VA, 6)
        evidence["registration_push_4175c1"] = reg_push
        checks["registration_push_targets_431ca0"] = "0x431ca0" in reg_push

        reg = self.registration_vector()
        evidence["registration_vector"] = reg
        checks["registration_vector_available"] = bool(reg.get("available"))
        if reg.get("available"):
            row = reg.get("row") or {}
            row_va = row.get("handler_va")
            checks["registration_index_672_handler_431ca0"] = (
                row_va == H672_VA
            )
            checks["registration_index_672_call_fileoffset"] = (
                row.get("call_fileoffset") == H672_REGISTER_FILE_OFFSET
            )

        # Legacy misbinding checks (read-only text, not a runtime claim).
        legacy_character = (
            TOOLS.parent / "原作忠实层" / "OT" / "ot_character_native.tjs"
        )
        legacy_presentation = (
            TOOLS.parent / "原作忠实层" / "OT" / "ot_resource_presentation.tjs"
        )
        if legacy_character.is_file():
            text = legacy_character.read_text(encoding="utf-8", errors="replace")
            evidence["legacy_character_sha256"] = sha256_file(legacy_character)
            checks["legacy_writes_4f01d0_as_character"] = (
                "OTK10Write32(obj, 0x4F01D0)" in text
                and "OTK10CharacterCreate(type, slot)" in text
            )
        else:
            checks["legacy_writes_4f01d0_as_character"] = False
        if legacy_presentation.is_file():
            text = legacy_presentation.read_text(
                encoding="utf-8", errors="replace"
            )
            evidence["legacy_presentation_sha256"] = sha256_file(
                legacy_presentation
            )
            checks["legacy_h672_calls_character_create"] = (
                "OTK10CharacterCreate(type, slot)" in text
                and "OTK10H672Real" in text
            )
            checks["legacy_h657_also_writes_4f01d0"] = (
                "OTK10Write32(obj, 0x4F01D0)" in text
            )
        else:
            checks["legacy_h672_calls_character_create"] = False
            checks["legacy_h657_also_writes_4f01d0"] = False

        return {
            "mode": "static",
            "exe": {
                "path": str(self.path),
                "sha256": sha256_file(self.path),
                "image_base": f"0x{self.pe.image_base:08X}",
            },
            "index": H672_INDEX,
            "handler_va": f"0x{H672_VA:08X}",
            "vtable": f"0x{H672_VTABLE:08X}",
            "type_id": f"0x{H672_TYPE_ID:08X}",
            "type_id_decimal": H672_TYPE_ID,
            "checks": checks,
            "passed": all(checks.values()),
            "evidence": evidence,
        }


class GuestProbe:
    def __init__(self, exe: Path, scenario: str = "success"):
        self.exe = exe
        self.scenario = scenario
        from pe_min import PE
        from lucifen_vm_micro import map_pe
        from lucifen_win32_guest import install_win32_x86_thread_abi
        from unicorn import (
            Uc, UC_ARCH_X86, UC_MODE_32, UC_PROT_ALL, UC_HOOK_CODE,
        )
        from unicorn.x86_const import (
            UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EIP,
            UC_X86_REG_ESP,
        )
        self.UC_HOOK_CODE = UC_HOOK_CODE
        self.reg = {
            "eax": UC_X86_REG_EAX,
            "ecx": UC_X86_REG_ECX,
            "eip": UC_X86_REG_EIP,
            "esp": UC_X86_REG_ESP,
        }
        self.pe = PE(str(exe))
        self.uc = map_pe(self.pe)
        self.uc.mem_map(SCRATCH, SCRATCH_SIZE, UC_PROT_ALL)
        self.abi = install_win32_x86_thread_abi(
            self.uc, stack_limit=STACK_LIMIT, stack_base=STACK_BASE
        )
        self.alloc_next = HEAP
        self.alloc_log: list[dict[str, Any]] = []
        self.free_log: list[dict[str, Any]] = []
        self.clock = 1000
        self.calls: list[int] = []
        self._write_stubs()
        self._build_fixtures()
        self._install_hooks()

    def _w(self, addr: int, data: Any) -> None:
        if isinstance(data, int):
            data = struct.pack("<I", data & 0xFFFFFFFF)
        self.uc.mem_write(addr, data)

    def _r(self, addr: int, size: int = 4) -> int:
        return int.from_bytes(self.uc.mem_read(addr, size), "little")

    def _write_stubs(self) -> None:
        stubs = {
            "ret0": b"\x31\xc0\xc3",
            "ret1": b"\xb8\x01\x00\x00\x00\xc3",
            "ret1_8": b"\xb8\x01\x00\x00\x00\xc2\x08\x00",
            "ret1_12": b"\xb8\x01\x00\x00\x00\xc2\x0c\x00",
            "ret1_16": b"\xb8\x01\x00\x00\x00\xc2\x10\x00",
            "ret0_16": b"\x31\xc0\xc2\x10\x00",
            "alive8": b"\xb0\x01\xc2\x08\x00",
            "dead8": b"\x30\xc0\xc2\x08\x00",
            "vol_4": b"\x8b\x44\x24\x04\xc2\x04\x00",
            "ret_void": b"\xc3",
        }
        self.stub: dict[str, int] = {}
        addr = STUB
        for name, code in stubs.items():
            self.stub[name] = addr
            self._w(addr, code)
            addr += 0x20
        self._w(CLOCK_STUB, b"\xa1" + struct.pack("<I", CLOCK_WORD) + b"\xc3")

    def _vtable(self, base: int, entries: dict[int, str],
                default: str = "ret0") -> None:
        for index in range(64):
            name = entries.get(index, default)
            self._w(base + index * 4, self.stub[name])

    def _build_fixtures(self) -> None:
        # Source-context manager 0x503218: vtable + separate sentinel.
        self._w(MANAGER, MANAGER_VTABLE)
        self._w(MANAGER + 0x04, 0)
        self._w(MANAGER + 0x08, MANAGER + 0x20)
        self._w(MANAGER + 0x0C, 0)
        self._w(MANAGER + 0x20, MANAGER + 0x20)
        self._w(MANAGER + 0x24, MANAGER + 0x20)

        # Source-audio manager 0x503630: one channel slot.
        self._w(AUDIO_MGR + AUDIO_SLOT_COUNT, 1)
        self._w(AUDIO_MGR + AUDIO_SLOT_VECTOR, VECTOR)
        self._w(AUDIO_MGR + 0x208, 0)
        self._w(VECTOR, SLOT)

        # 0x148-byte slot: [0]=primary, +0x134/+0x138 volume, +0x144 controller.
        for off in range(0, 0x148, 4):
            self._w(SLOT + off, 0)
        self._w(SLOT + 0x00, PRIMARY)
        self._w(SLOT + 0x04, VT_SUB + 0x00)
        self._w(SLOT + 0xE0, VT_SUB + 0x40)
        self._w(SLOT + 0x134, 100)
        self._w(SLOT + 0x138, 255)
        self._w(SLOT + 0x140, 0)
        self._w(SLOT + 0x141, 0)
        self._w(SLOT + 0x142, 1)
        self._w(SLOT + 0x144, 0)
        self._w(SLOT + 0x15C, 0xFFFFFFFF)

        # Primary source object. +0x38 is an alive predicate; +0x24 stop.
        self._w(PRIMARY, VT_PRIMARY)
        for off in range(4, 0x200, 4):
            self._w(PRIMARY + off, 0)
        alive_stub = "alive8" if self.scenario != "primary-dead" else "dead8"
        self._vtable(VT_PRIMARY, {
            0x24 // 4: "ret0",
            0x34 // 4: "ret1_12",
            0x38 // 4: alive_stub,
        })
        self._vtable(VT_SUB, {0x3C // 4: "vol_4"})
        self._vtable(VT_SUB + 0x40, {0x3C // 4: "vol_4"})

        # Globals and IAT clock. The IAT entries contain import-name RVAs in
        # the file image; replace them with a real guest stub.
        context = MANAGER
        audio = AUDIO_MGR
        if self.scenario == "context-null":
            context = 0
        if self.scenario == "audio-null":
            audio = 0
        self._w(CONTEXT_GLOBAL, context)
        self._w(AUDIO_GLOBAL, audio)
        self.uc.mem_write(0x503869, b"\x00")
        self._w(0x4ED234, CLOCK_STUB)
        self._w(0x4ED468, CLOCK_STUB)
        self._w(CLOCK_WORD, self.clock)
        self._w(FRAME, 1000)
        self._w(FRAME + 4, 0)

        if self.scenario == "add-fail":
            # Replace manager vtable +0x04 with a fixture that returns 1
            # (native Add failure). This is a branch fixture, not Add proof.
            add_vtable = VT_SUB + 0x80
            self._vtable(add_vtable, {0: "ret0"})
            self._w(add_vtable + 0x04, self.stub["ret1_16"])
            self._w(MANAGER, add_vtable)

    def _install_hooks(self) -> None:
        uc = self.uc
        eax = self.reg["eax"]
        eip = self.reg["eip"]
        esp = self.reg["esp"]

        def on_code(uc_, addr, _size, _ud):
            if addr == 0x4DB99D:
                size_arg = self._r(uc_.reg_read(esp) + 4)
                aligned = (size_arg + 15) & ~15
                block = self.alloc_next
                self.alloc_next += aligned
                self.alloc_log.append({
                    "size": size_arg, "addr": block, "eip": addr,
                })
                self._w(block, b"\x00" * aligned)
                uc_.reg_write(eax, block)
                ret = self._r(uc_.reg_read(esp))
                uc_.reg_write(esp, uc_.reg_read(esp) + 4)
                uc_.reg_write(eip, ret)
            elif addr == 0x433C40:
                ptr = self._r(uc_.reg_read(esp) + 4)
                self.free_log.append({"ptr": ptr, "eip": addr})
                ret = self._r(uc_.reg_read(esp))
                uc_.reg_write(esp, uc_.reg_read(esp) + 4)
                uc_.reg_write(eip, ret)
            self.calls.append(addr)

        uc.hook_add(self.UC_HOOK_CODE, on_code)

    def invoke_cdecl(self, addr: int, args: list[int]) -> int:
        self._w(SP, SENTINEL)
        payload = b"".join(struct.pack("<I", value) for value in args)
        self.uc.mem_write(SP + 4, payload)
        self.uc.reg_write(self.reg["esp"], SP)
        self.uc.emu_start(addr, SENTINEL, timeout=2000000, count=200000)
        if self.uc.reg_read(self.reg["eip"]) != SENTINEL:
            raise RuntimeError("guest did not return to sentinel")
        return self.uc.reg_read(self.reg["eax"]) & 0xFFFFFFFF

    def invoke_thiscall(self, addr: int, this: int, args: list[int]) -> int:
        self._w(SP, SENTINEL)
        payload = b"".join(struct.pack("<I", value) for value in args)
        self.uc.mem_write(SP + 4, payload)
        self.uc.reg_write(self.reg["ecx"], this)
        self.uc.reg_write(self.reg["esp"], SP)
        self.uc.emu_start(addr, SENTINEL, timeout=2000000, count=200000)
        if self.uc.reg_read(self.reg["eip"]) != SENTINEL:
            raise RuntimeError("guest did not return to sentinel")
        return self.uc.reg_read(self.reg["eax"]) & 0xFFFFFFFF

    def wrapper(self) -> int | None:
        for row in self.alloc_log:
            if row["size"] == 0x3C:
                return row["addr"]
        return None

    def fields(self, wrapper: int) -> dict[str, Any]:
        names = {
            0x00: "vtable",
            0x14: "closing",
            0x18: "suspend",
            0x1C: "suspend_time",
            0x20: "primary",
            0x24: "channel",
            0x28: "state",
            0x2C: "duration",
            0x30: "initial_volume",
            0x34: "audio_manager",
            0x38: "start",
        }
        return {
            name: self._r(wrapper + offset)
            for offset, name in names.items()
        }

    def run(self) -> dict[str, Any]:
        status = self.invoke_cdecl(H672_VA, [FRAME])
        wrapper = self.wrapper()
        result: dict[str, Any] = {
            "scenario": self.scenario,
            "status_u32": status,
            "status_signed": status - 0x100000000 if status >= 0x80000000 else status,
            "allocations": self.alloc_log,
            "frees": list(self.free_log),
            "manager_count": self._r(MANAGER + 0x0C),
            "slot_controller": self._r(SLOT + 0x144),
            "slot_active": self._r(SLOT + 0x140, 1),
            "slot_fade_state": self._r(SLOT + 0x141, 1),
            "wrapper": wrapper,
        }
        if wrapper is not None:
            result["fields_after_create"] = self.fields(wrapper)
            result["type_getter"] = self.invoke_thiscall(
                H672_TYPE_GETTER_VA, wrapper, []
            )

        if self.scenario == "success" and wrapper is not None:
            ticks = []
            for now in (1000, 1500, 2000):
                self.clock = now
                self._w(CLOCK_WORD, now)
                sched = self.invoke_thiscall(MANAGER_SCHEDULE_VA, MANAGER, [now])
                ticks.append({
                    "now": now,
                    "schedule_eax": sched,
                    "manager_count": self._r(MANAGER + 0x0C),
                    "volume_100": self._r(SLOT + 0x134),
                    "fade_state": self._r(SLOT + 0x141, 1),
                    "wrapper_state": self._r(wrapper + 0x28),
                    "wrapper_start": self._r(wrapper + 0x38),
                })
            result["ticks"] = ticks
            result["freed_wrapper"] = any(
                row["ptr"] == wrapper for row in self.free_log
            )
        return result


def model_volume(initial: int, duration: int, elapsed: int) -> int:
    if duration <= 0 or elapsed >= duration:
        return 0
    drop = (initial * elapsed) // duration
    return max(0, initial - drop)


def run_guest_cases(exe: Path) -> dict[str, Any]:
    cases = {}
    errors = {}
    for scenario in ("success", "context-null", "audio-null", "primary-dead",
                     "add-fail"):
        try:
            cases[scenario] = GuestProbe(exe, scenario).run()
        except Exception as exc:  # noqa: BLE001 - evidence must record failures
            errors[scenario] = f"{type(exc).__name__}: {exc}"

    rows = cases.get("success") or {}
    ticks = rows.get("ticks") or []
    tick_volumes = [row.get("volume_100") for row in ticks]

    checks = {
        "success_status_0": rows.get("status_signed") == 0,
        "success_manager_count_1": rows.get("manager_count") == 1,
        "success_slot_controller_bound": (
            rows.get("slot_controller") == rows.get("wrapper")
            and rows.get("wrapper") is not None
        ),
        "success_fade_state_3": rows.get("slot_fade_state") == 3,
        "success_type_id_2714": rows.get("type_getter") == H672_TYPE_ID,
        "success_vtable_4f01d0": (
            (rows.get("fields_after_create") or {}).get("vtable") == H672_VTABLE
        ),
        "success_duration_1000": (
            (rows.get("fields_after_create") or {}).get("duration") == 1000
        ),
        "success_initial_volume_100": (
            (rows.get("fields_after_create") or {}).get("initial_volume") == 100
        ),
        "tick_volumes_100_50_restore": tick_volumes == [100, 50, 100],
        "tick_final_manager_count_0": (
            len(ticks) == 3 and ticks[2].get("manager_count") == 0
        ),
        "tick_final_fade_state_0": (
            len(ticks) == 3 and ticks[2].get("fade_state") == 0
        ),
        "tick_freed_wrapper": rows.get("freed_wrapper") is True,
        "context_null_status_1": (
            (cases.get("context-null") or {}).get("status_signed") == 1
        ),
        "audio_null_status_1": (
            (cases.get("audio-null") or {}).get("status_signed") == 1
        ),
        "primary_dead_status_minus1": (
            (cases.get("primary-dead") or {}).get("status_signed") == -1
        ),
        "add_fail_status_3": (
            (cases.get("add-fail") or {}).get("status_signed") == 3
        ),
    }

    model = {
        "initial": 100,
        "duration": 1000,
        "elapsed": [0, 500, 1000, 1500],
        "volumes": [model_volume(100, 1000, elapsed)
                    for elapsed in (0, 500, 1000, 1500)],
        "guest_volumes": tick_volumes,
    }
    checks["model_matches_guest_100_50_restore"] = (
        model["volumes"][:2] == [100, 50] and tick_volumes == [100, 50, 100]
    )

    return {
        "mode": "guest",
        "exe": {
            "path": str(exe),
            "sha256": sha256_file(exe),
            "host_launched": False,
            "executed_only_as_unicorn_guest": True,
        },
        "fixtures": {
            "note": (
                "Guest allocator, IAT clock, source-context manager sentinel, "
                "one source-audio slot, and the primary alive predicate are "
                "controlled fixtures. The original H672/0x4F01D0 wrapper, "
                "0x4BAF20/0x4BAFE0, 0x4BAF60/0x4BB0D0, real manager Add "
                "0x47DEE0, and real scheduler 0x47E280 execute as original PE "
                "code. The add-fail case replaces manager vtable+0x04 with a "
                "branch fixture."
            ),
            "primary_alive_predicate": "fixture vtable+0x38 (ret 8)",
            "source_slot": "0x50012000, primary=0x50013000, volume=100/255",
            "context_manager": "0x50010000, vtable=0x4EDD34, sentinel=0x50010020",
            "audio_manager": "0x50011000, count=1, vector=0x50011100",
        },
        "cases": cases,
        "errors": errors,
        "model": model,
        "checks": checks,
        "passed": not errors and all(checks.values()),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("static", "guest", "all"),
                        default="all")
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    parser.add_argument("--runtime", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def configure_runtime(runtime: Path) -> None:
    runtime = runtime.resolve(strict=True)
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    if os.name == "nt":
        library = runtime / "unicorn" / "lib"
        if not library.is_dir():
            raise FileNotFoundError(f"Unicorn library directory missing: {library}")
        os.environ["LIBUNICORN_PATH"] = str(library)
        if hasattr(os, "add_dll_directory"):
            os.add_dll_directory(str(library))


def main() -> int:
    args = parse_args()
    exe = args.exe.resolve(strict=True)
    source_before = sha256_file(exe)
    if source_before != EXPECTED_EXE_SHA256:
        raise ValueError(
            "ORE_TUBA.EXE SHA-256 mismatch: " + source_before
        )

    configure_runtime(args.runtime)

    result: dict[str, Any] = {
        "schema": "apeiria.ot186.source-character-probe/1",
        "thread": "Apeiria thread 186",
        "issue": "ISSUE-20261011-02",
        "branch": "issue/ISSUE-20261011-02-original-fidelity",
        "source": {
            "original_exe": str(exe),
            "sha256_before": source_before,
            "host_launched": False,
            "executed_only_as_unicorn_guest": True,
        },
        "identity": {
            "index": H672_INDEX,
            "handler_va": f"0x{H672_VA:08X}",
            "vtable": f"0x{H672_VTABLE:08X}",
            "type_id": f"0x{H672_TYPE_ID:08X}",
            "type_id_decimal": H672_TYPE_ID,
            "source_class": "ot.source.audio.fade-out-controller",
            "is_character": False,
            "manager_global": f"0x{CONTEXT_GLOBAL:08X}",
            "audio_manager_global": f"0x{AUDIO_GLOBAL:08X}",
        },
    }

    if args.mode in ("static", "all"):
        result["static"] = StaticProbe(exe).run()
    if args.mode in ("guest", "all"):
        result["guest"] = run_guest_cases(exe)

    source_after = sha256_file(exe)
    result["source"]["sha256_after"] = source_after
    result["source"]["unchanged"] = source_before == source_after

    static_passed = (
        result.get("static", {}).get("passed", True)
        if args.mode in ("static", "all") else True
    )
    guest_passed = (
        result.get("guest", {}).get("passed", True)
        if args.mode in ("guest", "all") else True
    )
    result["checks"] = {
        "original_source_unchanged": source_before == source_after,
        "static_contract_passed": static_passed,
        "guest_contract_passed": guest_passed,
    }
    result["passed"] = all(result["checks"].values())
    result["status"] = "passed" if result["passed"] else "failed"
    result["remaining_gaps"] = [
        "The real primary source object's vtable+0x38 predicate is not "
        "executed by the guest; a controlled ret-8 fixture provides the "
        "alive/dead branch.",
        "The production host channel bindings and the 0..255 secondary "
        "volume mapping are not live-AV verified.",
        "The candidate TJS module is not executed in TVP; it is statically "
        "checked and algorithmically compared with the guest volume ramp.",
    ]

    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output.exists():
        raise FileExistsError(
            f"refusing to overwrite historical evidence: {args.output}"
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "passed": result["passed"],
        "status": result["status"],
        "checks": result["checks"],
        "static": result.get("static", {}).get("checks"),
        "guest": result.get("guest", {}).get("checks"),
    }, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
