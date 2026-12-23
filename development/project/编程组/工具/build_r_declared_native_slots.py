#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only R static constructor-order native-slot table builder.

This module reads the saved R registration-order evidence JSON and the pinned
32-bit R EXE (SHA/PE bytes only).  It never executes or loads the EXE, never
calls native bodies, and never creates a host.  The output is a data-only
address table, emitted as preserved JSON evidence and as a TJS2 data-assignment
module for Scripts.execStorage; it is not an engine result.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import shutil
import stat
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


EVIDENCE_LEVEL = "static_constructor_order_verified/runtime_not_observed"

R_EXE_SHA256 = "b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33"
R_TARGET_VA = 4871248
R_SIGNATURE_CALLS = 809
R_PARENT_REGISTRATIONS = 806
R_CHILD_REGISTRATIONS = 3

WORKSPACE_ROOT = Path(r"E:/ZCode Workspace/Galgame")
# Historical internal name retained for the preserved, non-executable JSON carrier.
TJS_FILENAME = "global.RSceneDeclaredNativeSlots.json"
TJS_DATA_FILENAME = 'r_scene_declared_native_slots_data.tjs'
TJS_SOURCE_LABEL = 'R static constructor order registry'
MANIFEST_FILENAME = "manifest.jsonl"

MAX_REGISTRY_BYTES = 32 * 1024 * 1024
MAX_EXE_BYTES = 512 * 1024 * 1024

IMAGE_FILE_EXECUTABLE_IMAGE = 0x0002
IMAGE_FILE_32BIT_MACHINE = 0x0100
IMAGE_SCN_MEM_EXECUTE = 0x20000000
FILE_ATTRIBUTE_REPARSE_POINT = 0x00000400


