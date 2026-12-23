#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Source-grounded Unicorn probe for OT's 0x503214 manager initialization."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys
from typing import Any


PROGRAM = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = Path(__file__).resolve().parents[4]
TOOLS = PROGRAM / "工具"
REVERSE = PROGRAM / "逆向引擎"
SNIPPET = PROGRAM / "原作语义片段"
for path in (TOOLS, REVERSE, SNIPPET):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

EXE_PATH = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
EXPECTED_EXE_SHA256 = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"
UNICORN_RUNTIME = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread169-ot-family208\runtime"
)
OUTPUT_ROOT = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread184-ot-manager-lifecycle\evidence"
)
TASK_ROOT = OUTPUT_ROOT.parent
NATIVE_TJS = PROGRAM / "原作忠实层" / "OT" / "ot_source_manager_state_native.tjs"
ADAPTER_TJS = PROGRAM / "原作忠实层" / "OT" / "ot_source_manager_state_adapter.tjs"
F208_NATIVE_TJS = PROGRAM / "原作忠实层" / "OT" / "ot_family208_native.tjs"
F208_ADAPTER_TJS = PROGRAM / "原作忠实层" / "OT" / "ot_family208_adapter.tjs"
SOURCE_RENDER_NATIVE_TJS = PROGRAM / "原作忠实层" / "OT" / "ot_source_render_objects_native.tjs"
SOURCE_RENDER_ADAPTER_TJS = PROGRAM / "原作忠实层" / "OT" / "ot_source_render_objects_adapter.tjs"
SOURCE_RENDER_PRODUCTION_NATIVE_TJS = PROGRAM / "原作忠实层" / "OT" / "ot_source_render_production_native.tjs"
SOURCE_RENDER_PRODUCTION_ADAPTER_TJS = PROGRAM / "原作忠实层" / "OT" / "ot_source_render_production_adapter.tjs"
CURRENT_CONSUMER_ROOT = Path(
    r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02\v3-20261111\semantics\thread1116-ot-ordered-manager"
)
MANAGER_CANDIDATE_ROOT = CURRENT_CONSUMER_ROOT / "candidate-source" / "manager-h532-r3"
MANAGER_CANDIDATE_MANIFEST = MANAGER_CANDIDATE_ROOT / "manifest-r1.json"
H532_GUEST_EVIDENCE = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread185-ot-source-render-objects\evidence\source-render-objects-guest-04.json"
)
MANAGER_NONEMPTY_GUEST_EVIDENCE = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread184-ot-manager-lifecycle\nonempty-02\evidence\manager-nonempty-lifecycle-guest-03.json"
)

APP_BASE = 0x03000000
APP_SIZE = 0x00010000
ALLOC_BASES = (0x03008000, 0x03008020)
ALLOC_SIZE = 0x0C
API_STUB_GETTICKCOUNT = 0x03008100
API_STUB_TIMEGETTIME = 0x03008110
API_TICK_VALUE = 0x00001234
API_TIMEGET_VALUE = 0x00005678
SCRATCH_BASE = APP_BASE
STACK_POINTER = 0x02008000
STOP_SENTINEL = 0x0200F000

CTOR_START = 0x00411A95
CTOR_MANAGER_VTABLE_DONE = 0x00411ACB
GLOBAL_BIND_START = 0x0041356E
GLOBAL_BIND_DONE = 0x0041358D
LIST_MEMBER_CTOR = 0x0047D6B0
ALLOCATOR = 0x004DB99D
CLOCK_INIT = 0x00438DC0
MANAGER_BASE_OFFSET = 0x19B8
MANAGER_GLOBAL = 0x00503214
MANAGER_VTABLE = 0x004EDD34
CLOCK_SELECTOR = 0x00503869
GETTICKCOUNT_IAT = 0x004ED234
TIMEGETTIME_IAT = 0x004ED468
TIMEGETCAPS_IAT = 0x004ED45C
TIMEBEGINPERIOD_IAT = 0x004ED460
MANAGER_ADD = 0x0047DEE0
MANAGER_REMOVE_ALL = 0x0047DFE0
MANAGER_DESTROY_ALL = 0x0047E210
CLOSE_TARGET_4EDE98 = 0x00457390
DELETING_DTOR_4EDE98 = 0x0041FFD0
CLOSE_TARGET_4EDEC4 = 0x00457E50
DELETING_DTOR_4EDEC4 = 0x004C6ED0
FREE_HELPER = 0x00433C40
SOURCE_VTABLE_4EDE98 = 0x004EDE98
SOURCE_VTABLE_4EDEC4 = 0x004EDEC4
SOURCE_VTABLE_H531 = 0x004EE688
H531_HANDLER = 0x0041FD60
H531_CTOR = 0x004574F0
H531_BIND = 0x004576D0
H531_UPDATE = 0x00457560
H531_DRAW = 0x004576C0
H532_UPDATE = 0x00457DE0
H532_FINALIZE = 0x00457F50
H532_SAMPLE_PROJECT = 0x00458100
H532_RESOLVE_SAMPLE = 0x00481230
MANAGER_UPDATE_NATIVE_2C = 0x0047E280
MANAGER_UPDATE_NATIVE_30 = 0x0047E360
APP_MANAGER_FRAME_SAMPLE = 0x00401267
APP_MANAGER_FRAME_CALL = 0x00401283
API_STUB_RET = APP_BASE + 0x8180
API_STUB_RET4 = APP_BASE + 0x8190

