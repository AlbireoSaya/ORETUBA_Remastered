#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Focused source/guest probe for OT native H575/H576 coordinate service.

The probe reads the original PE/SOB inputs, runs only the original x86
functions inside Unicorn with fake ClientToScreen/SetCursorPos imports, and
writes one evidence JSON to the authorized thread H directory.  It never
launches ORE_TUBA.EXE, TVP, a GUI, or host input APIs and never modifies a
source PE/SOB file.  A pre-existing evidence output is refused.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys
from types import SimpleNamespace
from typing import Any

ROOT = Path(r"E:\ZCode Workspace\Galgame")
PROJECT = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
REVERSE = PROJECT / "编程组" / "逆向引擎"
TOOLS = PROJECT / "编程组" / "工具"
OT = PROJECT / "编程组" / "原作忠实层" / "OT"
H_DIR = ROOT / "子代理工作区" / "ISSUE-20261011-02" / \
    "dispatch-20261104-thread213-ot-app-coordinate-pair"
DEFAULT_OUTPUT = H_DIR / "evidence" / "source-and-guest.json"

EXE = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
FUNC_LIB = ROOT / "工程" / "我们没有翅膀" / "解包" / "SCRIPT" / "func_lib.sob"
GAME_FUNC_LIB = Path(r"D:\Gal\[Navel]我们没有翅膀\SCRIPT_CHS\func_lib.sob")
DISPATCH = ROOT / "子代理工作区" / "ISSUE-20261011-02" / \
    "dispatch-20261104-thread153-production-r15"
PREVIOUS_MANIFEST = DISPATCH / "delivery-manifest-r15-06.json"
PREVIOUS_RECEIPT = DISPATCH / "runs" / "h525-production-r15-06" / "receipt.json"
PREVIOUS_LOG = DISPATCH / "runs" / "h525-production-r15-06" / \
    "logs" / "console.stdout.txt"
FEATURES = REVERSE / "handler_features.tsv"
VLINK = REVERSE / "handler_vlink.tsv"
NATIVE_TJS = OT / "ot_source_app_coordinate_native.tjs"
ADAPTER_TJS = OT / "ot_source_app_coordinate_adapter.tjs"
PRESENTATION_TJS = OT / "ot_resource_presentation.tjs"
LAYER_CPP = ROOT / "工具" / "krkrz" / "src" / "krkrz-1.4.0r2" / \
    "visual" / "LayerIntf.cpp"
WINDOW_CPP = ROOT / "工具" / "krkrz" / "src" / "krkrz-1.4.0r2" / \
    "environ" / "win32" / "WindowFormUnit.cpp"

EXPECTED_EXE_SHA256 = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"
EXPECTED_PREVIOUS_MANIFEST_SHA256 = \
    "A1948B26F8D1B21B348A99DAACB61D0B994F00F57081A6E591EB45D288148A20"
H575_VA = 0x41B180
H576_VA = 0x41B1B0
HELPER_VA = 0x436110
H575_INDEX = 575
H576_INDEX = 576
APP_GLOBAL_SLOT = 0x503248
IAT_SET_CURSOR_POS = 0x4ED410
IAT_CLIENT_TO_SCREEN = 0x4ED41C
ROOTS = [0x205D0, 0x20708, 0x20870, 0x209A4, 0x20A4C,
         0x20C90, 0x20E64, 0x21168, 0x21230]
SCRATCH = 0x03000000
SCRATCH_SIZE = 0x10000
STACK_LIMIT = 0x02000000
STACK_BASE = 0x02010000
APP = 0x01001000
CLIENT_STUB = SCRATCH + 0x800
SET_STUB = SCRATCH + 0x820
CLIENT_OFFSET = (137, 92)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def u32(value: int) -> int:
    return value & 0xFFFFFFFF


def i32(value: int) -> int:
    value &= 0xFFFFFFFF
    return value - 0x100000000 if value & 0x80000000 else value


def code_word(container: dict[str, Any], offset: int) -> int:
    return struct.unpack_from("<I", container["data"],
                              container["header"] + offset)[0]


def configure_runtime(runtime: Path):
    runtime = runtime.resolve(strict=True)
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    library_dir = runtime / "unicorn" / "lib"
    cookie = None
    if os.name == "nt":
        if not library_dir.is_dir():
            raise FileNotFoundError(f"Unicorn library directory missing: {library_dir}")
        os.environ["LIBUNICORN_PATH"] = str(library_dir)
        if hasattr(os, "add_dll_directory"):
            cookie = os.add_dll_directory(str(library_dir))
    return runtime, library_dir, cookie