class BuildError(RuntimeError):
    """A deterministic, user-facing validation or boundary failure."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__("[{}] {}".format(code, message))


@dataclass(frozen=True)
class ValidationPolicy:
    """Explicit dataset policy.

    Production callers must use validate_evidence(), which always uses the
    immutable PRODUCTION_POLICY.  A different policy exists only for the
    synthetic, test-only seam used by test_r_declared_native_slots.py.
    """

    label: str
    exe_sha256: str
    signature_calls: int
    parent_registrations: int
    child_registrations: int
    target_va: Optional[int]


PRODUCTION_POLICY = ValidationPolicy(
    label="pinned R static registration evidence",
    exe_sha256=R_EXE_SHA256,
    signature_calls=R_SIGNATURE_CALLS,
    parent_registrations=R_PARENT_REGISTRATIONS,
    child_registrations=R_CHILD_REGISTRATIONS,
    target_va=R_TARGET_VA,
)


@dataclass(frozen=True)
class PESection:
    name: str
    virtual_size: int
    virtual_address: int
    raw_size: int
    raw_pointer: int
    characteristics: int

    @property
    def memory_size(self) -> int:
        return self.virtual_size if self.virtual_size else self.raw_size

    @property
    def executable(self) -> bool:
        return bool(self.characteristics & IMAGE_SCN_MEM_EXECUTE)


@dataclass(frozen=True)
class PE32Image:
    data: bytes
    image_base: int
    size_of_image: int
    sections: Tuple[PESection, ...]

    def _raw_matches(self, offset: int) -> List[PESection]:
        matches: List[PESection] = []
        for section in self.sections:
            if section.raw_size and section.raw_pointer <= offset < section.raw_pointer + section.raw_size:
                matches.append(section)
        return matches

    def section_for_va(self, va: int, label: str, error_code: str) -> PESection:
        if isinstance(va, bool) or not isinstance(va, int) or va < 0 or va > 0xFFFFFFFF:
            raise BuildError(error_code, "{} is not a uint32 address: {!r}".format(label, va))
        rva = va - self.image_base
        if rva < 0 or rva >= self.size_of_image:
            raise BuildError(
                error_code,
                "{} 0x{:08X} is outside image range (image base 0x{:08X}, size 0x{:X})".format(
                    label, va, self.image_base, self.size_of_image
                ),
            )
        matches: List[PESection] = []
        for section in self.sections:
            start = section.virtual_address
            end = start + section.memory_size
            if start <= rva < end:
                matches.append(section)
        if not matches:
            raise BuildError(error_code, "{} 0x{:08X} is not covered by any PE section".format(label, va))
        if len(matches) != 1:
            raise BuildError(
                "E_ADDRESS_AMBIGUOUS",
                "{} 0x{:08X} is covered by multiple PE sections; refusing to guess".format(label, va),
            )
        return matches[0]

    def ensure_executable_va(self, va: int, label: str, error_code: str) -> PESection:
        section = self.section_for_va(va, label, error_code)
        if not section.executable:
            raise BuildError(
                error_code,
                "{} 0x{:08X} is in section {} but that section is not executable".format(
                    label, va, section.name
                ),
            )
        return section

    def va_from_file_offset(self, offset: int, label: str, error_code: str) -> int:
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise BuildError(error_code, "{} is not a non-negative file offset: {!r}".format(label, offset))
        matches = self._raw_matches(offset)
        if not matches:
            raise BuildError(error_code, "{} 0x{:X} is not in raw section data".format(label, offset))
        if len(matches) != 1:
            raise BuildError(
                "E_FILE_OFFSET_AMBIGUOUS",
                "{} 0x{:X} is covered by multiple raw sections; refusing to guess".format(label, offset),
            )
        section = matches[0]
        delta = offset - section.raw_pointer
        if delta >= section.memory_size:
            raise BuildError(
                error_code,
                "{} 0x{:X} lies in raw padding beyond section {} memory size".format(
                    label, offset, section.name
                ),
            )
        return self.image_base + section.virtual_address + delta

    def read_file_bytes(self, offset: int, size: int, label: str, error_code: str) -> bytes:
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise BuildError(error_code, "{} has invalid file offset {!r}".format(label, offset))
        if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
            raise BuildError(error_code, "{} has invalid read size {!r}".format(label, size))
        matches = self._raw_matches(offset)
        if not matches:
            raise BuildError(error_code, "{} 0x{:X} is not in raw section data".format(label, offset))
        if len(matches) != 1:
            raise BuildError(
                "E_FILE_OFFSET_AMBIGUOUS",
                "{} 0x{:X} is covered by multiple raw sections; refusing to guess".format(label, offset),
            )
        section = matches[0]
        delta = offset - section.raw_pointer
        if delta + size > section.memory_size:
            raise BuildError(
                error_code,
                "{} 0x{:X} read crosses section {} memory boundary".format(label, offset, section.name),
            )
        if offset + size > len(self.data):
            raise BuildError(error_code, "{} 0x{:X} read crosses EOF".format(label, offset))
        return self.data[offset : offset + size]


@dataclass(frozen=True)
class _Candidate:
    index: int
    push_va: int
    call_va: int
    handler_va: int
    push_fileoffset: int
    call_fileoffset: int
    handler_section: str


@dataclass(frozen=True)
class SlotEvidence:
    index: int
    address: int
    exe_sha256: str
    evidence_level: str
    push_va: int
    call_va: int
    push_fileoffset: int
    call_fileoffset: int
    call_target_va: int
    push_immediate: int
    handler_section: str


@dataclass(frozen=True)
class DatasetEvidence:
    slots: Tuple[SlotEvidence, ...]
    exe_sha256: str
    target_va: int
    parent_registrations: int
    child_registrations: int
    duplicate_handler_count: int
    unique_callsite_count: int


def _workspace_root_path() -> Path:
    return Path(os.path.abspath(str(WORKSPACE_ROOT)))


def _assert_workspace(path: Path, label: str) -> None:
    root = _workspace_root_path()
    if not root.is_dir():
        raise BuildError("E_BOUNDARY_ROOT", "E workspace root is missing: {}".format(root))
    if path.drive.upper() != "E:":
        raise BuildError("E_BOUNDARY_DRIVE", "{} must be on drive E: {}".format(label, path))
    path_norm = os.path.normcase(os.path.abspath(str(path)))
    root_norm = os.path.normcase(str(root))
    try:
        common = os.path.commonpath([path_norm, root_norm])
    except ValueError as exc:
        raise BuildError("E_BOUNDARY_PATH", "{} has an invalid path: {}".format(label, path)) from exc
    if common != root_norm:
        raise BuildError(
            "E_BOUNDARY_PATH",
            "{} is outside the allowed E workspace: {}".format(label, path),
        )


def _reject_reparse_chain(path: Path, label: str) -> None:
    root_norm = os.path.normcase(str(_workspace_root_path()))
    current = os.path.abspath(str(path))
    while True:
        if os.path.lexists(current):
            st = os.lstat(current)
            attributes = int(getattr(st, "st_file_attributes", 0) or 0)
            if stat.S_ISLNK(st.st_mode) or (attributes & FILE_ATTRIBUTE_REPARSE_POINT):
                raise BuildError(
                    "E_BOUNDARY_REPARSE",
                    "{} contains a symlink/reparse point: {}".format(label, current),
                )
        if os.path.normcase(current) == root_norm:
            break
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent


def _absolute_workspace_path(value: str, label: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise BuildError("E_BOUNDARY_PATH", "{} is empty".format(label))
    path = Path(value)
    if not path.is_absolute():
        raise BuildError("E_BOUNDARY_PATH", "{} must be an absolute path: {}".format(label, value))
    path = Path(os.path.abspath(str(path)))
    _assert_workspace(path, label)
    return path


def _existing_input_file(value: str, label: str) -> Path:
    path = _absolute_workspace_path(value, label)
    _reject_reparse_chain(path, label)
    try:
        resolved = path.resolve(strict=True)
    except FileNotFoundError as exc:
        raise BuildError("E_INPUT_MISSING", "{} does not exist: {}".format(label, path)) from exc
    except OSError as exc:
        raise BuildError("E_INPUT_READ", "{} cannot be resolved: {} ({})".format(label, path, exc)) from exc
    _assert_workspace(resolved, label)
    if not resolved.is_file():
        raise BuildError("E_INPUT_TYPE", "{} is not a regular file: {}".format(label, resolved))
    return resolved


def _validate_output_target(value: str) -> Path:
    out = _absolute_workspace_path(value, "--out")
    root = _workspace_root_path()
    if os.path.normcase(str(out)) == os.path.normcase(str(root)):
        raise BuildError("E_OUTPUT_NOT_FRESH", "--out must be a fresh directory below the workspace root")
    parent = out.parent
    if not parent.is_dir():
        raise BuildError(
            "E_OUTPUT_PARENT",
            "--out parent must already exist as a directory; refusing recursive creation: {}".format(parent),
        )
    _reject_reparse_chain(parent, "--out parent")
    if os.path.lexists(str(out)):
        raise BuildError("E_OUTPUT_NOT_FRESH", "--out already exists and will not be overwritten: {}".format(out))
    parent_resolved = parent.resolve(strict=True)
    _assert_workspace(parent_resolved, "--out parent")
    final = parent_resolved / out.name
    if os.path.lexists(str(final)):
        raise BuildError("E_OUTPUT_NOT_FRESH", "--out already exists and will not be overwritten: {}".format(final))
    return final


def _read_limited(path: Path, limit: int, label: str) -> bytes:
    try:
        with open(str(path), "rb") as handle:
            data = handle.read(limit + 1)
    except OSError as exc:
        raise BuildError("E_INPUT_READ", "cannot read {} {}: {}".format(label, path, exc)) from exc
    if len(data) > limit:
        raise BuildError(
            "E_INPUT_SIZE",
            "{} is larger than the explicit limit ({} > {} bytes): {}".format(label, len(data), limit, path),
        )
    return data


def _reject_json_constant(token: str) -> None:
    raise BuildError("E_JSON_CONSTANT", "non-finite JSON number is not allowed: {}".format(token))


def _no_duplicate_keys(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise BuildError("E_JSON_DUPLICATE_KEY", "duplicate JSON object key: {}".format(key))
        result[key] = value
    return result


def _read_registry(path: Path) -> Any:
    raw = _read_limited(path, MAX_REGISTRY_BYTES, "registry")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise BuildError("E_JSON_ENCODING", "registry is not valid UTF-8: {}".format(path)) from exc
    try:
        return json.loads(
            text,
            object_pairs_hook=_no_duplicate_keys,
            parse_constant=_reject_json_constant,
        )
    except BuildError:
        raise
    except json.JSONDecodeError as exc:
        raise BuildError(
            "E_JSON_PARSE",
            "registry JSON parse failed at line {} column {}: {}".format(exc.lineno, exc.colno, exc.msg),
        ) from exc


def _read_exe(path: Path) -> bytes:
    return _read_limited(path, MAX_EXE_BYTES, "EXE")


def _need(data: bytes, offset: int, size: int, what: str) -> None:
    if offset < 0 or size < 0 or offset + size > len(data):
        raise BuildError(
            "E_PE_TRUNCATED",
            "{} needs bytes [{}:{}) but PE size is {}".format(what, offset, offset + size, len(data)),
        )


def _u16(data: bytes, offset: int, what: str) -> int:
    _need(data, offset, 2, what)
    return struct.unpack_from("<H", data, offset)[0]


def _u32(data: bytes, offset: int, what: str) -> int:
    _need(data, offset, 4, what)
    return struct.unpack_from("<I", data, offset)[0]


def parse_pe32(data: bytes) -> PE32Image:
    """Parse only the headers needed to prove PE32 and section ownership."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise BuildError("E_PE_TYPE", "PE input must be bytes-like")
    raw = bytes(data)
    _need(raw, 0, 0x40, "DOS header")
    if raw[0:2] != b"MZ":
        raise BuildError("E_PE_DOS", "missing MZ signature")
    pe_offset = _u32(raw, 0x3C, "e_lfanew")
    _need(raw, pe_offset, 24, "PE signature and COFF header")
    if raw[pe_offset : pe_offset + 4] != b"PE\x00\x00":
        raise BuildError("E_PE_SIGNATURE", "missing PE\\0\\0 signature")
    coff = pe_offset + 4
    machine = _u16(raw, coff, "COFF Machine")
    number_of_sections = _u16(raw, coff + 2, "COFF NumberOfSections")
    size_of_optional_header = _u16(raw, coff + 16, "COFF SizeOfOptionalHeader")
    characteristics = _u16(raw, coff + 18, "COFF Characteristics")

    if machine != 0x014C:
        raise BuildError("E_PE_NOT_32BIT", "PE Machine is 0x{:04X}, expected i386 0x014C".format(machine))
    if not (characteristics & IMAGE_FILE_32BIT_MACHINE):
        raise BuildError("E_PE_NOT_32BIT", "PE is missing IMAGE_FILE_32BIT_MACHINE")
    if not (characteristics & IMAGE_FILE_EXECUTABLE_IMAGE):
        raise BuildError("E_PE_NOT_32BIT", "PE is missing IMAGE_FILE_EXECUTABLE_IMAGE")
    if size_of_optional_header < 96:
        raise BuildError(
            "E_PE_OPTIONAL",
            "PE32 optional header is too small: 0x{:X}".format(size_of_optional_header),
        )

    optional = coff + 20
    _need(raw, optional, 96, "PE32 optional header")
    magic = _u16(raw, optional, "OptionalHeader.Magic")
    if magic != 0x010B:
        raise BuildError("E_PE_NOT_32BIT", "PE optional-header magic is 0x{:04X}, expected PE32 0x010B".format(magic))

    image_base = _u32(raw, optional + 28, "OptionalHeader.ImageBase")
    size_of_image = _u32(raw, optional + 56, "OptionalHeader.SizeOfImage")
    if size_of_image == 0:
        raise BuildError("E_PE_OPTIONAL", "OptionalHeader.SizeOfImage is zero")
    if image_base + size_of_image > 0x100000000:
        raise BuildError("E_PE_OPTIONAL", "PE image range overflows uint32")
    if number_of_sections == 0:
        raise BuildError("E_PE_SECTIONS", "PE has no sections")

    section_table = optional + size_of_optional_header
    _need(raw, section_table, number_of_sections * 40, "PE section table")
    sections: List[PESection] = []
    for index in range(number_of_sections):
        offset = section_table + index * 40
        (
            raw_name,
            virtual_size,
            virtual_address,
            raw_size,
            raw_pointer,
            _pointer_relocations,
            _pointer_line_numbers,
            _number_relocations,
            _number_line_numbers,
            section_characteristics,
        ) = struct.unpack_from("<8sIIIIIIHHI", raw, offset)
        section_name = raw_name.split(b"\x00", 1)[0].decode("ascii", "replace")
        if not section_name:
            section_name = "section{}".format(index)
        memory_size = virtual_size if virtual_size else raw_size
        if virtual_address + memory_size > size_of_image:
            raise BuildError(
                "E_PE_SECTIONS",
                "section {} memory range 0x{:X}+0x{:X} exceeds SizeOfImage 0x{:X}".format(
                    section_name, virtual_address, memory_size, size_of_image
                ),
            )
        if raw_size:
            if raw_pointer + raw_size > len(raw):
                raise BuildError(
                    "E_PE_SECTIONS",
                    "section {} raw range 0x{:X}+0x{:X} exceeds file size 0x{:X}".format(
                        section_name, raw_pointer, raw_size, len(raw)
                    ),
                )
        sections.append(
            PESection(
                name=section_name,
                virtual_size=virtual_size,
                virtual_address=virtual_address,
                raw_size=raw_size,
                raw_pointer=raw_pointer,
                characteristics=section_characteristics,
            )
        )

    if not any(section.executable and section.memory_size for section in sections):
        raise BuildError("E_PE_EXEC_SECTION", "PE has no executable section")

    return PE32Image(
        data=raw,
        image_base=image_base,
        size_of_image=size_of_image,
        sections=tuple(sections),
    )