HANDLERS = {
    207: 0x00426540,
    208: 0x00426560,
    209: 0x00426580,
    210: 0x004265A0,
    211: 0x004265C0,
    212: 0x004265E0,
    213: 0x00426600,
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def u32(uc, address: int) -> int:
    return struct.unpack("<I", bytes(uc.mem_read(address, 4)))[0]


def u8(uc, address: int) -> int:
    return bytes(uc.mem_read(address, 1))[0]


def configure_unicorn(runtime: Path) -> tuple[Path, Any]:
    runtime = runtime.resolve(strict=True)
    library_dir = runtime / "unicorn" / "lib"
    if not library_dir.is_dir():
        raise FileNotFoundError(f"Unicorn runtime library missing: {library_dir}")
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    dll_cookie = None
    if os.name == "nt":
        os.environ["LIBUNICORN_PATH"] = str(library_dir)
        if hasattr(os, "add_dll_directory"):
            dll_cookie = os.add_dll_directory(str(library_dir))
    from unicorn import UC_ARCH_X86, UC_MODE_32, UC_PROT_ALL, Uc, __version__

    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc._apeiria_dll_cookie = dll_cookie
    uc._apeiria_unicorn_version = __version__
    return runtime, uc


def map_original(pe, uc) -> None:
    from lucifen_vm_micro import map_pe

    mapped = map_pe(pe)
    # Transfer the existing map_pe result into the configured Unicorn instance
    # is unnecessary; callers instead use map_pe directly. This guard keeps the
    # helper intentionally unused if a future caller attempts a second mapper.
    del mapped, uc


def new_guest(pe, runtime: Path):
    from lucifen_vm_micro import map_pe

    runtime, _unused = configure_unicorn(runtime)
    uc = map_pe(pe)
    from unicorn import UC_PROT_ALL

    uc.mem_map(APP_BASE, APP_SIZE, UC_PROT_ALL)
    from lucifen_win32_guest import install_win32_x86_thread_abi

    abi = install_win32_x86_thread_abi(
        uc,
        stack_limit=0x02000000,
        stack_base=0x02010000,
        teb_base=0x03100000,
        gdt_base=0x03101000,
    )
    return runtime, uc, abi


def import_slot_names(pe) -> dict[str, str]:
    names: dict[str, str] = {}
    if len(pe.ddirs) < 2 or pe.ddirs[1][0] == 0:
        return names
    off = pe.rva_to_off(pe.ddirs[1][0])
    while off is not None and off + 20 <= len(pe.data):
        original, timestamp, forwarder, name_rva, first = struct.unpack_from(
            "<IIIII", pe.data, off
        )
        if not any((original, timestamp, forwarder, name_rva, first)):
            break
        dll = pe.read_rva(name_rva, 128)
        dll_name = dll.split(b"\0")[0].decode("latin1") if dll else "?"
        thunk_rva = original or first
        thunk_off = pe.rva_to_off(thunk_rva)
        slot = first
        if thunk_off is not None:
            while thunk_off + 4 <= len(pe.data):
                entry = struct.unpack_from("<I", pe.data, thunk_off)[0]
                if entry == 0:
                    break
                if entry & 0x80000000:
                    function = "#" + str(entry & 0xFFFF)
                else:
                    raw = pe.read_rva(entry + 2, 128)
                    function = raw.split(b"\0")[0].decode("latin1") if raw else "?"
                names[f"0x{pe.image_base + slot:08X}"] = f"{dll_name}!{function}"
                thunk_off += 4
                slot += 4
        off += 20
    return names


def verify_tjs_state_contract() -> dict[str, Any]:
    native = NATIVE_TJS.read_text(encoding="utf-8")
    adapter = ADAPTER_TJS.read_text(encoding="utf-8")
    expected_addresses = [
        0x426540,
        0x426560,
        0x426580,
        0x4265A0,
        0x4265C0,
        0x4265E0,
        0x426600,
    ]
    addresses_match = re.search(
        r"OTK10SourceManagerHandlerAddresses\s*=\s*\[(.*?)\]",
        adapter,
        flags=re.S,
    )
    if not addresses_match:
        raise RuntimeError("TJS adapter has no explicit 207..213 handler address list")
    addresses = [
        int(value, 16)
        for value in re.findall(r"0x([0-9A-Fa-f]+)", addresses_match.group(1))
    ]
    if addresses != expected_addresses:
        raise RuntimeError(f"TJS adapter handler list differs: {addresses}")
    required_native = (
        "OTK10SourceManagerInitializeOriginalEmpty",
        "OTK10F208ManagerBindSnapshot(OTK10SourceManagerOrder",
        "OTK10SourceManagerRegisterWrapperAt",
        "OTK10SourceManagerRegisterProducedWrapper",
        "OTK10SourceManagerBindClockFromGuestSelector",
        "OTK10SourceManagerInvokeH209",
        "OTK10SourceManagerDestroyAllFromOwner",
        "OTK10SourceManagerCloseTarget",
        "DUPLICATE_WRAPPER_UNSUPPORTED",
        "readClosingByte",
        "writeClosingByte",
        "objectTick",
        "objectPulse",
        "wrapperTick",
        "wrapperPulse",
        "OTK10SourceManagerBindObservedClockSelector",
        "OTK10Read8(OTK10F208_TICK_MODE_GLOBAL)",
        "0x41F340->0x4573A0->manager+0x04",
        "0x41FE60->0x457E60->manager+0x04",
        "source_vtable: nativeVtable",
        "source_type_id: nativeTypeId",
        "deadline: (now + deadlineDelta) % 4294967296",
        "temporary-h209-type-view",
        "record.source_targets.destroy(record.wrapper, record, 1)",
    )
    missing = [token for token in required_native if token not in native]
    if missing:
        raise RuntimeError("TJS state provider contract tokens missing: " + ",".join(missing))
    close_body = native.split(
        "function OTK10SourceManagerCloseTarget", 1
    )[1].split("function OTK10SourceManagerObjectTick", 1)[0]
    if close_body.find("writeClosingByte") < 0 or close_body.find("writeClosingByte") > close_body.find("close("):
        raise RuntimeError("TJS H209 close byte is not written before the close target")
    if "System.getTickCount" in native or "System.getTickCount" in adapter:
        raise RuntimeError("TJS provider must not guess the source clock provider")
    if "OTK10SourceManagerDispatch(2, framePtr, true)" not in adapter:
        raise RuntimeError("TJS adapter does not scope the native H209 closing transition")
    if "finally" in adapter:
        raise RuntimeError("TJS adapter must honor the repository's no-finally constraint")
    if "OTK10SourceManagerCloseAllDepth--" not in adapter:
        raise RuntimeError("TJS adapter does not restore H209 pre-close state")
    append_body = native.split(
        "function OTK10SourceManagerRegisterProducedWrapper", 1
    )[1].split("function OTK10SourceManagerDestroyAllFromOwner", 1)[0]
    if (append_body.find("ordered.push(OTK10SourceManagerOrder[j])") < 0 or
        append_body.find("ordered.push(record)") < 0 or
        append_body.find("ordered.push(record)") <
            append_body.find("ordered.push(OTK10SourceManagerOrder[j])")):
        raise RuntimeError("original producer API does not append at the manager tail")
    if (append_body.find("return 1;") < 0 or
        append_body.find("return 2;") < 0 or
        append_body.rfind("return 0;") < 0):
        raise RuntimeError("original producer API lost native Add return codes")
    destroy_body = native.split(
        "function OTK10SourceManagerDestroyAllFromOwner", 1
    )[1].split("function OTK10SourceManagerBindObservedClockSelector", 1)[0]
    if (destroy_body.find("record.source_targets.close") < 0 or
        destroy_body.find("record.source_targets.destroy") <
            destroy_body.find("record.source_targets.close")):
        raise RuntimeError("manager clear does not close before deleting-destroy")
    if "OTK10SourceManagerPublishNativeWrapper" not in adapter or \
       "OTK10SourceManagerOwnerDestroyAll" not in adapter:
        raise RuntimeError("adapter does not expose the source producer/clear hooks")
    if "OTK10SourceManagerInvokeH209(handler, framePtr)" not in adapter:
        raise RuntimeError("adapter does not preserve H209's source-vtable type-ID lookup")
    if "producer_hook_auto_installed: 0" not in adapter:
        raise RuntimeError("provider must not auto-install an unowned source factory")
    return {
        "passed": True,
        "scope": "Focused static contract for the new provider/adapter only; no TJS runtime execution claimed.",
        "handler_addresses": [f"0x{address:08X}" for address in addresses],
        "source_order_api": "The source-proven producer appends at the tail; the legacy explicit-index helper remains for compatibility.",
        "wrapper_identity": "Native manager ID must match the producer's managerId and is unique across current records.",
        "closing_state": "Owner-provided read/write byte accessors are required; H209 writes 1 before close callback.",
        "clock_state": "The provider reads guest selector 0x503869 and selects a caller-supplied matching API; no System clock is substituted.",
        "producer_state": "Only source factory vtables 0x4EDE98 and 0x4EDEC4 with their exact Add call chains are accepted.",
        "clear_state": "Owner clear closes open entries, requires each deleting-destructor callback, then publishes the empty manager snapshot.",
        "host_factory_binding": "G has a candidate H532 descriptor producer for 0x4EDEC4/0x32CA; it requires externally bound owner/context methods and clock providers, and is not evidence of a live product factory.",
    }


def _read_pinned_text(path: Path) -> tuple[str, dict[str, str]]:
    raw = path.read_bytes()
    return raw.decode("utf-8"), {
        "path": path.as_posix(),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def _slice_between(source: str, start: str, end: str, name: str) -> str:
    if start not in source or end not in source:
        raise RuntimeError(f"source contract cannot locate {name}")
    return source.split(start, 1)[1].split(end, 1)[0]


def inspect_current_source_consumer_contract(pe, source: Path) -> dict[str, Any]:
    """Pin the current source-render-to-F208 bridge without executing TJS or a candidate."""
    input_paths = {
        "f208_native": F208_NATIVE_TJS,
        "f208_adapter": F208_ADAPTER_TJS,
        "manager_native": NATIVE_TJS,
        "manager_adapter": ADAPTER_TJS,
        "render_native": SOURCE_RENDER_NATIVE_TJS,
        "render_adapter": SOURCE_RENDER_ADAPTER_TJS,
        "render_production_native": SOURCE_RENDER_PRODUCTION_NATIVE_TJS,
        "render_production_adapter": SOURCE_RENDER_PRODUCTION_ADAPTER_TJS,
    }
    sources: dict[str, str] = {}
    pins: dict[str, dict[str, str]] = {}
    for name, path in input_paths.items():
        sources[name], pins[name] = _read_pinned_text(path)

    render = sources["render_native"]
    manager = sources["manager_native"]
    manager_adapter = sources["manager_adapter"]
    f208 = sources["f208_native"]
    render_production = sources["render_production_native"]
    render_adapter = sources["render_adapter"]
    production_adapter = sources["render_production_adapter"]

    construct = _slice_between(
        render,
        "function OTK10SourceRenderConstructDescriptor532(",
        "function OTK10SourceRenderOwnerDestroyAll(",
        "H532 candidate descriptor producer",
    )
    targets = _slice_between(
        render,
        "function OTK10SourceRenderManagerTargets()",
        "function OTK10SourceRenderSetClockProviders(",
        "H532 source-manager targets",
    )
    close_body = _slice_between(
        render,
        "function OTK10SourceRenderCallClose(",
        "function OTK10SourceRenderObjectTick(",
        "H532 close callback",
    )
    object_tick = _slice_between(
        render,
        "function OTK10SourceRenderObjectTick(",
        "function OTK10SourceRenderWrapperTick(",
        "H532 object tick callback",
    )
    wrapper_tick = _slice_between(
        render,
        "function OTK10SourceRenderWrapperTick(",
        "function OTK10SourceRenderObjectPulse(",
        "H532 wrapper tick callback",
    )
    object_pulse = _slice_between(
        render,
        "function OTK10SourceRenderObjectPulse(",
        "function OTK10SourceRenderWrapperPulse(",
        "H532 object pulse callback",
    )
    wrapper_pulse = _slice_between(
        render,
        "function OTK10SourceRenderWrapperPulse(",
        "function OTK10SourceRenderDestroyDescriptor(",
        "H532 wrapper pulse callback",
    )
    destroy = _slice_between(
        render,
        "function OTK10SourceRenderDestroyDescriptor(",
        "function OTK10SourceRenderManagerTargets(",
        "H532 deleting-destructor callback",
    )
    bind_owner = _slice_between(
        render,
        "function OTK10SourceRenderBindOwner(",
        "function OTK10SourceRenderOwnerByPointer(",
        "H532 owner method binding",
    )
    bind_context = _slice_between(
        render,
        "function OTK10SourceRenderBindContext(",
        "function OTK10SourceRenderBindOwner(",
        "H532 context method binding",
    )
    register = _slice_between(
        manager,
        "function OTK10SourceManagerRegisterProducedWrapper(",
        "function OTK10SourceManagerInvokeH209(",
        "H184 produced-wrapper registration",
    )
    bind_clock = _slice_between(
        render_production,
        "function OTK10SRPBindClock(",
        "function OTK10SRPRequireInstalled(",
        "source-render production clock input",
    )

    callback_tokens = {
        "read_closing_byte": "readClosingByte: OTK10SourceRenderReadClosingByte",
        "write_closing_byte": "writeClosingByte: OTK10SourceRenderWriteClosingByte",
        "close": "close: OTK10SourceRenderCallClose",
        "object_tick": "objectTick: OTK10SourceRenderObjectTick",
        "object_pulse": "objectPulse: OTK10SourceRenderObjectPulse",
        "wrapper_tick": "wrapperTick: OTK10SourceRenderWrapperTick",
        "wrapper_pulse": "wrapperPulse: OTK10SourceRenderWrapperPulse",
        "destroy": "destroy: OTK10SourceRenderDestroyDescriptor",
    }
    expected_checks = {
        "candidate_producer_uses_H532_descriptor_type": (
            "sourceVtable: 0x4EDEC4" in construct
            and "sourceTypeId: 0x32CA" in construct
            and 'producer: "0x41FE60->0x457E60->manager+0x04"' in construct
            and "managerId: descriptorPointer" in construct
        ),
        "candidate_producer_publishes_ordered_manager_record": (
            "OTK10SourceManagerPublishNativeWrapper(" in construct
            and "OTK10SourceRenderManagerTargets()" in construct
            and "OTK10SourceRenderClockProviders" in construct
            and "ordered.push(record)" in register
            and "OTK10F208ManagerUpdateSnapshot(" in register
        ),
        "manager_api_accepts_both_original_source_producer_tuples": (
            'producer == "0x41F340->0x4573A0->manager+0x04"' in register
            and 'producer == "0x41FE60->0x457E60->manager+0x04"' in register
        ),
        "current_render_consumer_is_only_H532_4EDEC4_type": (
            "sourceVtable: 0x4EDEC4" in construct
            and "sourceTypeId: 0x32CA" in construct
            and "sourceVtable: 0x4EDE98" not in render
            and "sourceTypeId: 0x32C8" not in render
        ),
        "candidate_wrapper_closing_byte_is_guest_plus_14": (
            "OTK10Read8(wrapperPointer + 0x14)" in render
            and "OTK10Write8(wrapperPointer + 0x14, value)" in render
        ),
        "five_F208_callbacks_and_deleting_destructor_are_present": all(
            token in targets for token in callback_tokens.values()
        ),
        "close_and_delete_remain_bound_to_owner_methods": (
            "descriptor.owner.methods.closeDescriptor(" in close_body
            and "descriptor.owner.methods.releaseDescriptor(" in destroy
            and 'OTK10SourceRenderFunction(methods, "closeDescriptor")' in bind_owner
            and 'OTK10SourceRenderFunction(methods, "releaseDescriptor")' in bind_owner
        ),
        "object_tick_matches_native_timer_field_shape": (
            "wrapperPointer + 0x18" in object_tick
            and "wrapperPointer + 0x1C" in object_tick
            and "(count + 1) & 0xffffffff" in object_tick
        ),
        "wrapper_tick_matches_native_deadline_field_shape": (
            "wrapperPointer + 0x18" in wrapper_tick
            and "wrapperPointer + 0x1C" in wrapper_tick
            and "wrapperPointer + 0x08" in wrapper_tick
            and "(now - OTK10Read32(wrapperPointer + 0x1C)) & 0xffffffff" in wrapper_tick
        ),
        "pulse_callbacks_use_bound_F208_clock": (
            "OTK10F208Now()" in object_pulse
            and "OTK10F208Now()" in wrapper_pulse
            and "OTK10SourceManagerBindClockFromGuestSelector(clockProviders" in register
            and "var now = OTK10F208Now()" in register
        ),
        "clock_binding_requires_observation_and_selected_provider": (
            "clock.observed_from" in bind_clock
            and "clock.caps_ok" in bind_clock
            and "clock.period_min" in bind_clock
            and "selector == 1 && OTK10SRPIsFunction(timeGetTime) != 1" in bind_clock
            and "selector == 0 && OTK10SRPIsFunction(getTickCount) != 1" in bind_clock
            and "OTK10SourceRenderAdapterBindClock(" in bind_clock
            and "return OTK10SourceRenderSetClockProviders(" in render_adapter
        ),
        "F208_install_and_manager_adapter_route_indices_207_to_213": (
            all(f"OTK10F208H{index}" in f208 for index in range(207, 214))
            and all(f"OTK10SourceManagerH{index}" in manager_adapter
                    for index in range(207, 214))
            and "table[\"\" + OTK10SourceManagerHandlerAddresses[j]] = wrappers[j]" in manager_adapter
        ),
        "context_and_owner_are_explicit_inputs_not_discovered_factories": (
            "ownerPointer" in bind_owner
            and "owner.methods.drawInitial" in construct
            and 'OTK10SourceRenderFunction(methods, "closeDescriptor")' in bind_owner
            and "contextPointer" in bind_context
            and "context.methods.vtable38" in construct
        ),
    }
    failed = [name for name, passed in expected_checks.items() if not passed]
    if failed:
        raise RuntimeError("current source-manager consumer contract failed: " + ",".join(failed))

    from native_contracts import cfg

    original_vtables = [
        _vtable_targets(pe, SOURCE_VTABLE_4EDE98),
        _vtable_targets(pe, SOURCE_VTABLE_4EDEC4),
    ]
    callback_fields = (
        "object_tick_virtual_1c",
        "wrapper_tick_virtual_20",
        "object_pulse_virtual_24",
        "wrapper_pulse_virtual_28",
    )
    callback_addresses = sorted({
        int(row[field], 16)
        for row in original_vtables
        for field in callback_fields
    })
    expected_addresses = [0x00402F90, 0x00402FB0, 0x00409080, 0x00420050]
    if callback_addresses != expected_addresses:
        raise RuntimeError("original source-wrapper callback targets changed")

    callback_cfg: dict[str, Any] = {}
    for address in callback_addresses:
        decoded = cfg(pe, address)
        instructions = decoded["instructions"]
        callback_cfg[f"0x{address:08X}"] = {
            "instruction_count": len(instructions),
            "instructions": [
                {key: row[key] for key in ("va", "bytes", "mnemonic", "operands")}
                for row in instructions
            ],
            "clock_import_calls": [
                row for row in decoded.get("calls", [])
                if row.get("expression") in {
                    "dword ptr [0x4ed468]", "dword ptr [0x4ed234]"
                }
            ],
        }

    def has_instruction(address: int, mnemonic: str, operands: str) -> bool:
        return any(
            row["mnemonic"] == mnemonic and row["operands"] == operands
            for row in callback_cfg[f"0x{address:08X}"]["instructions"]
        )

    callback_semantic_checks = {
        "0x402F90_object_tick_stores_first_now_and_increments_depth": (
            has_instruction(0x00402F90, "mov", "dword ptr [ecx + 0x1c], edx")
            and has_instruction(0x00402F90, "inc", "eax")
            and has_instruction(0x00402F90, "mov", "dword ptr [ecx + 0x18], eax")
        ),
        "0x402FB0_wrapper_tick_decrements_depth_and_adds_elapsed_deadline": (
            has_instruction(0x00402FB0, "dec", "eax")
            and has_instruction(0x00402FB0, "mov", "dword ptr [ecx + 0x18], eax")
            and has_instruction(0x00402FB0, "sub", "eax, edx")
            and has_instruction(0x00402FB0, "mov", "dword ptr [ecx + 8], edx")
        ),
        "0x409080_object_pulse_selects_clock_and_increments_depth": (
            has_instruction(0x00409080, "mov", "al, byte ptr [0x503869]")
            and has_instruction(0x00409080, "call", "dword ptr [0x4ed468]")
            and has_instruction(0x00409080, "call", "dword ptr [0x4ed234]")
            and has_instruction(0x00409080, "mov", "dword ptr [esi + 0x1c], eax")
            and has_instruction(0x00409080, "mov", "dword ptr [esi + 0x18], ecx")
        ),
        "0x420050_wrapper_pulse_selects_clock_and_updates_deadline": (
            has_instruction(0x00420050, "mov", "al, byte ptr [0x503869]")
            and has_instruction(0x00420050, "call", "dword ptr [0x4ed468]")
            and has_instruction(0x00420050, "call", "dword ptr [0x4ed234]")
            and has_instruction(0x00420050, "dec", "ecx")
            and has_instruction(0x00420050, "mov", "dword ptr [esi + 8], ecx")
        ),
    }
    if not all(callback_semantic_checks.values()):
        missing = [name for name, passed in callback_semantic_checks.items() if not passed]
        raise RuntimeError("original callback timer semantics changed: " + ",".join(missing))

    def evidence_pin(path: Path, schema: str) -> dict[str, Any]:
        raw = path.read_bytes()
        payload = json.loads(raw.decode("utf-8"))
        if payload.get("schema") != schema:
            raise RuntimeError(f"reused guest evidence schema changed: {path}")
        return {
            "path": path.as_posix(),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "schema": payload["schema"],
        }

    h532_guest = json.loads(H532_GUEST_EVIDENCE.read_text(encoding="utf-8"))
    manager_guest = json.loads(
        MANAGER_NONEMPTY_GUEST_EVIDENCE.read_text(encoding="utf-8")
    )
    if (h532_guest.get("component", {}).get("manager", {}).get("count_after") != 1 or
        h532_guest.get("component", {}).get("fixture_only") is not True or
        manager_guest.get("nonempty_lifecycle", {}).get("nonempty_dispatch", {}).get("manager_count_after_h209") != 3):
        raise RuntimeError("reused H532/manager guest evidence no longer matches its bounded claims")

    source_sha256 = sha256_file(source)
    if source_sha256 != EXPECTED_EXE_SHA256:
        raise ValueError("original PE SHA-256 mismatch")
    return {
        "passed": True,
        "scope": "Current G source binding plus static original-PE callback CFG; no TJS runtime, candidate startup, game or GUI execution.",
        "expected_checks": expected_checks,
        "original_callback_semantic_checks": callback_semantic_checks,
        "current_source_pins": pins,
        "original_source_identity": {
            "path": source.as_posix(),
            "sha256": source_sha256,
            "expected_sha256": EXPECTED_EXE_SHA256,
            "identity_matches": True,
        },
        "source_wrapper_vtables": original_vtables,
        "source_common_tick_pulse_cfg": callback_cfg,
        "reuse_evidence": {
            "h532_original_producer_guest": evidence_pin(
                H532_GUEST_EVIDENCE, "apeiria.ot185.source-render-object-contract/1"
            ),
            "manager_nonempty_lifecycle_guest": evidence_pin(
                MANAGER_NONEMPTY_GUEST_EVIDENCE,
                "apeiria.ot184.manager-nonempty-lifecycle-guest/1",
            ),
        },
        "candidate_binding_boundary": {
            "manager_producer_api_supports": [
                {"vtable": "0x4EDE98", "type_id": "0x32C8", "original_chain": "0x41F340->0x4573A0->manager+0x04"},
                {"vtable": "0x4EDEC4", "type_id": "0x32CA", "original_chain": "0x41FE60->0x457E60->manager+0x04"},
            ],
            "current_G_source_render_candidate": "H532 0x4EDEC4/0x32CA descriptor only",
            "0x4EDE98_candidate_factory": "not present in the pinned render-object module; product reachability is not established",
            "owner_context": "must be supplied via explicit owner/context bindings; live product class and methods remain unproven",
            "closing_byte": "candidate target reads/writes guest wrapper+0x14; no live candidate wrapper has been observed",
            "clock": "clock object is a caller input; production timeGetDevCaps observation and matching native provider are not established by these source/guest artifacts",
            "runtime": "no current OT product candidate/manifest/startup/receipt was reported by the central-runtime owner",
        },
    }


def inspect_manager_candidate_handoff() -> dict[str, Any]:
    """Verify the fixed manager bundle and its current G-source call chain.

    This is a source/integrity check only. It does not replay the old manager
    matrix, run TJS, or claim a live OT product startup.
    """
    manifest_path = MANAGER_CANDIDATE_MANIFEST
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") != "plain-file-list":
        raise RuntimeError("candidate handoff manifest is not a plain file list")

    component_pins: list[dict[str, Any]] = []
    component_text: dict[str, str] = {}
    for item in manifest.get("components", []):
        candidate = MANAGER_CANDIDATE_ROOT / item["file"]
        source = WORKSPACE_ROOT / Path(item["source_g_path"])
        candidate_hash = sha256_file(candidate)
        source_hash = sha256_file(source)
        if (candidate_hash != item["candidate_sha256"] or
                source_hash != item["source_g_sha256"] or
                candidate_hash != source_hash or
                candidate.stat().st_size != item["bytes"]):
            raise RuntimeError("candidate source blob differs from its G pin: " + item["file"])
        component_text[item["file"]] = candidate.read_text(encoding="utf-8-sig")
        component_pins.append({
            "file": item["file"],
            "bytes": candidate.stat().st_size,
            "sha256": candidate_hash,
            "source_g_sha256": source_hash,
        })

    dependency_text: dict[str, str] = {}
    dependency_pins: list[dict[str, Any]] = []
    for item in manifest.get("direct_g_dependencies", []):
        path = WORKSPACE_ROOT / Path(item["g_path"])
        digest = sha256_file(path)
        if digest != item["sha256"]:
            raise RuntimeError("candidate dependency G pin changed: " + item["g_path"])
        dependency_text[item["g_path"]] = path.read_text(encoding="utf-8-sig")
        dependency_pins.append({
            "role": item["role"],
            "g_path": item["g_path"],
            "bytes": path.stat().st_size,
            "sha256": digest,
        })

    manager_native = component_text["ot_source_manager_state_native.tjs"]
    manager_adapter = component_text["ot_source_manager_state_adapter.tjs"]
    f208_native = next(text for path, text in dependency_text.items()
                       if path.endswith("ot_family208_native.tjs"))
    motion_native = next(text for path, text in dependency_text.items()
                         if path.endswith("ot_motion_callbacks_native.tjs"))
    render_native = next(text for path, text in dependency_text.items()
                         if path.endswith("ot_source_render_objects_native.tjs"))
    render_adapter = next(text for path, text in dependency_text.items()
                          if path.endswith("ot_source_render_objects_adapter.tjs"))
    production_native = component_text["ot_source_render_production_native.tjs"]
    production_adapter = component_text["ot_source_render_production_adapter.tjs"]
    compatible_clock_block = manager_native[
        manager_native.index("function OTK10SourceManagerCompatGetTickCount()"): 
        manager_native.index("// The bounded original producer contracts are:")
    ]

    checks = {
        "candidate_is_direct_G_copy": len(component_pins) == 4,
        "manager_installs_after_F208": (
            "OTK10F208AdapterInstalled != 1" in manager_adapter and
            "OTK10SourceManagerInitializeOriginalEmpty();" in manager_adapter
        ),
        "manager_publishes_H532_producer_tuple": (
            "0x41FE60->0x457E60->manager+0x04" in manager_native and
            "nativeVtable == 0x4EDEC4" in manager_native and
            "nativeTypeId = 0x32CA" in manager_native
        ),
        "source_H532_factory_publishes_to_manager": (
            "OTK10SourceManagerPublishNativeWrapper(" in render_native and
            "OTK10SourceRenderManagerTargets()" in render_native and
            "OTK10SourceManagerOwnerDestroyAll(" in render_native
        ),
        "production_adapter_exposes_clock_create_and_destroy": all(
            token in production_adapter for token in (
                "function OTK10SourceRenderProductionAdapterBindClock(",
                "function OTK10SourceRenderProductionAdapterCreate(",
                "function OTK10SourceRenderProductionAdapterDestroyAll(",
            )
        ),
        "motion_callbacks_are_the_required_existing_dependency": (
            'OTK10MotionCallbacksVersion = "ot-motion-callbacks/1"' in motion_native and
            'OTK10MotionCallbacksVersion != "ot-motion-callbacks/1"' in production_native
        ),
        "render_adapter_installs_actual_layer_target": (
            "OTK10SourceRenderAdapterCreateLayerTarget(" in render_adapter and
            "OTK10SourceRenderCreateLayerTarget(" in render_adapter
        ),
        "five_timer_and_close_targets_are_real_functions": all(
            token in render_native for token in (
                "readClosingByte: OTK10SourceRenderReadClosingByte",
                "writeClosingByte: OTK10SourceRenderWriteClosingByte",
                "close: OTK10SourceRenderCallClose",
                "objectTick: OTK10SourceRenderObjectTick",
                "objectPulse: OTK10SourceRenderObjectPulse",
                "wrapperTick: OTK10SourceRenderWrapperTick",
                "wrapperPulse: OTK10SourceRenderWrapperPulse",
                "destroy: OTK10SourceRenderDestroyDescriptor",
            )
        ),
        "selector_uses_same_guest_global_as_F208": (
            "OTK10F208_TICK_MODE_GLOBAL = 0x503869" in f208_native and
            "OTK10SourceRenderProductionSelectorCell = 0x503869" in production_native
        ),
        "production_clock_requires_real_observation_and_selected_provider": all(
            token in production_native for token in (
                "clock.observed_from",
                "clock.caps_ok",
                "clock.period_min",
                "selector == 1 && OTK10SRPIsFunction(timeGetTime) != 1",
                "selector == 0 && OTK10SRPIsFunction(getTickCount) != 1",
                "OTK10SourceRenderAdapterBindClock(",
            )
        ),
        "owner_close_release_methods_are_bound_by_candidate_factory": all(
            token in production_native for token in (
                "closeDescriptor: OTK10SRPOwnerClose",
                "releaseDescriptor: OTK10SRPOwnerRelease",
                "OTK10SourceRenderAdapterBindOwner(",
                "OTK10SourceRenderAdapterBindContext(",
            )
        ),
        "production_compatible_clock_binds_manager_provider_and_render_adapter": all(
            token in production_native for token in (
                "function OTK10SRPBindCompatibleClock(source)",
                "OTK10SRPEnsureSelectorCell(0)",
                "OTK10SourceManagerAdapterBindTargetCompatibleClock(",
                "OTK10SourceRenderAdapterBindClock(",
                "profile.providers",
                "caps_ok: null",
                "period_min: null",
                'physical_winmm_observation: "not-queried"',
            )
        ),
        "production_adapter_exports_and_reports_compatible_clock_profile": all(
            token in production_adapter for token in (
                "function OTK10SourceRenderProductionAdapterBindCompatibleClock(source)",
                "OTK10SRPBindCompatibleClock(",
                "target-compatible:System.getTickCount/u32-ms;physical-winmm=not-queried",
            )
        ),
        "target_clock_samples_existing_TJS_service_each_call": all(
            token in compatible_clock_block for token in (
                "systemObject.getTickCount",
                "return tick;",
                "OTK10SourceManagerTargetCompatibleClockProviders",
            )
        ),
        "target_clock_normalizes_source_u32_millisecond_domain": (
            "tick = tick % 4294967296;" in compatible_clock_block and
            "if (tick < 0) tick += 4294967296;" in compatible_clock_block
        ),
        "target_clock_service_already_used_by_production_retarget": (
            "System.getTickCount();" in production_native
        ),
        "target_clock_mode1_fails_typed_without_fake_caps": (
            "TARGET_CLOCK_PROFILE_UNSUPPORTED:timeGetTime" in compatible_clock_block and
            "caps_ok" not in compatible_clock_block and
            "timeGetDevCaps" not in compatible_clock_block
        ),
        "target_clock_binds_same_F208_provider_after_selector_cell_is_ready": all(
            token in compatible_clock_block for token in (
                "OTK10Read8(OTK10F208_TICK_MODE_GLOBAL)",
                "selector != 0",
                "OTK10SourceManagerBindObservedClockSelector(",
                "providers.GetTickCount",
            )
        ),
        "clock_compatibility_API_is_exported_by_manager_adapter": all(
            token in manager_adapter for token in (
                "OTK10SourceManagerAdapterBindTargetCompatibleClock(source)",
                "OTK10SourceManagerAdapterTargetCompatibleClockProviders()",
                "OTK10SourceManagerBindTargetCompatibleClock(source)",
            )
        ),
    }
    if not all(checks.values()):
        failed = [name for name, passed in checks.items() if not passed]
        raise RuntimeError("manager candidate source chain incomplete: " + ",".join(failed))

    return {
        "passed": True,
        "scope": "Candidate copy integrity and static source API chain only; no old PE matrix, TJS runtime, candidate startup, OT route, game, GUI or AV execution.",
        "manifest_path": manifest_path.as_posix(),
        "manifest_sha256": sha256_file(manifest_path),
        "component_pins": component_pins,
        "dependency_pins": dependency_pins,
        "source_chain_checks": checks,
        "product_runtime": "not established: central-runtime owner reports no current OT recipe/manifest/startup/receipt; real scene Layer request and host clock observation remain inputs",
        "clock_boundary": "manager now exports a live System.getTickCount target profile for the source selector-0 branch: per-call sample, u32 milliseconds, guest selector 0x503869, F208 provider binding; selector-1 timeGetTime/WinMM remains an explicit physical-input gap",
        "timer_boundary": "tick/pulse callbacks affect wrapper timer fields only; no owner render/image/frame advance is attributed here",
    }


def run_real_constructor_and_empty_family(pe, runtime: Path) -> dict[str, Any]:
    runtime = runtime.resolve(strict=True)
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    from lucifen_cdecl_probe import invoke_cdecl
    from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EBP,
        UC_X86_REG_EIP,
        UC_X86_REG_ESI,
        UC_X86_REG_ESP,
    )

    runtime, uc, abi = new_guest(pe, runtime)
    uc.mem_write(APP_BASE, bytes(APP_SIZE))
    uc.mem_write(STACK_POINTER - 0x1000, bytes(0x2000))
    writes: list[dict[str, Any]] = []
    allocator_calls: list[dict[str, Any]] = []
    allocation_index = 0
    stop_phase = {"name": "constructor", "seen": False}

    def on_memory_write(_uc, access, address, size, value, _user_data):
        if APP_BASE <= address < APP_BASE + APP_SIZE or address == MANAGER_GLOBAL:
            writes.append(
                {
                    "phase": stop_phase["name"],
                    "address": f"0x{address:08X}",
                    "size": size,
                    "value": f"0x{value & ((1 << (size * 8)) - 1):0{size * 2}X}",
                }
            )

    def on_code(_uc, address, _size, _user_data):
        nonlocal allocation_index
        if address == ALLOCATOR:
            sp = _uc.reg_read(UC_X86_REG_ESP)
            return_address = u32(_uc, sp)
            requested = u32(_uc, sp + 4)
            if requested != ALLOC_SIZE or allocation_index >= len(ALLOC_BASES):
                raise RuntimeError(
                    f"unexpected source constructor allocation size={requested}"
                )
            result = ALLOC_BASES[allocation_index]
            allocation_index += 1
            _uc.mem_write(result, bytes(ALLOC_SIZE))
            allocator_calls.append(
                {
                    "guest_allocator": f"0x{ALLOCATOR:08X}",
                    "size": requested,
                    "harness_returned_memory": f"0x{result:08X}",
                    "scope": "guest harness allocation only; constructor code remains original",
                }
            )
            # The real caller uses cdecl for this internal allocator and removes
            # the 12-byte size argument at 0x47D6C2.
            _uc.reg_write(UC_X86_REG_EAX, result)
            _uc.reg_write(UC_X86_REG_ESP, sp + 4)
            _uc.reg_write(UC_X86_REG_EIP, return_address)
            return
        if stop_phase["name"] == "constructor" and address == CTOR_MANAGER_VTABLE_DONE:
            stop_phase["seen"] = True
            _uc.emu_stop()
            return
        if stop_phase["name"] == "global_bind" and address == GLOBAL_BIND_DONE:
            stop_phase["seen"] = True
            _uc.emu_stop()

    uc.hook_add(UC_HOOK_MEM_WRITE, on_memory_write)
    uc.hook_add(UC_HOOK_CODE, on_code)

    # Execute the original OT application constructor slice that constructs
    # both manager list members and writes the 0x4EDD34 vtables. The list
    # constructor at 0x47D6B0 and its field writes execute as guest code.
    uc.reg_write(UC_X86_REG_ESI, APP_BASE)
    uc.reg_write(UC_X86_REG_ESP, STACK_POINTER)
    uc.reg_write(UC_X86_REG_EIP, CTOR_START)
    uc.emu_start(CTOR_START, 0, timeout=2_000_000, count=20_000)
    if not stop_phase["seen"]:
        raise RuntimeError("original application manager constructor slice did not reach 0x411ACB")
    manager = APP_BASE + MANAGER_BASE_OFFSET
    head = u32(uc, manager + 8)
    ctor_state = {
        "source_sequence": {
            "application_constructor_guest_start": f"0x{CTOR_START:08X}",
            "manager_list_member_constructor": f"0x{LIST_MEMBER_CTOR:08X}",
            "manager_vtable_write_completed_at": f"0x{CTOR_MANAGER_VTABLE_DONE:08X}",
            "manager_base_relative_to_application_object": f"+0x{MANAGER_BASE_OFFSET:X}",
            "note": "Stack-local marker byte is harness-seeded; its meaning is not used as manager state.",
        },
        "constructor_allocations": allocator_calls,
        "manager_subobject": {
            "guest_address": f"0x{manager:08X}",
            "vtable": f"0x{u32(uc, manager):08X}",
            "head_pointer": f"0x{head:08X}",
            "head_next": f"0x{u32(uc, head):08X}",
            "head_previous": f"0x{u32(uc, head + 4):08X}",
            "count": u32(uc, manager + 0x0C),
            "empty_self_linked_sentinel": (
                head != 0
                and u32(uc, head) == head
                and u32(uc, head + 4) == head
                and u32(uc, manager + 0x0C) == 0
            ),
        },
        "guest_memory_writes": writes,
        "thread_abi": {
            "teb_base": f"0x{abi['teb_base']:08X}",
            "gdt_base": f"0x{abi['gdt_base']:08X}",
            "fs_selector": f"0x{abi['fs_selector']:04X}",
            "flat_data_selector": f"0x{abi['flat_data_selector']:04X}",
        },
    }
    if not ctor_state["manager_subobject"]["empty_self_linked_sentinel"]:
        raise RuntimeError("original constructor did not produce the expected empty sentinel list")
    if u32(uc, manager) != MANAGER_VTABLE:
        raise RuntimeError("original constructor manager vtable does not match 0x4EDD34")

    # Execute the original application-global binding sequence, not a harness
    # store, so [0x503214] points at the constructed 0x19B8 manager subobject.
    stop_phase.update(name="global_bind", seen=False)
    uc.reg_write(UC_X86_REG_ESI, APP_BASE)
    uc.reg_write(UC_X86_REG_ESP, STACK_POINTER)
    uc.reg_write(UC_X86_REG_EIP, GLOBAL_BIND_START)
    uc.emu_start(GLOBAL_BIND_START, 0, timeout=2_000_000, count=2_000)
    if not stop_phase["seen"] or u32(uc, MANAGER_GLOBAL) != manager:
        raise RuntimeError("original source global bind did not publish manager 0x503214")
    ctor_state["published_manager_global"] = {
        "address": f"0x{MANAGER_GLOBAL:08X}",
        "value": f"0x{u32(uc, MANAGER_GLOBAL):08X}",
        "assignment_guest_start": f"0x{GLOBAL_BIND_START:08X}",
        "assignment_completed_before": f"0x{GLOBAL_BIND_DONE:08X}",
    }

    frame = SCRATCH_BASE + 0x1000
    id_cell = SCRATCH_BASE + 0x1010
    stub_tick = b"\xB8" + struct.pack("<I", API_TICK_VALUE) + b"\xC3"
    stub_timeget = b"\xB8" + struct.pack("<I", API_TIMEGET_VALUE) + b"\xC3"
    uc.mem_write(API_STUB_GETTICKCOUNT, stub_tick)
    uc.mem_write(API_STUB_TIMEGETTIME, stub_timeget)
    original_iat = {
        "GetTickCount": f"0x{u32(uc, GETTICKCOUNT_IAT):08X}",
        "timeGetTime": f"0x{u32(uc, TIMEGETTIME_IAT):08X}",
    }
    uc.mem_write(GETTICKCOUNT_IAT, struct.pack("<I", API_STUB_GETTICKCOUNT))
    uc.mem_write(TIMEGETTIME_IAT, struct.pack("<I", API_STUB_TIMEGETTIME))
    clock_calls = {"GetTickCount": 0, "timeGetTime": 0}

    def on_api_stub(_uc, address, _size, _user_data):
        if address == API_STUB_GETTICKCOUNT:
            clock_calls["GetTickCount"] += 1
        elif address == API_STUB_TIMEGETTIME:
            clock_calls["timeGetTime"] += 1

    uc.hook_add(UC_HOOK_CODE, on_api_stub)
    if u8(uc, CLOCK_SELECTOR) != 0:
        raise RuntimeError("mapped PE initial clock selector is not zero")

    from lucifen_cdecl_probe import invoke_cdecl

    cases: list[dict[str, Any]] = []

    def run_handler(index: int, value: int, slot: bool = False) -> None:
        if slot:
            uc.mem_write(id_cell, struct.pack("<I", value))
            uc.mem_write(frame, struct.pack("<I", id_cell))
            frame_input = f"slot@0x{id_cell:08X}={value & 0xFFFFFFFF}"
        else:
            uc.mem_write(frame, struct.pack("<I", value & 0xFFFFFFFF))
            frame_input = f"u32={value & 0xFFFFFFFF}"
        before_calls = dict(clock_calls)
        eax = invoke_cdecl(uc, HANDLERS[index], [frame])
        cases.append(
            {
                "index": index,
                "handler_va": f"0x{HANDLERS[index]:08X}",
                "input": frame_input,
                "eax_u32": eax & 0xFFFFFFFF,
                "clock_api_calls": {
                    name: clock_calls[name] - before_calls[name]
                    for name in clock_calls
                },
                "caller_slot_after_u32": u32(uc, id_cell) if slot else None,
            }
        )

    run_handler(207, 0)
    run_handler(208, 0, slot=True)
    run_handler(209, 0)
    run_handler(210, 0)
    run_handler(211, 0xFFFFFFFF)
    run_handler(212, 0)
    run_handler(213, 0xFFFFFFFF)

    expected_eax = {207: 0, 208: 0, 209: 0, 210: 0, 211: 0, 212: 0, 213: 0}
    for case in cases:
        if case["eax_u32"] != expected_eax[case["index"]]:
            raise RuntimeError(f"native handler {case['index']} returned unexpected EAX")
    if cases[1]["caller_slot_after_u32"] != 0:
        raise RuntimeError("native h208 did not clear the caller ID slot before the empty manager lookup")
    if clock_calls != {"GetTickCount": 4, "timeGetTime": 0}:
        raise RuntimeError(f"zero-selector manager methods used unexpected clock imports: {clock_calls}")
    return runtime, {
        "constructor": ctor_state,
        "family_207_213_empty_manager_guest_calls": {
            "passed": len(cases),
            "total": len(HANDLERS),
            "native_handlers": cases,
            "clock_selector_initial_bss": u8(uc, CLOCK_SELECTOR),
            "guest_import_bindings": {
                "original_iat_values_before_harness_stubs": original_iat,
                "GetTickCount": f"0x{API_STUB_GETTICKCOUNT:08X}",
                "timeGetTime": f"0x{API_STUB_TIMEGETTIME:08X}",
                "returned_values": {
                    "GetTickCount": API_TICK_VALUE,
                    "timeGetTime": API_TIMEGET_VALUE,
                },
            },
            "observed_clock_calls": clock_calls,
            "callbacks_entered": 0,
            "scope": "Actual PE manager constructor/global binding and actual 207..213 native handlers over its real empty sentinel. No wrapper or virtual target was fabricated.",
        },
        "uc": uc,
    }


def run_clock_selector_branches(pe, runtime: Path) -> list[dict[str, Any]]:
    runtime = runtime.resolve(strict=True)
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EIP,
        UC_X86_REG_ESP,
    )

    branches = []
    cases = ((1, 1, "caps-error"), (0, 1, "period-available"),
             (0, 10, "minimum-period-at-threshold"))
    for result, minimum_period, label in cases:
        runtime, uc, _abi = new_guest(pe, runtime)
        uc.mem_write(STACK_POINTER, struct.pack("<I", STOP_SENTINEL))
        uc.reg_write(UC_X86_REG_ESP, STACK_POINTER)
        uc.mem_write(0x00503868, b"\0")
        uc.mem_write(CLOCK_SELECTOR, b"\0")
        uc.mem_write(0x00503860, bytes(8))
        caps_stub = APP_BASE + 0x8200
        begin_stub = APP_BASE + 0x8210
        uc.mem_write(TIMEGETCAPS_IAT, struct.pack("<I", caps_stub))
        uc.mem_write(TIMEBEGINPERIOD_IAT, struct.pack("<I", begin_stub))
        observed = {"timeGetDevCaps": None, "timeBeginPeriod": None}

        def on_code(_uc, address, _size, _user_data):
            if address == caps_stub:
                sp = _uc.reg_read(UC_X86_REG_ESP)
                structure = u32(_uc, sp + 4)
                size = u32(_uc, sp + 8)
                if size != 8:
                    raise RuntimeError("timeGetDevCaps source size changed")
                _uc.mem_write(
                    structure,
                    struct.pack("<II", minimum_period, 1000),
                )
                observed["timeGetDevCaps"] = {
                    "result": result,
                    "structure": f"0x{structure:08X}",
                    "size": size,
                    "wPeriodMin": minimum_period,
                }
                _uc.reg_write(UC_X86_REG_EAX, result)
                # Imported WINAPI returns with the two source arguments.
                _uc.reg_write(UC_X86_REG_ESP, sp + 12)
                _uc.reg_write(UC_X86_REG_EIP, u32(_uc, sp))
            elif address == begin_stub:
                sp = _uc.reg_read(UC_X86_REG_ESP)
                observed["timeBeginPeriod"] = {
                    "argument_u32": u32(_uc, sp + 4),
                    "stub_result": 0,
                }
                _uc.reg_write(UC_X86_REG_EAX, 0)
                _uc.reg_write(UC_X86_REG_ESP, sp + 8)
                _uc.reg_write(UC_X86_REG_EIP, u32(_uc, sp))

        uc.hook_add(UC_HOOK_CODE, on_code)
        uc.emu_start(CLOCK_INIT, STOP_SENTINEL, timeout=2_000_000, count=2_000)
        if uc.reg_read(UC_X86_REG_EIP) != STOP_SENTINEL:
            raise RuntimeError("clock selector initializer did not return")
        selector = u8(uc, CLOCK_SELECTOR)
        expected = 1 if result == 0 and minimum_period < 10 else 0
        if selector != expected:
            raise RuntimeError(
                f"clock-init case {label} selected mode {selector}; expected {expected}"
            )
        expected_begin_calls = 1 if expected == 1 else 0
        if (observed["timeBeginPeriod"] is not None) != bool(expected_begin_calls):
            raise RuntimeError("timeBeginPeriod branch did not match source selector")
        if expected_begin_calls and observed["timeBeginPeriod"]["argument_u32"] != minimum_period:
            raise RuntimeError("timeBeginPeriod argument differs from source caps")
        branches.append(
            {
                "case": label,
                "guest_function": f"0x{CLOCK_INIT:08X}",
                "host_import_result_injected": result,
                "wPeriodMin_injected": minimum_period,
                "api_calls": observed,
                "selector_0x503869": selector,
                "selected_clock": "timeGetTime" if selector else "GetTickCount",
                "guest_execution_returned": True,
                "interpretation": "Original source initializer executed; injected WinMM results select a controlled branch and do not identify the production selector.",
            }
        )
    return branches


