"""Probe original ORE_TUBA.EXE audio-manager entry and helper contracts.

The original PE is mapped read-only into a Unicorn x86 guest.  Synthetic
manager/channel objects and tiny guest stubs exercise selected dispatcher,
control, status, constructor, metadata-null and scheduler early-return
contracts.  The H671 entry also uses the shared minimal Win32 x86 thread ABI
adapter for its original FS/SEH prologue.  No game, GUI, TVP, ffmpeg or Windows
host loader is used; the EXE file is never modified.
"""
from __future__ import annotations

import argparse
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
from lucifen_cdecl_probe import invoke_cdecl  # noqa: E402
from lucifen_win32_guest import install_win32_x86_thread_abi  # noqa: E402

MANAGER = 0x02000000
CHANNEL_ARRAY = 0x02001000
CHANNEL0 = 0x02001100
CHANNEL1 = 0x02001300
OBJECT_A = 0x02001500
OBJECT_B = 0x02001540
OBJECT_C = 0x02001580
VTABLE_A = 0x02001600
VTABLE_B = 0x02001680
VTABLE_C = 0x020016C0
STATUS0 = 0x02001A00
STATUS1 = 0x02001A10
RECORD = 0x02001A20
FRAME = 0x02001B00
RECORD_SLOT = 0x02001C00
H671_OBJECT = 0x02001D00
H677_OBJECT = 0x02001E00
H677_SOURCE = 0x02001F00
GLOBAL_MANAGER = 0x00503630

H658 = 0x00431A00
H659 = 0x00431A20
H663 = 0x00431A80
H671 = 0x00431BF0
H671_CTOR = 0x004BAD10
H671_HELPER = 0x004BADC0
H673 = 0x00431D30
H675 = 0x00431D70
H676 = 0x00431DA0
H677_INIT = 0x004BA9D0
ALLOCATOR_FN = 0x004DB99D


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


def set_vtable_slot(uc, vtable: int, slot: int, handler: int) -> None:
    w32(uc, vtable + slot, handler)


def call(uc, va: int, args: list[int]) -> int:
    for index, value in enumerate(args):
        w32(uc, FRAME + index * 4, value)
    return invoke_cdecl(uc, va, [FRAME], count=200000, timeout=1000000) & 0xFFFFFFFF


def call_with_ecx(uc, va: int, this_ptr: int, args: list[int], ret_pop: int) -> int:
    """Invoke an original helper with an explicit ECX and callee pop count."""
    from unicorn.x86_const import (
        UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EIP, UC_X86_REG_ESP,
    )

    esp = 0x02008000
    sentinel = 0x0200F000
    payload = struct.pack("<I", sentinel) + b"".join(
        struct.pack("<I", value & 0xFFFFFFFF) for value in args
    )
    uc.mem_write(esp, payload)
    uc.reg_write(UC_X86_REG_ESP, esp)
    uc.reg_write(UC_X86_REG_ECX, this_ptr)
    uc.emu_start(va, sentinel, timeout=1000000, count=200000)
    expected_esp = esp + 4 + ret_pop
    if uc.reg_read(UC_X86_REG_EIP) != sentinel or uc.reg_read(UC_X86_REG_ESP) != expected_esp:
        raise RuntimeError("helper return check failed")
    return uc.reg_read(UC_X86_REG_EAX) & 0xFFFFFFFF