def _required(container: Dict[str, Any], key: str, label: str) -> Any:
    if key not in container:
        raise BuildError("E_REGISTRY_FIELD", "{} is missing required field {!r}".format(label, key))
    return container[key]


def _as_dict(value: Any, label: str) -> Dict[str, Any]:
    if not isinstance(value, dict):
        raise BuildError("E_REGISTRY_TYPE", "{} must be an object".format(label))
    return value


def _as_list(value: Any, label: str) -> List[Any]:
    if not isinstance(value, list):
        raise BuildError("E_REGISTRY_TYPE", "{} must be an array".format(label))
    return value


def _as_bool(value: Any, label: str) -> bool:
    if not isinstance(value, bool):
        raise BuildError("E_REGISTRY_TYPE", "{} must be a boolean".format(label))
    return value


def _as_str(value: Any, label: str) -> str:
    if not isinstance(value, str):
        raise BuildError("E_REGISTRY_TYPE", "{} must be a string".format(label))
    return value


def _as_int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise BuildError("E_REGISTRY_TYPE", "{} must be a JSON integer, got {!r}".format(label, value))
    return value


def _as_u32(value: Any, label: str) -> int:
    number = _as_int(value, label)
    if number < 0 or number > 0xFFFFFFFF:
        raise BuildError("E_REGISTRY_RANGE", "{} must be uint32, got {}".format(label, number))
    return number