def _disasm_rows(pe, start: int, stop: int) -> list[dict[str, Any]]:
    import capstone

    offset = pe.rva_to_off(start - pe.image_base)
    if offset is None or stop <= start:
        raise ValueError(f"unmapped instruction range: {start:#x}..{stop:#x}")
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    rows = []
    for ins in md.disasm(pe.data[offset:offset + stop - start], start):
        rows.append(
            {
                "va": f"0x{ins.address:08X}",
                "bytes": ins.bytes.hex(),
                "mnemonic": ins.mnemonic,
                "operands": ins.op_str,
            }
        )
    return rows


def _vtable_targets(pe, address: int, slots: int = 11) -> dict[str, Any]:
    offset = pe.rva_to_off(address - pe.image_base)
    if offset is None or offset + slots * 4 > len(pe.data):
        raise ValueError(f"unmapped vtable: {address:#x}")
    values = struct.unpack_from("<" + "I" * slots, pe.data, offset)
    type_id = None
    type_id_va = values[1]
    type_id_offset = pe.rva_to_off(type_id_va - pe.image_base)
    if type_id_offset is not None and pe.data[type_id_offset] == 0xB8:
        type_id = struct.unpack_from("<I", pe.data, type_id_offset + 1)[0]
    return {
        "address": f"0x{address:08X}",
        "slot_1": f"0x{values[1]:08X}",
        "source_type_id_constant": None if type_id is None else f"0x{type_id:08X}",
        "close_virtual": f"0x{values[3]:08X}",
        "object_tick_virtual_1c": f"0x{values[7]:08X}",
        "wrapper_tick_virtual_20": f"0x{values[8]:08X}",
        "object_pulse_virtual_24": f"0x{values[9]:08X}",
        "wrapper_pulse_virtual_28": f"0x{values[10]:08X}",
    }