def setup(uc) -> None:
    # Guest code stubs.  All are tiny synthetic functions in mapped scratch
    # space, not copies of original code.
    uc.mem_write(STATUS0, b"\xB0\x00\xC2\x08\x00")  # mov al,0; ret 8
    uc.mem_write(STATUS1, b"\xB0\x01\xC2\x08\x00")  # mov al,1; ret 8
    uc.mem_write(
        RECORD,
        b"\x8B\x44\x24\x04"              # mov eax,[esp+4]
        b"\xA3" + struct.pack("<I", RECORD_SLOT) +  # mov [RECORD_SLOT],eax
        b"\x33\xC0"                      # xor eax,eax
        b"\xC2\x04\x00",                 # ret 4
    )

    for base, vtable in ((OBJECT_A, VTABLE_A), (OBJECT_B, VTABLE_B), (OBJECT_C, VTABLE_C)):
        w32(uc, base, vtable)
        set_vtable_slot(uc, vtable, 0x14, STATUS0)
        set_vtable_slot(uc, vtable, 0x18, STATUS0)
        set_vtable_slot(uc, vtable, 0x24, STATUS0)
        set_vtable_slot(uc, vtable, 0x38, STATUS0)
        set_vtable_slot(uc, vtable, 0x40, RECORD)
    # 0x453150 calls the two manager sub-objects through a function pointer at
    # +0x38, not through a C++ vtable.  OBJECT_A/OBJECT_B model those structs.
    w32(uc, OBJECT_A + 0x38, STATUS0)
    w32(uc, OBJECT_B + 0x38, STATUS0)

    w32(uc, CHANNEL_ARRAY, CHANNEL0)
    w32(uc, CHANNEL_ARRAY + 4, CHANNEL1)
    for channel, obj in ((CHANNEL0, OBJECT_A), (CHANNEL1, OBJECT_B)):
        w32(uc, channel, obj)
        w32(uc, channel + 0x134, 100)
        w32(uc, channel + 0x138, 256)
        w32(uc, channel + 0x13C, 0)
        w8(uc, channel + 0x140, 0)
        w8(uc, channel + 0x141, 0)
        w8(uc, channel + 0x142, 1)
        w32(uc, channel + 0x144, 0)

    w32(uc, GLOBAL_MANAGER, MANAGER)
    w32(uc, MANAGER + 0x04, OBJECT_B)
    w32(uc, MANAGER + 0x1DC, CHANNEL0)
    w32(uc, MANAGER + 0x1EC, 2)
    w32(uc, MANAGER + 0x1F0, CHANNEL_ARRAY)
    w8(uc, MANAGER + 0x204, 0)
    w32(uc, MANAGER + 0xF0, OBJECT_A)


