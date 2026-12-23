#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
collect_native_source_dependencies.py

Read-only local collector for R scene native-slot dependencies.

What it does:
  * discovers exporter bundle directories below --bundle-root;
  * reads records.json, standalone_expressions.json and source/*.tob;
  * reads native slot rows from the supplied JSON;
  * takes group-1 relocations from standalone metadata and from compact
    expressions (condition/item) whose compact header is read through the
    official export_r_scene_bundle.expression_span(data, p, limit);
  * resolves each native index to a native slot address;
  * aggregates static reference locations by address;
  * performs a deliberately tiny straight-line constant analysis for the
    0x426420 create-count channel, using only the supplied R VM control /
    memory / step semantics;
  * emits only source IDs, offsets, indices, function addresses, counts,
    constant candidates and unresolved facts.

It does not:
  * use the network;
  * execute the original executable, scripts or VM;
  * emit dialogue, resource payloads, bytecode or disassembly;
  * claim that a static reference is an executed call.

Compact record expressions are not standalone [s] expressions.  Their
record-local envelope is:
  u16 code_size, code bytes, one flag byte, u16 reloc_size,
  five u8 group counts, then rows of u32 slot + u32 index.
The record stores the u16 code_size directly (there is no [s] magic).  The
official exporter helper expression_span() is imported and used as the
header/bounds authority; this collector only consumes the validated five
u8 counts and exact 8-byte rows.  No 4-byte global alignment is applied to
the code span, and a short tail is reported as unknown rather than padded.

Standalone expressions keep the existing metadata/wide-table path.  They are
not re-parsed through the compact reader.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import sys
from typing import Any, Dict, Iterable, List, Optional, Tuple


SCHEMA = "r-native-source-dependencies/1"
EXPORT_BUNDLE_NAME = "export_r_scene_bundle.py"
EXPRESSION_SPAN_CALLABLE = "expression_span"
CREATE_ADDRESS = 0x426420
STOP_ADDRESS = 0x426520
SOURCE2_RUNTIME_INDEX_OBSERVED = 6
SOURCE2_RUNTIME_INDEX_SOURCE = "root trace"
MAX_WALK_DEPTH = 8

# Provided binding claims from the dispatch.  This collector does not verify
# executable behaviour; it only marks these addresses as provided_known_bound.
KNOWN_BOUND: Dict[int, str] = {
    0x411C40: "flags_411c40",
    0x418650: "flags_418650",
    0x414160: "keyboard_414160",
    CREATE_ADDRESS: "create_count_426420",
    STOP_ADDRESS: "stop_426520",
}
STARTUP_SOURCE_HINTS = ("s00_00", "s01_02a")
SOURCE2_HINTS = ("s01_02a", "s01_02")


class CollectorError(Exception):
    pass


# ---------------------------------------------------------------------------
# Basic I/O and numeric helpers
# ---------------------------------------------------------------------------


def _u16_at(data: bytes, off: int) -> int:
    if off < 0 or off + 2 > len(data):
        raise ValueError("u16 outside buffer")
    return data[off] | (data[off + 1] << 8)


def _u32_at(data: bytes, off: int) -> int:
    if off < 0 or off + 4 > len(data):
        raise ValueError("u32 outside buffer")
    return (data[off] | (data[off + 1] << 8) |
            (data[off + 2] << 16) | (data[off + 3] << 24)) & 0xFFFFFFFF


def _u32_bytes(value: int) -> bytes:
    return int(value & 0xFFFFFFFF).to_bytes(4, "little")


def _word_at(data: bytes, off: int) -> Optional[int]:
    if off < 0 or off + 4 > len(data):
        return None
    return _u32_at(data, off)


def _as_int(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        sign = 1
        if s[0] in "+-":
            if s[0] == "-":
                sign = -1
            s = s[1:]
        try:
            if s.lower().startswith("0x"):
                return sign * int(s, 16)
            return sign * int(s, 10)
        except ValueError:
            return None
    return None


def _addr_hex(value: Any) -> Optional[str]:
    v = _as_int(value)
    if v is None:
        return None
    return "0x%08X" % (v & 0xFFFFFFFF)


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _load_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def _read_bytes(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def _write_json(path: str, obj: Any) -> None:
    out = os.path.abspath(path)
    parent = os.path.dirname(out)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    tmp = out + ".tmp.%d" % os.getpid()
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=False)
            f.write("\n")
        os.replace(tmp, out)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _ancestors(path: str, limit: int = 14) -> List[str]:
    out: List[str] = []
    cur = os.path.abspath(path)
    for _ in range(limit):
        out.append(cur)
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return out


def _dedupe_paths(paths: Iterable[str]) -> List[str]:
    out: List[str] = []
    seen = set()
    for path in paths:
        if not path:
            continue
        full = os.path.abspath(path)
        key = os.path.normcase(full)
        if key in seen:
            continue
        seen.add(key)
        out.append(full)
    return out


def _norm_token(value: str) -> str:
    s = str(value).strip().strip('"').strip("'")
    s = os.path.basename(s)
    low = s.lower()
    if low.endswith(".tob"):
        s = s[:-4]
    return s.lower()


def _source_rank(source_id: str) -> int:
    t = (source_id or "").lower()
    if t.startswith("s00_00"):
        return 0
    if t.startswith("s01_02"):
        return 1
    return 10


def _is_startup_source(source_id: str) -> bool:
    t = (source_id or "").lower()
    return any(t.startswith(h.lower()) for h in STARTUP_SOURCE_HINTS)


def _is_source2(source_id: str) -> bool:
    t = (source_id or "").lower()
    return any(t.startswith(h.lower()) for h in SOURCE2_HINTS) or t in ("source2", "src2")


def _role_for_address(address: Optional[int]) -> str:
    if address == CREATE_ADDRESS:
        return "create_count"
    if address == STOP_ADDRESS:
        return "stop"
    if address in KNOWN_BOUND:
        return "known_bound_other"
    return "other"


# ---------------------------------------------------------------------------
# Native slot table
# ---------------------------------------------------------------------------


def load_native_slots(path: str) -> Dict[str, Any]:
    doc = _load_json(path)
    rows: Any = None
    key_used: Optional[str] = None
    if isinstance(doc, dict):
        wanted = "global.RSceneDeclaredNativeSlots"
        if wanted in doc:
            rows = doc[wanted]
            key_used = wanted
        else:
            for key, value in doc.items():
                if "rscenedeclarednativeslots" in str(key).lower() and isinstance(value, list):
                    rows = value
                    key_used = str(key)
                    break
    if rows is None and isinstance(doc, list):
        rows = doc
    if not isinstance(rows, list):
        raise CollectorError("native-slots JSON has no native slot row list")

    by_index: Dict[int, Dict[str, Any]] = {}
    ambiguous: set = set()
    conflicts: List[Dict[str, Any]] = []
    unresolved_rows = 0
    for pos, row in enumerate(rows):
        idx: Optional[int] = None
        addr: Optional[int] = None
        exe_sha: Any = None
        evidence: Any = None
        if isinstance(row, dict):
            idx = _as_int(row.get("index"))
            addr = _as_int(row.get("address"))
            exe_sha = row.get("exe_sha256")
            evidence = row.get("evidence_level")
        elif isinstance(row, (list, tuple)) and len(row) >= 2:
            idx = _as_int(row[0])
            addr = _as_int(row[1])
            if len(row) > 2:
                exe_sha = row[2]
            if len(row) > 3:
                evidence = row[3]
        if idx is None or addr is None:
            unresolved_rows += 1
            continue
        rec = {
            "index": idx,
            "address": addr,
            "address_hex": _addr_hex(addr),
            "exe_sha256": exe_sha,
            "evidence_level": evidence,
        }
        if idx in ambiguous:
            continue
        if idx in by_index:
            if by_index[idx]["address"] != addr:
                ambiguous.add(idx)
                conflicts.append({
                    "index": idx,
                    "first_address": by_index[idx]["address"],
                    "first_address_hex": by_index[idx]["address_hex"],
                    "second_address": addr,
                    "second_address_hex": _addr_hex(addr),
                    "second_row_position": pos,
                })
            continue
        by_index[idx] = rec

    for idx in ambiguous:
        by_index.pop(idx, None)

    return {
        "path": os.path.abspath(path),
        "sha256": _sha256_file(path),
        "key": key_used,
        "declared_count": len(rows),
        "index_count": len(by_index),
        "ambiguous_indices": ambiguous,
        "conflicts": conflicts,
        "unresolved_row_count": unresolved_rows,
        "by_index": by_index,
    }


# ---------------------------------------------------------------------------
# Official expression_span reference loading
# ---------------------------------------------------------------------------


def _candidate_reference_paths(bundle_root: str, explicit: Optional[str],
                               filename: str) -> List[str]:
    paths: List[str] = []

    def add_explicit(path: str) -> None:
        if not path:
            return
        full = os.path.abspath(path)
        paths.append(full)
        if os.path.isdir(full):
            paths.append(os.path.join(full, filename))
        else:
            base = os.path.basename(full)
            if base.lower() != filename.lower():
                # Keep --inline-reference working when callers still pass the
                # old parser path; the official exporter usually sits beside it.
                paths.append(os.path.join(os.path.dirname(full), filename))

    if explicit:
        add_explicit(explicit)
    for env_name in ("RSCENE_EXPORT_BUNDLE", "RSCENE_EXPRESSION_SPAN",
                     "RSCENE_INLINE_REFERENCE"):
        env_file = os.environ.get(env_name)
        if env_file:
            add_explicit(env_file)
    for env_name in ("RSCENE_REFERENCE_DIR", "RSCENE_TOOL_DIR"):
        env_dir = os.environ.get(env_name)
        if env_dir:
            paths.append(os.path.join(env_dir, filename))

    bases: List[str] = []
    for base in (os.path.dirname(os.path.abspath(__file__)),
                 os.path.abspath(bundle_root), os.getcwd()):
        bases.extend(_ancestors(base, 14))
    for ancestor in _dedupe_paths(bases):
        paths.append(os.path.join(ancestor, filename))
        paths.append(os.path.join(ancestor, "工具", filename))
        paths.append(os.path.join(ancestor, "编程组", "工具", filename))
        project_dir = os.path.join(ancestor, "工程")
        if os.path.isdir(project_dir):
            try:
                for entry in os.scandir(project_dir):
                    if entry.is_dir():
                        paths.append(os.path.join(entry.path, "编程组", "工具", filename))
                        paths.append(os.path.join(entry.path, "工具", filename))
            except OSError:
                pass
    return _dedupe_paths(paths)


def load_expression_span_reference(bundle_root: str,
                                   explicit: Optional[str]) -> Dict[str, Any]:
    candidates = _candidate_reference_paths(bundle_root, explicit, EXPORT_BUNDLE_NAME)
    errors: List[str] = []
    for path in candidates:
        if not os.path.isfile(path):
            continue
        try:
            digest = _sha256_file(path)
            module_name = "r_native_expression_span_%s" % digest[:12]
            spec = importlib.util.spec_from_file_location(module_name, path)
            if spec is None or spec.loader is None:
                raise ImportError("spec_from_file_location returned no loader")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            fn = getattr(module, EXPRESSION_SPAN_CALLABLE, None)
            if not callable(fn):
                raise ImportError("module lacks callable expression_span")
            return {
                "loaded": True,
                "status": "loaded",
                "path": os.path.abspath(path),
                "sha256": digest,
                "span": fn,
                "candidate_count": len(candidates),
                "errors": errors[-5:],
            }
        except Exception as exc:
            errors.append("%s: %s: %s" % (os.path.basename(path), type(exc).__name__, exc))

    # Last resort: normal module import, without touching sys.path.
    try:
        module = __import__(os.path.splitext(EXPORT_BUNDLE_NAME)[0])
        fn = getattr(module, EXPRESSION_SPAN_CALLABLE, None)
        if callable(fn):
            return {
                "loaded": True,
                "status": "loaded_by_import",
                "path": getattr(module, "__file__", None),
                "sha256": None,
                "span": fn,
                "candidate_count": len(candidates),
                "errors": errors[-5:],
            }
    except Exception as exc:
        errors.append("import: %s: %s" % (type(exc).__name__, exc))

    return {
        "loaded": False,
        "status": "not_found",
        "path": None,
        "sha256": None,
        "span": None,
        "candidate_count": len(candidates),
        "errors": errors[-5:],
    }


# ---------------------------------------------------------------------------
# Compact expression reader
# ---------------------------------------------------------------------------


def _normalize_relocations(rows: Any) -> Tuple[List[Dict[str, int]], int]:
    out: List[Dict[str, int]] = []
    invalid = 0
    if not isinstance(rows, list):
        return out, 1
    for row in rows:
        if not isinstance(row, dict):
            invalid += 1
            continue
        group = _as_int(row.get("group"))
        slot = _as_int(row.get("slot_offset"))
        index = _as_int(row.get("index"))
        if group is None or slot is None or index is None:
            invalid += 1
            continue
        out.append({"group": group, "slot_offset": slot, "index": index})
    return out, invalid


def parse_compact_expression(data: Optional[bytes], start: Optional[int],
                             metadata_end: Optional[int], span_fn: Any,
                             label: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Read a record-local compact expression through the official exporter.

    Compact envelope (record-local; no [s] magic):
      u16 code_size, code bytes, one flag byte, u16 reloc_size,
      five u8 group counts, then rows of u32 slot + u32 index.

    export_r_scene_bundle.expression_span() is the header and bounds
    authority.  This function only consumes the validated five u8 counts and
    exact 8-byte rows.  It does not add 4-byte alignment to the code bytes.
    """
    if data is None:
        return None, "%s: tob bytes unavailable" % label
    if start is None:
        return None, "%s: expression start unavailable" % label
    if span_fn is None:
        return None, "%s: export_r_scene_bundle.expression_span unavailable" % label
    try:
        start = int(start)
        if start < 0 or start + 4 > len(data):
            raise ValueError("compact header outside tob")
        limit = len(data)
        if metadata_end is not None:
            end_meta = int(metadata_end)
            if end_meta < 0:
                # Placeholder value; parse with the file limit and let the
                # caller report the metadata mismatch.
                pass
            elif end_meta <= start or end_meta > len(data):
                raise ValueError("compact metadata end outside tob")
            else:
                limit = end_meta

        span = span_fn(data, start, limit)
        if not isinstance(span, dict):
            raise ValueError("expression_span returned no span")
        s = _as_int(span.get("start"))
        e = _as_int(span.get("end"))
        code_start = _as_int(span.get("code_start"))
        code_size = _as_int(span.get("code_size"))
        flag_offset = _as_int(span.get("flag_offset"))
        reloc_start = _as_int(span.get("reloc_start"))
        reloc_size = _as_int(span.get("reloc_size"))
        if any(v is None for v in (s, e, code_start, code_size,
                                   flag_offset, reloc_start, reloc_size)):
            raise ValueError("expression_span returned incomplete fields")
        if s != start:
            raise ValueError("expression_span start mismatch")
        if code_start != start + 2:
            raise ValueError("compact code_start is not start+2")
        if flag_offset != code_start + code_size:
            raise ValueError("compact flag_offset is not code_start+code_size")
        if reloc_start != flag_offset + 1:
            raise ValueError("compact reloc_start is not flag_offset+1")
        if reloc_size < 7:
            raise ValueError("compact reloc_size < 7")
        if e != reloc_start + reloc_size:
            raise ValueError("compact end is not reloc_start+reloc_size")
        if e > len(data):
            raise ValueError("compact end outside tob")
        if e > limit:
            raise ValueError("compact end beyond metadata end")

        cursor = reloc_start + 2
        counts: List[int] = []
        rows: List[Dict[str, int]] = []
        for group in range(5):
            if cursor >= e:
                raise ValueError("compact group count outside table")
            count = data[cursor]
            cursor += 1
            if cursor + count * 8 > e:
                raise ValueError("compact group rows outside table")
            counts.append(count)
            for _ in range(count):
                slot = _u32_at(data, cursor)
                index = _u32_at(data, cursor + 4)
                cursor += 8
                if slot + 4 > code_size:
                    raise ValueError("compact relocation slot beyond code")
                rows.append({"group": group, "slot_offset": slot, "index": index})
        if cursor != e:
            raise ValueError("compact relocation table does not close")
        if reloc_size != 7 + 8 * len(rows):
            raise ValueError("compact reloc_size does not match rows")
        if sum(counts) != len(rows):
            raise ValueError("compact group counts do not match rows")

        return {
            "start": start,
            "end": e,
            "code_start": code_start,
            "code_size": code_size,
            "flag_offset": flag_offset,
            "reloc_start": reloc_start,
            "reloc_size": reloc_size,
            "relocations": rows,
            "group_counts": counts,
            "parser": "export_r_scene_bundle.expression_span",
            "reference_missing": False,
        }, None
    except Exception as exc:
        return None, "%s: %s: %s" % (label, type(exc).__name__, exc)


# ---------------------------------------------------------------------------
# Tiny straight-line VM constant analysis (create count channel only)
# ---------------------------------------------------------------------------


def _known_op_length(op: int) -> Optional[int]:
    # Lengths are derived only from the supplied r_vm_step.tjs /
    # r_vm_control.tjs / r_vm_memory.tjs semantics.  Unknown opcodes are
    # deliberately not guessed.
    if op in (0, 1):
        return 4
    if op == 5:
        return 16
    if op == 8:
        return 8
    if op == 12:
        return 8
    if op == 26:
        return 8
    if op == 30:
        return 12
    if op in (31, 32, 40):
        return 12
    return None


def _decode_straight_prefix(data: bytes, code_start: int, code_size: int,
                            stop_rel: int) -> Dict[str, Any]:
    off = 0
    constants: List[Dict[str, int]] = []
    stack_unknown = False
    steps = 0
    while off < stop_rel:
        if off + 4 > code_size:
            return {"ok": False, "status": "truncated_opcode", "offset": off}
        op = _word_at(data, code_start + off)
        if op is None:
            return {"ok": False, "status": "opcode_unavailable", "offset": off}
        if op in (0, 1):
            return {"ok": False, "status": "control_return", "offset": off}
        if op in (2, 3, 4, 6, 7, 9, 10, 11):
            return {"ok": False, "status": "branch_or_unknown_control", "offset": off}
        if op == 30:
            return {"ok": False, "status": "conditional_branch", "offset": off}
        if op == 5:
            return {"ok": False, "status": "nested_native_call", "offset": off}
        length = _known_op_length(op)
        if length is None:
            return {"ok": False, "status": "unknown_opcode", "offset": off}
        if off + length > code_size:
            return {"ok": False, "status": "truncated_instruction", "offset": off}
        if op == 8:
            value = _word_at(data, code_start + off + 4)
            constants.append({"offset": off, "value": value})
        elif op == 12:
            # SP subtraction can discard earlier pushed values; do not use a
            # stack candidate across it.
            constants = []
            stack_unknown = True
        # 26 / 31 / 32 / 40 change memory, not SP, under the supplied
        # semantics; their stack effect is treated as neutral here.
        steps += 1
        off += length
    if off != stop_rel:
        return {"ok": False, "status": "stop_not_on_instruction_boundary", "offset": off}
    return {
        "ok": True,
        "status": "ok",
        "constants": constants,
        "stack_unknown": stack_unknown,
        "steps": steps,
    }


def _is_small_scalar(value: Optional[int], code_start: Optional[int],
                     code_size: Optional[int]) -> bool:
    if value is None:
        return False
    if value <= 0 or value > 0x10000:
        return False
    if code_start is not None and code_size is not None:
        if code_start <= value < code_start + code_size:
            return False
    return True


def analyze_create_count(data: Optional[bytes], code_start: Optional[int],
                         code_size: Optional[int], slot_offset: Optional[int]) -> Dict[str, Any]:
    """Minimal, explicitly bounded create-count analysis.

    Only two shapes are considered:
      1. a group-1 slot inside an op5 native-call instruction, where the other
         scalar operand is a small literal; and
      2. a single op8 immediate push in a fully decoded straight-line prefix
         ending at that op5.

    Any branch, return, nested native call, unknown opcode, unknown stack
    effect or truncated instruction makes the result unknown.  There is no
    16/32 fallback.
    """
    base: Dict[str, Any] = {
        "status": "unknown",
        "value": None,
        "rule": None,
        "evidence": [],
        "observed_values": [],
        "reason": None,
    }
    if data is None or code_start is None or code_size is None or slot_offset is None:
        base["reason"] = "expression_bytes_or_span_unavailable"
        return base
    try:
        data = bytes(data)
        code_start = int(code_start)
        code_size = int(code_size)
        slot_offset = int(slot_offset)
        if code_start < 0 or code_size < 0 or code_start + code_size > len(data):
            base["reason"] = "expression_span_outside_tob"
            return base
        if slot_offset < 0 or slot_offset + 4 > code_size:
            base["reason"] = "native_slot_offset_outside_code"
            return base

        shapes: List[Dict[str, Any]] = []
        for slot_operand in (4, 8, 12):
            call_rel = slot_offset - slot_operand
            if call_rel < 0 or call_rel + 16 > code_size:
                continue
            op = _word_at(data, code_start + call_rel)
            if op != 5:
                continue
            prefix = _decode_straight_prefix(data, code_start, code_size, call_rel)
            h = _word_at(data, code_start + call_rel + 4)
            f = _word_at(data, code_start + call_rel + 8)
            shapes.append({
                "call_offset": call_rel,
                "slot_operand": slot_operand,
                "prefix": prefix,
                "h": h,
                "f": f,
            })

        if not shapes:
            base["reason"] = "group1_slot_not_in_op5_native_call"
            return base

        candidates: List[Dict[str, Any]] = []
        observed: set = set()
        prefix_failures: List[str] = []
        for shape in shapes:
            prefix = shape["prefix"]
            h = shape["h"]
            f = shape["f"]
            call_rel = shape["call_offset"]
            slot_operand = shape["slot_operand"]

            if h is not None and _is_small_scalar(h, code_start, code_size):
                observed.add(h)
            if f is not None and _is_small_scalar(f, code_start, code_size):
                observed.add(f)
            for c in prefix.get("constants", []):
                if _is_small_scalar(c.get("value"), code_start, code_size):
                    observed.add(c["value"])

            if not prefix.get("ok"):
                prefix_failures.append(str(prefix.get("status")))
                continue

            consts = [c for c in prefix.get("constants", [])
                      if _is_small_scalar(c.get("value"), code_start, code_size)]
            if not prefix.get("stack_unknown") and len(consts) == 1:
                candidates.append({
                    "status": "derived",
                    "value": consts[0]["value"],
                    "rule": "single_op8_immediate_in_straight_line_prefix",
                    "call_offset": call_rel,
                    "slot_operand": slot_operand,
                    "push_offset": consts[0].get("offset"),
                })

            # The relocated operand is the native target.  The other scalar
            # operand is a possible count; this is retained as a candidate
            # (not an executed-call claim) and requires review.
            if slot_operand == 8 and h is not None and _is_small_scalar(h, code_start, code_size):
                candidates.append({
                    "status": "candidate",
                    "value": h,
                    "rule": "op5_first_scalar_before_relocated_native_target",
                    "call_offset": call_rel,
                    "slot_operand": slot_operand,
                    "push_offset": None,
                })
            if slot_operand == 4 and f is not None and _is_small_scalar(f, code_start, code_size):
                candidates.append({
                    "status": "candidate",
                    "value": f,
                    "rule": "op5_second_scalar_after_relocated_native_target",
                    "call_offset": call_rel,
                    "slot_operand": slot_operand,
                    "push_offset": None,
                })

        base["observed_values"] = sorted(observed)
        if not candidates:
            if prefix_failures:
                base["reason"] = "straight_line_prefix_unknown:%s" % prefix_failures[0]
            elif observed:
                base["reason"] = "no_unique_small_scalar_in_straight_line_prefix"
            else:
                base["reason"] = "no_explicit_small_immediate_in_straight_line_prefix"
            return base

        values = sorted(set(c["value"] for c in candidates if c.get("value") is not None))
        if len(values) != 1:
            base["status"] = "unknown"
            base["reason"] = "conflicting_static_candidates"
            base["observed_values"] = values
            base["evidence"] = candidates
            return base

        derived = [c for c in candidates if c.get("status") == "derived"]
        if derived:
            base["status"] = "derived"
            base["rule"] = "unique_straight_line_static_candidate"
            base["evidence"] = derived
        else:
            base["status"] = "candidate"
            base["rule"] = "unique_direct_scalar_candidate"
            base["evidence"] = candidates
        base["value"] = values[0]
        return base
    except Exception as exc:
        base["reason"] = "analysis_error:%s:%s" % (type(exc).__name__, exc)
        return base


# ---------------------------------------------------------------------------
# Bundle discovery
# ---------------------------------------------------------------------------


def _manifest_for(bundle_dir: str) -> Dict[str, Any]:
    path = os.path.join(bundle_dir, "manifest.json")
    if not os.path.isfile(path):
        return {}
    try:
        doc = _load_json(path)
        return doc if isinstance(doc, dict) else {}
    except Exception:
        return {}


def _choose_tob(bundle_dir: str, tob_paths: List[str], records_doc: Dict[str, Any],
                manifest: Dict[str, Any]) -> Dict[str, Any]:
    if len(tob_paths) == 1:
        return {"path": tob_paths[0], "status": "single"}
    if not tob_paths:
        return {"path": None, "status": "no_tob"}

    manifest_source = manifest.get("source")
    if not isinstance(manifest_source, dict):
        manifest_source = {}
    wanted_name = manifest_source.get("name")
    if wanted_name:
        base = os.path.basename(str(wanted_name))
        for path in tob_paths:
            if os.path.basename(path) == base:
                return {"path": path, "status": "manifest_name"}

    wanted_sha = records_doc.get("source_sha256") or manifest_source.get("sha256")
    if wanted_sha:
        wanted_sha = str(wanted_sha).lower()
        for path in tob_paths:
            try:
                if _sha256_file(path).lower() == wanted_sha:
                    return {"path": path, "status": "source_sha256"}
            except OSError:
                pass

    bundle_id = str(records_doc.get("bundle_id") or "")
    if bundle_id:
        for path in tob_paths:
            stem = os.path.splitext(os.path.basename(path))[0]
            if bundle_id.startswith(stem + "-"):
                return {"path": path, "status": "bundle_id"}
    return {"path": None, "status": "ambiguous"}


def discover_sources(bundle_root: str) -> List[Dict[str, Any]]:
    root = os.path.abspath(bundle_root)
    record_paths: List[str] = []
    if os.path.isfile(root):
        if os.path.basename(root).lower() == "records.json":
            record_paths.append(root)
    elif os.path.isdir(root):
        for dirpath, dirnames, filenames in os.walk(root):
            rel = os.path.relpath(dirpath, root)
            depth = 0 if rel == "." else rel.count(os.sep) + 1
            if depth > MAX_WALK_DEPTH:
                dirnames[:] = []
                continue
            dirnames[:] = sorted(d for d in dirnames
                                 if d not in (".git", "__pycache__", "node_modules"))
            if "records.json" in filenames:
                record_paths.append(os.path.join(dirpath, "records.json"))
    else:
        raise CollectorError("bundle-root is neither a directory nor records.json: %s" % root)

    sources: List[Dict[str, Any]] = []
    for records_path in sorted(record_paths):
        bundle_dir = os.path.dirname(records_path)
        records_doc: Dict[str, Any] = {}
        try:
            loaded = _load_json(records_path)
            if isinstance(loaded, dict):
                records_doc = loaded
        except Exception:
            records_doc = {}
        manifest = _manifest_for(bundle_dir)
        standalone_path = os.path.join(bundle_dir, "standalone_expressions.json")
        source_dir = os.path.join(bundle_dir, "source")
        tob_paths: List[str] = []
        if os.path.isdir(source_dir):
            for name in sorted(os.listdir(source_dir)):
                if name.lower().endswith(".tob"):
                    tob_paths.append(os.path.join(source_dir, name))
        tob_info = _choose_tob(bundle_dir, tob_paths, records_doc, manifest)
        bundle_id = records_doc.get("bundle_id")
        manifest_source = manifest.get("source")
        if not isinstance(manifest_source, dict):
            manifest_source = {}
        manifest_name = manifest_source.get("name")

        source_id = None
        if tob_info.get("path"):
            source_id = os.path.splitext(os.path.basename(tob_info["path"]))[0]
        elif manifest_name:
            source_id = os.path.splitext(os.path.basename(str(manifest_name)))[0]
        elif bundle_id:
            source_id = str(bundle_id).rsplit("-", 1)[0]
        else:
            source_id = os.path.basename(bundle_dir)

        aliases = set()
        for value in (source_id, os.path.basename(bundle_dir), bundle_id, manifest_name):
            if value:
                aliases.add(_norm_token(str(value)))
                if "-" in str(value):
                    aliases.add(_norm_token(str(value).rsplit("-", 1)[0]))
        for path in tob_paths:
            aliases.add(_norm_token(os.path.basename(path)))

        sources.append({
            "source_id": source_id,
            "bundle_id": bundle_id,
            "bundle_dir": bundle_dir,
            "records_path": records_path,
            "standalone_path": standalone_path,
            "tob_path": tob_info.get("path"),
            "tob_status": tob_info.get("status"),
            "aliases_norm": aliases,
            "_records_doc": records_doc,
        })
    return sources


def select_sources(all_sources: List[Dict[str, Any]], requested: List[str]) -> Tuple[List[Dict[str, Any]], List[str]]:
    if not requested:
        selected = list(all_sources)
        missing: List[str] = []
    else:
        selected = []
        missing = []
        seen = set()
        for raw in requested:
            for token in str(raw).split(","):
                token = token.strip()
                if not token:
                    continue
                norm = _norm_token(token)
                matches = [s for s in all_sources if norm in s.get("aliases_norm", set())]
                if not matches:
                    missing.append(token)
                    continue
                for src in matches:
                    key = os.path.normcase(os.path.abspath(src["bundle_dir"]))
                    if key in seen:
                        continue
                    seen.add(key)
                    selected.append(src)
    selected.sort(key=lambda s: (_source_rank(s.get("source_id", "")),
                                 s.get("source_id", "").lower(),
                                 os.path.normcase(os.path.abspath(s.get("bundle_dir", "")))))
    return selected, missing


# ---------------------------------------------------------------------------
# Source collection
# ---------------------------------------------------------------------------


def _records_from_doc(doc: Any) -> List[Dict[str, Any]]:
    if isinstance(doc, list):
        return [x for x in doc if isinstance(x, dict)]
    if isinstance(doc, dict):
        for key in ("records", "items"):
            value = doc.get(key)
            if isinstance(value, list):
                return [x for x in value if isinstance(x, dict)]
    return []


def _standalone_from_doc(doc: Any) -> List[Dict[str, Any]]:
    if isinstance(doc, list):
        return [x for x in doc if isinstance(x, dict)]
    if isinstance(doc, dict):
        for key in ("standalone_expressions", "expressions"):
            value = doc.get(key)
            if isinstance(value, list):
                return [x for x in value if isinstance(x, dict)]
    return []


def _compact_ref(ref: Dict[str, Any]) -> Dict[str, Any]:
    keys = ("source_id", "bundle_id", "origin", "expression_id",
            "record_ordinal", "record_start", "record_opcode", "item_index",
            "expression_start", "expression_end", "code_start", "code_size",
            "slot_offset", "slot_absolute_offset", "native_index",
            "native_address", "native_address_hex", "binding_status",
            "resolution_status", "priority", "startup_source")
    return {key: ref.get(key) for key in keys if key in ref}


def _make_ref(src: Dict[str, Any], slots: Dict[str, Any], expr: Dict[str, Any],
              row: Dict[str, int], parsed: Dict[str, Any],
              tob: Optional[bytes]) -> Dict[str, Any]:
    index = row["index"]
    slot_rec = slots["by_index"].get(index)
    ambiguous = index in slots.get("ambiguous_indices", set())
    if slot_rec is not None:
        address = slot_rec.get("address")
        binding = "provided_known_bound" if address in KNOWN_BOUND else "not_listed"
        resolution = "resolved"
        evidence = slot_rec.get("evidence_level")
        exe_sha = slot_rec.get("exe_sha256")
    else:
        address = None
        evidence = None
        exe_sha = None
        binding = "unresolved_native_index"
        resolution = "native_index_ambiguous" if ambiguous else "native_index_not_found"

    slot_offset = row["slot_offset"]
    slot_abs = None
    if parsed.get("code_start") is not None:
        slot_abs = parsed["code_start"] + slot_offset

    ref: Dict[str, Any] = {
        "source_id": src["source_id"],
        "bundle_id": src.get("bundle_id"),
        "origin": expr.get("origin"),
        "expression_id": expr.get("expression_id"),
        "record_ordinal": expr.get("record_ordinal"),
        "record_start": expr.get("record_start"),
        "record_opcode": expr.get("record_opcode"),
        "item_index": expr.get("item_index"),
        "expression_start": expr.get("expression_start"),
        "expression_end": expr.get("expression_end"),
        "code_start": parsed.get("code_start"),
        "code_size": parsed.get("code_size"),
        "slot_offset": slot_offset,
        "slot_absolute_offset": slot_abs,
        "native_index": index,
        "native_address": address,
        "native_address_hex": _addr_hex(address),
        "native_slot_evidence_level": evidence,
        "native_slot_exe_sha256": exe_sha,
        "resolution_status": resolution,
        "binding_status": binding,
        "priority": address in (CREATE_ADDRESS, STOP_ADDRESS),
        "startup_source": _is_startup_source(src["source_id"]),
        "reference_state": "static_reference_not_executed",
        "potential_native_reference": True,
    }
    if address == CREATE_ADDRESS:
        analysis = analyze_create_count(tob, parsed.get("code_start"),
                                        parsed.get("code_size"), slot_offset)
        analysis["expression_id"] = expr.get("expression_id")
        analysis["source_id"] = src["source_id"]
        ref["create_count_analysis"] = analysis
    return ref


def collect_source(src: Dict[str, Any], slots: Dict[str, Any],
                   span_ref: Dict[str, Any]) -> Dict[str, Any]:
    source_id = src["source_id"]
    records_doc = src.get("_records_doc")
    if not isinstance(records_doc, (dict, list)):
        records_doc = {}
    standalone_doc: Any = {}
    unresolved: List[Dict[str, Any]] = []
    standalone_path = src.get("standalone_path")
    if standalone_path and os.path.isfile(standalone_path):
        try:
            standalone_doc = _load_json(standalone_path)
        except Exception as exc:
            unresolved.append({
                "kind": "standalone_metadata_unreadable",
                "reason": "%s: %s" % (type(exc).__name__, exc),
            })
            standalone_doc = {}

    tob: Optional[bytes] = None
    if src.get("tob_path"):
        try:
            tob = _read_bytes(src["tob_path"])
        except Exception as exc:
            unresolved.append({
                "kind": "tob_unreadable",
                "reason": "%s: %s" % (type(exc).__name__, exc),
            })
            tob = None

    records = _records_from_doc(records_doc)
    standalone = _standalone_from_doc(standalone_doc)
    span_fn = span_ref.get("span") if span_ref.get("loaded") else None
    expressions: List[Dict[str, Any]] = []
    refs: List[Dict[str, Any]] = []
    expr_models: Dict[str, Dict[str, Any]] = {}

    def add_expression(eid: str, origin: str, ordinal: Optional[int],
                       record_start: Optional[int], record_opcode: Optional[int],
                       item_index: Optional[int], start: Optional[int],
                       metadata_end: Optional[int], parsed: Optional[Dict[str, Any]],
                       failure: Optional[str]) -> None:
        if parsed is not None:
            relocs = parsed.get("relocations") or []
            group1 = [r for r in relocs if r.get("group") == 1]
            expr = {
                "expression_id": eid,
                "origin": origin,
                "record_ordinal": ordinal,
                "record_start": record_start,
                "record_opcode": record_opcode,
                "item_index": item_index,
                "expression_start": parsed.get("start"),
                "expression_end": parsed.get("end"),
                "code_start": parsed.get("code_start"),
                "code_size": parsed.get("code_size"),
                "relocation_count": len(relocs),
                "group1_count": len(group1),
                "status": "parsed",
                "parser": parsed.get("parser"),
            }
            if metadata_end is not None and parsed.get("end") != metadata_end:
                expr["metadata_end_match"] = False
                unresolved.append({
                    "kind": "expression_metadata_end_mismatch",
                    "expression_id": eid,
                    "origin": origin,
                    "record_ordinal": ordinal,
                    "item_index": item_index,
                    "expression_start": parsed.get("start"),
                    "metadata_end": metadata_end,
                    "parsed_end": parsed.get("end"),
                })
            else:
                expr["metadata_end_match"] = True
            expr_models[eid] = {
                "data": tob,
                "code_start": parsed.get("code_start"),
                "code_size": parsed.get("code_size"),
                "relocations": relocs,
            }
            for row in group1:
                refs.append(_make_ref(src, slots, expr, row, parsed, tob))
            expressions.append(expr)
        else:
            expressions.append({
                "expression_id": eid,
                "origin": origin,
                "record_ordinal": ordinal,
                "record_start": record_start,
                "record_opcode": record_opcode,
                "item_index": item_index,
                "expression_start": start,
                "expression_end": metadata_end,
                "code_start": None,
                "code_size": None,
                "relocation_count": None,
                "group1_count": 0,
                "status": "unresolved",
                "parser": None,
                "failure": failure,
            })
            unresolved.append({
                "kind": "expression_parse_unresolved",
                "expression_id": eid,
                "origin": origin,
                "record_ordinal": ordinal,
                "record_start": record_start,
                "item_index": item_index,
                "expression_start": start,
                "reason": failure,
            })

    for ridx, rec in enumerate(records):
        ordinal = _as_int(rec.get("ordinal"))
        if ordinal is None:
            ordinal = ridx
        record_start = _as_int(rec.get("start"))
        record_opcode = _as_int(rec.get("opcode"))
        cond = rec.get("condition")
        if not isinstance(cond, dict):
            cond = {}
        cond_meta = cond.get("expression")
        if not isinstance(cond_meta, dict) and cond.get("kind") == "expression":
            cond_meta = cond
        if isinstance(cond_meta, dict):
            start = _as_int(cond_meta.get("start"))
            metadata_end = _as_int(cond_meta.get("end"))
            eid = "%s:record:%s:condition" % (source_id, ordinal)
            parsed, failure = parse_compact_expression(tob, start, metadata_end,
                                                       span_fn, "record_condition")
            add_expression(eid, "record_condition", ordinal, record_start, record_opcode,
                           None, start, metadata_end, parsed, failure)
        elif _as_int(rec.get("condition_tag")) == 3:
            unresolved.append({
                "kind": "condition_expression_metadata_missing",
                "record_ordinal": ordinal,
                "record_start": record_start,
                "reason": "condition_tag_3_without_expression_span",
            })

        items = rec.get("items")
        if isinstance(items, list):
            for item_index, item in enumerate(items):
                if not isinstance(item, dict):
                    continue
                selector = _as_int(item.get("selector"))
                if item.get("kind") != "expression" and selector != 3:
                    continue
                start = _as_int(item.get("expr_start"))
                metadata_end = _as_int(item.get("expr_end"))
                eid = "%s:record:%s:item:%d" % (source_id, ordinal, item_index)
                if start is None:
                    add_expression(eid, "record_item", ordinal, record_start, record_opcode,
                                   item_index, None, metadata_end, None,
                                   "item_expression_start_missing")
                    continue
                parsed, failure = parse_compact_expression(tob, start, metadata_end,
                                                           span_fn, "record_item")
                add_expression(eid, "record_item", ordinal, record_start, record_opcode,
                               item_index, start, metadata_end, parsed, failure)

    for sidx, ex in enumerate(standalone):
        ordinal = _as_int(ex.get("ordinal"))
        if ordinal is None:
            ordinal = sidx
        eid = "%s:standalone:%s" % (source_id, ordinal)
        start = _as_int(ex.get("start"))
        metadata_end = _as_int(ex.get("end"))
        code_start = _as_int(ex.get("code_start"))
        code_size = _as_int(ex.get("code_size"))
        raw_relocs = ex.get("relocations")
        relocs, invalid = _normalize_relocations(raw_relocs)
        span_ok = code_start is not None and code_size is not None and code_start >= 0 and code_size >= 0
        valid_relocs: List[Dict[str, int]] = []
        if span_ok:
            for row in relocs:
                if row["slot_offset"] < 0 or row["slot_offset"] + 4 > code_size:
                    invalid += 1
                    continue
                valid_relocs.append(row)
        if span_ok and isinstance(raw_relocs, list):
            group1 = [r for r in valid_relocs if r.get("group") == 1]
            status = "parsed" if invalid == 0 else "parsed_with_invalid_relocations"
            expr = {
                "expression_id": eid,
                "origin": "standalone_expression",
                "record_ordinal": None,
                "record_start": None,
                "record_opcode": None,
                "item_index": None,
                "expression_start": start,
                "expression_end": metadata_end,
                "code_start": code_start,
                "code_size": code_size,
                "relocation_count": len(valid_relocs),
                "group1_count": len(group1),
                "status": status,
                "parser": "existing_standalone_metadata",
            }
            parsed_model = {
                "code_start": code_start,
                "code_size": code_size,
                "relocations": valid_relocs,
            }
            for row in group1:
                refs.append(_make_ref(src, slots, expr, row, parsed_model, tob))
            expressions.append(expr)
            if invalid:
                unresolved.append({
                    "kind": "standalone_invalid_relocation_rows",
                    "expression_id": eid,
                    "expression_start": start,
                    "invalid_row_count": invalid,
                })
        else:
            expressions.append({
                "expression_id": eid,
                "origin": "standalone_expression",
                "record_ordinal": None,
                "record_start": None,
                "record_opcode": None,
                "item_index": None,
                "expression_start": start,
                "expression_end": metadata_end,
                "code_start": code_start,
                "code_size": code_size,
                "relocation_count": None,
                "group1_count": 0,
                "status": "unresolved",
                "parser": "existing_standalone_metadata",
                "failure": "standalone_metadata_incomplete_or_relocations_invalid",
            })
            unresolved.append({
                "kind": "standalone_expression_unresolved",
                "expression_id": eid,
                "expression_start": start,
                "reason": "standalone_metadata_incomplete_or_relocations_invalid",
            })

    parsed_count = len([e for e in expressions if e.get("status") == "parsed"])
    unresolved_count = len(expressions) - parsed_count
    group1_count = sum(int(e.get("group1_count") or 0) for e in expressions)
    resolved_refs = len([r for r in refs if r.get("native_address") is not None])
    unresolved_refs = len(refs) - resolved_refs
    unique_addresses = len(set(r["native_address"] for r in refs
                               if r.get("native_address") is not None))

    parse_status = records_doc.get("parse_status") if isinstance(records_doc, dict) else None
    structural_complete = records_doc.get("structural_complete") if isinstance(records_doc, dict) else None
    observed_partial = bool(
        (isinstance(parse_status, str) and "partial" in parse_status.lower()) or
        structural_complete is False
    )
    declared_record_count = _as_int(records_doc.get("record_count")) if isinstance(records_doc, dict) else None
    declared_standalone_count = _as_int(standalone_doc.get("standalone_count")) if isinstance(standalone_doc, dict) else None
    declared_standalone_unknown = _as_int(standalone_doc.get("standalone_unknown_count")) if isinstance(standalone_doc, dict) else None
    if declared_record_count is not None and declared_record_count != len(records):
        unresolved.append({
            "kind": "declared_record_count_mismatch",
            "declared": declared_record_count,
            "loaded": len(records),
        })
    if declared_standalone_count is not None and declared_standalone_count != len(standalone):
        unresolved.append({
            "kind": "declared_standalone_count_mismatch",
            "declared": declared_standalone_count,
            "loaded": len(standalone),
        })

    output_expressions = [
        e for e in expressions
        if e.get("status") != "parsed" or int(e.get("group1_count") or 0) > 0
    ]

    return {
        "source_id": source_id,
        "bundle_id": src.get("bundle_id"),
        "tob_status": src.get("tob_status"),
        "declared": {
            "record_count": declared_record_count,
            "standalone_count": declared_standalone_count,
            "standalone_unknown_count": declared_standalone_unknown,
            "parse_status": parse_status,
            "structural_complete": structural_complete,
        },
        "observed_partial": observed_partial,
        "counts": {
            "records": len(records),
            "standalone_expressions": len(standalone),
            "expressions_seen": len(expressions),
            "expressions_parsed": parsed_count,
            "expressions_unresolved": unresolved_count,
            "expressions_with_group1": len([e for e in expressions if int(e.get("group1_count") or 0) > 0]),
            "group1_relocations": group1_count,
            "references": len(refs),
            "references_resolved": resolved_refs,
            "references_unresolved": unresolved_refs,
            "unique_native_addresses": unique_addresses,
        },
        "expressions": output_expressions,
        "references": refs,
        "unresolved": unresolved,
    }


# ---------------------------------------------------------------------------
# Aggregation / summaries
# ---------------------------------------------------------------------------


def _aggregate_create(refs: List[Dict[str, Any]], source_id: Optional[str] = None,
                      bundle_id: Any = None) -> Dict[str, Any]:
    relevant: List[Dict[str, Any]] = []
    for ref in refs:
        if ref.get("native_address") != CREATE_ADDRESS:
            continue
        if source_id is not None and ref.get("source_id") != source_id:
            continue
        if bundle_id is not None and ref.get("bundle_id") != bundle_id:
            continue
        relevant.append(ref)

    if not relevant:
        return {
            "status": "unknown",
            "value": None,
            "rule": None,
            "evidence": [],
            "observed_values": [],
            "reason": "no_create_reference",
            "reference_count": 0,
        }

    derived: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    candidates: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    observed: set = set()
    reasons: List[str] = []
    for ref in relevant:
        analysis = ref.get("create_count_analysis")
        if not isinstance(analysis, dict):
            reasons.append("create_analysis_missing")
            continue
        for value in analysis.get("observed_values") or []:
            if isinstance(value, int):
                observed.add(value)
        if analysis.get("status") == "derived":
            derived.append((ref, analysis))
        elif analysis.get("status") == "candidate":
            candidates.append((ref, analysis))
        else:
            if analysis.get("reason"):
                reasons.append(str(analysis.get("reason")))

    def pack(pair: Tuple[Dict[str, Any], Dict[str, Any]]) -> Dict[str, Any]:
        ref, analysis = pair
        return {
            "source_id": ref.get("source_id"),
            "bundle_id": ref.get("bundle_id"),
            "expression_id": ref.get("expression_id"),
            "value": analysis.get("value"),
            "rule": analysis.get("rule"),
            "call_offset": analysis.get("call_offset"),
            "slot_operand": analysis.get("slot_operand"),
            "push_offset": analysis.get("push_offset"),
            "status": analysis.get("status"),
        }

    if derived:
        values = sorted(set(a.get("value") for _, a in derived if isinstance(a.get("value"), int)))
        if len(values) == 1:
            for _, analysis in candidates:
                if isinstance(analysis.get("value"), int):
                    observed.add(analysis["value"])
            return {
                "status": "derived",
                "value": values[0],
                "rule": "unique_straight_line_static_candidate",
                "evidence": [pack(p) for p in derived],
                "observed_values": sorted(observed),
                "reason": None,
                "reference_count": len(relevant),
            }
        return {
            "status": "unknown",
            "value": None,
            "rule": None,
            "evidence": [pack(p) for p in derived] + [pack(p) for p in candidates],
            "observed_values": values,
            "reason": "conflicting_static_straight_line_candidates",
            "reference_count": len(relevant),
        }

    if candidates:
        values = sorted(set(a.get("value") for _, a in candidates if isinstance(a.get("value"), int)))
        if len(values) == 1:
            return {
                "status": "candidate",
                "value": values[0],
                "rule": "unique_direct_scalar_candidate",
                "evidence": [pack(p) for p in candidates],
                "observed_values": sorted(observed | set(values)),
                "reason": None,
                "requires_review": True,
                "reference_count": len(relevant),
            }
        return {
            "status": "unknown",
            "value": None,
            "rule": None,
            "evidence": [pack(p) for p in candidates],
            "observed_values": values,
            "reason": "conflicting_static_direct_operand_candidates",
            "reference_count": len(relevant),
        }

    reason = reasons[0] if reasons else "no_explicit_straight_line_immediate_or_stack_pattern"
    return {
        "status": "unknown",
        "value": None,
        "rule": None,
        "evidence": [],
        "observed_values": sorted(observed),
        "reason": reason,
        "reference_count": len(relevant),
    }


def _ref_sort_key(ref: Dict[str, Any]) -> Tuple[Any, ...]:
    return (
        _source_rank(str(ref.get("source_id") or "")),
        ref.get("expression_start") if isinstance(ref.get("expression_start"), int) else -1,
        ref.get("slot_offset") if isinstance(ref.get("slot_offset"), int) else -1,
        str(ref.get("expression_id") or ""),
    )


def _build_by_address(all_refs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    groups: Dict[int, List[Dict[str, Any]]] = {}
    for ref in all_refs:
        address = ref.get("native_address")
        if address is None:
            continue
        groups.setdefault(int(address), []).append(ref)

    out: List[Dict[str, Any]] = []
    for address in sorted(groups):
        refs = groups[address]
        entry: Dict[str, Any] = {
            "address": address,
            "address_hex": _addr_hex(address),
            "role": _role_for_address(address),
            "binding_status": "provided_known_bound" if address in KNOWN_BOUND else "not_listed",
            "reference_count": len(refs),
            "startup_reference_count": len([r for r in refs if r.get("startup_source")]),
            "source2_reference_count": len([r for r in refs if _is_source2(str(r.get("source_id") or ""))]),
            "sources": sorted(set(str(r.get("source_id")) for r in refs)),
            "origins": [_compact_ref(r) for r in sorted(refs, key=_ref_sort_key)],
        }
        if address == CREATE_ADDRESS:
            aggregate = _aggregate_create(all_refs)
            entry["constant_status"] = aggregate.get("status")
            entry["constant_seed_candidate"] = (aggregate if aggregate.get("status") in ("derived", "candidate") else None)
            entry["constant_analysis"] = aggregate
        out.append(entry)
    return out


def _build_priority(addr: int, all_refs: List[Dict[str, Any]], role: str) -> Dict[str, Any]:
    refs = [r for r in all_refs if r.get("native_address") == addr]
    refs.sort(key=_ref_sort_key)
    entry: Dict[str, Any] = {
        "address": addr,
        "address_hex": _addr_hex(addr),
        "role": role,
        "found": bool(refs),
        "reference_count": len(refs),
        "startup_reference_count": len([r for r in refs if r.get("startup_source")]),
        "source2_reference_count": len([r for r in refs if _is_source2(str(r.get("source_id") or ""))]),
        "startup_references": [_compact_ref(r) for r in refs if r.get("startup_source")],
        "source2_references": [_compact_ref(r) for r in refs if _is_source2(str(r.get("source_id") or ""))],
        "all_references": [_compact_ref(r) for r in refs],
    }
    if addr == CREATE_ADDRESS:
        aggregate = _aggregate_create(all_refs)
        entry["constant_status"] = aggregate.get("status")
        entry["constant_seed_candidate"] = (aggregate if aggregate.get("status") in ("derived", "candidate") else None)
        entry["constant_analysis"] = aggregate
    return entry


def _build_source2(source_results: List[Dict[str, Any]],
                   all_refs: List[Dict[str, Any]]) -> Dict[str, Any]:
    hits = [s for s in source_results if _is_source2(str(s.get("source_id") or ""))]
    identification = "name_hint"
    if not hits and len(source_results) >= 2:
        hits = [source_results[1]]
        identification = "second_selected_source_fallback"
    if not hits:
        return {
            "found": False,
            "identification": identification,
            "candidate_source_ids": [s.get("source_id") for s in source_results],
            "potential_native_reference_count": 0,
            "potential_native_references": [],
            "stop": {
                "address": STOP_ADDRESS,
                "address_hex": _addr_hex(STOP_ADDRESS),
                "found": False,
                "reference_count": 0,
                "observed_native_function_slot_indices": [],
                "runtime_index_observed": SOURCE2_RUNTIME_INDEX_OBSERVED,
                "runtime_index_source": SOURCE2_RUNTIME_INDEX_SOURCE,
                "static_arg": "unknown",
                "static_arg_reason": ("static group-1 relocation rows identify the native "
                                      "function slot index; the frame parameter is not proven statically"),
            },
            "create": {
                "address": CREATE_ADDRESS,
                "address_hex": _addr_hex(CREATE_ADDRESS),
                "found": False,
                "reference_count": 0,
                "constant_status": "unknown",
                "constant_analysis": _aggregate_create([], source_id="__none__"),
            },
        }

    src = hits[0]
    refs = [r for r in all_refs
            if r.get("source_id") == src.get("source_id") and r.get("bundle_id") == src.get("bundle_id")]
    refs.sort(key=_ref_sort_key)
    stop_refs = [r for r in refs if r.get("native_address") == STOP_ADDRESS]
    stop_native_slot_indices = sorted(set(
        r.get("native_index") for r in stop_refs
        if isinstance(r.get("native_index"), int)
    ))
    create_refs = [r for r in refs if r.get("native_address") == CREATE_ADDRESS]
    aggregate = _aggregate_create(refs, source_id=src.get("source_id"),
                                  bundle_id=src.get("bundle_id"))
    return {
        "found": True,
        "identification": identification,
        "source_id": src.get("source_id"),
        "bundle_id": src.get("bundle_id"),
        "observed_partial": bool(src.get("observed_partial")),
        "potential_native_reference_count": len(refs),
        "potential_native_references": [_compact_ref(r) for r in refs],
        "stop": {
            "address": STOP_ADDRESS,
            "address_hex": _addr_hex(STOP_ADDRESS),
            "found": bool(stop_refs),
            "reference_count": len(stop_refs),
            "observed_native_function_slot_indices": stop_native_slot_indices,
            "runtime_index_observed": SOURCE2_RUNTIME_INDEX_OBSERVED,
            "runtime_index_source": SOURCE2_RUNTIME_INDEX_SOURCE,
            "static_arg": "unknown",
            "static_arg_reason": ("static group-1 relocation rows identify the native "
                                  "function slot index; the frame parameter is not proven statically"),
            "references": [_compact_ref(r) for r in stop_refs],
        },
        "create": {
            "address": CREATE_ADDRESS,
            "address_hex": _addr_hex(CREATE_ADDRESS),
            "found": bool(create_refs),
            "reference_count": len(create_refs),
            "constant_status": aggregate.get("status"),
            "constant_seed_candidate": (aggregate if aggregate.get("status") in ("derived", "candidate") else None),
            "constant_analysis": aggregate,
        },
    }


def _build_unresolved_facts(requested_missing: List[str], span_ref: Dict[str, Any],
                            slots: Dict[str, Any], source_results: List[Dict[str, Any]],
                            all_refs: List[Dict[str, Any]], create_aggregate: Dict[str, Any],
                            source2: Dict[str, Any]) -> List[Dict[str, Any]]:
    facts: List[Dict[str, Any]] = []

    if not span_ref.get("loaded"):
        facts.append({
            "id": "expression_span_reference_not_loaded",
            "status": "unknown",
            "detail": ("compact record expressions were not parsed because "
                       "export_r_scene_bundle.expression_span was not available"),
            "candidate_count": span_ref.get("candidate_count"),
            "errors": span_ref.get("errors"),
        })

    for token in requested_missing:
        facts.append({
            "id": "requested_source_not_found",
            "status": "unknown",
            "requested_source": token,
        })

    for conflict in slots.get("conflicts", []):
        facts.append({
            "id": "native_slot_index_conflict",
            "status": "unknown",
            "index": conflict.get("index"),
            "first_address_hex": conflict.get("first_address_hex"),
            "second_address_hex": conflict.get("second_address_hex"),
        })

    unresolved_refs = [r for r in all_refs if r.get("native_address") is None]
    if unresolved_refs:
        by_reason: Dict[str, List[Dict[str, Any]]] = {}
        for ref in unresolved_refs:
            by_reason.setdefault(str(ref.get("resolution_status")), []).append(ref)
        for reason, refs in sorted(by_reason.items()):
            facts.append({
                "id": "unresolved_native_indices",
                "status": "unknown",
                "reason": reason,
                "count": len(refs),
                "sample": [_compact_ref(r) for r in refs[:20]],
            })

    for src in source_results:
        if src.get("tob_status") in ("no_tob", "ambiguous"):
            facts.append({
                "id": "source_tob_unresolved",
                "status": "unknown",
                "source_id": src.get("source_id"),
                "tob_status": src.get("tob_status"),
            })
        if src.get("observed_partial"):
            facts.append({
                "id": "source_parse_observed_partial",
                "status": "observed",
                "source_id": src.get("source_id"),
                "parse_status": (src.get("declared") or {}).get("parse_status"),
                "structural_complete": (src.get("declared") or {}).get("structural_complete"),
            })
        counts = src.get("counts") or {}
        if counts.get("expressions_unresolved", 0):
            unresolved_expr = [e for e in src.get("expressions", []) if e.get("status") != "parsed"]
            facts.append({
                "id": "source_expressions_unresolved",
                "status": "unknown",
                "source_id": src.get("source_id"),
                "count": counts.get("expressions_unresolved"),
                "sample": unresolved_expr[:20],
            })

    create_refs = [r for r in all_refs if r.get("native_address") == CREATE_ADDRESS]
    if not create_refs:
        facts.append({
            "id": "create_reference_not_found",
            "status": "unknown",
            "address_hex": _addr_hex(CREATE_ADDRESS),
            "detail": "no selected record/standalone group-1 reference resolved to the create channel",
        })
    elif create_aggregate.get("status") == "unknown":
        facts.append({
            "id": "create_count_seed_unknown",
            "status": "unknown",
            "address_hex": _addr_hex(CREATE_ADDRESS),
            "reason": create_aggregate.get("reason"),
            "observed_values": create_aggregate.get("observed_values"),
            "reference_count": create_aggregate.get("reference_count"),
            "detail": "no unique explicit straight-line VM immediate/stack value; 16/32 was not guessed",
            "locations": [_compact_ref(r) for r in create_refs[:20]],
        })

    if not source2.get("found"):
        facts.append({
            "id": "source2_not_selected_or_not_found",
            "status": "unknown",
            "candidate_source_ids": source2.get("candidate_source_ids"),
        })
    else:
        stop = source2.get("stop") or {}
        create = source2.get("create") or {}
        if not stop.get("found"):
            facts.append({
                "id": "source2_stop_reference_not_found",
                "status": "unknown",
                "source_id": source2.get("source_id"),
                "address_hex": _addr_hex(STOP_ADDRESS),
            })
        elif stop.get("static_arg") == "unknown":
            facts.append({
                "id": "source2_stop_static_arg_unknown",
                "status": "unknown",
                "source_id": source2.get("source_id"),
                "address_hex": _addr_hex(STOP_ADDRESS),
                "observed_native_function_slot_indices": stop.get("observed_native_function_slot_indices"),
                "runtime_index_observed": stop.get("runtime_index_observed"),
                "runtime_index_source": stop.get("runtime_index_source"),
                "detail": stop.get("static_arg_reason"),
            })
        if create.get("constant_status") == "unknown":
            facts.append({
                "id": "source2_manager_count_unknown",
                "status": "unknown",
                "source_id": source2.get("source_id"),
                "reason": (create.get("constant_analysis") or {}).get("reason"),
                "detail": "source2 observed_partial init manager count is not uniquely derivable; no 16/32 fallback",
            })
        else:
            facts.append({
                "id": "source2_manager_count_static_candidate",
                "status": "candidate_not_executed",
                "source_id": source2.get("source_id"),
                "value": (create.get("constant_analysis") or {}).get("value"),
                "rule": (create.get("constant_analysis") or {}).get("rule"),
            })

    not_listed = [r for r in all_refs
                  if r.get("native_address") is not None and r.get("binding_status") == "not_listed"]
    if not_listed:
        facts.append({
            "id": "not_listed_binding_disclaimer",
            "status": "info",
            "count": len(not_listed),
            "detail": "addresses marked not_listed are absent from the provided known-bound list only; this collector does not assert that they are unimplemented",
            "sample": [_compact_ref(r) for r in not_listed[:20]],
        })

    return facts


# ---------------------------------------------------------------------------
# Build result / CLI
# ---------------------------------------------------------------------------


def build_result(bundle_root: str, native_slots_path: str,
                 requested_sources: List[str],
                 explicit_span_reference: Optional[str]) -> Dict[str, Any]:
    bundle_root = os.path.abspath(bundle_root)
    native_slots_path = os.path.abspath(native_slots_path)
    if not os.path.isdir(bundle_root) and not os.path.isfile(bundle_root):
        raise CollectorError("bundle-root not found: %s" % bundle_root)
    if not os.path.isfile(native_slots_path):
        raise CollectorError("native-slots file not found: %s" % native_slots_path)

    slots = load_native_slots(native_slots_path)
    span_ref = load_expression_span_reference(bundle_root, explicit_span_reference)
    all_sources = discover_sources(bundle_root)
    selected, requested_missing = select_sources(all_sources, requested_sources)

    source_results: List[Dict[str, Any]] = []
    for src in selected:
        try:
            source_results.append(collect_source(src, slots, span_ref))
        except Exception as exc:
            source_results.append({
                "source_id": src.get("source_id"),
                "bundle_id": src.get("bundle_id"),
                "tob_status": src.get("tob_status"),
                "declared": {},
                "observed_partial": False,
                "counts": {
                    "records": 0,
                    "standalone_expressions": 0,
                    "expressions_seen": 0,
                    "expressions_parsed": 0,
                    "expressions_unresolved": 0,
                    "expressions_with_group1": 0,
                    "group1_relocations": 0,
                    "references": 0,
                    "references_resolved": 0,
                    "references_unresolved": 0,
                    "unique_native_addresses": 0,
                },
                "expressions": [],
                "references": [],
                "unresolved": [{
                    "kind": "source_collector_error",
                    "reason": "%s: %s" % (type(exc).__name__, exc),
                }],
            })

    all_refs: List[Dict[str, Any]] = []
    for src in source_results:
        all_refs.extend(src.get("references", []))

    by_address = _build_by_address(all_refs)
    create_aggregate = _aggregate_create(all_refs)
    priority = {
        "0x426420": _build_priority(CREATE_ADDRESS, all_refs, "create_count"),
        "0x426520": _build_priority(STOP_ADDRESS, all_refs, "stop"),
    }
    source2 = _build_source2(source_results, all_refs)
    unresolved_facts = _build_unresolved_facts(
        requested_missing, span_ref, slots, source_results, all_refs,
        create_aggregate, source2)

    resolved_refs = len([r for r in all_refs if r.get("native_address") is not None])
    unresolved_refs = len(all_refs) - resolved_refs
    known_bound_refs = len([r for r in all_refs if r.get("binding_status") == "provided_known_bound"])
    not_listed_refs = len([r for r in all_refs if r.get("binding_status") == "not_listed"])
    priority_refs = [r for r in all_refs if r.get("priority")]
    startup_refs = [r for r in all_refs if r.get("startup_source")]

    summary = {
        "status": "ok_with_unknowns" if unresolved_facts else "ok",
        "source_count": len(source_results),
        "record_count": sum(int(s.get("counts", {}).get("records", 0)) for s in source_results),
        "standalone_count": sum(int(s.get("counts", {}).get("standalone_expressions", 0)) for s in source_results),
        "expressions_seen": sum(int(s.get("counts", {}).get("expressions_seen", 0)) for s in source_results),
        "expressions_parsed": sum(int(s.get("counts", {}).get("expressions_parsed", 0)) for s in source_results),
        "expressions_unresolved": sum(int(s.get("counts", {}).get("expressions_unresolved", 0)) for s in source_results),
        "group1_relocation_count": sum(int(s.get("counts", {}).get("group1_relocations", 0)) for s in source_results),
        "reference_count": len(all_refs),
        "resolved_reference_count": resolved_refs,
        "unresolved_reference_count": unresolved_refs,
        "unique_native_address_count": len(by_address),
        "priority_reference_count": len(priority_refs),
        "startup_reference_count": len(startup_refs),
        "provided_known_bound_reference_count": known_bound_refs,
        "not_listed_reference_count": not_listed_refs,
        "create_reference_count": len([r for r in all_refs if r.get("native_address") == CREATE_ADDRESS]),
        "create_constant_status": create_aggregate.get("status"),
        "create_constant_value": create_aggregate.get("value"),
        "source2_potential_native_reference_count": source2.get("potential_native_reference_count", 0),
        "source2_stop_native_function_slot_indices": (source2.get("stop") or {}).get("observed_native_function_slot_indices"),
        "source2_stop_runtime_index_observed": (source2.get("stop") or {}).get("runtime_index_observed"),
        "source2_stop_runtime_index_source": (source2.get("stop") or {}).get("runtime_index_source"),
        "source2_stop_static_arg": (source2.get("stop") or {}).get("static_arg"),
        "static_references_are_not_executed_calls": True,
        "binding_disclaimer": "not_listed means absent from the provided known-bound list only; it is not evidence that the function family is unimplemented",
    }

    try:
        self_sha: Optional[str] = _sha256_file(os.path.abspath(__file__))
    except OSError:
        self_sha = None

    known_bound = [
        {
            "address": addr,
            "address_hex": _addr_hex(addr),
            "label": label,
            "marker": "provided_known_bound",
            "verification": "not_performed_by_collector",
        }
        for addr, label in sorted(KNOWN_BOUND.items())
    ]

    return {
        "schema": SCHEMA,
        "collector": {
            "name": os.path.basename(__file__),
            "sha256": self_sha,
            "read_only_inputs": True,
            "network": False,
            "executes_original": False,
            "output_policy": [
                "source_ids", "offsets", "indices", "function_addresses",
                "counts", "constant_candidates", "unresolved_facts",
            ],
        },
        "inputs": {
            "bundle_root": bundle_root,
            "native_slots": {
                "path": native_slots_path,
                "sha256": slots.get("sha256"),
                "key": slots.get("key"),
                "declared_count": slots.get("declared_count"),
                "index_count": slots.get("index_count"),
                "ambiguous_index_count": len(slots.get("ambiguous_indices", set())),
                "conflict_count": len(slots.get("conflicts", [])),
                "unresolved_row_count": slots.get("unresolved_row_count"),
            },
            "expression_span_reference": {
                "status": span_ref.get("status"),
                "loaded": bool(span_ref.get("loaded")),
                "sha256": span_ref.get("sha256"),
                "path": span_ref.get("path"),
                "candidate_count": span_ref.get("candidate_count"),
                "errors": span_ref.get("errors"),
            },
            "inline_reference": {
                "loaded": False,
                "status": "not_used",
                "detail": ("compact expressions are read through "
                           "export_r_scene_bundle.expression_span; "
                           "lucifen_inline_expression_reference.parse_inline_expression "
                           "is not used for compact spans"),
            },
            "requested_sources": requested_sources,
            "requested_sources_missing": requested_missing,
            "selection_mode": "explicit" if requested_sources else "all",
            "sources_discovered": len(all_sources),
        },
        "summary": summary,
        "known_bound": known_bound,
        "sources": source_results,
        "by_address": by_address,
        "priority": priority,
        "source2": source2,
        "unresolved_facts": unresolved_facts,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="read-only R scene native-slot dependency collector")
    parser.add_argument("--bundle-root", required=True,
                        help="bundle root containing exporter records.json / standalone_expressions.json / source/*.tob")
    parser.add_argument("--native-slots", required=True,
                        help="global.RSceneDeclaredNativeSlots.json read-only")
    parser.add_argument("--out", required=True,
                        help="output JSON file (one collector artifact)")
    parser.add_argument("--source", action="append", default=[],
                        help="source name to select; repeatable, comma-separated accepted")
    parser.add_argument("--span-reference", "--inline-reference",
                        dest="span_reference", default=None,
                        help="optional explicit export_r_scene_bundle.py path providing expression_span")
    parser.add_argument("--json", action="store_true",
                        help="print the machine summary to stdout")
    args = parser.parse_args(argv)

    try:
        result = build_result(args.bundle_root, args.native_slots,
                              args.source, args.span_reference)
        _write_json(args.out, result)
        summary = result["summary"]
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
        else:
            print("[native-deps] out=%s sources=%d refs=%d resolved=%d unresolved=%d create=%s" % (
                os.path.abspath(args.out),
                summary.get("source_count", 0),
                summary.get("reference_count", 0),
                summary.get("resolved_reference_count", 0),
                summary.get("unresolved_reference_count", 0),
                summary.get("create_constant_status"),
            ))
        return 0
    except CollectorError as exc:
        print("[native-deps][FATAL] %s" % exc, file=sys.stderr)
        return 2
    except Exception as exc:
        print("[native-deps][FATAL] %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
