#!/usr/bin/env python3
"""Build a local fresh declaration-bank package from a local user_var.sob.

The only SOB1 parser/binder used here are lucifen_sob_loader.parse_sob1 and
lucifen_sob_loader.bind_sob1.  This module never re-implements SOB1 parsing.

The generated TJS package contains the SOB1 initial-data image (after the
loader's local relocation binding).  It is therefore a local, sensitive
artifact and is written only when this CLI is run on the local machine.  The
module source itself contains no game bytes.

Status is deliberately declaration_initialized, fresh_scene_ready=false and
cold_boot_complete=false.  Bytes for unknown regions are never synthesized.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple


SCHEMA = "r-cold-declaration-bank-package/1"
MANIFEST_SCHEMA = "r-cold-declaration-bank-manifest/1"
STATUS = "declaration_initialized"
PACKAGE_VAR = "RColdDeclarationBankData"
PACKAGE_FILENAME = "cold_declaration_bank_data.tjs"
MANIFEST_FILENAME = "cold_declaration_bank_manifest.json"

DEFAULT_BASE = 0x71000000
U32_MAX = 0xFFFFFFFF
U32_LIMIT = 0x100000000
DEFAULT_LOADER_REL = Path(
    "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/lucifen_sob_loader.py"
)


class GenerationError(RuntimeError):
    """A deterministic build/input/output error with a stable code prefix."""


class OutputNotFresh(GenerationError):
    """The requested output directory already contains data."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _require_u32(value: Any, code: str) -> int:
    if not _is_int(value) or value < 0 or value > U32_MAX:
        raise GenerationError(code)
    return int(value)