def _as_sha256(value: Any, label: str) -> str:
    text = _as_str(value, label)
    if len(text) != 64 or any(ch not in "0123456789abcdefABCDEF" for ch in text):
        raise BuildError("E_REGISTRY_SHA", "{} is not a 64-hex SHA-256".format(label))
    return text.lower()


def _require_strict_order(part: List[_Candidate], label: str) -> None:
    for previous, current in zip(part, part[1:]):
        if current.push_va <= previous.push_va:
            raise BuildError(
                "E_ORDER",
                "{} order not preserved at candidate {}: push 0x{:08X} <= previous 0x{:08X}".format(
                    label, current.index, current.push_va, previous.push_va
                ),
            )
        if current.call_va <= previous.call_va:
            raise BuildError(
                "E_ORDER",
                "{} order not preserved at candidate {}: call 0x{:08X} <= previous 0x{:08X}".format(
                    label, current.index, current.call_va, previous.call_va
                ),
            )


def _validate_evidence(registry: Any, pe_bytes: bytes, policy: ValidationPolicy) -> DatasetEvidence:
    actual_sha = hashlib.sha256(bytes(pe_bytes)).hexdigest()
    expected_sha = policy.exe_sha256.lower()
    if actual_sha != expected_sha:
        raise BuildError(
            "E_EXE_SHA256_MISMATCH",
            "EXE SHA-256 {} does not equal pinned {}; no fallback EXE is accepted".format(
                actual_sha, expected_sha
            ),
        )

    pe = parse_pe32(pe_bytes)
    data = _as_dict(registry, "registry")

    claimed_sha = _as_sha256(_required(data, "exe_sha256", "registry"), "registry.exe_sha256")
    if claimed_sha != actual_sha:
        raise BuildError(
            "E_REGISTRY_SHA_MISMATCH",
            "registry exe_sha256 {} does not equal observed EXE SHA-256 {}".format(claimed_sha, actual_sha),
        )

    runtime_observed = _as_bool(
        _required(data, "runtime_vector_observed", "registry"),
        "registry.runtime_vector_observed",
    )
    if runtime_observed is not False:
        raise BuildError(
            "E_RUNTIME_OBSERVED",
            "registry claims runtime_vector_observed=true; a static table cannot be labeled runtime_not_observed",
        )

    signature_calls = _as_u32(
        _required(data, "signature_calls", "registry"),
        "registry.signature_calls",
    )
    parent_registrations = _as_u32(
        _required(data, "parent_registrations", "registry"),
        "registry.parent_registrations",
    )
    child_registrations = _as_u32(
        _required(data, "child_registrations", "registry"),
        "registry.child_registrations",
    )
    if signature_calls != policy.signature_calls:
        raise BuildError(
            "E_COUNT",
            "signature_calls {} != required {}".format(signature_calls, policy.signature_calls),
        )
    if parent_registrations != policy.parent_registrations:
        raise BuildError(
            "E_COUNT",
            "parent_registrations {} != required {}".format(
                parent_registrations, policy.parent_registrations
            ),
        )
    if child_registrations != policy.child_registrations:
        raise BuildError(
            "E_COUNT",
            "child_registrations {} != required {}".format(
                child_registrations, policy.child_registrations
            ),
        )
    if parent_registrations + child_registrations != signature_calls:
        raise BuildError(
            "E_COUNT",
            "parent {} + child {} != signature_calls {}".format(
                parent_registrations, child_registrations, signature_calls
            ),
        )

    parent_span_complete = _as_bool(
        _required(data, "parent_span_complete_disassembly", "registry"),
        "registry.parent_span_complete_disassembly",
    )
    if parent_span_complete is not True:
        raise BuildError(
            "E_PARENT_SPAN_INCOMPLETE",
            "parent_span_complete_disassembly must be true; refusing to infer a partial order",
        )
    parent_span_call_count = _as_u32(
        _required(data, "parent_span_call_count", "registry"),
        "registry.parent_span_call_count",
    )
    if parent_span_call_count != parent_registrations:
        raise BuildError(
            "E_PARENT_SPAN_COUNT",
            "parent_span_call_count {} != parent_registrations {}".format(
                parent_span_call_count, parent_registrations
            ),
        )
    other_targets = _as_list(
        _required(data, "parent_span_other_call_targets", "registry"),
        "registry.parent_span_other_call_targets",
    )
    if other_targets:
        raise BuildError(
            "E_PARENT_SPAN_TARGETS",
            "parent_span_other_call_targets is not empty; complete static order is not proven",
        )
    branches = _as_list(
        _required(data, "parent_span_branches", "registry"),
        "registry.parent_span_branches",
    )
    if branches:
        raise BuildError(
            "E_PARENT_SPAN_BRANCHES",
            "parent_span_branches is not empty; complete static order is not proven",
        )

    target_va = _as_u32(_required(data, "target_va", "registry"), "registry.target_va")
    if policy.target_va is not None and target_va != policy.target_va:
        raise BuildError(
            "E_TARGET_MISMATCH",
            "target_va {} != required {}".format(target_va, policy.target_va),
        )
    pe.ensure_executable_va(target_va, "target_va", "E_TARGET_NOT_EXECUTABLE")

    child_before_parent_call_va = _as_u32(
        _required(data, "child_before_parent_call_va", "registry"),
        "registry.child_before_parent_call_va",
    )
    child_ctor_va = _as_u32(
        _required(data, "child_ctor_va", "registry"),
        "registry.child_ctor_va",
    )
    pe.ensure_executable_va(
        child_before_parent_call_va,
        "child_before_parent_call_va",
        "E_CHILD_ADDRESS_NOT_EXECUTABLE",
    )
    pe.ensure_executable_va(child_ctor_va, "child_ctor_va", "E_CHILD_ADDRESS_NOT_EXECUTABLE")
    if child_before_parent_call_va >= child_ctor_va:
        raise BuildError(
            "E_CHILD_ORDER",
            "child_before_parent_call_va 0x{:08X} must be below child_ctor_va 0x{:08X}".format(
                child_before_parent_call_va, child_ctor_va
            ),
        )

    raw_candidates = _as_list(
        _required(data, "static_vector_candidate", "registry"),
        "registry.static_vector_candidate",
    )
    if len(raw_candidates) != signature_calls:
        raise BuildError(
            "E_COUNT",
            "static_vector_candidate length {} != signature_calls {}".format(
                len(raw_candidates), signature_calls
            ),
        )

    candidates: List[_Candidate] = []
    seen_callsites: Dict[int, int] = {}
    for index, raw_entry in enumerate(raw_candidates):
        label = "static_vector_candidate[{}]".format(index)
        entry = _as_dict(raw_entry, label)
        push_va = _as_u32(_required(entry, "push_va", label), label + ".push_va")
        call_va = _as_u32(_required(entry, "call_va", label), label + ".call_va")
        handler_va = _as_u32(_required(entry, "handler_va", label), label + ".handler_va")
        push_fileoffset = _as_u32(
            _required(entry, "push_fileoffset", label), label + ".push_fileoffset"
        )
        call_fileoffset = _as_u32(
            _required(entry, "call_fileoffset", label), label + ".call_fileoffset"
        )

        handler_section = pe.ensure_executable_va(
            handler_va,
            label + ".handler_va",
            "E_HANDLER_NOT_EXECUTABLE",
        )
        pe.ensure_executable_va(
            push_va,
            label + ".push_va",
            "E_CALLSITE_NOT_EXECUTABLE",
        )
        pe.ensure_executable_va(
            call_va,
            label + ".call_va",
            "E_CALLSITE_NOT_EXECUTABLE",
        )

        if call_va in seen_callsites:
            raise BuildError(
                "E_DUPLICATE_CALLSITE",
                "duplicate call_va 0x{:08X} at candidate {} and candidate {}; refusing to deduplicate".format(
                    call_va, seen_callsites[call_va], index
                ),
            )
        seen_callsites[call_va] = index

        candidates.append(
            _Candidate(
                index=index,
                push_va=push_va,
                call_va=call_va,
                handler_va=handler_va,
                push_fileoffset=push_fileoffset,
                call_fileoffset=call_fileoffset,
                handler_section=handler_section.name,
            )
        )

    if child_registrations:
        child_part = candidates[:child_registrations]
        parent_part = candidates[child_registrations:]
        if any(candidate.call_va < child_ctor_va for candidate in child_part):
            raise BuildError(
                "E_ORDER",
                "the child prefix contains a callsite below child_ctor_va 0x{:08X}; order is not preserved".format(
                    child_ctor_va
                ),
            )
        if any(candidate.call_va >= child_ctor_va for candidate in parent_part):
            raise BuildError(
                "E_ORDER",
                "a parent candidate falls inside the child constructor; child prefix/parent order is not preserved",
            )
        if parent_part and parent_part[0].call_va <= child_before_parent_call_va:
            raise BuildError(
                "E_ORDER",
                "the first parent registration 0x{:08X} is not after child_before_parent_call_va 0x{:08X}".format(
                    parent_part[0].call_va, child_before_parent_call_va
                ),
            )
        _require_strict_order(child_part, "child registrations")
        _require_strict_order(parent_part, "parent registrations")
    else:
        _require_strict_order(candidates, "registrations")

    slots: List[SlotEvidence] = []
    for candidate in candidates:
        label = "static_vector_candidate[{}]".format(candidate.index)
        push_va_from_offset = pe.va_from_file_offset(
            candidate.push_fileoffset,
            label + ".push_fileoffset",
            "E_FILE_OFFSET_MISMATCH",
        )
        if push_va_from_offset != candidate.push_va:
            raise BuildError(
                "E_FILE_OFFSET_MISMATCH",
                "{} push_fileoffset 0x{:X} maps to VA 0x{:08X}, not push_va 0x{:08X}".format(
                    label, candidate.push_fileoffset, push_va_from_offset, candidate.push_va
                ),
            )
        call_va_from_offset = pe.va_from_file_offset(
            candidate.call_fileoffset,
            label + ".call_fileoffset",
            "E_FILE_OFFSET_MISMATCH",
        )
        if call_va_from_offset != candidate.call_va:
            raise BuildError(
                "E_FILE_OFFSET_MISMATCH",
                "{} call_fileoffset 0x{:X} maps to VA 0x{:08X}, not call_va 0x{:08X}".format(
                    label, candidate.call_fileoffset, call_va_from_offset, candidate.call_va
                ),
            )

        push_code = pe.read_file_bytes(
            candidate.push_fileoffset,
            5,
            label + ".push_fileoffset",
            "E_FILE_OFFSET_MISMATCH",
        )
        if push_code[0] != 0x68:
            raise BuildError(
                "E_PUSH_OPCODE_MISMATCH",
                "{} push at VA 0x{:08X} is opcode 0x{:02X}, expected push imm32 0x68".format(
                    label, candidate.push_va, push_code[0]
                ),
            )
        push_immediate = struct.unpack_from("<I", push_code, 1)[0]
        if push_immediate != candidate.handler_va:
            raise BuildError(
                "E_PUSH_IMMEDIATE_MISMATCH",
                "{} push immediate 0x{:08X} != handler_va 0x{:08X}".format(
                    label, push_immediate, candidate.handler_va
                ),
            )

        call_code = pe.read_file_bytes(
            candidate.call_fileoffset,
            5,
            label + ".call_fileoffset",
            "E_FILE_OFFSET_MISMATCH",
        )
        if call_code[0] != 0xE8:
            raise BuildError(
                "E_CALL_OPCODE_MISMATCH",
                "{} call at VA 0x{:08X} is opcode 0x{:02X}, expected direct call 0xE8".format(
                    label, candidate.call_va, call_code[0]
                ),
            )
        relative = struct.unpack_from("<i", call_code, 1)[0]
        call_target_va = (candidate.call_va + 5 + relative) & 0xFFFFFFFF
        if call_target_va != target_va:
            raise BuildError(
                "E_CALL_TARGET_MISMATCH",
                "{} direct call target 0x{:08X} != target_va 0x{:08X}".format(
                    label, call_target_va, target_va
                ),
            )

        slots.append(
            SlotEvidence(
                index=candidate.index,
                address=candidate.handler_va,
                exe_sha256=actual_sha,
                evidence_level=EVIDENCE_LEVEL,
                push_va=candidate.push_va,
                call_va=candidate.call_va,
                push_fileoffset=candidate.push_fileoffset,
                call_fileoffset=candidate.call_fileoffset,
                call_target_va=call_target_va,
                push_immediate=push_immediate,
                handler_section=candidate.handler_section,
            )
        )

    duplicate_handler_count = len(slots) - len({slot.address for slot in slots})
    return DatasetEvidence(
        slots=tuple(slots),
        exe_sha256=actual_sha,
        target_va=target_va,
        parent_registrations=parent_registrations,
        child_registrations=child_registrations,
        duplicate_handler_count=duplicate_handler_count,
        unique_callsite_count=len(seen_callsites),
    )


