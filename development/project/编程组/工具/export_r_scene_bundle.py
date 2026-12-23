#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r'''
export_r_scene_bundle.py - lossless local R TOB to TJS data/runtime bundle.

Scope:
  * reads exactly one caller-supplied R .tob file read-only;
  * writes a fresh local bundle below --workspace;
  * preserves the complete source image, SHA-256, byte coverage, labels,
    condition payloads, item payloads and source offsets;
  * partitions the body by byte syntax, not by substring search:
      - regular records begin with [space] (5b 20) and keep the proven
        parse_record / parse_items implementation unchanged;
      - standalone expressions begin with [s] (5b 73) and are parsed by the
        official lucifen_inline_expression_reference.parse_inline_expression;
      - literal runs stop at a real 5b, NUL or the body limit; an SJIS lead
        byte blindly consumes its two-byte unit, so a 5b or 00 trail byte is
        never mistaken for a marker/terminator;
      - NUL is retained as a semantic terminator segment;
      - unknown 5b markers and invalid standalone width tables are explicit
        unknown/degraded segments, never silently skipped or relabelled as
        literal text;
  * never translates dialogue, never downloads, never edits Git/AGENTS/index.

The exporter does not copy OTA opcode names.  R semantics stay opaque unless a
canonical component or an explicit native mapping is supplied at runtime.  A
structurally valid but unexecuted bundle is not a completed scene.  Runtime
completion is decided only by the TJS player at natural source EOF with an
explicit initial state and a real UI/audio backend.

This revision keeps the proven regular-record parser and all existing public
APIs, while adding the standalone-expression partition needed to remove the
real first-scene offset-301 LITERAL_TEXT_EMPTY blocker.  The [s] header is:
  magic 5b 73, u32LE code length, code bytes, one compiled flag byte,
  u32LE relocation-table size, five u32LE group counts, then rows of
  slot u32LE + index u32LE.  This is intentionally different from the compact
  u16/byte expression form used inside regular-record parameters.
