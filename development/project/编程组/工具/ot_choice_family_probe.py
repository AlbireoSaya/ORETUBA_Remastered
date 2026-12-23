#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Controlled Unicorn comparison for OT choice-family mode/result state.

The original executable is mapped and invoked only as an x86 Unicorn guest.
The probe deliberately exercises H492 and H502 only; mature H491/H501 evidence
is consumed from thread 130 and is not replayed here.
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
REVERSE = GROUP / "逆向引擎"
TOOLS = GROUP / "工具"
UNICORN = ROOT / "工具" / "unicorn-2.1.4-py314"
EXE = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
EXE_SHA256 = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"
NATIVE_H492 = 0x00432400
NATIVE_H502 = 0x00432610
GLOBAL_MANAGER = 0x00503258
MANAGER = 0x01001000
ARG_FRAME = 0x01002000
RESULT_POINTER = 0x01003000
RESULT_SENTINEL = 0xA5

sys.path[:0] = [str(UNICORN), str(REVERSE), str(TOOLS)]
from pe_min import PE  # noqa: E402
from lucifen_vm_micro import map_pe  # noqa: E402
from lucifen_cdecl_probe import invoke_cdecl  # noqa: E402


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def checked_pe() -> PE:
    pe = PE(str(EXE))
    digest = sha256(pe.data)
    if digest != EXE_SHA256:
        raise ValueError("wrongbuild: " + digest)
    if len(pe.data) != 1101824 or pe.machine != 0x14C or pe.image_base != 0x400000:
        raise ValueError("wrongbuild: incompatible PE identity")
    return pe


def verify_tjs_contract(native_path: Path, adapter_path: Path) -> dict:
    native = native_path.read_text(encoding="utf-8")
    adapter = adapter_path.read_text(encoding="utf-8")
    requirements = {
        "mode_reads_one_byte": "OTK10ChoiceFamilyModeEnabled = OTK10Read8(framePtr)" in native,
        "unknown_result_is_typed": "kind: \"unknown\"" in native,
        "no_first_index_default": "no-explicit-native-501-result" in native,
        "result_requires_explicit_501": "source: \"explicit-native-501\"" in adapter,
        "absent_result_list_returns_255":
            "if (OTK10ChoiceFamilyHasResultList != 1) return 255;" in native,
        "unknown_present_result_throws": "OTK10_CHOICE_RESULT_UNKNOWN:" in native,
        "h491_h501_are_wrapped":
            "OTK10ChoiceFamilyPrevious491(framePtr)" in adapter and
            "OTK10ChoiceFamilyPrevious501(framePtr)" in adapter,
    }
    failed = [name for name, ok in requirements.items() if not ok]
    if failed:
        raise AssertionError("TJS contract check failed: " + ",".join(failed))
    return {
        "requirements": requirements,
        "native_sha256": sha256(native.encode("utf-8")),
        "adapter_sha256": sha256(adapter.encode("utf-8")),
    }


def run_component(native_path: Path, adapter_path: Path) -> dict:
    contract = verify_tjs_contract(native_path, adapter_path)
    pe = checked_pe()
    uc = map_pe(pe)

    # Synthetic manager/frame live only in the existing Unicorn scratch map.
    manager_bytes = bytearray(0x80)
    struct.pack_into("<I", manager_bytes, 0x30, RESULT_POINTER)
    manager_bytes[0x3D] = RESULT_SENTINEL
    manager_bytes[0x3E] = 0x7F
    uc.mem_write(MANAGER, bytes(manager_bytes))
    uc.mem_write(GLOBAL_MANAGER, struct.pack("<I", MANAGER))
    uc.mem_write(ARG_FRAME, b"\x00" + bytes(15))

    before_result = uc.mem_read(MANAGER + 0x3D, 1)[0]
    h492_return = invoke_cdecl(uc, NATIVE_H492, [ARG_FRAME])
    after_mode = uc.mem_read(MANAGER + 0x3E, 1)[0]
    after_result = uc.mem_read(MANAGER + 0x3D, 1)[0]
    h502_with_list = invoke_cdecl(uc, NATIVE_H502, []) & 0xFF

    uc.mem_write(MANAGER + 0x30, b"\x00\x00\x00\x00")
    h502_without_list = invoke_cdecl(uc, NATIVE_H502, []) & 0xFF

    assert h492_return == 0, "H492 return mismatch"
    assert after_mode == 0, "H492 did not store input byte 0 at manager+0x3e"
    assert after_result == before_result == RESULT_SENTINEL, \
        "H492 input 0 was incorrectly treated as selected option 0"
    assert h502_with_list == RESULT_SENTINEL, "H502 result byte mismatch"
    assert h502_without_list == 0xFF, "H502 absent-list status mismatch"

    return {
        "schema": "apeiria.ot170.choice-family-unicorn/1",
        "thread": "Apeiria thread 170",
        "issue": "ISSUE-20261011-02-original-fidelity",
        "exe_sha256": EXE_SHA256,
        "execution": "Unicorn x86 guest only; no host process or game launch",
        "component": {
            "input": {"native_index": 492, "va": "0x00432400",
                      "frame_byte0": 0},
            "observed": {"return": h492_return, "manager_0x3e": after_mode,
                         "manager_0x3d_before": before_result,
                         "manager_0x3d_after": after_result},
            "result_query": {
                "native_index": 502, "va": "0x00432610",
                "with_result_list_pointer": h502_with_list,
                "without_result_list_pointer": h502_without_list,
            },
            "comparison": {
                "mode_zero_is_not_selection_index": True,
                "no_implicit_first_selection": True,
                "native_result_is_byte_0x3d_when_list_present": True,
                "native_no_result_list_is_0xff": True,
            },
        },
        "tjs_contract": contract,
        "scope": "H492/H502 component only; does not replay H491/H501, render UI, or prove scene runtime",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("refusing to overwrite evidence: " + str(args.out))
    native_path = GROUP / "原作忠实层" / "OT" / "ot_choice_family_native.tjs"
    adapter_path = GROUP / "原作忠实层" / "OT" / "ot_choice_family_adapter.tjs"
    result = run_component(native_path, adapter_path)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    print("PASS H492/H502 Unicorn component; output=" + str(args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
