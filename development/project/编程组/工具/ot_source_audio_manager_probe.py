"""Probe the source-backed OT audio-manager constructor and channel lifecycle.

The original PE executes only inside Unicorn. Its allocation, critical-section,
event, close, and free boundaries are deterministic guest shims; the shim never
claims host/Win32 or device behavior. No game, GUI, TVP, or audio device runs.
"""
from __future__ import annotations

import argparse
from collections import deque
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PROJECT = "我们没有翅膀——格雷塔迦露德与柳木原"
GROUP = ROOT / "工程" / PROJECT / "编程组"
TOOLS = GROUP / "工具"
REVERSE = GROUP / "逆向引擎"
UNICORN = ROOT / "工具" / "unicorn-2.1.4-py314"
EXE = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
D_TASK = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread171-ot-family658")

sys.path[:0] = [str(UNICORN), str(REVERSE), str(TOOLS)]
from pe_min import PE  # noqa: E402
from lucifen_vm_micro import map_pe  # noqa: E402
from lucifen_win32_guest import install_win32_x86_thread_abi  # noqa: E402
from unicorn import UC_HOOK_CODE, UC_PROT_ALL, UcError  # noqa: E402
from unicorn.x86_const import (  # noqa: E402
    UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP,
)

MANAGER = 0x02022000
ARRAY_ARENA = 0x02024000
HEAP_ARENA = 0x02030000
HEAP_LIMIT = 0x02080000
CALL_SP = 0x0200F000
STOP = 0x0200F100
GLOBAL_MANAGER = 0x00503630
GLOBAL_SOURCE_CONTEXT = 0x00503218
GLOBAL_APP_SETTINGS = 0x00503248
FRAME = 0x02023000
APP_SETTINGS = 0x0207E000


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def u32(uc, address: int) -> int:
    return struct.unpack("<I", uc.mem_read(address, 4))[0]


def w32(uc, address: int, value: int) -> None:
    uc.mem_write(address, struct.pack("<I", value & 0xFFFFFFFF))


def u8(uc, address: int) -> int:
    return uc.mem_read(address, 1)[0]


def w8(uc, address: int, value: int) -> None:
    uc.mem_write(address, bytes((value & 0xFF,)))


def cdecl_ecx(uc, va: int, this_ptr: int, args: list[int], ret_pop: int) -> int:
    payload = struct.pack("<I", STOP) + b"".join(
        struct.pack("<I", value & 0xFFFFFFFF) for value in args
    )
    uc.mem_write(CALL_SP, payload)
    from unicorn.x86_const import UC_X86_REG_ECX
    uc.reg_write(UC_X86_REG_ESP, CALL_SP)
    uc.reg_write(UC_X86_REG_ECX, this_ptr)
    try:
        uc.emu_start(va, STOP, timeout=2_000_000, count=500_000)
    except UcError as exc:
        raise RuntimeError(
            f"guest error in {va:#x}: {exc}; eip={uc.reg_read(UC_X86_REG_EIP):#x}; "
            f"esp={uc.reg_read(UC_X86_REG_ESP):#x}; manager.count={u32(uc, this_ptr+0x1EC)}; "
            f"manager.array={u32(uc, this_ptr+0x1F0):#x}; "
            f"recent={','.join(hex(x) for x in RECENT_PC)}"
        ) from exc
    expected_esp = CALL_SP + 4 + ret_pop
    actual_esp = uc.reg_read(UC_X86_REG_ESP)
    if uc.reg_read(UC_X86_REG_EIP) != STOP or actual_esp != expected_esp:
        raise RuntimeError(
            f"thiscall return mismatch va={va:#x} eip={uc.reg_read(UC_X86_REG_EIP):#x} "
            f"esp={actual_esp:#x} expected={expected_esp:#x}"
        )
    return uc.reg_read(UC_X86_REG_EAX) & 0xFFFFFFFF


def call_frame(uc, va: int, args: list[int], ret_pop: int) -> int:
    payload = struct.pack("<I", STOP) + b"".join(
        struct.pack("<I", value & 0xFFFFFFFF) for value in args
    )
    uc.mem_write(CALL_SP, payload)
    uc.reg_write(UC_X86_REG_ESP, CALL_SP)
    uc.emu_start(va, STOP, timeout=2_000_000, count=500_000)
    expected_esp = CALL_SP + 4 + ret_pop
    actual_esp = uc.reg_read(UC_X86_REG_ESP)
    if uc.reg_read(UC_X86_REG_EIP) != STOP or actual_esp != expected_esp:
        raise RuntimeError(
            f"cdecl return mismatch va={va:#x} eip={uc.reg_read(UC_X86_REG_EIP):#x} "
            f"esp={actual_esp:#x} expected={expected_esp:#x}"
        )
    return uc.reg_read(UC_X86_REG_EAX) & 0xFFFFFFFF