'''
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
from typing import Any, Dict, List, Optional, Tuple

from r_vm_tjs_literal import tjs_literal as _tjs_literal

PARAM_STRIDE = 8
SCHEMA = 'r-scene-source-bundle/1'
MANIFEST_SCHEMA = 'r-scene-source-manifest/1'
PARTITION_SCHEMA = 'r-scene-byte-partition/1'
STANDALONE_SCHEMA = 'r-scene-standalone-expressions/1'
CASE_IDS = [
    'bundle_source_hex_identity',
    'bundle_header_struct_or_report',
    'bundle_coverage_contiguous',
    'bundle_records_ranges_or_report',
    'bundle_labels_status_or_report',
    'bundle_reports_consistent',
    'player_initial_state_required',
    'player_unknown_opcode_blocker',
    'player_wait_resume_token',
    'player_world_state_isolation',
    'player_bounded_run',
    'real_scene_not_claimed_complete',
    'real_scene_full_run',
]

# Default canonical R module directory relative to --workspace.  Used only when
# --require-canonical is given without --canonical-root.
DEFAULT_CANONICAL_REL = os.path.join(
    '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
    '编程组', '原作忠实层', 'R')

# Official Python reference tools.  These are resolved at runtime from the
# workspace / exporter ancestors / environment; they are not TJS modules and
# must not be added to CORE_MODULES.  A missing inline reference blocks [s]
# explicitly instead of guessing the format.
REFERENCE_TOOLS_REL = os.path.join(
    '工程', '我们没有翅膀——格雷塔迦露德与柳木原', '编程组', '工具')
INLINE_REFERENCE_NAME = 'lucifen_inline_expression_reference.py'
LITERAL_REFERENCE_NAME = 'lucifen_literal_run_reference.py'
STANDALONE_CONTRACT_FIELDS = [
    'start', 'end', 'code_start', 'code_size', 'flag_offset',
    'compiled_flag', 'reloc_start', 'reloc_size', 'relocations',
]

# TJS2 reserved words that must never be used as generated var names.
# The closure05 fixture used `var real`, which is a TJS type keyword.
TJS_RESERVED_WORDS = frozenset((
    'break', 'case', 'catch', 'class', 'const', 'continue', 'default',
    'delete', 'do', 'else', 'extends', 'finally', 'for', 'function',
    'global', 'goto', 'if', 'implements', 'import', 'in', 'instanceof',
    'int', 'interface', 'new', 'null', 'octet', 'property', 'return',
    'real', 'static', 'string', 'super', 'switch', 'this', 'throw',
    'true', 'false', 'try', 'typeof', 'var', 'void', 'while', 'with',
))

# Canonical R load-order reference.  The exporter checks presence when
# --canonical-root is supplied; it never imports or executes these TJS files.
#
# Both gate modules are mandatory.  The previous list contained
# r_record_live_gate.tjs but omitted r_live_record_gate.tjs, which real probes
# had to add by hand.  Keep the pair adjacent and before item-prefix parsing.
#
# Do NOT add the future 62 standalone-helper path here.  Root adds it in the
# real probe when that file exists; requiring it from this exporter would make
# the package fail its own require check before the helper is deployed.
CORE_MODULES = [
    'r_u32.tjs', 'r_vm_extra_udiv.tjs', 'r_vm_extra_idiv.tjs',
    'r_vm_value.tjs', 'r_vm_memory.tjs', 'r_vm_extra_memory.tjs',
    'r_vm_extra_value.tjs',
    'r_vm_ctrl_2.tjs', 'r_vm_ctrl_3.tjs', 'r_vm_ctrl_4.tjs', 'r_vm_ctrl_6.tjs',
    'r_vm_ctrl_7.tjs', 'r_vm_ctrl_9.tjs', 'r_vm_ctrl_10.tjs', 'r_vm_ctrl_11.tjs',
    'r_vm_extra_control.tjs', 'r_vm_div_16.tjs', 'r_vm_div_17.tjs', 'r_vm_div_18.tjs',
    'r_vm_extra_division.tjs', 'r_vm_control.tjs', 'r_vm_step.tjs', 'r_vm_entry.tjs',
    'r_vm_run.tjs', 'r_expr_read.tjs', 'r_expr_header.tjs', 'r_expr_relocations.tjs',
    'r_parse_expression.tjs', 'r_memory_access.tjs', 'r_memory_region.tjs',
    'r_memory_find.tjs', 'r_memory_read.tjs', 'r_memory_read16.tjs',
    'r_memory_write8.tjs', 'r_memory_write32.tjs', 'r_memory_create.tjs',
    'r_memory_callbacks.tjs', 'r_record_condition.tjs', 'r_live_condition.tjs',
    'r_record_live_prefix.tjs', 'r_record_live_gate.tjs',
    'r_live_record_gate.tjs', 'r_record_live_item_prefix.tjs',
    'r_record_live_payload.tjs', 'r_record_live_item.tjs', 'r_record_live_parameters.tjs',
    'r_live_expression_header.tjs', 'r_live_relocation_count.tjs', 'r_live_relocation_row.tjs',
    'r_live_relocations.tjs', 'r_live_expression_result.tjs', 'r_live_expression_bind.tjs',
    'r_live_expression_evaluate.tjs', 'r_tob_header.tjs', 'r_tob_numeric_label.tjs',
    'r_tob_metadata_name.tjs', 'r_tob_metadata_name_copy.tjs',
    'r_tob_metadata_dimensions.tjs', 'r_tob_metadata_record.tjs',
    'r_tob_metadata_rows.tjs', 'r_tob_metadata_find.tjs',
    'r_live_record.tjs', 'r_literal_run.tjs',
    'r_record_low_finish.tjs', 'r_record_low_jump.tjs',
    'r_record_low_5.tjs', 'r_record_low_6.tjs', 'r_record_low_7.tjs', 'r_record_low_8.tjs',
    'r_record_low_9.tjs', 'r_record_low_10.tjs', 'r_record_low_11.tjs',
    'r_live_record_dispatch_high.tjs', 'r_live_record_dispatch.tjs',
    'r_tob_text_edge.tjs', 'r_tob_effect_edge.tjs',
    'r_record_label_offset.tjs', 'r_record_resolve_target.tjs',
    'r_record_call_return.tjs', 'r_record_call_push.tjs', 'r_record_call_load.tjs',
    'r_record_call_jump.tjs', 'r_record_loop_entry.tjs', 'r_record_loop_main.tjs',
    'r_record_loop_aux.tjs', 'r_record_loop.tjs', 'r_record_control_invoke.tjs',
]

_REQUIRED_GATE_MODULES = ('r_record_live_gate.tjs', 'r_live_record_gate.tjs')
if len(CORE_MODULES) != len(set(CORE_MODULES)):
    raise RuntimeError('CORE_MODULES contains duplicate entries')
for _gate_name in _REQUIRED_GATE_MODULES:
    if _gate_name not in CORE_MODULES:
        raise RuntimeError('CORE_MODULES is missing required gate: ' + _gate_name)


class ExportError(Exception):
    pass


def _slash(path: str) -> str:
    return os.path.abspath(path).replace(chr(92), '/')


def _ancestor_dirs(start: str, depth: int = 18) -> List[str]:
    out: List[str] = []
    cur = os.path.abspath(start)
    for _ in range(depth):
        out.append(cur)
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return out


def _dedupe_paths(paths: List[str]) -> List[str]:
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


def _reference_candidate_paths(workspace: Optional[str], explicit: Optional[str],
                               filename: str, env_name: str) -> List[str]:
    candidates: List[str] = []
    if explicit:
        candidates.append(explicit)
    env_explicit = os.environ.get(env_name)
    if env_explicit:
        candidates.append(env_explicit)
    env_dir = (os.environ.get('RSCENE_REFERENCE_DIR')
               or os.environ.get('RSCENE_TOOL_DIR'))
    if env_dir:
        candidates.append(os.path.join(env_dir, filename))
    bases: List[str] = []
    if workspace:
        bases.append(workspace)
    bases.append(os.path.dirname(os.path.abspath(__file__)))
    try:
        bases.append(os.getcwd())
    except OSError:
        pass
    for base in bases:
        if not base:
            continue
        for ancestor in _ancestor_dirs(base):
            candidates.append(os.path.join(ancestor, REFERENCE_TOOLS_REL, filename))
    return _dedupe_paths(candidates)


_REFERENCE_CACHE: Dict[str, Dict[str, Any]] = {}


def _load_reference_module(filename: str, candidates: List[str],
                           required_callable: str) -> Dict[str, Any]:
    tried: List[str] = []
    for path in candidates:
        tried.append(_slash(path))
        if not os.path.isfile(path):
            continue
        key = os.path.normcase(os.path.abspath(path))
        if key in _REFERENCE_CACHE:
            info = dict(_REFERENCE_CACHE[key])
            info['candidate_tried'] = tried
            return info
        try:
            digest = sha_file(path)
            module_name = 'rscene_ref_%s_%s' % (
                re.sub('[^0-9A-Za-z_]', '_', os.path.splitext(filename)[0]),
                digest[:12])
            spec = importlib.util.spec_from_file_location(module_name, path)
            if spec is None or spec.loader is None:
                raise ImportError('spec_from_file_location returned no loader')
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            fn = getattr(module, required_callable, None)
            if not callable(fn):
                raise ImportError('module lacks callable %s' % required_callable)
            info = {
                'name': filename, 'path': _slash(path), 'loaded': True,
                'status': 'loaded', 'sha256': digest, 'error': None,
                'module': module, 'callable': required_callable,
            }
        except Exception as exc:
            info = {
                'name': filename, 'path': _slash(path), 'loaded': False,
                'status': 'load_error', 'sha256': None,
                'error': '%s: %s' % (type(exc).__name__, exc),
                'module': None, 'callable': required_callable,
            }
        _REFERENCE_CACHE[key] = info
        out = dict(info)
        out['candidate_tried'] = tried
        return out
    return {
        'name': filename, 'path': None, 'loaded': False,
        'status': 'not_found', 'sha256': None,
        'error': 'reference module not found', 'module': None,
        'callable': required_callable, 'candidate_tried': tried,
    }


def resolve_reference_modules(workspace: Optional[str],
                              inline_reference: Optional[str] = None,
                              literal_reference: Optional[str] = None) -> Dict[str, Any]:
    inline = _load_reference_module(
        INLINE_REFERENCE_NAME,
        _reference_candidate_paths(workspace, inline_reference,
                                   INLINE_REFERENCE_NAME, 'RSCENE_INLINE_REFERENCE'),
        'parse_inline_expression')
    literal = _load_reference_module(
        LITERAL_REFERENCE_NAME,
        _reference_candidate_paths(workspace, literal_reference,
                                   LITERAL_REFERENCE_NAME, 'RSCENE_LITERAL_REFERENCE'),
        'literal_run')
    return {'inline': inline, 'literal': literal}


def reference_metadata(refs: Dict[str, Any], include_candidates: bool = False) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key in ('inline', 'literal'):
        ref = refs.get(key) or {}
        name = ref.get('name') or ''
        item: Dict[str, Any] = {
            'name': name,
            'expected_relative_path': ((REFERENCE_TOOLS_REL.replace(chr(92), '/') + '/' + name)
                                        if name else ''),
            'resolved_path': ref.get('path'),
            'loaded': bool(ref.get('loaded')),
            'status': ref.get('status'),
            'sha256': ref.get('sha256'),
            'error': ref.get('error'),
            'callable': ref.get('callable'),
        }
        if include_candidates:
            item['candidate_tried'] = list(ref.get('candidate_tried') or [])
        out[key] = item
    return out


def u16(data: bytes, off: int) -> int:
    return data[off] | (data[off + 1] << 8)


def u32(data: bytes, off: int) -> int:
    return (data[off] | (data[off + 1] << 8) |
            (data[off + 2] << 16) | (data[off + 3] << 24)) & 0xFFFFFFFF


def s32(data: bytes, off: int) -> int:
    v = u32(data, off)
    return v - 0x100000000 if v & 0x80000000 else v


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def dec_cp932(raw: bytes) -> Tuple[str, str]:
    if raw.endswith(bytes([0])):
        raw = raw[:-1]
    try:
        return raw.decode('cp932'), 'ok'
    except UnicodeDecodeError:
        return '', 'invalid-cp932'


def parse_header(data: bytes) -> Dict[str, Any]:
    n = len(data)
    out: Dict[str, Any] = {
        'valid': False, 'magic': None, 'format': '', 'magic_hex': data[:4].hex(),
        'first': None, 'second': None, 'length': None, 'count': None,
        'body_offset': None, 'aux_offset': None, 'errors': [],
    }
    errs: List[str] = out['errors']
    if n < 12:
        errs.append('file shorter than 12 bytes')
        return out
    magic = u32(data, 0)
    out['magic'] = magic
    if magic == 0x30424F54:
        out['format'] = 'TOB0'
    elif magic == 0x31424F54:
        out['format'] = 'TOB1'
    else:
        errs.append('magic is neither TOB0 nor TOB1')
        return out
    first = u32(data, 4)
    second = (first + 4) & 0xFFFFFFFF
    out['first'], out['second'] = first, second
    if second + 8 > n:
        errs.append('second header is outside file')
        return out
    length = u32(data, second)
    count = u32(data, second + 4)
    body = (first + 4 + length) & 0xFFFFFFFF
    out['length'], out['count'], out['body_offset'] = length, count, body
    if body <= second + 8 or body > n:
        errs.append('body_offset outside valid range')
    if length < 8:
        errs.append('declared prefix length < 8')
    if out['format'] == 'TOB1':
        aux = (body - ((count * 4) & 0xFFFFFFFF)) & 0xFFFFFFFF
        out['aux_offset'] = aux
        if aux > body:
            errs.append('TOB1 aux_offset wraps beyond body')
    out['valid'] = not errs
    return out


def _validate_relocation_table(data: bytes, start: int, end: int, code_size: int) -> bool:
    cur = start
    for _group in range(5):
        if cur >= end:
            return False
        cnt = data[cur]
        cur += 1
        if cur + cnt * 8 > end:
            return False
        for _ in range(cnt):
            slot = u32(data, cur)
            cur += 8
            if slot + 4 > code_size:
                return False
    return cur == end


def expression_span(data: bytes, p: int, limit: int) -> Optional[Dict[str, int]]:
    if p < 0 or p + 4 > limit:
        return None
    code_size = u16(data, p)
    code_start = p + 2
    flag = code_start + code_size
    if flag + 3 > limit:
        return None
    reloc_start = flag + 1
    reloc_size = u16(data, reloc_start)
    if reloc_size < 7:
        return None
    end = reloc_start + reloc_size
    if end > limit:
        return None
    if not _validate_relocation_table(data, reloc_start + 2, end, code_size):
        return None
    return {'start': p, 'end': end, 'code_start': code_start, 'code_size': code_size,
            'flag_offset': flag, 'reloc_start': reloc_start, 'reloc_size': reloc_size}


def parse_items(data: bytes, p: int, end: int, count: int,
                errors: Optional[List[Dict[str, Any]]] = None) -> Optional[List[Dict[str, Any]]]:
    rows: List[Dict[str, Any]] = []

    def fail(offset: int, reason: str):
        if errors is not None:
            errors.append({'offset': offset, 'reason': reason})
        return None

    for index in range(count):
        item_start = p
        if p >= end:
            return fail(p, 'item[%d] tag missing at offset %d' % (index, p))
        tag = data[p]
        p += 1
        row: Dict[str, Any] = {'tag': tag, 'selector': -1, 'kind': 'unknown',
                               'flags': 0, 'value': 0, 'data_hex': '',
                               'data_size': 0, 'text': '', 'decode_status': 'none',
                               'expr_start': -1, 'expr_end': -1}
        if tag == 0:
            row['kind'] = 'empty'
        elif tag == 2:
            if p + 4 > end:
                return fail(p, 'item[%d] direct-u32 value truncated at offset %d'
                            % (index, p))
            row['kind'], row['value'] = 'integer', u32(data, p)
            p += 4
        else:
            # RRecordLiveItemPrefix writes the original tag to the flag word.
            # Every tag except the empty/direct-u32 forms selects a payload.
            # In particular tag 255 is valid and must not be collapsed to 1/2.
            if p >= end:
                return fail(p, 'item[%d] tag=%d selector missing at offset %d'
                            % (index, tag, p))
            sel = data[p]
            p += 1
            row['selector'] = sel
            row['flags'] = tag
            if sel == 0:
                if p + 4 > end:
                    return fail(p, 'item[%d] tag=%d selector=0 value truncated'
                                ' at offset %d' % (index, tag, p))
                row['kind'], row['value'] = 'integer', u32(data, p)
                p += 4
            elif sel == 1:
                if p + 2 > end:
                    return fail(p, 'item[%d] tag=%d selector=1 inline length'
                                ' truncated at offset %d' % (index, tag, p))
                n = u16(data, p)
                p += 2
                if p + n > end:
                    return fail(p, 'item[%d] tag=%d selector=1 inline data'
                                ' truncated at offset %d' % (index, tag, p))
                raw = data[p:p + n]
                text, st = dec_cp932(raw)
                row.update({'kind': 'string', 'flags': tag | 2,
                            'data_hex': raw.hex(), 'data_size': n,
                            'text': text, 'decode_status': st})
                p += n
            elif sel == 2:
                if p + 8 > end:
                    return fail(p, 'item[%d] tag=%d selector=2 array truncated'
                                ' at offset %d' % (index, tag, p))
                bank = u32(data, p)
                element = u32(data, p + 4)
                row.update({'kind': 'array_ref', 'value': bank,
                            'bank_index': bank, 'element_index': element,
                            'data_hex': data[p:p + 8].hex(), 'data_size': 8})
                p += 8
            elif sel == 3:
                exp = expression_span(data, p, end)
                if exp is None:
                    return fail(p, 'item[%d] tag=%d selector=3 expression invalid'
                                ' or truncated at offset %d' % (index, tag, p))
                row.update({'kind': 'expression', 'expr_start': exp['start'],
                            'expr_end': exp['end'],
                            'data_size': exp['end'] - exp['start'],
                            'data_hex': data[exp['start']:exp['end']].hex()})
                p = exp['end']
            else:
                return fail(p - 1, 'item[%d] tag=%d unsupported selector %d'
                            ' at offset %d' % (index, tag, sel, p - 1))
        row['raw_hex'] = data[item_start:p].hex()
        rows.append(row)
    if p != end:
        return fail(p, 'item stream ended at offset %d, expected %d after %d items'
                    % (p, end, count))
    return rows


def parse_record(data: bytes, start: int) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    n = len(data)
    if start + 11 > n or data[start:start + 2] != bytes([0x5B, 0x20]):
        return None, 'not a record header at offset %d' % start
    opcode = u32(data, start + 2)
    tag = data[start + 6]
    cond_start = start + 7
    cond: Dict[str, Any] = {'tag': tag, 'kind': 'unknown', 'value': 0,
                            'raw_hex': '', 'expression': None}
    if tag == 0:
        if cond_start + 4 > n:
            return None, 'truncated literal condition at offset %d' % cond_start
        cond.update({'kind': 'literal', 'value': u32(data, cond_start)})
        cond_end = cond_start + 4
    elif tag == 1:
        cond.update({'kind': 'always', 'value': 1})
        cond_end = cond_start
    elif tag == 2:
        if cond_start + 8 > n:
            return None, 'truncated array condition at offset %d' % cond_start
        cond.update({'kind': 'array', 'bank_index': u32(data, cond_start),
                     'element_index': u32(data, cond_start + 4)})
        cond_end = cond_start + 8
    elif tag == 3:
        exp = expression_span(data, cond_start, n)
        if exp is None:
            return None, 'invalid expression condition at offset %d' % cond_start
        cond.update({'kind': 'expression', 'expression': exp})
        cond_end = exp['end']
    else:
        return None, ('unsupported-live-condition-tag:%d at offset %d'
                      % (tag, cond_start))
    cond['raw_hex'] = data[cond_start:cond_end].hex()
    if cond_end + 5 > n:
        return None, 'truncated record length/count at offset %d' % cond_end
    length = u32(data, cond_end)
    count = data[cond_end + 4]
    if length < 5:
        return None, 'record length < 5 at offset %d' % cond_end
    end = cond_end + length
    if end > n:
        return None, 'record end outside file at offset %d' % cond_end
    pstart = cond_end + 5
    item_errors: List[Dict[str, Any]] = []
    items = parse_items(data, pstart, end, count, item_errors)
    if items is None:
        if item_errors:
            first = item_errors[0]
            return None, ('item stream invalid at offset %d: %s'
                          % (first['offset'], first['reason']))
        return None, 'item stream does not close exactly at offset %d' % pstart
    raw = data[start:end]
    return {
        'start': start, 'end': end, 'opcode': opcode,
        'condition_tag': tag, 'condition_status': 'complete',
        'condition_value': cond['value'], 'condition': cond,
        'condition_end': cond_end, 'length_cursor': cond_end,
        'length': length, 'param_cursor': pstart, 'param_count': count,
        'param_end': end, 'param_stride': PARAM_STRIDE,
        'next_cursor': end, 'parse_status': 'complete',
        'raw_len': len(raw), 'raw_sha256': sha_bytes(raw), 'items': items,
    }, None


def literal_run(data: bytes, start: int, end: int) -> Dict[str, Any]:
    '''Baseline literal scanner retained as the compatibility/API fallback.

    Normal export paths call lucifen_literal_run_reference.literal_run when it
    is available.  This function stays byte-for-byte compatible with the
    proven baseline so old tests and degraded environments keep their public
    behaviour.
    '''
    p = start
    stop = 'limit'
    units = 0
    while p < end:
        b = data[p]
        if b == 0:
            stop = 'nul'
            break
        if b == 0x5B:
            stop = 'marker'
            break
        if (0x81 <= b <= 0x9F) or (0xE0 <= b <= 0xFC):
            if p + 1 >= end:
                stop = 'truncated-lead'
                break
            p += 2
        else:
            p += 1
        units += 1
    payload = data[start:p]
    text, st = dec_cp932(payload)
    return {'start': start, 'end': p, 'stop': stop, 'payload_hex': payload.hex(),
            'payload_sha256': sha_bytes(payload), 'unit_count': units,
            'text': text, 'decode_status': st}


def _literal_payload_dict(data: bytes, start: int, end: int, stop: str,
                          units: List[Any], reference: str) -> Dict[str, Any]:
    payload = data[start:end]
    text, st = dec_cp932(payload)
    return {
        'start': start, 'end': end, 'stop': stop,
        'payload_hex': payload.hex(),
        'payload_sha256': sha_bytes(payload),
        'unit_count': len(units),
        'text': text, 'decode_status': st,
        'reference': reference,
    }


def _baseline_literal_scan(data: bytes, start: int, end: int,
                           allow_leading_marker: bool = False,
                           reference_label: str = 'internal-baseline') -> Dict[str, Any]:
    p = start
    stop = 'limit'
    units: List[Any] = []
    if allow_leading_marker:
        if p >= end:
            raise ValueError('invalid leading-marker range')
        units.append((p, 1))
        p += 1
    while p < end:
        b = data[p]
        if b == 0x00:
            stop = 'nul'
            break
        if b == 0x5B:
            stop = 'marker'
            break
        if (0x81 <= b <= 0x9F) or (0xE0 <= b <= 0xFC):
            if p + 1 >= end:
                stop = 'truncated-lead'
                break
            units.append((p, 2))
            p += 2
        else:
            units.append((p, 1))
            p += 1
    return _literal_payload_dict(data, start, p, stop, units, reference_label)


def _reference_literal_scan(data: bytes, start: int, end: int,
                            refs: Dict[str, Any],
                            allow_leading_marker: bool = False) -> Dict[str, Any]:
    litref = refs.get('literal') or {}
    ref_name = 'lucifen_literal_run_reference'
    if not litref.get('loaded'):
        return _baseline_literal_scan(data, start, end, allow_leading_marker)
    module = litref.get('module')
    fn = getattr(module, 'literal_run', None) if module is not None else None
    if not callable(fn):
        return _baseline_literal_scan(data, start, end, allow_leading_marker,
                                      'internal-baseline-after-reference-missing-callable')
    try:
        if allow_leading_marker:
            if start >= end or data[start] != 0x5B:
                raise ValueError('leading marker expected')
            if start + 1 >= end:
                return _literal_payload_dict(data, start, end, 'limit', [(start, 1)], ref_name)
            rest = fn(data, start + 1, end)
            rest_end = int(rest['end'])
            if rest_end < start + 1 or rest_end > end:
                raise ValueError('reference returned invalid continuation span')
            rest_units = rest.get('units') or []
            payload = data[start:rest_end]
            text, st = dec_cp932(payload)
            return {
                'start': start, 'end': rest_end, 'stop': rest['stop'],
                'payload_hex': payload.hex(),
                'payload_sha256': sha_bytes(payload),
                'unit_count': 1 + len(rest_units),
                'text': text, 'decode_status': st,
                'reference': ref_name,
            }
        result = fn(data, start, end)
        result_end = int(result['end'])
        if result_end < start or result_end > end:
            raise ValueError('reference returned invalid literal span')
        payload = result.get('payload')
        if payload is None:
            payload = data[start:result_end]
        units = result.get('units') or []
        text, st = dec_cp932(payload)
        return {
            'start': start, 'end': result_end, 'stop': result['stop'],
            'payload_hex': payload.hex(),
            'payload_sha256': sha_bytes(payload),
            'unit_count': len(units),
            'text': text, 'decode_status': st,
            'reference': ref_name,
        }
    except Exception:
        # The baseline scanner is used only to localise/describe a failure or
        # to keep legacy behaviour when the optional reference tool cannot
        # return a result.  It does not claim reference-backed success.
        return _baseline_literal_scan(data, start, end, allow_leading_marker,
                                      'internal-baseline-after-reference-error')


def literal_run_with_reference(data: bytes, start: int, end: int,
                               refs: Dict[str, Any],
                               allow_leading_marker: bool = False) -> Dict[str, Any]:
    return _reference_literal_scan(data, start, end, refs, allow_leading_marker)


def _claimed_record_extent(data: bytes, start: int, limit: int) -> Tuple[Optional[int], str]:
    '''Return the length-envelope end of a [space] record candidate.

    This only parses the condition/length envelope; it never scans inside a
    successful record and it never accepts an item stream.  It is used solely
    to bound an explicit unknown_record segment after parse_record failed.
    '''
    if start + 7 > limit:
        return None, 'record-header-truncated'
    tag = data[start + 6]
    p = start + 7
    if tag == 0:
        if p + 4 > limit:
            return None, 'literal-condition-truncated'
        p += 4
    elif tag == 1:
        pass
    elif tag == 2:
        if p + 8 > limit:
            return None, 'array-condition-truncated'
        p += 8
    elif tag == 3:
        exp = expression_span(data, p, limit)
        if exp is None:
            return None, 'expression-condition-invalid'
        p = exp['end']
    else:
        return None, 'unsupported-condition-tag-%d' % tag
    if p + 5 > limit:
        return None, 'record-length-truncated'
    length = u32(data, p)
    if length < 5:
        return None, 'record-length-lt-5'
    end = p + length
    if end > limit:
        return None, 'record-end-beyond-body'
    return end, 'ok'


def _standalone_envelope(data: bytes, start: int, limit: int) -> Optional[int]:
    if start + 6 > limit:
        return None
    code_size = u32(data, start + 2)
    flag = start + 6 + code_size
    if flag + 5 > limit:
        return None
    table_size = u32(data, flag + 1)
    end = flag + 1 + table_size
    if table_size < 24 or end > limit or end <= start:
        return None
    return end


def parse_standalone_expression(data: bytes, start: int, limit: int,
                                refs: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str], Optional[str], Optional[int]]:
    '''Parse a [s] standalone expression through the official reference tool.

    Returns (expression, failure_code, failure_reason, envelope_end).  The
    reference module is never copied or rewritten here.  If it is absent, [s]
    becomes an explicit blocked unknown; it is never downgraded to literal text.
    '''
    inline = refs.get('inline') or {}
    env_end = _standalone_envelope(data, start, limit)
    if not inline.get('loaded'):
        return (None, 'STANDALONE_EXPRESSION_REFERENCE_MISSING',
                'lucifen_inline_expression_reference.py is not available; [s] is not guessed as literal',
                env_end)
    module = inline.get('module')
    fn = getattr(module, 'parse_inline_expression', None) if module is not None else None
    if not callable(fn):
        return (None, 'STANDALONE_EXPRESSION_REFERENCE_MISSING',
                'reference module has no callable parse_inline_expression', env_end)
    try:
        expr = fn(data, start)
    except Exception as exc:
        code = ('STANDALONE_EXPRESSION_INVALID' if start + 6 <= limit
                else 'STANDALONE_EXPRESSION_TRUNCATED')
        return (None, code, '%s: %s' % (type(exc).__name__, exc), env_end)
    try:
        if not isinstance(expr, dict):
            raise ValueError('reference did not return a dict')
        s = int(expr['start'])
        e = int(expr['end'])
        cs = int(expr['code_start'])
        csz = int(expr['code_size'])
        fo = int(expr['flag_offset'])
        cf = int(expr['compiled_flag'])
        rs = int(expr['reloc_start'])
        rsz = int(expr['reloc_size'])
        if s != start:
            raise ValueError('reference start mismatch')
        if e <= s or e > limit:
            raise ValueError('reference span outside [start,limit]')
        if cs != start + 6:
            raise ValueError('code_start is not start+6')
        if fo != cs + csz:
            raise ValueError('flag_offset is not code_start+code_size')
        if rs != fo + 1:
            raise ValueError('reloc_start is not flag_offset+1')
        if cf < 0 or cf > 255:
            raise ValueError('compiled_flag outside one byte')
        if rsz < 24 or e != rs + rsz:
            raise ValueError('reloc_size/header width inconsistent')
        raw_relocs = expr.get('relocations')
        if not isinstance(raw_relocs, list):
            raise ValueError('reference relocations missing')
        relocations: List[Dict[str, int]] = []
        counts = [0, 0, 0, 0, 0]
        for row in raw_relocs:
            group = int(row['group'])
            slot = int(row['slot_offset'])
            index = int(row['index'])
            if group < 0 or group > 4:
                raise ValueError('relocation group outside 0..4')
            if slot < 0 or slot + 4 > csz:
                raise ValueError('relocation slot beyond code')
            relocations.append({'group': group, 'slot_offset': slot, 'index': index})
            counts[group] += 1
        cursor = rs + 4
        table_counts: List[int] = []
        table_relocations: List[Dict[str, int]] = []
        for _group in range(5):
            if cursor + 4 > e:
                raise ValueError('group count outside relocation table')
            table_count = u32(data, cursor)
            table_counts.append(table_count)
            cursor += 4
            if cursor + table_count * 8 > e:
                raise ValueError('group %d rows outside relocation table' % _group)
            for _row in range(table_count):
                row_slot = u32(data, cursor)
                row_index = u32(data, cursor + 4)
                if row_slot + 4 > csz:
                    raise ValueError('relocation slot beyond code')
                table_relocations.append({'group': _group,
                                          'slot_offset': row_slot,
                                          'index': row_index})
                cursor += 8
        if table_counts != counts:
            raise ValueError('u32 group counts do not match reference relocations')
        if table_relocations != relocations:
            raise ValueError('u32 relocation rows do not match reference relocations')
        if 24 + 8 * sum(table_counts) != rsz:
            raise ValueError('reloc_size does not equal 24 + 8*relocation_count')
        if cursor != e:
            raise ValueError('relocation table does not close at expression end')
    except Exception as exc:
        return (None, 'STANDALONE_EXPRESSION_INVALID',
                'reference result rejected: %s: %s' % (type(exc).__name__, exc),
                env_end)
    out: Dict[str, Any] = {
        'kind': 'standalone_expression',
        'start': s, 'end': e,
        'code_start': cs, 'code_size': csz,
        'flag_offset': fo, 'compiled_flag': cf,
        'reloc_start': rs, 'reloc_size': rsz,
        'relocations': relocations,
        'relocation_count': len(relocations),
        'group_counts': counts,
        'group_counts_u32': table_counts,
        'code_size_u32': csz,
        'table_size_u32': rsz,
        'magic_hex': data[s:s + 2].hex(),
        'compiled_flag_hex': '%02x' % (cf & 0xFF),
        'raw_len': e - s,
        'raw_sha256': sha_bytes(data[s:e]),
    }
    return (out, None, None, e)


def partition_body(data: bytes, body: int, refs: Dict[str, Any]) -> Dict[str, Any]:
    '''Partition [body, len(data)) by byte syntax with exact coverage.

    No successful record/standalone payload is scanned internally.  A literal
    run stops only at a real 5b byte (not an SJIS trail), NUL, or the body
    limit.  Every byte ends up in exactly one segment; unknown markers and bad
    width tables become explicit degraded segments.
    '''
    limit = len(data)
    if body < 0 or body > limit:
        raise ExportError('body offset outside file: %r' % (body,))
    segments: List[Dict[str, Any]] = []
    records: List[Dict[str, Any]] = []
    standalone: List[Dict[str, Any]] = []
    literals: List[Dict[str, Any]] = []
    terminators: List[Dict[str, Any]] = []
    unknowns: List[Dict[str, Any]] = []
    failures: List[Dict[str, Any]] = []
    reports: List[Dict[str, Any]] = []
    last_record_end = body
    last_structural_end = body

    def add_segment(kind: str, start: int, end: int, **fields: Any) -> Dict[str, Any]:
        if start < body or end <= start or end > limit:
            raise ExportError('internal partition segment invalid: %s [%d,%d)'
                              % (kind, start, end))
        seg: Dict[str, Any] = {'kind': kind, 'start': start, 'end': end,
                               'sha256': sha_bytes(data[start:end])}
        seg.update(fields)
        segments.append(seg)
        return seg

    def add_failure(code: str, start: int, kind: str, reason: str,
                    marker_hex: str, boundary: bool,
                    extra: Optional[Dict[str, Any]] = None) -> None:
        failure: Dict[str, Any] = {
            'code': code, 'offset': start, 'start': start, 'kind': kind,
            'reason': reason, 'marker_hex': marker_hex,
            'boundary': bool(boundary), 'unknown': True,
            'bytes_retained': True,
        }
        if extra:
            failure.update(extra)
        failures.append(failure)
        reports.append({'code': code, 'offset': start, 'severity': 'error',
                        'detail': reason, 'record_start': start,
                        'marker_hex': marker_hex, 'unknown': True,
                        'bytes_retained': True})

    def add_unknown(kind: str, start: int, end: int, code: str, reason: str,
                    marker_hex: str, boundary: bool) -> None:
        add_segment(kind, start, end, reason=reason, unknown_code=code,
                    marker_hex=marker_hex, bytes_retained=True)
        unknowns.append({'kind': kind, 'start': start, 'end': end,
                         'reason': reason, 'unknown_code': code,
                         'marker_hex': marker_hex, 'bytes_retained': True,
                         'sha256': sha_bytes(data[start:end])})
        add_failure(code, start, kind, reason, marker_hex, boundary)

    i = body

    def emit_literal(lit_start: int, lit: Dict[str, Any],
                     continuation: bool = False,
                     leading_marker_hex: Optional[str] = None) -> None:
        nonlocal i
        lit_end = int(lit['end'])
        stop = lit.get('stop')
        if lit_end <= lit_start:
            if stop == 'truncated-lead':
                lead = lit_start
                if lead >= limit:
                    raise ExportError('internal truncated-lead without byte')
                reason = ('SJIS lead byte 0x%02x at offset %d is not followed by '
                          'a complete two-byte unit' % (data[lead], lead))
                add_unknown('truncated_sjis_lead', lead, limit,
                            'LITERAL_TRUNCATED_SJIS_LEAD', reason,
                            '%02x' % data[lead], False)
                i = limit
                return
            raise ExportError('internal literal span invalid [%d,%d)'
                              % (lit_start, lit_end))
        if lit_end > limit:
            raise ExportError('internal literal end outside body')
        literal_payload = dict(lit)
        seg = add_segment('literal', lit_start, lit_end,
                          literal=literal_payload,
                          stop=stop,
                          continuation=bool(continuation),
                          leading_marker_hex=leading_marker_hex,
                          reference=lit.get('reference'))
        literals.append({
            'start': lit_start, 'end': lit_end,
            'stop': stop,
            'payload_hex': lit.get('payload_hex', ''),
            'payload_sha256': lit.get('payload_sha256', ''),
            'unit_count': lit.get('unit_count', 0),
            'text': lit.get('text', ''),
            'decode_status': lit.get('decode_status', 'none'),
            'reference': lit.get('reference'),
            'segment_kind': 'literal',
            'continuation': bool(continuation),
            'leading_marker_hex': leading_marker_hex,
            'sha256': seg['sha256'],
        })
        if stop == 'truncated-lead':
            lead = lit_end
            if lead >= limit:
                raise ExportError('internal truncated-lead without byte')
            reason = ('SJIS lead byte 0x%02x at offset %d is not followed by '
                      'a complete two-byte unit' % (data[lead], lead))
            add_unknown('truncated_sjis_lead', lead, limit,
                        'LITERAL_TRUNCATED_SJIS_LEAD', reason,
                        '%02x' % data[lead], False)
            i = limit
            return
        i = lit_end
        if stop == 'limit':
            reason = ('literal run ended at body limit without a marker or '
                      'NUL terminator; tail is not proven')
            add_failure('LITERAL_TAIL_UNPROVEN', lit_start, 'literal_tail',
                        reason, 'none', False,
                        {'literal_end': lit_end, 'stop': 'limit'})
            seg['tail_unproven'] = True

    while i < limit:
        start = i
        b = data[i]

        if b == 0x00:
            seg = add_segment('terminator', i, i + 1,
                              terminator_byte='00', semantic=True,
                              terminator_kind='nul')
            terminators.append({'start': i, 'end': i + 1,
                                'terminator_byte': '00', 'semantic': True,
                                'sha256': seg['sha256']})
            i += 1
            continue

        if b == 0x5B:
            nxt = data[i + 1] if i + 1 < limit else None

            if nxt == 0x20:
                rec, err = parse_record(data, i)
                if rec is not None and rec.get('end', i) > i and rec.get('end') <= limit:
                    rec = dict(rec)
                    rec['ordinal'] = len(records)
                    records.append(rec)
                    add_segment('record', i, rec['end'],
                                ordinal=rec['ordinal'],
                                opcode=rec.get('opcode'),
                                raw_sha256=rec.get('raw_sha256'),
                                raw_len=rec.get('raw_len'))
                    last_record_end = rec['end']
                    last_structural_end = rec['end']
                    i = rec['end']
                    continue

                reason = err or 'record parser returned no record'
                trusted = bool(start == body or start == last_record_end)
                env_end, env_reason = _claimed_record_extent(data, i, limit)
                if trusted:
                    end_v = env_end if env_end is not None else min(i + 2, limit)
                    if end_v <= i:
                        end_v = min(i + 1, limit)
                    code = ('RECORD_PARSE_ERROR_AT_BODY' if start == body
                            else 'RECORD_PARSE_UNKNOWN')
                    add_unknown('unknown_record', i, end_v, code, reason, '5b20', trusted)
                    failures[-1]['envelope_end'] = env_end
                    failures[-1]['envelope_status'] = env_reason
                    i = end_v
                    continue

                if env_end is not None:
                    code = 'RECORD_PARSE_UNKNOWN'
                    add_unknown('unknown_record', i, env_end, code, reason, '5b20', False)
                    failures[-1]['envelope_end'] = env_end
                    failures[-1]['envelope_status'] = env_reason
                    i = env_end
                    continue

                # An interior [space] with an implausible condition tag is
                # literal text, matching the proven baseline.  A candidate
                # with a coherent tag but truncated/invalid width is explicit
                # unknown, never guessed as text.
                if (env_reason.startswith('unsupported-condition-tag')
                        and i + 6 < limit):
                    lit = literal_run_with_reference(data, i, limit, refs,
                                                     allow_leading_marker=True)
                    emit_literal(i, lit, True, '5b20')
                    continue

                end_v = min(i + 2, limit)
                if env_reason in ('record-end-beyond-body', 'record-length-truncated',
                                  'literal-condition-truncated',
                                  'expression-condition-invalid',
                                  'record-header-truncated',
                                  'array-condition-truncated'):
                    end_v = limit
                if end_v <= i:
                    end_v = min(i + 1, limit)
                code = 'RECORD_PARSE_TRUNCATED'
                add_unknown('unknown_record', i, end_v, code, reason, '5b20', False)
                failures[-1]['envelope_status'] = env_reason
                i = end_v
                continue

            if nxt == 0x73:
                expr, code, reason, env_end = parse_standalone_expression(data, i, limit, refs)
                if expr is not None:
                    expr['ordinal'] = len(standalone)
                    standalone.append(expr)
                    add_segment('standalone_expression', expr['start'], expr['end'],
                                ordinal=expr['ordinal'],
                                compiled_flag=expr['compiled_flag'],
                                code_size=expr['code_size'],
                                reloc_size=expr['reloc_size'],
                                raw_sha256=expr['raw_sha256'],
                                raw_len=expr['raw_len'])
                    last_structural_end = expr['end']
                    i = expr['end']
                    continue
                if env_end is not None and env_end > i:
                    end_v = env_end
                else:
                    # The header cannot bound a safe end.  Retain the remaining
                    # ambiguous bytes as one explicit unknown tail; do not scan
                    # for accidental markers inside a claimed bad table.
                    end_v = limit
                if end_v <= i:
                    end_v = limit
                boundary = bool(i == body or i == last_structural_end)
                add_unknown('unknown_standalone_expression', i, end_v,
                            code or 'STANDALONE_EXPRESSION_INVALID',
                            reason or 'invalid standalone expression',
                            '5b73', boundary)
                failures[-1]['envelope_end'] = env_end
                i = end_v
                continue

            if nxt is None:
                marker_hex = '5b'
                reason = 'lone 0x5b at body limit is not a [space] or [s] marker'
            else:
                marker_hex = '5b%02x' % nxt
                reason = ('0x5b followed by 0x%02x is not a [space] or [s] marker'
                          % nxt)
            add_unknown('unknown_marker', i, i + 1, 'UNKNOWN_MARKER',
                        reason, marker_hex, False)
            i += 1
            continue

        lit = literal_run_with_reference(data, i, limit, refs)
        emit_literal(i, lit)

    cur = body
    for seg in segments:
        if seg['start'] != cur:
            raise ExportError('internal partition gap at %d (expected %d)'
                              % (seg['start'], cur))
        if seg['end'] <= seg['start']:
            raise ExportError('internal empty partition segment')
        cur = seg['end']
    if cur != limit:
        raise ExportError('internal partition tail at %d (expected %d)' % (cur, limit))

    compact: List[Dict[str, Any]] = []
    for seg in segments:
        row: Dict[str, Any] = {'kind': seg['kind'], 'start': seg['start'],
                               'end': seg['end'], 'sha256': seg['sha256']}
        for key in ('ordinal', 'opcode', 'stop', 'compiled_flag', 'code_size',
                    'reloc_size', 'unknown_code', 'reason', 'terminator_byte',
                    'continuation', 'leading_marker_hex', 'tail_unproven'):
            if key in seg:
                row[key] = seg[key]
        compact.append(row)

    islands: List[Dict[str, Any]] = []
    current: List[Dict[str, Any]] = []

    def flush_island() -> None:
        if not current:
            return
        first = current[0]
        last = current[-1]
        literal_runs = [seg['literal'] for seg in current
                        if seg['kind'] == 'literal' and 'literal' in seg]
        islands.append({
            'start': first['start'], 'end': last['end'],
            'kind': ('tail' if last['end'] == limit else 'island'),
            'sha256': sha_bytes(data[first['start']:last['end']]),
            'segments': [{'kind': seg['kind'], 'start': seg['start'],
                          'end': seg['end'], 'sha256': seg['sha256']}
                         for seg in current],
            'literal': literal_runs[0] if literal_runs else None,
            'literal_runs': literal_runs,
            'standalone_ordinals': [seg['ordinal'] for seg in current
                                    if seg['kind'] == 'standalone_expression'
                                    and 'ordinal' in seg],
            'terminator_offsets': [seg['start'] for seg in current
                                   if seg['kind'] == 'terminator'],
            'unknowns': [{'kind': seg['kind'], 'start': seg['start'],
                          'end': seg['end'],
                          'unknown_code': seg.get('unknown_code'),
                          'reason': seg.get('reason')}
                         for seg in current
                         if seg['kind'] not in ('literal', 'standalone_expression',
                                                'terminator')],
        })
        del current[:]

    for seg in segments:
        if seg['kind'] == 'record':
            flush_island()
        else:
            current.append(seg)
    flush_island()

    failures.sort(key=lambda f: (int(f.get('start', 0)),
                                 str(f.get('code', '')),
                                 str(f.get('reason', ''))))
    reports.sort(key=lambda r: (int(r.get('offset', 0)), str(r.get('code', ''))))
    counts = {
        'records': len(records),
        'standalone_expressions': len(standalone),
        'literal_runs': len(literals),
        'terminators': len(terminators),
        'unknown_segments': len(unknowns),
        'segments': len(segments),
        'failures': len(failures),
    }
    return {
        'segments': compact,
        'segment_records': segments,
        'records': records,
        'standalone_expressions': standalone,
        'literals': literals,
        'terminators': terminators,
        'unknown_segments': unknowns,
        'parse_failures': failures,
        'reports': reports,
        'islands': islands,
        'counts': counts,
    }


def try_label_table(data: bytes, limit: int, expected: int) -> Tuple[Optional[Dict[str, Any]], int]:
    if expected == 0:
        return None, 0
    if expected < 0 or expected > 20000:
        return None, 0

    def attempt(head: int) -> Optional[Dict[str, Any]]:
        if head + 12 > limit:
            return None
        count = s32(data, head + 8)
        if count != expected:
            return None
        p = head + 12
        labels: List[Dict[str, Any]] = []
        for _ in range(count):
            if p >= limit:
                return None
            ln = data[p]
            if ln == 0 or p + 1 + ln + 4 > limit:
                return None
            nb = data[p + 1:p + 1 + ln]
            if not nb or nb[-1] != 0 or bytes([0]) in nb[:-1]:
                return None
            name, st = dec_cp932(nb)
            target = u32(data, p + 1 + ln)
            labels.append({'name_hex': nb[:-1].hex(), 'name': name,
                           'decode_status': st, 'target': target,
                           'entry_offset': p, 'entry_len': 1 + ln + 4})
            p += 1 + ln + 4
        return {'kind': 'named', 'head': head, 'count': count, 'start': head, 'end': p,
                'labels': labels}

    heads = list(range(0, max(0, limit - 11), 4))
    candidates: List[Dict[str, Any]] = []
    for h in heads:
        c = attempt(h)
        if c is not None:
            candidates.append(c)
    if not candidates and limit <= 65536:
        for h in range(0, max(0, limit - 11)):
            if h % 4 == 0:
                continue
            c = attempt(h)
            if c is not None:
                candidates.append(c)
    if not candidates:
        return None, 0
    candidates.sort(key=lambda c: (c['head'], -c['count']))
    best = candidates[0]
    best['sha256'] = sha_bytes(data[best['start']:best['end']])
    return best, len(candidates)


def try_numeric_label_table(data: bytes, header: Dict[str, Any], limit: int,
                            expected: int) -> Tuple[Optional[Dict[str, Any]], int]:
    if expected <= 0 or expected > 20000:
        return None, 0

    def attempt(head: int) -> Optional[Dict[str, Any]]:
        if head < 0 or head + 12 > limit:
            return None
        first = u32(data, head + 4)
        table = (head + first + 8) & 0xFFFFFFFF
        if table + 4 > limit:
            return None
        count = s32(data, table)
        if count != expected:
            return None
        entries = table + 4
        end = entries + count * 4
        if end > limit:
            return None
        labels: List[Dict[str, Any]] = []
        for i in range(count):
            off = entries + i * 4
            target = u32(data, off)
            labels.append({'index': i, 'numeric_index': i, 'name': '',
                           'name_hex': '', 'decode_status': 'numeric',
                           'target': target, 'entry_offset': off,
                           'entry_len': 4, 'kind': 'numeric'})
        return {'kind': 'numeric', 'head': head, 'table': table, 'count': count,
                'start': head, 'end': end, 'entries_start': entries,
                'labels': labels, 'sha256': sha_bytes(data[head:end]),
                'target_semantics': 'raw-u32-from-RTOBNumericLabel-layout'}

    candidates: List[Dict[str, Any]] = []
    first = header.get('first')
    if isinstance(first, int):
        for head in (first - 4, first - 8, first, first + 4):
            c = attempt(head)
            if c is not None:
                candidates.append(c)
    if not candidates:
        for head in range(0, max(0, limit - 12)):
            c = attempt(head)
            if c is not None and c['end'] == limit:
                candidates.append(c)
    if not candidates:
        return None, 0
    candidates.sort(key=lambda c: (1 if c['end'] == limit else 0, c['head']), reverse=True)
    return candidates[0], len(candidates)


def _record_failure_candidate(data: bytes, start: int, body: int, last: int) -> bool:
    # Marker-like bytes at a plausible record boundary only. CP932 literal text
    # can contain 0x5b 0x20; an interior pair is not upgraded to a record error
    # unless its condition/length envelope is structurally coherent.
    n = len(data)
    if start < 0 or start + 2 > n or data[start:start + 2] != bytes([0x5B, 0x20]):
        return False
    if start == body or start == last:
        return True
    if start + 12 > n:
        return False
    tag = data[start + 6]
    if tag not in (0, 1, 2, 3):
        return False
    p = start + 7
    if tag == 0:
        p += 4
    elif tag == 2:
        p += 8
    elif tag == 3:
        exp = expression_span(data, p, n)
        if exp is None:
            return False
        p = exp['end']
    if p + 5 > n:
        return False
    length = u32(data, p)
    if length < 5:
        return False
    return p + length <= n


def scan_body(data: bytes, body: int) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    '''Legacy record/gap scanner retained for API compatibility.

    build_bundle now calls partition_body, which does not rescan successful
    record or standalone-expression payloads.  This function is intentionally
    left unchanged so callers that imported the old helper keep working.
    '''
    records: List[Dict[str, Any]] = []
    gaps: List[Dict[str, Any]] = []
    reports: List[Dict[str, Any]] = []
    failures: List[Dict[str, Any]] = []
    n = len(data)
    last = body
    i = body
    marker = bytes([0x5B, 0x20])
    while i < n:
        if data[i:i + 2] == marker:
            rec, err = parse_record(data, i)
            if rec is not None:
                if i > last:
                    gaps.append({'start': last, 'end': i, 'kind': 'island'})
                rec['ordinal'] = len(records)
                records.append(rec)
                last = rec['end']
                i = rec['end']
                continue
            if _record_failure_candidate(data, i, body, last):
                failures.append({
                    'code': ('RECORD_PARSE_ERROR_AT_BODY' if i == body
                             else 'RECORD_PARSE_UNKNOWN'),
                    'offset': i,
                    'start': i,
                    'kind': 'unknown_record',
                    'reason': err or 'record parser returned no record',
                    'marker_hex': '5b20',
                    'boundary': bool(i == body or i == last),
                    'unknown': True,
                    'bytes_retained': True,
                })
        i += 1
    if last < n:
        gaps.append({'start': last, 'end': n,
                     'kind': 'tail' if records else 'island'})
    for failure in failures:
        for gap in gaps:
            if gap['start'] <= failure['start'] < gap['end']:
                gap.setdefault('unknowns', []).append(dict(failure))
                break
    for failure in failures:
        reports.append({
            'code': failure['code'],
            'offset': failure['start'],
            'severity': 'error',
            'detail': failure['reason'],
            'record_start': failure['start'],
            'marker_hex': '5b20',
            'unknown': True,
            'bytes_retained': True,
        })
    return records, gaps, reports


def build_metadata_extra(body: Optional[int], counts: Dict[str, Any],
                         ref_meta: Dict[str, Any], standalone_count: int,
                         unknown_count: int) -> Dict[str, Any]:
    return {
        'schema': 'r-scene-export-metadata-extra/1',
        'partition': {
            'schema': PARTITION_SCHEMA,
            'body_start': body,
            'markers': {'regular': '5b20', 'standalone': '5b73'},
            'sjis_lead_ranges': [[0x81, 0x9F], [0xE0, 0xFC]],
            'sjis_lead_blind_two_bytes': True,
            'nul_semantic': True,
            'regular_payload_rescan': False,
            'counts': counts,
        },
        'depends_on_python_references': ref_meta,
        'standalone_expression_contract': {
            'kind': 'standalone_expression',
            'fields': list(STANDALONE_CONTRACT_FIELDS),
            'relocation_fields': ['group', 'slot_offset', 'index'],
            'player': 'player62',
            'unknown_policy': 'blocked',
            'standalone_count': standalone_count,
        },
        'runtime_helper': {
            'status': 'not_referenced_here',
            'reason': ('the future 62 helper path is added by root in the real probe; '
                       'this exporter must not require a not-yet-existing TJS file'),
            'canonical_core_modified': False,
        },
        'regular_record_numbering': ('ordinal is regular-record only; standalone '
                                     'expressions use a separate ordinal and '
                                     'standalone_count'),
        'unknown_count': unknown_count,
    }


def build_bundle(data: bytes, source_name: str,
                 workspace: Optional[str] = None,
                 inline_reference: Optional[str] = None,
                 literal_reference: Optional[str] = None) -> Dict[str, Any]:
    refs = resolve_reference_modules(workspace, inline_reference, literal_reference)
    ref_meta_bundle = reference_metadata(refs, include_candidates=False)
    header = parse_header(data)
    reports: List[Dict[str, Any]] = []
    if not header['valid']:
        reports.append({'code': 'R_TOB_HEADER_INVALID', 'offset': 0,
                        'severity': 'error', 'detail': '; '.join(header['errors'])})
    body = header.get('body_offset')
    records: List[Dict[str, Any]] = []
    standalone: List[Dict[str, Any]] = []
    literals: List[Dict[str, Any]] = []
    terminators: List[Dict[str, Any]] = []
    unknowns: List[Dict[str, Any]] = []
    islands: List[Dict[str, Any]] = []
    segments: List[Dict[str, Any]] = []
    parse_failures: List[Dict[str, Any]] = []
    partition: Optional[Dict[str, Any]] = None
    label_table = None
    labels: List[Dict[str, Any]] = []
    labels_status = 'unparsed'

    if header['valid'] and isinstance(body, int) and 0 <= body <= len(data):
        partition = partition_body(data, body, refs)
        records = partition['records']
        standalone = partition['standalone_expressions']
        literals = partition['literals']
        terminators = partition['terminators']
        unknowns = partition['unknown_segments']
        islands = partition['islands']
        segments = partition['segments']
        parse_failures = partition['parse_failures']
        reports.extend(partition['reports'])
        if not refs.get('literal', {}).get('loaded'):
            reports.append({
                'code': 'LITERAL_REFERENCE_FALLBACK', 'offset': 0,
                'severity': 'warning',
                'detail': ('lucifen_literal_run_reference.py was not found; '
                           'literal byte classification uses the retained baseline '
                           'scanner and metadata records the fallback'),
            })
        if header['count'] == 0:
            labels_status = 'parsed'
        else:
            numeric, alternatives = try_numeric_label_table(
                data, header, body, int(header['count']))
            if numeric is not None:
                label_table = numeric
                labels = numeric['labels']
                labels_status = 'parsed'
            else:
                label_table, alternatives = try_label_table(data, body, int(header['count']))
                if label_table is not None:
                    labels = label_table['labels']
                    labels_status = 'parsed'
            if labels_status == 'parsed' and alternatives > 1:
                reports.append({'code': 'LABEL_TABLE_AMBIGUOUS', 'offset': label_table['head'],
                                'severity': 'warning', 'detail': '%d candidates' % alternatives})
            if labels_status != 'parsed':
                reports.append({'code': 'LABEL_TABLE_UNPARSED', 'offset': header['second'] or 0,
                                'severity': 'warning',
                                'detail': 'declared count %d; raw prefix preserved' % header['count']})
        if not records:
            reports.append({'code': 'NO_PARSED_RECORDS', 'offset': body,
                            'severity': 'error', 'detail': 'body preserved as opaque bytes'})
    else:
        body = None

    coverage: List[Dict[str, Any]] = []
    if isinstance(body, int) and body >= 0:
        coverage.append({'start': 0, 'end': body, 'kind': 'header',
                         'sha256': sha_bytes(data[:body])})
        for seg in segments:
            coverage.append({'start': seg['start'], 'end': seg['end'],
                             'kind': seg['kind'], 'sha256': seg['sha256']})
    else:
        coverage.append({'start': 0, 'end': len(data), 'kind': 'opaque_source',
                         'sha256': sha_bytes(data)})
    cur = 0
    coverage_ok = True
    for seg in coverage:
        if seg['start'] != cur or seg['end'] < seg['start']:
            coverage_ok = False
        cur = seg['end']
    if cur != len(data):
        coverage_ok = False
    if not coverage_ok:
        raise ExportError('internal coverage partition error')

    parse_failures.sort(key=lambda f: (int(f.get('start', 0)),
                                       str(f.get('code', '')),
                                       str(f.get('reason', ''))))
    reports.sort(key=lambda r: (int(r.get('offset', 0)), str(r.get('code', ''))))
    first_body_kind = segments[0]['kind'] if (isinstance(body, int) and segments) else 'none'
    if isinstance(body, int) and records and first_body_kind != 'record':
        reports.append({'code': 'ENTRY_NOT_RECORD', 'offset': body,
                        'severity': 'warning', 'detail': first_body_kind})
    first_blocker = None
    if not header['valid']:
        first_blocker = 'R_TOB_HEADER_INVALID'
    elif isinstance(body, int) and not records:
        first_blocker = 'NO_PARSED_RECORDS'
    elif isinstance(body, int) and parse_failures:
        first_blocker = parse_failures[0]['code']
    elif isinstance(body, int) and first_body_kind != 'record':
        first_blocker = 'ENTRY_NOT_RECORD'

    structural_complete = bool(header['valid'] and records and not parse_failures
                               and first_body_kind == 'record' and not unknowns)
    if not header['valid']:
        parse_status = 'lossless_opaque'
    elif parse_failures:
        parse_status = ('lossless_partial_unknown' if records
                        else 'lossless_opaque_unknown')
    elif structural_complete:
        parse_status = 'lossless_structural'
    elif records:
        parse_status = 'lossless_partial_structure'
    else:
        parse_status = 'lossless_opaque'

    partition_counts = (partition['counts'] if partition else
                        {'records': 0, 'standalone_expressions': 0,
                         'literal_runs': 0, 'terminators': 0,
                         'unknown_segments': 0, 'segments': 0,
                         'failures': len(parse_failures)})
    standalone_unknown_count = len([
        u for u in unknowns
        if u.get('kind') == 'unknown_standalone_expression'])

    source_sha = sha_bytes(data)
    stem = re.sub('[^0-9A-Za-z_.-]+', '_', os.path.splitext(source_name)[0]) or 'scene'
    bundle_id = '%s-%s' % (stem, source_sha[:12])
    partition_meta = {
        'schema': PARTITION_SCHEMA,
        'mode': ('byte-syntax' if partition is not None else 'opaque-header-invalid'),
        'body_start': body,
        'body_end': len(data),
        'markers': {'regular': '5b20', 'standalone': '5b73'},
        'sjis_lead_ranges': [[0x81, 0x9F], [0xE0, 0xFC]],
        'sjis_lead_blind_two_bytes': True,
        'nul_semantic': True,
        'regular_payload_rescan': False,
        'counts': partition_counts,
    }
    metadata_extra = build_metadata_extra(
        body, partition_counts, ref_meta_bundle, len(standalone), len(parse_failures))
    return {
        'schema': SCHEMA, 'id': bundle_id,
        'abi': {'runtime_param_stride': PARAM_STRIDE, 'kind_word_offset': 0,
                'value_word_offset': 4,
                'evidence': 'RRecordLiveItem returns param_end = dest + 8'},
        'source': {'name': source_name, 'size': len(data), 'sha256': source_sha,
                   'hex': data.hex()},
        'header': header, 'labels_status': labels_status, 'label_table': label_table,
        'labels': labels, 'records': records,
        'record_count': len(records),
        'standalone_expressions': standalone,
        'standalone_count': len(standalone),
        'standalone_unknown_count': standalone_unknown_count,
        'literals': literals, 'literal_count': len(literals),
        'terminators': terminators, 'terminator_count': len(terminators),
        'unknown_segments': unknowns,
        'unknown_segment_count': len(unknowns),
        'segments': segments, 'segment_count': len(segments),
        'islands': islands,
        'coverage': coverage, 'coverage_ok': 1 if coverage_ok else 0,
        'reports': reports, 'report_count': len(reports),
        'parse_failures': parse_failures, 'unknown_count': len(parse_failures),
        'structural_complete': structural_complete,
        'first_structural_blocker': first_blocker,
        'parse_status': parse_status,
        'partition': partition_meta,
        'references': ref_meta_bundle,
        'metadata_extra': metadata_extra,
    }


def tjs_string(s: str) -> str:
    """Serialize one TJS2 string with the shared native literal writer."""
    return _tjs_literal(s)


def build_fragment_bundle(data: bytes, source_name: str, start: int, end: int,
                          entrypoints: Optional[List[int]] = None,
                          workspace: Optional[str] = None,
                          inline_reference: Optional[str] = None,
                          literal_reference: Optional[str] = None) -> Dict[str, Any]:
    """Select whole parsed source segments without relocating or inventing EOF.

    A fragment is a data artifact, not an independently startable scene. All
    nested record/expression offsets retain the original TOB file coordinate
    system. The full source is read for parsing/identity, but only the selected
    bytes and parsed segments are serialized into the returned artifact.
    """
    if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(data):
        raise ExportError('R_FRAGMENT_RANGE_INVALID')
    full = build_bundle(data, source_name, workspace, inline_reference, literal_reference)
    if not full['structural_complete']:
        raise ExportError('R_FRAGMENT_SOURCE_STRUCTURE_UNCLOSED')
    selected = [seg for seg in full['segments'] if seg['end'] > start and seg['start'] < end]
    if not selected or selected[0]['start'] != start or selected[-1]['end'] != end:
        raise ExportError('R_FRAGMENT_SPLITS_SOURCE_SEGMENT')
    cursor = start
    for seg in selected:
        if seg['start'] != cursor or seg['kind'] == 'unknown':
            raise ExportError('R_FRAGMENT_PARTITION_UNCLOSED')
        cursor = seg['end']
    if cursor != end:
        raise ExportError('R_FRAGMENT_PARTITION_UNCLOSED')
    records = [r for r in full['records'] if start <= r['start'] < end]
    standalone = [r for r in full['standalone_expressions'] if start <= r['start'] < end]
    legal_entries = {r['start'] for r in records + standalone}
    entries = [start] if entrypoints is None else list(entrypoints)
    if not entries or len(set(entries)) != len(entries) or any(
            type(p) is not int or p not in legal_entries for p in entries):
        raise ExportError('R_FRAGMENT_ENTRY_NOT_PARSED_CONTROL')
    span = data[start:end]
    return {
        'schema': 'r-scene-source-fragment/1',
        'id': '%s-span-%d-%d-%s' % (
            re.sub('[^0-9A-Za-z_.-]+', '_', os.path.splitext(source_name)[0]),
            start, end, sha_bytes(span)[:12]),
        'source': {k: v for k, v in full['source'].items() if k != 'hex'},
        'source_header_identity': full['header'],
        'offset_space': 'original_TOB_file_bytes',
        'source_span': {'start': start, 'end_exclusive': end,
                        'size': len(span), 'sha256': sha_bytes(span), 'hex': span.hex()},
        'entrypoints': entries,
        'record_count': len(records), 'records': records,
        'standalone_count': len(standalone), 'standalone_expressions': standalone,
        'literals': [r for r in full['literals'] if start <= r['start'] < end],
        'terminators': [r for r in full['terminators'] if start <= r['start'] < end],
        'segments': selected,
        'coverage': [{'start': s['start'], 'end': s['end'], 'kind': s['kind'],
                      'sha256': s['sha256']} for s in selected],
        'coverage_ok': True, 'references': full['references'], 'abi': full['abi'],
        'boundary': {'source_fallthrough': end, 'is_source_eof': end == len(data),
                     'offsets_relocated': False, 'synthetic_return_added': False},
        'runtime_contract': {'independently_startable': False,
            'entry_state': 'requires_source_history_and_caller_binding',
            'continuation': 'requires_actual_source_boundary_binding',
            'state': 'typed_blocked_until_runtime_bridge_is_bound'},
    }


def build_fragment_tjs(fragment: Dict[str, Any]) -> str:
    """Serialize fragment data separately from the normal whole-scene registry."""
    if fragment.get('schema') != 'r-scene-source-fragment/1':
        raise ExportError('R_FRAGMENT_SCHEMA_REQUIRED')
    return ('// selected original TOB data; not a standalone scene or runtime bridge\n'
            'global.RSceneSourceFragmentData = [];\n'
            'global.RSceneSourceFragmentData.push(' + tjs_value(fragment) + ');\n')


def tjs_value(v: Any) -> str:
    """Serialize JSON-shaped bundle data with the shared TJS2 literal writer."""
    return _tjs_literal(v)


def build_bundle_tjs(bundle: Dict[str, Any]) -> str:
    lines = [
        '// generated local data bundle; raw source bytes are hex-encoded',
        'global.RSceneBundleData = [];',
        'global.RSceneBundleData.push(' + tjs_value(bundle) + ');',
        'global.RSceneBundleDataCount = global.RSceneBundleData.count;',
        'global.RSceneBundleSchema = ' + tjs_string(SCHEMA) + ';',
    ]
    return chr(10).join(lines) + chr(10)


def build_launch_tjs(bundle: Dict[str, Any], out: str, canonical_root: str,
                     core_modules: List[str], ui_modules: List[str],
                     canonical_complete: Optional[bool] = None,
                     canonical_status: str = 'unknown',
                     canonical_missing: Optional[List[str]] = None,
                     startable: Optional[bool] = None,
                     startable_reason: str = '') -> str:
    '''Build the TJS launcher without applying Python %-formatting to TJS text.

    TJS dictionary literals start with %[; using % or %% on a whole generated
    line is therefore a syntax hazard. Constants are concatenated into the TJS
    skeleton explicitly so every %[ and %[] below is emitted once.
    '''
    out = out.replace(chr(92), '/')
    canonical_root = canonical_root.replace(chr(92), '/')
    if canonical_complete is None:
        canonical_complete = bool(canonical_root)
    canonical_complete = bool(canonical_complete)
    if canonical_missing is None:
        canonical_missing = []
    canonical_missing = [str(p).replace(chr(92), '/') for p in canonical_missing]
    if startable is None:
        startable = canonical_complete
    startable = bool(startable)
    bundle_id = tjs_string(bundle['id'])
    source_sha = tjs_string(bundle['source']['sha256'])
    memory_kind = tjs_string('memory')
    blocked = tjs_string('BLOCKED')
    ready = tjs_string('READY')
    real_missing = tjs_string('REAL_BACKEND_MISSING')
    empty_tjs = tjs_string('')
    question_tjs = tjs_string('?')
    void_tjs = tjs_string('void')
    undefined_tjs = tjs_string('undefined')
    undefined_cap_tjs = tjs_string('Undefined')
    source_field = tjs_string('source')
    sha_field = tjs_string('sha256')
    id_field = tjs_string('id')
    backend_field = tjs_string('backend')
    info_name = tjs_string('RSceneLaunchInfo')
    bundle_id_field = tjs_string('bundle_id')
    source_sha_field = tjs_string('source_sha256')
    bundle_not_found = tjs_string('BUNDLE_NOT_FOUND')
    bundle_invalid = tjs_string('BUNDLE_INVALID')
    backend_unavailable = tjs_string('BACKEND_UNAVAILABLE')
    player_create_failed = tjs_string('PLAYER_CREATE_FAILED')
    bundle_or_backend_invalid = tjs_string('BUNDLE_OR_BACKEND_INVALID')
    world_create_failed = tjs_string('WORLD_CREATE_FAILED')
    loaded_prefix = tjs_string('[R-SCENE] loaded ')
    sha_prefix = tjs_string(' sha256=')
    no_step = tjs_string('[R-SCENE] no step executed: explicit initial state is required')
    launch_prefix = tjs_string('[R-SCENE] launch ready: ')
    canonical_status_tjs = tjs_string(str(canonical_status))
    canonical_missing_tjs = tjs_value(canonical_missing)
    startable_reason_tjs = tjs_string(str(startable_reason))
    not_startable_prefix = tjs_string('R_SCENE_PACKAGE_NOT_STARTABLE: ')
    generated_order = tjs_value([
        'r_scene_bundle_data.tjs',
        'r_scene_engine_host.tjs',
        'r_scene_source_player.tjs',
    ])
    lines = [
        '// generated launcher; load order: canonical core, existing UI, generated data, host, player',
        'var RSceneLaunchOut = ' + tjs_string(out) + ';',
        'var RSceneLaunchCanonicalRoot = ' + tjs_string(canonical_root) + ';',
        'var RSceneLaunchCoreModules = ' + tjs_value(list(core_modules)) + ';',
        'var RSceneLaunchUiModules = ' + tjs_value(list(ui_modules)) + ';',
        'var RSceneLaunchCanonicalComplete = ' + ('1' if canonical_complete else '0') + ';',
        'var RSceneLaunchCanonicalStatus = ' + canonical_status_tjs + ';',
        'var RSceneLaunchCanonicalMissing = ' + canonical_missing_tjs + ';',
        'var RSceneLaunchStartable = ' + ('1' if startable else '0') + ';',
        'var RSceneLaunchStartableReason = ' + startable_reason_tjs + ';',
        'var RSceneLaunchRealAudioVisual = 0;',
        'var RSceneLaunchHeadlessMemoryBackendIsRealAv = 0;',
        'var RSceneLaunchGeneratedLoadOrder = ' + generated_order + ';',
        'var RSceneLaunchLoaded = [];',
        'function RSceneLaunchIsMissing(v)',
        '{',
        '    var t = typeof v;',
        '    return (t == ' + void_tjs + ' || t == ' + undefined_tjs + ' || t == ' + undefined_cap_tjs + ' || v === null);',
        '}',
        'function RSceneLaunchGlobal(name)',
        '{',
        '    try { return global[name]; } catch(e) { return void; }',
        '}',
        'function RSceneLaunchField(obj, name)',
        '{',
        '    if(RSceneLaunchIsMissing(obj)) return void;',
        '    try { return obj[name]; } catch(e) { return void; }',
        '}',
        'function RSceneLaunchExecStorage(path)',
        '{',
        '    Scripts.execStorage(path);',
        '    RSceneLaunchLoaded.push(path);',
        '}',
        'global.RSceneLaunchInfo = %[bundle_id:' + bundle_id + ', source_sha256:' + source_sha + ', canonical_root:RSceneLaunchCanonicalRoot, canonical_complete:RSceneLaunchCanonicalComplete, canonical_status:RSceneLaunchCanonicalStatus, canonical_missing:RSceneLaunchCanonicalMissing, startable:RSceneLaunchStartable, startable_reason:RSceneLaunchStartableReason, real_audio_visual:RSceneLaunchRealAudioVisual, headless_memory_backend_is_real_av:RSceneLaunchHeadlessMemoryBackendIsRealAv, load_order:RSceneLaunchGeneratedLoadOrder, loaded:RSceneLaunchLoaded];',
        'if(RSceneLaunchStartable != 1 || RSceneLaunchCanonicalComplete != 1)',
        '{',
        '    throw new Exception(' + not_startable_prefix + ' + RSceneLaunchStartableReason);',
        '}',
        'var _rsi;',
        'if(RSceneLaunchCanonicalRoot != ' + empty_tjs + ')',
        '{',
        '    for(_rsi = 0; _rsi < RSceneLaunchCoreModules.count; _rsi++)',
        '        RSceneLaunchExecStorage(RSceneLaunchCanonicalRoot + ' + tjs_string('/') + ' + RSceneLaunchCoreModules[_rsi]);',
        '}',
        'for(_rsi = 0; _rsi < RSceneLaunchUiModules.count; _rsi++)',
        '    RSceneLaunchExecStorage(RSceneLaunchUiModules[_rsi]);',
        'for(_rsi = 0; _rsi < RSceneLaunchGeneratedLoadOrder.count; _rsi++)',
        '    RSceneLaunchExecStorage(RSceneLaunchOut + ' + tjs_string('/') + ' + RSceneLaunchGeneratedLoadOrder[_rsi]);',
        'function RSceneHeadlessProbe()',
        '{',
        '    var b = void;',
        '    try { b = RScenePlayerGetBundle(' + bundle_id + '); } catch(e) { return %[ok:0, status:' + blocked + ', first_missing:' + bundle_not_found + ', detail:' + empty_tjs + ' + e]; }',
        '    var source = RSceneLaunchField(b, ' + source_field + ');',
        '    if(RSceneLaunchIsMissing(b) || RSceneLaunchIsMissing(source))',
        '        return %[ok:0, status:' + blocked + ', first_missing:' + bundle_invalid + '];',
        '    var backend = void;',
        '    try { backend = RSceneEngineHostMakeBackend(' + memory_kind + ', %[fixture_only:1]); } catch(e2) { return %[ok:0, status:' + blocked + ', first_missing:' + backend_unavailable + ', detail:' + empty_tjs + ' + e2]; }',
        '    var state = void;',
        '    try { state = RScenePlayerCreate(b, backend, %[]); } catch(e3) { return %[ok:0, status:' + blocked + ', first_missing:' + player_create_failed + ', detail:' + empty_tjs + ' + e3]; }',
        '    var bsha = RSceneLaunchField(source, ' + sha_field + ');',
        '    var bid = RSceneLaunchField(b, ' + id_field + ');',
        '    if(RSceneLaunchIsMissing(bsha)) bsha = ' + empty_tjs + '; else bsha = ' + empty_tjs + ' + bsha;',
        '    if(RSceneLaunchIsMissing(bid)) bid = ' + empty_tjs + '; else bid = ' + empty_tjs + ' + bid;',
        '    Debug.message(' + loaded_prefix + ' + bid + ' + sha_prefix + ' + bsha);',
        '    Debug.message(' + no_step + ');',
        '    return %[ok:1, bundle:bid, state:state, initial_state_required:1, real_audio_visual:0, headless_memory_backend:1];',
        '}',
        'function RSceneLaunchReal(bundleId, initialState, options)',
        '{',
        '    var rb = void;',
        '    try { rb = RSceneEngineHostAttachReal(options); } catch(e) { return %[ok:0, status:' + blocked + ', first_missing:' + real_missing + ', detail:' + empty_tjs + ' + e]; }',
        '    if(RSceneLaunchIsMissing(rb) || RSceneLaunchIsMissing(rb.ok) || rb.ok != 1)',
        '        return %[ok:0, status:' + blocked + ', first_missing:' + real_missing + ', missing:(RSceneLaunchIsMissing(rb) ? [] : rb.missing)];',
        '    var b = void;',
        '    try { b = RScenePlayerGetBundle(bundleId); } catch(e2) { return %[ok:0, status:' + blocked + ', first_missing:' + bundle_not_found + ', detail:' + empty_tjs + ' + e2]; }',
        '    var source = RSceneLaunchField(b, ' + source_field + ');',
        '    var backend = RSceneLaunchField(rb, ' + backend_field + ');',
        '    if(RSceneLaunchIsMissing(b) || RSceneLaunchIsMissing(source) || RSceneLaunchIsMissing(backend))',
        '        return %[ok:0, status:' + blocked + ', first_missing:' + bundle_or_backend_invalid + '];',
        '    var state = void;',
        '    try { state = RScenePlayerCreate(b, backend, %[]); } catch(e3) { return %[ok:0, status:' + blocked + ', first_missing:' + player_create_failed + ', detail:' + empty_tjs + ' + e3]; }',
        '    var world = void;',
        '    try { world = RScenePlayerCreateWorld(state, initialState); } catch(e4) { return %[ok:0, status:' + blocked + ', first_missing:' + world_create_failed + ', detail:' + empty_tjs + ' + e4]; }',
        '    return %[ok:1, status:' + ready + ', state:state, world:world, backend:backend];',
        '}',
        'function RSceneLaunchAnnounce()',
        '{',
        '    var info = RSceneLaunchGlobal(' + info_name + ');',
        '    var bid = RSceneLaunchField(info, ' + bundle_id_field + ');',
        '    var sha = RSceneLaunchField(info, ' + source_sha_field + ');',
        '    if(RSceneLaunchIsMissing(bid)) bid = ' + question_tjs + '; else bid = ' + empty_tjs + ' + bid;',
        '    if(RSceneLaunchIsMissing(sha)) sha = ' + question_tjs + '; else sha = ' + empty_tjs + ' + sha;',
        '    Debug.message(' + launch_prefix + ' + bid + ' + sha_prefix + ' + sha);',
        '}',
        'RSceneLaunchAnnounce();',
    ]
    return chr(10).join(lines) + chr(10)


def build_synthetic_bundle() -> Dict[str, Any]:
    raw = bytes.fromhex('5b20ffffffff01060000000100')
    synthetic_segments = [{'kind': 'record', 'start': 0, 'end': 13,
                           'sha256': sha_bytes(raw), 'ordinal': 0,
                           'opcode': 0xFFFFFFFF}]
    synthetic_counts = {'records': 1, 'standalone_expressions': 0,
                        'literal_runs': 0, 'terminators': 0,
                        'unknown_segments': 0, 'segments': 1, 'failures': 0}
    return {
        'schema': SCHEMA, 'id': 'synthetic-unknown-opcode',
        'abi': {'runtime_param_stride': PARAM_STRIDE},
        'source': {'name': 'synthetic-unknown.tob', 'size': len(raw),
                   'sha256': sha_bytes(raw), 'hex': raw.hex()},
        'header': {'valid': True, 'format': 'SYNTH', 'body_offset': 0,
                   'second': 0, 'count': 0, 'length': 0, 'aux_offset': None,
                   'magic': 0, 'errors': []},
        'labels_status': 'parsed', 'label_table': None, 'labels': [],
        'records': [{
            'ordinal': 0, 'start': 0, 'end': 13, 'opcode': 0xFFFFFFFF,
            'condition_tag': 1, 'condition_status': 'complete', 'condition_value': 1,
            'length_cursor': 7, 'length': 6, 'param_cursor': 12, 'param_count': 1,
            'param_end': 13, 'param_stride': PARAM_STRIDE, 'next_cursor': 13,
            'parse_status': 'complete', 'raw_len': 13, 'raw_sha256': sha_bytes(raw),
            'items': [{'tag': 0, 'selector': -1, 'kind': 'empty', 'flags': 0,
                       'value': 0, 'data_hex': '', 'data_size': 0, 'text': '',
                       'decode_status': 'none', 'raw_hex': '00'}],
        }],
        'record_count': 1,
        'standalone_expressions': [], 'standalone_count': 0,
        'standalone_unknown_count': 0,
        'literals': [], 'literal_count': 0,
        'terminators': [], 'terminator_count': 0,
        'unknown_segments': [], 'unknown_segment_count': 0,
        'segments': synthetic_segments, 'segment_count': 1,
        'islands': [],
        'coverage': [{'start': 0, 'end': 13, 'kind': 'record',
                      'sha256': sha_bytes(raw)}],
        'coverage_ok': 1, 'reports': [], 'report_count': 0,
        'parse_failures': [], 'unknown_count': 0, 'structural_complete': True,
        'first_structural_blocker': None, 'parse_status': 'synthetic_fixture',
        'partition': {'schema': PARTITION_SCHEMA, 'mode': 'synthetic',
                      'body_start': 0, 'body_end': 13, 'counts': synthetic_counts},
        'references': {'inline': {'loaded': False, 'status': 'synthetic'},
                       'literal': {'loaded': False, 'status': 'synthetic'}},
        'metadata_extra': {'schema': 'r-scene-export-metadata-extra/1',
                           'synthetic': True,
                           'standalone_expression_contract': {
                               'kind': 'standalone_expression',
                               'fields': list(STANDALONE_CONTRACT_FIELDS),
                               'relocation_fields': ['group', 'slot_offset', 'index'],
                               'player': 'player62',
                               'unknown_policy': 'blocked'}},
    }


def build_synthetic_init() -> Dict[str, Any]:
    return {
        'entry': 0x100000, 'source_load_base': 0x100000, 'ctx': 0x200000,
        'memory': [{'base': 0x200000, 'size': 0x100, 'writable': 1,
                    'hex': '00' * 0x100}],
        'scratch': [0x200040, 0x200080], 'native_handlers': [],
        'arrays': [], 'banks': [], 'expression_relocs': [],
        'native_invoke': None, 'expr_cursor_addr': None, 'vm_max_steps': 32,
        'origin': 'synthetic_fixture', 'source_sha256': '',
        'include_source_region': 1,
    }


def build_fixture_tjs(bundle: Dict[str, Any]) -> str:
    synth = build_synthetic_bundle()
    init = build_synthetic_init()
    code = r'''// generated local verifier fixture; synthetic bytes only in this file
// Protocol: C0_BEGIN, C0_CASE per case, C0_DONE, C0_VERDICT; fullscene=false.
var RSceneFixtureNonce = 'source';
var RSceneFixtureCaseIds = @@CASES@@;
var RSceneFixtureSeen = [];
var RSceneFixtureCaseTotal = 0;
var RSceneFixtureCaseEmitted = 0;
var RSceneFixtureCasePassed = 0;
var RSceneFixtureSyntheticTotal = 0;
var RSceneFixtureSyntheticPassed = 0;
var RSceneFixtureRealTotal = 0;
var RSceneFixtureRealPassed = 0;
var RSceneFixtureVerdictDone = 0;
var RSceneFixtureFatal = 0;
var RSceneFixtureFullScene = 0;

function RSceneFixtureIsMissing(v)
{
    var t = typeof v;
    return (t == 'void' || t == 'undefined' || t == 'Undefined' || v === null);
}

function RSceneFixtureGlobal(name)
{
    try { return global[name]; } catch(e) { return void; }
}

function RSceneFixtureField(obj, name)
{
    if(RSceneFixtureIsMissing(obj)) return void;
    try { return obj[name]; } catch(e) { return void; }
}

function RSceneFixtureSeenHas(id)
{
    for(var i = 0; i < RSceneFixtureSeen.count; i++)
    {
        if(('' + RSceneFixtureSeen[i]) == ('' + id)) return 1;
    }
    return 0;
}

function RSceneFixtureBegin()
{
    RSceneFixtureSeen = [];
    RSceneFixtureCaseTotal = RSceneFixtureCaseIds.count;
    RSceneFixtureCaseEmitted = 0;
    RSceneFixtureCasePassed = 0;
    RSceneFixtureSyntheticTotal = 0;
    RSceneFixtureSyntheticPassed = 0;
    RSceneFixtureRealTotal = 0;
    RSceneFixtureRealPassed = 0;
    RSceneFixtureVerdictDone = 0;
    RSceneFixtureFatal = 0;
    Debug.message('C0_BEGIN ' + RSceneFixtureNonce);
    Debug.message('C0_META ' + RSceneFixtureNonce + ' total=' + RSceneFixtureCaseTotal + ' synthetic_selfcheck=' + (RSceneFixtureCaseTotal - 1) + ' real_gate=1 fullscene=false');
}

function RSceneFixtureEmit(id, ok, detail)
{
    if(RSceneFixtureSeenHas(id) != 0) return 0;
    RSceneFixtureSeen.push('' + id);
    var pass = (ok == 1) ? 1 : 0;
    var isReal = (('' + id) == 'real_scene_full_run') ? 1 : 0;
    RSceneFixtureCaseEmitted = RSceneFixtureCaseEmitted + 1;
    RSceneFixtureCasePassed = RSceneFixtureCasePassed + pass;
    if(isReal == 1)
    {
        RSceneFixtureRealTotal = RSceneFixtureRealTotal + 1;
        RSceneFixtureRealPassed = RSceneFixtureRealPassed + pass;
    }
    else
    {
        RSceneFixtureSyntheticTotal = RSceneFixtureSyntheticTotal + 1;
        RSceneFixtureSyntheticPassed = RSceneFixtureSyntheticPassed + pass;
    }
    var kind = 'synthetic_selfcheck';
    if(isReal == 1) kind = 'real_gate';
    var s = 'C0_CASE ' + RSceneFixtureNonce + ' ' + id;
    if(pass == 1) s = s + ' PASS'; else s = s + ' FAIL';
    if(!RSceneFixtureIsMissing(detail) && ('' + detail) != '') s = s + ' ' + ('' + detail);
    s = s + ' kind=' + kind + ' fullscene=false';
    Debug.message(s);
    return pass;
}

function RSceneFixtureEnsureAllCases()
{
    for(var i = 0; i < RSceneFixtureCaseIds.count; i++)
    {
        var id = RSceneFixtureCaseIds[i];
        if(RSceneFixtureSeenHas(id) == 0) RSceneFixtureEmit(id, 0, 'NOT_REACHED');
    }
}

function RSceneFixtureVerdict()
{
    if(RSceneFixtureVerdictDone == 1) return;
    RSceneFixtureVerdictDone = 1;
    RSceneFixtureEnsureAllCases();
    var total = RSceneFixtureCaseIds.count;
    var overall = 0;
    if(RSceneFixtureCaseEmitted == total && RSceneFixtureCasePassed == total && RSceneFixtureSyntheticTotal == (total - 1) && RSceneFixtureSyntheticPassed == (total - 1) && RSceneFixtureRealTotal == 1 && RSceneFixtureRealPassed == 1 && RSceneFixtureFatal == 0 && RSceneFixtureFullScene == 0) overall = 1;
    var verdict = 'FAIL';
    if(overall == 1) verdict = 'PASS';
    Debug.message('C0_DONE ' + RSceneFixtureNonce);
    Debug.message('C0_SELFCHECK_RESULT ' + RSceneFixtureNonce + ' passed=' + RSceneFixtureSyntheticPassed + ' total=' + (total - 1) + ' fullscene=false');
    Debug.message('C0_REAL_GATE_RESULT ' + RSceneFixtureNonce + ' passed=' + RSceneFixtureRealPassed + ' total=1 fullscene=false');
    Debug.message('C0_VERDICT ' + RSceneFixtureNonce + ' ' + verdict + ' ' + RSceneFixtureCasePassed + '/' + total);
}

function RSceneFixtureReportHas(b, code)
{
    if(RSceneFixtureIsMissing(b) || RSceneFixtureIsMissing(b.reports)
     || RSceneFixtureIsMissing(b.reports.count)) return 0;
    for(var i = 0; i < b.reports.count; i++)
    {
        var r = b.reports[i];
        if(!RSceneFixtureIsMissing(r) && !RSceneFixtureIsMissing(r.code)
         && ('' + r.code) == code) return 1;
    }
    return 0;
}

function RSceneFixtureCoverageOk(b)
{
    var source = RSceneFixtureField(b, 'source');
    var coverage = RSceneFixtureField(b, 'coverage');
    if(RSceneFixtureIsMissing(source) || RSceneFixtureIsMissing(source.size)
     || RSceneFixtureIsMissing(coverage) || RSceneFixtureIsMissing(coverage.count)) return 0;
    var cur = 0;
    for(var i = 0; i < coverage.count; i++)
    {
        var s = coverage[i];
        if(RSceneFixtureIsMissing(s) || RSceneFixtureIsMissing(s.start)
         || RSceneFixtureIsMissing(s.end)) return 0;
        if((0 + s.start) != cur || (0 + s.end) < (0 + s.start)) return 0;
        cur = 0 + s.end;
    }
    return (cur == (0 + source.size)) ? 1 : 0;
}

function RSceneFixtureRecordRangesOk(b)
{
    var source = RSceneFixtureField(b, 'source');
    var records = RSceneFixtureField(b, 'records');
    var count = RSceneFixtureField(b, 'record_count');
    if(RSceneFixtureIsMissing(source) || RSceneFixtureIsMissing(source.size)
     || RSceneFixtureIsMissing(records) || RSceneFixtureIsMissing(records.count)
     || RSceneFixtureIsMissing(count)) return 0;
    if((0 + count) != records.count) return 0;
    if(records.count == 0) return RSceneFixtureReportHas(b, 'NO_PARSED_RECORDS');
    for(var i = 0; i < records.count; i++)
    {
        var r = records[i];
        if(RSceneFixtureIsMissing(r)) return 0;
        if(RSceneFixtureIsMissing(r.start) || RSceneFixtureIsMissing(r.end)
         || RSceneFixtureIsMissing(r.next_cursor) || RSceneFixtureIsMissing(r.param_stride)) return 0;
        if((0 + r.start) < 0 || (0 + r.end) <= (0 + r.start)) return 0;
        if((0 + r.end) > (0 + source.size)) return 0;
        if((0 + r.next_cursor) < (0 + r.start)) return 0;
        if((0 + r.param_stride) != 8) return 0;
    }
    return 1;
}

function RSceneFixtureSyntheticBundle()
{
    return @@SYNTH@@;
}

function RSceneFixtureSyntheticInit()
{
    return @@INIT@@;
}

function RSceneFixtureBadInit()
{
    var x = RSceneFixtureSyntheticInit();
    x.memory = [ %[base:2097152, size:2, writable:1, hex:'00'] ];
    x.origin = 'synthetic_fixture';
    return x;
}

function RSceneFixtureRealFullRun(b)
{
    var firstMissing = 'INITIAL_STATE_REQUIRED';
    var init = RSceneFixtureGlobal('RSceneRealInitialState');
    if(RSceneFixtureIsMissing(b))
    {
        RSceneFixtureEmit('real_scene_full_run', 0, 'BLOCKED first_missing=BUNDLE_MISSING');
        return 0;
    }
    if(RSceneFixtureIsMissing(init))
    {
        RSceneFixtureEmit('real_scene_full_run', 0,
            'BLOCKED first_missing=' + firstMissing + ' required=entry,source_load_base,ctx,memory');
        return 0;
    }
    var origin = RSceneFixtureIsMissing(init.origin) ? '' : ('' + init.origin);
    if(origin == 'synthetic_fixture' || origin == 'synthetic')
    {
        RSceneFixtureEmit('real_scene_full_run', 0,
            'BLOCKED first_missing=REAL_INITIAL_STATE_REQUIRED synthetic-origin-rejected');
        return 0;
    }
    var attach = RSceneFixtureGlobal('RSceneEngineHostAttachReal');
    var create = RSceneFixtureGlobal('RScenePlayerCreate');
    var makeWorld = RSceneFixtureGlobal('RScenePlayerCreateWorld');
    var run = RSceneFixtureGlobal('RScenePlayerRun');
    if(RSceneFixtureIsMissing(attach) || RSceneFixtureIsMissing(create)
     || RSceneFixtureIsMissing(makeWorld) || RSceneFixtureIsMissing(run))
    {
        RSceneFixtureEmit('real_scene_full_run', 0,
            'BLOCKED first_missing=RUNTIME_API_MISSING');
        return 0;
    }
    var opts = RSceneFixtureIsMissing(init.backend_options) ? %[] : init.backend_options;
    var rb = void;
    try { rb = attach(opts); }
    catch(e) { RSceneFixtureEmit('real_scene_full_run', 0,
        'BLOCKED first_missing=REAL_BACKEND_EXCEPTION detail=' + RSceneFixtureEmitText(e)); return 0; }
    if(RSceneFixtureIsMissing(rb) || RSceneFixtureIsMissing(rb.ok) || rb.ok != 1)
    {
        RSceneFixtureEmit('real_scene_full_run', 0,
            'BLOCKED first_missing=REAL_BACKEND_MISSING');
        return 0;
    }
    var backend = RSceneFixtureField(rb, 'backend');
    if(RSceneFixtureIsMissing(backend))
    {
        RSceneFixtureEmit('real_scene_full_run', 0,
            'BLOCKED first_missing=REAL_BACKEND_MISSING');
        return 0;
    }
    var state = create(b, backend, %[]);
    var world = makeWorld(state, init);
    var budget = RSceneFixtureIsMissing(init.max_steps) ? 100000 : (0 + init.max_steps);
    var st = void;
    try { st = run(state, budget); }
    catch(e2) { RSceneFixtureEmit('real_scene_full_run', 0,
        'BLOCKED first_missing=RUN_EXCEPTION detail=' + RSceneFixtureEmitText(e2)); return 0; }
    if(RSceneFixtureIsMissing(st))
    {
        RSceneFixtureEmit('real_scene_full_run', 0, 'BLOCKED first_missing=STATUS_MISSING');
        return 0;
    }
    var term = RSceneFixtureIsMissing(st.terminal) ? '' : ('' + st.terminal);
    if(term == 'waiting')
    {
        var token = 'unknown';
        var pending = RSceneFixtureField(st, 'pending_wait');
        var tok = RSceneFixtureField(pending, 'token');
        if(!RSceneFixtureIsMissing(tok)) token = '' + tok;
        RSceneFixtureEmit('real_scene_full_run', 0,
            'BLOCKED first_missing=USER_OR_TIMER_WAIT token=' + token);
        return 0;
    }
    if(term == 'blocked')
    {
        var firstBlock = RSceneFixtureField(st, 'first_block');
        var fb = RSceneFixtureField(firstBlock, 'code');
        if(RSceneFixtureIsMissing(fb)) fb = 'UNKNOWN'; else fb = '' + fb;
        RSceneFixtureEmit('real_scene_full_run', 0, 'BLOCKED first_missing=' + fb);
        return 0;
    }
    var completed = RSceneFixtureIsMissing(st.completed) ? -1 : (0 + st.completed);
    var full = RSceneFixtureIsMissing(st.full_scene_complete) ? -1 : (0 + st.full_scene_complete);
    if(term != 'complete' || completed != 1 || full != 1)
    {
        RSceneFixtureEmit('real_scene_full_run', 0,
            'FAIL first_missing=NATURAL_EOF_OR_REAL_BACKEND terminal=' + term);
        return 0;
    }
    var calls = 0;
    var realAv = 0;
    var callCount = RSceneFixtureField(backend, 'call_count');
    var realFlag = RSceneFixtureField(backend, 'real_audio_visual');
    if(!RSceneFixtureIsMissing(callCount)) calls = 0 + callCount;
    if(!RSceneFixtureIsMissing(realFlag)) realAv = 0 + realFlag;
    if(calls <= 0 || realAv != 1)
    {
        RSceneFixtureEmit('real_scene_full_run', 0,
            'FAIL first_missing=REAL_AUDIO_VISUAL calls=' + calls);
        return 0;
    }
    RSceneFixtureEmit('real_scene_full_run', 1, 'terminal=complete calls=' + calls);
    return 1;
}

function RSceneFixtureEmitText(e)
{
    if(RSceneFixtureIsMissing(e)) return '';
    var m = RSceneFixtureField(e, 'message');
    if(!RSceneFixtureIsMissing(m)) return '' + m;
    return '' + e;
}

function RSceneFixtureRunCases(nonce)
{
    if(RSceneFixtureIsMissing(nonce) || ('' + nonce) == '') RSceneFixtureNonce = 'source';
    else RSceneFixtureNonce = '' + nonce;

    var bd = RSceneFixtureGlobal('RSceneBundleData');
    var b = void;
    if(!RSceneFixtureIsMissing(bd) && !RSceneFixtureIsMissing(bd.count) && bd.count > 0) b = bd[0];
    var create = RSceneFixtureGlobal('RScenePlayerCreate');
    var makeWorld = RSceneFixtureGlobal('RScenePlayerCreateWorld');
    var step = RSceneFixtureGlobal('RScenePlayerStep');
    var run = RSceneFixtureGlobal('RScenePlayerRun');
    var requestWait = RSceneFixtureGlobal('RScenePlayerRequestWait');
    var resumeWait = RSceneFixtureGlobal('RScenePlayerResumeWait');
    var status = RSceneFixtureGlobal('RScenePlayerStatus');
    var makeBackend = RSceneFixtureGlobal('RSceneEngineHostMakeBackend');
    var missingApi = [];
    if(RSceneFixtureIsMissing(create)) missingApi.push('RScenePlayerCreate');
    if(RSceneFixtureIsMissing(makeWorld)) missingApi.push('RScenePlayerCreateWorld');
    if(RSceneFixtureIsMissing(step)) missingApi.push('RScenePlayerStep');
    if(RSceneFixtureIsMissing(run)) missingApi.push('RScenePlayerRun');
    if(RSceneFixtureIsMissing(requestWait)) missingApi.push('RScenePlayerRequestWait');
    if(RSceneFixtureIsMissing(resumeWait)) missingApi.push('RScenePlayerResumeWait');
    if(RSceneFixtureIsMissing(status)) missingApi.push('RScenePlayerStatus');
    if(RSceneFixtureIsMissing(makeBackend)) missingApi.push('RSceneEngineHostMakeBackend');
    if(missingApi.count > 0)
    {
        for(var ci = 0; ci < RSceneFixtureCaseIds.count; ci++)
            RSceneFixtureEmit(RSceneFixtureCaseIds[ci], 0, 'RUNTIME_API_MISSING:' + missingApi[0]);
        return 0;
    }

    var identityOk = 0;
    var identityDetail = 'bundle-missing';
    var source = RSceneFixtureField(b, 'source');
    if(!RSceneFixtureIsMissing(source))
    {
        var sourceSize = RSceneFixtureField(source, 'size');
        var sourceHex = RSceneFixtureField(source, 'hex');
        var sourceSha = RSceneFixtureField(source, 'sha256');
        if(RSceneFixtureIsMissing(sourceSize)) sourceSize = 0; else sourceSize = 0 + sourceSize;
        if(RSceneFixtureIsMissing(sourceHex)) sourceHex = ''; else sourceHex = '' + sourceHex;
        if(!RSceneFixtureIsMissing(sourceSha)) identityDetail = '' + sourceSha;
        else identityDetail = 'sha256-missing';
        if(sourceSize > 0 && sourceHex.length == sourceSize * 2) identityOk = 1;
    }
    RSceneFixtureEmit('bundle_source_hex_identity', identityOk, identityDetail);

    var hok = 0;
    var hdetail = 'opaque';
    var header = RSceneFixtureField(b, 'header');
    if(!RSceneFixtureIsMissing(header))
    {
        var valid = RSceneFixtureField(header, 'valid');
        var fmt = RSceneFixtureField(header, 'format');
        if(!RSceneFixtureIsMissing(valid) && (0 + valid) == 1) hok = 1;
        if(!RSceneFixtureIsMissing(fmt)) hdetail = 'format=' + fmt;
    }
    if(RSceneFixtureReportHas(b, 'R_TOB_HEADER_INVALID')) hok = 1;
    RSceneFixtureEmit('bundle_header_struct_or_report', hok, hdetail);

    RSceneFixtureEmit('bundle_coverage_contiguous', RSceneFixtureCoverageOk(b), 'coverage-accounted');
    var recDetail = 'missing';
    var recordCount = RSceneFixtureField(b, 'record_count');
    if(!RSceneFixtureIsMissing(recordCount)) recDetail = 'records=' + recordCount;
    RSceneFixtureEmit('bundle_records_ranges_or_report', RSceneFixtureRecordRangesOk(b), recDetail);

    var labelsStatus = 'missing';
    var labelsValue = RSceneFixtureField(b, 'labels_status');
    if(!RSceneFixtureIsMissing(labelsValue)) labelsStatus = '' + labelsValue;
    var lok = (labelsStatus == 'parsed') ? 1 : 0;
    if(RSceneFixtureReportHas(b, 'LABEL_TABLE_UNPARSED')) lok = 1;
    RSceneFixtureEmit('bundle_labels_status_or_report', lok, labelsStatus);

    var rok = 0;
    var reportsDetail = 'missing';
    var reports = RSceneFixtureField(b, 'reports');
    var reportCount = RSceneFixtureField(b, 'report_count');
    if(!RSceneFixtureIsMissing(reportCount)) reportsDetail = 'reports=' + reportCount;
    if(!RSceneFixtureIsMissing(reports) && !RSceneFixtureIsMissing(reports.count)
     && !RSceneFixtureIsMissing(reportCount) && (0 + reportCount) == reports.count) rok = 1;
    RSceneFixtureEmit('bundle_reports_consistent', rok, reportsDetail);

    if(RSceneFixtureIsMissing(b))
    {
        for(var ci2 = 6; ci2 <= 11; ci2++)
            RSceneFixtureEmit(RSceneFixtureCaseIds[ci2], 0, 'bundle-missing');
        RSceneFixtureRealFullRun(b);
        return 0;
    }

    var backend = makeBackend('memory', %[fixture_only:1]);
    var s1 = create(b, backend, %[]);
    var w1 = makeWorld(s1, void);
    var st1 = step(s1, w1.id);
    var ok1 = 0;
    if(!RSceneFixtureIsMissing(st1) && !RSceneFixtureIsMissing(st1.terminal)
     && ('' + st1.terminal) == 'blocked'
     && !RSceneFixtureIsMissing(st1.completed) && (0 + st1.completed) != 1
     && !RSceneFixtureIsMissing(st1.first_block)
     && !RSceneFixtureIsMissing(st1.first_block.code)
     && ('' + st1.first_block.code) == 'INITIAL_STATE_REQUIRED') ok1 = 1;
    RSceneFixtureEmit('player_initial_state_required', ok1, 'explicit init required');

    var sb = RSceneFixtureSyntheticBundle();
    var si = RSceneFixtureSyntheticInit();
    var s2 = create(sb, backend, %[]);
    var w2 = makeWorld(s2, si);
    var st2 = step(s2, w2.id);
    var ok2 = 0;
    if(!RSceneFixtureIsMissing(st2) && !RSceneFixtureIsMissing(st2.terminal)
     && ('' + st2.terminal) == 'blocked'
     && !RSceneFixtureIsMissing(st2.first_block)
     && !RSceneFixtureIsMissing(st2.first_block.code)
     && ('' + st2.first_block.code) == 'UNSUPPORTED_OPCODE'
     && !RSceneFixtureIsMissing(st2.first_block.opcode)
     && (0 + st2.first_block.opcode) == 4294967295) ok2 = 1;
    RSceneFixtureEmit('player_unknown_opcode_blocker', ok2, 'opaque op preserved');

    var s3 = create(sb, makeBackend('memory', %[fixture_only:1]), %[]);
    var w3 = makeWorld(s3, RSceneFixtureSyntheticInit());
    var token = requestWait(s3, w3.id, 0, 'fixture-text');
    var sw1 = status(s3, w3.id);
    var okayWait = 0;
    if(!RSceneFixtureIsMissing(token) && !RSceneFixtureIsMissing(sw1)
     && !RSceneFixtureIsMissing(sw1.terminal) && ('' + sw1.terminal) == 'waiting'
     && !RSceneFixtureIsMissing(sw1.waiting) && (0 + sw1.waiting) == 1) okayWait = 1;
    var resumed = resumeWait(s3, w3.id, token, 1);
    var sw2 = status(s3, w3.id);
    if(okayWait == 1 && resumed != 1) okayWait = 0;
    if(!RSceneFixtureIsMissing(sw2) && !RSceneFixtureIsMissing(sw2.terminal)
     && ('' + sw2.terminal) != 'ready') okayWait = 0;
    if(!RSceneFixtureIsMissing(sw2) && !RSceneFixtureIsMissing(sw2.waiting)
     && (0 + sw2.waiting) == 1) okayWait = 0;
    var waitDetail = 'token-missing';
    if(!RSceneFixtureIsMissing(token)) waitDetail = 'token=' + token;
    RSceneFixtureEmit('player_wait_resume_token', okayWait, waitDetail);

    var s4 = create(sb, makeBackend('memory', %[fixture_only:1]), %[]);
    var wi = makeWorld(s4, RSceneFixtureSyntheticInit());
    var wu = makeWorld(s4, void);
    var wbad = makeWorld(s4, RSceneFixtureBadInit());
    var stbad = step(s4, wbad.id);
    var sti = step(s4, wi.id);
    var stu = step(s4, wu.id);
    var iso = 0;
    if(!RSceneFixtureIsMissing(sti) && !RSceneFixtureIsMissing(stu)
     && !RSceneFixtureIsMissing(stbad)
     && !RSceneFixtureIsMissing(sti.steps) && (0 + sti.steps) == 1
     && !RSceneFixtureIsMissing(stu.steps) && (0 + stu.steps) == 0
     && !RSceneFixtureIsMissing(sti.exec_depth) && (0 + sti.exec_depth) == 0
     && !RSceneFixtureIsMissing(stu.exec_depth) && (0 + stu.exec_depth) == 0
     && !RSceneFixtureIsMissing(stbad.exec_depth) && (0 + stbad.exec_depth) == 0
     && !RSceneFixtureIsMissing(sti.first_block) && !RSceneFixtureIsMissing(stu.first_block)
     && !RSceneFixtureIsMissing(sti.first_block.code) && !RSceneFixtureIsMissing(stu.first_block.code)
     && ('' + sti.first_block.code) != ('' + stu.first_block.code)
     && !RSceneFixtureIsMissing(stbad.first_block)
     && !RSceneFixtureIsMissing(stbad.first_block.code)
     && ('' + stbad.first_block.code) == 'INITIAL_STATE_INVALID') iso = 1;
    RSceneFixtureEmit('player_world_state_isolation', iso, 'per-world cursor/block/step/exec-depth');

    var s5 = create(sb, makeBackend('memory', %[fixture_only:1]), %[]);
    var w5 = makeWorld(s5, RSceneFixtureSyntheticInit());
    var run5 = run(s5, 1);
    var bound = 0;
    if(!RSceneFixtureIsMissing(run5) && !RSceneFixtureIsMissing(run5.steps)
     && (0 + run5.steps) <= 1
     && !RSceneFixtureIsMissing(run5.completed) && (0 + run5.completed) != 1) bound = 1;
    RSceneFixtureEmit('player_bounded_run', bound, 'budget=1');

    var s6 = create(b, backend, %[]);
    var w6 = makeWorld(s6, void);
    var st6 = step(s6, w6.id);
    var notClaimed = 0;
    if(!RSceneFixtureIsMissing(st6) && !RSceneFixtureIsMissing(st6.completed)
     && (0 + st6.completed) != 1
     && !RSceneFixtureIsMissing(st6.full_scene_complete)
     && (0 + st6.full_scene_complete) != 1) notClaimed = 1;
    RSceneFixtureEmit('real_scene_not_claimed_complete', notClaimed, 'no state means no completion claim');

    RSceneFixtureRealFullRun(b);
    return 1;
}

function RSceneSourceFixtureMain(nonce)
{
    if(RSceneFixtureIsMissing(nonce) || ('' + nonce) == '') RSceneFixtureNonce = 'source';
    else RSceneFixtureNonce = '' + nonce;
    RSceneFixtureBegin();
    var result = 0;
    try
    {
        result = RSceneFixtureRunCases(nonce);
    }
    catch(e)
    {
        RSceneFixtureFatal = 1;
        Debug.message('C0_EXCEPTION ' + RSceneFixtureNonce + ' ' + RSceneFixtureEmitText(e));
        result = 0;
    }
    RSceneFixtureVerdict();
    return result;
}

function RNIFixtureMain()
{
    var n = RSceneFixtureGlobal('RNI_Nonce');
    return RSceneSourceFixtureMain(n);
}
'''
    return (code.replace('@@CASES@@', tjs_value(CASE_IDS))
                .replace('@@SYNTH@@', tjs_value(synth))
                .replace('@@INIT@@', tjs_value(init)))


def _check_generated_tjs(label: str, text_value: str) -> str:
    if '%%' in text_value:
        raise ExportError(label + ' contains a literal double-percent; that is invalid TJS')
    for match in re.finditer(r'(^|[^A-Za-z0-9_])var[ ]+([A-Za-z_][A-Za-z0-9_]*)', text_value, re.M):
        word = match.group(2)
        if word in TJS_RESERVED_WORDS:
            raise ExportError(label + ' declares TJS reserved word: var ' + word)
    if label == 'source_fixture.tjs':
        for token in ('C0_BEGIN ', 'C0_CASE ', 'C0_VERDICT ', 'fullscene=false'):
            if token not in text_value:
                raise ExportError(label + ' lacks protocol token: ' + token)
    return text_value


def write_bytes(path: str, data: bytes) -> None:
    with open(path, 'wb') as f:
        f.write(data)


def write_text(path: str, text_value: str) -> None:
    with open(path, 'wb') as f:
        f.write(text_value.encode('utf-8'))


def write_json(path: str, obj: Any) -> None:
    write_text(path, json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + chr(10))


def inside(path: str, root: str) -> bool:
    a = os.path.normcase(os.path.abspath(path))
    b = os.path.normcase(os.path.abspath(root))
    try:
        return os.path.commonpath([a, b]) == b
    except ValueError:
        return False


def default_canonical_path(workspace: str) -> str:
    return os.path.abspath(os.path.join(workspace, DEFAULT_CANONICAL_REL))


def inspect_canonical_root(root: Optional[str]) -> Tuple[bool, List[str], List[Dict[str, str]]]:
    if not root:
        return False, [], [{'name': '<root>', 'path': '', 'issue': 'not-supplied'}]
    root_abs = os.path.abspath(root)
    if not os.path.isdir(root_abs):
        return False, [], [{'name': '<root>', 'path': _slash(root_abs),
                            'issue': 'not-a-directory'}]
    missing: List[str] = []
    issues: List[Dict[str, str]] = []
    for name in CORE_MODULES:
        path = os.path.join(root_abs, name)
        if not os.path.isfile(path):
            issue = 'missing' if not os.path.exists(path) else 'not-a-regular-file'
            missing.append(name)
            issues.append({'name': name, 'path': _slash(path), 'issue': issue})
            continue
        try:
            with open(path, 'rb') as f:
                content = f.read()
        except OSError as exc:
            missing.append(name)
            issues.append({'name': name, 'path': _slash(path),
                           'issue': 'unreadable: %s' % exc})
            continue
        if not content:
            missing.append(name)
            issues.append({'name': name, 'path': _slash(path), 'issue': 'empty'})
    return (not missing), missing, issues


def resolve_canonical_root(workspace: str, cli_root: Optional[str], require: bool) -> Tuple[Optional[str], bool, List[str], List[Dict[str, str]], str, str]:
    if cli_root:
        root = os.path.abspath(cli_root)
        resolution = 'explicit'
        if not os.path.isdir(root):
            raise ExportError('canonical root not found: %s' % _slash(root))
    elif require:
        candidate = default_canonical_path(workspace)
        if os.path.isdir(candidate):
            root = candidate
            resolution = 'auto_workspace'
        else:
            raise ExportError(
                '--require-canonical requires --canonical-root; auto-discovery failed for %s. '
                'Pass --canonical-root pointing at the complete canonical R module directory, '
                'or use --workspace at the project root that contains %s.'
                % (_slash(candidate), DEFAULT_CANONICAL_REL.replace(chr(92), '/')))
    else:
        return None, False, [], [], 'not_requested', 'none'
    complete, missing, issues = inspect_canonical_root(root)
    if require and not complete:
        lines = ['--require-canonical: canonical root incomplete: %s' % _slash(root),
                 'missing/unreadable canonical modules (absolute paths):']
        for issue in issues:
            lines.append('  %s [%s]' % (issue['path'], issue['issue']))
        raise ExportError(chr(10).join(lines))
    status = 'complete' if complete else 'incomplete'
    return root, complete, missing, issues, status, resolution


def ensure_fresh(out: str) -> None:
    if os.path.exists(out):
        if not os.path.isdir(out):
            raise ExportError('--out exists and is not a directory')
        if os.listdir(out):
            raise ExportError('--out must be fresh (non-empty directory exists)')
    else:
        os.makedirs(out, exist_ok=False)


def require_marker(path: str, marker: str, role: str) -> None:
    with open(path, 'rb') as f:
        text_value = f.read().decode('utf-8', errors='replace')
    if marker not in text_value:
        raise ExportError('%s lacks required marker %r: %s' % (role, marker, path))


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description='lossless R TOB source bundle exporter')
    ap.add_argument('--source', required=True, help='real R .tob, read-only')
    ap.add_argument('--out', required=True, help='fresh output directory')
    ap.add_argument('--workspace', required=True, help='workspace root that must contain --out')
    ap.add_argument('--runtime-script', default=None,
                    help='actual selected player TJS; copied to out/r_scene_source_player.tjs')
    ap.add_argument('--host-script', default=None,
                    help='actual selected host TJS; copied to out/r_scene_engine_host.tjs')
    ap.add_argument('--canonical-root', default=None)
    ap.add_argument('--require-canonical', action='store_true')
    ap.add_argument('--ui-module', action='append', default=[])
    ap.add_argument('--inline-reference', default=None,
                    help='optional lucifen_inline_expression_reference.py path')
    ap.add_argument('--literal-reference', default=None,
                    help='optional lucifen_literal_run_reference.py path')
    ap.add_argument('--json', action='store_true', help='print machine summary JSON')
    args = ap.parse_args(argv)

    try:
        source = os.path.abspath(args.source)
        out = os.path.abspath(args.out)
        workspace = os.path.abspath(args.workspace)
        if not os.path.isfile(source):
            raise ExportError('source file not found: %s' % source)
        if not os.path.isdir(workspace):
            raise ExportError('workspace directory not found: %s' % workspace)
        if not inside(out, workspace):
            raise ExportError('--out must be inside --workspace')
        if inside(source, out):
            raise ExportError('source must not be inside output')
        here = os.path.dirname(os.path.abspath(__file__))
        runtime = os.path.abspath(args.runtime_script or os.path.join(here, 'r_scene_source_player.tjs'))
        host = os.path.abspath(args.host_script or os.path.join(here, 'r_scene_engine_host.tjs'))
        if not os.path.isfile(runtime):
            raise ExportError('runtime script not found: %s' % runtime)
        if not os.path.isfile(host):
            raise ExportError('host script not found: %s' % host)
        require_marker(runtime, 'function RScenePlayerCreate', 'runtime')
        require_marker(host, 'function RSceneEngineHostMakeBackend', 'host')

        (canonical_root, canonical_complete, missing_modules,
         canonical_issues, canonical_status, canonical_resolution) = resolve_canonical_root(
            workspace, args.canonical_root, args.require_canonical)
        canonical_missing_paths = [issue['path'] for issue in canonical_issues]
        if canonical_complete:
            startable_reason = ('canonical core complete; explicit initial state is still '
                                'required for real scene execution')
        elif canonical_status == 'not_requested':
            startable_reason = 'CANONICAL_ROOT_NOT_REQUESTED'
        elif canonical_status == 'incomplete':
            startable_reason = 'CANONICAL_ROOT_INCOMPLETE'
        else:
            startable_reason = 'CANONICAL_ROOT_UNAVAILABLE'
        startable = bool(canonical_complete)

        ui_modules: List[str] = []
        for p in args.ui_module:
            q = os.path.abspath(p)
            if not os.path.isfile(q):
                raise ExportError('ui module not found: %s' % q)
            ui_modules.append(q.replace(chr(92), '/'))

        st0 = os.stat(source)
        with open(source, 'rb') as f:
            data = f.read()
        st1 = os.stat(source)
        if st0.st_size != st1.st_size or st0.st_mtime_ns != st1.st_mtime_ns:
            raise ExportError('source changed while being read')
        if len(data) != st1.st_size:
            raise ExportError('short read')
        source_sha = sha_bytes(data)
        source_name = os.path.basename(source)

        # Build every TJS/JSON payload before creating output, so a formatting
        # mistake cannot leave a half-written successful export behind.
        bundle = build_bundle(data, source_name, workspace=workspace,
                              inline_reference=args.inline_reference,
                              literal_reference=args.literal_reference)
        refs_full = resolve_reference_modules(workspace, args.inline_reference,
                                              args.literal_reference)
        ref_meta_full = reference_metadata(refs_full, include_candidates=True)
        data_tjs = build_bundle_tjs(bundle)
        fixture_tjs = _check_generated_tjs('source_fixture.tjs', build_fixture_tjs(bundle))
        launch_tjs = _check_generated_tjs(
            'launch_headless.tjs',
            build_launch_tjs(bundle, out, canonical_root or '', CORE_MODULES, ui_modules,
                             canonical_complete=canonical_complete,
                             canonical_status=canonical_status,
                             canonical_missing=canonical_missing_paths,
                             startable=startable,
                             startable_reason=startable_reason))

        ensure_fresh(out)
        os.makedirs(os.path.join(out, 'source'), exist_ok=True)
        copied_source = os.path.join(out, 'source', source_name)
        write_bytes(copied_source, data)
        if sha_file(copied_source) != source_sha:
            raise ExportError('copied source identity mismatch')

        write_text(os.path.join(out, 'r_scene_bundle_data.tjs'), data_tjs)
        write_text(os.path.join(out, 'source_fixture.tjs'), fixture_tjs)
        write_text(os.path.join(out, 'launch_headless.tjs'), launch_tjs)
        write_json(os.path.join(out, 'case_ids.json'), CASE_IDS)
        write_json(os.path.join(out, 'records.json'),
                   {'bundle_id': bundle['id'], 'source_sha256': source_sha,
                    'record_count': bundle['record_count'], 'records': bundle['records'],
                    'standalone_count': bundle['standalone_count'],
                    'standalone_unknown_count': bundle['standalone_unknown_count'],
                    'unknown_segment_count': bundle['unknown_segment_count'],
                    'parse_status': bundle['parse_status'],
                    'structural_complete': bundle['structural_complete'],
                    'parse_failures': bundle['parse_failures']})
        write_json(os.path.join(out, 'labels.json'),
                   {'bundle_id': bundle['id'], 'labels_status': bundle['labels_status'],
                    'label_table': bundle['label_table'], 'labels': bundle['labels']})
        write_json(os.path.join(out, 'coverage.json'),
                   {'bundle_id': bundle['id'], 'source_size': len(data),
                    'coverage_ok': bundle['coverage_ok'], 'coverage': bundle['coverage']})
        write_json(os.path.join(out, 'standalone_expressions.json'),
                   {'schema': STANDALONE_SCHEMA,
                    'bundle_id': bundle['id'], 'source_sha256': source_sha,
                    'standalone_count': bundle['standalone_count'],
                    'standalone_unknown_count': bundle['standalone_unknown_count'],
                    'reference_dependencies': ref_meta_full,
                    'standalone_expressions': bundle['standalone_expressions']})
        write_json(os.path.join(out, 'partition.json'),
                   {'schema': PARTITION_SCHEMA,
                    'bundle_id': bundle['id'], 'source_sha256': source_sha,
                    'body_offset': bundle['header'].get('body_offset'),
                    'segments': bundle['segments'],
                    'counts': bundle['partition']['counts'],
                    'coverage': bundle['coverage'],
                    'coverage_ok': bundle['coverage_ok'],
                    'references': ref_meta_full})
        gate_first_missing = ('INITIAL_STATE_REQUIRED'
                              if bundle['structural_complete']
                              else (bundle['first_structural_blocker']
                                    or 'STRUCTURAL_PARSE_INCOMPLETE'))
        gate_reason = ('no real initial state was supplied to the exporter or fixture'
                       if bundle['structural_complete']
                       else 'structural parse incomplete: %s' % gate_first_missing)
        gate = {
            'schema': 'r-scene-real-full-run-gate/1',
            'case_id': 'real_scene_full_run',
            'status': 'BLOCKED',
            'first_missing': gate_first_missing,
            'required': ['entry or entry_offset', 'source_load_base', 'ctx', 'memory'],
            'pass_requires': ['non-synthetic initial state', 'source_sha256 match',
                              'real UI/audio backend', 'natural EOF',
                              'full_scene_complete=1', 'real backend call_count > 0'],
            'not_substituted_by': ['real_scene_not_claimed_complete', 'synthetic_fixture'],
            'source_sha256': source_sha, 'bundle_id': bundle['id'],
            'structural_complete': bundle['structural_complete'],
            'parse_status': bundle['parse_status'],
            'first_structural_blocker': bundle['first_structural_blocker'],
            'unknown_count': bundle['unknown_count'],
            'unknown_segment_count': bundle['unknown_segment_count'],
            'standalone_count': bundle['standalone_count'],
            'standalone_unknown_count': bundle['standalone_unknown_count'],
            'parse_failures': bundle['parse_failures'],
            'references': ref_meta_full,
            'canonical_complete': canonical_complete,
            'canonical_status': canonical_status,
            'startable': startable,
            'synthetic_selfcheck_is_real_gate': False,
            'fullscene': False,
            'synthetic_selfcheck_cases': 12,
            'real_gate_cases': 1,
            'fixture_protocol': ['C0_BEGIN', 'C0_CASE', 'C0_VERDICT'],
            'reason': gate_reason,
        }
        write_json(os.path.join(out, 'real_scene_full_run_gate.json'), gate)
        shutil.copyfile(runtime, os.path.join(out, 'r_scene_source_player.tjs'))
        shutil.copyfile(host, os.path.join(out, 'r_scene_engine_host.tjs'))

        file_roles = [
            (copied_source, 'source.image'),
            (os.path.join(out, 'r_scene_bundle_data.tjs'), 'runtime.data'),
            (os.path.join(out, 'source_fixture.tjs'), 'verifier.fixture'),
            (os.path.join(out, 'launch_headless.tjs'), 'runtime.launch'),
            (os.path.join(out, 'case_ids.json'), 'verifier.case_ids'),
            (os.path.join(out, 'records.json'), 'audit.records'),
            (os.path.join(out, 'labels.json'), 'audit.labels'),
            (os.path.join(out, 'coverage.json'), 'audit.coverage'),
            (os.path.join(out, 'standalone_expressions.json'), 'audit.standalone_expressions'),
            (os.path.join(out, 'partition.json'), 'audit.partition'),
            (os.path.join(out, 'real_scene_full_run_gate.json'), 'verifier.real_full_run_gate'),
            (os.path.join(out, 'r_scene_source_player.tjs'), 'runtime.player'),
            (os.path.join(out, 'r_scene_engine_host.tjs'), 'runtime.host'),
        ]
        files = []
        for path, role in file_roles:
            files.append({'path': os.path.relpath(path, out).replace(chr(92), '/'),
                          'role': role, 'size': os.path.getsize(path), 'sha256': sha_file(path)})
        manifest_metadata_extra = build_metadata_extra(
            bundle['header'].get('body_offset'), bundle['partition']['counts'],
            ref_meta_full, bundle['standalone_count'], bundle['unknown_count'])
        manifest = {
            'schema': MANIFEST_SCHEMA,
            'generated_at': _dt.datetime.now(_dt.timezone.utc).isoformat(),
            'generator': {'name': os.path.basename(__file__), 'sha256': sha_file(os.path.abspath(__file__))},
            'source': {'name': source_name, 'size': len(data), 'sha256': source_sha,
                       'mtime_ns': st1.st_mtime_ns, 'read_only_observed': True},
            'workspace': workspace, 'out': out, 'bundle_id': bundle['id'],
            'parse': {'header': bundle['header'], 'parse_status': bundle['parse_status'],
                      'record_count': bundle['record_count'], 'labels_status': bundle['labels_status'],
                      'label_table_kind': (bundle['label_table'] or {}).get('kind'),
                      'report_count': bundle['report_count'],
                      'parse_failures': bundle['parse_failures'],
                      'unknown_count': bundle['unknown_count'],
                      'unknown_segment_count': bundle['unknown_segment_count'],
                      'standalone_count': bundle['standalone_count'],
                      'standalone_unknown_count': bundle['standalone_unknown_count'],
                      'literal_count': bundle['literal_count'],
                      'terminator_count': bundle['terminator_count'],
                      'segment_count': bundle['segment_count'],
                      'partition_counts': bundle['partition']['counts'],
                      'references': ref_meta_full,
                      'structural_complete': bundle['structural_complete'],
                      'first_structural_blocker': bundle['first_structural_blocker'],
                      'coverage_ok': bundle['coverage_ok'],
                      'source_bytes_accounted': len(data), 'param_stride': PARAM_STRIDE},
            'runtime': {'player_script': 'r_scene_source_player.tjs',
                        'host_script': 'r_scene_engine_host.tjs',
                        'data_script': 'r_scene_bundle_data.tjs',
                        'fixture_script': 'source_fixture.tjs',
                        'launch_script': 'launch_headless.tjs',
                        'player_source': _slash(runtime),
                        'host_source': _slash(host),
                        'player_selection': 'cli' if args.runtime_script else 'default',
                        'host_selection': 'cli' if args.host_script else 'default',
                        'player_source_sha256': sha_file(runtime),
                        'host_source_sha256': sha_file(host),
                        'generated_load_order': ['r_scene_bundle_data.tjs',
                                                 'r_scene_engine_host.tjs',
                                                 'r_scene_source_player.tjs'],
                        'canonical_load_order': CORE_MODULES,
                        'load_order': ['r_scene_bundle_data.tjs',
                                       'r_scene_engine_host.tjs',
                                       'r_scene_source_player.tjs'],
                        'ui_modules': ui_modules,
                        'initial_state_required': True,
                        'fixture_is_not_real_scene_acceptance': True,
                        'fixture_protocol': ['C0_BEGIN', 'C0_CASE', 'C0_VERDICT'],
                        'synthetic_selfcheck_cases': 12,
                        'real_gate_cases': 1,
                        'standalone_expressions_field': 'standalone_expressions',
                        'standalone_contract': {
                            'kind': 'standalone_expression',
                            'fields': list(STANDALONE_CONTRACT_FIELDS),
                            'relocation_fields': ['group', 'slot_offset', 'index'],
                            'player': 'player62',
                            'unknown_policy': 'blocked'},
                        'fullscene': False},
            'canonical_root': _slash(canonical_root) if canonical_root else None,
            'canonical_complete': canonical_complete,
            'canonical_status': canonical_status,
            'canonical_resolution': canonical_resolution,
            'canonical_required': bool(args.require_canonical),
            'canonical_missing_modules': missing_modules,
            'canonical_missing_paths': canonical_missing_paths,
            'canonical_issues': canonical_issues,
            'canonical_core_order': CORE_MODULES,
            'startable': startable,
            'startable_reason': startable_reason,
            'references': ref_meta_full,
            'metadata_extra': manifest_metadata_extra,
            'case_ids': CASE_IDS, 'files': files,
            'acceptance': {
                'lossless_byte_coverage': bool(bundle['coverage_ok']),
                'byte_partition_contiguous': bool(bundle['coverage_ok']),
                'labels_parsed': bundle['labels_status'] == 'parsed',
                'structural_parse_complete': bundle['structural_complete'],
                'standalone_expressions_parsed': bundle['standalone_unknown_count'] == 0,
                'standalone_count': bundle['standalone_count'],
                'unknown_segment_count': bundle['unknown_segment_count'],
                'unknown_policy': 'blocked',
                'executable_complete': False,
                'startable': startable,
                'startable_reason': startable_reason,
                'canonical_complete': canonical_complete,
                'canonical_status': canonical_status,
                'real_audio_visual': False,
                'headless_memory_backend_is_real_av': False,
                'explicit_initial_state_required': True,
                'synthetic_selfcheck_is_real_gate': False,
                'real_scene_full_run': 'BLOCKED',
                'real_scene_first_missing': gate_first_missing,
                'fixture_synthetic_only': True,
                'real_scene_not_claimed_complete_is_not_acceptance': True,
                'fullscene': False,
                'synthetic_selfcheck_cases': 12,
                'real_gate_cases': 1,
                'completion_reason': 'exporter does not execute; runtime must reach natural EOF with explicit real state and real UI/audio',
            },
        }
        write_json(os.path.join(out, 'manifest.json'), manifest)

        degraded = ((not bundle['structural_complete'])
                    or (bundle['labels_status'] != 'parsed')
                    or (bundle['first_structural_blocker'] is not None)
                    or bool(bundle['parse_failures']))
        summary = {'ok': True, 'degraded': bool(degraded),
                   'package_degraded': bool(not startable),
                   'startable': bool(startable),
                   'startable_reason': startable_reason,
                   'canonical_root': _slash(canonical_root) if canonical_root else '',
                   'canonical_complete': canonical_complete,
                   'canonical_status': canonical_status,
                   'canonical_resolution': canonical_resolution,
                   'canonical_missing_modules': missing_modules,
                   'canonical_missing_paths': canonical_missing_paths,
                   'out': out, 'bundle_id': bundle['id'], 'source_sha256': source_sha,
                   'record_count': bundle['record_count'],
                   'standalone_count': bundle['standalone_count'],
                   'standalone_unknown_count': bundle['standalone_unknown_count'],
                   'literal_count': bundle['literal_count'],
                   'terminator_count': bundle['terminator_count'],
                   'unknown_segment_count': bundle['unknown_segment_count'],
                   'labels_status': bundle['labels_status'],
                   'coverage_ok': bool(bundle['coverage_ok']), 'reports': bundle['report_count'],
                   'parse_status': bundle['parse_status'],
                   'structural_complete': bundle['structural_complete'],
                   'unknown_count': bundle['unknown_count'],
                   'first_structural_blocker': bundle['first_structural_blocker'],
                   'real_scene_full_run': 'BLOCKED', 'fullscene': False}
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
        else:
            print('[scene-bundle] out=%s' % out)
            print('[scene-bundle] source sha256=%s bytes=%d' % (source_sha, len(data)))
            print('[scene-bundle] header=%s parse=%s structural=%s records=%d standalone=%d literals=%d terminators=%d unknown_segments=%d labels=%s coverage_ok=%s reports=%d unknown=%d'
                  % (bundle['header']['format'] or 'invalid', bundle['parse_status'],
                     bundle['structural_complete'], bundle['record_count'],
                     bundle['standalone_count'], bundle['literal_count'],
                     bundle['terminator_count'], bundle['unknown_segment_count'],
                     bundle['labels_status'], bundle['coverage_ok'], bundle['report_count'],
                     bundle['unknown_count']))
            print('[scene-bundle] canonical=%s status=%s complete=%s startable=%s'
                  % (_slash(canonical_root) if canonical_root else '', canonical_status,
                     canonical_complete, startable))
            if missing_modules:
                print('[scene-bundle][warn] canonical modules missing: %s' % ','.join(missing_modules))
            if not startable:
                print('[scene-bundle][warn] package is NOT startable: %s' % startable_reason)
            if degraded:
                print('[scene-bundle][warn] bundle is lossless but structurally degraded; execution must block, not claim success')
        return 3 if degraded else 0
    except ExportError as e:
        print('[scene-bundle][FATAL] %s' % e, file=sys.stderr)
        return 2
    except Exception as e:
        print('[scene-bundle][FATAL] %s: %s' % (type(e).__name__, e), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