def _require_mapping(value: Any, code: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise GenerationError(code)
    return value


def _align_up(value: int, alignment: int) -> int:
    return (value + alignment - 1) // alignment * alignment


def _is_relative_to(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _load_loader(loader_path: Path):
    loader_path = loader_path.resolve()
    if not loader_path.is_file():
        raise GenerationError("LUCIFEN_LOADER_NOT_FOUND:%s" % loader_path)
    spec = importlib.util.spec_from_file_location(
        "lucifen_sob_loader_cold_bank_runtime", str(loader_path)
    )
    if spec is None or spec.loader is None:
        raise GenerationError("LUCIFEN_LOADER_IMPORT_FAILED:%s" % loader_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    except Exception as exc:  # loader import must not partially succeed
        raise GenerationError("LUCIFEN_LOADER_IMPORT_FAILED:%s" % exc) from exc
    for name in ("parse_sob1", "bind_sob1"):
        if not callable(getattr(module, name, None)):
            raise GenerationError("LUCIFEN_LOADER_API_MISSING:%s" % name)
    return module


def _resolve_source(source: Path) -> Path:
    source = source.expanduser()
    if source.is_dir():
        source = source / "user_var.sob"
    source = source.resolve()
    if not source.is_file():
        raise GenerationError("SOURCE_SOB1_NOT_FOUND:%s" % source)
    return source


def _choose_layout(
    base: Optional[int], arraybase: Optional[int], initial_size: int, array_count: int
) -> Tuple[int, int, int]:
    array_bytes = array_count * 4
    chosen_base = DEFAULT_BASE if base is None else base
    chosen_base = _require_u32(chosen_base, "LAYOUT_BASE_INVALID")

    if arraybase is None:
        chosen_array = _align_up(chosen_base + initial_size, 16)
        if array_bytes > 0 and chosen_array <= chosen_base:
            chosen_array = chosen_base + 16
    else:
        chosen_array = arraybase
    chosen_array = _require_u32(chosen_array, "LAYOUT_ARRAYBASE_INVALID")

    if chosen_base % 4 != 0:
        raise GenerationError("LAYOUT_ALIGNMENT:base")
    if chosen_array % 4 != 0:
        raise GenerationError("LAYOUT_ALIGNMENT:arraybase")

    initial_end = chosen_base + initial_size
    array_end = chosen_array + array_bytes
    if initial_end > U32_LIMIT:
        raise GenerationError("LAYOUT_OVERFLOW:initial")
    if array_end > U32_LIMIT:
        raise GenerationError("LAYOUT_OVERFLOW:array_vector")

    if initial_size > 0 and array_bytes > 0:
        if chosen_base < array_end and chosen_array < initial_end:
            raise GenerationError("LOGICAL_REGION_OVERLAP")

    return chosen_base, chosen_array, array_bytes


def _parse_with_loader(loader, source_bytes: bytes) -> Mapping[str, Any]:
    try:
        decl = loader.parse_sob1(source_bytes)
    except Exception as exc:
        raise GenerationError("SOB1_PARSE_FAILED:%s" % exc) from exc
    if not isinstance(decl, Mapping):
        raise GenerationError("SOB1_PARSE_FAILED:non-mapping-result")
    return decl


def _bind_with_loader(loader, decl: Mapping[str, Any], base: int, arraybase: int) -> Mapping[str, Any]:
    try:
        bound = loader.bind_sob1(decl, base, arraybase)
    except Exception as exc:
        raise GenerationError("SOB1_BIND_FAILED:%s" % exc) from exc
    if not isinstance(bound, Mapping):
        raise GenerationError("SOB1_BIND_FAILED:non-mapping-result")
    return bound


def _validate_record_header(record: Mapping[str, Any], initial_size: int, index: int) -> None:
    if not isinstance(record, Mapping):
        raise GenerationError("DECLARATION_RECORD_INVALID:%d" % index)
    record_type = record.get("type")
    flags = record.get("flags")
    offset = record.get("offset")
    extra = record.get("extra")
    fileoffset = record.get("fileoffset")
    if not _is_int(record_type) or not 0 <= record_type <= 0xFF:
        raise GenerationError("DECLARATION_RECORD_TYPE_INVALID:%d" % index)
    if not _is_int(flags) or not 0 <= flags <= 0xFF:
        raise GenerationError("DECLARATION_RECORD_FLAGS_INVALID:%d" % index)
    if not _is_int(offset) or offset < 0 or offset + 4 > initial_size:
        raise GenerationError("DECLARATION_RECORD_RANGE:%d" % index)
    if not _is_int(extra) or not 0 <= extra <= U32_MAX:
        raise GenerationError("DECLARATION_RECORD_EXTRA_INVALID:%d" % index)
    if not _is_int(fileoffset) or fileoffset < 0:
        raise GenerationError("DECLARATION_RECORD_FILEOFFSET_INVALID:%d" % index)


def _provenance_segments(
    initial_data: bytes,
    bound_data: bytes,
    base: int,
    relocations: Sequence[Mapping[str, Any]],
) -> List[Dict[str, Any]]:
    ordered = sorted(relocations, key=lambda row: int(row["site"]))
    segments: List[Dict[str, Any]] = []
    cursor = 0

    def add(start: int, end: int, row: Optional[Mapping[str, Any]] = None) -> None:
        if end <= start:
            return
        payload = bound_data[start:end]
        if row is None:
            segments.append(
                {
                    "base": base + start,
                    "size": end - start,
                    "origin": "SOB1.initial_data",
                    "source_offset": start,
                    "relocated": 0,
                    "sha256": _sha256(payload),
                }
            )
        else:
            segments.append(
                {
                    "base": base + start,
                    "size": end - start,
                    "origin": "bind_sob1.local_relocations",
                    "source_offset": start,
                    "relocated": 1,
                    "site": int(row["site"]),
                    "local_offset": int(row["local_offset"]),
                    "original_word": int(row["original_word"]),
                    "bound_word": int(row["bound_word"]),
                    "sha256": _sha256(payload),
                }
            )

    for row in ordered:
        site = int(row["site"])
        if site < cursor:
            raise GenerationError("RELOCATION_OVERLAP:%d" % site)
        add(cursor, site)
        add(site, site + 4, row)
        cursor = site + 4
    add(cursor, len(bound_data))
    return segments


def _unknown_entries(arraybase: int, array_bytes: int) -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []
    if array_bytes > 0:
        entries.append(
            {
                "id": "array_vector_contents",
                "status": "unknown",
                "base": arraybase,
                "size": array_bytes,
                "reason": (
                    "parse_sob1/bind_sob1 expose array slot addresses, but no "
                    "defined array-vector bytes are present in the SOB1 initial-data "
                    "image for this module to copy"
                ),
            }
        )
    entries.extend(
        [
            {
                "id": "global_bank_0_mapping",
                "status": "unknown",
                "reason": (
                    "global bank 0 uses its own descriptor/vector layer at 0x5355f0; "
                    "the cold declaration bank has no evidence of equivalence"
                ),
            },
            {
                "id": "global_bank_1_mapping",
                "status": "unknown",
                "reason": (
                    "global bank 1 uses its own descriptor/vector layer at 0x5355ec; "
                    "the cold declaration bank has no evidence of equivalence"
                ),
            },
            {
                "id": "global_bank_2_mapping",
                "status": "unknown",
                "reason": (
                    "global bank 2 uses its own descriptor/vector layer at 0x5355e8; "
                    "the cold declaration bank has no evidence of equivalence"
                ),
            },
            {
                "id": "manager_plus_0x5c_mapping",
                "status": "unknown",
                "reason": (
                    "D138 manager+0x5c is a different layer from the SOB1 declaration "
                    "bank; an explicit adapter is required"
                ),
            },
            {
                "id": "rlive_bank_word_desc_4_8",
                "status": "unknown",
                "reason": (
                    "RLiveBankWord requires a descriptor and reads descriptor+4/+8; "
                    "this module emits no proven descriptor for that layer"
                ),
            },
            {
                "id": "ctx_fields",
                "status": "unknown",
                "reason": "this declaration stage does not establish VM context fields",
            },
            {
                "id": "heap",
                "status": "unknown",
                "reason": "no heap layout is present in SOB1 declarations",
            },
            {
                "id": "native_callee",
                "status": "unknown",
                "reason": "native handlers and callees are outside this declaration stage",
            },
        ]
    )
    return entries


def generate_artifacts(
    source_bytes: bytes,
    loader,
    *,
    base: Optional[int] = None,
    arraybase: Optional[int] = None,
    source_name: str = "user_var.sob",
    expected_declaration_count: Optional[int] = None,
) -> Dict[str, Any]:
    """Pure build: parse/bind, validate, and return local artifact text.

    Nothing is written here.  The returned package_text contains the bound
    SOB1 initial-data bytes and must never be included in an API delivery.
    """
    decl = _parse_with_loader(loader, source_bytes)
    initial_data = decl.get("initial_data")
    if not isinstance(initial_data, (bytes, bytearray)):
        raise GenerationError("SOB1_PARSE_FAILED:initial_data-type")
    initial_data = bytes(initial_data)
    initial_size = len(initial_data)

    records = decl.get("records")
    local_relocations = decl.get("local_relocations")
    if not isinstance(records, list):
        raise GenerationError("SOB1_PARSE_FAILED:records-type")
    if not isinstance(local_relocations, Mapping):
        raise GenerationError("SOB1_PARSE_FAILED:relocations-type")
    if expected_declaration_count is not None and len(records) != expected_declaration_count:
        raise GenerationError(
            "DECLARATION_COUNT_MISMATCH:expected=%d:actual=%d"
            % (expected_declaration_count, len(records))
        )

    array_count = 0
    for index, record in enumerate(records):
        _validate_record_header(record, initial_size, index)
        if int(record["type"]) == 1:
            array_count += 1

    chosen_base, chosen_arraybase, array_bytes = _choose_layout(
        base, arraybase, initial_size, array_count
    )
    bound = _bind_with_loader(loader, decl, chosen_base, chosen_arraybase)
    bound_data = bound.get("data")
    if not isinstance(bound_data, (bytes, bytearray)):
        raise GenerationError("SOB1_BIND_FAILED:data-type")
    bound_data = bytes(bound_data)
    if len(bound_data) != initial_size:
        raise GenerationError("SOB1_BIND_FAILED:data-size")

    variable_addresses_raw = bound.get("variable_addresses")
    array_slots_raw = bound.get("array_slots")
    if not isinstance(variable_addresses_raw, (list, tuple)):
        raise GenerationError("SOB1_BIND_FAILED:variable_addresses-type")
    if not isinstance(array_slots_raw, (list, tuple)):
        raise GenerationError("SOB1_BIND_FAILED:array_slots-type")
    variable_addresses = [_require_u32(v, "SOB1_BIND_FAILED:variable_address") for v in variable_addresses_raw]
    array_slots = [_require_u32(v, "SOB1_BIND_FAILED:array_slot") for v in array_slots_raw]
    if len(variable_addresses) != len(records):
        raise GenerationError("SOB1_BIND_FAILED:variable_address_count")
    if len(array_slots) != array_count:
        raise GenerationError("SOB1_BIND_FAILED:array_slot_count")

    built_records: List[Dict[str, Any]] = []
    array_cursor = 0
    for index, record in enumerate(records):
        record_type = int(record["type"])
        offset = int(record["offset"])
        variable_address = variable_addresses[index]
        if record_type == 1:
            expected_variable = chosen_arraybase + array_cursor * 4
            slot_address = array_slots[array_cursor]
            expected_slot = chosen_base + offset
            if variable_address != expected_variable:
                raise GenerationError("SOB1_BIND_FAILED:array_variable_address:%d" % index)
            if slot_address != expected_slot:
                raise GenerationError("SOB1_BIND_FAILED:array_slot_address:%d" % index)
            slot_index = array_cursor
            array_index = array_cursor
            address_kind = "array_vector_slot"
            kind = "array"
            array_cursor += 1
        else:
            slot_address = 0
            slot_index = -1
            array_index = -1
            address_kind = "declared_image_address"
            kind = "non_array"
            if variable_address != chosen_base + offset:
                raise GenerationError("SOB1_BIND_FAILED:variable_address:%d" % index)
        built_records.append(
            {
                "index": index,
                "type": record_type,
                "flags": int(record["flags"]),
                "offset": offset,
                "extra": int(record["extra"]),
                "fileoffset": int(record["fileoffset"]),
                "kind": kind,
                "address_kind": address_kind,
                "variable_address": variable_address,
                "slot_index": slot_index,
                "slot_address": slot_address,
                "array_index": array_index,
            }
        )
    if array_cursor != len(array_slots):
        raise GenerationError("SOB1_BIND_FAILED:array_consumption")

    relocations: List[Dict[str, Any]] = []
    sorted_sites = sorted(int(site) for site in local_relocations.keys())
    previous_end = -1
    for ordinal, site in enumerate(sorted_sites):
        local_offset = local_relocations[site]
        if not _is_int(site) or site < 0 or site + 4 > initial_size:
            raise GenerationError("RELOCATION_RANGE:%d" % site)
        if not _is_int(local_offset) or not 0 <= local_offset <= U32_MAX:
            raise GenerationError("RELOCATION_LOCAL_OFFSET_INVALID:%d" % site)
        if site < previous_end:
            raise GenerationError("RELOCATION_OVERLAP:%d" % site)
        previous_end = site + 4
        if chosen_base + local_offset > U32_MAX:
            raise GenerationError("RELOCATION_OVERFLOW:%d" % site)
        original_word = int.from_bytes(initial_data[site : site + 4], "little")
        bound_word = int.from_bytes(bound_data[site : site + 4], "little")
        expected_word = chosen_base + local_offset
        if bound_word != expected_word:
            raise GenerationError("RELOCATION_BIND_MISMATCH:%d" % site)
        relocations.append(
            {
                "ordinal": ordinal,
                "site": site,
                "source_fileoffset": 8 + site,
                "local_offset": local_offset,
                "original_word": original_word,
                "bound_word": bound_word,
                "bound_by": "lucifen_sob_loader.bind_sob1",
            }
        )

    source_sha = _sha256(source_bytes)
    original_initial_sha = _sha256(initial_data)
    bound_sha = _sha256(bound_data)
    segments = _provenance_segments(initial_data, bound_data, chosen_base, relocations)
    source_basename = Path(source_name).name

    known_regions: List[Dict[str, Any]] = []
    if initial_size > 0:
        known_regions.append(
            {
                "id": "sob1-initial-data",
                "kind": "sob1_initial_data",
                "base": chosen_base,
                "size": initial_size,
                "writable": 1,
                "origin": "SOB1.initial_data",
                "source_fileoffset": 8,
                "bound_by": "lucifen_sob_loader.bind_sob1",
                "sha256": bound_sha,
            }
        )

    type_counts: Dict[str, int] = {}
    for record in records:
        key = str(int(record["type"]))
        type_counts[key] = type_counts.get(key, 0) + 1

    descriptor: Dict[str, Any] = {
        "schema": SCHEMA,
        "status": STATUS,
        "scope": "declaration_stage_only",
        "fresh_scene_ready": False,
        "cold_boot_complete": False,
        "whole_cold_boot_complete": False,
        "remaining_initialization_status": "unknown",
        "generated_at_utc": datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        "producer": {
            "module": "build_r_cold_declaration_bank.py",
            "parse": "lucifen_sob_loader.parse_sob1",
            "bind": "lucifen_sob_loader.bind_sob1",
        },
        "source": {
            "kind": "SOB1",
            "basename": source_basename,
            "sha256": source_sha,
            "bytes": len(source_bytes),
            "magic": "SOB1",
            "initial_data_fileoffset": 8,
            "initial_data_size": initial_size,
            "initial_data_sha256": original_initial_sha,
            "declaration_count": len(records),
            "relocation_count": len(relocations),
            "source_opened_read_only": True,
        },
        "layout": {
            "base": chosen_base,
            "arraybase": chosen_arraybase,
            "alignment": 4,
            "array_slot_count": array_count,
            "array_slot_bytes": array_bytes,
            "initial_end_exclusive": chosen_base + initial_size,
            "array_end_exclusive": chosen_arraybase + array_bytes,
            "logical_regions_nonoverlapping": 1,
        },
        "initial_data": {
            "base": chosen_base,
            "size": initial_size,
            "encoding": "hex-lowercase",
            "hex": bound_data.hex(),
            "sha256": bound_sha,
            "source_sha256": original_initial_sha,
            "bound_by": "lucifen_sob_loader.bind_sob1",
        },
        "records": built_records,
        "variable_addresses": variable_addresses,
        "array_slots": array_slots,
        "relocations": relocations,
        "known_regions": known_regions,
        "provenance": {
            "source_sha256": source_sha,
            "initial_data_original_sha256": original_initial_sha,
            "initial_data_bound_sha256": bound_sha,
            "parse": "lucifen_sob_loader.parse_sob1",
            "bind": "lucifen_sob_loader.bind_sob1",
            "binding_base": chosen_base,
            "binding_arraybase": chosen_arraybase,
            "known_byte_coverage": {
                "base": chosen_base,
                "end_exclusive": chosen_base + initial_size,
                "bytes": initial_size,
            },
            "segments": segments,
            "unknown_fill_policy": "NO_DEFAULT_FILL",
            "unknown_bytes_allocated": 0,
            "raw_game_bytes_in_module_delivery": 0,
        },
        "unknowns": _unknown_entries(chosen_arraybase, array_bytes),
        "type_counts": type_counts,
        "counts": {
            "records": len(built_records),
            "arrays": array_count,
            "relocations": len(relocations),
            "known_regions": len(known_regions),
        },
    }

    package_text = _make_package_text(descriptor)
    package_sha = _sha256(package_text.encode("utf-8"))

    manifest = copy.deepcopy(descriptor)
    manifest["schema"] = MANIFEST_SCHEMA
    manifest["initial_data"].pop("hex", None)
    manifest["initial_data"]["hex_omitted_from_manifest"] = 1
    manifest["artifact"] = {
        "tjs_package_file": PACKAGE_FILENAME,
        "tjs_package_sha256": package_sha,
        "manifest_file": MANIFEST_FILENAME,
        "package_contains_soB1_derived_bytes": 1,
        "package_is_local_only": 1,
    }

    return {
        "descriptor": descriptor,
        "bound_data": bound_data,
        "package_text": package_text,
        "manifest": manifest,
    }


def _tjs_quote(value: str) -> str:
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
        elif 0x20 <= code <= 0x7E:
            out.append(ch)
        elif code <= 0xFFFF:
            out.append("\\u%04x" % code)
        else:
            code -= 0x10000
            out.append("\\u%04x\\u%04x" % (0xD800 + (code >> 10), 0xDC00 + (code & 0x3FF)))
    out.append('"')
    return "".join(out)


def _tjs_literal(value: Any) -> str:
    if value is True:
        return "1"
    if value is False:
        return "0"
    if value is None:
        return "void"
    if _is_int(value):
        return str(value)
    if isinstance(value, str):
        return _tjs_quote(value)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(_tjs_literal(item) for item in value) + "]"
    if isinstance(value, Mapping):
        parts = []
        for key, item in value.items():
            if not isinstance(key, str):
                raise GenerationError("TJS_KEY_NOT_STRING")
            parts.append("%s => %s" % (_tjs_quote(key), _tjs_literal(item)))
        return "%[" + ",".join(parts) + "]"
    raise GenerationError("TJS_VALUE_UNSUPPORTED:%s" % type(value).__name__)


def _make_package_text(descriptor: Mapping[str, Any]) -> str:
    header = (
        "// LOCAL GENERATED ARTIFACT: r-scene cold declaration bank data.\n"
        "// Schema: %s\n"
        "// This file contains bytes derived from a local SOB1 initial-data image.\n"
        "// Keep it local; do not send it as an API delivery, log it, or commit it.\n"
        "// Status: %s; fresh_scene_ready=0; cold_boot_complete=0.\n"
        % (SCHEMA, STATUS)
    )
    body = "global.%s = %s;\n" % (PACKAGE_VAR, _tjs_literal(descriptor))
    text = header + body
    try:
        text.encode("ascii")
    except UnicodeEncodeError as exc:
        raise GenerationError("TJS_PACKAGE_NOT_ASCII:%s" % exc) from exc
    return text


def _exclusive_write(path: Path, payload: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
    except Exception:
        try:
            path.unlink()
        except OSError:
            pass
        raise


def write_artifacts(
    workspace: Path,
    out_dir: Path,
    artifacts: Mapping[str, Any],
    source_path: Path,
) -> Tuple[Path, Path]:
    workspace = workspace.expanduser().resolve()
    out_dir = out_dir.expanduser().resolve()
    source_path = source_path.expanduser().resolve()
    if not workspace.is_dir():
        raise GenerationError("WORKSPACE_NOT_DIRECTORY:%s" % workspace)
    if not _is_relative_to(out_dir, workspace):
        raise GenerationError("OUTSIDE_WORKSPACE:%s" % out_dir)
    if out_dir == workspace:
        raise GenerationError("OUT_MUST_BE_FRESH_CHILD_OF_WORKSPACE")
    source_directory = source_path.parent
    if _is_relative_to(out_dir, source_directory) or _is_relative_to(source_path, out_dir):
        raise GenerationError("OUT_INSIDE_SOURCE_DIRECTORY:%s" % source_directory)

    if out_dir.exists():
        if not out_dir.is_dir():
            raise OutputNotFresh("OUTPUT_NOT_DIRECTORY:%s" % out_dir)
        if any(out_dir.iterdir()):
            raise OutputNotFresh("OUTPUT_NOT_FRESH:%s" % out_dir)
    else:
        out_dir.mkdir(parents=True)

    package_path = out_dir / PACKAGE_FILENAME
    manifest_path = out_dir / MANIFEST_FILENAME
    package_text = artifacts.get("package_text")
    manifest = artifacts.get("manifest")
    if not isinstance(package_text, str) or not isinstance(manifest, Mapping):
        raise GenerationError("ARTIFACTS_INCOMPLETE")
    try:
        package_bytes = package_text.encode("ascii")
    except UnicodeEncodeError as exc:
        raise GenerationError("TJS_PACKAGE_NOT_ASCII:%s" % exc) from exc
    manifest_text = json.dumps(
        manifest, ensure_ascii=True, indent=2, sort_keys=True
    ) + "\n"
    manifest_bytes = manifest_text.encode("ascii")

    created: List[Path] = []
    try:
        _exclusive_write(package_path, package_bytes)
        created.append(package_path)
        _exclusive_write(manifest_path, manifest_bytes)
        created.append(manifest_path)
    except Exception:
        for path in created:
            try:
                path.unlink()
            except OSError:
                pass
        raise
    return package_path, manifest_path


def _resolve_loader_path(requested: Optional[str], workspace: Path) -> Path:
    raw = requested or os.environ.get("LUCIFEN_SOB_LOADER")
    if raw:
        return Path(raw)
    return workspace / DEFAULT_LOADER_REL


def _parse_uint_text(text: str) -> int:
    try:
        value = int(text, 0)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected an integer (decimal or 0x...)") from exc
    if value < 0 or value > U32_MAX:
        raise argparse.ArgumentTypeError("value must be uint32")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Create a local fresh cold declaration bank package from user_var.sob "
            "using lucifen_sob_loader.parse_sob1/bind_sob1."
        )
    )
    parser.add_argument("--source", required=True, help="user_var.sob path, or its containing directory")
    parser.add_argument("--out", required=True, help="fresh output directory inside --workspace")
    parser.add_argument("--workspace", required=True, help="workspace root used to constrain --out")
    parser.add_argument(
        "--loader",
        default=None,
        help="lucifen_sob_loader.py path; defaults to LUCIFEN_SOB_LOADER or the workspace-relative project path",
    )
    parser.add_argument("--base", type=_parse_uint_text, default=None, help="logical declaration image base (default 0x71000000)")
    parser.add_argument("--arraybase", type=_parse_uint_text, default=None, help="logical array-vector base (default after the image)")
    parser.add_argument(
        "--expect-declaration-count",
        type=int,
        default=None,
        help="optional local cross-check only; no project count is hard-coded",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        workspace = Path(args.workspace).expanduser().resolve()
        source_path = _resolve_source(Path(args.source))
        loader_path = _resolve_loader_path(args.loader, workspace).resolve()
        loader = _load_loader(loader_path)
        source_bytes = source_path.read_bytes()
        artifacts = generate_artifacts(
            source_bytes,
            loader,
            base=args.base,
            arraybase=args.arraybase,
            source_name=source_path.name,
            expected_declaration_count=args.expect_declaration_count,
        )
        package_path, manifest_path = write_artifacts(
            workspace, Path(args.out), artifacts, source_path
        )
        descriptor = artifacts["descriptor"]
        summary = {
            "ok": True,
            "status": STATUS,
            "fresh_scene_ready": False,
            "cold_boot_complete": False,
            "source_basename": descriptor["source"]["basename"],
            "source_sha256": descriptor["source"]["sha256"],
            "declaration_count": descriptor["source"]["declaration_count"],
            "relocation_count": descriptor["source"]["relocation_count"],
            "known_region_count": len(descriptor["known_regions"]),
            "base": descriptor["layout"]["base"],
            "arraybase": descriptor["layout"]["arraybase"],
            "outputs": [str(package_path), str(manifest_path)],
            "warning": "local sensitive package; do not transmit original-derived bytes",
        }
        print(json.dumps(summary, ensure_ascii=True, sort_keys=True))
        return 0
    except GenerationError as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    except Exception as exc:  # pragma: no cover - CLI boundary
        print("ERROR: UNEXPECTED:%s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
