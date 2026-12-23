#!/usr/bin/env python3
"""Lossless, local-only source-byte envelope for OT/OTA/OTV/OTR trees.

The tool deliberately separates byte preservation from format interpretation.
Every regular file is copied verbatim into a content-addressed blob.  Optional
parser output is diagnostic metadata only and is never consulted by restore.

Commands are intentionally explicit about workspace boundaries:

    source_lossless_bundle.py capture --input DIR --out FRESH_BUNDLE
    source_lossless_bundle.py verify  --bundle BUNDLE
    source_lossless_bundle.py restore --bundle BUNDLE --out FRESH_RESTORE
    source_lossless_bundle.py --self-test

No network, package, Git, registry, or original-tree write path exists.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Mapping
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat as statmod
import sys
import tempfile
import types
import unicodedata
from typing import Any, Iterable


SCHEMA = "galgame.source-lossless-bundle"
BUNDLE_VERSION = 1
TOOL_VERSION = "1.0.0"
MANIFEST_NAME = "manifest.json"
SIDECAR_NAME = "MANIFEST.sha256"
BLOB_ROOT = "blobs/sha256"
DEFAULT_CHUNK_SIZE = 1024 * 1024
DEFAULT_METADATA_LIMIT = 64 * 1024 * 1024
MAX_METADATA_LIMIT = 256 * 1024 * 1024
MAX_MANIFEST_BYTES = 128 * 1024 * 1024
PSV_ENTRYPOINT = "inspect_source_bytes"

FORMAT_HINTS = {
    ".ot": "OT",
    ".ota": "OTA",
    ".otv": "OTV",
    ".otr": "OTR",
}
FORMAT_HINT_VALUES = {"OT", "OTA", "OTV", "OTR", "UNKNOWN"}
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
SIDECAR_LINE = re.compile(r"([0-9a-f]{64})  manifest\.json\n\Z")
RESERVED_WINDOWS_STEMS = {
    "CON", "PRN", "AUX", "NUL", "CLOCK$", "CONIN$", "CONOUT$",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


class BundleError(Exception):
    """Base error for capture, verification, and restore failures."""


class BundleIntegrityError(BundleError):
    """The bundle or its manifest failed an integrity/structural check."""


class UnsafePathError(BundleError):
    """A source or manifest path cannot be restored portably and safely."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _utf8_key(value: str) -> bytes:
    return value.encode("utf-8")


def _short_error(exc: BaseException) -> str:
    text = str(exc).replace("\r", " ").replace("\n", " ")
    text = "".join(ch if ch.isprintable() else " " for ch in text)
    return f"{type(exc).__name__}: {text[:400]}"


def find_workspace(start: Path | str | None = None) -> Path:
    """Find the workspace by the nearest AGENTS.md, then a Galgame marker."""
    candidate = Path(start) if start is not None else Path(__file__)
    candidate = candidate.resolve()
    if candidate.is_file():
        candidate = candidate.parent
    for parent in (candidate, *candidate.parents):
        if (parent / "AGENTS.md").is_file():
            return parent
    for parent in (candidate, *candidate.parents):
        if parent.name.casefold() == "galgame":
            return parent
    raise BundleError(
        "workspace marker not found; provide --workspace-root (nearest AGENTS.md "
        "or a parent directory named Galgame)"
    )


def workspace_root_from(value: Path | str | None) -> Path:
    if value is None:
        root = find_workspace()
    else:
        root = Path(value).resolve()
        if not root.is_dir():
            raise BundleError(f"workspace root is not a directory: {root}")
    return root


def _norm_abs(path: Path | str) -> str:
    return os.path.normcase(os.path.abspath(os.fspath(path)))


def _is_within(child: Path | str, parent: Path | str) -> bool:
    child_s, parent_s = _norm_abs(child), _norm_abs(parent)
    try:
        return os.path.commonpath([child_s, parent_s]) == parent_s
    except ValueError:
        return False


def _ensure_within(child: Path | str, parent: Path | str, label: str) -> None:
    if not _is_within(child, parent):
        raise BundleError(f"{label} is outside the workspace: {child} not under {parent}")


def _overlaps(left: Path | str, right: Path | str) -> bool:
    return _is_within(left, right) or _is_within(right, left)


def _is_reparse(st: os.stat_result) -> bool:
    attrs = getattr(st, "st_file_attributes", 0)
    flag = getattr(statmod, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return bool(attrs & flag)


def _collision_key(path: str) -> str:
    return unicodedata.normalize("NFC", path).casefold()


def validate_relative_path(path: str) -> None:
    """Validate a portable, traversal-free slash-separated relative path."""
    if not isinstance(path, str):
        raise UnsafePathError("manifest path is not a string")
    if not path:
        raise UnsafePathError("empty relative path")
    if "\x00" in path:
        raise UnsafePathError("NUL byte in relative path")
    if path.startswith(("/", "\\")) or path.endswith("/"):
        raise UnsafePathError(f"absolute or directory-terminated path: {path!r}")
    if "\\" in path:
        raise UnsafePathError(f"backslash is not accepted in canonical relative paths: {path!r}")
    for component in path.split("/"):
        if component in ("", ".", ".."):
            raise UnsafePathError(f"empty/dot path component in {path!r}")
        if component.endswith((" ", ".")):
            raise UnsafePathError(f"trailing space/dot in path component: {component!r}")
        if ":" in component:
            raise UnsafePathError(f"colon/alternate-data-stream syntax in path component: {component!r}")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in component):
            raise UnsafePathError(f"control character in path component: {component!r}")
        try:
            component.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise UnsafePathError(f"path component is not valid UTF-8 text: {component!r}") from exc
        if len(component) > 255:
            raise UnsafePathError(f"path component exceeds 255 characters: {component!r}")
        stem = component.split(".", 1)[0].rstrip(" .").upper()
        if stem in RESERVED_WINDOWS_STEMS:
            raise UnsafePathError(f"reserved Windows path name: {component!r}")


def _path_of(item: Any) -> str:
    if isinstance(item, Mapping):
        value = item.get("path")
    else:
        value = item
    if not isinstance(value, str):
        raise UnsafePathError("entry lacks a string path")
    return value


def validate_entry_paths(entries: Iterable[Any], directories: Iterable[Any] = ()) -> None:
    """Reject duplicates, case/NFC collisions, and file/directory conflicts."""
    seen: dict[str, tuple[str, str]] = {}
    entries_list = list(entries)
    directories_list = list(directories)
    for kind, items in (("file", entries_list), ("directory", directories_list)):
        for item in items:
            path = _path_of(item)
            validate_relative_path(path)
            key = _collision_key(path)
            previous = seen.get(key)
            if previous is not None:
                raise UnsafePathError(
                    f"path collision ({previous[0]} {previous[1]!r} vs {kind} {path!r}) "
                    "after casefold/NFC normalization"
                )
            seen[key] = (kind, path)

    for item in entries_list:
        path = _path_of(item)
        parts = path.split("/")
        for index in range(1, len(parts)):
            ancestor = "/".join(parts[:index])
            owner = seen.get(_collision_key(ancestor))
            if owner is not None and owner[0] == "file":
                raise UnsafePathError(
                    f"file {owner[1]!r} is an ancestor of file {path!r}"
                )