def inspect_manager_frame_update_contract(pe) -> dict[str, Any]:
    """Close the manager pump and current 32C9/32CA callbacks statically."""
    manager_vtable_bytes = pe.read_rva(MANAGER_VTABLE - pe.image_base, 13 * 4)
    if manager_vtable_bytes is None:
        raise RuntimeError("original manager vtable is unmapped")
    manager_vtable = struct.unpack("<13I", manager_vtable_bytes)
    h531_vtable = _vtable_targets(pe, SOURCE_VTABLE_H531, slots=12)
    h531_vtable_bytes = pe.read_rva(
        SOURCE_VTABLE_H531 - pe.image_base, 12 * 4)
    if h531_vtable_bytes is None:
        raise RuntimeError("H531 context vtable is unmapped")
    h531_vtable_words = struct.unpack("<12I", h531_vtable_bytes)

    manager_constructor = _disasm_rows(pe, 0x00411AA5, 0x00411AD1)
    global_bind = _disasm_rows(pe, 0x0041356E, 0x00413586)
    app_frame = _disasm_rows(pe, APP_MANAGER_FRAME_SAMPLE,
                             APP_MANAGER_FRAME_CALL + 3)
    manager_update = _disasm_rows(pe, MANAGER_UPDATE_NATIVE_30,
                                  0x0047E42F)
    h531_bind = _disasm_rows(pe, 0x0045791D, 0x0045792B)
    h531_update = _disasm_rows(pe, H531_UPDATE, 0x00457584)
    h532_update = _disasm_rows(pe, H532_UPDATE, 0x00457E48)
    h532_resolve = _disasm_rows(pe, H532_RESOLVE_SAMPLE, 0x004812D0)
    h532_close_slot = _disasm_rows(pe, CLOSE_TARGET_4EDEC4,
                                   CLOSE_TARGET_4EDEC4 + 5)
    h209_close = _disasm_rows(pe, MANAGER_REMOVE_ALL, 0x0047E021)

    def at(rows: list[dict[str, Any]], va: int) -> dict[str, Any]:
        wanted = f"0x{va:08X}"
        for row in rows:
            if row["va"] == wanted:
                return row
        raise RuntimeError(f"source instruction not found at {wanted}")

    checks = {
        "constructor_child_manager_vtable": at(manager_constructor, 0x00411AC5),
        "global_bind_manager_slot": at(global_bind, 0x0041357F),
        "frame_reads_selector": at(app_frame, 0x00401267),
        "frame_manager_argument": at(app_frame, 0x00401282),
        "frame_calls_manager_plus30": at(app_frame, APP_MANAGER_FRAME_CALL),
        "manager_calls_member_plus8": at(manager_update, 0x0047E3B5),
        "h531_manager_add_uses_plus4": at(h531_bind, 0x00457927),
        "32ca_context_gate_call": at(h532_update, 0x00457DED),
        "32ca_gate_false_finalize": at(h532_update, 0x00457DF6),
        "32ca_context_selector_out_call": at(h532_update, 0x00457E12),
        "32ca_owner_scale_read": at(h532_update, 0x00457E1C),
        "32ca_sample_resolution_call": at(h532_update, 0x00457E27),
        "32ca_changed_sample_projection_call": at(h532_update, 0x00457E38),
        "32ca_helper_mode_byte": at(h532_resolve, 0x00481230),
        "32ca_helper_selector_count": at(h532_resolve, 0x00481240),
        "32ca_helper_byte_table": at(h532_resolve, 0x00481256),
        "32ca_helper_word_table": at(h532_resolve, 0x00481279),
        "32ca_helper_scale_divisor": at(h532_resolve, 0x0048128F),
        "32ca_helper_zero_scale_shift": at(h532_resolve, 0x004812B0),
        "32ca_close_slot_jumps_finalize": at(h532_close_slot, CLOSE_TARGET_4EDEC4),
    }
    expected_operands = {
        "constructor_child_manager_vtable": "[esi + 0x19b8]",
        "global_bind_manager_slot": "[0x503214]",
        "frame_reads_selector": "[0x503869]",
        "frame_manager_argument": "eax",
        "frame_calls_manager_plus30": "[edx + 0x30]",
        "manager_calls_member_plus8": "[edx + 8]",
        "h531_manager_add_uses_plus4": "[edx + 4]",
        "32ca_context_gate_call": "[eax + 0x38]",
        "32ca_gate_false_finalize": "0x457f50",
        "32ca_context_selector_out_call": "[edx + 0x38]",
        "32ca_owner_scale_read": "[ecx + 0x88]",
        "32ca_sample_resolution_call": "0x481230",
        "32ca_changed_sample_projection_call": "0x458100",
        "32ca_helper_mode_byte": "[ecx + 0x4a]",
        "32ca_helper_selector_count": "[ecx + 0x44]",
        "32ca_helper_byte_table": "[edx + eax]",
        "32ca_helper_word_table": "[edx + eax]",
        "32ca_helper_scale_divisor": "[ecx + 0x4c]",
        "32ca_helper_zero_scale_shift": "eax, 7",
        "32ca_close_slot_jumps_finalize": "0x457f50",
    }
    for name, fragment in expected_operands.items():
        if fragment not in checks[name]["operands"]:
            raise RuntimeError(f"original H531 update chain differs: {name}")

    if manager_vtable[1] != MANAGER_ADD or \
       manager_vtable[11] != MANAGER_UPDATE_NATIVE_2C or \
       manager_vtable[12] != MANAGER_UPDATE_NATIVE_30:
        raise RuntimeError("original manager vtable registration/update slots differ")
    if h531_vtable["source_type_id_constant"] != "0x000032C9" or \
       h531_vtable_words[2] != H531_UPDATE:
        raise RuntimeError("H531 source type or +0x08 update slot differs")
    if h531_vtable_words[3] != H531_DRAW:
        raise RuntimeError("H531 source +0x0C draw slot differs")
    h532_vtable_bytes = pe.read_rva(
        SOURCE_VTABLE_4EDEC4 - pe.image_base, 12 * 4)
    if h532_vtable_bytes is None:
        raise RuntimeError("H532 descriptor vtable is unmapped")
    h532_vtable_words = struct.unpack("<12I", h532_vtable_bytes)
    h532_type = _vtable_targets(pe, SOURCE_VTABLE_4EDEC4, slots=12)
    if (h532_type["source_type_id_constant"] != "0x000032CA" or
            h532_vtable_words[2] != H532_UPDATE or
            h532_vtable_words[3] != CLOSE_TARGET_4EDEC4):
        raise RuntimeError("H532 32CA +8/update or +0C/close source vtable differs")
    if "byte ptr [eax + 0x14]" not in " ".join(
            row["operands"] for row in h209_close) or \
       "[edx + 0xc]" not in " ".join(
            row["operands"] for row in h209_close):
        raise RuntimeError("H209 does not retain closing-byte-before-+0x0C order")

    native = NATIVE_TJS.read_text(encoding="utf-8")
    adapter = ADAPTER_TJS.read_text(encoding="utf-8")
    render_native = SOURCE_RENDER_NATIVE_TJS.read_text(encoding="utf-8")
    render_production_native = SOURCE_RENDER_PRODUCTION_NATIVE_TJS.read_text(
        encoding="utf-8")
    required_native = (
        "0x41FD60->0x4574F0->0x4576D0->[0x503214].manager+0x04",
        "nativeVtable == 0x4EE688",
        "nativeTypeId = 0x32C9",
        "nativeUpdateEntry = 0x457560",
        "function OTK10SourceManagerUpdateNative30(sample, source)",
        "function OTK10SourceManagerResolve32CASample(context, selector, ownerScale)",
        "function OTK10SourceManagerReadU16(address)",
        "return OTK10Read8(address) | (OTK10Read8(address + 1) << 8)",
        "function OTK10SourceManagerUpdateMember(wrapper, now, record)",
        "function OTK10SourceManagerReadContextSelector32CA(wrapper, context,",
        "function OTK10SourceManagerUpdate32CA(wrapper, now, record)",
        'record.source_targets, "update32C9"',
        'record.source_targets, "contextGate32CA"',
        'record.source_targets, "contextSelector32CA"',
        'record.source_targets, "project32CA"',
        'var selectorOutCell = %[value: wrapper]',
        'selectorTarget(context, selectorOutCell, record)',
        'return OTK10SourceManagerU32(selectorOutCell.value,',
        'OTK10Read8(context + 0x4A)',
        'OTK10Read32(context + 0x44)',
        'OTK10Read16(context + 0x4C)',
        'OTK10Read8(context + 0x50 + selector)',
        'OTK10Read16(context + 0x50 + selector * 2)',
        'OTK10Read32(owner + 0x88)',
        'OTK10Write32(wrapper + 0x28, sample)',
        'Math.abs(byteValue - 0x80)',
        'Math.floor(magnitude / 0x80)',
        'var product = (magnitude * ownerScale) % 4294967296',
        'scaled < ownerScale ? scaled : ownerScale - 1',
        '"OTK10_SOURCE_MANAGER_UPDATE_TYPE_UNSUPPORTED:"',
        "OTK10Read32(wrapper + 0x18)",
        "OTK10Write32(wrapper + 0x08, nextDeadline)",
        "OTK10SourceManagerRemoveOrderedRecord(record, source)",
        "record.source_targets.objectTick(record.id, wrapper, now)",
        "record.source_targets.objectPulse(record.id, wrapper, now)",
        "record.source_targets.wrapperTick(wrapper, record.id, now)",
        "record.source_targets.wrapperPulse(wrapper, record.id, now)",
    )
    missing_native = [token for token in required_native if token not in native]
    if missing_native:
        raise RuntimeError("manager frame-update contract missing: " +
                           ",".join(missing_native))
    if ("index == 4 || index == 6" not in adapter or
        "OTK10SourceManagerInvokeSourceTypeFilter" not in adapter or
        "OTK10SourceManagerAdapterUpdateNative30" not in adapter):
        raise RuntimeError("adapter lacks H211/H213 type filters or +0x30 pump ABI")

    # The current H532 factory can bind a real context selector bridge, but the
    # legal source profile remains external and changed-sample Layer projection
    # is still absent. The manager must reject an unwritten selector cell and
    # keep a typed gap for an unbound projection target.
    renderer_targets = _slice_between(
        render_native,
        "function OTK10SourceRenderManagerTargets()",
        "function OTK10SourceRenderSetClockProviders(",
        "current H532 target set",
    )
    required_32ca_targets = (
        "contextGate32CA", "contextSelector32CA", "project32CA",
    )
    present_32ca_targets = {
        name: bool(re.search(r"\b" + re.escape(name) + r"\s*:", renderer_targets))
        for name in required_32ca_targets
    }
    context_gate = _slice_between(
        render_production_native,
        "function OTK10SRPContextGate(",
        "function OTK10SRPRetarget(",
        "current H532 renderer context gate",
    )
    existing_context_gate = {
        "function": "OTK10SRPContextGate(context, first, second, contextRow)",
        "present": True,
        "currently_exported_as_manager_target": present_32ca_targets["contextGate32CA"],
        "checks_published_or_prepared": "row.state != \"published\" && row.state != \"prepared\"" in context_gate,
        "checks_context_active": "OTK10Read8(row.context + 0x4A)" in context_gate,
        "checks_owner_identity": "OTK10Read32(row.context + 0x20)" in context_gate,
        "checks_live_layer_metrics": "OTK10SourceRenderTargetMetrics(row.target)" in context_gate,
        "selector_out_value": False,
    }
    render_path = SOURCE_RENDER_NATIVE_TJS
    manager_path = NATIVE_TJS

    return {
        "passed": True,
        "scope": "Static original-PE call/vtable check plus current G manager contract; no TJS, product, or GUI runtime execution.",
        "original_pe_sha256": EXPECTED_EXE_SHA256,
        "current_source_pins": {
            "manager_native": {"path": manager_path.as_posix(),
                                "sha256": sha256_file(manager_path),
                                "bytes": manager_path.stat().st_size},
            "manager_adapter": {"path": ADAPTER_TJS.as_posix(),
                                "sha256": sha256_file(ADAPTER_TJS),
                                "bytes": ADAPTER_TJS.stat().st_size},
            "render_objects_native": {"path": render_path.as_posix(),
                                      "sha256": sha256_file(render_path),
                                      "bytes": render_path.stat().st_size},
            "render_production_native": {
                "path": SOURCE_RENDER_PRODUCTION_NATIVE_TJS.as_posix(),
                "sha256": sha256_file(SOURCE_RENDER_PRODUCTION_NATIVE_TJS),
                "bytes": SOURCE_RENDER_PRODUCTION_NATIVE_TJS.stat().st_size},
        },
        "source_owner_identity": {
            "application_child_offset": "0x19B8",
            "published_global": f"0x{MANAGER_GLOBAL:08X}",
            "manager_vtable": f"0x{MANAGER_VTABLE:08X}",
            "constructor_rows": manager_constructor,
            "global_bind_rows": global_bind,
        },
        "original_frame_update": {
            "selector": f"0x{CLOCK_SELECTOR:08X}",
            "sample_and_manager_call_rows": app_frame,
            "app_frame_calls_manager_slot": "+0x30 (0x47E360) with its current frame sample",
        },
        "manager_vtable_update_slots": {
            "add_plus04": f"0x{manager_vtable[1]:08X}",
            "time_variant_plus2C": f"0x{manager_vtable[11]:08X}",
            "app_frame_plus30": f"0x{manager_vtable[12]:08X}",
            "plus30_rows": manager_update,
            "semantics": "unsigned due test; +0x18 nonzero suppresses; due/open member receives its vtable+0x08 update(sample); return or repeat exhaustion deletes via +0x00; +0x0C interval advances or coalesces to sample+interval.",
        },
        "h531_context": {
            "producer_handler": f"0x{H531_HANDLER:08X}",
            "constructor": f"0x{H531_CTOR:08X}",
            "bind": f"0x{H531_BIND:08X}",
            "manager_add_rows": h531_bind,
            "vtable": h531_vtable,
            "vtable_entries": [
                {"slot_offset": f"+0x{i * 4:02X}",
                 "target": f"0x{target:08X}"}
                for i, target in enumerate(h531_vtable_words)
            ],
            "update_entry": f"0x{H531_UPDATE:08X}",
            "draw_entry": f"0x{H531_DRAW:08X}",
            "update_entry_rows": h531_update,
        },
        "h209": {
            "manager_rows": h209_close,
            "semantics": "type-ID match sets +0x14 before invoking +0x0C; for H531 that target is draw, not the frame update.",
        },
        "target_manager_source_contract": {
            "H531_source_tuple_registered": True,
            "H211_H213_use_temporary_source_type_id_view": True,
            "tick_targets_keep_native_self_id": True,
            "app_frame_abi": "OTK10SourceManagerAdapterUpdateNative30(sample, source)",
            "required_real_member_callback": "source_targets.managerUpdate(wrapper, sample, record)",
            "manager_update_callback_in_current_G_render_targets": (
                "managerUpdate:" in render_native
            ),
            "missing_callback_behavior": "The +0x30 pump requires managerUpdate at invocation and throws a typed target-unbound error; no timer/callback stub is synthesized.",
        },
        "manager_member_update_contract": {
            "app_frame_call": "0x401276 selector sample -> app+0x19B8/[0x503214].manager+0x30(0x47E360,same sample)",
            "32c9": "manager +0x30 invokes source vtable+0x08=0x457560 with the due sample; registered wrapper is the context pointer, so target ABI is update32C9(context, sameSample, record); nonzero return means source completion/removal, zero continues",
            "32ca": {
                "entry": "0x457DE0, this=descriptor 0x4EDEC4/0x32CA; scheduler sample is not read by this body",
                "field_inputs": {"owner": "+0x20", "previous_sample": "+0x28", "context": "+0x2C", "owner_scale": "owner+0x88", "context_mode": "context+0x4A", "sample_count": "context+0x44", "sample_divisor": "low WORD context+0x4C", "sample_table": "context+0x50"},
                "source_order": ["vtable+0x38(0,0) gate", "if false: 0x457F50(this), return 1", "vtable+0x38(&selectorOut,0)", "0x481230(context,selectorOut,owner+0x88)", "if changed: 0x458100(this,newSample)", "store descriptor+0x28", "return 0"],
                "manager_leaf_targets_required": list(required_32ca_targets),
                "current_target_presence": present_32ca_targets,
                "existing_context_gate": existing_context_gate,
                "selector_callback_abi": "contextSelector32CA(context, outCell, record); the out-cell starts with saved descriptor this (source push ecx), then the synchronous context +0x38 wrapper writes the source U32 before returning or throws a typed failure. Manager consumes the complete U32 domain without comparing against an initial-value sentinel.",
                "projection_callback_abi": "project32CA(descriptor, owner, context, newSample, record); invoked only when 0x481230 output differs from descriptor+0x28, and must perform a real 0x458100-equivalent Layer/source-rect projection",
                "status": "The selector bridge accepts the complete U32 domain and consumes its synchronously written value; the legal source profile/value remains external and provider failures throw. Changed-sample Layer projection is still a typed gap. Existing OTK10SRPContextGate body supplies the first gate when exported; gate-false 0x457F50 routes through the source vtable+0x0C close callback and manager deletion follows.",
            },
            "32c8": "producer tuple remains unimplemented; manager dispatch rejects type 0x32C8 with a typed unsupported-update error",
            "checks": checks,
            "h532_resolver_entry_rows": _disasm_rows(pe, H532_RESOLVE_SAMPLE, 0x004812D0),
        },
    }