def iat_symbols(pe, targets: set[int]) -> dict[str, dict[str, str]]:
    if len(pe.ddirs) < 2:
        return {}
    import_rva, import_size = pe.ddirs[1]
    off = pe.rva_to_off(import_rva)
    if off is None:
        return {}
    wanted = set(targets)
    found: dict[str, dict[str, str]] = {}
    cursor = off
    while cursor + 20 <= len(pe.data):
        ilt, timestamp, forwarder, name_rva, iat_rva = struct.unpack_from(
            "<IIIII", pe.data, cursor)
        if not any((ilt, timestamp, forwarder, name_rva, iat_rva)):
            break
        dll_data = pe.read_rva(name_rva, 256) or b""
        dll = dll_data.split(b"\0", 1)[0].decode("ascii", errors="replace")
        lookup_off = pe.rva_to_off(ilt or iat_rva)
        index = 0
        if lookup_off is not None:
            while lookup_off + index * 4 + 4 <= len(pe.data):
                value = struct.unpack_from("<I", pe.data,
                                           lookup_off + index * 4)[0]
                if value == 0:
                    break
                if value & 0x80000000:
                    symbol = "#" + str(value & 0xFFFF)
                else:
                    symbol_data = pe.read_rva(value + 2, 256) or b""
                    symbol = symbol_data.split(b"\0", 1)[0].decode(
                        "ascii", errors="replace")
                iat_va = pe.image_base + iat_rva + index * 4
                if iat_va in wanted:
                    found[f"0x{iat_va:08X}"] = {"dll": dll, "symbol": symbol}
                index += 1
        cursor += 20
        if import_size and cursor - off >= import_size:
            break
    return found


