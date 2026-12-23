#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OT K10 version adapter.

Reads the frozen OT source profile, the existing OT source-IR package and the
preserved OT-roundtrip source tree, then emits:

  * candidate/game/ot_bundle.tjs   - local TJS data bundle for the shared
                                     RVMEntry/RVMStep and RSobCopyRelocate
  * candidate/ot_contract.json     - safe, numeric OT-vs-R contract facts
  * candidate/build_summary.json   - safe build summary

The adapter is a profile/initial-state adapter, not a VM.  It never prints
source text, source bytes or dialogue.  All source reads are local and
read-only.  The only executable data it writes is the local candidate bundle.

The OT native vector is read from the OT EXE registration artifact.  No R
native vector, R address table, R initial-state bank or R scene bundle is
consumed.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import struct
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA_BUNDLE = "ot-k10-scene-bundle/1"
SCHEMA_CONTRACT = "ot-k10-version-contract/1"
SCHEMA_SUMMARY = "ot-k10-build-summary/1"

ROOT = Path(__file__).resolve().parents[4]
H = Path(__file__).resolve().parent
DEFAULT_WORKSPACE = str(H)
DEFAULT_SOURCE_ROOT = str(
    ROOT / "临时" / "ISSUE-20261011-02" / "four-source-preservation-20261025-01" / "OT-roundtrip"
)
DEFAULT_OLD_PROFILE = str(
    ROOT
    / "子代理工作区"
    / "ISSUE-20261011-02"
    / "r-local-return-and-conditional-20261019"
    / "real32-new-provider-20261025-01"
    / "85-v2-ot-source-profile-20261027"
    / "real-profile-root01"
)
DEFAULT_OLD_IR = str(
    ROOT / "子代理工作区" / "ISSUE-20261010-06" / "module-b0" / "ir-final-01"
)
DEFAULT_LOADER = str(
    ROOT
    / "工程"
    / "我们没有翅膀——格雷塔迦露德与柳木原"
    / "编程组"
    / "工具"
    / "lucifen_sob_loader.py"
)
DEFAULT_EXE = r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE"
DEFAULT_SCENE = "s00_00"
DEFAULT_SCENE_CORPUS = str(
    ROOT
    / "工程"
    / "我们没有翅膀——格雷塔迦露德与柳木原"
    / "资源组"
    / "剧本"
    / "scene_ot.jsonl"
)

# Fixed guest-memory layout.  The values are documented in the contract and in
# ot_scene_bridge.tjs.  They are only addresses inside the candidate-owned
# guest memory, not original-engine addresses.
BASES = {
    "variable": 0x60000000,
    "array": 0x60010000,
    "symbol": 0x60020000,
    "context": 0x60030000,
    "stack": 0x60040000,
    "func": 0x51000000,
    "module": 0x52000000,
    "function_source": 0x55000000,
    "module_source": 0x55100000,
    "zero_page": 0x00000000,
}
SIZES = {
    "variable": 0x00002000,
    "array": 0x00001000,
    "symbol": 0x00001000,
    "context": 0x00000100,
    "stack": 0x00010000,
    "func": 0x00040000,
    "module": 0x00010000,
    "function_source": 0x00080000,
    "module_source": 0x00010000,
    "zero_page": 0x00000008,
}