def inspect_nonempty_lifecycle_contract(pe) -> dict[str, Any]:
    from native_contracts import cfg

    source_factory_a = _disasm_rows(pe, 0x0041F3CD, 0x0041F440)
    source_add_a = _disasm_rows(pe, 0x00457467, 0x00457474)
    source_factory_b = _disasm_rows(pe, 0x0041FE7B, 0x0041FF03)
    source_add_b = _disasm_rows(pe, 0x00457F1F, 0x00457F37)

    def row_at(rows: list[dict[str, Any]], address: int) -> dict[str, Any]:
        wanted = f"0x{address:08X}"
        for row in rows:
            if row["va"] == wanted:
                return row
        raise RuntimeError(f"source instruction not found at {wanted}")

    checks = {
        "producer_a_zero_seed": row_at(source_factory_a, 0x0041F3CD),
        "producer_a_zeroes_closing": row_at(source_factory_a, 0x0041F3D3),
        "producer_a_installs_vtable": row_at(source_factory_a, 0x0041F3F2),
        "producer_a_calls_factory": row_at(source_factory_a, 0x0041F439),
        "factory_a_calls_manager_add": row_at(source_add_a, 0x00457470),
        "producer_b_zero_seed": row_at(source_factory_b, 0x0041FE81),
        "producer_b_zeroes_closing": row_at(source_factory_b, 0x0041FED0),
        "producer_b_installs_vtable": row_at(source_factory_b, 0x0041FED6),
        "producer_b_calls_factory": row_at(source_factory_b, 0x0041FEF5),
        "factory_b_calls_manager_add": row_at(source_add_b, 0x00457F29),
    }
    expected_fragments = {
        "producer_a_zero_seed": "ecx, ecx",
        "producer_a_zeroes_closing": "byte ptr [edi + 0x14]",
        "producer_a_installs_vtable": "0x4ede98",
        "producer_a_calls_factory": "0x4573a0",
        "factory_a_calls_manager_add": "dword ptr [edx + 4]",
        "producer_b_zero_seed": "ebx, ebx",
        "producer_b_zeroes_closing": "byte ptr [eax + 0x14]",
        "producer_b_installs_vtable": "0x4edec4",
        "producer_b_calls_factory": "0x457e60",
        "factory_b_calls_manager_add": "dword ptr [eax + 4]",
    }
    for key, fragment in expected_fragments.items():
        if fragment not in checks[key]["operands"]:
            raise RuntimeError(f"original producer check failed: {key}")

    manager_vtable = _vtable_targets(pe, MANAGER_VTABLE, slots=11)
    if manager_vtable["slot_1"] != f"0x{MANAGER_ADD:08X}":
        raise RuntimeError("manager vtable +0x04 no longer targets original Add")
    source_vtables = [
        _vtable_targets(pe, SOURCE_VTABLE_4EDE98),
        _vtable_targets(pe, SOURCE_VTABLE_4EDEC4),
    ]
    if ([entry["source_type_id_constant"] for entry in source_vtables] !=
        ["0x000032C8", "0x000032CA"]):
        raise RuntimeError("source wrapper vtable +0x04 type IDs differ")

    add_cfg = cfg(pe, MANAGER_ADD)
    h209_cfg = cfg(pe, MANAGER_REMOVE_ALL)
    clear_cfg = cfg(pe, MANAGER_DESTROY_ALL)
    add_sites = [
        instruction for instruction in add_cfg["instructions"]
        if instruction["va"] in {
            MANAGER_ADD + 0x0D,
            MANAGER_ADD + 0x30,
            MANAGER_ADD + 0x35,
            MANAGER_ADD + 0x3A,
            MANAGER_ADD + 0x90,
        }
    ]
    # Keep the full manager code slices for exact return codes, field writes,
    # list links, count update, and clear/destructor order.
    return {
        "source_factories": {
            "producer_0x41F340": {
                "source_vtable": "0x004EDE98",
                "manager_add_chain": "0x41F340 -> 0x4573A0 -> [manager_vtable+0x04] -> 0x47DEE0",
                "instructions": source_factory_a,
                "factory_add_site": source_add_a,
            },
            "producer_0x41FE60": {
                "source_vtable": "0x004EDEC4",
                "manager_add_chain": "0x41FE60 -> 0x457E60 -> [manager_vtable+0x04] -> 0x47DEE0",
                "instructions": source_factory_b,
                "factory_add_site": source_add_b,
            },
            "observations": checks,
            "scope": "Static source call-chain evidence; neither factory was run against candidate host objects.",
        },
        "source_wrapper_vtables": source_vtables,
        "manager_vtable": {
            **manager_vtable,
            "manager_add_cfg": add_cfg["instructions"],
            "h209_remove_all_cfg": h209_cfg["instructions"],
            "manager_clear_cfg": clear_cfg["instructions"],
            "selected_add_sites": add_sites,
            "semantic_contract": {
                "add_return_codes": {"null": 1, "duplicate_id": 2, "inserted": 0},
                "id_write": "wrapper+0x04=wrapper",
                "h207_h208_and_tick_key": "wrapper+0x04 self pointer",
                "h209_key": "wrapper vtable+0x04 type ID: 0x32C8 for 0x4EDE98; 0x32CA for 0x4EDEC4",
                "clock_selector": f"0x{CLOCK_SELECTOR:08X}",
                "timer_fields": ["wrapper+0x08=selected_clock()+arg2", "wrapper+0x0C=arg3", "wrapper+0x10=arg4"],
                "order": "new 12-byte node appended before circular sentinel; count increments once",
                "h209": "wrapper+0x14 is written to 1 before virtual close +0x0C; list membership remains",
                "clear": "open wrappers close, all wrappers deleting-destruct, then list nodes unlink/free and count decrements",
            },
        },
    }


