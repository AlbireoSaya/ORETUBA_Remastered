#!/usr/bin/env python3
"""Export a static, source-versioned call/traceability graph from the existing
Lucifen source-IR files.

This module deliberately consumes the already-decoded source IR.  It does not
parse SOB containers, disassemble the EXE, decode native handlers, reconstruct
PUSH arguments, or assign performance/effect semantics.

Inputs (read only):
    metadata.json
    manifest.json
    registration.json
    procedures.json
    instructions.jsonl
    relocations.jsonl
    exceptions.json (optional, but a nonempty exception list is rejected)

Outputs (fresh directory only):
    trace_nodes.jsonl
    trace_edges.jsonl
    trace_unresolved.jsonl
    trace_relocations.jsonl
    native_registrations.jsonl
    summary.json

A node identity contains source version, EXE SHA-256, module SHA-256, a
percent-encoded module path, and the absolute file offset.  The module path is
included only to keep identical module contents in distinct modules distinct.
No virtual address is used as an identity.  Native registrations are EXE-level
objects and use EXE SHA-256 plus the registration call's file offset.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote

SOURCE_SCHEMA = "lucifen-source-ir/1"
EXPORT_SCHEMA = "lucifen-ir-call-traceability/1"
OPCODE_SPEC_COUNT = 47

# The only allowed non-workspace output scope; never selected automatically.
BORROWED_OUTPUT_ROOT = Path('D:/E盘暂存/codex借用')
BORROWED_OUTPUT_TASK_SUBDIR = '33-ir-trace-borrowed-output'

NODE_FILE = "trace_nodes.jsonl"
EDGE_FILE = "trace_edges.jsonl"
UNRESOLVED_FILE = "trace_unresolved.jsonl"
RELOCATION_FILE = "trace_relocations.jsonl"
NATIVE_FILE = "native_registrations.jsonl"
SUMMARY_FILE = "summary.json"
OUTPUT_JSONL = (NODE_FILE, EDGE_FILE, UNRESOLVED_FILE, RELOCATION_FILE, NATIVE_FILE)

REQUIRED_INPUT_FILES = (
    "metadata.json",
    "manifest.json",
    "registration.json",
    "procedures.json",
    "instructions.jsonl",
    "relocations.jsonl",
)
OPTIONAL_INPUT_FILES = ("exceptions.json",)

RELOCATION_SPACES = (
    "user_variable_record",
    "native_vector",
    "named_symbol_record",
    "func_lib_buffer",
    "module_buffer",
    "unsupported_table5",
)

SOURCE_VERSION_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


class TraceError(ValueError):
    """Base class for deterministic traceability failures."""


class TraceInputError(TraceError):
    """The supplied source IR is incomplete, inconsistent, or unsupported."""


def _require(condition: Any, message: str) -> None:
    if not condition:
        raise TraceInputError(message)


def _string(value: Any, label: str) -> str:
    _require(isinstance(value, str) and value != "", f"{label}: expected nonempty string")
    return value


def _int(value: Any, label: str, minimum: int = 0, maximum: int | None = None) -> int:
    _require(not isinstance(value, bool) and isinstance(value, int), f"{label}: expected integer")
    _require(value >= minimum, f"{label}: expected >= {minimum}, got {value}")
    if maximum is not None:
        _require(value <= maximum, f"{label}: expected <= {maximum}, got {value}")
    return value


def _hash_field(value: Any, label: str) -> str:
    _require(isinstance(value, str), f"{label}: expected SHA-256 string")
    normalized = value.lower()
    _require(HEX64_RE.fullmatch(normalized) is not None, f"{label}: expected 64 hex characters")
    return normalized


def _source_component(value: Any) -> str:
    text = _string(value, "source_version")
    _require(SOURCE_VERSION_RE.fullmatch(text) is not None,
             "source_version must match [A-Za-z0-9._-]{1,64} for stable IDs")
    return text


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_json(path: Path, label: str) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise TraceInputError(f"{label}: file is missing") from exc
    except OSError as exc:
        raise TraceInputError(f"{label}: unreadable: {exc}") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise TraceInputError(f"{label}: invalid JSON at line {exc.lineno}: {exc.msg}") from exc


def _iter_jsonl(path: Path, label: str) -> Iterator[tuple[int, dict[str, Any]]]:
    try:
        stream = path.open("r", encoding="utf-8", newline="")
    except OSError as exc:
        raise TraceInputError(f"{label}: unreadable: {exc}") from exc
    with stream:
        for lineno, line in enumerate(stream, 1):
            if not line.strip():
                raise TraceInputError(f"{label}:{lineno}: blank line is not a JSONL record")
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise TraceInputError(f"{label}:{lineno}: invalid JSON: {exc.msg}") from exc
            _require(isinstance(record, dict), f"{label}:{lineno}: expected JSON object")
            yield lineno, record


def _write_json_line(stream: Any, record: dict[str, Any]) -> None:
    stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True,
                            separators=(",", ":")) + "\n")


def _dump_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                    encoding="utf-8")


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def _module_component(module: str) -> str:
    return quote(module, safe="._-")


def _instruction_id(source_version: str, exe_sha256: str, module_sha256: str,
                    module: str, fileoffset: int) -> str:
    return (f"insn:{source_version}:{exe_sha256}:{module_sha256}:"
            f"{_module_component(module)}:{fileoffset:016x}")


def _relocation_id(source_version: str, exe_sha256: str, module_sha256: str,
                   module: str, fileoffset: int) -> str:
    return (f"reloc:{source_version}:{exe_sha256}:{module_sha256}:"
            f"{_module_component(module)}:{fileoffset:016x}")


def _native_id(source_version: str, exe_sha256: str, call_fileoffset: int) -> str:
    return f"native:{source_version}:{exe_sha256}:{call_fileoffset:016x}"


def _edge_id(source_version: str, exe_sha256: str, edge_type: str, from_id: str,
             to_id: str, operand_index: int, operand_fileoffset: int) -> str:
    payload = {
        "source_version": source_version,
        "exe_sha256": exe_sha256,
        "type": edge_type,
        "from": from_id,
        "to": to_id,
        "operand_index": operand_index,
        "operand_fileoffset": operand_fileoffset,
    }
    return "edge:" + hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()


def _unresolved_id(kind: str, subject_id: str, discriminator: Any) -> str:
    payload = {"kind": kind, "subject_id": subject_id, "discriminator": discriminator}
    return "unresolved:" + hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()


def resolve_workspace(start: Any = None, explicit: Any = None) -> Path:
    """Resolve the Galgame workspace by marker, or accept an explicit root."""
    if explicit is not None:
        root = Path(explicit).expanduser().resolve()
        _require(root.is_dir(), "explicit workspace is not a directory")
        return root

    base = Path(start if start is not None else __file__).expanduser().resolve()
    if base.is_file():
        base = base.parent
    for candidate in (base, *base.parents):
        has_agents = (candidate / "AGENTS.md").is_file()
        has_marker = (
            (candidate / "工程").is_dir()
            or (candidate / "子代理工作区").is_dir()
            or candidate.name.casefold() == "galgame"
        )
        if has_agents and has_marker:
            return candidate
    raise TraceInputError("workspace marker not found; pass --workspace explicitly")


def _is_reparse_point(path: Path) -> bool:
    '''Report whether path itself is a symlink or a Windows reparse point.'''
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise TraceInputError(f'cannot inspect output path component {path}: {exc}') from exc
    if stat.S_ISLNK(info.st_mode):
        return True
    attributes = getattr(info, 'st_file_attributes', 0)
    reparse_flag = getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0)
    return bool(attributes & reparse_flag)


def _require_no_reparse_components(path: Path, root: Path) -> None:
    _require(path.is_relative_to(root), f'output path is outside {root}: {path}')
    current = root
    _require(not _is_reparse_point(current),
             f'authorized borrowed output root is a junction/reparse point: {current}')
    for part in path.relative_to(root).parts:
        current = current / part
        _require(not _is_reparse_point(current),
                 f'output path traverses a junction/reparse point: {current}')


def _validate_borrowed_output(out_dir: Path) -> Path:
    configured_root = Path(BORROWED_OUTPUT_ROOT).expanduser()
    _require(configured_root.is_absolute(),
             'authorized borrowed output root must be an absolute path')
    borrowed_root = Path(os.path.abspath(os.fspath(configured_root)))
    task_root = borrowed_root / BORROWED_OUTPUT_TASK_SUBDIR
    _require(borrowed_root.is_dir(),
             f'authorized borrowed output root is not a directory: {borrowed_root}')
    _require(not _is_reparse_point(borrowed_root),
             f'authorized borrowed output root is a junction/reparse point: {borrowed_root}')

    requested = Path(out_dir).expanduser()
    _require(requested.is_absolute(), 'borrowed output path must be absolute')
    candidate = Path(os.path.abspath(os.fspath(requested)))
    _require(candidate != borrowed_root,
             'borrowed output must not be the authorized borrowed root itself')
    _require(candidate != task_root,
             'borrowed output must not be the borrowed task root itself')
    _require(candidate.is_relative_to(task_root),
             f'borrowed output must be below {task_root}')
    _require_no_reparse_components(candidate, borrowed_root)

    try:
        resolved = candidate.resolve(strict=False)
        resolved_task_root = task_root.resolve(strict=False)
    except (OSError, RuntimeError) as exc:
        raise TraceInputError(f'cannot resolve borrowed output path: {candidate}: {exc}') from exc
    _require(resolved != resolved_task_root,
             'borrowed output must not be the borrowed task root itself')
    _require(resolved.is_relative_to(resolved_task_root),
             f'borrowed output escapes the borrowed task root: {candidate}')
    return candidate


def _prepare_output(input_dir: Path, out_dir: Path, workspace: Path, *,
                    allow_borrowed_output: bool = False) -> tuple[Path, Path]:
    source = Path(input_dir).expanduser().resolve()
    _require(source.is_dir(), f"input directory does not exist: {source}")

    requested_out = Path(out_dir).expanduser()
    out = requested_out.resolve()
    _require(out.is_relative_to(workspace) or allow_borrowed_output,
             'output directory must be inside the workspace; pass --allow-borrowed-output '
             'to select the authorized borrowed task root explicitly')
    if not out.is_relative_to(workspace):
        out = _validate_borrowed_output(requested_out)
    _require(out != workspace, "output directory must not be the workspace root")
    _require(not out.exists(), f"output directory already exists; refusing overwrite: {out}")
    _require(not out.is_relative_to(source), "output directory must not be inside the input IR directory")
    out.parent.mkdir(parents=True, exist_ok=True)
    _require(out.parent.is_dir(), f"output parent is not a directory: {out.parent}")
    if not out.is_relative_to(workspace):
        _validate_borrowed_output(out)
    return source, out


def _edge_record(source_version: str, exe_sha256: str, edge_type: str, from_id: str,
                 to_id: str, module: str, operand_index: int,
                 operand_fileoffset: int, resolution: str, target_kind: str,
                 extra: dict[str, Any] | None = None) -> dict[str, Any]:
    record = {
        "record_type": "edge",
        "trace_schema": EXPORT_SCHEMA,
        "id": _edge_id(source_version, exe_sha256, edge_type, from_id, to_id,
                       operand_index, operand_fileoffset),
        "type": edge_type,
        "from": from_id,
        "to": to_id,
        "source_version": source_version,
        "exe_sha256": exe_sha256,
        "module": module,
        "operand_index": operand_index,
        "operand_fileoffset": operand_fileoffset,
        "resolution": resolution,
        "target_kind": target_kind,
        "address_used_as_identity": False,
        "cross_version_merge": "forbidden",
    }
    if extra:
        record.update(extra)
    return record


def _unresolved_record(source_version: str, exe_sha256: str, kind: str,
                       subject_id: str, discriminator: Any,
                       fields: dict[str, Any]) -> dict[str, Any]:
    record = dict(fields)
    record.update({
        "record_type": "unresolved",
        "trace_schema": EXPORT_SCHEMA,
        "id": _unresolved_id(kind, subject_id, discriminator),
        "kind": kind,
        "subject_id": subject_id,
        "source_version": source_version,
        "exe_sha256": exe_sha256,
        "address_used_as_identity": False,
        "cross_version_merge": "forbidden",
    })
    return record


def _build_trace(input_dir: Path, stage: Path,
                 input_fingerprints: dict[str, str | None]) -> tuple[dict[str, Any], dict[str, int]]:
    metadata = _load_json(input_dir / "metadata.json", "metadata.json")
    _require(isinstance(metadata, dict), "metadata.json: expected object")
    _require(metadata.get("schema") == SOURCE_SCHEMA, "metadata.json: unsupported schema")
    source_field = _string(metadata.get("source"), "metadata.source")
    source_version = _source_component(metadata.get("source_version", source_field))
    exe_sha256 = _hash_field(metadata.get("exe_sha256"), "metadata.exe_sha256")
    source_status = metadata.get("status")
    _require(source_status != "failed", "source IR is marked failed; refusing a partial graph")

    exceptions_path = input_dir / "exceptions.json"
    if exceptions_path.exists():
        exceptions = _load_json(exceptions_path, "exceptions.json")
        _require(isinstance(exceptions, dict), "exceptions.json: expected object")
        _require(not exceptions.get("exceptions"), "source IR reports exceptions; refusing a partial graph")
        _require(not exceptions.get("filtered"), "source IR reports filtered records; refusing a lossy graph")

    manifest = _load_json(input_dir / "manifest.json", "manifest.json")
    _require(isinstance(manifest, dict), "manifest.json: expected object")
    _require(manifest.get("schema") == SOURCE_SCHEMA, "manifest.json: unsupported schema")
    _require(manifest.get("source") == source_field, "manifest.json: source disagrees with metadata")
    raw_files = manifest.get("files")
    _require(isinstance(raw_files, list), "manifest.json: files must be an array")

    file_meta: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(raw_files):
        label = f"manifest.json:files[{index}]"
        _require(isinstance(item, dict), f"{label}: expected object")
        module = _string(item.get("module"), f"{label}.module")
        _require(module not in file_meta, f"{label}: duplicate module {module!r}")
        module_sha256 = _hash_field(item.get("sha256"), f"{label}.sha256")
        nbytes = _int(item.get("bytes"), f"{label}.bytes")
        status = _string(item.get("status"), f"{label}.status")
        if status == "container_decoded":
            header = _int(item.get("header_bytes"), f"{label}.header_bytes")
            code_bytes = _int(item.get("code_bytes"), f"{label}.code_bytes")
            data_bytes = _int(item.get("data_bytes"), f"{label}.data_bytes")
            # The producer stores the entire post-header region in data_bytes:
            # header_bytes + data_bytes == file bytes, and data_bytes >= code_bytes.
            _require(data_bytes >= code_bytes,
                     f'{label}: data_bytes ({data_bytes}) does not cover code_bytes ({code_bytes})')
            _require(header + data_bytes == nbytes,
                     f'{label}: header_bytes+data_bytes does not equal file bytes')
            counts = item.get("table_counts")
            _require(isinstance(counts, list) and len(counts) == 6,
                     f"{label}: table_counts must have six entries")
            table_counts = tuple(_int(value, f"{label}.table_counts[{ti}]")
                                 for ti, value in enumerate(counts))
        elif status == "noncontainer_SOB1":
            header = None
            code_bytes = 0
            data_bytes = 0
            table_counts = (0, 0, 0, 0, 0, 0)
        else:
            raise TraceInputError(f"{label}: refused nondecoded source status {status!r}")
        file_meta[module] = {
            "module": module,
            "sha256": module_sha256,
            "bytes": nbytes,
            "status": status,
            "header": header,
            "code_bytes": code_bytes,
            "data_bytes": data_bytes,
            "table_counts": table_counts,
        }
    decoded_modules = {name for name, entry in file_meta.items()
                       if entry["status"] == "container_decoded"}

    registration = _load_json(input_dir / "registration.json", "registration.json")
    _require(isinstance(registration, dict), "registration.json: expected object")
    _require(_hash_field(registration.get("exe_sha256"), "registration.exe_sha256") == exe_sha256,
             "registration.json: EXE hash disagrees with metadata")
    exe_bytes = registration.get("exe_bytes")
    if exe_bytes is not None:
        exe_bytes = _int(exe_bytes, "registration.exe_bytes")
    vector = registration.get("vector")
    _require(isinstance(vector, list), "registration.json: vector must be an array")
    registration_count = _int(registration.get("registration_count"),
                              "registration.registration_count")
    _require(registration_count == len(vector),
             "registration.json: registration_count disagrees with vector length")
    registration_evidence = _string(registration.get("evidence_level", "unresolved"),
                                    "registration.evidence_level")

    native_records: list[dict[str, Any]] = []
    native_by_index: dict[int, dict[str, Any]] = {}
    native_ids: set[str] = set()
    for index, item in enumerate(vector):
        label = f"registration.vector[{index}]"
        _require(isinstance(item, dict), f"{label}: expected object")
        vec_index = _int(item.get("vec_index"), f"{label}.vec_index")
        _require(vec_index == index, f"{label}: vector must be ordered by contiguous vec_index")
        call_fileoffset = _int(item.get("call_fileoffset"), f"{label}.call_fileoffset")
        if exe_bytes is not None:
            _require(call_fileoffset < exe_bytes, f"{label}: call_fileoffset outside EXE")
        handler_va = _int(item.get("handler_va"), f"{label}.handler_va")
        native_id = _native_id(source_version, exe_sha256, call_fileoffset)
        _require(native_id not in native_ids, f"{label}: duplicate native identity")
        native_ids.add(native_id)
        record = dict(item)
        record.update({
            "record_type": "native_registration",
            "trace_schema": EXPORT_SCHEMA,
            "id": native_id,
            "source_version": source_version,
            "exe_sha256": exe_sha256,
            "scope": "exe",
            "identity": {
                "source_version": source_version,
                "exe_sha256": exe_sha256,
                "module_sha256": None,
                "fileoffset": call_fileoffset,
                "scope": "exe",
            },
            "identity_basis": ("source_version + exe_sha256 + registration call fileoffset; "
                               "EXE scope, module hash not applicable"),
            "handler_va_diagnostic": handler_va,
            "native_effect_name": None,
            "effect_name_status": "unresolved_not_inferred",
            "handler_semantic_status": "unresolved",
            "argument_status": "unresolved",
            "address_used_as_identity": False,
            "cross_version_merge": "forbidden",
            "registration_evidence_level": registration_evidence,
        })
        if "call_va" in item:
            record["call_va_diagnostic"] = _int(item.get("call_va"), f"{label}.call_va")
        if "push_va" in item:
            record["push_va_diagnostic"] = _int(item.get("push_va"), f"{label}.push_va")
        native_records.append(record)
        native_by_index[index] = record

    unique_handlers = registration.get("unique_handlers")
    if isinstance(unique_handlers, bool) or not isinstance(unique_handlers, int):
        unique_handlers = len({record.get("handler_va") for record in native_records})

    procedures_doc = _load_json(input_dir / "procedures.json", "procedures.json")
    _require(isinstance(procedures_doc, dict), "procedures.json: expected object")
    _require(procedures_doc.get("schema") == SOURCE_SCHEMA, "procedures.json: unsupported schema")
    raw_procedures = procedures_doc.get("procedures")
    _require(isinstance(raw_procedures, list), "procedures.json: procedures must be an array")
    procedures_by_id: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(raw_procedures):
        label = f"procedures[{index}]"
        _require(isinstance(item, dict), f"{label}: expected object")
        pid = _string(item.get("id"), f"{label}.id")
        _require(pid not in procedures_by_id, f"{label}: duplicate procedure id {pid!r}")
        module = _string(item.get("module"), f"{label}.module")
        _require(module in decoded_modules, f"{label}: procedure module is not decoded")
        codeoffset = _int(item.get("codeoffset"), f"{label}.codeoffset")
        procedures_by_id[pid] = {
            "id": pid,
            "module": module,
            "codeoffset": codeoffset,
            "source": item,
        }

    relocations: list[dict[str, Any]] = []
    reloc_by_site: dict[tuple[str, int], dict[str, Any]] = {}
    reloc_by_id: dict[str, dict[str, Any]] = {}
    relocation_table_counts: Counter[tuple[str, int]] = Counter()
    for lineno, row in _iter_jsonl(input_dir / "relocations.jsonl", "relocations.jsonl"):
        label = f"relocations.jsonl:{lineno}"
        module = _string(row.get("module"), f"{label}.module")
        _require(module in decoded_modules, f"{label}: relocation module is not decoded")
        meta = file_meta[module]
        _require(_hash_field(row.get("module_sha256"), f"{label}.module_sha256") == meta["sha256"],
                 f"{label}: module hash disagrees with manifest")
        table = _int(row.get("table"), f"{label}.table", maximum=5)
        _require(table != 5, f"{label}: nonempty table 5 is rejected by the supplied container schema")
        space = _string(row.get("space"), f"{label}.space")
        _require(space == RELOCATION_SPACES[table], f"{label}: space disagrees with table")
        buffer_offset = _int(row.get("buffer_offset"), f"{label}.buffer_offset")
        fileoffset = _int(row.get("fileoffset"), f"{label}.fileoffset")
        _require(fileoffset == meta["header"] + buffer_offset,
                 f"{label}: fileoffset disagrees with header+buffer_offset")
        _require(fileoffset + 4 <= meta["bytes"], f"{label}: relocation site outside module file")
        value = _int(row.get("value"), f"{label}.value")
        raw = _int(row.get("raw"), f"{label}.raw")
        expected_region = "code" if buffer_offset < meta["code_bytes"] else "string_data"
        if "region" in row:
            _require(row.get("region") == expected_region, f"{label}: region disagrees with code boundary")
        relocation_id = _relocation_id(source_version, exe_sha256, meta["sha256"],
                                       module, fileoffset)
        _require(relocation_id not in reloc_by_id, f"{label}: duplicate relocation identity")
        _require((module, fileoffset) not in reloc_by_site,
                 f"{label}: ambiguous relocation site in multiple tables")
        record = dict(row)
        record.update({
            "record_type": "relocation",
            "trace_schema": EXPORT_SCHEMA,
            "id": relocation_id,
            "source_version": source_version,
            "exe_sha256": exe_sha256,
            "identity": {
                "source_version": source_version,
                "exe_sha256": exe_sha256,
                "module_sha256": meta["sha256"],
                "module": module,
                "fileoffset": fileoffset,
                "scope": "module",
            },
            "identity_basis": ("source_version + exe_sha256 + module_sha256 + "
                               "percent-encoded module path + fileoffset"),
            "proof_status": "unresolved_value_semantics",
            "target_instruction_id": None,
            "native_registration_id": None,
            "referenced_by": [],
            "address_used_as_identity": False,
            "cross_version_merge": "forbidden",
        })
        relocations.append(record)
        reloc_by_site[(module, fileoffset)] = record
        reloc_by_id[relocation_id] = record
        relocation_table_counts[(module, table)] += 1

    for module in decoded_modules:
        counts = file_meta[module]["table_counts"]
        for table in range(6):
            _require(relocation_table_counts[(module, table)] == counts[table],
                     f"{module}: relocation table {table} count disagrees with manifest")

    expected_next: dict[str, int] = {module: 0 for module in decoded_modules}
    module_stats: dict[str, dict[str, Any]] = {
        module: {
            "instructions": 0,
            "reachability": Counter(),
            "semantic": Counter(),
            "ops": Counter(),
            "covered_code_bytes": 0,
        }
        for module in decoded_modules
    }
    positions: dict[tuple[str, int], dict[str, Any]] = {}
    node_ids: set[str] = set()
    source_row_count = 0
    reachability_counts: Counter[str] = Counter()
    semantic_counts: Counter[str] = Counter()
    opcode_counts: Counter[int] = Counter()
    call_counts: Counter[str] = Counter()
    operand_class_counts: Counter[str] = Counter()
    null_slot_count = 0
    procedure_refs: set[str] = set()

    with (stage / NODE_FILE).open("w", encoding="utf-8", newline="\n") as node_stream:
        for lineno, row in _iter_jsonl(input_dir / "instructions.jsonl", "instructions.jsonl"):
            label = f"instructions.jsonl:{lineno}"
            source_row_count += 1
            _require(row.get("schema") == SOURCE_SCHEMA, f"{label}: unsupported instruction schema")
            module = _string(row.get("module"), f"{label}.module")
            _require(module in decoded_modules, f"{label}: instruction module is not decoded")
            meta = file_meta[module]
            _require(_hash_field(row.get("module_sha256"), f"{label}.module_sha256") == meta["sha256"],
                     f"{label}: module hash disagrees with manifest")
            _require(_hash_field(row.get("exe_sha256"), f"{label}.exe_sha256") == exe_sha256,
                     f"{label}: EXE hash disagrees with metadata")
            op = _int(row.get("op"), f"{label}.op", maximum=OPCODE_SPEC_COUNT - 1)
            codeoffset = _int(row.get("codeoffset"), f"{label}.codeoffset")
            fileoffset = _int(row.get("fileoffset"), f"{label}.fileoffset")
            end_codeoffset = _int(row.get("end_codeoffset"), f"{label}.end_codeoffset")
            _require(codeoffset == expected_next[module],
                     f"{label}: non-contiguous code offsets in {module}; expected {expected_next[module]:#x}")
            _require(fileoffset == meta["header"] + codeoffset,
                     f"{label}: fileoffset disagrees with header+codeoffset")
            _require(end_codeoffset > codeoffset and end_codeoffset <= meta["code_bytes"],
                     f"{label}: invalid instruction end offset")
            operands = row.get("operands")
            raw_operands = row.get("raw_operands")
            _require(isinstance(operands, list) and isinstance(raw_operands, list),
                     f"{label}: operands/raw_operands must be arrays")
            _require(len(operands) == len(raw_operands),
                     f"{label}: operand/raw_operands length mismatch")
            expected_end = codeoffset + 4 * (len(operands) + 1)
            _require(end_codeoffset == expected_end,
                     f"{label}: end_codeoffset disagrees with operand words")

            node_id = _instruction_id(source_version, exe_sha256, meta["sha256"],
                                      module, fileoffset)
            _require(node_id not in node_ids, f"{label}: duplicate instruction identity")
            node_ids.add(node_id)

            enriched_operands: list[dict[str, Any]] = []
            for operand_index, operand in enumerate(operands):
                _require(isinstance(operand, dict), f"{label}.operands[{operand_index}]: expected object")
                operand_codeoffset = _int(operand.get("codeoffset"),
                                          f"{label}.operands[{operand_index}].codeoffset")
                operand_fileoffset = _int(operand.get("fileoffset"),
                                          f"{label}.operands[{operand_index}].fileoffset")
                raw = _int(operand.get("raw"), f"{label}.operands[{operand_index}].raw")
                _require(operand_codeoffset == codeoffset + 4 * (operand_index + 1),
                         f"{label}.operands[{operand_index}]: non-contiguous operand")
                _require(operand_fileoffset == meta["header"] + operand_codeoffset,
                         f"{label}.operands[{operand_index}]: fileoffset mismatch")
                _require(operand_fileoffset + 4 <= meta["bytes"],
                         f"{label}.operands[{operand_index}]: operand outside module file")
                _require(raw == _int(raw_operands[operand_index],
                                     f"{label}.raw_operands[{operand_index}]"),
                         f"{label}.operands[{operand_index}]: raw value mismatch")
                class_status = _string(operand.get("class_status"),
                                       f"{label}.operands[{operand_index}].class_status")
                operand_class_counts[class_status] += 1
                hits = operand.get("relocations", [])
                _require(isinstance(hits, list),
                         f"{label}.operands[{operand_index}].relocations must be an array")
                _require(len(hits) <= 1,
                         f"{label}.operands[{operand_index}]: multiple relocation hits are ambiguous")
                relocation_ids: list[str] = []
                for hit in hits:
                    _require(isinstance(hit, dict),
                             f"{label}.operands[{operand_index}].relocations[0]: expected object")
                    hit_table = _int(hit.get("table"),
                                     f"{label}.operands[{operand_index}].relocations[0].table",
                                     maximum=5)
                    hit_space = _string(hit.get("space"),
                                        f"{label}.operands[{operand_index}].relocations[0].space")
                    _require(hit_space == RELOCATION_SPACES[hit_table],
                             f"{label}.operands[{operand_index}]: hit space disagrees with table")
                    hit_value = _int(hit.get("value"),
                                     f"{label}.operands[{operand_index}].relocations[0].value")
                    relocation = reloc_by_site.get((module, operand_fileoffset))
                    _require(relocation is not None,
                             f"{label}.operands[{operand_index}]: relocation site is missing from stream")
                    _require(relocation["table"] == hit_table and relocation["value"] == hit_value
                             and relocation["raw"] == raw,
                             f"{label}.operands[{operand_index}]: relocation hit disagrees with stream")
                    relocation_ids.append(relocation["id"])
                    relocation["referenced_by"].append(node_id)
                operand_record = dict(operand)
                operand_record["relocation_ids"] = relocation_ids
                enriched_operands.append(operand_record)

            slots = row.get("unresolved_control_slots", [])
            _require(isinstance(slots, list), f"{label}.unresolved_control_slots must be an array")
            null_indices: set[int] = set()
            for slot_index, slot in enumerate(slots):
                slot_label = f"{label}.unresolved_control_slots[{slot_index}]"
                _require(isinstance(slot, dict), f"{slot_label}: expected object")
                slot_operand_index = _int(slot.get("operand_index"), f"{slot_label}.operand_index",
                                          maximum=len(operands) - 1)
                _require(slot_operand_index not in null_indices, f"{slot_label}: duplicate operand index")
                operand = operands[slot_operand_index]
                _require(slot.get("status") == "unresolved_null_table_entry",
                         f"{slot_label}: unsupported unresolved slot status")
                _require(_int(slot.get("raw"), f"{slot_label}.raw") == 0
                         and _int(operand.get("raw"), f"{slot_label}.operand.raw") == 0,
                         f"{slot_label}: null entry must preserve raw zero")
                _require(not operand.get("relocations"),
                         f"{slot_label}: null entry must not have a relocation hit")
                _require(_int(slot.get("codeoffset"), f"{slot_label}.codeoffset")
                         == _int(operand.get("codeoffset"), f"{slot_label}.operand.codeoffset"),
                         f"{slot_label}: codeoffset disagrees with operand")
                _require(_int(slot.get("fileoffset"), f"{slot_label}.fileoffset")
                         == _int(operand.get("fileoffset"), f"{slot_label}.operand.fileoffset"),
                         f"{slot_label}: fileoffset disagrees with operand")
                null_indices.add(slot_operand_index)
            for operand_index, operand in enumerate(operands):
                is_null = operand.get("class_status") == "unresolved_null_table_entry"
                _require(is_null == (operand_index in null_indices),
                         f"{label}.operands[{operand_index}]: null status/slot mismatch")
            null_slot_count += len(slots)

            control_targets = row.get("control_targets", [])
            _require(isinstance(control_targets, list), f"{label}.control_targets must be an array")
            for target_index, target in enumerate(control_targets):
                target_label = f"{label}.control_targets[{target_index}]"
                _require(isinstance(target, dict), f"{target_label}: expected object")
                target_module = _string(target.get("module"), f"{target_label}.module")
                _require(target_module in decoded_modules, f"{target_label}: target module is not decoded")
                _int(target.get("codeoffset"), f"{target_label}.codeoffset")
                if "operand_index" in target:
                    _int(target.get("operand_index"), f"{target_label}.operand_index")

            call = row.get("call")
            native_target_id: str | None = None
            if op == 4:
                _require(isinstance(call, dict) and call.get("kind") == "CALL",
                         f"{label}: opcode CALL lost its call record")
                _require(call.get("argument_status") == "unresolved",
                         f"{label}: CALL arguments must remain unresolved")
                target = call.get("target")
                _require(isinstance(target, dict), f"{label}: CALL target missing")
                target_module = _string(target.get("module"), f"{label}.call.target.module")
                target_codeoffset = _int(target.get("codeoffset"), f"{label}.call.target.codeoffset")
                _require(len(control_targets) == 1, f"{label}: CALL must have exactly one target")
                control_target = control_targets[0]
                _require(control_target.get("module") == target_module
                         and control_target.get("codeoffset") == target_codeoffset,
                         f"{label}: CALL target disagrees with control_targets")
                call_counts["CALL"] += 1
            elif op == 5:
                _require(isinstance(call, dict) and call.get("kind") == "CALLNATIVE",
                         f"{label}: opcode CALLNATIVE lost its call record")
                _require(call.get("argument_status") == "unresolved",
                         f"{label}: CALLNATIVE arguments must remain unresolved")
                _require(call.get("handler_semantic_status") == "unresolved",
                         f"{label}: native handler semantics must remain unresolved")
                _require(not control_targets, f"{label}: native call must not claim a source control target")
                native_index = _int(call.get("native_index"), f"{label}.call.native_index")
                _require(native_index < len(native_records),
                         f"{label}: native index outside registration vector")
                native_record = native_by_index[native_index]
                _require(_int(call.get("handler_va"), f"{label}.call.handler_va")
                         == _int(native_record.get("handler_va"),
                                 f"{label}.registration.handler_va"),
                         f"{label}: native handler disagrees with registration vector")
                if "registration_call_va" in call and "call_va" in native_record:
                    _require(_int(call.get("registration_call_va"),
                                   f"{label}.call.registration_call_va")
                             == _int(native_record.get("call_va"),
                                     f"{label}.registration.call_va"),
                             f"{label}: registration callsite disagrees with vector")
                native_target_id = native_record["id"]
                call_counts["CALLNATIVE"] += 1
            else:
                _require(call is None, f"{label}: spurious call record on opcode {op}")
                if op not in (6, 7, 30):
                    _require(not control_targets,
                             f"{label}: control targets are unsupported for opcode {op}")

            procedure_ids = row.get("procedures", [])
            _require(isinstance(procedure_ids, list), f"{label}.procedures must be an array")
            for pid in procedure_ids:
                _require(isinstance(pid, str) and pid in procedures_by_id,
                         f"{label}: unknown procedure reference {pid!r}")
                procedure_refs.add(pid)

            reachability_bucket = _string(row.get("reachability_bucket"),
                                          f"{label}.reachability_bucket")
            semantic_status = _string(row.get("semantic_status"),
                                      f"{label}.semantic_status")

            record = dict(row)
            record.update({
                "record_type": "instruction",
                "trace_schema": EXPORT_SCHEMA,
                "id": node_id,
                "source_version": source_version,
                "identity": {
                    "source_version": source_version,
                    "exe_sha256": exe_sha256,
                    "module_sha256": meta["sha256"],
                    "module": module,
                    "fileoffset": fileoffset,
                    "scope": "module",
                },
                "identity_basis": ("source_version + exe_sha256 + module_sha256 + "
                                   "percent-encoded module path + fileoffset"),
                "fileoffset_end": meta["header"] + end_codeoffset,
                "operands": enriched_operands,
                "address_used_as_identity": False,
                "cross_version_merge": "forbidden",
            })
            if native_target_id is not None:
                record["native_registration_id"] = native_target_id
            _write_json_line(node_stream, record)

            positions[(module, codeoffset)] = {
                "id": node_id,
                "module": module,
                "codeoffset": codeoffset,
                "fileoffset": fileoffset,
                "end_codeoffset": end_codeoffset,
                "op": op,
            }
            stats = module_stats[module]
            stats["instructions"] += 1
            stats["reachability"][reachability_bucket] += 1
            stats["semantic"][semantic_status] += 1
            stats["ops"][str(op)] += 1
            expected_next[module] = end_codeoffset
            reachability_counts[reachability_bucket] += 1
            semantic_counts[semantic_status] += 1
            opcode_counts[op] += 1

    for module in decoded_modules:
        _require(expected_next[module] == file_meta[module]["code_bytes"],
                 f"{module}: instruction stream does not cover all declared code bytes")
        module_stats[module]["covered_code_bytes"] = expected_next[module]

    for pid, procedure in procedures_by_id.items():
        _require((procedure["module"], procedure["codeoffset"]) in positions,
                 f"procedure {pid!r}: entry is not an instruction start")

    _require(source_row_count == len(node_ids),
             "instruction rows were not all exported as unique nodes")

    with (stage / NATIVE_FILE).open("w", encoding="utf-8", newline="\n") as native_stream:
        for record in native_records:
            _write_json_line(native_stream, record)

    edge_counts: Counter[str] = Counter()
    edge_ids: set[str] = set()
    unresolved_counts: Counter[str] = Counter()
    unresolved_ids: set[str] = set()

    def mark_relocation(module_name: str, source_row: dict[str, Any], operand_index: int,
                        target_id: str, proof_status: str) -> None:
        operands = source_row.get("operands")
        _require(isinstance(operands, list) and 0 <= operand_index < len(operands),
                 "proven target operand index is out of range")
        operand = operands[operand_index]
        hits = operand.get("relocations")
        _require(isinstance(hits, list) and len(hits) == 1,
                 "a proven target operand must have exactly one relocation hit")
        relocation = reloc_by_site.get((module_name, _int(operand.get("fileoffset"),
                                                          "proven target operand fileoffset")))
        _require(relocation is not None, "a proven target operand lost its relocation record")
        current = relocation["proof_status"]
        if current != "unresolved_value_semantics":
            _require(current == proof_status, "a relocation received conflicting proof statuses")
            if proof_status == "proven_native_index":
                _require(relocation.get("native_registration_id") == target_id,
                         "a native-index relocation received conflicting targets")
            else:
                _require(relocation.get("target_instruction_id") == target_id,
                         "a control relocation received conflicting targets")
            return
        relocation["proof_status"] = proof_status
        if proof_status == "proven_native_index":
            relocation["native_registration_id"] = target_id
        else:
            relocation["target_instruction_id"] = target_id

    with (stage / EDGE_FILE).open("w", encoding="utf-8", newline="\n") as edge_stream, \
            (stage / UNRESOLVED_FILE).open("w", encoding="utf-8", newline="\n") as unresolved_stream:

        def emit_unresolved(record: dict[str, Any]) -> None:
            _require(record["id"] not in unresolved_ids, "duplicate unresolved identity")
            unresolved_ids.add(record["id"])
            _write_json_line(unresolved_stream, record)
            unresolved_counts[str(record["kind"])] += 1

        for lineno, row in _iter_jsonl(input_dir / "instructions.jsonl", "instructions.jsonl"):
            label = f"instructions.jsonl:{lineno}:edges"
            _require(row.get("schema") == SOURCE_SCHEMA, f"{label}: unsupported instruction schema")
            module = _string(row.get("module"), f"{label}.module")
            meta = file_meta[module]
            _require(_hash_field(row.get("module_sha256"), f"{label}.module_sha256") == meta["sha256"],
                     f"{label}: module hash changed between passes")
            _require(_hash_field(row.get("exe_sha256"), f"{label}.exe_sha256") == exe_sha256,
                     f"{label}: EXE hash changed between passes")
            codeoffset = _int(row.get("codeoffset"), f"{label}.codeoffset")
            fileoffset = _int(row.get("fileoffset"), f"{label}.fileoffset")
            op = _int(row.get("op"), f"{label}.op", maximum=OPCODE_SPEC_COUNT - 1)
            node_id = _instruction_id(source_version, exe_sha256, meta["sha256"],
                                      module, fileoffset)
            _require(node_id in node_ids, f"{label}: instruction identity not in first pass")
            operands = row.get("operands")
            _require(isinstance(operands, list), f"{label}: operands must be an array")

            relocation_ids_by_operand: list[list[str]] = []
            for operand_index, operand in enumerate(operands):
                _require(isinstance(operand, dict), f"{label}.operands[{operand_index}]: expected object")
                hits = operand.get("relocations", [])
                _require(isinstance(hits, list) and len(hits) <= 1,
                         f"{label}.operands[{operand_index}]: invalid relocation hit list")
                relocation = reloc_by_site.get((module, _int(operand.get("fileoffset"),
                                                             f"{label}.operands[{operand_index}].fileoffset")))
                _require(bool(hits) == (relocation is not None),
                         f"{label}.operands[{operand_index}]: relocation existence mismatch")
                relocation_ids_by_operand.append([relocation["id"]] if relocation is not None else [])

            edges: list[dict[str, Any]] = []
            call = row.get("call")
            if op == 4:
                _require(isinstance(call, dict) and call.get("kind") == "CALL",
                         f"{label}: CALL record missing")
                target = call.get("target")
                _require(isinstance(target, dict), f"{label}: CALL target missing")
                target_module = _string(target.get("module"), f"{label}.call.target.module")
                target_codeoffset = _int(target.get("codeoffset"), f"{label}.call.target.codeoffset")
                target_position = positions.get((target_module, target_codeoffset))
                _require(target_position is not None, f"{label}: CALL target is not an instruction start")
                operand_index = _int(target.get("operand_index", 0),
                                     f"{label}.call.target.operand_index",
                                     maximum=len(operands) - 1)
                operand_fileoffset = _int(operands[operand_index].get("fileoffset"),
                                          f"{label}.call.operand_fileoffset")
                edges.append(_edge_record(
                    source_version, exe_sha256, "call", node_id, target_position["id"],
                    module, operand_index, operand_fileoffset,
                    "source_ir_proven_call_target", "instruction",
                    {"call_argument_status": "unresolved"},
                ))
                mark_relocation(module, row, operand_index, target_position["id"],
                                "proven_call_target")
            elif op == 5:
                _require(isinstance(call, dict) and call.get("kind") == "CALLNATIVE",
                         f"{label}: CALLNATIVE record missing")
                native_index = _int(call.get("native_index"), f"{label}.call.native_index")
                _require(native_index < len(native_records),
                         f"{label}: native index outside registration vector")
                native_record = native_by_index[native_index]
                _require(_int(call.get("handler_va"), f"{label}.call.handler_va")
                         == _int(native_record.get("handler_va"),
                                 f"{label}.registration.handler_va"),
                         f"{label}: native handler disagrees with registration vector")
                operand_fileoffset = _int(operands[0].get("fileoffset"),
                                          f"{label}.native.operand_fileoffset")
                edges.append(_edge_record(
                    source_version, exe_sha256, "native_call", node_id, native_record["id"],
                    module, 0, operand_fileoffset,
                    "source_ir_native_index_mapped_to_static_registration_vector",
                    "native_registration",
                    {"native_index": native_index,
                     "handler_semantic_status": "unresolved",
                     "registration_evidence_level": registration_evidence},
                ))
                mark_relocation(module, row, 0, native_record["id"], "proven_native_index")

            if op in (6, 7, 30):
                control_targets = row.get("control_targets", [])
                _require(isinstance(control_targets, list), f"{label}: control_targets must be an array")
                for target in control_targets:
                    _require(isinstance(target, dict), f"{label}: control target must be an object")
                    target_module = _string(target.get("module"), f"{label}.control_target.module")
                    target_codeoffset = _int(target.get("codeoffset"),
                                             f"{label}.control_target.codeoffset")
                    target_position = positions.get((target_module, target_codeoffset))
                    _require(target_position is not None,
                             f"{label}: control target is not an instruction start")
                    operand_index = _int(target.get("operand_index"),
                                         f"{label}.control_target.operand_index",
                                         maximum=len(operands) - 1)
                    operand_fileoffset = _int(operands[operand_index].get("fileoffset"),
                                              f"{label}.control_target.operand_fileoffset")
                    edges.append(_edge_record(
                        source_version, exe_sha256, "control_target", node_id,
                        target_position["id"], module, operand_index, operand_fileoffset,
                        "source_ir_proven_static_control_target", "instruction",
                        {"control_target_status": "proven_by_source_ir"},
                    ))
                    mark_relocation(module, row, operand_index, target_position["id"],
                                    "proven_control_target")

            for operand_index, relocation_ids in enumerate(relocation_ids_by_operand):
                for relocation_id in relocation_ids:
                    relocation = reloc_by_id[relocation_id]
                    operand_fileoffset = _int(operands[operand_index].get("fileoffset"),
                                              f"{label}.relocation.operand_fileoffset")
                    edges.append(_edge_record(
                        source_version, exe_sha256, "relocation", node_id, relocation_id,
                        module, operand_index, operand_fileoffset,
                        "exact_relocation_site", "relocation",
                        {"relocation_table": relocation["table"],
                         "relocation_space": relocation["space"],
                         "relocation_value": relocation["value"],
                         "relocation_proof_status": relocation["proof_status"]},
                    ))

            edges.sort(key=lambda record: (record["type"], record["operand_index"], record["to"]))
            for edge in edges:
                _require(edge["id"] not in edge_ids, f"{label}: duplicate edge identity")
                edge_ids.add(edge["id"])
                _write_json_line(edge_stream, edge)
                edge_counts[str(edge["type"])] += 1

            if call is not None:
                call_kind = _string(call.get("kind"), f"{label}.call.kind")
                call_fields: dict[str, Any] = {
                    "module": module,
                    "instruction_codeoffset": codeoffset,
                    "instruction_fileoffset": fileoffset,
                    "call_kind": call_kind,
                    "argument_status": call.get("argument_status"),
                    "raw_operands": row.get("raw_operands", []),
                    "push_argument_chain": "not_inferred",
                    "reason": ("the source IR proves the call site but does not prove "
                               "stack/PUSH argument composition"),
                }
                if call_kind == "CALLNATIVE":
                    native_index = _int(call.get("native_index"),
                                        f"{label}.unresolved.native_index")
                    native_record = native_by_index[native_index]
                    call_fields["native_index"] = native_index
                    call_fields["native_registration_id"] = native_record["id"]
                emit_unresolved(_unresolved_record(
                    source_version, exe_sha256, "call_arguments", node_id,
                    {"call_kind": call_kind}, call_fields,
                ))
                if call_kind == "CALLNATIVE":
                    native_index = _int(call.get("native_index"),
                                        f"{label}.unresolved.native_index")
                    native_record = native_by_index[native_index]
                    emit_unresolved(_unresolved_record(
                        source_version, exe_sha256, "native_handler_semantics", node_id,
                        {"native_index": native_index},
                        {
                            "module": module,
                            "instruction_codeoffset": codeoffset,
                            "native_index": native_index,
                            "native_registration_id": native_record["id"],
                            "handler_va_diagnostic": native_record.get("handler_va"),
                            "native_effect_name": None,
                            "effect_name_status": "unresolved_not_inferred",
                            "handler_semantic_status": "unresolved",
                            "reason": ("the static registration vector proves neither the handler's "
                                       "effect name nor its argument contract"),
                        },
                    ))

            for slot in row.get("unresolved_control_slots", []):
                _require(isinstance(slot, dict), f"{label}: unresolved slot must be an object")
                operand_index = _int(slot.get("operand_index"),
                                     f"{label}.unresolved_slot.operand_index",
                                     maximum=len(operands) - 1)
                emit_unresolved(_unresolved_record(
                    source_version, exe_sha256, "null_control_table_entry", node_id,
                    {"operand_index": operand_index},
                    {
                        "module": module,
                        "instruction_codeoffset": codeoffset,
                        "instruction_fileoffset": fileoffset,
                        "operand_index": operand_index,
                        "operand_codeoffset": slot.get("codeoffset"),
                        "operand_fileoffset": slot.get("fileoffset"),
                        "raw": slot.get("raw"),
                        "status": slot.get("status"),
                        "evidence": slot.get("evidence"),
                        "resolution": "no_edge_emitted",
                        "reason": ("the null jump-table slot has no relocation and no proven target; "
                                   "it is preserved rather than mapped to offset zero"),
                    },
                ))

            for operand_index, operand in enumerate(operands):
                class_status = _string(operand.get("class_status"),
                                       f"{label}.operands[{operand_index}].class_status")
                if class_status in ("spec_matches", "unresolved_null_table_entry"):
                    continue
                emit_unresolved(_unresolved_record(
                    source_version, exe_sha256, "operand_class_unresolved", node_id,
                    {"operand_index": operand_index},
                    {
                        "module": module,
                        "instruction_codeoffset": codeoffset,
                        "instruction_fileoffset": fileoffset,
                        "operand_index": operand_index,
                        "operand_codeoffset": operand.get("codeoffset"),
                        "operand_fileoffset": operand.get("fileoffset"),
                        "raw": operand.get("raw"),
                        "expected_class": operand.get("expected_class"),
                        "class_status": class_status,
                        "relocation_ids": [relocation["id"] for relocation in
                                           ([reloc_by_site[(module, operand.get("fileoffset"))]]
                                            if (module, operand.get("fileoffset")) in reloc_by_site else [])],
                        "reason": ("the supplied instruction/relocation schema does not prove this "
                                   "operand's class or effect semantics"),
                    },
                ))

        for relocation in sorted(relocations,
                                 key=lambda item: (item["module"], item["table"],
                                                   item["buffer_offset"])):
            if relocation["proof_status"] != "unresolved_value_semantics":
                continue
            referenced = sorted(set(relocation["referenced_by"]))
            reason = ("the relocation site is preserved but this table value has no supplied "
                      "argument/effect mapping")
            if not referenced:
                reason = ("no instruction operand references this preserved table entry; "
                          "its value semantics remain unresolved")
            emit_unresolved(_unresolved_record(
                source_version, exe_sha256, "relocation_value_semantics", relocation["id"],
                {"table": relocation["table"], "buffer_offset": relocation["buffer_offset"]},
                {
                    "module": relocation["module"],
                    "table": relocation["table"],
                    "space": relocation["space"],
                    "buffer_offset": relocation["buffer_offset"],
                    "fileoffset": relocation["fileoffset"],
                    "value": relocation["value"],
                    "raw": relocation["raw"],
                    "referenced_by_instruction_ids": referenced,
                    "proof_status": relocation["proof_status"],
                    "reason": reason,
                },
            ))

    relocation_proof_counts: Counter[str] = Counter()
    relocation_record_count = len(relocations)
    with (stage / RELOCATION_FILE).open("w", encoding="utf-8", newline="\n") as relocation_stream:
        for relocation in sorted(relocations,
                                 key=lambda item: (item["module"], item["table"],
                                                   item["buffer_offset"])):
            record = dict(relocation)
            referenced = sorted(set(record.pop("referenced_by", [])))
            record["record_type"] = "relocation"
            record["trace_schema"] = EXPORT_SCHEMA
            record["referenced_by_instruction_ids"] = referenced
            record["value_semantics"] = {
                "proven_call_target": "call_target_offset",
                "proven_control_target": "control_target_offset",
                "proven_native_index": "native_registration_index",
                "unresolved_value_semantics": "unresolved",
            }[str(record["proof_status"])]
            _write_json_line(relocation_stream, record)
            relocation_proof_counts[str(record["proof_status"])] += 1

    edge_total = sum(edge_counts.values())
    unresolved_total = sum(unresolved_counts.values())
    decoded_code_bytes = sum(file_meta[module]["code_bytes"] for module in decoded_modules)
    covered_code_bytes = sum(module_stats[module]["covered_code_bytes"]
                             for module in decoded_modules)
    relocation_referenced = sum(1 for relocation in relocations if relocation["referenced_by"])
    unreachable_count = reachability_counts.get("static_unreachable", 0)

    modules_summary: list[dict[str, Any]] = []
    for module in sorted(file_meta):
        meta = file_meta[module]
        if meta["status"] == "container_decoded":
            stats = module_stats[module]
            item = {
                "module": module,
                "module_sha256": meta["sha256"],
                "status": meta["status"],
                "instructions": stats["instructions"],
                "code_bytes": meta["code_bytes"],
                "covered_code_bytes": stats["covered_code_bytes"],
                "reachability": dict(sorted(stats["reachability"].items())),
                "relocations": sum(meta["table_counts"]),
            }
        else:
            item = {
                "module": module,
                "module_sha256": meta["sha256"],
                "status": meta["status"],
                "instructions": 0,
                "code_bytes": 0,
                "covered_code_bytes": 0,
                "reachability": {},
                "relocations": 0,
            }
        modules_summary.append(item)

    procedures_with_unresolved = 0
    for procedure in procedures_by_id.values():
        slot_count = procedure["source"].get("unresolved_control_slots", 0)
        if isinstance(slot_count, int) and not isinstance(slot_count, bool) and slot_count > 0:
            procedures_with_unresolved += 1

    summary: dict[str, Any] = {
        "schema": EXPORT_SCHEMA,
        "status": "source_ir_preserved_static_traceability_runtime_semantics_unresolved",
        "source": source_field,
        "source_version": source_version,
        "source_ir_status": source_status,
        "exe_sha256": exe_sha256,
        "input_fingerprints": dict(input_fingerprints),
        "completeness": {
            "source_instruction_rows": source_row_count,
            "exported_instruction_nodes": len(node_ids),
            "source_rows_equal_nodes": source_row_count == len(node_ids),
            "decoded_module_count": len(decoded_modules),
            "decoded_code_bytes": decoded_code_bytes,
            "covered_code_bytes": covered_code_bytes,
            "all_decoded_module_code_covered": decoded_code_bytes == covered_code_bytes,
            "relocation_rows_exported": relocation_record_count,
            "relocation_table_counts_match_manifest": True,
            "all_control_targets_resolved": True,
            "all_relocation_operand_references_resolved": True,
            "all_procedures_resolved": True,
            "null_control_targets_emitted_as_edges": 0,
            "status": "pass",
        },
        "modules": modules_summary,
        "instructions": {
            "total": len(node_ids),
            "unreachable": unreachable_count,
            "unreachable_included": True,
            "null_control_table_entries": null_slot_count,
            "by_module": {module: module_stats[module]["instructions"]
                          for module in sorted(decoded_modules)},
            "by_reachability": dict(sorted(reachability_counts.items())),
            "by_semantic_status": dict(sorted(semantic_counts.items())),
            "by_opcode": {str(op): opcode_counts[op]
                          for op in sorted(opcode_counts)},
            "calls_with_unresolved_arguments": sum(call_counts.values()),
            "operand_class_status": dict(sorted(operand_class_counts.items())),
        },
        "calls": {
            "CALL": call_counts.get("CALL", 0),
            "CALLNATIVE": call_counts.get("CALLNATIVE", 0),
            "total": sum(call_counts.values()),
            "argument_status": "unresolved_all",
            "push_argument_status": "not_inferred",
        },
        "native": {
            "registrations": len(native_records),
            "unique_handlers": unique_handlers,
            "native_calls": call_counts.get("CALLNATIVE", 0),
            "handler_semantic_status": "unresolved",
            "effect_names_inferred": 0,
            "identity_uses_handler_va": False,
            "registration_evidence_level": registration_evidence,
        },
        "relocations": {
            "total": relocation_record_count,
            "referenced_by_instructions": relocation_referenced,
            "unreferenced": relocation_record_count - relocation_referenced,
            "by_proof_status": dict(sorted(relocation_proof_counts.items())),
            "value_semantics_inferred_for_non_control": 0,
        },
        "graph": {
            "instruction_nodes": len(node_ids),
            "native_target_nodes": len(native_records),
            "relocation_nodes": relocation_record_count,
            "edges": edge_total,
            "edges_by_type": dict(sorted(edge_counts.items())),
        },
        "unresolved": {
            "records": unresolved_total,
            "by_kind": dict(sorted(unresolved_counts.items())),
            "native_effect_names_inferred": 0,
            "push_arguments_inferred": 0,
        },
        "procedures": {
            "source_count": len(procedures_by_id),
            "referenced_by_instructions": len(procedure_refs),
            "with_unresolved_control_slots": procedures_with_unresolved,
        },
        "identity": {
            "node_id_basis": ("source_version + exe_sha256 + module_sha256 + "
                              "percent-encoded module path + fileoffset"),
            "native_id_basis": ("source_version + exe_sha256 + registration call "
                                "fileoffset; EXE scope"),
            "relocation_id_basis": ("source_version + exe_sha256 + module_sha256 + "
                                    "percent-encoded module path + fileoffset"),
            "edge_id_basis": "sha256 of canonical endpoints, type, and source operand site",
            "address_used_as_identity": False,
            "cross_version_merge": "forbidden; no VA-only joins",
        },
        "limitations": [
            "Static source-IR preservation only; this is not runtime execution or full fidelity proof.",
            "Native handler effect names, argument counts, and argument types are not inferred.",
            "PUSH/stack argument chains are not reconstructed from the instruction stream.",
            "The registration vector is static build evidence, not a runtime vector observation.",
            "Relocation values are semantically resolved only for proven call/control/native-index sites.",
            "Unreachable instructions are preserved, but their dynamic reachability is unknown.",
            "No route, frame, audio, timing, or full-performance claim is made.",
        ],
    }

    record_counts = {
        NODE_FILE: len(node_ids),
        EDGE_FILE: edge_total,
        UNRESOLVED_FILE: unresolved_total,
        RELOCATION_FILE: relocation_record_count,
        NATIVE_FILE: len(native_records),
    }
    return summary, record_counts


def export_ir_trace(input_dir: Any, out_dir: Any, workspace: Any = None, *,
                    allow_borrowed_output: bool = False) -> dict[str, Any]:
    """Create a fresh traceability export and return its summary."""
    workspace_path = resolve_workspace(explicit=workspace)
    source, out = _prepare_output(Path(input_dir), Path(out_dir), workspace_path,
                                  allow_borrowed_output=allow_borrowed_output)

    for name in REQUIRED_INPUT_FILES:
        _require((source / name).is_file(), f"required input is missing: {name}")
    input_fingerprints: dict[str, str | None] = {}
    for name in REQUIRED_INPUT_FILES + OPTIONAL_INPUT_FILES:
        path = source / name
        input_fingerprints[name] = _sha256_file(path) if path.is_file() else None

    stage = Path(tempfile.mkdtemp(prefix=f".{out.name}.stage-", dir=str(out.parent)))
    try:
        summary, record_counts = _build_trace(source, stage, input_fingerprints)
        outputs: dict[str, Any] = {}
        for name in OUTPUT_JSONL:
            output_path = stage / name
            _require(output_path.is_file(), f"internal output is missing: {name}")
            outputs[name] = {
                "sha256": _sha256_file(output_path),
                "records": record_counts[name],
            }
        summary["outputs"] = outputs
        _dump_json(stage / SUMMARY_FILE, summary)
        _require(not out.exists(), f"output directory appeared during export: {out}")
        os.replace(str(stage), str(out))
        return summary
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-borrowed-output', action='store_true',
                        help=('allow a fresh output directory below the authorized '
                              'D:/E盘暂存/codex借用/33-ir-trace-borrowed-output task root'))
    parser.add_argument("--input", type=Path, required=True,
                        help="existing source-IR directory (read only)")
    parser.add_argument("--out", type=Path, required=True,
                        help="fresh output directory inside the workspace")
    parser.add_argument("--workspace", type=Path, default=None,
                        help="workspace root; omitted means search parent AGENTS/Galgame markers")
    parser.add_argument("--quiet", action="store_true", help="suppress the success JSON line")
    args = parser.parse_args(argv)
    try:
        summary = export_ir_trace(args.input, args.out, workspace=args.workspace,
                                  allow_borrowed_output=args.allow_borrowed_output)
    except (TraceError, OSError) as exc:
        print(f"ir_call_traceability failed: {exc}", file=sys.stderr)
        return 2
    if not args.quiet:
        print(json.dumps({
            "status": summary["status"],
            "out": str(Path(args.out).expanduser().resolve()),
            "instructions": summary["instructions"]["total"],
            "edges": summary["graph"]["edges"],
            "unresolved": summary["unresolved"]["records"],
        }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