def native_sites(container: dict[str, Any], index: int) -> list[int]:
    sites = []
    for reloc_site, handler_index in container["maps"][1].items():
        site = reloc_site - 4
        if site < 0 or site // 4 >= len(container["cells"]):
            continue
        if container["cells"][site // 4] == 0x05 and handler_index == index:
            sites.append(site)
    return sorted(set(sites))


def tsv_handler_row(path: Path, key: str, value: str) -> dict[str, str]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            if row.get(key) == value:
                return row
    raise KeyError(f"{path}: no {key}={value} row")


def source_call_closure(func_lib_bytes: bytes, name: str) -> dict[str, Any]:
    sys.path.insert(0, str(TOOLS))
    sys.path.insert(0, str(REVERSE))
    from lucifen_sob_loader import parse_container
    import xvlink

    parsed = parse_container(func_lib_bytes, name)
    fl = SimpleNamespace(**parsed)
    roots = []
    for entry in ROOTS:
        natives, calls, bad, stop = xvlink.walk_win(fl, entry, 0x1000)
        roots.append({
            "entry_offset": entry,
            "entry_offset_hex": f"0x{entry:05X}",
            "h575_occurrences": natives.count(H575_INDEX),
            "h576_occurrences": natives.count(H576_INDEX),
            "internal_calls": [f"0x{target:05X}" for target in calls],
            "unmapped_ops": bad,
            "window_stop": stop,
        })
    return {
        "name": parsed["name"],
        "sha256": parsed["hash"],
        "magic": parsed["magic"],
        "header": parsed["header"],
        "ss": parsed["ss"],
        "se": parsed["se"],
        "h575_direct_native_sites": native_sites(parsed, H575_INDEX),
        "h576_direct_native_sites": native_sites(parsed, H576_INDEX),
        "nine_v_entry_windows": roots,
    }


def run_guest(pe, runtime: Path) -> dict[str, Any]:
    runtime, library_dir, cookie = configure_runtime(runtime)
    from unicorn import (UC_HOOK_CODE, UC_PROT_ALL, Uc, __version__)
    from unicorn.x86_const import UC_X86_REG_ESP
    from lucifen_vm_micro import map_pe
    from lucifen_cdecl_probe import invoke_cdecl
    from lucifen_win32_guest import install_win32_x86_thread_abi

    uc = map_pe(pe)
    # map_pe already provides APP memory at 0x01000000..0x010FFFFF.
    # Keep that existing fixture region and map only this probe's IAT stubs.
    uc.mem_map(SCRATCH, SCRATCH_SIZE, UC_PROT_ALL)
    abi = install_win32_x86_thread_abi(
        uc, stack_limit=STACK_LIMIT, stack_base=STACK_BASE)

    def write8(address: int, value: int) -> None:
        uc.mem_write(address, bytes((value & 0xFF,)))

    def write16(address: int, value: int) -> None:
        uc.mem_write(address, struct.pack("<H", value & 0xFFFF))

    def write32(address: int, value: int) -> None:
        uc.mem_write(address, struct.pack("<I", value & 0xFFFFFFFF))

    def read32(address: int) -> int:
        return struct.unpack("<I", uc.mem_read(address, 4))[0]

    # Constructor-backed fixture for the mode-0 production path.
    write16(APP + 0xCF4, 640)
    write16(APP + 0xCF6, 480)
    write8(APP + 0xD6A, 0)
    write32(APP + 0x150, 0x51515151)
    write32(APP + 0x12C, 0xFFFFFFFF)
    write32(APP + 0x130, 0xFFFFFFFF)
    write32(APP_GLOBAL_SLOT, APP)

    # Both imported Win32 functions are fake guest stubs.  ClientToScreen
    # mutates POINT by a fixture client origin; SetCursorPos only records args.
    for va, stub in ((IAT_CLIENT_TO_SCREEN, CLIENT_STUB),
                     (IAT_SET_CURSOR_POS, SET_STUB)):
        uc.mem_write(stub, b"\xB8\x01\x00\x00\x00\xC2\x08\x00")
        write32(va, stub)

    host_calls: list[dict[str, Any]] = []

    def on_stub(machine, address, _size, _user_data):
        sp = machine.reg_read(UC_X86_REG_ESP)
        if address == CLIENT_STUB:
            hwnd = read32(sp + 4)
            point = read32(sp + 8)
            before_x = i32(read32(point))
            before_y = i32(read32(point + 4))
            after_x = i32(before_x + CLIENT_OFFSET[0])
            after_y = i32(before_y + CLIENT_OFFSET[1])
            write32(point, after_x)
            write32(point + 4, after_y)
            host_calls.append({
                "api": "USER32!ClientToScreen",
                "argc": 2,
                "stdcall_pop_bytes": 8,
                "hwnd": f"0x{hwnd:08X}",
                "point_ptr": f"0x{point:08X}",
                "point_before": [before_x, before_y],
                "point_after": [after_x, after_y],
                "fixture_client_origin": list(CLIENT_OFFSET),
            })
        elif address == SET_STUB:
            host_calls.append({
                "api": "USER32!SetCursorPos",
                "argc": 2,
                "stdcall_pop_bytes": 8,
                "args": [i32(read32(sp + 4)), i32(read32(sp + 8))],
            })

    uc.hook_add(UC_HOOK_CODE, on_stub)

    def call_frame(handler_va: int, frame_ptr: int,
                   words: list[int]) -> int:
        uc.mem_write(frame_ptr, struct.pack("<%dI" % len(words),
                                            *[u32(w) for w in words]))
        return invoke_cdecl(uc, handler_va, [frame_ptr]) & 0xFFFFFFFF

    results: list[dict[str, Any]] = []
    output_x = SCRATCH + 0x500
    output_y = SCRATCH + 0x504
    frame = SCRATCH + 0x600
    frame_h575 = SCRATCH + 0x700

    # H575 reads constructor-seeded -1/-1 through the native's two output ptrs.
    ret_h575_initial = call_frame(H575_VA, frame_h575,
                                  [output_x, output_y])
    initial_pair = [read32(output_x), read32(output_y)]
    results.append({
        "case": "h575_constructor_pair",
        "frame_words": [output_x, output_y],
        "return_eax_u32": ret_h575_initial,
        "output_pair_u32": initial_pair,
        "expected": {"return": 0, "pair": [0xFFFFFFFF, 0xFFFFFFFF]},
        "ok": ret_h575_initial == 0 and
              initial_pair == [0xFFFFFFFF, 0xFFFFFFFF],
    })

    # H576 mode 0: helper executes ClientToScreen then SetCursorPos, stores raw
    # in-bounds source coordinates, and H575 observes the same pair.
    host_calls.clear()
    ret_h576_in = call_frame(H576_VA, frame, [320, 240])
    pair_in = [read32(APP + 0x12C), read32(APP + 0x130)]
    in_calls = list(host_calls)
    ret_h575_after = call_frame(H575_VA, frame_h575,
                                [output_x, output_y])
    readback = [read32(output_x), read32(output_y)]
    results.append({
        "case": "h576_mode0_in_bounds_and_h575_readback",
        "frame_words": [320, 240],
        "return_eax_u32": ret_h576_in,
        "stored_pair_u32": pair_in,
        "host_calls": in_calls,
        "h575_return_eax_u32": ret_h575_after,
        "h575_output_pair_u32": readback,
        "expected_set_cursor_pos": [320 + CLIENT_OFFSET[0],
                                     240 + CLIENT_OFFSET[1]],
        "ok": ret_h576_in == 0 and pair_in == [320, 240] and
              len(in_calls) == 2 and
              [call["api"] for call in in_calls] == [
                  "USER32!ClientToScreen", "USER32!SetCursorPos"] and
              in_calls[-1]["args"] == [320 + CLIENT_OFFSET[0],
                                       240 + CLIENT_OFFSET[1]] and
              ret_h575_after == 0 and readback == [320, 240],
    })

    # The source host call precedes unsigned bounds validation.  Therefore an
    # edge/out-of-bounds input still reaches both Win32 imports before -1/-1.
    host_calls.clear()
    ret_h576_oob = call_frame(H576_VA, frame, [640, 480])
    pair_oob = [read32(APP + 0x12C), read32(APP + 0x130)]
    oob_calls = list(host_calls)
    results.append({
        "case": "h576_host_before_oob_pair_sentinel",
        "frame_words": [640, 480],
        "return_eax_u32": ret_h576_oob,
        "stored_pair_u32": pair_oob,
        "host_calls": oob_calls,
        "expected_set_cursor_pos": [640 + CLIENT_OFFSET[0],
                                     480 + CLIENT_OFFSET[1]],
        "ok": ret_h576_oob == 0 and
              pair_oob == [0xFFFFFFFF, 0xFFFFFFFF] and
              len(oob_calls) == 2 and
              oob_calls[-1]["args"] == [640 + CLIENT_OFFSET[0],
                                         480 + CLIENT_OFFSET[1]],
    })

    # Alternate source helper branches use synthetic, explicitly unproven
    # geometry fields.  These guest cases document PE behavior only; the TJS
    # production projection raises a typed gap for mode 1.
    mode1_cases = [
        ("h576_mode1_b5c_zero_absolute", {0xD6A: 1, 0xB5C: 0},
         [18, 29], [18, 29], ["USER32!SetCursorPos"]),
        ("h576_mode1_b5c_one_b1c_zero_source_formula",
         {0xD6A: 1, 0xB5C: 1, 0xB1C: 0},
         [12, 7], [18, 12], ["USER32!SetCursorPos"]),
        ("h576_mode1_scaled_geometry_source_formula",
         {0xD6A: 1, 0xB5C: 1, 0xB1C: 1, 0xB20: 100,
          0xB24: 200, 0xB28: 320, 0xB2C: 240},
         [320, 240], [260, 320], ["USER32!SetCursorPos"]),
    ]
    for name, fields, inputs, host_xy, api_order in mode1_cases:
        for offset, value in fields.items():
            if offset in (0xD6A, 0xB5C, 0xB1C):
                write8(APP + offset, value)
            else:
                write32(APP + offset, value)
        host_calls.clear()
        ret = call_frame(H576_VA, frame, inputs)
        calls = list(host_calls)
        pair = [read32(APP + 0x12C), read32(APP + 0x130)]
        actual_order = [call["api"] for call in calls]
        results.append({
            "case": name,
            "fixture_only": True,
            "unproven_app_fields": [f"app+0x{off:X}" for off in fields],
            "frame_words": inputs,
            "return_eax_u32": ret,
            "stored_raw_pair_u32": pair,
            "host_calls": calls,
            "expected_set_cursor_pos": host_xy,
            "ok": ret == 0 and pair == inputs and
                  actual_order == api_order and calls[-1]["args"] == host_xy,
        })

    return {
        "runtime": str(runtime),
        "unicorn_version": __version__,
        "thread_abi": abi,
        "client_origin_fixture": list(CLIENT_OFFSET),
        "host_execution": "fake IAT stubs inside Unicorn; no host Win32 call",
        "cases": results,
        "ok": all(case["ok"] for case in results),
    }


def parse_args() -> argparse.Namespace:
    local_runtime = ROOT / "工具" / "unicorn-2.1.4-py314"
    default_runtime = Path(
        r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread169-ot-family208\runtime")
    if not default_runtime.is_dir():
        default_runtime = local_runtime
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=EXE)
    parser.add_argument("--func-lib", type=Path, default=FUNC_LIB)
    parser.add_argument("--game-func-lib", type=Path, default=GAME_FUNC_LIB)
    parser.add_argument("--unicorn-runtime", type=Path, default=default_runtime)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output = args.output.resolve()
    if H_DIR.resolve() not in output.parents:
        raise ValueError(f"Evidence output must stay under thread H: {H_DIR}")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite evidence: {output}")

    for required in (args.source, args.func_lib, args.game_func_lib,
                     PREVIOUS_MANIFEST, PREVIOUS_RECEIPT, PREVIOUS_LOG,
                     FEATURES, VLINK, NATIVE_TJS, ADAPTER_TJS,
                     PRESENTATION_TJS, LAYER_CPP, WINDOW_CPP):
        if not required.is_file():
            raise FileNotFoundError(required)

    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: Any = None) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    source_before = sha256_file(args.source)
    add("original_pe_sha256", source_before == EXPECTED_EXE_SHA256,
        source_before)

    # Reuse the existing loader and transitive-window analyzer for only the
    # supplied nine V roots; no full asset or repository scan is performed.
    project_func = source_call_closure(args.func_lib.read_bytes(),
                                       args.func_lib.name)
    game_func = source_call_closure(args.game_func_lib.read_bytes(),
                                    args.game_func_lib.name)
    h576_feature = tsv_handler_row(FEATURES, "vec_index", str(H576_INDEX))
    h576_vlink = tsv_handler_row(VLINK, "handler_idx", str(H576_INDEX))
    vlink_roots = [int(item, 16) for item in
                   h576_vlink["exp_V_W1000"].split(",") if item]
    add("h576_full_feature_row_is_nonleaf_app_touching_call",
        h576_feature["n_insn"] == "9" and h576_feature["leaf"] == "0" and
        h576_feature["touch_app"] == "1" and
        h576_feature["n_direct_calls"] == "1",
        {key: h576_feature[key] for key in
         ("n_insn", "leaf", "touch_app", "n_direct_calls", "all_disp")})
    add("h576_vlink_nine_roots_match_existing_table",
        h576_vlink["exp_nV_W1000"] == "9" and vlink_roots == ROOTS,
        {"exp_nV_W1000": h576_vlink["exp_nV_W1000"],
         "exp_V_W1000": [f"0x{root:05X}" for root in vlink_roots]})
    add("project_func_lib_h576_single_site",
        project_func["h576_direct_native_sites"] == [136328],
        project_func["h576_direct_native_sites"])
    add("project_func_lib_nine_v_roots_hit_h575_twice_h576_once",
        len(project_func["nine_v_entry_windows"]) == 9 and all(
            row["h575_occurrences"] == 2 and row["h576_occurrences"] == 1
            for row in project_func["nine_v_entry_windows"]),
        [{"entry": row["entry_offset_hex"],
          "h575": row["h575_occurrences"],
          "h576": row["h576_occurrences"],
          "calls": row["internal_calls"],
          "bad": row["unmapped_ops"]}
         for row in project_func["nine_v_entry_windows"]])
    add("game_func_lib_same_direct_service_closure",
        game_func["h575_direct_native_sites"] ==
        project_func["h575_direct_native_sites"] and
        game_func["h576_direct_native_sites"] ==
        project_func["h576_direct_native_sites"] and
        [(row["entry_offset"], row["h575_occurrences"],
          row["h576_occurrences"]) for row in game_func["nine_v_entry_windows"]] ==
        [(row["entry_offset"], row["h575_occurrences"],
          row["h576_occurrences"]) for row in project_func["nine_v_entry_windows"]],
        {"project_sha256": project_func["sha256"],
         "game_copy_sha256": game_func["sha256"],
         "h575_sites": project_func["h575_direct_native_sites"],
         "h576_sites": project_func["h576_direct_native_sites"]})

    # Read, hash, and extract only the previous production frontier facts.
    previous_manifest_sha = sha256_file(PREVIOUS_MANIFEST)
    previous_manifest = json.loads(PREVIOUS_MANIFEST.read_text(encoding="utf-8"))
    previous_receipt = json.loads(PREVIOUS_RECEIPT.read_text(encoding="utf-8"))
    log_lines = PREVIOUS_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
    frontier_lines = [line for line in log_lines
                      if "FIRST_HANDLER" in line or "FIRST_BLOCK" in line]
    add("previous_153_manifest_identity",
        previous_manifest_sha.lower() == EXPECTED_PREVIOUS_MANIFEST_SHA256.lower(),
        {"sha256": previous_manifest_sha,
         "status": previous_manifest.get("status")})
    add("previous_153_log_has_h576_frontier",
        any("FIRST_HANDLER" in line and "handler_index=576" in line and
            "handler_va=4305328" in line for line in frontier_lines) and
        any("FIRST_BLOCK" in line for line in frontier_lines),
        frontier_lines[-4:])
    previous_summary = {
        "manifest": str(PREVIOUS_MANIFEST),
        "manifest_sha256": previous_manifest_sha,
        "receipt": str(PREVIOUS_RECEIPT),
        "receipt_sha256": sha256_file(PREVIOUS_RECEIPT),
        "scene": previous_receipt.get("last_scene_module"),
        "last_scene": previous_receipt.get("last_scene"),
        "duration_sec": previous_receipt.get("duration_sec"),
        "pace_advance_count": previous_receipt.get("pace_advance_count"),
        "choice_sets": previous_receipt.get("choice_sets"),
        "clicked_choices": previous_receipt.get("clicked_choices"),
        "clicks": previous_receipt.get("clicks"),
        "target_reached": previous_receipt.get("target_reached"),
        "frontier_lines": frontier_lines[-4:],
    }

    # Original PE disassembly and imports.
    sys.path.insert(0, str(REVERSE))
    sys.path.insert(0, str(TOOLS))
    from pe_min import PE
    import capstone

    pe = PE(str(args.source))
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    md.detail = True

    def disasm(va: int, length: int) -> list[dict[str, Any]]:
        off = pe.rva_to_off(va - pe.image_base)
        if off is None:
            return []
        return [{"va": f"0x{ins.address:08X}", "bytes": ins.bytes.hex(),
                 "mnemonic": ins.mnemonic, "op_str": ins.op_str}
                for ins in md.disasm(pe.data[off:off + length], va)]

    def through_first_ret(instructions: list[dict[str, Any]]) -> list[dict[str, Any]]:
        for index, instruction in enumerate(instructions):
            if instruction["mnemonic"] == "ret":
                return instructions[:index + 1]
        return instructions

    h575_ins = through_first_ret(disasm(H575_VA, 0x30))
    h576_ins = through_first_ret(disasm(H576_VA, 0x30))
    helper_ins = disasm(HELPER_VA, 0x140)
    h575_text = [(i["mnemonic"], i["op_str"]) for i in h575_ins]
    h576_text = [(i["mnemonic"], i["op_str"]) for i in h576_ins]
    add("h575_full_function_frame_and_return",
        len(h575_text) >= 11 and
        h575_text[0] == ("mov", "ecx, dword ptr [esp + 4]") and
        ("mov", "edx, dword ptr [ecx + 4]") in h575_text and
        ("mov", "ecx, dword ptr [ecx]") in h575_text and
        ("mov", "dword ptr [ecx], esi") in h575_text and
        ("mov", "dword ptr [edx], eax") in h575_text and
        h575_text[-1] == ("ret", ""),
        h575_ins)
    add("h576_full_function_helper_and_zero_return",
        len(h576_text) >= 9 and
        h576_text[0] == ("mov", "eax, dword ptr [esp + 4]") and
        ("mov", "ecx, dword ptr [eax + 4]") in h576_text and
        ("mov", "edx, dword ptr [eax]") in h576_text and
        ("call", "0x436110") in h576_text and
        h576_text[-1] == ("ret", ""),
        h576_ins)
    helper_ops = [(int(i["va"], 16), i["mnemonic"], i["op_str"])
                  for i in helper_ins]
    helper_required = {
        (0x43611C, "mov", "ax, word ptr [esi + 0xcf6]"),
        (0x436123, "mov", "bp, word ptr [esi + 0xcf4]"),
        (0x43612E, "mov", "al, byte ptr [esi + 0xd6a]"),
        (0x436141, "mov", "al, byte ptr [esi + 0xb5c]"),
        (0x436164, "mov", "al, byte ptr [esi + 0xb1c]"),
        (0x43616E, "mov", "eax, dword ptr [esi + 0xb20]"),
        (0x4361DA, "mov", "eax, dword ptr [esi + 0x150]"),
        (0x4361E6, "call", "dword ptr [0x4ed41c]"),
        (0x4361F6, "call", "dword ptr [0x4ed410]"),
        (0x436214, "mov", "dword ptr [esi + 0x12c], eax"),
        (0x43621A, "mov", "dword ptr [esi + 0x130], ecx"),
        (0x43622A, "mov", "dword ptr [esi + 0x12c], edi"),
        (0x436230, "mov", "dword ptr [esi + 0x130], ebx"),
    }
    add("helper_source_has_transform_host_and_pair_paths",
        helper_required <= set(helper_ops),
        [{"va": f"0x{va:08X}", "mnemonic": m, "op_str": op}
         for va, m, op in helper_ops if va in
         {item[0] for item in helper_required}])
    imports = iat_symbols(pe, {IAT_CLIENT_TO_SCREEN, IAT_SET_CURSOR_POS})
    add("helper_iat_names_and_abi_targets",
        imports == {
            "0x004ED410": {"dll": "USER32.dll", "symbol": "SetCursorPos"},
            "0x004ED41C": {"dll": "USER32.dll", "symbol": "ClientToScreen"},
        }, imports)

    native_text = NATIVE_TJS.read_text(encoding="utf-8")
    adapter_text = ADAPTER_TJS.read_text(encoding="utf-8")
    presentation_text = PRESENTATION_TJS.read_text(encoding="utf-8")
    layer_cpp = LAYER_CPP.read_text(encoding="utf-8", errors="replace")
    window_cpp = WINDOW_CPP.read_text(encoding="utf-8", errors="replace")
    host_method = re.search(
        r"TJS_BEGIN_NATIVE_METHOD_DECL\(/\*func\. name\*/setCursorPos\)(.*?)"
        r"TJS_END_NATIVE_METHOD_DECL\(/\*func\. name\*/setCursorPos\)",
        layer_cpp, re.S)
    window_method = re.search(
        r"void TTVPWindowForm::SetCursorPos\(tjs_int x, tjs_int y\)\s*\{(.*?)\n\}",
        window_cpp, re.S)
    add("tjs_primary_layer_host_maps_to_win32_cursor_calls",
        host_method is not None and
        "_this->SetCursorPos(*param[0], *param[1])" in host_method.group(1) and
        window_method is not None and
        re.search(r"TranslateDrawAreaToWindow\s*\(\s*x\s*,\s*y\s*\)",
                  window_method.group(1)) is not None and
        re.search(r"::ClientToScreen\s*\(\s*GetHandle\(\)\s*,\s*&pt\s*\)",
                  window_method.group(1)) is not None and
        re.search(r"::SetCursorPos\s*\(\s*pt\.x\s*,\s*pt\.y\s*\)",
                  window_method.group(1)) is not None,
        {"layer_method": bool(host_method), "window_method": bool(window_method)})
    h576_start = native_text.find("function OTK10SourceAppCoordinateH576(framePtr)")
    host_pos = native_text.find("OTK10SourceAppCoordinateSetClientCursor(x, y)",
                                h576_start)
    bounds_pos = native_text.find("if (x < width && y < height)", h576_start)
    add("tjs_pair_update_follows_real_host_call",
        h576_start >= 0 and host_pos > h576_start and bounds_pos > host_pos and
        "OTK10_SOURCE_APP_COORDINATE_TYPED_GAP" in native_text,
        {"host_call_before_bounds_update": host_pos > 0 and bounds_pos > host_pos,
         "typed_gap": "OTK10_SOURCE_APP_COORDINATE_TYPED_GAP" in native_text})
    add("tjs_getter_writes_both_source_output_pointers",
        "function OTK10SourceAppCoordinateH575(framePtr)" in native_text and
        "OTK10Write32(outX, x);" in native_text and
        "OTK10Write32(outY, y);" in native_text and
        "return 0;" in native_text, None)
    add("tjs_host_point_mapping_preserves_signed_long",
        "var signedInput = OTK10SourceAppCoordinateSigned32(value);" in native_text and
        "var numerator = signedInput * targetExtent;" in native_text,
        "Win32 POINT coordinates use signed LONGs; pair bounds remain source words")
    add("adapter_vector_keys_and_collision_guard",
        all(token in adapter_text + native_text for token in (
            '"4305280"', '"4305328"',
            "OTK10SourceAppCoordinateH575Index = 575",
            "OTK10SourceAppCoordinateH576Index = 576",
            "OTK10_SOURCE_APP_COORDINATE_COLLISION",
            "OTK10SourceAppCoordinateAdapterInstall();",
            "existing === legacyH575")),
        {"native_handlers_table_present":
         'OTK10NativeHandlers["" + 4305280] = OTK10H575Real;' in
         presentation_text,
         "adapter_replaces_exact_legacy_h575_only":
         "existing === legacyH575" in adapter_text})

    # Execute original PE H575/H576/helper with only fake IAT imports.
    guest = run_guest(pe, args.unicorn_runtime)
    add("original_pe_guest_host_abi_and_pair_service", guest["ok"],
        [{"case": case["case"], "ok": case["ok"]}
         for case in guest["cases"]])
    source_after = sha256_file(args.source)
    add("original_pe_unchanged", source_after == source_before,
        {"before": source_before, "after": source_after})

    evidence = {
        "schema": "apeiria.ot213.app-coordinate-pair-source-guest/1",
        "thread": "Apeiria thread 213",
        "issue": "ISSUE-20261011-02",
        "source_exe": {"path": str(args.source),
                        "sha256_before": source_before,
                        "sha256_after": source_after},
        "handler_contract": {
            "H575": {"index": H575_INDEX, "va": f"0x{H575_VA:08X}",
                     "frame": "[out_x_ptr,out_y_ptr]", "return": 0,
                     "behavior": "unconditional pair writes from app+0x12C/+0x130"},
            "H576": {"index": H576_INDEX, "va": f"0x{H576_VA:08X}",
                     "frame": "[x,y]", "helper": f"0x{HELPER_VA:08X}",
                     "return": 0},
            "original_app_global_slot": f"0x{APP_GLOBAL_SLOT:08X}",
            "constructor_initial_fields": {
                "app+0xCF4": 640, "app+0xCF6": 480,
                "app+0xD6A": 0, "app+0x12C": -1, "app+0x130": -1,
                "evidence": ["PE 0x47A2B1", "PE 0x47A2BA",
                             "PE 0x47A3FB", "PE 0x47A496",
                             "PE 0x47A49C"],
            },
            "other_app_fields":
                "app object/HWND identity and mode-1 transform fields are not mapped",
        },
        "source_disassembly": {
            "H575": h575_ins,
            "H576": h576_ins,
            "helper_0x436110_to_0x43623D": helper_ins,
            "iat_symbols": imports,
        },
        "func_lib_closure": {
            "project_source": project_func,
            "game_copy": game_func,
            "handler_features_h576": h576_feature,
            "handler_vlink_h576": h576_vlink,
            "interpretation":
                "the nine handler_vlink V entry windows each see one H575 and H576; "
                "they share four direct H575 sites and one direct H576 site; "
                "the H576 native opcode is func_lib+0x21488",
        },
        "previous_production_frontier": previous_summary,
        "host_api_source": {
            "TJS": str(LAYER_CPP),
            "WindowForm": str(WINDOW_CPP),
            "verified_route":
                "Layer.setCursorPos -> LayerManager -> WindowForm::SetCursorPos "
                "-> ClientToScreen(current HWND, POINT*) -> SetCursorPos",
            "candidate_adaptation":
                "mode 0 uses primary layer image geometry (source 640x480 to "
                "current renderer layer); mode 1 stays typed-gap in TJS",
        },
        "tjs_sources": {
            "native": {"path": str(NATIVE_TJS),
                       "sha256": sha256_file(NATIVE_TJS)},
            "adapter": {"path": str(ADAPTER_TJS),
                        "sha256": sha256_file(ADAPTER_TJS)},
        },
        "guest_execution": guest,
        "checks": checks,
        "ok": all(check["ok"] for check in checks),
        "limits": [
            "Unicorn guest uses synthetic app storage and fake Win32 IAT stubs; it does not prove a running TVP app.",
            "Mode-1 geometry fields and absolute-screen host binding remain typed-gap in the TJS projection.",
            "The candidate projection is pair-scoped; it is not identity-mapped to original global slot 0x503248.",
        ],
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(evidence, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({"output": str(output), "ok": evidence["ok"],
                      "checks": len(checks),
                      "failed": [item["name"] for item in checks
                                 if not item["ok"]]},
                     ensure_ascii=False))
    return 0 if evidence["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