def case(cases: list[dict], name: str, expected, actual, detail: str = "") -> None:
    cases.append({
        "id": name,
        "expected": expected,
        "actual": actual,
        "pass": expected == actual,
        "detail": detail,
    })


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--remaining-only", action="store_true",
                        help="probe only 671/673/676/677; reuse the earlier 16/16 evidence")
    args = parser.parse_args()
    out = args.out.resolve()
    if not out.is_relative_to(D_TASK.resolve()):
        raise SystemExit("--out must stay in the authorized thread-171 D root")
    if out.exists():
        raise SystemExit("--out already exists; refusing to overwrite evidence")

    exe_bytes = EXE.read_bytes()
    uc = map_pe(PE(str(EXE)))
    setup(uc)
    cases: list[dict] = []

    if not args.remaining_only:
        # H658: sum of two sub-object status bytes.  The native wrapper returns AL,
        # so two active objects produce 2 (callers only test nonzero).
        w32(uc, OBJECT_A + 0x38, STATUS0)
        w32(uc, OBJECT_B + 0x38, STATUS0)
        case(cases, "H658_both_idle", 0, call(uc, H658, [0]))
        w32(uc, OBJECT_A + 0x38, STATUS1)
        case(cases, "H658_bgm_only", 1, call(uc, H658, [0]))
        w32(uc, OBJECT_B + 0x38, STATUS1)
        case(cases, "H658_both_active", 2, call(uc, H658, [0]))
    
        # H659: manager+0x204 byte is returned unchanged.
        for state in (0, 1, 2, 3):
            w8(uc, MANAGER + 0x204, state)
            case(cases, "H659_state_%d" % state, state, call(uc, H659, [0]))
        w8(uc, MANAGER + 0x204, 0)
    
        # H663: valid channel stores the raw value at +0x13C and forwards it to
        # vtable+0x40; invalid channel returns 1 and does not write.
        w32(uc, CHANNEL0 + 0x13C, 0)
        w32(uc, RECORD_SLOT, 0)
        actual = call(uc, H663, [0, 1234])
        case(cases, "H663_valid_return", 0, actual)
        case(cases, "H663_valid_field", 1234, u32(uc, CHANNEL0 + 0x13C))
        case(cases, "H663_valid_forward", 1234, u32(uc, RECORD_SLOT))
        before = u32(uc, CHANNEL0 + 0x13C)
        actual = call(uc, H663, [2, 999])
        case(cases, "H663_invalid_return", 1, actual)
        case(cases, "H663_invalid_unchanged", before, u32(uc, CHANNEL0 + 0x13C))
    
        # H675 returns the channel slot's first pointer.  When that field is null,
        # the original returns the embedded object address at slot+0xE0.
        case(cases, "H675_channel0_object", OBJECT_A, call(uc, H675, [0]))
        case(cases, "H675_channel1_object", OBJECT_B, call(uc, H675, [1]))
        w32(uc, CHANNEL1, 0)
        case(cases, "H675_channel1_embedded_e0", CHANNEL1 + 0xE0, call(uc, H675, [1]))
        case(cases, "H675_invalid", 0, call(uc, H675, [2]))
    
    # H673 is the per-channel query through primary->vtable+0x38(0,0). The
    # old presentation stub labels this as BUTTON and always returns zero.
    set_vtable_slot(uc, VTABLE_A, 0x38, STATUS1)
    case(cases, "H673_active_primary_status", 1, call(uc, H673, [0]))
    w32(uc, CHANNEL0, 0)
    case(cases, "H673_null_primary", 0, call(uc, H673, [0]))
    w32(uc, CHANNEL0, OBJECT_A)
    case(cases, "H673_invalid_index", 0, call(uc, H673, [2]))
    set_vtable_slot(uc, VTABLE_A, 0x38, STATUS0)

    # H676's first native branch is exact: a null manager+0x234 table returns
    # -5 before reading any frame argument or touching a channel.
    w32(uc, MANAGER + 0x234, 0)
    actual = call(uc, H676, [0, 0, 0, 0])
    case(cases, "H676_null_metadata_returns_minus5", 0xFFFFFFFB, actual)

    # H671's entry has an FS/SEH prologue; reuse H182's guest ABI helper.
    # A null source-global selects its source-defined early return; this is not
    # an audio pass. The allocator result is synthetic to avoid the PE heap.
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import (
        UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP,
    )
    abi = install_win32_x86_thread_abi(
        uc, stack_limit=0x02000000, stack_base=0x02010000
    )
    teb_before = bytes(uc.mem_read(abi["teb_base"], abi["teb_size"]))
    for offset in range(5):
        w32(uc, FRAME + offset * 4, 0)
    w32(uc, 0x00503218, 0)
    allocator_calls: list[dict] = []

    def allocator_returns_null(machine, address, _size, _user):
        esp = machine.reg_read(UC_X86_REG_ESP)
        return_va = u32(machine, esp)
        requested = u32(machine, esp + 4)
        allocator_calls.append({"va": address, "requested": requested, "result": 0})
        machine.reg_write(UC_X86_REG_EAX, 0)
        machine.reg_write(UC_X86_REG_ESP, esp + 4)
        machine.reg_write(UC_X86_REG_EIP, return_va)

    allocator_hook = uc.hook_add(
        UC_HOOK_CODE, allocator_returns_null,
        begin=ALLOCATOR_FN, end=ALLOCATOR_FN,
    )
    h671_error = ""
    h671_result = None
    try:
        h671_result = call(uc, H671, [FRAME])
    except Exception as exc:
        h671_error = f"{type(exc).__name__}: {exc}"
    finally:
        uc.hook_del(allocator_hook)
    teb_after = bytes(uc.mem_read(abi["teb_base"], abi["teb_size"]))
    case(cases, "H671_null_source_global_native_early_return", 1,
         h671_result, detail=(h671_error or f"allocator={allocator_calls}"))
    case(cases, "H671_SEH_TEB_restored", sha256(teb_before), sha256(teb_after),
         detail=f"fs_selector={abi['fs_selector']:#x}")
    case(cases, "H671_null_allocator_called_for_0x3c", [{"va": ALLOCATOR_FN,
         "requested": 0x3C, "result": 0}], allocator_calls)

    # Execute the exact 4BAD10 constructor directly against a scratch object;
    # this proves only the constructor fields, not H671 manager/channel effects.
    uc.mem_write(H671_OBJECT, b"\xCC" * 0x3C)
    ctor_result = call_with_ecx(uc, H671_CTOR, H671_OBJECT, [0x89ABCDEF], ret_pop=4)
    case(cases, "H671_ctor_returns_this", H671_OBJECT, ctor_result)
    case(cases, "H671_ctor_vtable", 0x004F01AC, u32(uc, H671_OBJECT))
    case(cases, "H671_ctor_byte14", 0, u8(uc, H671_OBJECT + 0x14))
    case(cases, "H671_ctor_dword18", 0, u32(uc, H671_OBJECT + 0x18))
    case(cases, "H671_ctor_byte28", 0, u8(uc, H671_OBJECT + 0x28))
    case(cases, "H671_ctor_dword2c", 0x89ABCDEF, u32(uc, H671_OBJECT + 0x2C))

    # Values below 1.0 pass the native duration guard. The empty-channel
    # branch then returns -1 before reading the manager clock or mutating the
    # supplied controller object.
    w32(uc, GLOBAL_MANAGER, MANAGER)
    w32(uc, 0x00503218, H677_SOURCE)
    w32(uc, MANAGER + 0x1EC, 0)
    w32(uc, MANAGER + 0x1F0, CHANNEL_ARRAY)
    uc.mem_write(H677_OBJECT, b"\xCC" * 0x40)
    actual = call_with_ecx(
        uc, H677_INIT, H677_OBJECT,
        [H677_SOURCE, MANAGER, 0, 0x3F000000], ret_pop=0x10
    )
    case(cases, "H677_helper_empty_channel_returns_minus1", 0xFFFFFFFF, actual)
    w32(uc, MANAGER + 0x1EC, 1)
    w32(uc, CHANNEL_ARRAY, CHANNEL0)
    w32(uc, CHANNEL0, OBJECT_A)
    set_vtable_slot(uc, VTABLE_A, 0x38, STATUS1)
    w32(uc, OBJECT_A + 0x38, STATUS0)
    w32(uc, OBJECT_B + 0x38, STATUS0)
    actual = call_with_ecx(
        uc, H677_INIT, H677_OBJECT,
        [H677_SOURCE, MANAGER, 0, 0x3F000000], ret_pop=0x10
    )
    case(cases, "H677_active_channel_idle_manager_returns_minus2",
         0xFFFFFFFE, actual)

    status = "PASS" if all(item["pass"] for item in cases) else "FAIL"
    result = {
        "schema": "apeiria.ot-family658-probe/2",
        "thread": "Apeiria thread 171",
        "issue": "ISSUE-20261011-02",
        "status": status,
        "probe_scope": "remaining-02-targeted" if args.remaining_only else "full-family",
        "evidence_level": (
            "original x86 dispatcher wrappers executed as Unicorn guests with "
            "synthetic manager/channel objects; TJS model is source-derived"
        ),
        "exe": {"path": str(EXE), "bytes": len(exe_bytes), "sha256": sha256(exe_bytes)},
        "handlers": {
            "658": {"va": "0x431a00", "contract": "sum of two sub-object status bytes"},
            "659": {"va": "0x431a20", "contract": "manager+0x204 state byte"},
            "663": {"va": "0x431a80", "contract": "channel+0x13c value and vtable+0x40 forward"},
            "671": {"va": "0x431bf0", "contract": "five-word channel helper; source/manager null gate is proven; remaining scheduler operation is typed gap"},
            "673": {"va": "0x431d30", "contract": "signed channel lookup then primary vtable+0x38(0,0); exact private replacement for legacy button stub"},
            "675": {"va": "0x431d70", "contract": "channel array pointer or zero"},
            "676": {"va": "0x431da0", "contract": "null manager+0x234 returns -5; non-null metadata dispatch remains typed gap"},
            "677": {"va": "0x431dc0", "contract": "second frame word is a numeric-string pointer parsed by 0x4DB946, otherwise setting byte 0x503248+0xEA9; controller shell defaults proven; early helper results -1/-2 tested; timer success path remains typed gap"},
        },
        "state_provider": {
            "manager_global": "0x503630",
            "source_context_global": "0x503218",
            "app_settings_global": "0x503248",
            "manager_fields": {
                "channel_count": "+0x1EC",
                "channel_slots": "+0x1F0",
                "state_byte": "+0x204",
                "tick_context": "+0x1E0",
                "active_controller": "+0x20C",
                "metadata": "+0x234",
            },
            "status_providers": ["manager+0xF0.vtable+0x38(0,0)",
                                 "manager+0x04.vtable+0x38(0,0)"],
            "dynamic_fields_are_not_defaulted": ["native_pointer", "state_byte", "tick_context", "active_controller", "metadata", "source_context", "app_settings"],
            "host_string_parser": "native_number_from_string(ptr) must reproduce 0x4DB946 conversion and wrapper float32 rounding",
        },
        "cases": cases,
        "limitations": [
            "Synthetic manager/channel/object memory only; this is not a full engine or game run.",
            "H665/H666/H668 are reused from the source-audio module and are not exercised by this probe.",
            "H671 is exercised through the original FS/SEH wrapper with a synthetic null allocator result and source-global null gate; its non-null scheduler path is not exercised.",
            "H676 only the null metadata return is implemented; non-null table search/mutation and dispatch remain typed gaps.",
            "H677 early source/manager/volume/channel/aggregate-status returns are source-derived; the timer context, callback object types, and successful live controller path remain typed gaps.",
            "H673 has no sites in the supplied ten-root static closure; the handler is source-proven and registered privately, but this is not a closure-coverage claim.",
            "No audio device, no GUI, no TVP host, and no auditory pass.",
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