def validate_evidence(registry: Any, pe_bytes: bytes) -> DatasetEvidence:
    """Production validation; the SHA/count/target policy is not configurable."""
    return _validate_evidence(registry, pe_bytes, PRODUCTION_POLICY)


def _validate_evidence_for_tests(registry: Any, pe_bytes: bytes, policy: ValidationPolicy) -> DatasetEvidence:
    """Private test-only seam for synthetic minimal PE/metadata fixtures."""
    return _validate_evidence(registry, pe_bytes, policy)


def _public_slot(slot: SlotEvidence) -> Dict[str, Any]:
    return {
        "index": slot.index,
        "address": slot.address,
        "exe_sha256": slot.exe_sha256,
        "evidence_level": slot.evidence_level,
    }


def _tjs_quote(value: str) -> str:
    """Match the input-75 TJS data serializer's escape table."""
    out = [chr(34)]
    for ch in value:
        code = ord(ch)
        if code == 34:
            out.append(chr(92) + chr(34))
        elif code == 92:
            out.append(chr(92) + chr(92))
        elif code == 10:
            out.append(chr(92) + 'n')
        elif code == 13:
            out.append(chr(92) + 'r')
        elif code == 9:
            out.append(chr(92) + 't')
        elif 0x20 <= code <= 0x7E:
            out.append(ch)
        elif code <= 0xFFFF:
            out.append(chr(92) + 'u%04x' % code)
        else:
            code -= 0x10000
            out.append(
                chr(92)
                + 'u%04x' % (0xD800 + (code >> 10))
                + chr(92)
                + 'u%04x' % (0xDC00 + (code & 0x3FF))
            )
    out.append(chr(34))
    return ''.join(out)


