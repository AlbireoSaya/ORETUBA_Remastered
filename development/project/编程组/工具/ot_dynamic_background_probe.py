"""Compare OT handler 82 in the existing Unicorn guest with its target model.

The original EXE is mapped and run only inside Unicorn.  The probe stubs the
constructor's GetTickCount IAT call to supply an explicit deterministic seed;
it does not load or launch the game through Windows or modify the EXE file.
All output must stay under this workspace.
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
D_BORROW_TASK = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread159-ot-dynamic-background")
NATIVE_CTOR_START = 0x41552C
NATIVE_CTOR_STOP = 0x41566C
NATIVE_H82 = 0x419C70
GETTICKCOUNT_IAT = 0x4ED234
MODE_BYTE = 0x503869
SELECTOR_WORD = 0x503638
TABLE_BASE = 0x50363C
HOST_STUB = 0x2000100
DIVISOR_ADDRESS = 0x2001000
STACK_TOP = 0x2008000
SLOT_COUNT = 55
MODULUS = 1_000_000_000
CALL_COUNT = 120

sys.path[:0] = [str(UNICORN), str(REVERSE), str(TOOLS)]
from pe_min import PE  # noqa: E402
from lucifen_vm_micro import map_pe  # noqa: E402
from lucifen_cdecl_probe import invoke_cdecl  # noqa: E402
from unicorn.x86_const import (  # noqa: E402
    UC_X86_REG_EBX,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def wrap(value: int) -> int:
    value %= MODULUS
    return value + MODULUS if value < 0 else value


def difference_pass(values: list[int]) -> None:
    for index in range(1, 25):
        values[index] = wrap(values[index] - values[index + 31])
    for index in range(25, 56):
        values[index] = wrap(values[index] - values[index - 24])


def target_initial_state(seed: int) -> tuple[list[int], int]:
    seed &= 0xFFFFFFFF
    values = [0] * 56
    previous = seed
    value = 1
    for step in range(21, SLOT_COUNT * 21, 21):
        index = step % SLOT_COUNT
        values[index] = value
        next_value = wrap(previous - value)
        previous, value = value, next_value
    values[55] = seed
    for _ in range(3):
        difference_pass(values)
    return values, 55


def target_call(state: tuple[list[int], int], divisor: int) -> tuple[int, tuple[list[int], int]]:
    values, selector = state
    if divisor == 0:
        return 0, state
    selector += 1
    if selector > SLOT_COUNT:
        difference_pass(values)
        selector = 1
    next_state = (values, selector)
    return values[selector] % divisor, next_state


def guest_table(uc) -> list[int]:
    return [struct.unpack("<I", uc.mem_read(TABLE_BASE + 4 * i, 4))[0]
            for i in range(56)]


def guest_selector(uc) -> int:
    return struct.unpack("<H", uc.mem_read(SELECTOR_WORD, 2))[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=lambda x: int(x, 0), default=0x12345678)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not 0 <= args.seed <= 0xFFFFFFFF:
        raise SystemExit("--seed must be an unsigned 32-bit integer")
    out = args.out.resolve()
    if not out.is_relative_to(ROOT.resolve()) and not out.is_relative_to(D_BORROW_TASK.resolve()):
        raise SystemExit("--out must remain inside this workspace or the authorized D borrow task directory")
    if out.exists():
        raise SystemExit("--out already exists; refusing to overwrite historical evidence")

    exe_bytes = EXE.read_bytes()
    pe = PE(str(EXE))
    uc = map_pe(pe)
    # Synthetic imported API stub returns the exact same seed used by the
    # target helper's explicit Initialize(seed) interface.
    uc.mem_write(HOST_STUB, b"\xB8" + struct.pack("<I", args.seed) + b"\xC3")
    uc.mem_write(GETTICKCOUNT_IAT, struct.pack("<I", HOST_STUB))
    uc.mem_write(MODE_BYTE, b"\x00")
    uc.reg_write(UC_X86_REG_EBX, 0)
    uc.reg_write(UC_X86_REG_ESI, 0)
    uc.reg_write(UC_X86_REG_ESP, STACK_TOP)
    uc.emu_start(NATIVE_CTOR_START, NATIVE_CTOR_STOP,
                 timeout=1_000_000, count=200_000)
    if uc.reg_read(UC_X86_REG_EIP) != NATIVE_CTOR_STOP:
        raise RuntimeError("native constructor did not reach its registration boundary")
    if guest_selector(uc) != 55:
        raise RuntimeError("native constructor did not set selector 55")

    target_values, target_selector = target_initial_state(args.seed)
    native_values = guest_table(uc)
    if native_values != target_values:
        raise RuntimeError("seeded constructor table differs from target initialization")
    native_initial_selector = guest_selector(uc)

    native_returns = []
    target_returns = []
    uc.mem_write(DIVISOR_ADDRESS, struct.pack("<I", 8))
    target_state = (target_values[:], target_selector)
    selector_trace = []
    for call_number in range(1, CALL_COUNT + 1):
        native_result = invoke_cdecl(uc, NATIVE_H82, [DIVISOR_ADDRESS])
        target_result, target_state = target_call(target_state, 8)
        native_returns.append(native_result)
        target_returns.append(target_result)
        if native_result != target_result:
            raise RuntimeError("handler result differs at call %d" % call_number)
        if guest_selector(uc) != target_state[1] or guest_table(uc) != target_state[0]:
            raise RuntimeError("native/target state differs at call %d" % call_number)
        selector_trace.append(guest_selector(uc))

    selector_before_zero = guest_selector(uc)
    table_before_zero = guest_table(uc)
    uc.mem_write(DIVISOR_ADDRESS, struct.pack("<I", 0))
    native_zero = invoke_cdecl(uc, NATIVE_H82, [DIVISOR_ADDRESS])
    target_zero, target_state = target_call(target_state, 0)
    if native_zero != target_zero or native_zero != 0:
        raise RuntimeError("zero divisor behavior differs")
    if (guest_selector(uc) != selector_before_zero or guest_table(uc) != table_before_zero or
            target_state[1] != selector_before_zero or target_state[0] != table_before_zero):
        raise RuntimeError("zero divisor unexpectedly advanced state")

    helper = GROUP / "原作忠实层" / "OT" / "ot_dynamic_background_native.tjs"
    result = {
        "schema": "apeiria.ot-dynamic-background-seeded-parity/1",
        "thread": "Apeiria thread 159",
        "issue": "ISSUE-20261011-02",
        "status": "PASS",
        "evidence_level": "original x86 constructor and handler executed as a Unicorn guest; target is the source-derived state model used by the TJS helper",
        "exe": {"path": str(EXE), "bytes": len(exe_bytes), "sha256": sha256(exe_bytes)},
        "target_tjs": {"path": str(helper.resolve()), "sha256": sha256(helper.read_bytes()), "executed_by_tjs_runtime": False},
        "guest_setup": {
            "constructor_range": [hex(NATIVE_CTOR_START), hex(NATIVE_CTOR_STOP)],
            "handler_va": hex(NATIVE_H82),
            "gettickcount_iat_va": hex(GETTICKCOUNT_IAT),
            "seed": args.seed,
            "mode_byte_va": hex(MODE_BYTE),
            "mode_byte": 0,
            "synthetic_iat_stub": "mov eax,seed; ret; guest memory only",
            "loaded_by_os": False,
            "game_or_tvp_started": False,
        },
        "initial_state": {
            "selector": native_initial_selector,
            "table_slots_0_to_55": native_values,
            "native_equals_target_all_slots": True,
        },
        "handler_calls": {
            "divisor": 8,
            "calls": CALL_COUNT,
            "crosses_table_refresh_wrap": True,
            "native_returns": native_returns,
            "target_returns": target_returns,
            "selector_trace": selector_trace,
            "native_target_return_match": native_returns == target_returns,
            "native_target_selector_and_table_match_each_call": True,
        },
        "zero_divisor": {
            "native_return": native_zero,
            "target_return": target_zero,
            "selector_unchanged": guest_selector(uc) == selector_before_zero,
            "table_unchanged": guest_table(uc) == table_before_zero,
        },
        "limitations": [
            "The actual TJS engine was not started; target agreement is source-derived state-model parity with the TJS helper's explicit seed and transition code.",
            "The tested seed is controlled; this does not claim replay of any historical native startup tick.",
        ],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                   encoding="utf-8", newline="\n")
    print(json.dumps({"status": result["status"], "seed": args.seed,
                      "calls": CALL_COUNT, "table_match": True,
                      "result_match": True, "out": str(out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