def _format_hint(path: str) -> tuple[str, str]:
    suffix = PurePosixPath(path).suffix.lower()
    return suffix, FORMAT_HINTS.get(suffix, "UNKNOWN")


def _join_rel(root: Path, relative: str) -> Path:
    current = root
    for component in relative.split("/"):
        current = current / component
    return current


def _parents_of(relative: str) -> list[str]:
    parts = relative.split("/")
    return ["/".join(parts[:index]) for index in range(1, len(parts))]


def _lexists(path: Path) -> bool:
    return os.path.lexists(os.fspath(path))


def _require_regular(path: Path) -> os.stat_result:
    try:
        st = path.lstat()
    except OSError as exc:
        raise BundleIntegrityError(f"cannot lstat expected regular file {path}: {exc}") from exc
    if not statmod.S_ISREG(st.st_mode) or _is_reparse(st):
        raise BundleIntegrityError(f"expected a non-reparse regular file: {path}")
    return st


def _scan_tree(root: Path) -> tuple[list[str], list[dict[str, Any]]]:
    """Read-only recursive inventory. Special entries fail instead of being skipped."""
    root = Path(root)
    if not root.is_dir():
        raise BundleError(f"inventory root is not a directory: {root}")
    directories: list[str] = []
    files: list[dict[str, Any]] = []

    def visit(directory: Path, relative_parts: list[str]) -> None:
        try:
            with os.scandir(directory) as iterator:
                items = sorted(list(iterator), key=lambda entry: entry.name)
        except OSError as exc:
            raise BundleError(f"cannot enumerate {directory}: {exc}") from exc
        for entry in items:
            relative = "/".join(relative_parts + [entry.name])
            try:
                st = entry.stat(follow_symlinks=False)
            except OSError as exc:
                raise BundleError(f"cannot stat source entry {relative!r}: {exc}") from exc
            if entry.is_symlink() or _is_reparse(st):
                raise BundleError(
                    f"symlink/junction/reparse entry is explicitly rejected, not followed: {relative!r}"
                )
            if statmod.S_ISDIR(st.st_mode):
                validate_relative_path(relative)
                directories.append(relative)
                visit(Path(entry.path), relative_parts + [entry.name])
            elif statmod.S_ISREG(st.st_mode):
                validate_relative_path(relative)
                files.append({"path": relative, "abs": Path(entry.path), "stat": st})
            else:
                raise BundleError(
                    f"non-regular special entry is explicitly rejected, not skipped: {relative!r}"
                )

    visit(root, [])
    directories.sort(key=_utf8_key)
    files.sort(key=lambda item: _utf8_key(item["path"]))
    validate_entry_paths(files, directories)
    return directories, files


def inventory_sha256(directories: Iterable[str], entries: Iterable[Mapping[str, Any]]) -> str:
    """Deterministic digest of paths, content identities, sizes, and directories."""
    digest = hashlib.sha256()
    digest.update(b"galgame-source-lossless-inventory\x00v1\x00")
    for relative in directories:
        digest.update(b"D\x00")
        digest.update(relative.encode("utf-8"))
        digest.update(b"\x00")
    for entry in entries:
        digest.update(b"F\x00")
        digest.update(entry["path"].encode("utf-8"))
        digest.update(b"\x00")
        digest.update(str(entry["size"]).encode("ascii"))
        digest.update(b"\x00")
        digest.update(entry["sha256"].encode("ascii"))
        digest.update(b"\x00")
    return digest.hexdigest()


def _blob_rel(sha256: str) -> str:
    return f"{BLOB_ROOT}/{sha256[:2]}/{sha256}"


def _json_bytes(obj: Any) -> bytes:
    text = json.dumps(
        obj,
        ensure_ascii=False,
        sort_keys=True,
        indent=2,
        allow_nan=False,
    ) + "\n"
    return text.encode("utf-8")