def run_nonempty_manager_lifecycle(pe, runtime: Path) -> dict[str, Any]:
    runtime = runtime.resolve(strict=True)
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    runtime, uc, abi = new_guest(pe, runtime)
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EBP,
        UC_X86_REG_ECX,
        UC_X86_REG_EIP,
        UC_X86_REG_ESI,
        UC_X86_REG_ESP,
    )
    from lucifen_cdecl_probe import invoke_cdecl
    from lucifen_thiscall_probe import invoke_thiscall_args

    uc.mem_write(APP_BASE, bytes(APP_SIZE))
    uc.mem_write(STACK_POINTER - 0x1000, bytes(0x2000))
    allocations = [
        APP_BASE + 0x8000,
        APP_BASE + 0x8020,
        APP_BASE + 0x8040,
        APP_BASE + 0x8060,
        APP_BASE + 0x8080,
    ]
    allocation_calls: list[dict[str, Any]] = []
    clock_calls = {"GetTickCount": 0, "timeGetTime": 0}
    close_calls: list[dict[str, Any]] = []
    destructor_calls: list[dict[str, Any]] = []
    freed_nodes: list[str] = []
    phase = {"name": "constructor-setup", "constructor": False, "bind": False}

    uc.mem_write(API_STUB_RET, b"\xC3")
    uc.mem_write(API_STUB_RET4, b"\xC2\x04\x00")

    def on_code(_uc, address, _size, _user_data):
        if address == ALLOCATOR:
            sp = _uc.reg_read(UC_X86_REG_ESP)
            return_address = u32(_uc, sp)
            requested = u32(_uc, sp + 4)
            if requested != 12 or not allocations:
                raise RuntimeError(
                    f"unexpected manager-list allocation: size={requested}, remaining={len(allocations)}"
                )
            result = allocations.pop(0)
            _uc.mem_write(result, bytes(12))
            allocation_calls.append(
                {
                    "size": requested,
                    "guest_address": f"0x{result:08X}",
                    "phase": phase["name"],
                }
            )
            _uc.reg_write(UC_X86_REG_EAX, result)
            _uc.reg_write(UC_X86_REG_ESP, sp + 4)
            _uc.reg_write(UC_X86_REG_EIP, return_address)
        elif phase["name"] == "constructor-setup" and address == CTOR_MANAGER_VTABLE_DONE:
            phase["constructor"] = True
            _uc.emu_stop()
        elif phase["name"] == "global-bind-setup" and address == GLOBAL_BIND_DONE:
            phase["bind"] = True
            _uc.emu_stop()
        elif address == API_STUB_GETTICKCOUNT:
            clock_calls["GetTickCount"] += 1
        elif address == API_STUB_TIMEGETTIME:
            clock_calls["timeGetTime"] += 1
        elif address in {CLOSE_TARGET_4EDE98, CLOSE_TARGET_4EDEC4}:
            wrapper = _uc.reg_read(UC_X86_REG_ECX) & 0xFFFFFFFF
            close_calls.append(
                {
                    "target_entry": f"0x{address:08X}",
                    "wrapper": f"0x{wrapper:08X}",
                    "closing_byte_at_target_entry": u8(_uc, wrapper + 0x14),
                }
            )
            # Observe the actual original virtual target entry and byte, then
            # return through a guest-only stub instead of invoking its renderer.
            _uc.reg_write(UC_X86_REG_EIP, API_STUB_RET)
        elif address in {DELETING_DTOR_4EDE98, DELETING_DTOR_4EDEC4}:
            wrapper = _uc.reg_read(UC_X86_REG_ECX) & 0xFFFFFFFF
            sp = _uc.reg_read(UC_X86_REG_ESP)
            destructor_calls.append(
                {
                    "target_entry": f"0x{address:08X}",
                    "wrapper": f"0x{wrapper:08X}",
                    "deleting_argument": u32(_uc, sp + 4),
                    "closing_byte_at_target_entry": u8(_uc, wrapper + 0x14),
                }
            )
            # The actual vtable target is reached, but resource destruction is
            # skipped in the isolated guest; ret 4 preserves thiscall cleanup.
            _uc.reg_write(UC_X86_REG_EIP, API_STUB_RET4)
        elif address == FREE_HELPER:
            sp = _uc.reg_read(UC_X86_REG_ESP)
            freed_nodes.append(f"0x{u32(_uc, sp + 4):08X}")
            _uc.reg_write(UC_X86_REG_EIP, API_STUB_RET)

    uc.hook_add(UC_HOOK_CODE, on_code)

    # This repeats the already-proven original constructor only as setup for
    # the new lifecycle transition; the prior seven-handler oracle is not run.
    uc.reg_write(UC_X86_REG_ESI, APP_BASE)
    uc.reg_write(UC_X86_REG_ESP, STACK_POINTER)
    uc.reg_write(UC_X86_REG_EIP, CTOR_START)
    uc.emu_start(CTOR_START, 0, timeout=2_000_000, count=20_000)
    if not phase["constructor"]:
        raise RuntimeError("original manager setup constructor did not finish")

    phase["name"] = "global-bind-setup"
    uc.reg_write(UC_X86_REG_ESI, APP_BASE)
    uc.reg_write(UC_X86_REG_ESP, STACK_POINTER)
    uc.reg_write(UC_X86_REG_EIP, GLOBAL_BIND_START)
    uc.emu_start(GLOBAL_BIND_START, 0, timeout=2_000_000, count=2_000)
    if not phase["bind"]:
        raise RuntimeError("original manager setup bind did not finish")

    manager = u32(uc, MANAGER_GLOBAL)
    if manager != APP_BASE + MANAGER_BASE_OFFSET or u32(uc, manager) != MANAGER_VTABLE:
        raise RuntimeError("constructor/global setup did not publish the source manager")
    head = u32(uc, manager + 8)
    if u32(uc, manager + 0x0C) != 0 or u32(uc, head) != head or u32(uc, head + 4) != head:
        raise RuntimeError("lifecycle setup is not the previously proven empty sentinel")

    gettick_stub = b"\xB8" + struct.pack("<I", 0xFFFFFFF0) + b"\xC3"
    timeget_stub = b"\xB8" + struct.pack("<I", 0x00005678) + b"\xC3"
    uc.mem_write(API_STUB_GETTICKCOUNT, gettick_stub)
    uc.mem_write(API_STUB_TIMEGETTIME, timeget_stub)
    uc.mem_write(GETTICKCOUNT_IAT, struct.pack("<I", API_STUB_GETTICKCOUNT))
    uc.mem_write(TIMEGETTIME_IAT, struct.pack("<I", API_STUB_TIMEGETTIME))
    uc.mem_write(CLOCK_SELECTOR, b"\0")

    wrapper1 = APP_BASE + 0x9000
    wrapper2 = APP_BASE + 0x9100
    wrapper3 = APP_BASE + 0x9300
    for wrapper, vtable in (
        (wrapper1, SOURCE_VTABLE_4EDE98),
        (wrapper2, SOURCE_VTABLE_4EDE98),
        (wrapper3, SOURCE_VTABLE_4EDEC4),
    ):
        uc.mem_write(wrapper, bytes(0xF8))
        uc.mem_write(wrapper, struct.pack("<I", vtable))
        uc.mem_write(wrapper + 0x14, b"\0")

    first_result = invoke_thiscall_args(
        uc, MANAGER_ADD, manager, [wrapper1, 0x30, 0xAA, 0xBB]
    )
    second_result = invoke_thiscall_args(
        uc, MANAGER_ADD, manager, [wrapper2, 0x10, 0xCC, 0xDD]
    )
    third_result = invoke_thiscall_args(
        uc, MANAGER_ADD, manager, [wrapper3, 0x20, 0xEE, 0xFF]
    )
    count_after_add = u32(uc, manager + 0x0C)
    head = u32(uc, manager + 8)
    node1 = u32(uc, head)
    node2 = u32(uc, node1)
    node3 = u32(uc, node2)
    add_state = {
        "first_return": first_result,
        "second_return": second_result,
        "third_return": third_result,
        "native_count": count_after_add,
        "tail_append_order": [
            f"0x{u32(uc, node1 + 8):08X}",
            f"0x{u32(uc, node2 + 8):08X}",
            f"0x{u32(uc, node3 + 8):08X}",
        ],
        "sentinel_links": {
            "head_next": f"0x{u32(uc, head):08X}",
            "head_previous": f"0x{u32(uc, head + 4):08X}",
            "third_node": f"0x{node3:08X}",
        },
        "wrapper_fields": {
            "first_id": f"0x{u32(uc, wrapper1 + 4):08X}",
            "first_deadline_u32": f"0x{u32(uc, wrapper1 + 8):08X}",
            "first_argument_c": f"0x{u32(uc, wrapper1 + 0x0C):08X}",
            "first_argument_10": f"0x{u32(uc, wrapper1 + 0x10):08X}",
            "second_id": f"0x{u32(uc, wrapper2 + 4):08X}",
            "second_deadline_u32": f"0x{u32(uc, wrapper2 + 8):08X}",
            "second_argument_c": f"0x{u32(uc, wrapper2 + 0x0C):08X}",
            "second_argument_10": f"0x{u32(uc, wrapper2 + 0x10):08X}",
            "third_id": f"0x{u32(uc, wrapper3 + 4):08X}",
            "third_deadline_u32": f"0x{u32(uc, wrapper3 + 8):08X}",
            "third_argument_c": f"0x{u32(uc, wrapper3 + 0x0C):08X}",
            "third_argument_10": f"0x{u32(uc, wrapper3 + 0x10):08X}",
        },
    }
    if first_result != 0 or second_result != 0 or third_result != 0 or count_after_add != 3:
        raise RuntimeError("original manager Add failed to append three wrappers")
    if add_state["tail_append_order"] != [f"0x{wrapper1:08X}", f"0x{wrapper2:08X}", f"0x{wrapper3:08X}"]:
        raise RuntimeError(
            "original manager Add traversal order differs: %s; head=%08X node1=%08X node2=%08X"
            % (add_state["tail_append_order"], head, node1, node2)
        )
    if u32(uc, wrapper1 + 8) != 0x20 or u32(uc, wrapper2 + 8) != 0 or u32(uc, wrapper3 + 8) != 0x10:
        raise RuntimeError("original manager Add timer fields do not use u32 addition")
    if (u32(uc, wrapper1 + 0x0C), u32(uc, wrapper1 + 0x10),
        u32(uc, wrapper2 + 0x0C), u32(uc, wrapper2 + 0x10),
        u32(uc, wrapper3 + 0x0C), u32(uc, wrapper3 + 0x10)) != (0xAA, 0xBB, 0xCC, 0xDD, 0xEE, 0xFF):
        raise RuntimeError("original manager Add argument fields differ")

    duplicate_result = invoke_thiscall_args(
        uc, MANAGER_ADD, manager, [wrapper1, 0x99, 0x99, 0x99]
    )
    null_result = invoke_thiscall_args(
        uc, MANAGER_ADD, manager, [0, 1, 2, 3]
    )
    if duplicate_result != 2 or null_result != 1 or u32(uc, manager + 0x0C) != 3:
        raise RuntimeError("original Add duplicate/null return codes changed")

    frame = APP_BASE + 0xA000
    uc.mem_write(frame, struct.pack("<I", wrapper1))
    has_first = invoke_cdecl(uc, HANDLERS[207], [frame])
    uc.mem_write(frame, struct.pack("<I", APP_BASE + 0x9200))
    has_missing = invoke_cdecl(uc, HANDLERS[207], [frame])
    uc.mem_write(frame, struct.pack("<I", 0x32C8))
    h209_result = invoke_cdecl(uc, HANDLERS[209], [frame])
    count_after_h209 = u32(uc, manager + 0x0C)
    closing_after_h209 = {
        "0x4EDE98:first": u8(uc, wrapper1 + 0x14),
        "0x4EDE98:second": u8(uc, wrapper2 + 0x14),
        "0x4EDEC4:third": u8(uc, wrapper3 + 0x14),
    }
    if (has_first & 0xFFFFFFFF) != 1 or (has_missing & 0xFFFFFFFF) != 0:
        raise RuntimeError("nonempty H207 lookup did not use the producer ID")
    if ((h209_result & 0xFFFFFFFF) != 0 or
        closing_after_h209 != {"0x4EDE98:first": 1,
                               "0x4EDE98:second": 1,
                               "0x4EDEC4:third": 0} or
        count_after_h209 != 3):
        raise RuntimeError(
            "H209 type transition mismatch: result=%s closing=%s count=%s closes=%s"
            % (h209_result & 0xFFFFFFFF, closing_after_h209,
               count_after_h209, close_calls)
        )
    if (len(close_calls) != 2 or
        any(row["closing_byte_at_target_entry"] != 1 for row in close_calls) or
        any(row["target_entry"] != f"0x{CLOSE_TARGET_4EDE98:08X}" for row in close_calls)):
        raise RuntimeError("H209 did not close only the matching source-vtable type")

    phase["name"] = "native-manager-clear"
    invoke_thiscall_args(uc, MANAGER_DESTROY_ALL, manager, [])
    final_head = u32(uc, manager + 8)
    final_count = u32(uc, manager + 0x0C)
    final_state = {
        "native_return": "void/uninterpreted",
        "count": final_count,
        "head_next": f"0x{u32(uc, final_head):08X}",
        "head_previous": f"0x{u32(uc, final_head + 4):08X}",
        "all_nodes_unlinked": (
            final_count == 0 and u32(uc, final_head) == final_head and
            u32(uc, final_head + 4) == final_head
        ),
    }
    if not final_state["all_nodes_unlinked"] or len(freed_nodes) != 3:
        raise RuntimeError("original manager clear did not unlink/free all three list nodes")
    if len(destructor_calls) != 3 or any(row["deleting_argument"] != 1 for row in destructor_calls):
        raise RuntimeError("original manager clear did not call all deleting destructors")
    if (len(close_calls) != 3 or
        close_calls[2]["target_entry"] != f"0x{CLOSE_TARGET_4EDEC4:08X}" or
        close_calls[2]["closing_byte_at_target_entry"] != 0):
        raise RuntimeError("manager clear did not close the unmatched open wrapper")
    if clock_calls != {"GetTickCount": 3, "timeGetTime": 0}:
        raise RuntimeError(f"manager Add clock calls differ from selector 0: {clock_calls}")

    return {
        "passed": True,
        "setup": {
            "source_constructor_reused_as_setup": f"0x{CTOR_START:08X}..0x{CTOR_MANAGER_VTABLE_DONE:08X}",
            "global_bind_reused_as_setup": f"0x{GLOBAL_BIND_START:08X}..0x{GLOBAL_BIND_DONE:08X}",
            "old_207_213_empty_matrix_rerun": False,
            "manager": f"0x{manager:08X}",
            "constructor_initialization_claimed_again": False,
        },
        "original_manager_add_guest": {
            **add_state,
            "duplicate_return": duplicate_result,
            "null_return": null_result,
            "real_pe_manager_code": f"0x{MANAGER_ADD:08X}",
            "clock_selector": u8(uc, CLOCK_SELECTOR),
            "clock_stub_returns": {"GetTickCount": "0xFFFFFFF0", "timeGetTime": "0x00005678"},
            "clock_calls": clock_calls,
            "allocator_calls": allocation_calls,
        },
        "nonempty_dispatch": {
            "h207_present_id": has_first & 0xFFFFFFFF,
            "h207_missing_id": has_missing & 0xFFFFFFFF,
            "h209_input_source_type_id": "0x000032C8",
            "h209_return": h209_result & 0xFFFFFFFF,
            "manager_count_after_h209": count_after_h209,
            "source_type_closing_bytes_after_h209": closing_after_h209,
            "virtual_close_target_entries": close_calls,
            "interpretation": "H209 wrote the actual wrapper byte before its original vtable target entry; manager membership remains until clear.",
        },
        "original_manager_clear_guest": {
            **final_state,
            "deleting_destructors": destructor_calls,
            "freed_list_nodes": freed_nodes,
            "close_target_entries": close_calls,
            "interpretation": "Original manager clear performed close/destructor/unlink order; wrapper close/destructor bodies and heap free implementation were intercepted at guest entry.",
        },
        "clock_selector_branch_guest": run_clock_selector_branches(pe, runtime),
        "static_source_contract": inspect_nonempty_lifecycle_contract(pe),
        "tjs_provider_contract": verify_tjs_state_contract(),
        "guest_abi": {
            "teb_base": f"0x{abi['teb_base']:08X}",
            "fs_selector": f"0x{abi['fs_selector']:04X}",
        },
        "scope": {
            "original_exe_guest_only": True,
            "no_game_process": True,
            "no_gui_or_desktop_input": True,
            "no_candidate_host_factory": True,
            "guest_wrappers": "two controlled guest wrapper fixtures with original class vtable 0x4EDE98; they are not claimed as objects produced by 0x41F340/0x41FE60",
            "virtual_target_scope": "Close and deleting-destructor entry order only; their renderer/resource bodies were skipped at guest entry. The other four F208 targets are statically mapped, not host-closed.",
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=EXE_PATH)
    parser.add_argument("--unicorn-runtime", type=Path, default=UNICORN_RUNTIME)
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--substage",
        choices=("full", "nonempty-lifecycle", "source-consumer-bindings",
                 "manager-candidate-handoff", "manager-frame-update"),
        default="full",
    )
    args = parser.parse_args()

    if args.substage == "manager-candidate-handoff":
        out = (args.out or CURRENT_CONSUMER_ROOT / "evidence" /
               "manager-candidate-handoff-r4.json").resolve()
        try:
            out.relative_to(CURRENT_CONSUMER_ROOT.resolve())
        except ValueError as exc:
            raise SystemExit(
                "candidate handoff evidence must stay under the authorized thread-1116 H root"
            ) from exc
        if out.exists():
            raise FileExistsError(f"refusing to overwrite historical evidence: {out}")
        result = {
            "schema": "apeiria.ot1116.manager-candidate-handoff/1",
            "thread": "Apeiria thread 1116",
            "issue": "ISSUE-20261011-02",
            "generated_at_local": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
            "probe_source": {
                "path": Path(__file__).resolve().as_posix(),
                "sha256": sha256_file(Path(__file__).resolve()),
            },
            "candidate_handoff": inspect_manager_candidate_handoff(),
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
        print(json.dumps({
            "passed": True,
            "output": out.as_posix(),
            "components": len(result["candidate_handoff"]["component_pins"]),
            "dependencies": len(result["candidate_handoff"]["dependency_pins"]),
            "source_chain_checks": len(result["candidate_handoff"]["source_chain_checks"]),
            "tjs_runtime_executed": False,
            "product_runtime": "not established",
        }, ensure_ascii=False))
        return 0

    if args.substage == "manager-frame-update":
        out = (args.out or CURRENT_CONSUMER_ROOT / "evidence" /
               "manager-frame-update-r4.json").resolve()
        try:
            out.relative_to(CURRENT_CONSUMER_ROOT.resolve())
        except ValueError as exc:
            raise SystemExit(
                "manager frame-update evidence must stay under the authorized thread-1116 H root"
            ) from exc
        if out.exists():
            raise FileExistsError(f"refusing to overwrite historical evidence: {out}")
        source = args.source.resolve(strict=True)
        source_before = sha256_file(source)
        if source_before != EXPECTED_EXE_SHA256:
            raise ValueError("original PE SHA-256 mismatch")
        from pe_min import PE

        pe = PE(str(source))
        if pe.image_base != 0x00400000 or pe.machine != 0x014C:
            raise ValueError("original PE architecture differs from the bounded OT image")
        contract = inspect_manager_frame_update_contract(pe)
        source_after = sha256_file(source)
        if source_after != source_before:
            raise RuntimeError("original source PE changed during the manager update check")
        result = {
            "schema": "apeiria.ot1116.manager-frame-update-contract/1",
            "thread": "Apeiria thread 1116",
            "issue": "ISSUE-20261011-02",
            "generated_at_local": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
            "execution": {
                "host": "read-only original PE disassembly plus current G source contract",
                "original_exe_sha256": source_before,
                "original_exe_executed_by_windows": False,
                "unicorn_guest_executed": False,
                "tjs_runtime_executed": False,
                "candidate_started": False,
                "game_or_gui_started": False,
            },
            "probe_source": {
                "path": Path(__file__).resolve().as_posix(),
                "sha256": sha256_file(Path(__file__).resolve()),
            },
            "manager_update_contract": contract,
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
        print(json.dumps({
            "passed": True,
            "output": out.as_posix(),
            "source_pins": len(contract["current_source_pins"]),
            "target32ca_missing": sum(not present for present in
                contract["manager_member_update_contract"]["32ca"]["current_target_presence"].values()),
            "runtime_executed": False,
            "product_runtime": "not established",
        }, ensure_ascii=False))
        return 0

    if args.substage == "source-consumer-bindings":
        out = (args.out or CURRENT_CONSUMER_ROOT / "evidence" /
               "source-consumer-bindings-r1.json").resolve()
        try:
            out.relative_to(CURRENT_CONSUMER_ROOT.resolve())
        except ValueError as exc:
            raise SystemExit(
                "source-consumer evidence must stay under the authorized thread-1116 H root"
            ) from exc
        if out.exists():
            raise FileExistsError(f"refusing to overwrite historical evidence: {out}")
        source = args.source.resolve(strict=True)
        source_before = sha256_file(source)
        if source_before != EXPECTED_EXE_SHA256:
            raise ValueError("original PE SHA-256 mismatch")
        from pe_min import PE

        pe = PE(str(source))
        if pe.image_base != 0x00400000 or pe.machine != 0x014C:
            raise ValueError("original PE architecture differs from the bounded OT image")
        contract = inspect_current_source_consumer_contract(pe, source)
        if sha256_file(source) != source_before:
            raise RuntimeError("original PE changed during the source consumer check")
        result = {
            "schema": "apeiria.ot1116.source-manager-consumer-bindings/1",
            "thread": "Apeiria thread 1116",
            "issue": "ISSUE-20261011-02",
            "generated_at_local": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
            "execution": {
                "host": "read-only source pinning plus static original-PE CFG",
                "original_pe_executed_by_windows": False,
                "unicorn_guest_executed": False,
                "tjs_runtime_executed": False,
                "candidate_started": False,
                "game_or_gui_started": False,
            },
            "probe_source": {
                "path": Path(__file__).resolve().as_posix(),
                "sha256": sha256_file(Path(__file__).resolve()),
            },
            "source_consumer_contract": contract,
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
        print(json.dumps({
            "passed": True,
            "output": out.as_posix(),
            "source_files_pinned": len(contract["current_source_pins"]),
            "callback_targets": len(contract["source_common_tick_pulse_cfg"]),
            "guest_or_runtime_executed": False,
        }, ensure_ascii=False))
        return 0

    source = args.source.resolve(strict=True)
    out = (args.out or OUTPUT_ROOT / "manager-state-guest.json").resolve()
    try:
        out.relative_to(TASK_ROOT.resolve())
    except ValueError as exc:
        raise SystemExit("output must stay under the authorized thread-184 D borrowing root") from exc
    if out.exists():
        raise FileExistsError(f"refusing to overwrite historical evidence: {out}")

    source_before = sha256_file(source)
    if source_before != EXPECTED_EXE_SHA256:
        raise ValueError("original PE SHA-256 mismatch")
    from pe_min import PE

    pe = PE(str(source))
    if args.substage == "nonempty-lifecycle":
        result = {
            "schema": "apeiria.ot184.manager-nonempty-lifecycle-guest/1",
            "thread": "Apeiria thread 184",
            "issue": "ISSUE-20261011-02",
            "generated_at_local": "2026-11-03 Asia/Shanghai",
            "execution": {
                "host": "Python + mapped original x86 PE in Unicorn guest only",
                "unicorn_runtime": str(args.unicorn_runtime.resolve(strict=True)),
                "no_game_process": True,
                "no_gui_or_desktop_input": True,
                "no_original_exe_execution_by_windows": True,
            },
            "source_identity": {
                "original_exe": str(source),
                "original_exe_sha256_expected": EXPECTED_EXE_SHA256,
                "original_exe_sha256_before": source_before,
                "original_exe_sha256_after": None,
                "original_exe_unchanged": None,
            },
            "nonempty_lifecycle": run_nonempty_manager_lifecycle(
                pe, args.unicorn_runtime
            ),
        }
        source_after = sha256_file(source)
        result["source_identity"]["original_exe_sha256_after"] = source_after
        result["source_identity"]["original_exe_unchanged"] = source_after == source_before
        if source_after != source_before:
            raise RuntimeError("original source PE changed during the lifecycle probe")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("EMITTED", out, "substage=nonempty-lifecycle")
        return 0

    runtime, family = run_real_constructor_and_empty_family(pe, args.unicorn_runtime)
    tjs_contract = verify_tjs_state_contract()
    # The isolated selector-branch harness is deliberately not part of this
    # proof: production import selection remains unobserved and its optional
    # stub path did not return cleanly in the prior exploratory run.
    selector_branches = []
    source_after = sha256_file(source)

    slots = import_slot_names(pe)
    expected_imports = {
        f"0x{GETTICKCOUNT_IAT:08X}": "KERNEL32.dll!GetTickCount",
        f"0x{TIMEGETTIME_IAT:08X}": "WINMM.dll!timeGetTime",
        f"0x{TIMEGETCAPS_IAT:08X}": "WINMM.dll!timeGetDevCaps",
        f"0x{TIMEBEGINPERIOD_IAT:08X}": "WINMM.dll!timeBeginPeriod",
    }
    if any(slots.get(address) != name for address, name in expected_imports.items()):
        raise RuntimeError("clock IAT import names differ from the source contract")
    if source_after != source_before:
        raise RuntimeError("original source PE changed during the guest probe")

    result = {
        "schema": "apeiria.ot184.manager-lifecycle-guest/1",
        "thread": "Apeiria thread 184",
        "issue": "ISSUE-20261011-02",
        "generated_at_local": "2026-11-03 Asia/Shanghai",
        "execution": {
            "host": "Python + mapped original x86 PE in Unicorn guest only",
            "unicorn_runtime": str(runtime),
            "unicorn_version": getattr(family["uc"], "_apeiria_unicorn_version", "unknown"),
            "no_game_process": True,
            "no_gui_or_desktop_input": True,
            "no_original_exe_execution_by_windows": True,
            "no_guest_wrapper_or_virtual_target_fabricated": True,
            "allocator_boundary": "0x4DB99D was intercepted only to return two mapped 12-byte guest allocations required by the original list constructor.",
        },
        "source_identity": {
            "original_exe": str(source),
            "original_exe_sha256_expected": EXPECTED_EXE_SHA256,
            "original_exe_sha256_before": source_before,
            "original_exe_sha256_after": source_after,
            "original_exe_unchanged": source_before == source_after,
            "clock_imports": {address: slots.get(address) for address in expected_imports},
        },
        "original_manager_initialization": family["constructor"],
        "tjs_provider_contract": tjs_contract,
        "initial_empty_manager_family_execution": family[
            "family_207_213_empty_manager_guest_calls"
        ],
        "clock_selector_initialization_branches": {
            "source_initializer": f"0x{CLOCK_INIT:08X}",
            "branches": selector_branches,
            "controlled_guest_branch_test": "not run in the full/empty-family mode; the separate nonempty-lifecycle substage exercises controlled caps-error, minimum-period 1, and threshold 10 cases, while the production timeGetDevCaps result remains unobserved",
            "production_selector_unbound": True,
            "reason": "0x503869 is set by timeGetDevCaps result: success selects timeGetTime; failure selects GetTickCount. The source mode cannot be selected from the candidate's current System clock API without a live selector observation.",
        },
        "candidate_live_h207_context": {
            "evidence": r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread153-runner-repair\runs\live-153-07\logs\console.stdout.txt",
            "status": "historical run07 evidence; node reports that run08 later bound source-empty count=0 and passed H207, but this probe does not independently inspect run08",
            "source_line_sequence": [
                "H228 creates one resource object",
                "H413 parent=0 returns without attaching or registering that child",
                "H414 parent=0",
                "H9 selector=6",
                "H207 id=0 is the first 0x503214 manager query",
            ],
            "resource_object_is_not_a_manager_wrapper": True,
            "run07_result": "OTK10_F208_MANAGER_STATE_UNBOUND:unbound before provider startup binding",
            "action": "No game replay performed; run08 is reported by the node as source-empty-bound/count=0 with H207 passing. The independent nonempty-lifecycle probe does not claim a candidate-live H207 result.",
        },
        "remaining_gaps": [
            "The production result of timeGetDevCaps/timeBeginPeriod and the candidate's selected clock API have not been observed; the focused guest check only proves controlled selector branches.",
            "Current G has a candidate H532 descriptor publisher for the original 0x41FE60->0x457E60->manager+0x04 / 0x4EDEC4 / 0x32CA path. It requires externally bound owner/context and clock inputs; it is not a live product factory. The other source-proven 0x41F340->0x4573A0 / 0x4EDE98 / 0x32C8 type has no corresponding current G render-object producer.",
            "The current render-object module statically supplies guest +0x14 accessors, four tick/pulse callbacks, one close callback, and a deleting-destructor callback. The close/release bodies still depend on externally bound owner methods; the four callback bodies have not executed in TJS, and no live candidate guest wrapper has consumed them.",
            "The 184 nonempty guest evidence validates manager Add/Has/H209/clear with controlled wrappers. Separate 185 guest-04 validates the original H532->0x457E60->manager Add path with a fixture owner/context and injected selector/clock. Neither artifact executes the current TJS publish bridge against a product owner/context, confirms the production clock identity, or proves a live candidate H207 pass.",
        ],
    }

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