def _tjs_literal(value: Any) -> str:
    """Serialize scalar/list/dictionary data using TJS2 literals."""
    if value is True:
        return '1'
    if value is False:
        return '0'
    if value is None:
        return 'void'
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, str):
        return _tjs_quote(value)
    if isinstance(value, (list, tuple)):
        return '[' + ','.join(_tjs_literal(item) for item in value) + ']'
    if isinstance(value, dict):
        parts: List[str] = []
        for key, item in value.items():
            if not isinstance(key, str):
                raise BuildError(
                    'E_TJS_KEY_NOT_STRING',
                    'TJS dictionary keys must be strings',
                )
            parts.append('%s => %s' % (_tjs_quote(key), _tjs_literal(item)))
        return '%[' + ','.join(parts) + ']'
    raise BuildError(
        'E_TJS_VALUE_UNSUPPORTED',
        'cannot serialize {} as a TJS data literal'.format(type(value).__name__),
    )


def _render_tjs_data(dataset: DatasetEvidence) -> str:
    """Emit the Scripts.execStorage data-assignment module for the 81 contract."""
    payload: Dict[str, Any] = {
        'rows': [_public_slot(slot) for slot in dataset.slots],
        'source': TJS_SOURCE_LABEL,
        'source_sha256': dataset.exe_sha256,
        'evidence_level': EVIDENCE_LEVEL,
    }
    lines = (
        '// Static constructor-order native-slot data only; runtime_not_observed.',
        '// Native bodies are neither embedded nor executed by this data module.',
        'global.RSceneDeclaredNativeSlots = ' + _tjs_literal(payload) + ';',
    )
    return chr(10).join(lines) + chr(10)