def _exclusive_write(path: Path, data: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(path, flags, 0o666)
    except OSError as exc:
        raise BundleError(f"cannot create new file {path}: {exc}") from exc
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError as exc:
        raise BundleError(f"cannot write new file {path}: {exc}") from exc


def _hash_file(path: Path, chunk_size: int = DEFAULT_CHUNK_SIZE) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        while True:
            chunk = stream.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _read_limited(path: Path, limit: int) -> tuple[bytes | None, str | None]:
    if limit <= 0:
        return None, "disabled"
    with open(path, "rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        return None, "limit"
    return data, None


def _precheck_fresh_output(path: Path | str, workspace: Path, forbidden: Iterable[Path]) -> Path:
    requested = Path(path)
    if _lexists(requested):
        raise BundleError(f"output path already exists; fresh output is required: {requested}")
    resolved = requested.resolve(strict=False)
    _ensure_within(resolved, workspace, "output path")
    for item in forbidden:
        other = Path(item).resolve()
        if _overlaps(resolved, other):
            raise BundleError(f"output path overlaps a protected tree: {resolved} vs {other}")
    return resolved


def _create_fresh_dir(resolved: Path, workspace: Path) -> Path:
    resolved.parent.mkdir(parents=True, exist_ok=True)
    _ensure_within(resolved.parent.resolve(), workspace, "output parent")
    if _lexists(resolved):
        raise BundleError(f"output path appeared before creation; fresh output is required: {resolved}")
    try:
        os.mkdir(resolved)
    except OSError as exc:
        raise BundleError(f"cannot create fresh output directory {resolved}: {exc}") from exc
    return resolved.resolve()


def _load_module_file(path: Path | str, role: str) -> tuple[types.ModuleType, str, str]:
    """Load a supplied parser without writing bytecode beside the original."""
    source = Path(path).resolve()
    if not source.is_file():
        raise BundleError(f"optional metadata module not found: {source}")
    raw = source.read_bytes()
    module_sha = sha256_bytes(raw)
    safe_role = re.sub(r"[^A-Za-z0-9_]", "_", role)
    module_name = f"_source_lossless_{safe_role}_{module_sha[:16]}"
    module = types.ModuleType(module_name)
    module.__file__ = str(source)
    module.__package__ = ""
    sys.modules[module_name] = module

    old_no_bytecode = sys.dont_write_bytecode
    parent = str(source.parent)
    inserted = parent not in sys.path
    if inserted:
        sys.path.insert(0, parent)
    try:
        sys.dont_write_bytecode = True
        code = compile(raw, str(source), "exec")
        exec(code, module.__dict__)
    except Exception as exc:
        sys.modules.pop(module_name, None)
        raise BundleError(
            f"cannot load optional metadata module {source.name}: {_short_error(exc)}"
        ) from exc
    finally:
        sys.dont_write_bytecode = old_no_bytecode
        if inserted:
            try:
                sys.path.remove(parent)
            except ValueError:
                pass
    return module, module_sha, source.name


def _prepare_providers(
    source_ir_module: Path | str | None,
    otv_lossless_module: Path | str | None,
    psv_lossless_module: Path | str | None,
) -> tuple[dict[str, types.ModuleType], list[dict[str, Any]]]:
    modules: dict[str, types.ModuleType] = {}
    descriptors: list[dict[str, Any]] = []

    if source_ir_module is not None:
        module, module_sha, module_file = _load_module_file(source_ir_module, "source_ir")
        for name in ("parse_container", "decode"):
            if not callable(getattr(module, name, None)):
                raise BundleError(
                    f"source_ir adapter requires callable {name}(); no replacement implementation was invented"
                )
        modules["source_ir"] = module
        descriptors.append(
            {
                "name": "source_ir",
                "state": "enabled",
                "module_file": module_file,
                "module_sha256": module_sha,
                "entry_points": ["parse_container", "decode"],
                "selection": "every_regular_file; supplied parser performs its own magic sniff",
                "fidelity_role": "diagnostic_metadata_only",
            }
        )

    if otv_lossless_module is not None:
        module, module_sha, module_file = _load_module_file(otv_lossless_module, "otv_lossless")
        if not callable(getattr(module, "build_blocks", None)):
            raise BundleError(
                "otv_lossless adapter requires callable build_blocks(); no replacement implementation was invented"
            )
        modules["otv_lossless"] = module
        descriptors.append(
            {
                "name": "otv_lossless",
                "state": "enabled",
                "module_file": module_file,
                "module_sha256": module_sha,
                "entry_points": ["build_blocks"],
                "selection": "extension hint .otv only; the hint is not a format proof",
                "fidelity_role": "diagnostic_metadata_only",
            }
        )

    if psv_lossless_module is not None:
        module, module_sha, module_file = _load_module_file(psv_lossless_module, "psv_lossless")
        if not callable(getattr(module, PSV_ENTRYPOINT, None)):
            raise BundleError(
                f"psv_lossless adapter requires {PSV_ENTRYPOINT}(data, *, relative_path); "
                "no parser API is guessed or synthesized"
            )
        modules["psv_lossless"] = module
        descriptors.append(
            {
                "name": "psv_lossless",
                "state": "enabled",
                "module_file": module_file,
                "module_sha256": module_sha,
                "entry_points": [PSV_ENTRYPOINT],
                "selection": "every_regular_file; supplied adapter decides applicability",
                "adapter_contract": (
                    f"{PSV_ENTRYPOINT}(data: bytes, *, relative_path: str) -> JSON-serializable Mapping; "
                    "result is diagnostic metadata only"
                ),
                "fidelity_role": "diagnostic_metadata_only",
            }
        )

    return modules, descriptors


def _source_ir_summary(module: types.ModuleType, data: bytes, relative: str) -> dict[str, Any]:
    try:
        container = module.parse_container(data, relative)
        items = module.decode(container)
    except Exception as exc:
        noncontainer = type(exc).__name__ == "NonContainer"
        return {
            "provider": "source_ir",
            "status": "not_container" if noncontainer else "parser_rejected",
            "semantic_status": "unresolved",
            "error": _short_error(exc),
        }
    maps = container.get("maps", []) if isinstance(container, Mapping) else []
    table_counts = [len(table) for table in maps if isinstance(table, Mapping)]
    unresolved_slots = 0
    if isinstance(items, list):
        for item in items:
            if isinstance(item, Mapping):
                slots = item.get("unresolved_control_slots", [])
                if isinstance(slots, list):
                    unresolved_slots += len(slots)
    return {
        "provider": "source_ir",
        "status": "parsed_static_summary",
        "semantic_status": "unresolved",
        "magic": container.get("magic") if isinstance(container.get("magic"), str) else None,
        "container_bytes": container.get("bytes") if isinstance(container.get("bytes"), int) else None,
        "header_bytes": container.get("header") if isinstance(container.get("header"), int) else None,
        "code_bytes": container.get("ss") if isinstance(container.get("ss"), int) else None,
        "data_bytes": container.get("se") if isinstance(container.get("se"), int) else None,
        "relocation_table_counts": table_counts,
        "instruction_count": len(items) if isinstance(items, list) else None,
        "unresolved_control_slots": unresolved_slots,
        "note": "optional supplied-parser summary; not a semantic-fidelity claim",
    }


def _otv_summary(module: types.ModuleType, data: bytes, relative: str) -> dict[str, Any]:
    try:
        result = module.build_blocks(data)
        if not isinstance(result, Mapping):
            raise TypeError("build_blocks returned a non-mapping")
        records = result.get("records", [])
        nodes = result.get("nodes", [])
        diagnostics = result.get("diagnostics", [])
        if not isinstance(records, list) or not isinstance(nodes, list) or not isinstance(diagnostics, list):
            raise TypeError("build_blocks summary collections have unexpected types")
        codes = Counter(
            str(item.get("code", "unknown"))
            for item in diagnostics
            if isinstance(item, Mapping)
        )
    except Exception as exc:
        return {
            "provider": "otv_lossless",
            "status": "parser_error",
            "semantic_status": "unresolved",
            "error": _short_error(exc),
            "selection_basis": "extension_hint_.otv_only",
        }
    return {
        "provider": "otv_lossless",
        "status": "lossless_structure_scanned",
        "semantic_status": "unresolved",
        "record_count": len(records),
        "node_count": len(nodes),
        "diagnostic_count": len(diagnostics),
        "diagnostic_codes": dict(sorted(codes.items())),
        "selection_basis": "extension_hint_.otv_only",
        "note": "optional line/block summary only; no source text is embedded",
    }


def _psv_summary(module: types.ModuleType, data: bytes, relative: str) -> dict[str, Any]:
    function = getattr(module, PSV_ENTRYPOINT)
    try:
        result = function(data, relative_path=relative)
    except Exception as exc:
        return {
            "provider": "psv_lossless",
            "status": "adapter_error",
            "semantic_status": "unresolved",
            "error": _short_error(exc),
            "adapter_contract": f"{PSV_ENTRYPOINT}(data, *, relative_path)",
        }
    if not isinstance(result, Mapping):
        return {
            "provider": "psv_lossless",
            "status": "adapter_result_rejected",
            "semantic_status": "unresolved",
            "error": "adapter result is not a Mapping",
            "adapter_contract": f"{PSV_ENTRYPOINT}(data, *, relative_path)",
        }
    result_dict = dict(result)
    try:
        encoded = json.dumps(
            result_dict,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
        ).encode("utf-8")
    except Exception as exc:
        return {
            "provider": "psv_lossless",
            "status": "adapter_result_not_json",
            "semantic_status": "unresolved",
            "error": _short_error(exc),
            "adapter_contract": f"{PSV_ENTRYPOINT}(data, *, relative_path)",
        }
    if len(encoded) > 65536:
        return {
            "provider": "psv_lossless",
            "status": "adapter_result_too_large",
            "semantic_status": "unresolved",
            "result_bytes": len(encoded),
            "adapter_contract": f"{PSV_ENTRYPOINT}(data, *, relative_path)",
        }
    return {
        "provider": "psv_lossless",
        "status": "adapter_summary",
        "semantic_status": "unresolved_by_bundle_tool",
        "result": result_dict,
        "adapter_contract": f"{PSV_ENTRYPOINT}(data, *, relative_path)",
    }


def _collect_analysis(
    blob_path: Path,
    relative: str,
    providers: Mapping[str, types.ModuleType],
    metadata_limit: int,
) -> list[dict[str, Any]]:
    suffix, _hint = _format_hint(relative)
    candidates: list[str] = []
    if "source_ir" in providers:
        candidates.append("source_ir")
    if "otv_lossless" in providers and suffix == ".otv":
        candidates.append("otv_lossless")
    if "psv_lossless" in providers:
        candidates.append("psv_lossless")
    if not candidates:
        return []

    if metadata_limit <= 0:
        return [
            {
                "provider": name,
                "status": "skipped_metadata_disabled",
                "semantic_status": "unresolved",
            }
            for name in candidates
        ]

    data, reason = _read_limited(blob_path, metadata_limit)
    if data is None:
        status = "skipped_metadata_size_limit" if reason == "limit" else "skipped_metadata_disabled"
        return [
            {
                "provider": name,
                "status": status,
                "semantic_status": "unresolved",
                "limit_bytes": metadata_limit,
            }
            for name in candidates
        ]

    results: list[dict[str, Any]] = []
    for name in candidates:
        if name == "source_ir":
            results.append(_source_ir_summary(providers[name], data, relative))
        elif name == "otv_lossless":
            results.append(_otv_summary(providers[name], data, relative))
        else:
            results.append(_psv_summary(providers[name], data, relative))
    return results


def _copy_to_staging(
    source: Path,
    destination: Path,
    initial_stat: os.stat_result,
    chunk_size: int,
) -> tuple[str, int]:
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(source, flags)
    except OSError as exc:
        raise BundleError(f"cannot open source file read-only {source}: {exc}") from exc
    try:
        before = os.fstat(fd)
        if before.st_size != initial_stat.st_size or before.st_mtime_ns != initial_stat.st_mtime_ns:
            raise BundleError(f"source file changed before capture: {source}")
        digest = hashlib.sha256()
        total = 0
        try:
            with os.fdopen(fd, "rb", closefd=False) as reader, open(destination, "xb") as writer:
                while True:
                    chunk = reader.read(chunk_size)
                    if not chunk:
                        break
                    digest.update(chunk)
                    writer.write(chunk)
                    total += len(chunk)
                writer.flush()
                os.fsync(writer.fileno())
        except OSError as exc:
            raise BundleError(f"cannot stream source file {source}: {exc}") from exc
        after = os.fstat(fd)
        if total != before.st_size:
            raise BundleError(f"short read from source file: {source}")
        if after.st_size != before.st_size or after.st_mtime_ns != before.st_mtime_ns:
            raise BundleError(f"source file changed during capture: {source}")
        return digest.hexdigest(), total
    finally:
        os.close(fd)


def _finalize_blob(
    bundle: Path,
    temporary: Path,
    sha256: str,
    size: int,
    blobs: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    relative = _blob_rel(sha256)
    final = _join_rel(bundle, relative)
    if _lexists(final):
        st = _require_regular(final)
        if st.st_size != size:
            raise BundleIntegrityError(f"existing blob size mismatch: {final}")
        if _hash_file(final) != sha256:
            raise BundleIntegrityError(f"existing blob hash mismatch: {final}")
        temporary.unlink()
    else:
        final.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.rename(temporary, final)
        except OSError as exc:
            raise BundleError(f"cannot finalize content blob {final}: {exc}") from exc
        st = _require_regular(final)
        if st.st_size != size:
            raise BundleIntegrityError(f"finalized blob size mismatch: {final}")

    blob = blobs.get(sha256)
    if blob is None:
        blob = {"sha256": sha256, "size": size, "path": relative, "references": []}
        blobs[sha256] = blob
    elif blob["size"] != size:
        raise BundleIntegrityError(f"same SHA-256 with different sizes: {sha256}")
    return blob


def _assert_input_tree_stable(
    source: Path,
    initial_directories: list[str],
    initial_files: list[dict[str, Any]],
) -> None:
    end_directories, end_files = _scan_tree(source)
    if end_directories != initial_directories:
        raise BundleError("source directory set changed during capture")
    initial = {item["path"]: item["stat"] for item in initial_files}
    ending = {item["path"]: item["stat"] for item in end_files}
    if set(initial) != set(ending):
        raise BundleError("source file set changed during capture")
    for path in sorted(initial, key=_utf8_key):
        left, right = initial[path], ending[path]
        if (left.st_size, left.st_mtime_ns) != (right.st_size, right.st_mtime_ns):
            raise BundleError(f"source file changed during capture: {path!r}")


def _unresolved_source_version() -> dict[str, Any]:
    return {
        "status": "unresolved",
        "value": None,
        "basis": "no version inference; extension and optional parser summaries are not format proofs",
    }


def capture_bundle(
    input_dir: Path | str,
    out_dir: Path | str,
    *,
    workspace_root: Path | str | None = None,
    source_ir_module: Path | str | None = None,
    otv_lossless_module: Path | str | None = None,
    psv_lossless_module: Path | str | None = None,
    metadata_limit_bytes: int = DEFAULT_METADATA_LIMIT,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> dict[str, Any]:
    """Capture every regular file below input_dir into a fresh bundle."""
    workspace = workspace_root_from(workspace_root)
    if type(metadata_limit_bytes) is not int or not (0 <= metadata_limit_bytes <= MAX_METADATA_LIMIT):
        raise BundleError(f"metadata_limit_bytes must be 0..{MAX_METADATA_LIMIT}")
    if type(chunk_size) is not int or not (1 <= chunk_size <= 64 * 1024 * 1024):
        raise BundleError("chunk_size must be an integer in 1..64 MiB")

    source = Path(input_dir).resolve()
    if not source.is_dir():
        raise BundleError(f"input directory is not a directory: {source}")
    output = _precheck_fresh_output(Path(out_dir), workspace, [source])

    providers, provider_descriptors = _prepare_providers(
        source_ir_module, otv_lossless_module, psv_lossless_module
    )
    initial_directories, initial_files = _scan_tree(source)

    bundle = _create_fresh_dir(output, workspace)
    _join_rel(bundle, BLOB_ROOT).mkdir(parents=True, exist_ok=True)
    staging = bundle / ".staging"
    staging.mkdir()

    blobs: dict[str, dict[str, Any]] = {}
    entries: list[dict[str, Any]] = []
    for index, item in enumerate(initial_files):
        entry_id = f"{index:06d}"
        relative = item["path"]
        temporary = staging / f"{entry_id}.part"
        digest, size = _copy_to_staging(item["abs"], temporary, item["stat"], chunk_size)
        blob = _finalize_blob(bundle, temporary, digest, size, blobs)
        blob["references"].append(entry_id)
        suffix, hint = _format_hint(relative)
        analysis = _collect_analysis(
            _join_rel(bundle, blob["path"]), relative, providers, metadata_limit_bytes
        )
        entries.append(
            {
                "id": entry_id,
                "type": "file",
                "path": relative,
                "size": size,
                "sha256": digest,
                "blob": blob["path"],
                "extension": suffix,
                "format_hint": hint,
                "source_version": _unresolved_source_version(),
                "analysis": analysis,
            }
        )

    _assert_input_tree_stable(source, initial_directories, initial_files)

    blob_list = [blobs[key] for key in sorted(blobs, key=_utf8_key)]
    for blob in blob_list:
        blob["references"].sort(key=_utf8_key)

    histogram = Counter(entry["format_hint"] for entry in entries)
    counts = {
        "file_count": len(entries),
        "directory_count": len(initial_directories),
        "total_file_bytes": sum(entry["size"] for entry in entries),
        "unique_blob_count": len(blob_list),
        "unique_blob_bytes": sum(blob["size"] for blob in blob_list),
        "deduplicated_file_references": len(entries) - len(blob_list),
        "format_hint_histogram": {key: histogram[key] for key in sorted(histogram)},
    }

    manifest = {
        "schema": SCHEMA,
        "bundle_version": BUNDLE_VERSION,
        "tool_version": TOOL_VERSION,
        "bundle_contract": {
            "raw_source_bytes": "preserved_verbatim_for_every_regular_file",
            "roundtrip_scope": "file_contents_relative_paths_and_empty_directories",
            "semantic_fidelity_claimed": False,
            "format_compatibility_assumed": False,
            "unknown_or_trailing_bytes": "preserved_without_interpretation",
            "bom_and_non_utf8_bytes": "preserved_without_decoding_or_normalization",
            "filesystem_metadata_preserved": False,
            "special_entries": "rejected_explicitly_not_followed",
            "input_access": "read_only_os_open_O_RDONLY",
            "restore_destination": "fresh_directory_inside_workspace_only",
        },
        "format_scope": {
            "accepted_format_hints": ["OT", "OTA", "OTV", "OTR"],
            "format_hint_basis": "filename_suffix_only_not_format_proof",
            "all_regular_files_included": True,
            "empty_directories_recorded": True,
            "unknown_extensions": "included_verbatim",
            "cross_format_identity_assumed": False,
        },
        "bundle_layout": {
            "manifest": MANIFEST_NAME,
            "manifest_sidecar": SIDECAR_NAME,
            "blob_root": BLOB_ROOT,
            "blob_path_rule": f"{BLOB_ROOT}/<sha256-prefix-2>/<sha256>",
        },
        "capture_observation": {
            "input_access": "read-only",
            "input_tree_stable_during_capture": True,
            "mutation_checks": [
                "per-file size and mtime_ns before/after streaming",
                "end-of-capture directory and regular-file inventory equality",
            ],
            "note": "read-only access is enforced by this tool; filesystem ACL state is not claimed",
        },
        "analysis": {
            "state": "optional_metadata_collected" if provider_descriptors else "not_requested",
            "providers": provider_descriptors,
            "provider_count": len(provider_descriptors),
            "metadata_limit_bytes": metadata_limit_bytes,
            "semantic_status": "unresolved",
            "fidelity_role": "diagnostic_only_never_used_by_capture_or_restore",
        },
        "directories": initial_directories,
        "entries": entries,
        "blobs": blob_list,
        "counts": counts,
        "inventory_sha256": inventory_sha256(initial_directories, entries),
        "limitations": [
            "Raw-byte roundtrip does not establish format, container, opcode, route, frame, audio, or gameplay fidelity.",
            "File timestamps, modes, ACLs, alternate data streams, and ownership are not preserved.",
            "Symlinks, junctions, reparse points, devices, FIFOs, and other special entries are rejected rather than skipped.",
            "Portable restore paths are restricted; casefold/NFC collisions fail capture instead of silently overwriting.",
            "Optional parser summaries are diagnostics only; parser rejection never affects preservation of source bytes.",
            "The MANIFEST.sha256 sidecar is an accidental-corruption check, not a signature; use --expect-manifest-sha256 as a trust anchor.",
            "Concurrent input mutation is detected by size/mtime plus an end inventory, but capture is not a filesystem transaction.",
        ],
    }

    leftovers = [item.name for item in staging.iterdir()]
    if leftovers:
        raise BundleError(f"internal staging cleanup check failed: {leftovers[:5]}")
    staging.rmdir()

    _validate_manifest(manifest)
    raw_manifest = _json_bytes(manifest)
    manifest_sha = sha256_bytes(raw_manifest)
    _exclusive_write(bundle / MANIFEST_NAME, raw_manifest)
    sidecar = f"{manifest_sha}  {MANIFEST_NAME}\n".encode("ascii")
    _exclusive_write(bundle / SIDECAR_NAME, sidecar)

    return {
        "status": "captured",
        "bundle": str(bundle),
        "manifest_sha256": manifest_sha,
        "counts": counts,
    }


def _validate_manifest(manifest: Any) -> None:
    if not isinstance(manifest, dict):
        raise BundleIntegrityError("manifest root must be an object")
    if manifest.get("schema") != SCHEMA:
        raise BundleIntegrityError("unsupported manifest schema")
    if type(manifest.get("bundle_version")) is not int or manifest["bundle_version"] != BUNDLE_VERSION:
        raise BundleIntegrityError("unsupported bundle version")
    if not isinstance(manifest.get("tool_version"), str):
        raise BundleIntegrityError("manifest tool_version must be a string")

    contract = manifest.get("bundle_contract")
    if not isinstance(contract, dict):
        raise BundleIntegrityError("manifest bundle_contract must be an object")
    if contract.get("semantic_fidelity_claimed") is not False:
        raise BundleIntegrityError("manifest must not claim semantic fidelity")
    if contract.get("format_compatibility_assumed") is not False:
        raise BundleIntegrityError("manifest must not assume cross-format compatibility")

    scope = manifest.get("format_scope")
    if not isinstance(scope, dict) or scope.get("all_regular_files_included") is not True:
        raise BundleIntegrityError("manifest must declare all regular files included")

    layout = manifest.get("bundle_layout")
    if not isinstance(layout, dict):
        raise BundleIntegrityError("manifest bundle_layout must be an object")
    if layout.get("manifest") != MANIFEST_NAME or layout.get("manifest_sidecar") != SIDECAR_NAME:
        raise BundleIntegrityError("unexpected manifest/sidecar layout names")
    if layout.get("blob_root") != BLOB_ROOT:
        raise BundleIntegrityError("unexpected blob root")

    directories = manifest.get("directories")
    entries = manifest.get("entries")
    blobs = manifest.get("blobs")
    if not isinstance(directories, list) or not isinstance(entries, list) or not isinstance(blobs, list):
        raise BundleIntegrityError("manifest directories/entries/blobs must be arrays")

    for directory in directories:
        if not isinstance(directory, str):
            raise BundleIntegrityError("directory path is not a string")
        validate_relative_path(directory)
    if directories != sorted(directories, key=_utf8_key):
        raise BundleIntegrityError("directory paths are not deterministically sorted")

    paths: list[str] = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise BundleIntegrityError("entry is not an object")
        path = entry.get("path")
        if not isinstance(path, str):
            raise BundleIntegrityError("entry path is not a string")
        validate_relative_path(path)
        paths.append(path)
        if entry.get("id") != f"{index:06d}":
            raise BundleIntegrityError("entry IDs are not deterministic sequential IDs")
        if entry.get("type") != "file":
            raise BundleIntegrityError("only regular file entries are supported")
        size = entry.get("size")
        if type(size) is not int or size < 0:
            raise BundleIntegrityError("entry size must be a non-negative integer")
        digest = entry.get("sha256")
        if not isinstance(digest, str) or HEX64.fullmatch(digest) is None:
            raise BundleIntegrityError("entry sha256 is invalid")
        if entry.get("blob") != _blob_rel(digest):
            raise BundleIntegrityError("entry blob path is not content-addressed by its sha256")
        suffix, hint = _format_hint(path)
        if entry.get("extension") != suffix:
            raise BundleIntegrityError("entry extension hint is inconsistent")
        if entry.get("format_hint") != hint or hint not in FORMAT_HINT_VALUES:
            raise BundleIntegrityError("entry format hint is inconsistent")
        if not isinstance(entry.get("analysis"), list):
            raise BundleIntegrityError("entry analysis must be an array")
        source_version = entry.get("source_version")
        if (
            not isinstance(source_version, dict)
            or source_version.get("status") != "unresolved"
            or source_version.get("value") is not None
        ):
            raise BundleIntegrityError("source_version must remain explicitly unresolved")
    if paths != sorted(paths, key=_utf8_key):
        raise BundleIntegrityError("entry paths are not deterministically sorted")

    validate_entry_paths(entries, directories)
    directory_set = set(directories)
    for relative in list(directories) + paths:
        for parent in _parents_of(relative):
            if parent not in directory_set:
                raise BundleIntegrityError(
                    f"parent directory is not recorded for manifest path: {relative!r} -> {parent!r}"
                )

    blob_by_sha: dict[str, dict[str, Any]] = {}
    for blob in blobs:
        if not isinstance(blob, dict):
            raise BundleIntegrityError("blob entry is not an object")
        digest = blob.get("sha256")
        if not isinstance(digest, str) or HEX64.fullmatch(digest) is None:
            raise BundleIntegrityError("blob sha256 is invalid")
        if digest in blob_by_sha:
            raise BundleIntegrityError(f"duplicate blob object for {digest}")
        size = blob.get("size")
        if type(size) is not int or size < 0:
            raise BundleIntegrityError("blob size must be a non-negative integer")
        if blob.get("path") != _blob_rel(digest):
            raise BundleIntegrityError("blob path is not the canonical content-addressed path")
        references = blob.get("references")
        if not isinstance(references, list) or not all(isinstance(item, str) for item in references):
            raise BundleIntegrityError("blob references must be a string array")
        if references != sorted(set(references)):
            raise BundleIntegrityError("blob references must be sorted and unique")
        blob_by_sha[digest] = blob
    if [blob["sha256"] for blob in blobs] != sorted(blob_by_sha, key=_utf8_key):
        raise BundleIntegrityError("blobs are not deterministically sorted")

    expected_references: dict[str, list[str]] = {}
    entry_by_id: dict[str, dict[str, Any]] = {}
    for entry in entries:
        if entry["id"] in entry_by_id:
            raise BundleIntegrityError("duplicate entry ID")
        entry_by_id[entry["id"]] = entry
        blob = blob_by_sha.get(entry["sha256"])
        if blob is None:
            raise BundleIntegrityError("entry references a missing blob")
        if blob["size"] != entry["size"]:
            raise BundleIntegrityError("entry and blob sizes disagree")
        expected_references.setdefault(entry["sha256"], []).append(entry["id"])
    if set(expected_references) != set(blob_by_sha):
        raise BundleIntegrityError("unreferenced or missing content blobs")
    for digest, blob in blob_by_sha.items():
        expected = sorted(expected_references[digest])
        if blob["references"] != expected:
            raise BundleIntegrityError("blob reference list does not match file entries")

    counts = manifest.get("counts")
    if not isinstance(counts, dict):
        raise BundleIntegrityError("manifest counts must be an object")
    histogram = Counter(entry["format_hint"] for entry in entries)
    expected_counts = {
        "file_count": len(entries),
        "directory_count": len(directories),
        "total_file_bytes": sum(entry["size"] for entry in entries),
        "unique_blob_count": len(blobs),
        "unique_blob_bytes": sum(blob["size"] for blob in blobs),
        "deduplicated_file_references": len(entries) - len(blobs),
        "format_hint_histogram": {key: histogram[key] for key in sorted(histogram)},
    }
    for key, value in expected_counts.items():
        if counts.get(key) != value:
            raise BundleIntegrityError(f"manifest count mismatch for {key}")

    if manifest.get("inventory_sha256") != inventory_sha256(directories, entries):
        raise BundleIntegrityError("manifest inventory digest mismatch")
    if not isinstance(manifest.get("limitations"), list):
        raise BundleIntegrityError("manifest limitations must be an array")


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise BundleIntegrityError(f"duplicate JSON object key: {key!r}")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> Any:
    raise BundleIntegrityError(f"non-finite JSON number is not accepted: {value}")


def _load_manifest(
    bundle: Path,
    expected_manifest_sha256: str | None,
) -> tuple[dict[str, Any], str]:
    manifest_path = bundle / MANIFEST_NAME
    sidecar_path = bundle / SIDECAR_NAME
    _require_regular(manifest_path)
    _require_regular(sidecar_path)
    try:
        raw = manifest_path.read_bytes()
        side_raw = sidecar_path.read_bytes()
    except OSError as exc:
        raise BundleIntegrityError(f"cannot read manifest material: {exc}") from exc
    if len(raw) > MAX_MANIFEST_BYTES:
        raise BundleIntegrityError("manifest exceeds size cap")
    manifest_sha = sha256_bytes(raw)
    try:
        side_text = side_raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise BundleIntegrityError("manifest sidecar is not ASCII") from exc
    match = SIDECAR_LINE.fullmatch(side_text)
    if match is None or match.group(1) != manifest_sha:
        raise BundleIntegrityError("manifest sidecar does not match manifest.json")
    if expected_manifest_sha256 is not None:
        expected = expected_manifest_sha256.strip().lower()
        if HEX64.fullmatch(expected) is None:
            raise BundleIntegrityError("expected manifest sha256 is not 64 lowercase hex characters")
        if expected != manifest_sha:
            raise BundleIntegrityError("manifest sha256 does not match the supplied trust anchor")
    if raw.startswith(b"\xef\xbb\xbf"):
        raise BundleIntegrityError("manifest must not contain a BOM")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BundleIntegrityError("manifest is not strict UTF-8") from exc
    try:
        manifest = json.loads(
            text,
            object_pairs_hook=_no_duplicate_keys,
            parse_constant=_reject_json_constant,
        )
    except BundleIntegrityError:
        raise
    except Exception as exc:
        raise BundleIntegrityError(f"manifest JSON is invalid: {_short_error(exc)}") from exc
    _validate_manifest(manifest)
    return manifest, manifest_sha


def verify_bundle(
    bundle: Path | str,
    *,
    workspace_root: Path | str | None = None,
    expected_manifest_sha256: str | None = None,
) -> dict[str, Any]:
    """Verify structure, counts, sidecar, exact bundle inventory, and blob hashes."""
    workspace = workspace_root_from(workspace_root)
    bundle_path = Path(bundle).resolve()
    if not bundle_path.is_dir():
        raise BundleIntegrityError(f"bundle is not a directory: {bundle_path}")
    _ensure_within(bundle_path, workspace, "bundle")

    manifest, manifest_sha = _load_manifest(bundle_path, expected_manifest_sha256)
    actual_directories, actual_file_items = _scan_tree(bundle_path)
    actual_files = {item["path"] for item in actual_file_items}

    expected_files = {MANIFEST_NAME, SIDECAR_NAME}
    expected_directories = {"blobs", BLOB_ROOT}
    for blob in manifest["blobs"]:
        expected_files.add(blob["path"])
        expected_directories.update(_parents_of(blob["path"]))

    if actual_files != expected_files:
        missing = sorted(expected_files - actual_files)
        extra = sorted(actual_files - expected_files)
        raise BundleIntegrityError(
            f"bundle file inventory mismatch; missing={missing[:8]!r}, extra={extra[:8]!r}"
        )
    if set(actual_directories) != expected_directories:
        missing_dirs = sorted(expected_directories - set(actual_directories))
        extra_dirs = sorted(set(actual_directories) - expected_directories)
        raise BundleIntegrityError(
            f"bundle directory inventory mismatch; missing={missing_dirs[:8]!r}, extra={extra_dirs[:8]!r}"
        )

    for blob in manifest["blobs"]:
        path = _join_rel(bundle_path, blob["path"])
        st = _require_regular(path)
        if st.st_size != blob["size"]:
            raise BundleIntegrityError(f"blob size mismatch: {blob['path']}")
        if _hash_file(path) != blob["sha256"]:
            raise BundleIntegrityError(f"blob SHA-256 mismatch: {blob['path']}")

    return {
        "manifest": manifest,
        "manifest_sha256": manifest_sha,
        "counts": manifest["counts"],
        "bundle": str(bundle_path),
    }


def restore_bundle(
    bundle: Path | str,
    out_dir: Path | str,
    *,
    workspace_root: Path | str | None = None,
    expected_manifest_sha256: str | None = None,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> dict[str, Any]:
    """Restore into a brand-new workspace directory; never overwrite anything."""
    workspace = workspace_root_from(workspace_root)
    if type(chunk_size) is not int or not (1 <= chunk_size <= 64 * 1024 * 1024):
        raise BundleError("chunk_size must be an integer in 1..64 MiB")
    bundle_path = Path(bundle).resolve()
    output = _precheck_fresh_output(Path(out_dir), workspace, [bundle_path])
    verified = verify_bundle(
        bundle_path,
        workspace_root=workspace,
        expected_manifest_sha256=expected_manifest_sha256,
    )
    manifest = verified["manifest"]
    destination = _create_fresh_dir(output, workspace)

    try:
        for relative in manifest["directories"]:
            _join_rel(destination, relative).mkdir(exist_ok=False)

        for entry in manifest["entries"]:
            source = _join_rel(bundle_path, entry["blob"])
            target = _join_rel(destination, entry["path"])
            source_stat = _require_regular(source)
            if source_stat.st_size != entry["size"]:
                raise BundleIntegrityError(f"source blob size changed before restore: {entry['blob']}")
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
            try:
                with open(source, "rb") as reader:
                    fd = os.open(target, flags, 0o666)
                    with os.fdopen(fd, "wb") as writer:
                        digest = hashlib.sha256()
                        total = 0
                        while True:
                            chunk = reader.read(chunk_size)
                            if not chunk:
                                break
                            digest.update(chunk)
                            writer.write(chunk)
                            total += len(chunk)
                        writer.flush()
                        os.fsync(writer.fileno())
            except OSError as exc:
                raise BundleError(f"restore write failed for {entry['path']!r}: {exc}") from exc
            if total != entry["size"] or digest.hexdigest() != entry["sha256"]:
                raise BundleIntegrityError(f"restored byte mismatch for {entry['path']!r}")

        restored_directories, restored_files = _scan_tree(destination)
        if restored_directories != manifest["directories"]:
            raise BundleIntegrityError("restored directory inventory does not match manifest")
        if [item["path"] for item in restored_files] != [entry["path"] for entry in manifest["entries"]]:
            raise BundleIntegrityError("restored file inventory does not match manifest")
        for entry in manifest["entries"]:
            path = _join_rel(destination, entry["path"])
            if path.stat().st_size != entry["size"] or _hash_file(path) != entry["sha256"]:
                raise BundleIntegrityError(f"post-restore readback mismatch for {entry['path']!r}")
    except BundleIntegrityError:
        raise
    except BundleError:
        raise
    except OSError as exc:
        raise BundleError(
            f"restore aborted; fresh partial output is retained at {destination}: {_short_error(exc)}"
        ) from exc

    return {
        "status": "restored",
        "bundle": str(bundle_path),
        "out": str(destination),
        "manifest_sha256": verified["manifest_sha256"],
        "counts": manifest["counts"],
    }


def _snapshot_for_selftest(root: Path) -> tuple[set[str], dict[str, bytes]]:
    directories: set[str] = set()
    files: dict[str, bytes] = {}
    for directory, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames.sort()
        filenames.sort()
        relative_dir = Path(directory).relative_to(root).as_posix()
        if relative_dir != ".":
            directories.add(relative_dir)
        for name in filenames:
            path = Path(directory) / name
            if path.is_symlink():
                raise AssertionError(f"self-test encountered an unexpected symlink: {path}")
            relative = path.relative_to(root).as_posix()
            files[relative] = path.read_bytes()
    return directories, files


def _selftest_require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def run_self_test(*, workspace_root: Path | str | None = None) -> dict[str, Any]:
    """End-to-end synthetic self-test; no supplied game data is used."""
    workspace = workspace_root_from(workspace_root)
    with tempfile.TemporaryDirectory(prefix=".source-lossless-selftest-", dir=str(workspace)) as temporary:
        root = Path(temporary)
        source = root / "input"
        source.mkdir()

        duplicate = b"PSV\x00" + bytes(range(256)) + b"|unreferenced-tail|"
        cases = {
            "SOB-unknown.ot": b"SOB0" + b"\x00\x01\x02\x03" + b"unknown-structure" + b"\xff",
            "PSV/play.psv": duplicate,
            "PSV/copy.psv": duplicate,
            "BOM/utf8-bom.otv": b"\xef\xbb\xbf[Scene]\r\n" + "セリフ".encode("utf-8") + b"\x00tail",
            "nonutf/no-utf8.otr": b"\x80\x81\xff\xfe" + bytes(range(128, 160)),
            "unknown/no-extension": b"opaque-no-suffix\x00",
            "tails/unreferenced.ota": b"OTV-HEADER" + b"...referenced..." + b"\x00\xffTAIL",
            "empty.file": b"",
        }
        for relative, data in cases.items():
            target = _join_rel(source, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        (source / "only-empty" / "child").mkdir(parents=True)
        (source / "second-empty").mkdir()

        before_directories, before_files = _snapshot_for_selftest(source)
        expected_directories = set(before_directories)
        expected_files = dict(before_files)

        bundle = root / "bundle"
        capture = capture_bundle(source, bundle, workspace_root=workspace)
        after_directories, after_files = _snapshot_for_selftest(source)
        _selftest_require(
            (before_directories, before_files) == (after_directories, after_files),
            "capture modified the synthetic read-only source tree",
        )

        verified = verify_bundle(bundle, workspace_root=workspace)
        manifest = verified["manifest"]
        expected_unique = len({sha256_bytes(data) for data in expected_files.values()})
        _selftest_require(
            capture["counts"]["file_count"] == len(expected_files),
            "capture did not include every synthetic regular file",
        )
        _selftest_require(
            manifest["counts"]["directory_count"] == len(expected_directories),
            "capture did not record every synthetic directory",
        )
        _selftest_require(
            manifest["counts"]["unique_blob_count"] == expected_unique,
            "content-addressed deduplication count is wrong",
        )
        _selftest_require(
            {entry["path"] for entry in manifest["entries"]} == set(expected_files),
            "manifest path set differs from synthetic input path set",
        )
        for entry in manifest["entries"]:
            expected = expected_files[entry["path"]]
            _selftest_require(entry["size"] == len(expected), "entry size mismatch")
            _selftest_require(entry["sha256"] == sha256_bytes(expected), "entry hash mismatch")
            _selftest_require(entry["source_version"]["status"] == "unresolved", "version was inferred")
        by_path = {entry["path"]: entry for entry in manifest["entries"]}
        _selftest_require(by_path["SOB-unknown.ot"]["format_hint"] == "OT", "OT hint missing")
        _selftest_require(by_path["BOM/utf8-bom.otv"]["format_hint"] == "OTV", "OTV hint missing")
        _selftest_require(by_path["nonutf/no-utf8.otr"]["format_hint"] == "OTR", "OTR hint missing")
        _selftest_require(by_path["tails/unreferenced.ota"]["format_hint"] == "OTA", "OTA hint missing")
        _selftest_require(by_path["PSV/play.psv"]["format_hint"] == "UNKNOWN", "unknown suffix was not preserved")

        restored = root / "restored"
        restore_bundle(bundle, restored, workspace_root=workspace)
        restored_directories, restored_files = _snapshot_for_selftest(restored)
        _selftest_require(restored_directories == expected_directories, "empty directory roundtrip mismatch")
        _selftest_require(restored_files == expected_files, "byte/path roundtrip mismatch")
        _selftest_require(restored_files["BOM/utf8-bom.otv"].startswith(b"\xef\xbb\xbf"), "BOM was not preserved")
        _selftest_require(restored_files["nonutf/no-utf8.otr"] == cases["nonutf/no-utf8.otr"], "non-UTF bytes changed")
        _selftest_require(restored_files["SOB-unknown.ot"] == cases["SOB-unknown.ot"], "unknown SOB bytes changed")
        _selftest_require(
            restored_files["tails/unreferenced.ota"] == cases["tails/unreferenced.ota"],
            "unreferenced tail bytes changed",
        )

        bad_paths = [
            "", ".", "..", "../escape", "/absolute", "C:/drive", "a\\b",
            "a//b", "a/./b", "a/../b", "CON", "LPT1.txt", "trailing.", "trailing ", "a:b",
        ]
        for bad in bad_paths:
            try:
                validate_relative_path(bad)
            except UnsafePathError:
                pass
            else:
                raise AssertionError(f"unsafe path was accepted: {bad!r}")
        for entries, dirs in (
            ([{"path": "One"}, {"path": "one"}], []),
            ([{"path": "dir"}], ["Dir"]),
            ([{"path": "a"}, {"path": "a/b"}], []),
        ):
            try:
                validate_entry_paths(entries, dirs)
            except UnsafePathError:
                pass
            else:
                raise AssertionError("path collision was accepted")

        existing = root / "existing"
        existing.mkdir()
        sentinel = existing / "sentinel.bin"
        sentinel.write_bytes(b"do-not-overwrite")
        try:
            restore_bundle(bundle, existing, workspace_root=workspace)
        except BundleError:
            pass
        else:
            raise AssertionError("restore accepted an existing output directory")
        _selftest_require(sentinel.read_bytes() == b"do-not-overwrite", "existing sentinel was changed")

        unexpected = bundle / "unexpected.bin"
        unexpected.write_bytes(b"unexpected")
        try:
            verify_bundle(bundle, workspace_root=workspace)
        except BundleIntegrityError:
            pass
        else:
            raise AssertionError("bundle verification ignored an extra file")
        finally:
            unexpected.unlink()

        return {
            "status": "ok",
            "synthetic_file_count": len(expected_files),
            "synthetic_directory_count": len(expected_directories),
            "unique_blob_count": expected_unique,
        }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {TOOL_VERSION}")
    parser.add_argument("--workspace-root", type=Path, default=None)
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="run synthetic byte-preservation self-test under the workspace",
    )
    subparsers = parser.add_subparsers(dest="command")

    def workspace_override(subparser: argparse.ArgumentParser) -> None:
        subparser.add_argument("--workspace-root", type=Path, default=argparse.SUPPRESS)

    capture = subparsers.add_parser("capture", help="capture a readonly source directory")
    workspace_override(capture)
    capture.add_argument("--input", dest="input_dir", type=Path, required=True)
    capture.add_argument("--out", dest="out_dir", type=Path, required=True)
    capture.add_argument("--source-ir-module", type=Path, default=None)
    capture.add_argument("--otv-lossless-module", type=Path, default=None)
    capture.add_argument("--psv-lossless-module", type=Path, default=None)
    capture.add_argument("--metadata-limit-bytes", type=int, default=DEFAULT_METADATA_LIMIT)
    capture.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE)

    verify = subparsers.add_parser("verify", help="verify a bundle without writing to it")
    workspace_override(verify)
    verify.add_argument("--bundle", type=Path, required=True)
    verify.add_argument("--expect-manifest-sha256", default=None)

    restore = subparsers.add_parser("restore", help="restore into a fresh workspace directory")
    workspace_override(restore)
    restore.add_argument("--bundle", type=Path, required=True)
    restore.add_argument("--out", dest="out_dir", type=Path, required=True)
    restore.add_argument("--expect-manifest-sha256", default=None)
    restore.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    workspace_value = getattr(args, "workspace_root", None)

    if args.self_test:
        try:
            summary = run_self_test(workspace_root=workspace_value)
        except Exception as exc:
            print(f"SELF-TEST FAILED: {_short_error(exc)}", file=sys.stderr)
            return 1
        print(
            "SELF-TEST OK "
            f"files={summary['synthetic_file_count']} "
            f"dirs={summary['synthetic_directory_count']} "
            f"unique_blobs={summary['unique_blob_count']}"
        )
        return 0

    if not args.command:
        parser.error("a command is required (capture, verify, restore) or use --self-test")

    try:
        if args.command == "capture":
            summary = capture_bundle(
                args.input_dir,
                args.out_dir,
                workspace_root=workspace_value,
                source_ir_module=args.source_ir_module,
                otv_lossless_module=args.otv_lossless_module,
                psv_lossless_module=args.psv_lossless_module,
                metadata_limit_bytes=args.metadata_limit_bytes,
                chunk_size=args.chunk_size,
            )
            print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
            return 0
        if args.command == "verify":
            verified = verify_bundle(
                args.bundle,
                workspace_root=workspace_value,
                expected_manifest_sha256=args.expect_manifest_sha256,
            )
            summary = {
                "status": "verified",
                "bundle": verified["bundle"],
                "manifest_sha256": verified["manifest_sha256"],
                "counts": verified["counts"],
            }
            print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
            return 0
        if args.command == "restore":
            summary = restore_bundle(
                args.bundle,
                args.out_dir,
                workspace_root=workspace_value,
                expected_manifest_sha256=args.expect_manifest_sha256,
                chunk_size=args.chunk_size,
            )
            print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
            return 0
    except (BundleError, OSError) as exc:
        print(f"source_lossless_bundle: error: {exc}", file=sys.stderr)
        return 2
    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