class AdapterError(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(code + (":" + detail if detail else ""))
        self.code = code
        self.detail = detail


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(text)


def load_loader(path: Path):
    if not path.is_file():
        raise AdapterError("E_DEPENDENCY", "lucifen_sob_loader.py missing")
    spec = importlib.util.spec_from_file_location("ot_k10_sob_loader", str(path))
    if spec is None or spec.loader is None:
        raise AdapterError("E_DEPENDENCY", "cannot load lucifen_sob_loader.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def find_manifest_entry(manifest: Dict[str, Any], module: str) -> Dict[str, Any]:
    for key in ("code_containers", "declarations", "non_sob_files"):
        for entry in manifest.get(key, []):
            if entry.get("module") == module:
                return entry
    raise AdapterError("E_MANIFEST_ENTRY", module)


def find_profile_module(profile: Dict[str, Any], module: str) -> Dict[str, Any]:
    for entry in profile.get("modules", []):
        if entry.get("module") == module:
            return entry
    raise AdapterError("E_PROFILE_MODULE", module)


def verify_source_file(source_root: Path, entry: Dict[str, Any]) -> bytes:
    ref = entry.get("source_ref") or {}
    path = source_root / ref.get("path", entry.get("module", ""))
    if not path.is_file():
        raise AdapterError("E_SOURCE_MISSING", str(path))
    data = path.read_bytes()
    if len(data) != ref.get("bytes"):
        raise AdapterError("E_SOURCE_SIZE", entry.get("module", ""))
    if sha_bytes(data) != ref.get("sha256"):
        raise AdapterError("E_SOURCE_SHA", entry.get("module", ""))
    return data


def words_from_bytes(data: bytes) -> Tuple[List[int], int]:
    words: List[int] = []
    for index in range(0, len(data), 4):
        chunk = data[index:index + 4]
        words.append(int.from_bytes(chunk.ljust(4, b"\x00"), "little"))
    return words, len(data)


def tjs_string(value: str) -> str:
    out = ['"']
    for ch in value:
        code = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif 32 <= code <= 126:
            out.append(ch)
        elif code <= 0xFFFF:
            out.append("\\x%04x" % code)
        else:
            code -= 0x10000
            out.append("\\x%04x" % (0xD800 + (code >> 10)))
            out.append("\\x%04x" % (0xDC00 + (code & 0x3FF)))
    out.append('"')
    return "".join(out)


def tjs_value(value: Any) -> str:
    if value is None:
        return "void"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        # TJS2 integer literals are signed 32-bit in practice.  Encode u32
        # values above 0x7fffffff as their signed counterpart; the bridge
        # masks before extracting bytes.
        if 0 <= value <= 0xFFFFFFFF and value > 0x7FFFFFFF:
            value -= 0x100000000
        return str(value)
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, str):
        return tjs_string(value)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(tjs_value(item) for item in value) + "]"
    if isinstance(value, dict):
        parts = []
        for key, item in value.items():
            if not isinstance(key, str) or not key.replace("_", "").isalnum():
                raise AdapterError("E_TJS_KEY", str(key))
            parts.append("%s:%s" % (key, tjs_value(item)))
        return "%[" + ",".join(parts) + "]"
    raise AdapterError("E_TJS_TYPE", type(value).__name__)


def table_pairs(table: Dict[int, int]) -> List[List[int]]:
    return [[int(site), int(value)] for site, value in sorted(table.items())]


def decode_static(cells: Sequence[int], widths: Dict[int, Optional[int]],
                  start_word: int = 0, limit: int = 64) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    word = start_word
    while len(out) < limit and word < len(cells):
        op = cells[word]
        width = widths.get(op)
        if not isinstance(width, int) or width <= 0:
            break
        operands = list(cells[word + 1:word + width])
        out.append({
            "codeoffset": word * 4,
            "op": op,
            "words": width,
            "operands": operands,
        })
        word += width
    return out


def media_counts(data: bytes) -> Dict[str, int]:
    patterns = {
        "pic": b"PIC\\",
        "sys": b"SYS\\",
        "se": b"SE\\",
        "bgm": b"BGM\\",
        "sound": b"SOUND\\",
        "voice": b"VOICE\\",
        "movie": b"MOVIE\\",
        "script": b"SCRIPT\\",
        "elg": b".ELG",
        "ogg": b".OGG",
        "wav": b".WAV",
        "png": b".PNG",
        "mpg": b".MPG",
        "avi": b".AVI",
    }
    return {name: data.count(pattern) for name, pattern in patterns.items()}


def scene_metadata(path: Path, scene_id: str) -> Dict[str, Any]:
    if not path.is_file():
        raise AdapterError("E_SCENE_CORPUS", str(path))
    with path.open("r", encoding="utf-8") as stream:
        for index, line in enumerate(stream):
            row = json.loads(line)
            if row.get("scene_id") != scene_id:
                continue
            safe = {
                "scene_id": row.get("scene_id"),
                "source": row.get("source"),
                "script": row.get("script"),
                "source_kind": row.get("source_kind"),
                "text_source": row.get("text_source"),
                "phase": row.get("phase"),
                "route": row.get("route"),
                "next": row.get("next"),
                "next_kind": row.get("next_kind"),
                "line_count": row.get("line_count"),
                "voice_count": row.get("voice_count"),
                "source_order_index": index,
            }
            return safe
    raise AdapterError("E_SCENE_ID", scene_id)


def build(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace).resolve()
    source_root = Path(args.source_root).resolve()
    old_profile_root = Path(args.old_profile).resolve()
    old_ir_root = Path(args.old_ir).resolve()
    out_dir = Path(args.out).resolve()
    summary_path = Path(args.summary).resolve()
    contract_path = Path(args.contract).resolve()
    scene_id = args.scene

    if not workspace.is_dir():
        raise AdapterError("E_WORKSPACE", str(workspace))
    if not source_root.is_dir():
        raise AdapterError("E_SOURCE_ROOT", str(source_root))
    if not old_profile_root.is_dir():
        raise AdapterError("E_OLD_PROFILE", str(old_profile_root))
    if not old_ir_root.is_dir():
        raise AdapterError("E_OLD_IR", str(old_ir_root))
    for path in (out_dir, summary_path, contract_path):
        if workspace not in path.parents and path != workspace:
            raise AdapterError("E_OUTSIDE_WORKSPACE", str(path))
    out_dir.mkdir(parents=True, exist_ok=True)

    profile_path = old_profile_root / "version_profile.json"
    manifest_path = old_profile_root / "source_manifest.json"
    metadata_path = old_profile_root / "metadata.json"
    declaration_path = old_profile_root / "source_manifest.json"
    registration_path = old_ir_root / "registration.json"
    procedures_path = old_ir_root / "procedures.json"
    instruction_manifest = old_ir_root / "manifest.json"
    for path in (profile_path, manifest_path, metadata_path, registration_path,
                 procedures_path, instruction_manifest):
        if not path.is_file():
            raise AdapterError("E_OLD_ARTIFACT", str(path))

    profile = read_json(profile_path)
    manifest = read_json(manifest_path)
    metadata = read_json(metadata_path)
    registration = read_json(registration_path)
    procedures = read_json(procedures_path)

    module = scene_id if scene_id.endswith(".sob") else scene_id + ".sob"
    if module not in {entry.get("module") for entry in manifest.get("code_containers", [])}:
        raise AdapterError("E_SCENE_MODULE", module)

    scene_entry = find_manifest_entry(manifest, module)
    func_entry = find_manifest_entry(manifest, "func_lib.sob")
    decl_entry = find_manifest_entry(manifest, "user_var.sob")
    scene_profile = find_profile_module(profile, module)
    func_profile = find_profile_module(profile, "func_lib.sob")

    scene_bytes = verify_source_file(source_root, scene_entry)
    func_bytes = verify_source_file(source_root, func_entry)
    decl_bytes = verify_source_file(source_root, decl_entry)

    if scene_profile["source_ref"]["sha256"] != scene_entry["source_ref"]["sha256"]:
        raise AdapterError("E_SOURCE_PROFILE_MISMATCH", module)
    if func_profile["source_ref"]["sha256"] != func_entry["source_ref"]["sha256"]:
        raise AdapterError("E_SOURCE_PROFILE_MISMATCH", "func_lib.sob")

    loader = load_loader(Path(args.loader).resolve())
    scene_container = loader.parse_container(scene_bytes, module)
    func_container = loader.parse_container(func_bytes, "func_lib.sob")
    declaration = loader.parse_sob1(decl_bytes)

    widths: Dict[int, Optional[int]] = {}
    for spec in metadata.get("opcode_specs", []):
        op = spec.get("op")
        words = spec.get("words")
        if isinstance(op, int):
            widths[op] = words if isinstance(words, int) else None
    if len(widths) != 47:
        raise AdapterError("E_OPCODE_SPEC", str(len(widths)))

    scene_words, scene_size = words_from_bytes(scene_bytes)
    func_words, func_size = words_from_bytes(func_bytes)
    decl_words, decl_size = words_from_bytes(decl_bytes)

    scene_static = decode_static(
        list(struct.unpack_from("<%dI" % (scene_container["ss"] // 4), scene_bytes,
                                scene_container["header"])),
        widths, 0, 24)
    func_cells = list(struct.unpack_from("<%dI" % (func_container["ss"] // 4), func_bytes,
                                         func_container["header"]))
    target_word = 139980 // 4
    func_target_static = decode_static(func_cells, widths, target_word, 24)

    first_native = None
    for item in func_target_static:
        if item["op"] == 5:
            first_native = item
            break
    if first_native is None:
        raise AdapterError("E_FIRST_NATIVE_NOT_FOUND", "func_lib.sob+139980")

    native_site = first_native["codeoffset"] + 4
    arg_site = first_native["codeoffset"] + 8
    dest_site = first_native["codeoffset"] + 12
    handler_index = func_container["maps"][1].get(native_site)
    if handler_index is None:
        raise AdapterError("E_NATIVE_RELOCATION", str(native_site))
    dest_offset = func_container["maps"][4].get(dest_site)

    reg_rows = registration.get("vector", [])
    if len(reg_rows) != 798:
        raise AdapterError("E_NATIVE_VECTOR_LENGTH", str(len(reg_rows)))
    native_vector: List[int] = []
    for index, row in enumerate(reg_rows):
        if row.get("vec_index") != index:
            raise AdapterError("E_NATIVE_VECTOR_ORDER", str(index))
        value = row.get("handler_va")
        if not isinstance(value, int) or value < 0 or value > 0xFFFFFFFF:
            raise AdapterError("E_NATIVE_VECTOR_VALUE", str(index))
        native_vector.append(value)
    unique_handlers = len(set(native_vector))
    if unique_handlers != registration.get("unique_handlers"):
        raise AdapterError("E_NATIVE_VECTOR_UNIQUE", str(unique_handlers))
    if handler_index >= len(native_vector):
        raise AdapterError("E_NATIVE_INDEX_RANGE", str(handler_index))
    handler_va = native_vector[handler_index]

    exe_path = Path(args.exe)
    exe_info: Dict[str, Any] = {
        "path": str(exe_path),
        "available": False,
        "sha256": registration.get("exe_sha256"),
        "bytes": registration.get("exe_bytes"),
        "registration_exe_match": None,
    }
    if exe_path.is_file():
        exe_hash = sha_file(exe_path)
        exe_info.update({
            "available": True,
            "sha256": exe_hash,
            "bytes": exe_path.stat().st_size,
            "registration_exe_match": exe_hash == registration.get("exe_sha256"),
        })
        if not exe_info["registration_exe_match"]:
            raise AdapterError("E_OT_EXE_MISMATCH", str(exe_path))

    bound = loader.bind_sob1(declaration, BASES["variable"], BASES["array"])
    bound_data = bytes(bound["data"])
    variable_addresses = [int(value) for value in bound["variable_addresses"]]
    array_slots = [int(value) for value in bound["array_slots"]]
    if len(variable_addresses) != 916 or len(array_slots) != 26:
        raise AdapterError("E_DECLARATION_LAYOUT", "%d/%d" %
                           (len(variable_addresses), len(array_slots)))
    array_slot_values = []
    type1_ordinal = 0
    for record in declaration["records"]:
        if record["type"] == 1:
            array_slot_values.append((BASES["variable"] + record["offset"]) & 0xFFFFFFFF)
            type1_ordinal += 1
    if len(array_slot_values) != len(array_slots):
        raise AdapterError("E_ARRAY_SLOTS", str(len(array_slot_values)))

    record_rows = [
        [record["index"], record["type"], record["flags"], record["offset"], record["extra"]]
        for record in declaration["records"]
    ]
    local_relocations = [
        [site, value] for site, value in sorted(declaration["local_relocations"].items())
    ]
    decl_initial_words, decl_initial_size = words_from_bytes(declaration["initial_data"])
    if decl_initial_size != len(declaration["initial_data"]):
        raise AdapterError("E_INITIAL_DATA_SIZE", str(decl_initial_size))

    symbols = [BASES["symbol"], BASES["symbol"] + 4, BASES["symbol"] + 8]
    vectors = [variable_addresses, native_vector, symbols]

    def relocated_checksum(container: Dict[str, Any], base: int, funcbase: int) -> Dict[str, Any]:
        header = container["header"]
        body = container["data"][header:header + container["se"]]
        out, trace = loader.relocate_buffer(
            body, container["maps"], container["ss"], base, funcbase, vectors)
        return {
            "checksum32": sum(out) & 0xFFFFFFFF,
            "sha256": sha_bytes(bytes(out)),
            "bytes": len(out),
            "relocations": len(trace),
        }

    expected_module = relocated_checksum(scene_container, BASES["module"], BASES["func"])
    expected_func = relocated_checksum(func_container, BASES["func"], BASES["func"])
    expected_decl = {
        "checksum32": sum(bound_data) & 0xFFFFFFFF,
        "sha256": sha_bytes(bound_data),
        "bytes": len(bound_data),
    }
    expected = {
        "module_relocation": expected_module,
        "func_lib_relocation": expected_func,
        "declaration": expected_decl,
        "native_vector_count": len(native_vector),
        "native_vector_first": native_vector[0] if native_vector else None,
        "native_vector_last": native_vector[-1] if native_vector else None,
    }

    scene_meta = scene_metadata(Path(args.scene_corpus).resolve(),
                                "ot_" + scene_id.replace(".sob", ""))
    if scene_meta.get("script") != scene_id.replace(".sob", ""):
        raise AdapterError("E_SCENE_CORPUS_SCRIPT", str(scene_meta.get("script")))
    # A non-zero corpus index is allowed only as an explicit corpus link or
    # representative scene; the candidate never claims it is the legal opening.

    procedure = None
    for row in procedures.get("procedures", []):
        if row.get("module") == "func_lib.sob" and row.get("codeoffset") == 139980:
            procedure = row
            break
    if procedure is None:
        raise AdapterError("E_PROCEDURE", "func_lib.sob@139980")

    scene_media = media_counts(scene_bytes)
    func_media = media_counts(func_bytes)
    module_native_indices = sorted(set(scene_container["maps"][1].values()) |
                                   set(func_container["maps"][1].values()))

    scene_table_counts = [len(table) for table in scene_container["maps"]]
    func_table_counts = [len(table) for table in func_container["maps"]]
    first_scene_static = scene_static[:12]
    first_func_static = func_target_static[:16]

    contract: Dict[str, Any] = {
        "schema": SCHEMA_CONTRACT,
        "status": "contract_derived_static_runtime_not_yet_verified",
        "generated_by": "ot_version_adapter.py",
        "profile": {
            "path": str(profile_path),
            "sha256": sha_file(profile_path),
            "schema": profile.get("schema"),
            "profile_id": profile.get("profile_id"),
            "status": profile.get("status"),
        },
        "source": {
            "root": str(source_root),
            "root_name": profile.get("source_ref", {}).get("root_name"),
            "file_count": profile.get("source_ref", {}).get("file_count"),
            "total_bytes": profile.get("source_ref", {}).get("total_bytes"),
            "rows_digest": profile.get("source_ref", {}).get("rows_digest"),
            "manifest_sha256": sha_file(manifest_path),
            "manifest_schema": profile.get("versions", {}).get("manifest_schema"),
            "integrity_status": profile.get("integrity", {}).get("status"),
            "profile_counts": profile.get("counts"),
            "format_inventory": profile.get("format_inventory"),
            "rechecked": {
                "scene": {"module": module, "sha256": scene_entry["source_ref"]["sha256"],
                          "bytes": scene_entry["source_ref"]["bytes"]},
                "func_lib": {"module": "func_lib.sob", "sha256": func_entry["source_ref"]["sha256"],
                             "bytes": func_entry["source_ref"]["bytes"]},
                "declaration": {"module": "user_var.sob", "sha256": decl_entry["source_ref"]["sha256"],
                                "bytes": decl_entry["source_ref"]["bytes"]},
            },
        },
        "version_signature": {
            "engine_family": "Lucifen Easy Game System DX",
            "supported_ot_code_formats": ["SOB0", "SOB2"],
            "supported_ot_declaration_formats": ["SOB1"],
            "tob0_record_streams_in_ot": len(profile.get("tob0_record_streams", [])),
            "container_layout": "magic|u32 table_size|six tables|u32 ss|u32 se|code[header,header+ss)|data[header,header+se)",
            "table_semantics": ["user_variable_record", "native_vector", "named_symbol",
                                "func_lib_buffer", "module_buffer", "rejected"],
            "opcode_count": 47,
            "opcode_spec_sha256": sha_bytes(json.dumps(metadata.get("opcode_specs"), sort_keys=True).encode("utf-8")),
            "ot_exe": exe_info,
            "native_vector_length": len(native_vector),
            "native_vector_unique": unique_handlers,
            "native_vector_sha256": sha_bytes(struct.pack("<%dI" % len(native_vector), *native_vector)),
            "native_registration_sha256": sha_file(registration_path),
            "native_registration_evidence": registration.get("evidence_level"),
            "not_copied_from_r": True,
        },
        "source_ownership": {
            "ot_code_containers": 412,
            "ot_declarations": 1,
            "ot_all_files": 413,
            "scene": {
                "id": scene_meta.get("scene_id"),
                "module": module,
                "sha256": scene_entry["source_ref"]["sha256"],
                "bytes": scene_entry["source_ref"]["bytes"],
                "header_bytes": scene_profile["container"]["header_bytes"],
                "code_bytes": scene_profile["container"]["code_bytes"],
                "code_word_count": scene_profile["container"]["code_word_count"],
                "string_data_bytes": scene_profile["container"]["string_data_bytes"],
                "table_counts": scene_table_counts,
                "relocation_sites": scene_profile["container"]["relocation_sites"],
            },
            "func_lib": {
                "module": "func_lib.sob",
                "sha256": func_entry["source_ref"]["sha256"],
                "bytes": func_entry["source_ref"]["bytes"],
                "header_bytes": func_profile["container"]["header_bytes"],
                "code_bytes": func_profile["container"]["code_bytes"],
                "code_word_count": func_profile["container"]["code_word_count"],
                "string_data_bytes": func_profile["container"]["string_data_bytes"],
                "table_counts": func_table_counts,
                "relocation_sites": func_profile["container"]["relocation_sites"],
            },
            "not_consumed": ["R TOB0 bundle", "R native vector", "R initial-state bank",
                             "OTV", "OTA", "OTP"],
        },
        "declared_initial_state": {
            "origin": "OT user_var.sob (SOB1)",
            "sha256": decl_entry["source_ref"]["sha256"],
            "bytes": decl_entry["source_ref"]["bytes"],
            "record_count": len(declaration["records"]),
            "initial_data_bytes": len(declaration["initial_data"]),
            "initial_data_sha256": sha_bytes(declaration["initial_data"]),
            "bound_initial_data_sha256": sha_bytes(bound_data),
            "local_relocations": len(declaration["local_relocations"]),
            "types": {str(t): sum(1 for r in declaration["records"] if r["type"] == t)
                      for t in sorted({r["type"] for r in declaration["records"]})},
            "flags": {str(f): sum(1 for r in declaration["records"] if r["flags"] == f)
                      for f in sorted({r["flags"] for r in declaration["records"]})},
            "variable_record_base": BASES["variable"],
            "array_pointer_base": BASES["array"],
            "type1_pointer_slots": len(array_slots),
            "not_r_bank": True,
        },
        "relocation_and_control_flow": {
            "scene": {
                "table_counts": scene_table_counts,
                "first_instructions": first_scene_static,
                "entry_codeoffset": 0,
                "procedure_id": module + "@00000000",
                "instruction_count": scene_profile["ir"]["instruction_count"],
                "native_call_sites": scene_profile["ir"]["native_call_sites"],
            },
            "func_lib_target": {
                "procedure_id": procedure.get("id"),
                "codeoffset": 139980,
                "instruction_count": procedure.get("instruction_count"),
                "first_instructions": first_func_static,
                "first_native_site": first_native["codeoffset"],
                "first_native_site_fileoffset": func_profile["container"]["header_bytes"] + first_native["codeoffset"],
            },
            "static_trace": {
                "instructions": profile.get("counts", {}).get("instructions"),
                "edges": 901948,
                "procedures": len(procedures.get("procedures", [])),
                "note": "static graph is not executed-step evidence",
            },
            "unknown_preservation": profile.get("unknown_preservation"),
            "null_control_slot_policy": "never map null slot to offset zero",
        },
        "native_calls": {
            "total_sites": profile.get("unknown_preservation", {}).get("native_call_sites"),
            "distinct_corpus_handlers": 341,
            "max_corpus_index": 788,
            "module_native_indices": module_native_indices,
            "module_native_index_count": len(module_native_indices),
            "vector_length": len(native_vector),
            "vector_unique": unique_handlers,
            "first_expected": {
                "module": "func_lib.sob",
                "codeoffset": first_native["codeoffset"],
                "fileoffset": func_profile["container"]["header_bytes"] + first_native["codeoffset"],
                "opcode": 5,
                "handler_site": native_site,
                "handler_index": handler_index,
                "handler_va": handler_va,
                "handler_name_status": "unresolved_in_existing_evidence",
                "arg_site": arg_site,
                "arg_pointer_is_runtime_stack": True,
                "dest_site": dest_site,
                "dest_offset": dest_offset,
                "arg_pointer_static_value": first_native["operands"][1] if len(first_native["operands"]) > 1 else None,
            },
            "supported_handlers": [],
            "block_policy": "unknown native call throws OTK10_NATIVE_UNRESOLVED; no no-op, no zero fill",
        },
        "scene_selection": {
            "scene_id": scene_meta.get("scene_id"),
            "module": module,
            "phase": scene_meta.get("phase"),
            "route": scene_meta.get("route"),
            "next": scene_meta.get("next"),
            "next_kind": scene_meta.get("next_kind"),
            "line_count": scene_meta.get("line_count"),
            "voice_count": scene_meta.get("voice_count"),
            "source_order_index": scene_meta.get("source_order_index"),
            "representative_scene": True,
            "opening_proven": False,
            "selection_basis": "scene_ot.jsonl entry; old recipe has NO_EXPLICIT_SCENE_INDEX, so this is a representative scene, not a legal-opening claim",
        },
        "media": {
            "scene_counts": scene_media,
            "func_lib_counts": func_media,
            "assets_loaded": 0,
            "r_media_catalog_used": False,
            "note": "counts are byte-pattern occurrences in the real OT module/func_lib; no asset bytes or dialogue are emitted",
        },
        "shared_capabilities": {
            "vm": ["RVMEntry", "RVMStep"],
            "relocation": ["RSobContainerRead", "RSobCopyRelocate"],
            "evidence": "frozen K09 backend modules; format-generic SOB reader/relocator and 47-opcode VM",
            "not_copied": ["R VM native vector", "R initial-state bank", "R scene bundle"],
        },
        "expected_runtime_checks": expected,
        "limitations": [
            "static contract only until the candidate run completes",
            "first native handler 28 has no semantic mapping in existing OT evidence",
            "no rendering, audio, scene completion or legal-opening claim",
            "one representative scene module only; no route/extrapolation",
        ],
    }

    bundle: Dict[str, Any] = {
        "schema": SCHEMA_BUNDLE,
        "source": {
            "root_name": profile.get("source_ref", {}).get("root_name"),
            "profile_sha256": sha_file(profile_path),
            "manifest_sha256": sha_file(manifest_path),
            "file_count": profile.get("source_ref", {}).get("file_count"),
            "total_bytes": profile.get("source_ref", {}).get("total_bytes"),
        },
        "scene": {
            "id": scene_meta.get("scene_id"),
            "module": module,
            "sha256": scene_entry["source_ref"]["sha256"],
            "size": scene_size,
            "header": scene_container["header"],
            "ss": scene_container["ss"],
            "se": scene_container["se"],
            "table_counts": scene_table_counts,
            "maps": [table_pairs(scene_container["maps"][i]) for i in range(6)],
            "source_words": scene_words,
            "tail_bytes": scene_size,
            "first_instructions": first_scene_static,
        },
        "func_lib": {
            "module": "func_lib.sob",
            "sha256": func_entry["source_ref"]["sha256"],
            "size": func_size,
            "header": func_container["header"],
            "ss": func_container["ss"],
            "se": func_container["se"],
            "table_counts": func_table_counts,
            "maps": [table_pairs(func_container["maps"][i]) for i in range(6)],
            "source_words": func_words,
            "tail_bytes": func_size,
            "first_instructions": first_func_static,
            "target_codeoffset": 139980,
        },
        "declaration": {
            "sha256": decl_entry["source_ref"]["sha256"],
            "size": decl_size,
            "initial_words": decl_initial_words,
            "initial_bytes": decl_initial_size,
            "records": record_rows,
            "local_relocations": local_relocations,
            "variable_addresses": variable_addresses,
            "array_slots": array_slots,
            "array_slot_values": array_slot_values,
        },
        "native": {
            "vector": native_vector,
            "count": len(native_vector),
            "unique": unique_handlers,
            "exe_sha256": registration.get("exe_sha256"),
            "registration_sha256": sha_file(registration_path),
        },
        "symbols": [BASES["symbol"] + 0, BASES["symbol"] + 4, BASES["symbol"] + 8],
        "bases": dict(BASES),
        "sizes": dict(SIZES),
        "entry": {
            "module_base": BASES["module"],
            "codeoffset": 0,
            "stack_base": BASES["stack"],
            "context_base": BASES["context"],
        },
        "expected_first_native": contract["native_calls"]["first_expected"],
        "expected": expected,
        "scene_meta": scene_meta,
        "shared": contract["shared_capabilities"],
    }

    bundle_text = (
        "// generated by ot_version_adapter.py; local data only\n"
        "var OTK10Bundle = " + tjs_value(bundle) + ";\n"
        "global.OTK10Bundle = OTK10Bundle;\n"
        "global.OTK10BundleReady = 1;\n"
    )
    write_text(out_dir / "ot_bundle.tjs", bundle_text)
    write_text(contract_path, json.dumps(contract, ensure_ascii=False, indent=2) + "\n")

    summary = {
        "schema": SCHEMA_SUMMARY,
        "status": "built",
        "scene": contract["scene_selection"],
        "source": contract["source"],
        "version_signature": contract["version_signature"],
        "declaration": contract["declared_initial_state"],
        "first_expected": contract["native_calls"]["first_expected"],
        "bundle": {
            "path": str(out_dir / "ot_bundle.tjs"),
            "sha256": sha_file(out_dir / "ot_bundle.tjs"),
            "bytes": (out_dir / "ot_bundle.tjs").stat().st_size,
        },
        "contract": {
            "path": str(contract_path),
            "sha256": sha_file(contract_path),
            "bytes": contract_path.stat().st_size,
        },
        "scene_static": contract["relocation_and_control_flow"]["scene"],
        "func_lib_static": contract["relocation_and_control_flow"]["func_lib_target"],
        "expected_runtime_checks": expected,
        "media": contract["media"],
        "limitations": contract["limitations"],
    }
    write_text(summary_path, json.dumps(summary, ensure_ascii=False, indent=2) + "\n")

    print(json.dumps({
        "status": "ok",
        "scene": contract["scene_selection"]["scene_id"],
        "scene_sha256": scene_entry["source_ref"]["sha256"],
        "func_lib_sha256": func_entry["source_ref"]["sha256"],
        "declaration_records": contract["declared_initial_state"]["record_count"],
        "native_vector": len(native_vector),
        "first_handler_index": handler_index,
        "first_handler_va": handler_va,
        "bundle_bytes": (out_dir / "ot_bundle.tjs").stat().st_size,
        "contract": str(contract_path),
        "summary": str(summary_path),
    }, ensure_ascii=False, sort_keys=True))
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="OT K10 version adapter / local scene bundle builder")
    sub = parser.add_subparsers(dest="command", required=True)
    build_parser = sub.add_parser("build")
    build_parser.add_argument("--workspace", default=DEFAULT_WORKSPACE)
    build_parser.add_argument("--source-root", default=DEFAULT_SOURCE_ROOT)
    build_parser.add_argument("--old-profile", default=DEFAULT_OLD_PROFILE)
    build_parser.add_argument("--old-ir", default=DEFAULT_OLD_IR)
    build_parser.add_argument("--loader", default=DEFAULT_LOADER)
    build_parser.add_argument("--exe", default=DEFAULT_EXE)
    build_parser.add_argument("--scene", default=DEFAULT_SCENE)
    build_parser.add_argument("--scene-corpus", default=DEFAULT_SCENE_CORPUS)
    build_parser.add_argument("--out", default=str(H / "candidate" / "game"))
    build_parser.add_argument("--summary", default=str(H / "candidate" / "build_summary.json"))
    build_parser.add_argument("--contract", default=str(H / "candidate" / "ot_contract.json"))
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            return build(args)
    except AdapterError as exc:
        print(json.dumps({"status": "error", "code": exc.code, "detail": exc.detail},
                         ensure_ascii=False, sort_keys=True))
        return 3
    except Exception as exc:  # sanitized; never echo source text
        print(json.dumps({"status": "error", "code": "E_INTERNAL",
                          "detail": type(exc).__name__ + ":" + str(exc)[:160]},
                         ensure_ascii=False, sort_keys=True))
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