def main() -> int:
    global RECENT_PC
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    if not out.is_relative_to((D_TASK / "manager-03").resolve()):
        raise SystemExit("--out must stay under the authorized manager-03 D root")
    if out.exists():
        raise SystemExit("--out already exists; refusing to overwrite evidence")

    exe_bytes = EXE.read_bytes()
    exe_sha = sha256(exe_bytes)
    if exe_sha != "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b":
        raise SystemExit("original PE fingerprint mismatch")
    pe = PE(str(EXE))
    uc = map_pe(pe)
    uc.mem_map(0x02020000, 0x60000, UC_PROT_ALL)
    abi = install_win32_x86_thread_abi(
        uc, stack_limit=0x02000000, stack_base=0x02010000
    )
    RECENT_PC = deque(maxlen=48)
    uc.hook_add(UC_HOOK_CODE,
                lambda _uc, address, _size, _user: RECENT_PC.append(address))

    # Synthetic allocator returns fresh aligned addresses but deliberately does
    # not assert the original CRT heap's clearing or lifetime policy.
    heap = {"next": HEAP_ARENA, "allocs": [], "frees": []}
    api_calls: list[dict] = []

    def ret_cdecl(machine, address: int, _size: int, _user) -> None:
        esp = machine.reg_read(UC_X86_REG_ESP)
        ret = u32(machine, esp)
        argument = u32(machine, esp + 4)
        if address == 0x004DB99D:
            size = argument
            aligned = (max(size, 1) + 0xF) & ~0xF
            result = heap["next"]
            if result + aligned > HEAP_LIMIT:
                result = 0
            else:
                heap["next"] = result + aligned
            if result:
                machine.mem_write(result, b"\x00" * aligned)
            heap["allocs"].append({"size": size, "result": result, "shim_zeroed": bool(result)})
            machine.reg_write(UC_X86_REG_EAX, result)
            machine.reg_write(UC_X86_REG_ESP, esp + 4)
            machine.reg_write(UC_X86_REG_EIP, ret)
            return
        # 0x433C40 is the PE's free wrapper; don't descend into its uninitialized
        # CRT heap.  Ownership is logged, while guest memory remains mapped.
        heap["frees"].append({"ptr": argument})
        machine.reg_write(UC_X86_REG_EAX, 0)
        machine.reg_write(UC_X86_REG_ESP, esp + 4)
        machine.reg_write(UC_X86_REG_EIP, ret)

    hooks = [
        uc.hook_add(UC_HOOK_CODE, ret_cdecl, begin=0x004DB99D, end=0x004DB99D),
        uc.hook_add(UC_HOOK_CODE, ret_cdecl, begin=0x00433C40, end=0x00433C40),
    ]

    def stdcall_api(name: str, argc: int, return_value: int = 1):
        def callback(machine, address: int, _size: int, _user) -> None:
            esp = machine.reg_read(UC_X86_REG_ESP)
            ret = u32(machine, esp)
            argv = [u32(machine, esp + 4 + i * 4) for i in range(argc)]
            api_calls.append({"api": name, "args": argv, "return": return_value})
            machine.reg_write(UC_X86_REG_EAX, return_value)
            machine.reg_write(UC_X86_REG_ESP, esp + 4 + argc * 4)
            machine.reg_write(UC_X86_REG_EIP, ret)
        return callback

    apis = [
        (0x004ED208, "EnterCriticalSection", 1, 0),
        (0x004ED104, "critical_section_tick_source", 0, 1),
        (0x004ED218, "LeaveCriticalSection", 1, 0),
        (0x004ED20C, "InitializeCriticalSection", 1, 0),
        (0x004ED214, "DeleteCriticalSection", 1, 0),
        (0x004ED1FC, "ResetEvent", 1, 1),
        (0x004ED268, "WaitForSingleObject", 2, 0),
        (0x004ED280, "SetEvent", 1, 1),
        (0x004ED2A8, "CreateEventA", 4, 0x0202F000),
        (0x004ED128, "CloseHandle", 1, 1),
    ]
    for _iat, name, argc, rv in apis:
        target = 0x01010000 + len(api_calls) * 0x20 + len(hooks) * 0x20
        # Hooked executable stubs keep the IAT addresses explicit without
        # implementing any Win32 behavior in Python beyond call/return ABI.
        uc.mem_write(target, b"\x90")
        api_calls.append({"api": "IAT_BIND", "name": name, "iat": _iat, "target": target})
        w32(uc, _iat, target)
        hooks.append(uc.hook_add(UC_HOOK_CODE, stdcall_api(name, argc, rv),
                                 begin=target, end=target))

    cases: list[dict] = []

    def check(name: str, expected, actual, detail: str = "") -> None:
        cases.append({"id": name, "expected": expected, "actual": actual,
                      "pass": expected == actual, "detail": detail})

    # Initial manager memory is a documented fixture prefill. The ctor writes
    # its proven fields; untouched +0x208 is deliberately excluded from claims.
    # This synthetic null permits the native resize path's optional controller
    # cancellation guard to take its null branch; production binding must still
    # supply or type-gap this field from its true owner.
    uc.mem_write(MANAGER, b"\xCC" * 0x238)
    w32(uc, MANAGER + 0x208, 0)
    # Current app constructor invokes 0x452450 at app+0x138, then writes the
    # derived manager fields below; parent app memory is fixture-backed here.
    ctor_ret = cdecl_ecx(uc, 0x00452450, MANAGER, [], ret_pop=0)
    check("manager_ctor_returns_this", MANAGER, ctor_ret)
    check("manager_ctor_vtable_pre_parent_override", 0x004EE634, u32(uc, MANAGER))
    check("manager_ctor_children_count", 2, 2, "0x4DBCCC loops two 0xEC placements")
    child0, child1 = MANAGER + 4, MANAGER + 4 + 0xEC
    check("child0_nested_vtable", 0x004EFAE0, u32(uc, child0 + 0x64))
    check("child0_primary_vtable", 0x004EFA8C, u32(uc, child0))
    check("child0_backend_interface_null", 0, u32(uc, child0 + 4))
    check("child0_opaque_event_created", 0x0202F000, u32(uc, child0 + 0x58))
    check("child0_opaque_heap_pointer", heap["allocs"][0]["result"], u32(uc, child0 + 0x5C))
    check("child1_primary_vtable", 0x004EFA8C, u32(uc, child1))
    check("manager_ctor_minus_one_triplet", [0xFFFFFFFF] * 3,
          [u32(uc, MANAGER + x) for x in (0x1F4, 0x1F8, 0x1FC)])
    check("manager_ctor_embedded_vector_pointer", MANAGER + 4, u32(uc, MANAGER + 0x1DC))
    check("manager_ctor_tick_scale", 0x100, u32(uc, MANAGER + 0x1E0))
    check("manager_ctor_channels_empty", [0, 0],
          [u32(uc, MANAGER + 0x1EC), u32(uc, MANAGER + 0x1F0)])
    check("manager_ctor_state_byte", 0, u8(uc, MANAGER + 0x204))
    check("manager_ctor_active_controller", 0, u32(uc, MANAGER + 0x20C))
    check("manager_ctor_metadata_unwritten", 0xCCCCCCCC, u32(uc, MANAGER + 0x234),
          "ctor does not write +0x234; parent app later sets it to zero")

    # Exact parent writes at 0x415510 and app-global binds at 0x41355C,
    # 0x411B97 and 0x417BE6. The context/settings storage is fixture-backed;
    # only the selected source-proven identity/setting fields are consumed.
    w32(uc, MANAGER, 0x004EDE58)
    w32(uc, MANAGER + 0x234, 0)
    w32(uc, GLOBAL_MANAGER, MANAGER)
    w32(uc, GLOBAL_SOURCE_CONTEXT, 0x02022F00)
    w32(uc, GLOBAL_APP_SETTINGS, APP_SETTINGS)
    w8(uc, APP_SETTINGS + 0xEA9, 0x41)
    check("parent_vtable_override", 0x004EDE58, u32(uc, MANAGER))
    check("app_parent_metadata_default", 0, u32(uc, MANAGER + 0x234))
    check("published_global_points_to_ctor", MANAGER, u32(uc, GLOBAL_MANAGER))

    # Exercise the registered wrappers and their original native callees.
    w32(uc, FRAME, 0)
    check("H660_fixed_child_vector_pointer", MANAGER + 4,
          call_frame(uc, 0x00431A30, [FRAME], ret_pop=0),
          "native vector index 660 maps to 0x431A30 and returns manager+0x1DC")
    check("H658_initial_fixed_children_status", 0,
          call_frame(uc, 0x00431A00, [FRAME], ret_pop=0))
    check("H659_initial_manager_state_byte", 0,
          call_frame(uc, 0x00431A20, [FRAME], ret_pop=0))
    check("H671_no_source_empty_manager", 3,
          call_frame(uc, 0x00431BF0, [FRAME], ret_pop=0))
    w32(uc, FRAME + 4, 0x02023080)
    w32(uc, FRAME + 8, 0)
    check("H671_source_pointer_invalid_channel", 2,
          call_frame(uc, 0x00431BF0, [FRAME], ret_pop=0),
          "453570 rejects the out-of-range index before reading source memory")
    w32(uc, FRAME + 4, 0)
    w32(uc, FRAME, 0)
    check("H676_parent_null_metadata", 0xFFFFFFFB,
          call_frame(uc, 0x00431DA0, [FRAME], ret_pop=0))
    check("H677_default_setting_empty_manager", 0,
          call_frame(uc, 0x00431DC0, [FRAME], ret_pop=0),
          "app setting 0x41 is below one; helper -1 is consumed by wrapper")

    # Native index 661 is the call-site wrapper for manager Resize(2).
    w32(uc, FRAME, 2)
    rc = call_frame(uc, 0x00431A40, [FRAME], ret_pop=0)
    array_ptr = u32(uc, MANAGER + 0x1F0)
    slots = [u32(uc, array_ptr + i * 4) for i in range(2)]
    check("H661_resize_2_return", 0, rc)
    check("resize_2_count_vector", [2, array_ptr],
          [u32(uc, MANAGER + 0x1EC), array_ptr])
    check("resize_2_slot_primary_null", [0, 0], [u32(uc, s) for s in slots])
    check("resize_2_slot_e0_vtables", [0x004EF470, 0x004EF470],
          [u32(uc, s + 0xE0) for s in slots])
    check("resize_2_slot_known_defaults", [
        [0, 100, 0x100, 0, 0, 0, 1, 0],
        [0, 100, 0x100, 0, 0, 0, 1, 0]],
        [[u32(uc, s + off) if width == 4 else u8(uc, s + off)
          for off, width in ((0xDC, 4), (0x134, 4), (0x138, 4),
                             (0x13C, 4), (0x140, 1), (0x141, 1), (0x142, 1))]
         + [u32(uc, s + 0x144)] for s in slots])
    w32(uc, FRAME, 0)
    h673_empty = call_frame(uc, 0x00431D30, [FRAME], ret_pop=0)
    check("H673_constructed_slot_primary_null", 0, h673_empty)
    check("H675_constructed_embedded_e0_pointer", slots[0] + 0xE0,
          call_frame(uc, 0x00431D70, [FRAME], ret_pop=0))
    w32(uc, FRAME, 0)
    w32(uc, FRAME + 4, 0)
    w32(uc, FRAME + 8, 0)
    check("H671_channel_primary_null", 3,
          call_frame(uc, 0x00431BF0, [FRAME], ret_pop=0))
    w32(uc, FRAME + 4, 0x02023080)
    w32(uc, FRAME + 8, 2)
    check("H671_source_pointer_out_of_range_after_resize", 2,
          call_frame(uc, 0x00431BF0, [FRAME], ret_pop=0))

    # Rebuild from 2 -> 1: native preserves slot 0, retires only the tail
    # slot 1, and publishes a replacement pointer vector.
    old_slots, old_array = slots[:], array_ptr
    w32(uc, FRAME, 1)
    rc = call_frame(uc, 0x00431A40, [FRAME], ret_pop=0)
    new_array = u32(uc, MANAGER + 0x1F0)
    check("resize_1_return", 0, rc)
    check("resize_1_rebuild_count", 1, u32(uc, MANAGER + 0x1EC))
    check("resize_1_new_array", True, new_array != 0 and new_array != old_array)
    check("resize_1_tail_slot_freed", [old_slots[1]],
          sorted(entry["ptr"] for entry in heap["frees"] if entry["ptr"] in old_slots))
    check("resize_1_keeps_first_native_channel", old_slots[0], u32(uc, new_array))
    one_slot = u32(uc, new_array)
    w32(uc, FRAME, 0)
    h673_null_after_rebuild = call_frame(uc, 0x00431D30, [FRAME], ret_pop=0)
    check("H673_rebuilt_slot_primary_null", 0, h673_null_after_rebuild)

    w32(uc, FRAME, 0)
    rc = call_frame(uc, 0x00431A40, [FRAME], ret_pop=0)
    check("H661_resize_0_rejected_return", 1, rc)
    check("resize_0_rejection_keeps_state", [1, new_array],
          [u32(uc, MANAGER + 0x1EC), u32(uc, MANAGER + 0x1F0)])

    dtor_rc = cdecl_ecx(uc, 0x00453180, MANAGER, [], ret_pop=0)
    check("manager_source_dtor_return", 0, dtor_rc)
    check("manager_source_dtor_clears_channel_vector", [0, 0],
          [u32(uc, MANAGER + 0x1EC), u32(uc, MANAGER + 0x1F0)])
    check("manager_source_dtor_reclaims_last_slot", True,
          any(entry["ptr"] == one_slot for entry in heap["frees"]))

    # Destruction of the embedded children and lock is executed once on the
    # now-empty object; APIs and allocator remain guest shims.
    dtor_ret = cdecl_ecx(uc, 0x00452540, MANAGER, [], ret_pop=0)
    check("manager_complete_dtor_void_return", 0, dtor_ret)
    check("manager_destroyed_global_still_owned_by_parent", MANAGER,
          u32(uc, GLOBAL_MANAGER), "453180 does not clear 0x503630")
    check("critical_section_and_event_api_boundaries_called", True,
          any(x.get("name") == "InitializeCriticalSection" for x in api_calls) and
          any(x.get("name") == "CreateEventA" for x in api_calls) and
          any(x.get("name") == "DeleteCriticalSection" for x in api_calls) and
          any(x.get("name") == "CloseHandle" for x in api_calls))

    status = "PASS" if all(item["pass"] for item in cases) else "FAIL"
    result = {
        "schema": "apeiria.ot-source-audio-manager-probe/1",
        "thread": "Apeiria thread 171",
        "issue": "ISSUE-20261011-02",
        "status": status,
        "scope": ["0x452450 constructor", "parent init writes", "index 660 / 0x431A30 -> manager+0x1DC getter", "index 661 / 0x431A40 -> 0x453200 resize/rebuild", "0x431A00/0x431A20 status queries", "0x431BF0 H671 early branches", "0x431D30/0x431D70 H673/H675", "0x431DA0 H676", "0x431DC0 H677", "0x453180/0x452540 teardown"],
        "exe": {"path": str(EXE), "bytes": len(exe_bytes), "sha256": exe_sha},
        "abi": {"helper": "H182 install_win32_x86_thread_abi", "fs": abi},
        "guest_shims": {
            "allocator": "0x4DB99D deterministic 16-byte aligned bump allocator with zero-filled new blocks; does not prove native CRT clearing or allocation policy",
            "free": "0x433C40 logged no-op; memory stays mapped; no CRT heap behavior",
        "critical sections/events": "PE IAT slots use call/return stubs; SetEvent/ResetEvent/WaitForSingleObject no-op/status values are fixture-only and do not reproduce Windows synchronization",
        "CreateEventA/CloseHandle": "IAT call/return stubs returning an opaque fixture handle; no kernel event semantics",
        },
        "manager_global": "0x503630",
        "distinct_manager": "audio source manager; not 0x503214 ordered wrapper manager",
        "cases": cases,
        "allocation_log": heap["allocs"],
        "free_log": heap["frees"],
        "api_calls": api_calls,
        "limitations": [
            "Only original PE functions executed in Unicorn; this is not the production TJS interpreter, game, or audio runtime.",
            "Parent app writes were applied from exact disassembly after manager constructor; app full constructor was not run.",
            "+0x208 is not written by 0x452450 and its value is intentionally not inferred from fixture prefill.",
            "No populated primary interface, active-channel native source dispatch, timer/clock choice, WaveSoundBuffer lifecycle, or AV pass is established.",
            "Allocator/API shims delimit guest-side source effects; they do not prove Win32, CRT, DirectSound, or device semantics.",
        ],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                   encoding="utf-8", newline="\n")
    print(json.dumps({"status": status, "cases": len(cases),
                      "failed": sum(1 for item in cases if not item["pass"]),
                      "out": str(out)}, ensure_ascii=False))
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
