#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Focused source-render object contract probe for Apeiria thread 185.

Runs only the original PE H532 -> 0x457E60 -> manager Add path in Unicorn,
using a fully labelled guest fixture for owner/context virtual calls and the
render helper. It also checks the new TJS module's source-grounded contracts.
It does not start ORE_TUBA.EXE on Windows, start the game/GUI, or claim a real
source-render owner/context class or TJS runtime execution.
"""
from __future__ import annotations

import argparse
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
UNICORN_RUNTIME = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread169-ot-family208\runtime"
)
NATIVE_TJS = PROGRAM / "原作忠实层" / "OT" / "ot_source_render_objects_native.tjs"
ADAPTER_TJS = PROGRAM / "原作忠实层" / "OT" / "ot_source_render_objects_adapter.tjs"

APP_BASE = 0x03000000
APP_SIZE = 0x00010000
STACK_POINTER = 0x02008000
H532 = 0x0041FE60
H532_CONSTRUCTOR_DONE = 0x0041FEF5
ALLOCATOR = 0x004DB99D
MANAGER_CTOR = 0x00411A95
MANAGER_CTOR_DONE = 0x00411ACB
MANAGER_BIND = 0x0041356E
MANAGER_BIND_DONE = 0x0041358D
MANAGER_GLOBAL = 0x00503214
CLOCK_SELECTOR = 0x00503869
GETTICKCOUNT_IAT = 0x004ED234
MANAGER_ADD = 0x0047DEE0
RENDER_HELPER = 0x00441E20


def u32(uc: Any, address: int) -> int:
    return struct.unpack("<I", uc.mem_read(address, 4))[0]


def put32(uc: Any, address: int, value: int) -> None:
    uc.mem_write(address, struct.pack("<I", value & 0xFFFFFFFF))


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


def check_tjs_contract() -> dict[str, Any]:
    native = NATIVE_TJS.read_text(encoding="utf-8")
    adapter = ADAPTER_TJS.read_text(encoding="utf-8")
    value_offset = _extract_function(native, "OTK10SourceRenderValueOffset")
    bind_value = _extract_function(native, "OTK10SourceRenderBindValue")
    create_view = _extract_function(native, "OTK10SourceRenderCreateValueView")
    bind_target = _extract_function(native, "OTK10SourceRenderBindLayerTarget")
    construct = _extract_function(native, "OTK10SourceRenderConstructDescriptor532")
    owner_bind = _extract_function(native, "OTK10SourceRenderBindOwner")
    context_bind = _extract_function(native, "OTK10SourceRenderBindContext")
    retire = _extract_function(native, "OTK10SourceRenderTargetRetire")

    expected_fragments = {
        "tag8_uses_50": "if (sourceType == 8) return 0x50;" in value_offset,
        "tags7_9_10_share_30": (
            "sourceType == 7 || sourceType == 9 || sourceType == 10" in value_offset
            and "return 0x30;" in value_offset
        ),
        "value_binding_is_pointer_keyed": "OTK10MotionBindBgValue(valuePointer, sourceType, targetPointer);" in bind_value,
        "value_view_is_explicitly_synthetic": "synthetic host registry key; original value vtable unproven" in create_view,
        "one_candidate_target_class": "ot-candidate-layer-coordinate-target-v1" in bind_target,
        "source_class_not_claimed": "original C++ class unproven" in bind_target,
        "motion_target_binding": "OTK10MotionBindSpTarget(targetPointer, binding)" in bind_target and "OTK10MotionBindBgTarget(targetPointer, binding)" in bind_target,
        "context_4a_checked_in_constructor": "OTK10Read8(contextPointer + 0x4A) == 0" in construct,
        "owner_vtable_query": "owner.methods.vtable0C(owner.subobject, owner)" in construct,
        "initial_draw_precedes_context_gate": construct.find("owner.methods.drawInitial(") < construct.find("context.methods.vtable38("),
        "descriptor_pointer_is_manager_id": "managerId: descriptorPointer" in construct,
        "source_vtable_typeid_and_producer": (
            "sourceVtable: 0x4EDEC4" in construct
            and "sourceTypeId: 0x32CA" in construct
            and "0x41FE60->0x457E60->manager+0x04" in construct
        ),
        "native_add_argc_and_arg10": "argumentC: owner.fields.field_8c" in construct and "argument10: 0" in construct,
        "h532_success_returns_descriptor_pointer": "return descriptorPointer;" in construct,
        "manager_register_entry": "OTK10SourceManagerPublishNativeWrapper(" in construct,
        "exact_layer_position_setter": "layer.left = x;" in bind_target and "layer.top = y;" in bind_target,
        "source_metrics_not_defaults": "geometry.viewport_width" in bind_target and "geometry.viewport_height" in bind_target,
        "bg_retarget_required": "OTK10SourceRenderFunction(%[retarget: retarget], \"retarget\")" in bind_target,
        "layer_release_is_owner_bound": "release_layer: releaseLayer" in bind_target and "row.release_layer(row.layer, targetPointer" in retire,
        "retirement_unbinds_motion": "OTK10MotionTaskCancel(task.pointer);" in retire and "OTK10MotionBgTargetBindings" in retire,
        "descriptor_slot_reuse_follows_owner_release": "OTK10SourceRenderFreeDescriptorSlots.push(wrapperPointer);" in native and "oldDescriptor.state == \"destroyed\"" in native,
        "no_character_or_body_vtable_alias": "0x4F01D0" not in native and "4ED950" not in native,
        "adapter_installs_h532_callbacks": "OTK10SourceRenderInstall()" in adapter and "OTK10SourceRenderAdapterBindOwner" in adapter,
        "adapter_exposes_candidate_value_view": "OTK10SourceRenderAdapterCreateValueView" in adapter,
    }
    failed = [name for name, passed in expected_fragments.items() if not passed]
    if failed:
        raise AssertionError("TJS contract check failed: " + ", ".join(failed))

    order = {
        "owner_query": construct.find("var ownerQuery = owner.methods.vtable0C"),
        "initial_draw": construct.find("owner.methods.drawInitial("),
        "context_gate": construct.find("context.methods.vtable38("),
        "owner_context_fields": construct.find("OTK10Write32(descriptorPointer + 0x2C"),
        "manager_publish": construct.find("OTK10SourceManagerPublishNativeWrapper("),
    }
    if list(order.values()) != sorted(order.values()):
        raise AssertionError("constructor operation order differs from source")

    return {
        "passed": True,
        "checks": expected_fragments,
        "h532_host_order": order,
        "source_class_status": "unproven; callbacks must be bound from an actual owner/context",
        "tjs_runtime_executed": False,
        "native_sha256": hashlib.sha256(native.encode("utf-8")).hexdigest(),
        "adapter_sha256": hashlib.sha256(adapter.encode("utf-8")).hexdigest(),
    }


def run_original_h532_guest(pe: Any, runtime: Path) -> dict[str, Any]:
    runtime = runtime.resolve(strict=True)
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    from lucifen_vm_micro import map_pe
    from lucifen_win32_guest import install_win32_x86_thread_abi
    from lucifen_cdecl_probe import invoke_cdecl
    from unicorn import UC_HOOK_CODE, UC_PROT_ALL
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EBP,
        UC_X86_REG_ECX,
        UC_X86_REG_EIP,
        UC_X86_REG_ESP,
        UC_X86_REG_ESI,
    )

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

    alloc_addresses = [
        APP_BASE + 0x8000,
        APP_BASE + 0x8020,
        APP_BASE + 0x8040,
        APP_BASE + 0x8080,
    ]
    alloc_sizes = [0x0C, 0x0C, 0x30, 0x0C]
    alloc_calls: list[dict[str, Any]] = []
    alloc_index = 0
    phase = {"name": "manager_ctor", "stopped": False}
    calls = {"owner_vtable_0c": 0, "context_vtable_0c": 0,
             "context_vtable_38": 0, "render_helper": [],
             "manager_add": []}

    GETTICKCOUNT_STUB = APP_BASE + 0x8200
    OWNER_QUERY_STUB = APP_BASE + 0x8210
    CONTEXT_QUERY_STUB = APP_BASE + 0x8220
    CONTEXT_GATE_STUB = APP_BASE + 0x8230
    RENDER_TARGET = APP_BASE + 0x8300
    OWNER = APP_BASE + 0xA000
    CONTEXT = APP_BASE + 0xA100
    FRAME = APP_BASE + 0xA200
    OWNER_VTABLE = APP_BASE + 0xA300
    CONTEXT_VTABLE = APP_BASE + 0xA400

    # This is a test fixture, not a recovered production source class. Its
    # method stubs only provide controlled return values so the original PE
    # constructor and manager Add execute their real instruction bodies.
    uc.mem_write(GETTICKCOUNT_STUB, b"\xB8\x34\x12\x00\x00\xC3")
    uc.mem_write(OWNER_QUERY_STUB, b"\xB8\x40\x00\x00\x00\xC3")
    uc.mem_write(CONTEXT_QUERY_STUB, b"\x31\xC0\xC3")
    uc.mem_write(CONTEXT_GATE_STUB, b"\xB8\x01\x00\x00\x00\xC2\x08\x00")
    uc.mem_write(GETTICKCOUNT_IAT, struct.pack("<I", GETTICKCOUNT_STUB))
    uc.mem_write(CLOCK_SELECTOR, b"\x00")

    put32(uc, OWNER + 0x08, OWNER_VTABLE)
    put32(uc, OWNER + 0x8C, 0x11111111)
    put32(uc, OWNER + 0x94, 0x12345678)
    put32(uc, OWNER + 0x98, 17)
    put32(uc, OWNER + 0x9C, 29)
    put32(uc, OWNER + 0xA0, 0)
    put32(uc, OWNER + 0xA4, 80)
    put32(uc, OWNER + 0xA8, RENDER_TARGET)
    put32(uc, CONTEXT, CONTEXT_VTABLE)
    uc.mem_write(CONTEXT + 0x4A, b"\x01")
    put32(uc, OWNER_VTABLE + 0x0C, OWNER_QUERY_STUB)
    put32(uc, CONTEXT_VTABLE + 0x0C, CONTEXT_QUERY_STUB)
    put32(uc, CONTEXT_VTABLE + 0x38, CONTEXT_GATE_STUB)
    put32(uc, FRAME, OWNER)
    put32(uc, FRAME + 4, CONTEXT)

    def on_code(_uc: Any, address: int, _size: int, _user_data: Any) -> None:
        nonlocal alloc_index
        if address == ALLOCATOR:
            sp = _uc.reg_read(UC_X86_REG_ESP)
            return_address = u32(_uc, sp)
            requested = u32(_uc, sp + 4)
            if alloc_index >= len(alloc_addresses) or requested != alloc_sizes[alloc_index]:
                raise RuntimeError(
                    f"unexpected original allocator call {alloc_index}: size={requested:#x}"
                )
            result = alloc_addresses[alloc_index]
            alloc_index += 1
            _uc.mem_write(result, bytes(requested))
            alloc_calls.append({
                "size": requested,
                "guest_address": f"0x{result:08X}",
                "phase": phase["name"],
                "scope": "harness allocation; guest allocator call site executed",
            })
            _uc.reg_write(UC_X86_REG_EAX, result)
            _uc.reg_write(UC_X86_REG_ESP, sp + 4)
            _uc.reg_write(UC_X86_REG_EIP, return_address)
        elif address == MANAGER_CTOR_DONE and phase["name"] == "manager_ctor":
            phase["stopped"] = True
            _uc.emu_stop()
        elif address == MANAGER_BIND_DONE and phase["name"] == "manager_bind":
            phase["stopped"] = True
            _uc.emu_stop()
        elif address == OWNER_QUERY_STUB:
            calls["owner_vtable_0c"] += 1
        elif address == CONTEXT_QUERY_STUB:
            calls["context_vtable_0c"] += 1
        elif address == CONTEXT_GATE_STUB:
            calls["context_vtable_38"] += 1
        elif address == RENDER_HELPER:
            sp = _uc.reg_read(UC_X86_REG_ESP)
            return_address = u32(_uc, sp)
            args = [u32(_uc, sp + 4 + 4 * i) for i in range(5)]
            rect_pointer = args[3]
            rect = [u32(_uc, rect_pointer + 4 * i) for i in range(4)]
            calls["render_helper"].append({
                "ecx_renderer": f"0x{_uc.reg_read(UC_X86_REG_ECX) & 0xFFFFFFFF:08X}",
                "resource_pointer": f"0x{args[0]:08X}",
                "flags": [args[1], args[2], args[4]],
                "rect_pointer": f"0x{rect_pointer:08X}",
                "source_rect_ltrb": rect,
                "stubbed_at_entry": True,
                "scope": "controlled render-helper return; no raster side effect asserted",
            })
            # The branch selected for this probe returns with ret 0x14.
            _uc.reg_write(UC_X86_REG_EAX, 0)
            _uc.reg_write(UC_X86_REG_ESP, sp + 4 + 0x14)
            _uc.reg_write(UC_X86_REG_EIP, return_address)
        elif address == MANAGER_ADD:
            sp = _uc.reg_read(UC_X86_REG_ESP)
            calls["manager_add"].append({
                "ecx_manager": f"0x{_uc.reg_read(UC_X86_REG_ECX) & 0xFFFFFFFF:08X}",
                "raw_stack_arguments": [
                    f"0x{u32(_uc, sp + 4 + 4 * i):08X}" for i in range(4)
                ],
                "guest_function_body_executed": True,
            })

    uc.hook_add(UC_HOOK_CODE, on_code)

    # Construct and publish the real source manager from its original PE
    # constructor, then run its original global-binding slice.
    uc.reg_write(UC_X86_REG_ESI, APP_BASE)
    uc.reg_write(UC_X86_REG_ESP, STACK_POINTER)
    uc.reg_write(UC_X86_REG_EIP, MANAGER_CTOR)
    uc.emu_start(MANAGER_CTOR, 0, timeout=2_000_000, count=20_000)
    if not phase["stopped"]:
        raise RuntimeError("original manager constructor did not reach its stop")
    phase.update(name="manager_bind", stopped=False)
    uc.reg_write(UC_X86_REG_ESI, APP_BASE)
    uc.reg_write(UC_X86_REG_ESP, STACK_POINTER)
    uc.reg_write(UC_X86_REG_EIP, MANAGER_BIND)
    uc.emu_start(MANAGER_BIND, 0, timeout=2_000_000, count=2_000)
    if not phase["stopped"]:
        raise RuntimeError("original manager global bind did not reach its stop")

    manager = u32(uc, MANAGER_GLOBAL)
    if manager != APP_BASE + 0x19B8 or u32(uc, manager) != 0x004EDD34:
        raise RuntimeError("source manager setup differs from the original empty fixture")
    if u32(uc, manager + 0x0C) != 0:
        raise RuntimeError("manager was not empty before H532")

    phase.update(name="h532", stopped=False)
    result = invoke_cdecl(uc, H532, [FRAME], timeout=2_000_000, count=60_000)
    descriptor = APP_BASE + 0x8040
    if result != descriptor:
        raise RuntimeError(
            f"H532 fixture returned {result:#x}; calls={calls!r}; "
            f"allocations={alloc_calls!r}; manager_count={u32(uc, u32(uc, MANAGER_GLOBAL) + 0x0C)}; "
            f"descriptor={[u32(uc, descriptor + off) for off in (0,4,8,0x0c,0x10,0x20,0x24,0x28,0x2c)]!r}"
        )
    if alloc_index != len(alloc_addresses):
        raise RuntimeError(f"source allocator count {alloc_index} differs from plan")
    if u32(uc, manager + 0x0C) != 1:
        raise RuntimeError("original manager Add did not append one wrapper")
    if len(calls["manager_add"]) != 1:
        raise RuntimeError("original manager vtable +0x04 was not called exactly once")

    descriptor_fields = {
        "vtable": u32(uc, descriptor),
        "manager_id_self": u32(uc, descriptor + 4),
        "deadline": u32(uc, descriptor + 8),
        "offset_0c": u32(uc, descriptor + 0x0C),
        "offset_10": u32(uc, descriptor + 0x10),
        "closing_14": uc.mem_read(descriptor + 0x14, 1)[0],
        "depth_18": u32(uc, descriptor + 0x18),
        "owner_20": u32(uc, descriptor + 0x20),
        "owner_query_24": u32(uc, descriptor + 0x24),
        "sentinel_28": u32(uc, descriptor + 0x28),
        "context_2c": u32(uc, descriptor + 0x2C),
    }
    manager_head = u32(uc, manager + 8)
    node = u32(uc, manager_head)
    result_blob = {
        "scenario": "single controlled nonzero H532 frame; actual original 0x41FE60, 0x457E60, 0x47DEE0 bodies execute in Unicorn",
        "fixture_only": True,
        "production_owner_context_class_identified": False,
        "native_exe_sha256": hashlib.sha256(pe.data).hexdigest(),
        "guest_abi": abi,
        "fixture": {
            "owner": f"0x{OWNER:08X}",
            "context": f"0x{CONTEXT:08X}",
            "context_4a": uc.mem_read(CONTEXT + 0x4A, 1)[0],
            "clock_selector_injected": 0,
            "GetTickCount_result_injected": 0x1234,
            "owner_query_result_injected": 64,
            "context_gate_result_injected": 1,
        },
        "calls": calls,
        "allocator_calls": alloc_calls,
        "manager": {
            "pointer": f"0x{manager:08X}",
            "count_after": u32(uc, manager + 0x0C),
            "sentinel": f"0x{manager_head:08X}",
            "first_node": f"0x{node:08X}",
            "first_node_value": f"0x{u32(uc, node + 8):08X}",
        },
        "descriptor": {key: (f"0x{value:08X}" if key not in {"closing_14"} else value)
                       for key, value in descriptor_fields.items()},
        "h532_result": f"0x{result:08X}",
        "raw_add_stack_arguments": calls["manager_add"][0]["raw_stack_arguments"],
        "interpretation": (
            "Original 0x47DEE0 writes wrapper+0x0C from the third stack formal and +0x10 from the fourth. "
            "The observed H532 sequence pushes [0, Read32(owner+0x8C), 0, descriptor], so descriptor+0x0C is that owner field value and +0x10 is zero. "
            "The fixture does not prove the production owner/context class, draw helper raster effect, or host clock identity."
        ),
    }

    expected = {
        "vtable": 0x004EDEC4,
        "manager_id_self": descriptor,
        "deadline": 0x1234,
        "offset_0c": 0x11111111,
        "offset_10": 0,
        "closing_14": 0,
        "depth_18": 0,
        "owner_20": OWNER,
        "owner_query_24": 64,
        "sentinel_28": 0xFFFFFFFF,
        "context_2c": CONTEXT,
    }
    if descriptor_fields != expected:
        raise RuntimeError(f"descriptor fields mismatch: {descriptor_fields!r}")
    if calls["context_vtable_0c"] != 1 or calls["owner_vtable_0c"] != 1 or calls["context_vtable_38"] != 1:
        raise RuntimeError(f"virtual call sequence mismatch: {calls!r}")
    if calls["render_helper"][0]["source_rect_ltrb"] != [17, 29, 97, 93]:
        raise RuntimeError("0x457E60 initial-draw rectangle arithmetic changed")
    if calls["manager_add"][0]["raw_stack_arguments"] != [
        f"0x{descriptor:08X}", "0x00000000", "0x11111111", "0x00000000"
    ]:
        raise RuntimeError("0x457E60 manager Add stack arguments changed")
    return result_blob


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--unicorn-runtime", type=Path, default=UNICORN_RUNTIME)
    args = parser.parse_args()

    exe_hash = hashlib.sha256(EXE_PATH.read_bytes()).hexdigest()
    if exe_hash != EXPECTED_EXE_SHA256:
        raise SystemExit(f"source EXE hash mismatch: {exe_hash}")
    if str(REVERSE) not in sys.path:
        sys.path.insert(0, str(REVERSE))
    from pe_min import PE

    pe = PE(str(EXE_PATH))
    if pe.image_base != 0x00400000 or pe.machine != 0x014C:
        raise SystemExit("source EXE is not the expected PE32 image")
    tjs = check_tjs_contract()
    guest = run_original_h532_guest(pe, args.unicorn_runtime)
    payload = {
        "schema": "apeiria.ot185.source-render-object-contract/1",
        "issue": "ISSUE-20261011-02",
        "thread": 185,
        "source_exe": {
            "path": str(EXE_PATH),
            "sha256": exe_hash,
            "execution": "Unicorn guest only; never host executed",
        },
        "component": guest,
        "tjs_static_contract": tjs,
        "tjs_runtime": {
            "executed": False,
            "reason": "probe deliberately reuses source PE guest and static module assertions; it does not launch candidate/game GUI",
        },
        "scene_av": {
            "executed": False,
            "reason": "no H532 owner/context production class is present in the observed current candidate path",
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    print(json.dumps({
        "passed": True,
        "output": str(args.out),
        "guest_h532_return": guest["h532_result"],
        "manager_count": guest["manager"]["count_after"],
        "descriptor_offset_0c": guest["descriptor"]["offset_0c"],
        "descriptor_offset_10": guest["descriptor"]["offset_10"],
        "production_class": "unproven",
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