def _render_outputs(dataset: DatasetEvidence) -> Dict[str, str]:
    public_slots = [_public_slot(slot) for slot in dataset.slots]
    callsite_evidence = [
        {
            "index": slot.index,
            "address": slot.address,
            "push_va": slot.push_va,
            "call_va": slot.call_va,
            "push_fileoffset": slot.push_fileoffset,
            "call_fileoffset": slot.call_fileoffset,
            "push_immediate": slot.push_immediate,
            "call_target_va": slot.call_target_va,
            "handler_section": slot.handler_section,
        }
        for slot in dataset.slots
    ]

    document: Dict[str, Any] = {
        "schema": "lucifen-r-scene-declared-native-slots/1",
        "format": "data-only JSON; not executable TJS source",
        "evidence_level": EVIDENCE_LEVEL,
        "static_constructor_order_verified": True,
        "runtime_vector_observed": False,
        "runtime_observed": False,
        "slot_count": len(public_slots),
        "exe_sha256": dataset.exe_sha256,
        "target_symbol_va": dataset.target_va,
        "parent_registrations": dataset.parent_registrations,
        "child_registrations": dataset.child_registrations,
        "duplicate_handlers_preserved": dataset.duplicate_handler_count,
        "unique_callsites": dataset.unique_callsite_count,
        "global.RSceneDeclaredNativeSlots": public_slots,
        "evidence": {
            "evidence_level": EVIDENCE_LEVEL,
            "source_registration": "r-registration-order-verification.json",
            "ot_source_ir_registration_used": False,
            "static_constructor_order_verified": True,
            "runtime_vector_observed": False,
            "parent_span_complete_disassembly": True,
            "parent_span_branches": [],
            "parent_span_other_call_targets": [],
            "callsite_evidence": callsite_evidence,
            "dispatch_contract": (
                "address-only target symbol table for the existing target-VM native handler dispatch; "
                "a missing business provider remains blocked by the existing execution layer and "
                "must not default to return 0"
            ),
            "claims": {
                "host_created": False,
                "original_native_bodies_called": False,
                "original_exe_embedded": False,
                "whole_engine": False,
                "graphics_or_audio_result": False,
                "runtime_observed": False,
            },
        },
    }

    json_text = json.dumps(document, ensure_ascii=False, indent=2, sort_keys=False) + "\n"
    manifest_lines = [
        json.dumps(_public_slot(slot), ensure_ascii=True, separators=(",", ":"))
        for slot in dataset.slots
    ]
    manifest_text = "\n".join(manifest_lines) + "\n"
    tjs_data_text = _render_tjs_data(dataset)
    return {
        TJS_FILENAME: json_text,
        TJS_DATA_FILENAME: tjs_data_text,
        MANIFEST_FILENAME: manifest_text,
    }


def _write_outputs_atomic(out: Path, rendered: Dict[str, str]) -> None:
    expected = {TJS_FILENAME, TJS_DATA_FILENAME, MANIFEST_FILENAME}
    if set(rendered) != expected:
        raise BuildError("E_INTERNAL_OUTPUT", "rendered output names do not match the contract")

    parent = out.parent
    stage = parent / (".r-native-slots-stage-" + secrets.token_hex(12))
    try:
        stage.mkdir(mode=0o700)
        for filename in (TJS_FILENAME, TJS_DATA_FILENAME, MANIFEST_FILENAME):
            target = stage / filename
            with open(str(target), "x", encoding="utf-8", newline="\n") as handle:
                handle.write(rendered[filename])
                handle.flush()
                os.fsync(handle.fileno())
        if os.path.lexists(str(out)):
            raise BuildError(
                "E_OUTPUT_NOT_FRESH",
                "--out appeared while validation was running; refusing to overwrite: {}".format(out),
            )
        os.rename(str(stage), str(out))
    except BuildError:
        shutil.rmtree(str(stage), ignore_errors=True)
        raise
    except OSError as exc:
        shutil.rmtree(str(stage), ignore_errors=True)
        raise BuildError("E_OUTPUT_WRITE", "atomic output write failed: {}".format(exc)) from exc


def build_outputs(registry_arg: str, exe_arg: str, out_arg: str) -> Dict[str, Any]:
    out = _validate_output_target(out_arg)
    registry_path = _existing_input_file(registry_arg, "--registry")
    exe_path = _existing_input_file(exe_arg, "--exe")

    registry = _read_registry(registry_path)
    exe_bytes = _read_exe(exe_path)
    dataset = validate_evidence(registry, exe_bytes)
    rendered = _render_outputs(dataset)
    _write_outputs_atomic(out, rendered)

    return {
        "schema": "lucifen-r-scene-declared-native-slots-build/1",
        "build_status": "static_constructor_order_verified_table_written",
        "evidence_level": EVIDENCE_LEVEL,
        "static_constructor_order_verified": True,
        "runtime_vector_observed": False,
        "exe_sha256": dataset.exe_sha256,
        "target_symbol_va": dataset.target_va,
        "slot_count": len(dataset.slots),
        "duplicate_handler_count": dataset.duplicate_handler_count,
        "unique_callsite_count": dataset.unique_callsite_count,
        "outputs": {
            "json_data": str(out / TJS_FILENAME),
            "tjs_data": str(out / TJS_DATA_FILENAME),
            "manifest": str(out / MANIFEST_FILENAME),
        },
        "scope_note": (
            "Static R symbol-address JSON and loadable TJS data assignment only; no runtime "
            "observation, native-body execution, "
            "engine, graphics, or audio result is claimed."
        ),
    }


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build a read-only R declared native-slot table from saved evidence.",
        allow_abbrev=False,
    )
    parser.add_argument("--registry", required=True, help="saved r-registration-order-verification.json")
    parser.add_argument("--exe", required=True, help="pinned R ORETUBAR.EXE (read-only SHA/PE only)")
    parser.add_argument("--out", required=True, help="fresh output directory below the E workspace root")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    try:
        report = build_outputs(args.registry, args.exe, args.out)
    except BuildError as exc:
        sys.stderr.write("ERROR[{}]: {}\n".format(exc.code, exc.message))
        return 2
    except Exception as exc:  # pragma: no cover - defensive CLI boundary
        sys.stderr.write("ERROR[E_UNEXPECTED]: {}: {}\n".format(type(exc).__name__, exc))
        return 3
    sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
