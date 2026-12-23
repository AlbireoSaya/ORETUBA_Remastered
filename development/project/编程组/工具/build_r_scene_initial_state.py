#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''Build a sparse observed_partial initial state for the 52 R scene player.

This builder explicitly follows the actual D173 ledger and capture schema.
It does not use a generic breadth-first key search as a substitute.

Key closure rules fixed in this revision:
  * low opcodes below 12 legitimately have high_calls=[] because they do not
    call the high handler.  Such records are retained as control records.
  * the bootstrap record is the first closed high-opcode record in natural
    capture-volume order.  It must have at least one high_call and a real
    captured pre/post closure.  A later record is never selected to bypass a
    failure in that first high record.
  * a high-opcode record with no high_call remains an explicit unresolved
    error/unknown; it is not converted into a fabricated handler call.
  * legal capture-log rotation is supported.  Ledger ref/return_ref and high
    calls may be in different events-NNNN.jsonl volumes.  Volume order is the
    natural numeric suffix order.  Line numbers reset per volume.  Every event
    retains its actual volume/line provenance.  Same-volume line inversion,
    cross-volume inversion, missing volumes, seq regression and identity
    conflicts are explicit failures; no guessing or relaxation is performed.
  * the ledger pair_status enum paired and the raw high-post pair_status enum
    matched are distinct collector protocols.  matched is accepted only after
    run/pid/tid/call_id/seq/parse-id/record_ctx closure checks.
  * initial_state.json exposes one canonical ledger view at initial.ledger and
    reuses the same view in observed.ledger and observations.ledger.

Inputs are opened read-only.  Capture volumes are streamed; this module never
loads a whole 384MB log or copies original text/script/asset content.  No game,
network, whole log copy, original text, original script, or original asset
content is used or emitted here.
'''
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = 'r-scene-observed-partial-initial-state/1'
MANIFEST_SCHEMA = 'r-scene-observed-partial-manifest/1'
LEDGER_VIEW_SCHEMA = 'r-scene-observed-partial-ledger-view/1'
TJS_SCHEMA = 'r-scene-sparse-initial-memory/1'
RUNTIME_PARAM_STRIDE = 8
CAPTURE_ROW_STRIDE = 12
HIGH_OPCODE_MIN = 12
LEDGER_PAIR_STATUS = 'paired'
CAPTURE_HIGH_POST_PAIR_STATUSES = ('matched', 'paired')
HEX64 = re.compile(r'^[0-9a-f]{64}$')
VOLUME_NAME_RE = re.compile(r'^events-(\d+)\.jsonl$', re.IGNORECASE)
HIGH_CAPTURE_KINDS = ('record_high_commit_pre', 'record_high_commit_post')
LF = chr(10)
SQ = chr(39)
BS = chr(92)

PROBE_CASE_IDS = [
    'r53_sparse_unknown_guard',
    'r53_sparse_write_then_read',
    'r53_probe_entry_coordinate',
    'r53_probe_world_observed_partial',
    'r53_probe_first_command_attempt',
    'r53_probe_status_truthful',
    'r53_probe_real_scene_not_falsely_complete',
]


class BuildError(Exception):
    def __init__(self, code: str, detail: str = ''):
        super().__init__(code + ((': ' + detail) if detail else ''))
        self.code = code
        self.detail = detail


def fail(code: str, detail: str = '') -> None:
    raise BuildError(code, detail)


def require_dict(value: Any, context: str) -> Dict[str, Any]:
    if not isinstance(value, dict):
        fail('SCHEMA_OBJECT_REQUIRED', context)
    return value


def require_list(value: Any, context: str) -> List[Any]:
    if not isinstance(value, list):
        fail('SCHEMA_ARRAY_REQUIRED', context)
    return value


def require_str(value: Any, context: str, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and value == ''):
        fail('SCHEMA_STRING_REQUIRED', context)
    return value


def require_int(value: Any, context: str, minimum: Optional[int] = None,
                maximum: Optional[int] = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        fail('SCHEMA_INTEGER_REQUIRED', context)
    if minimum is not None and value < minimum:
        fail('SCHEMA_INTEGER_RANGE', context + '=' + str(value))
    if maximum is not None and value > maximum:
        fail('SCHEMA_INTEGER_RANGE', context + '=' + str(value))
    return value


def optional_int(value: Any, context: str) -> Optional[int]:
    if value is None:
        return None
    return require_int(value, context)


def require_hex64(value: Any, context: str) -> str:
    text = require_str(value, context).strip().lower()
    if not HEX64.fullmatch(text):
        fail('SCHEMA_SHA256_REQUIRED', context)
    return text


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        while True:
            block = handle.read(1048576)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def read_bytes_stable(path: str) -> Tuple[bytes, str, int]:
    before = os.stat(path)
    with open(path, 'rb') as handle:
        data = handle.read()
    after = os.stat(path)
    if (before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns
            or len(data) != after.st_size):
        fail('INPUT_CHANGED_WHILE_READING', path)
    return data, sha256_bytes(data), after.st_size


def read_json_stable(path: str) -> Tuple[Any, str, int]:
    data, digest, size = read_bytes_stable(path)
    try:
        obj = json.loads(data.decode('utf-8-sig'))
    except Exception as exc:
        fail('JSON_INPUT_INVALID', path + ': ' + str(exc))
    return obj, digest, size


def inside(path: str, root: str) -> bool:
    a = os.path.normcase(os.path.abspath(path))
    b = os.path.normcase(os.path.abspath(root))
    try:
        return os.path.commonpath([a, b]) == b
    except ValueError:
        return False


def drive_of(path: str) -> str:
    return os.path.splitdrive(os.path.abspath(path))[0].upper()


def opcode_class(opcode: int) -> str:
    return 'high' if opcode >= HIGH_OPCODE_MIN else 'low'


def parse_volume_ref(volume: Any, context: str) -> Dict[str, Any]:
    text = require_str(volume, context)
    normalized = text.replace(chr(92), '/')
    base = normalized.rstrip('/').rsplit('/', 1)[-1]
    match = VOLUME_NAME_RE.fullmatch(base)
    if match is None:
        fail('CAPTURE_VOLUME_NAME_INVALID', context + ': ' + base)
    return {'text': text, 'name': base, 'index': int(match.group(1))}


def same_volume_ref(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    return os.path.normcase(a['name']) == os.path.normcase(b['name'])


@dataclass
class BundleInfo:
    path: str
    manifest_path: str
    source_sha256: str
    source_size: int
    source_name: str
    bundle_id: str
    records: List[Dict[str, Any]]
    records_path: Optional[str]
    manifest_sha256: str


def normalize_records(rows: Any, context: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for index, row in enumerate(require_list(rows, context)):
        item = require_dict(row, context + '[' + str(index) + ']')
        start = require_int(item.get('start'), context + '[' + str(index) + '].start', 0)
        end = require_int(item.get('end'), context + '[' + str(index) + '].end', 0)
        opcode = require_int(item.get('opcode'), context + '[' + str(index) + '].opcode', 0, 0xffffffff)
        if end <= start:
            fail('BUNDLE_RECORD_RANGE_INVALID', context + '[' + str(index) + ']')
        normalized = dict(item)
        normalized['start'] = start
        normalized['end'] = end
        normalized['opcode'] = opcode
        pc = optional_int(item.get('param_count'), context + '[' + str(index) + '].param_count')
        if pc is not None:
            normalized['param_count'] = pc
        if not isinstance(normalized.get('parse_status'), str):
            normalized['parse_status'] = 'complete'
        out.append(normalized)
    out.sort(key=lambda item: (item['start'], item['end']))
    return out


def load_bundle(path: str) -> BundleInfo:
    bundle_path = os.path.abspath(path)
    if os.path.isdir(bundle_path):
        manifest_path = os.path.join(bundle_path, 'manifest.json')
    else:
        manifest_path = bundle_path
    if not os.path.isfile(manifest_path):
        fail('BUNDLE_MANIFEST_NOT_FOUND', manifest_path)
    obj, manifest_sha, manifest_size = read_json_stable(manifest_path)
    manifest = require_dict(obj, 'bundle.manifest')
    source = require_dict(manifest.get('source'), 'bundle.manifest.source')
    source_sha = require_hex64(source.get('sha256'), 'bundle.source.sha256')
    source_size = require_int(source.get('size'), 'bundle.source.size', 1)
    source_name = require_str(source.get('name') or source.get('file'), 'bundle.source.name')
    bundle_id = manifest.get('bundle_id') or manifest.get('id')
    if not isinstance(bundle_id, str) or not bundle_id:
        stem = re.sub('[^0-9A-Za-z_.-]+', '_', os.path.splitext(os.path.basename(source_name))[0]) or 'scene'
        bundle_id = stem + '-' + source_sha[:12]

    records: List[Dict[str, Any]] = []
    records_path: Optional[str] = None
    manifest_dir = os.path.dirname(manifest_path)
    sibling = os.path.join(manifest_dir, 'records.json')
    if os.path.isfile(sibling) and os.path.abspath(sibling) != os.path.abspath(manifest_path):
        records_obj, records_sha, records_size = read_json_stable(sibling)
        records_data = require_dict(records_obj, 'bundle.records')
        records = normalize_records(records_data.get('records'), 'bundle.records.records')
        records_path = sibling
        rec_sha = records_data.get('source_sha256')
        if rec_sha is not None and require_hex64(rec_sha, 'bundle.records.source_sha256') != source_sha:
            fail('BUNDLE_RECORDS_SOURCE_SHA_MISMATCH', sibling)
        rec_bundle = records_data.get('bundle_id')
        if isinstance(rec_bundle, str) and rec_bundle and rec_bundle != bundle_id:
            fail('BUNDLE_RECORDS_ID_MISMATCH', str(rec_bundle) + ' != ' + str(bundle_id))
    elif isinstance(manifest.get('records'), list):
        records = normalize_records(manifest.get('records'), 'bundle.manifest.records')

    if not records:
        fail('BUNDLE_RECORDS_MISSING', manifest_path)
    for record in records:
        if record['end'] > source_size:
            fail('BUNDLE_RECORD_OUTSIDE_SOURCE', str(record['start']) + '..' + str(record['end']))

    return BundleInfo(path=bundle_path, manifest_path=manifest_path,
                      source_sha256=source_sha, source_size=source_size,
                      source_name=source_name, bundle_id=bundle_id,
                      records=records, records_path=records_path,
                      manifest_sha256=manifest_sha)


def read_ledger(path: str) -> Tuple[List[Tuple[int, Dict[str, Any]]], str, int]:
    before = os.stat(path)
    digest = hashlib.sha256()
    out: List[Tuple[int, Dict[str, Any]]] = []
    size = 0
    with open(path, 'rb') as handle:
        for index, raw in enumerate(handle, 1):
            size += len(raw)
            digest.update(raw)
            if not raw.strip():
                continue
            try:
                obj = json.loads(raw.decode('utf-8-sig'))
            except Exception as exc:
                fail('LEDGER_JSON_INVALID', path + ':' + str(index) + ': ' + str(exc))
            out.append((index, require_dict(obj, 'ledger.line.' + str(index))))
    after = os.stat(path)
    if (before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns
            or size != after.st_size):
        fail('INPUT_CHANGED_WHILE_READING', path)
    return out, digest.hexdigest(), size


def parse_ref(value: Any, expected_kind: str, context: str) -> Dict[str, Any]:
    ref = require_dict(value, context)
    volume = require_str(ref.get('volume'), context + '.volume')
    line = require_int(ref.get('line'), context + '.line', 1)
    seq = require_int(ref.get('seq'), context + '.seq', 0)
    kind = require_str(ref.get('kind'), context + '.kind')
    if kind != expected_kind:
        fail('LEDGER_REF_KIND_MISMATCH', context + ' expected=' + expected_kind + ' got=' + kind)
    return {'volume': volume, 'line': line, 'seq': seq, 'kind': kind}


def parse_high_calls(value: Any, context: str) -> List[Dict[str, Any]]:
    calls: List[Dict[str, Any]] = []
    for index, row in enumerate(require_list(value, context)):
        item = require_dict(row, context + '[' + str(index) + ']')
        call = {
            'call_id': require_int(item.get('call_id'), context + '[' + str(index) + '].call_id', 0),
            'opcode': require_int(item.get('opcode'), context + '[' + str(index) + '].opcode', 0, 0xffffffff),
            'handler_address': require_int(item.get('handler_address'),
                                           context + '[' + str(index) + '].handler_address', 1, 0xffffffff),
            'param_count': require_int(item.get('param_count'),
                                       context + '[' + str(index) + '].param_count', 0),
            'seq': require_int(item.get('seq'), context + '[' + str(index) + '].seq', 0),
        }
        calls.append(call)
    calls.sort(key=lambda item: item['seq'])
    seen_seq = set()
    seen_call = set()
    for call in calls:
        if call['seq'] in seen_seq:
            fail('LEDGER_HIGH_CALL_SEQ_DUPLICATE', str(call['seq']))
        seen_seq.add(call['seq'])
        if call['call_id'] in seen_call:
            fail('LEDGER_HIGH_CALL_ID_DUPLICATE', str(call['call_id']))
        seen_call.add(call['call_id'])
    return calls


def ledger_candidate(line_no: int, raw: Dict[str, Any], bundle: BundleInfo) -> Optional[Dict[str, Any]]:
    if raw.get('type') != 'record_parse':
        return None
    source = require_dict(raw.get('source'), 'ledger:' + str(line_no) + '.source')
    binding = require_dict(raw.get('binding'), 'ledger:' + str(line_no) + '.binding')
    source_sha_value = source.get('sha256')
    binding_sha_value = binding.get('source_sha256')
    if source_sha_value is None or binding_sha_value is None:
        return None
    source_sha = require_hex64(source_sha_value, 'ledger:' + str(line_no) + '.source.sha256')
    binding_sha = require_hex64(binding_sha_value, 'ledger:' + str(line_no) + '.binding.source_sha256')
    if source_sha != binding_sha:
        fail('LEDGER_SOURCE_BINDING_SHA_CONFLICT', str(line_no) + ': ' + source_sha + ' != ' + binding_sha)
    if source_sha != bundle.source_sha256:
        return None

    pair_status = require_str(raw.get('pair_status'), 'ledger:' + str(line_no) + '.pair_status')
    if pair_status != LEDGER_PAIR_STATUS:
        return None
    ref = parse_ref(raw.get('ref'), 'record_parse_entry', 'ledger:' + str(line_no) + '.ref')
    return_ref = parse_ref(raw.get('return_ref'), 'record_parse_return',
                           'ledger:' + str(line_no) + '.return_ref')
    ref_volume = parse_volume_ref(ref['volume'], 'ledger:' + str(line_no) + '.ref.volume')
    return_volume = parse_volume_ref(return_ref['volume'],
                                     'ledger:' + str(line_no) + '.return_ref.volume')
    if ref_volume['index'] > return_volume['index']:
        fail('LEDGER_REFS_VOLUME_ORDER_INVALID',
             str(line_no) + ': ' + ref_volume['name'] + ' -> ' + return_volume['name'])
    if ref_volume['index'] == return_volume['index']:
        if not same_volume_ref(ref_volume, return_volume):
            fail('LEDGER_REFS_VOLUME_AMBIGUOUS',
                 str(line_no) + ': ' + ref_volume['name'] + ' != ' + return_volume['name'])
        if return_ref['line'] <= ref['line']:
            fail('LEDGER_RETURN_NOT_AFTER_REF', str(line_no))
    if ref['seq'] >= return_ref['seq']:
        fail('LEDGER_REF_SEQ_ORDER_INVALID',
             str(line_no) + ': ' + str(ref['seq']) + ' >= ' + str(return_ref['seq']))

    parse_id = require_int(raw.get('parse_id'), 'ledger:' + str(line_no) + '.parse_id', 0)
    run_id = require_str(raw.get('run_id'), 'ledger:' + str(line_no) + '.run_id')
    pid = require_int(raw.get('pid'), 'ledger:' + str(line_no) + '.pid', 0)
    thread_id = require_int(raw.get('thread_id'), 'ledger:' + str(line_no) + '.thread_id', 0)
    record_ctx = require_int(raw.get('record_ctx'), 'ledger:' + str(line_no) + '.record_ctx', 1)
    source_arg = require_int(raw.get('source_arg'), 'ledger:' + str(line_no) + '.source_arg', 0)
    source_start = require_int(source.get('start'), 'ledger:' + str(line_no) + '.source.start', 0)
    source_end = require_int(source.get('end'), 'ledger:' + str(line_no) + '.source.end', 0)
    source_opcode = require_int(source.get('opcode'), 'ledger:' + str(line_no) + '.source.opcode', 0, 0xffffffff)
    source_file = require_str(source.get('file'), 'ledger:' + str(line_no) + '.source.file')
    raw_base = require_int(binding.get('raw_base'), 'ledger:' + str(line_no) + '.binding.raw_base', 1)
    body_offset = optional_int(binding.get('body_offset'), 'ledger:' + str(line_no) + '.binding.body_offset')
    high_calls = parse_high_calls(raw.get('high_calls'), 'ledger:' + str(line_no) + '.high_calls')

    is_high = source_opcode >= HIGH_OPCODE_MIN
    if is_high:
        high_call_state = 'present' if high_calls else 'missing_high_call'
    else:
        if high_calls:
            fail('LEDGER_LOW_OPCODE_HAS_HIGH_CALLS',
                 'ledger:' + str(line_no) + ' opcode=' + str(source_opcode))
        high_call_state = 'not_applicable_low_opcode'

    for call in high_calls:
        if not (ref['seq'] < call['seq'] < return_ref['seq']):
            fail('LEDGER_HIGH_CALL_SEQ_OUTSIDE_INTERVAL', str(call['seq']))
    if source_end <= source_start:
        fail('LEDGER_SOURCE_RANGE_INVALID', str(line_no))

    record = None
    for item in bundle.records:
        if item['start'] == source_start:
            record = item
            break
    if record is None:
        fail('LEDGER_RECORD_NOT_IN_BUNDLE', str(source_start))
    if record['opcode'] != source_opcode:
        fail('LEDGER_SOURCE_OPCODE_MISMATCH', str(record['opcode']) + ' != ' + str(source_opcode))

    if source_arg < raw_base or source_arg - raw_base >= bundle.source_size:
        fail('LEDGER_SOURCE_ARG_OUT_OF_SOURCE', str(source_arg))
    parse_arg_offset = source_arg - raw_base

    return {
        'line_no': line_no,
        'raw': raw,
        'type': 'record_parse',
        'run_id': run_id,
        'pid': pid,
        'thread_id': thread_id,
        'parse_id': parse_id,
        'record_ctx': record_ctx,
        'source_arg': source_arg,
        'source_arg_offset': parse_arg_offset,
        'pair_status': pair_status,
        'ref': ref,
        'return_ref': return_ref,
        'ref_volume': ref_volume,
        'return_ref_volume': return_volume,
        'source_sha256': source_sha,
        'binding_sha256': binding_sha,
        'source': {
            'file': source_file,
            'sha256': source_sha,
            'start': source_start,
            'end': source_end,
            'opcode': source_opcode,
            'declared_length': optional_int(source.get('declared_length'),
                                            'ledger:' + str(line_no) + '.source.declared_length'),
            'item_count': optional_int(source.get('item_count'),
                                       'ledger:' + str(line_no) + '.source.item_count'),
            'condition_kind': source.get('condition_kind') if isinstance(source.get('condition_kind'), str) else None,
        },
        'binding': {
            'raw_base': raw_base,
            'body_offset': body_offset,
            'source_file': binding.get('source_file') if isinstance(binding.get('source_file'), str) else None,
            'name_hint': binding.get('name_hint') if isinstance(binding.get('name_hint'), str) else None,
            'index': optional_int(binding.get('index'), 'ledger:' + str(line_no) + '.binding.index'),
        },
        'high_calls': high_calls,
        'opcode_class': 'high' if is_high else 'low',
        'high_call_state': high_call_state,
        'record': record,
    }


def ledger_record_summary(candidate: Dict[str, Any], role: str, selected: bool = False,
                          pending: Optional[bool] = None) -> Dict[str, Any]:
    summary = {
        'ledger_line': candidate['line_no'],
        'type': 'record_parse',
        'run_id': candidate['run_id'],
        'pid': candidate['pid'],
        'thread_id': candidate['thread_id'],
        'parse_id': candidate['parse_id'],
        'record_ctx': candidate['record_ctx'],
        'source_arg': candidate['source_arg'],
        'pair_status': candidate['pair_status'],
        'ref': candidate['ref'],
        'return_ref': candidate['return_ref'],
        'source': dict(candidate['source']),
        'binding': dict(candidate['binding']),
        'high_calls': list(candidate['high_calls']),
        'high_call_count': len(candidate['high_calls']),
        'opcode_class': candidate['opcode_class'],
        'high_call_state': candidate['high_call_state'],
        'role': role,
        'selected_for_bootstrap': bool(selected),
    }
    if pending is not None:
        summary['pending_before_selected_high'] = bool(pending)
    return summary


def select_ledger_record(ledger_lines: List[Tuple[int, Dict[str, Any]]],
                         bundle: BundleInfo, args) -> Dict[str, Any]:
    candidates: List[Dict[str, Any]] = []
    for line_no, raw in ledger_lines:
        candidate = ledger_candidate(line_no, raw, bundle)
        if candidate is None:
            continue
        if args.run_id is not None and candidate['run_id'] != str(args.run_id):
            continue
        if args.pid is not None and candidate['pid'] != args.pid:
            continue
        if args.tid is not None and candidate['thread_id'] != args.tid:
            continue
        scene_text = (candidate['source']['file'] + ' ' + bundle.source_name).lower()
        if args.scene and args.scene.lower() not in scene_text:
            continue
        candidates.append(candidate)
    if not candidates:
        fail('NO_CLOSED_LEDGER_RECORD',
             'no type=record_parse pair_status=paired record for source_sha256=' + bundle.source_sha256)

    candidates.sort(key=lambda item: (item['ref_volume']['index'], item['ref']['line'],
                                      item['line_no'], item['parse_id'], item['ref']['seq']))
    high_records = [item for item in candidates if item['opcode_class'] == 'high']
    low_records = [item for item in candidates if item['opcode_class'] == 'low']
    if not high_records:
        fail('NO_CLOSED_HIGH_RECORD',
             'no closed record_parse record with source.opcode >= ' + str(HIGH_OPCODE_MIN)
             + '; low control records=' + str(len(low_records)))

    chosen = high_records[0]
    if not chosen['high_calls']:
        fail('LEDGER_HIGH_CALLS_EMPTY',
             'ledger:' + str(chosen['line_no']) + ' opcode=' + str(chosen['source']['opcode'])
             + ' ref.volume=' + chosen['ref_volume']['name']
             + ' ref.line=' + str(chosen['ref']['line'])
             + '; the first high-opcode bootstrap record must have a captured high_call')
    same_first = [item for item in high_records
                  if item['parse_id'] == chosen['parse_id']
                  and item['ref_volume']['index'] == chosen['ref_volume']['index']
                  and same_volume_ref(item['ref_volume'], chosen['ref_volume'])
                  and item['ref']['line'] == chosen['ref']['line']]
    if len(same_first) > 1:
        fail('AMBIGUOUS_LEDGER_RECORD', 'multiple paired high records for parse_id=' + str(chosen['parse_id']))

    control_records: List[Dict[str, Any]] = []
    for item in low_records:
        pending = ((item['ref_volume']['index'], item['ref']['line'], item['line_no'])
                   < (chosen['ref_volume']['index'], chosen['ref']['line'], chosen['line_no']))
        control_records.append(ledger_record_summary(item, 'low_control_record', False, pending))

    unresolved_high_records: List[Dict[str, Any]] = []
    for item in high_records:
        if item is chosen:
            continue
        if item['high_call_state'] == 'missing_high_call':
            unresolved_high_records.append(
                ledger_record_summary(item, 'high_record_high_calls_missing', False))

    chosen['candidate_count'] = len(candidates)
    chosen['closed'] = True
    chosen['control_records'] = control_records
    chosen['control_record_count'] = len(control_records)
    chosen['unresolved_high_records'] = unresolved_high_records
    chosen['unresolved_high_record_count'] = len(unresolved_high_records)
    chosen['high_record_count'] = len(high_records)
    return chosen


def collect_volume_inventory(root: str) -> Dict[int, Dict[str, Any]]:
    inventory: Dict[int, Dict[str, Any]] = {}
    try:
        names = os.listdir(root)
    except OSError as exc:
        fail('CAPTURE_DIRECTORY_UNREADABLE', root + ': ' + str(exc))
    for name in names:
        path = os.path.join(root, name)
        if not os.path.isfile(path):
            continue
        match = VOLUME_NAME_RE.fullmatch(name)
        if match is None:
            continue
        index = int(match.group(1))
        if index in inventory:
            fail('CAPTURE_VOLUME_AMBIGUOUS',
                 root + ': ' + name + ' and ' + inventory[index]['name'])
        inventory[index] = {'index': index, 'name': name, 'path': os.path.abspath(path)}
    return inventory


def resolve_capture_volumes(capture_path: str, start_ref: Dict[str, Any],
                            end_ref: Dict[str, Any]) -> List[Dict[str, Any]]:
    cap = os.path.abspath(capture_path)
    if not os.path.exists(cap):
        fail('CAPTURE_PATH_NOT_FOUND', cap)
    if start_ref['index'] > end_ref['index']:
        fail('CAPTURE_VOLUME_ORDER_INVALID',
             start_ref['name'] + ' -> ' + end_ref['name'])
    if start_ref['index'] == end_ref['index'] and not same_volume_ref(start_ref, end_ref):
        fail('CAPTURE_VOLUME_AMBIGUOUS', start_ref['name'] + ' != ' + end_ref['name'])
    if os.path.isfile(cap):
        base = os.path.basename(cap)
        if start_ref['index'] != end_ref['index']:
            fail('CAPTURE_CROSS_VOLUME_REQUIRES_DIRECTORY', cap)
        if os.path.normcase(base) != os.path.normcase(start_ref['name']):
            fail('CAPTURE_VOLUME_NAME_MISMATCH', base + ' != ' + start_ref['name'])
        return [{'index': start_ref['index'], 'name': base, 'path': cap}]
    if not os.path.isdir(cap):
        fail('CAPTURE_PATH_NOT_DIRECTORY', cap)
    roots = [cap]
    if os.path.basename(os.path.normpath(cap)).lower() != 'events':
        roots.append(os.path.abspath(os.path.join(cap, 'events')))
    candidates: List[Tuple[str, Dict[int, Dict[str, Any]]]] = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        inventory = collect_volume_inventory(root)
        if start_ref['index'] in inventory and end_ref['index'] in inventory:
            candidates.append((root, inventory))
    if not candidates:
        fail('CAPTURE_VOLUME_NOT_FOUND',
             start_ref['name'] + ' .. ' + end_ref['name'] + ' under ' + cap)
    chosen_root = None
    chosen_inventory = None
    for root, inventory in candidates:
        if (os.path.normcase(inventory[start_ref['index']]['name']) == os.path.normcase(start_ref['name'])
                and os.path.normcase(inventory[end_ref['index']]['name']) == os.path.normcase(end_ref['name'])):
            chosen_root = root
            chosen_inventory = inventory
            break
    if chosen_root is None or chosen_inventory is None:
        chosen_root, chosen_inventory = candidates[0]
    if os.path.normcase(chosen_inventory[start_ref['index']]['name']) != os.path.normcase(start_ref['name']):
        fail('CAPTURE_VOLUME_NAME_MISMATCH',
             chosen_inventory[start_ref['index']]['name'] + ' != ' + start_ref['name'])
    if os.path.normcase(chosen_inventory[end_ref['index']]['name']) != os.path.normcase(end_ref['name']):
        fail('CAPTURE_VOLUME_NAME_MISMATCH',
             chosen_inventory[end_ref['index']]['name'] + ' != ' + end_ref['name'])
    out: List[Dict[str, Any]] = []
    for index in range(start_ref['index'], end_ref['index'] + 1):
        if index not in chosen_inventory:
            fail('CAPTURE_VOLUME_MISSING', 'volume_index=' + str(index))
        item = chosen_inventory[index]
        if not inside(item['path'], chosen_root):
            fail('CAPTURE_VOLUME_OUTSIDE_ROOT', item['path'])
        out.append(item)
    return out


def resolve_capture_volume(capture_path: str, volume: str) -> str:
    ref = parse_volume_ref(volume, 'capture.volume')
    volumes = resolve_capture_volumes(capture_path, ref, ref)
    return volumes[0]['path']


def read_capture_segment(path: str, volume: Dict[str, Any], start_line: int,
                         end_line: Optional[int], parse_at: Optional[Tuple[int, int]],
                         return_at: Optional[Tuple[int, int]], previous_seq: Optional[int],
                         order_start: int, combined_digest) -> Dict[str, Any]:
    if start_line < 1:
        fail('CAPTURE_INTERVAL_INVALID', str(start_line))
    if end_line is not None and end_line < start_line:
        fail('CAPTURE_INTERVAL_INVALID', str(start_line) + '..' + str(end_line))
    before = os.stat(path)
    local_digest = hashlib.sha256()
    bytes_hashed = 0
    lines_scanned = 0
    last_line = 0
    last_seq = previous_seq
    order = order_start
    parse_event = None
    return_event = None
    high_events: List[Dict[str, Any]] = []
    with open(path, 'rb') as handle:
        for line_no, raw in enumerate(handle, 1):
            if end_line is not None and line_no > end_line:
                break
            last_line = line_no
            if line_no < start_line:
                continue
            local_digest.update(raw)
            combined_digest.update(raw)
            bytes_hashed += len(raw)
            lines_scanned += 1
            if not raw.strip():
                fail('CAPTURE_INTERVAL_LINE_EMPTY', path + ':' + str(line_no))
            try:
                obj = json.loads(raw.decode('utf-8-sig'))
            except Exception as exc:
                fail('CAPTURE_INTERVAL_JSON_INVALID', path + ':' + str(line_no) + ': ' + str(exc))
            event = require_dict(obj, 'capture:' + path + ':' + str(line_no))
            context = 'capture:' + volume['name'] + ':' + str(line_no)
            seq = event_seq(event, context)
            if last_seq is not None and seq < last_seq:
                fail('CAPTURE_SEQ_REGRESSION',
                     context + ' seq=' + str(seq) + ' previous=' + str(last_seq))
            last_seq = seq
            order += 1
            kind = event_kind(event, context)
            if kind in HIGH_CAPTURE_KINDS:
                fields = event_fields(event, context)
                high_events.append({
                    'volume': volume['name'],
                    'volume_index': volume['index'],
                    'line': line_no,
                    'order': order,
                    'seq': seq,
                    'kind': kind,
                    'call_id': require_int(fields.get('call_id'), context + '.call_id', 0),
                    'fields': fields,
                    'event': event,
                })
            if parse_at is not None and volume['index'] == parse_at[0] and line_no == parse_at[1]:
                if parse_event is not None:
                    fail('CAPTURE_PARSE_AMBIGUOUS', context)
                parse_event = {'volume': volume['name'], 'volume_index': volume['index'],
                               'line': line_no, 'order': order, 'seq': seq, 'event': event}
            if return_at is not None and volume['index'] == return_at[0] and line_no == return_at[1]:
                if return_event is not None:
                    fail('CAPTURE_RETURN_AMBIGUOUS', context)
                return_event = {'volume': volume['name'], 'volume_index': volume['index'],
                                'line': line_no, 'order': order, 'seq': seq, 'event': event}
    after = os.stat(path)
    if before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns:
        fail('INPUT_CHANGED_WHILE_READING', path)
    if last_line == 0:
        fail('CAPTURE_VOLUME_EMPTY', path)
    if last_line < start_line:
        fail('CAPTURE_INTERVAL_LINE_MISSING', path + ':' + str(start_line))
    if end_line is not None and last_line < end_line:
        fail('CAPTURE_INTERVAL_LINE_MISSING', path + ':' + str(end_line))
    if parse_at is not None and volume['index'] == parse_at[0] and parse_event is None:
        fail('CAPTURE_PARSE_EVENT_MISSING', path + ':' + str(parse_at[1]))
    if return_at is not None and volume['index'] == return_at[0] and return_event is None:
        fail('CAPTURE_RETURN_EVENT_MISSING', path + ':' + str(return_at[1]))
    full_volume_scanned = (start_line == 1 and (end_line is None or end_line >= last_line))
    metadata = {
        'path': path,
        'name': volume['name'],
        'volume': volume['name'],
        'volume_index': volume['index'],
        'start_line': start_line,
        'end_line': last_line if end_line is None else end_line,
        'lines_scanned': lines_scanned,
        'bytes_hashed': bytes_hashed,
        'file_size': after.st_size,
        'file_mtime_ns': after.st_mtime_ns,
        'interval_sha256': local_digest.hexdigest(),
        'log_fully_hashed': False,
        'full_volume_scanned': bool(full_volume_scanned),
        'read_only_observed': True,
    }
    return {
        'metadata': metadata,
        'parse_event': parse_event,
        'return_event': return_event,
        'high_events': high_events,
        'last_seq': last_seq,
        'order_end': order,
    }


def scan_capture_volumes(volumes: List[Dict[str, Any]], start_ref: Dict[str, Any],
                         end_ref: Dict[str, Any], start_line: int,
                         return_line: int) -> Dict[str, Any]:
    combined_digest = hashlib.sha256()
    previous_seq: Optional[int] = None
    order = 0
    segments: List[Dict[str, Any]] = []
    high_events: List[Dict[str, Any]] = []
    parse_event = None
    return_event = None
    parse_at = (start_ref['index'], start_line)
    return_at = (end_ref['index'], return_line)
    for volume in volumes:
        if volume['index'] == start_ref['index'] and volume['index'] == end_ref['index']:
            seg_start = start_line
            seg_end: Optional[int] = return_line
        elif volume['index'] == start_ref['index']:
            seg_start = start_line
            seg_end = None
        elif volume['index'] == end_ref['index']:
            seg_start = 1
            seg_end = return_line
        else:
            seg_start = 1
            seg_end = None
        segment = read_capture_segment(volume['path'], volume, seg_start, seg_end,
                                       parse_at, return_at, previous_seq, order,
                                       combined_digest)
        previous_seq = segment['last_seq']
        order = segment['order_end']
        segments.append(segment['metadata'])
        high_events.extend(segment['high_events'])
        if segment['parse_event'] is not None:
            if parse_event is not None:
                fail('CAPTURE_PARSE_AMBIGUOUS', volume['name'])
            parse_event = segment['parse_event']
        if segment['return_event'] is not None:
            if return_event is not None:
                fail('CAPTURE_RETURN_AMBIGUOUS', volume['name'])
            return_event = segment['return_event']
    if parse_event is None:
        fail('CAPTURE_PARSE_EVENT_MISSING', start_ref['name'] + ':' + str(start_line))
    if return_event is None:
        fail('CAPTURE_RETURN_EVENT_MISSING', end_ref['name'] + ':' + str(return_line))
    total_lines = sum(item['lines_scanned'] for item in segments)
    total_bytes = sum(item['bytes_hashed'] for item in segments)
    total_size = sum(item['file_size'] for item in segments)
    interval = {
        'volume': start_ref['name'],
        'start_volume': start_ref['name'],
        'end_volume': end_ref['name'],
        'start_line': start_line,
        'end_line': return_line,
        'lines_scanned': total_lines,
        'interval_sha256': combined_digest.hexdigest(),
        'bytes_hashed': total_bytes,
        'file_size': total_size,
        'log_fully_hashed': False,
        'cross_volume': start_ref['index'] != end_ref['index'],
        'volume_count': len(segments),
        'volumes': list(segments),
    }
    return {
        'interval': interval,
        'parse_event': parse_event,
        'return_event': return_event,
        'high_events': high_events,
        'capture_files': list(segments),
        'referenced_paths': [item['path'] for item in segments],
    }


def event_fields(event: Dict[str, Any], context: str) -> Dict[str, Any]:
    return require_dict(event.get('fields'), context + '.fields')


def event_kind(event: Dict[str, Any], context: str) -> str:
    return require_str(event.get('kind'), context + '.kind')


def event_seq(event: Dict[str, Any], context: str) -> int:
    return require_int(event.get('seq'), context + '.seq', 0)


def event_identity(event: Dict[str, Any], context: str) -> Dict[str, Any]:
    run_id = require_str(event.get('run_id'), context + '.run_id')
    pid = require_int(event.get('pid'), context + '.pid', 0)
    tid = require_int(event.get('tid'), context + '.tid', 0)
    fields = event_fields(event, context)
    field_tid = optional_int(fields.get('thread_id'), context + '.fields.thread_id')
    if field_tid is not None and field_tid != tid:
        fail('CAPTURE_THREAD_ID_MISMATCH', context + ' tid=' + str(tid) + ' fields=' + str(field_tid))
    return {'run_id': run_id, 'pid': pid, 'tid': tid}


def same_identity(expected: Dict[str, Any], actual: Dict[str, Any], context: str) -> None:
    if (expected['run_id'] != actual['run_id'] or expected['pid'] != actual['pid']
            or expected['tid'] != actual['tid']):
        fail('CAPTURE_IDENTITY_MISMATCH', context + ' expected=' + str(expected) + ' got=' + str(actual))


def event_parse_id(fields: Dict[str, Any], context: str) -> Optional[int]:
    value = fields.get('parse_id')
    if value is None:
        return None
    return require_int(value, context + '.parse_id', 0)


def validate_parse_event(event: Dict[str, Any], ledger: Dict[str, Any], context: str) -> Dict[str, Any]:
    if event_kind(event, context) != 'record_parse_entry':
        fail('CAPTURE_PARSE_KIND_MISMATCH', context)
    if event_seq(event, context) != ledger['ref']['seq']:
        fail('CAPTURE_PARSE_SEQ_MISMATCH', context)
    identity = event_identity(event, context)
    same_identity({'run_id': ledger['run_id'], 'pid': ledger['pid'], 'tid': ledger['thread_id']},
                  identity, context)
    fields = event_fields(event, context)
    parse_id = event_parse_id(fields, context)
    if parse_id is None or parse_id != ledger['parse_id']:
        fail('CAPTURE_PARSE_ID_MISMATCH', context)
    if require_int(fields.get('record_ctx'), context + '.record_ctx', 1) != ledger['record_ctx']:
        fail('CAPTURE_RECORD_CTX_MISMATCH', context)
    if require_int(fields.get('source_arg'), context + '.source_arg', 0) != ledger['source_arg']:
        fail('CAPTURE_SOURCE_ARG_MISMATCH', context)
    return identity


def validate_return_event(event: Dict[str, Any], ledger: Dict[str, Any], context: str) -> Dict[str, Any]:
    if event_kind(event, context) != 'record_parse_return':
        fail('CAPTURE_RETURN_KIND_MISMATCH', context)
    if event_seq(event, context) != ledger['return_ref']['seq']:
        fail('CAPTURE_RETURN_SEQ_MISMATCH', context)
    identity = event_identity(event, context)
    same_identity({'run_id': ledger['run_id'], 'pid': ledger['pid'], 'tid': ledger['thread_id']},
                  identity, context)
    fields = event_fields(event, context)
    parse_id = event_parse_id(fields, context)
    if parse_id is None or parse_id != ledger['parse_id']:
        fail('CAPTURE_RETURN_PARSE_ID_MISMATCH', context)
    if require_int(fields.get('record_ctx'), context + '.record_ctx', 1) != ledger['record_ctx']:
        fail('CAPTURE_RETURN_RECORD_CTX_MISMATCH', context)
    if require_int(fields.get('source_arg'), context + '.source_arg', 0) != ledger['source_arg']:
        fail('CAPTURE_RETURN_SOURCE_ARG_MISMATCH', context)
    same_identity_value = fields.get('same_identity')
    if same_identity_value is not None and same_identity_value is not True:
        fail('CAPTURE_RETURN_IDENTITY_NOT_CONFIRMED', context)
    return identity


def match_high_events(scan: Dict[str, Any], ledger: Dict[str, Any]) -> List[Dict[str, Any]]:
    high_events = sorted(scan['high_events'], key=lambda item: item['order'])
    expected_identity = {'run_id': ledger['run_id'], 'pid': ledger['pid'], 'tid': ledger['thread_id']}
    parse_order = scan['parse_event']['order']
    return_order = scan['return_event']['order']
    for item in high_events:
        context = 'capture:' + item['volume'] + ':' + str(item['line'])
        identity = event_identity(item['event'], context)
        same_identity(expected_identity, identity, context)
        fields = item['fields']
        parse_id = event_parse_id(fields, context)
        if parse_id is not None and parse_id != ledger['parse_id']:
            fail('CAPTURE_HIGH_PARSE_ID_MISMATCH', context)
        if require_int(fields.get('record_ctx'), context + '.record_ctx', 1) != ledger['record_ctx']:
            fail('CAPTURE_HIGH_RECORD_CTX_MISMATCH', context)
        item['identity'] = identity

    used = set()
    pairs: List[Dict[str, Any]] = []
    for call in ledger['high_calls']:
        pre_candidates = [item for item in high_events
                          if item['kind'] == 'record_high_commit_pre'
                          and item['seq'] == call['seq']
                          and item['call_id'] == call['call_id']]
        if not pre_candidates:
            fail('CAPTURE_HIGH_PRE_MISSING', 'call_id=' + str(call['call_id']) + ' seq=' + str(call['seq']))
        if len(pre_candidates) != 1:
            fail('CAPTURE_HIGH_PRE_AMBIGUOUS', 'call_id=' + str(call['call_id']) + ' seq=' + str(call['seq']))
        pre = pre_candidates[0]
        if pre['order'] <= parse_order or pre['order'] >= return_order:
            fail('CAPTURE_HIGH_PRE_OUTSIDE_RECORD',
                 pre['volume'] + ':' + str(pre['line']))
        if pre['seq'] <= ledger['ref']['seq'] or pre['seq'] >= ledger['return_ref']['seq']:
            fail('CAPTURE_HIGH_PRE_SEQ_OUTSIDE_RECORD', str(pre['seq']))
        fields = pre['fields']
        context = 'capture:' + pre['volume'] + ':' + str(pre['line']) + ':pre'
        if require_int(fields.get('opcode'), context + '.opcode', 0, 0xffffffff) != call['opcode']:
            fail('CAPTURE_HIGH_OPCODE_MISMATCH', str(call['call_id']))
        if require_int(fields.get('handler_address'), context + '.handler_address', 1, 0xffffffff) != call['handler_address']:
            fail('CAPTURE_HIGH_HANDLER_MISMATCH', str(call['call_id']))
        param_count = require_int(fields.get('param_count'), context + '.param_count', 0)
        if param_count != call['param_count']:
            fail('CAPTURE_HIGH_PARAM_COUNT_MISMATCH', str(call['call_id']))

        post_candidates = [item for item in high_events
                           if item['kind'] == 'record_high_commit_post'
                           and item['call_id'] == call['call_id']
                           and item['seq'] > pre['seq']
                           and pre['order'] < item['order'] < return_order]
        if not post_candidates:
            fail('CAPTURE_HIGH_POST_MISSING', 'call_id=' + str(call['call_id']))
        if len(post_candidates) != 1:
            fail('CAPTURE_HIGH_POST_AMBIGUOUS', 'call_id=' + str(call['call_id']))
        post = post_candidates[0]
        if post['seq'] <= pre['seq'] or post['seq'] >= ledger['return_ref']['seq']:
            fail('CAPTURE_HIGH_POST_SEQ_OUTSIDE_RECORD', str(post['seq']))
        post_context = 'capture:' + post['volume'] + ':' + str(post['line']) + ':post'
        post_fields = post['fields']
        raw_pair_status = post_fields.get('pair_status')
        if raw_pair_status is None:
            fail('CAPTURE_HIGH_POST_PAIR_STATUS_MISSING', post_context)
        if not isinstance(raw_pair_status, str) or raw_pair_status not in CAPTURE_HIGH_POST_PAIR_STATUSES:
            fail('CAPTURE_HIGH_POST_PAIR_STATUS', post_context + ': ' + str(raw_pair_status))
        snapshot = post_fields.get('pre_frame_snapshot')
        if snapshot is not None:
            snapshot_obj = require_dict(snapshot, post_context + '.pre_frame_snapshot')
            snap_call = optional_int(snapshot_obj.get('call_id'), post_context + '.pre_frame_snapshot.call_id')
            if snap_call is not None and snap_call != call['call_id']:
                fail('CAPTURE_HIGH_POST_PRE_FRAME_MISMATCH', post_context)
        used.add((pre['kind'], pre['call_id'], pre['seq']))
        used.add((post['kind'], post['call_id'], post['seq']))
        pairs.append({'call': call, 'pre': pre, 'post': post, 'post_pair_status': raw_pair_status})

    for item in high_events:
        key = (item['kind'], item['call_id'], item['seq'])
        if key not in used:
            fail('CAPTURE_HIGH_EVENT_UNMATCHED',
                 'volume=' + item['volume'] + ' line=' + str(item['line']) + ' call_id=' + str(item['call_id']))

    pairs.sort(key=lambda item: item['call']['seq'])
    return pairs


def scan_capture(capture_path: str, ledger: Dict[str, Any], line_base: int) -> Dict[str, Any]:
    ref = ledger['ref']
    return_ref = ledger['return_ref']
    ref_volume = ledger.get('ref_volume')
    if not isinstance(ref_volume, dict):
        ref_volume = parse_volume_ref(ref['volume'], 'ledger.ref.volume')
    return_volume = ledger.get('return_ref_volume')
    if not isinstance(return_volume, dict):
        return_volume = parse_volume_ref(return_ref['volume'], 'ledger.return_ref.volume')
    if ref_volume['index'] > return_volume['index']:
        fail('LEDGER_REFS_VOLUME_ORDER_INVALID',
             ref_volume['name'] + ' -> ' + return_volume['name'])
    if ref_volume['index'] == return_volume['index']:
        if not same_volume_ref(ref_volume, return_volume):
            fail('LEDGER_REFS_VOLUME_AMBIGUOUS',
                 ref_volume['name'] + ' != ' + return_volume['name'])
        if return_ref['line'] <= ref['line']:
            fail('LEDGER_RETURN_NOT_AFTER_REF', str(ledger['line_no']))
    if ref['seq'] >= return_ref['seq']:
        fail('LEDGER_REF_SEQ_ORDER_INVALID', str(ledger['line_no']))
    start_line = ref['line'] if line_base == 1 else ref['line'] + 1
    return_line = return_ref['line'] if line_base == 1 else return_ref['line'] + 1
    volumes = resolve_capture_volumes(capture_path, ref_volume, return_volume)
    scan = scan_capture_volumes(volumes, ref_volume, return_volume, start_line, return_line)
    parse_wrapper = scan['parse_event']
    return_wrapper = scan['return_event']
    parse_context = 'capture:' + parse_wrapper['volume'] + ':' + str(parse_wrapper['line']) + ':parse'
    parse_identity = validate_parse_event(parse_wrapper['event'], ledger, parse_context)
    return_context = 'capture:' + return_wrapper['volume'] + ':' + str(return_wrapper['line']) + ':return'
    validate_return_event(return_wrapper['event'], ledger, return_context)
    pairs = match_high_events(scan, ledger)
    first_pair = pairs[0]

    parse_event_out = dict(parse_wrapper['event'])
    parse_event_out['volume'] = parse_wrapper['volume']
    parse_event_out['volume_index'] = parse_wrapper['volume_index']
    parse_event_out['line'] = parse_wrapper['line']
    parse_event_out['order'] = parse_wrapper['order']
    return_event_out = dict(return_wrapper['event'])
    return_event_out['volume'] = return_wrapper['volume']
    return_event_out['volume_index'] = return_wrapper['volume_index']
    return_event_out['line'] = return_wrapper['line']
    return_event_out['order'] = return_wrapper['order']

    return {
        'interval': scan['interval'],
        'identity': parse_identity,
        'parse_event': parse_event_out,
        'return_event': return_event_out,
        'pairs': pairs,
        'first_pair': first_pair,
        'capture_files': scan['capture_files'],
        'referenced_paths': scan['referenced_paths'],
    }


def parse_param_capture(fields: Dict[str, Any], param_base: int, param_count: Optional[int],
                        label: str) -> Dict[str, Any]:
    rows_raw = fields.get('param_rows')
    result: Dict[str, Any] = {
        'evidence': label + ':fields.param_rows',
        'capture_layout_stride_bytes': CAPTURE_ROW_STRIDE,
        'runtime_param_stride_bytes': RUNTIME_PARAM_STRIDE,
        'used_as_initial_memory': False,
        'reason': 'pre-handler parser writes are capture facts, not a pre-parser memory snapshot',
        'rows': [],
        'runtime_param_slots': [],
        'param_count_observed': param_count,
    }
    if rows_raw is None:
        result['status'] = 'not_observed'
        return result
    rows_list = require_list(rows_raw, label + '.param_rows')
    if fields.get('param_rows_truncated') is True:
        result['status'] = 'blocked_truncated'
        return result
    row_size = optional_int(fields.get('param_row_size'), label + '.param_row_size')
    if row_size is not None and row_size != CAPTURE_ROW_STRIDE:
        fail('CAPTURE_PARAM_ROW_SIZE_MISMATCH', str(row_size))

    rows: List[Dict[str, Any]] = []
    all_ok = True
    all_three = True
    for index, raw_row in enumerate(rows_list):
        context = label + '.param_rows[' + str(index) + ']'
        row = require_dict(raw_row, context)
        errors = row.get('read_errors')
        if errors is None:
            errors_list: List[str] = []
        else:
            errors_list = [str(item) for item in require_list(errors, context + '.read_errors')]
        words = []
        for word_name in ('word0', 'word1', 'word2'):
            words.append(require_int(row.get(word_name), context + '.' + word_name, 0, 0xffffffff))
        if len(words) != 3:
            all_three = False
        if errors_list:
            all_ok = False
        address = row.get('address')
        if address is None:
            address_value = param_base + CAPTURE_ROW_STRIDE * index
            derived = True
        else:
            address_value = require_int(address, context + '.address', 0)
            derived = False
        rows.append({
            'row': index,
            'address': address_value,
            'address_derived_from_capture_stride': derived,
            'words': words,
            'read_errors': errors_list,
        })

    word_records: List[Dict[str, Any]] = []
    for row in rows:
        for word_index, word in enumerate(row['words']):
            word_records.append({
                'row': row['row'],
                'word': word_index,
                'capture_offset': CAPTURE_ROW_STRIDE * row['row'] + 4 * word_index,
                'address': row['address'] + 4 * word_index,
                'value': word,
                'read_ok': not row['read_errors'],
            })
    result['rows'] = rows
    result['capture_word_records'] = word_records
    result['capture_word_count'] = len(word_records)
    result['all_rows_three_words'] = all_three
    result['all_reads_ok'] = all_ok
    result['third_capture_words'] = [row['words'][2] for row in rows]

    if all_three and all_ok and rows:
        flat: List[int] = []
        for row in rows:
            flat.extend(row['words'])
        n = len(rows)
        slots: List[Dict[str, Any]] = []
        for index in range(n):
            values = [flat[2 * index], flat[2 * index + 1]]
            true_address = param_base + RUNTIME_PARAM_STRIDE * index
            slots.append({
                'index': index,
                'address': true_address,
                'values': values,
                'words': [{'offset': 0, 'value': values[0]},
                          {'offset': 4, 'value': values[1]}],
                'third_capture_word': rows[index]['words'][2],
                'third_word_semantic': 'next_slot_type_or_padding_not_a_third_param',
                'used_as_initial_memory': False,
            })
        result['runtime_param_slots'] = slots
        result['status'] = 'three_n_words_flattened_then_first_two_n_abi_words'
        result['formula'] = 'flatten 3N captured words; first 2N words form N true 8-byte slots; third word per row is capture layout, not a third parameter'
        if param_count is not None and param_count != n:
            result['warning'] = ('captured row count ' + str(n) + ' differs from observed param_count '
                                 + str(param_count))
    else:
        result['status'] = 'reconstruction_blocked_by_read_errors_or_shape'
    return result


def select_post_fields(post_fields: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for name in ('call_id', 'current_active', 'actual_eax', 'actual_result', 'pair_status', 'record_ctx'):
        value = post_fields.get(name)
        if isinstance(value, int) and not isinstance(value, bool):
            out[name] = value
        elif isinstance(value, str):
            out[name] = value
    snapshot = post_fields.get('pre_frame_snapshot')
    if isinstance(snapshot, dict):
        snap: Dict[str, Any] = {}
        for name in ('call_id', 'cursor', 'handler_address', 'handler_table', 'opcode',
                     'param_base', 'param_count', 'pre_cursor', 'record_ctx'):
            value = snapshot.get(name)
            if isinstance(value, int) and not isinstance(value, bool):
                snap[name] = value
        out['pre_frame_snapshot'] = snap
    return out


def select_return_fields(return_fields: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for name in ('actual_eax', 'actual_eax_next_cursor', 'ctx_plus_42c_before',
                 'ctx_plus_42c_after', 'cursor_before', 'cursor_after', 'same_identity'):
        value = return_fields.get(name)
        if isinstance(value, int) and not isinstance(value, bool):
            out[name] = value
        elif isinstance(value, bool):
            out[name] = value
    return out


def overlap_interval(a: Dict[str, int], b: Dict[str, int]) -> bool:
    return a['base'] < b['base'] + b['size'] and b['base'] < a['base'] + a['size']


def alloc_interval(preferred: Optional[int], size: int, occupied: List[Dict[str, int]], label: str) -> int:
    candidates: List[int] = []
    if preferred is not None:
        candidates.append(preferred)
    base = 0x50000000
    while base < 0x7f000000:
        candidates.append(base)
        base += 0x01000000
    for candidate in candidates:
        candidate = candidate & 0xfffffff0
        if candidate <= 0 or candidate + size > 0x100000000:
            continue
        probe = {'base': candidate, 'size': size}
        if not any(overlap_interval(probe, other) for other in occupied):
            return candidate
    fail('VIRTUAL_ADDRESS_SPACE_EXHAUSTED', label)
    return 0


class SparseBytes:
    def __init__(self) -> None:
        self.data: Dict[int, int] = {}
        self.prov: Dict[int, str] = {}
        self.conflicts: set = set()

    def add_byte(self, address: int, value: int, provenance: str) -> None:
        if address < 0 or address > 0xffffffff:
            fail('MEMORY_ADDRESS_INVALID', str(address))
        byte = int(value) & 0xff
        if address in self.data and self.data[address] != byte:
            self.conflicts.add(address)
            return
        self.data[address] = byte
        self.prov[address] = provenance

    def add_word(self, address: int, value: int, provenance: str) -> None:
        if address < 0 or address > 0xfffffffc:
            fail('MEMORY_WORD_ADDRESS_INVALID', str(address))
        for index in range(4):
            self.add_byte(address + index, (int(value) >> (8 * index)) & 0xff, provenance)

    def has_word(self, address: int) -> bool:
        for index in range(4):
            if address + index in self.conflicts or address + index not in self.data:
                return False
        return True

    def region_known(self, base: int, size: int) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for address in sorted(self.data):
            if address in self.conflicts:
                continue
            if base <= address < base + size:
                out.append({'offset': address - base, 'value': self.data[address],
                            'provenance': self.prov.get(address, 'unknown')})
        return out


def tjs_quote(value: Any) -> str:
    text = str(value)
    text = text.replace(BS, BS + BS)
    text = text.replace(SQ, BS + SQ)
    text = text.replace(chr(10), BS + 'n')
    text = text.replace(chr(13), BS + 'r')
    text = text.replace(chr(9), BS + 't')
    return SQ + text + SQ


def tjs_value(value: Any) -> str:
    if value is None:
        return 'void'
    if isinstance(value, bool):
        return '1' if value else '0'
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, str):
        return tjs_quote(value)
    if isinstance(value, (list, tuple)):
        return '[' + ','.join(tjs_value(item) for item in value) + ']'
    if isinstance(value, dict):
        parts: List[str] = []
        for key, item in value.items():
            if not re.fullmatch('[A-Za-z_][A-Za-z0-9_]*', str(key)):
                fail('TJS_KEY_INVALID', str(key))
            parts.append(str(key) + ':' + tjs_value(item))
        return '%[' + ','.join(parts) + ']'
    fail('TJS_VALUE_INVALID', repr(type(value)))
    return 'void'


def render_region_reader(index: int, region: Dict[str, Any]) -> str:
    owner = region.get('owner', 'unknown')
    base = int(region['base'])
    size = int(region['size'])
    lines = ['function RSceneSparseReadByte_r' + str(index) + '(offset)', '{',
             '    var owner = ' + tjs_quote(owner) + ';',
             '    var base = ' + str(base) + ';',
             '    var size = ' + str(size) + ';',
             '    if(typeof offset != \'Integer\' || offset < 0 || offset >= size)',
             "        throw new global.Exception('SPARSE_REGION_RANGE:' + owner + ':' + offset);"]
    for item in sorted(region.get('known', []), key=lambda entry: int(entry['offset'])):
        lines.append('    if(offset == ' + str(int(item['offset'])) + ') return ' + str(int(item['value']) & 0xff) + ';')
    lines.extend(["    throw new global.Exception('UNKNOWN_INITIAL_MEMORY:' + owner + ':' + (base + offset));", '}'])
    return LF.join(lines)


def render_source_reader(spec: Dict[str, Any]) -> str:
    key = spec['source_cache_key']
    return LF.join(['function RSceneSparseReadSourceBytes(offset)', '{',
                    '    return RSceneSparseSourceByte(' + tjs_quote(key) + ', offset);', '}'])


def render_tjs(spec: Dict[str, Any]) -> str:
    template_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 'templates', 'r_scene_sparse_initial_memory.tjs')
    if not os.path.isfile(template_path):
        fail('TJS_TEMPLATE_MISSING', template_path)
    data, digest, size = read_bytes_stable(template_path)
    try:
        template = data.decode('utf-8-sig')
    except UnicodeDecodeError as exc:
        fail('TJS_TEMPLATE_ENCODING', str(exc))
    spec_marker = '//@@R_SCENE_SPARSE_SPEC@@'
    readers_marker = '//@@R_SCENE_SPARSE_READERS@@'
    if template.count(spec_marker) != 1 or template.count(readers_marker) != 1:
        fail('TJS_TEMPLATE_MARKER_MISSING', template_path)
    spec_block = 'global.RSceneSparseInitialMemorySpec = ' + tjs_value(spec) + ';'
    readers: List[str] = [render_source_reader(spec)]
    reader_names: List[str] = []
    for index, region in enumerate(spec.get('regions', [])):
        name = 'RSceneSparseReadByte_r' + str(index)
        reader_names.append(name)
        readers.append(render_region_reader(index, region))
    readers_block = LF.join(readers + ['global.RSceneSparseRegionReaders = [' + ','.join(reader_names) + '];'])
    return template.replace(spec_marker, spec_block).replace(readers_marker, readers_block) + LF


def build_ledger_view(ledger: Dict[str, Any], first_pair: Dict[str, Any],
                      post_fields: Dict[str, Any]) -> Dict[str, Any]:
    post_pair_status = post_fields.get('pair_status')
    if not isinstance(post_pair_status, str):
        post_pair_status = None
    pre_post_pair = {
        'call_id': first_pair['call']['call_id'],
        'pre': {'volume': first_pair['pre'].get('volume'),
                'line': first_pair['pre']['line'],
                'seq': first_pair['pre']['seq'],
                'kind': 'record_high_commit_pre'},
        'post': {'volume': first_pair['post'].get('volume'),
                 'line': first_pair['post']['line'],
                 'seq': first_pair['post']['seq'],
                 'kind': 'record_high_commit_post'},
        'post_pair_status': post_pair_status,
    }
    return {
        'schema': ledger['raw'].get('schema'),
        'view_schema': LEDGER_VIEW_SCHEMA,
        'type': 'record_parse',
        'selected_for_bootstrap': True,
        'closed': bool(ledger.get('closed', True)),
        'run_id': ledger['run_id'],
        'pid': ledger['pid'],
        'thread_id': ledger['thread_id'],
        'parse_id': ledger['parse_id'],
        'record_ctx': ledger['record_ctx'],
        'source_arg': ledger['source_arg'],
        'pair_status': ledger['pair_status'],
        'source_identity': {
            'run_id': ledger['run_id'],
            'pid': ledger['pid'],
            'thread_id': ledger['thread_id'],
            'source_sha256': ledger['source']['sha256'],
        },
        'ref': ledger['ref'],
        'return_ref': ledger['return_ref'],
        'pre_post_pair': pre_post_pair,
        'source': ledger['source'],
        'binding': ledger['binding'],
        'high_calls': ledger['high_calls'],
        'high_call_count': len(ledger['high_calls']),
        'opcode_class': ledger.get('opcode_class', 'high'),
        'high_call_state': ledger.get('high_call_state', 'present'),
        'high_record_count': ledger.get('high_record_count', 1),
        'control_record_count': len(ledger.get('control_records', [])),
        'control_records': list(ledger.get('control_records', [])),
        'unresolved_high_record_count': len(ledger.get('unresolved_high_records', [])),
        'unresolved_high_records': list(ledger.get('unresolved_high_records', [])),
        'candidate_count': ledger['candidate_count'],
        'ledger_line': ledger['line_no'],
    }


def build_initial_state(bundle: BundleInfo, ledger: Dict[str, Any], captured: Dict[str, Any],
                        template_sha: str, argv: List[str]) -> Dict[str, Any]:
    first_pair = captured['first_pair']
    pre_event = first_pair['pre']['event']
    post_event = first_pair['post']['event']
    pre_fields = first_pair['pre']['fields']
    post_fields = first_pair['post']['fields']
    return_fields = event_fields(captured['return_event'], 'capture:return')
    parse_fields = event_fields(captured['parse_event'], 'capture:parse')
    ledger_view = build_ledger_view(ledger, first_pair, post_fields)

    source_base = ledger['binding']['raw_base']
    source_size = bundle.source_size
    source_arg_absolute = ledger['source_arg']
    parse_arg_offset = ledger['source_arg_offset']
    entry_offset = ledger['source']['start']
    record = ledger['record']
    entry = source_base + entry_offset
    if entry < source_base or entry >= source_base + source_size:
        fail('ENTRY_OFFSET_OUT_OF_RANGE', str(entry_offset))

    opcode = require_int(pre_fields.get('opcode'), 'capture.pre.opcode', 0, 0xffffffff)
    if opcode != ledger['source']['opcode']:
        fail('PRE_SOURCE_OPCODE_MISMATCH', str(opcode))
    handler = require_int(pre_fields.get('handler_address'), 'capture.pre.handler_address', 1, 0xffffffff)
    table_observed = require_int(pre_fields.get('handler_table'), 'capture.pre.handler_table', 1, 0xffffffff)
    param_base_observed = require_int(pre_fields.get('param_base'), 'capture.pre.param_base', 1, 0xffffffff)
    param_count = require_int(pre_fields.get('param_count'), 'capture.pre.param_count', 0)
    active_before = require_int(pre_fields.get('active_before'), 'capture.pre.active_before', 0, 0xffffffff)
    if require_int(pre_fields.get('record_ctx'), 'capture.pre.record_ctx', 1) != ledger['record_ctx']:
        fail('PRE_RECORD_CTX_MISMATCH', 'capture.pre')

    ctx_observed = ledger['record_ctx']
    ctx_size = 0x7560
    if ctx_observed + ctx_size > 0x100000000:
        fail('CTX_RANGE_INVALID', str(ctx_observed))
    occupied: List[Dict[str, int]] = [{'base': source_base, 'size': source_size},
                                      {'base': ctx_observed, 'size': ctx_size}]
    if overlap_interval(occupied[0], occupied[1]):
        fail('OBSERVED_CTX_OVERLAPS_SOURCE', str(ctx_observed))
    ctx = ctx_observed

    max_opcode = ledger['source']['opcode']
    for call in ledger['high_calls']:
        max_opcode = max(max_opcode, call['opcode'])
    if max_opcode > 0xffff:
        fail('HANDLER_OPCODE_OUT_OF_RANGE', str(max_opcode))
    table_size = max(4, 4 * (max_opcode + 1))
    table_values_all = set()
    for pair in captured['pairs']:
        value = require_int(pair['pre']['fields'].get('handler_table'),
                            'capture.pre.handler_table', 1, 0xffffffff)
        table_values_all.add(value)
    table_base_conflict = len(table_values_all) > 1
    if table_base_conflict:
        table = alloc_interval(None, table_size, occupied, 'handler_table')
        table_constructed = True
    else:
        preferred_table = sorted(table_values_all)[0] if table_values_all else table_observed
        probe = {'base': preferred_table, 'size': table_size}
        if any(overlap_interval(probe, item) for item in occupied) or preferred_table + table_size > 0x100000000:
            table = alloc_interval(None, table_size, occupied, 'handler_table')
            table_constructed = True
        else:
            table = preferred_table
            table_constructed = False
    occupied.append({'base': table, 'size': table_size})

    workspace_size = max(0x100, min(0x10000, param_count * RUNTIME_PARAM_STRIDE + 64))
    param_probe = {'base': param_base_observed, 'size': workspace_size}
    if any(overlap_interval(param_probe, item) for item in occupied) or param_base_observed + workspace_size > 0x100000000:
        param_base = alloc_interval(None, workspace_size, occupied, 'parameter_workspace')
        workspace_constructed = True
    else:
        param_base = param_base_observed
        workspace_constructed = False
    occupied.append({'base': param_base, 'size': workspace_size})

    sparse = SparseBytes()
    sparse.add_word(ctx + 0x434, param_base,
                    'derived:RLiveRecordGate reads ctx+0x434; runtime parameter workspace pointer')
    sparse.add_word(ctx + 0x653c, table,
                    'derived:RLiveRecordDispatchHigh reads ctx+0x653c; runtime handler table pointer')
    sparse.add_word(ctx + 0x755c, active_before,
                    'direct:pre.active_before placed at canonical ctx+0x755c')

    groups: Dict[int, Dict[str, Any]] = {}
    for call in ledger['high_calls']:
        op = call['opcode']
        group = groups.setdefault(op, {'opcode': op, 'handlers': set(), 'calls': []})
        group['handlers'].add(call['handler_address'])
        group['calls'].append(call)
    by_opcode: Dict[str, Dict[str, Any]] = {}
    for op, group in sorted(groups.items()):
        handlers = sorted(group['handlers'])
        consistent = len(handlers) == 1 and not table_base_conflict
        status = 'consistent_identity_action_unproven' if consistent else 'conflict_unknown'
        item = {
            'opcode': op,
            'addresses': handlers,
            'handler': handlers[0] if consistent else None,
            'status': status,
            'decision': 'single_observed_identity' if consistent else 'unknown_no_majority_vote',
            'observed_count': len(group['calls']),
            'calls': group['calls'],
            'native_handlers': [],
            'business_action': 'unknown',
            'action_registered': False,
            'blocked': True,
        }
        if consistent and op >= HIGH_OPCODE_MIN:
            sparse.add_word(table + op * 4, handlers[0],
                            'direct:consistent high opcode-to-handler observation at canonical table slot')
        by_opcode[str(op)] = item

    native_handlers: List[Dict[str, Any]] = []
    for op_text, item in sorted(by_opcode.items(), key=lambda entry: int(entry[0])):
        if item['status'] != 'consistent_identity_action_unproven':
            continue
        native_handlers.append({
            'address': item['handler'],
            'action': '',
            'blocked': 1,
            'block_code': 'BLOCKED_HANDLER_ACTION_UNPROVEN',
            'status': 'identity_known_action_unproven',
            'opcode': int(op_text),
            'observed_count': item['observed_count'],
            'business_action': 'unknown',
        })

    first_group = by_opcode.get(str(opcode))
    first_slot_known = sparse.has_word(table + opcode * 4) if opcode >= HIGH_OPCODE_MIN else True
    if opcode >= HIGH_OPCODE_MIN and not first_slot_known:
        expected_reason = 'handler_table_slot_unknown_after_conflict_or_missing_observation'
        expected_code = 'NATIVE_HANDLER_UNREADABLE'
        expected_prefix = 'UNKNOWN_INITIAL_MEMORY'
    elif first_group is None or first_group.get('status') != 'consistent_identity_action_unproven':
        expected_reason = 'handler_identity_not_consistent_or_unknown'
        expected_code = 'NATIVE_HANDLER_UNREADABLE'
        expected_prefix = 'UNKNOWN_INITIAL_MEMORY'
    else:
        expected_reason = 'handler_identity_known_business_action_unproven_without_loaded_54_backend'
        expected_code = 'RECORD_DISPATCH_EXCEPTION'
        expected_prefix = 'BLOCKED_HANDLER_ACTION_UNPROVEN'
    first_expected_block = {
        'source_offset': entry_offset,
        'observed_cursor_offset': parse_arg_offset,
        'opcode': opcode,
        'handler_address': handler,
        'reason': expected_reason,
        'expected_52_block_code': expected_code,
        'expected_message_prefix': expected_prefix,
        'partial': True,
        'final_success': False,
        'note': ('RSourceTextRecordInstall may be installed by the generated probe only when that '
                 'existing 54 module is already supplied; otherwise the identity remains blocked'),
    }

    param_capture = parse_param_capture(pre_fields, param_base, param_count, 'capture.pre')
    post_comparison = {
        'used_as_initial_memory': False,
        'reason': 'after-handler values are comparison only and never seed initial memory',
        'call_id': first_pair['call']['call_id'],
        'volume': first_pair['post'].get('volume'),
        'line': first_pair['post']['line'],
        'seq': first_pair['post']['seq'],
        'pair_status_protocol': 'raw_high_post',
        'fields': select_post_fields(post_fields),
    }
    return_comparison = {
        'used_as_initial_memory': False,
        'reason': 'return values are comparison only',
        'volume': captured['return_event'].get('volume'),
        'line': captured['return_event'].get('line', ledger['return_ref']['line']),
        'seq': captured['return_event'].get('seq'),
        'fields': select_return_fields(return_fields),
    }

    regions: List[Dict[str, Any]] = []
    ctx_known = sparse.region_known(ctx, ctx_size)
    regions.append({'index': 0, 'owner': 'observed_partial:' + bundle.bundle_id + ':ctx',
                    'base': ctx, 'size': ctx_size, 'writable': 1,
                    'kind': 'observed_partial_ctx_sparse', 'known': ctx_known})
    table_known = sparse.region_known(table, table_size)
    regions.append({'index': 1, 'owner': 'observed_partial:' + bundle.bundle_id + ':handler_table',
                    'base': table, 'size': table_size, 'writable': 0,
                    'kind': 'observed_partial_handler_table_sparse', 'known': table_known})
    workspace_known = sparse.region_known(param_base, workspace_size)
    regions.append({'index': 2, 'owner': 'observed_partial:' + bundle.bundle_id + ':parameter_workspace',
                    'base': param_base, 'size': workspace_size, 'writable': 1,
                    'kind': 'target_parameter_workspace_uninitialized', 'known': workspace_known})
    regions.sort(key=lambda item: item['base'])
    for index, region in enumerate(regions):
        region['index'] = index

    control_records = ledger.get('control_records', [])
    unknowns: List[Dict[str, Any]] = []
    for region in regions:
        unknown_count = region['size'] - len(region['known'])
        if unknown_count > 0:
            unknowns.append({'kind': 'sparse_memory_bytes', 'owner': region['owner'],
                             'base': region['base'], 'size': region['size'],
                             'unknown_bytes': unknown_count,
                             'exception': 'UNKNOWN_INITIAL_MEMORY'})
    if table_base_conflict:
        unknowns.append({'kind': 'handler_table_pointer_conflict',
                         'observed_values': sorted(table_values_all),
                         'reason': 'no majority vote; handler table slots left unknown'})
    for op_text, item in sorted(by_opcode.items(), key=lambda entry: int(entry[0])):
        if item['status'] != 'consistent_identity_action_unproven':
            unknowns.append({'kind': 'handler_mapping_conflict', 'opcode': int(op_text),
                             'addresses': item['addresses'],
                             'reason': 'different handlers observed; slot left unknown, no majority'})
        unknowns.append({'kind': 'handler_business_action', 'opcode': int(op_text),
                         'handler': item.get('handler'), 'addresses': item['addresses'],
                         'reason': 'identity only; action semantics are not implemented by 53'})
    if control_records:
        unknowns.append({
            'kind': 'pending_low_control_records',
            'count': len(control_records),
            'opcodes': [item['source']['opcode'] for item in control_records],
            'ledger_lines': [item['ledger_line'] for item in control_records],
            'reason': 'low opcode records below 12 legitimately have high_calls=[]; they are retained as control records and excluded from the high handler table',
        })
    for record_view in ledger.get('unresolved_high_records', []):
        source_view = record_view.get('source', {})
        ref_view = record_view.get('ref', {})
        unknowns.append({
            'kind': 'high_calls_missing',
            'ledger_line': record_view.get('ledger_line'),
            'parse_id': record_view.get('parse_id'),
            'opcode': source_view.get('opcode'),
            'ref_line': ref_view.get('line'),
            'reason': 'high opcode record has high_calls=[]; left unresolved, not used for bootstrap and not fabricated',
        })
    unknowns.extend([
        {'kind': 'scratch', 'reason': 'no typed scratch observation; not allocated and never zero-filled'},
        {'kind': 'bank_table', 'reason': 'no bank/array observation for the first command; MISSING_LIVE_ARRAY remains possible'},
        {'kind': 'expression_vm_state', 'reason': 'expr_cursor_addr/relocations/vm_max_steps are not proven for the first command'},
        {'kind': 'heap_and_callee_semantics', 'reason': 'not inferred from addresses or opcode names'},
        {'kind': 'capture_scope', 'reason': 'record-focused finite interval is not a full process memory dump'},
        {'kind': 'post_handler_data', 'reason': 'post/return events are retained only for comparison, never initial memory'},
    ])

    direct: List[Dict[str, Any]] = [
        {'field': 'ledger.parse_id', 'value': ledger['parse_id'], 'evidence': 'ledger:' + str(ledger['line_no']) + '.parse_id'},
        {'field': 'ledger.record_ctx', 'value': ledger['record_ctx'], 'evidence': 'ledger:' + str(ledger['line_no']) + '.record_ctx'},
        {'field': 'ledger.source_arg', 'value': ledger['source_arg'], 'evidence': 'ledger:' + str(ledger['line_no']) + '.source_arg'},
        {'field': 'binding.raw_base', 'value': source_base, 'evidence': 'ledger:' + str(ledger['line_no']) + '.binding.raw_base'},
        {'field': 'source.start', 'value': entry_offset, 'evidence': 'ledger:' + str(ledger['line_no']) + '.source.start'},
        {'field': 'pre.opcode', 'value': opcode, 'evidence': 'capture.pre.fields.opcode'},
        {'field': 'pre.handler_address', 'value': handler, 'evidence': 'capture.pre.fields.handler_address'},
        {'field': 'pre.handler_table', 'value': table_observed, 'evidence': 'capture.pre.fields.handler_table'},
        {'field': 'pre.param_base', 'value': param_base_observed, 'evidence': 'capture.pre.fields.param_base'},
        {'field': 'pre.param_count', 'value': param_count, 'evidence': 'capture.pre.fields.param_count'},
        {'field': 'pre.active_before', 'value': active_before, 'evidence': 'capture.pre.fields.active_before'},
    ]
    derived: List[Dict[str, Any]] = [
        {'field': 'entry_offset', 'value': entry_offset, 'reason': 'ledger source.start is the 52 exact-record dispatch cursor'},
        {'field': 'observed_entry_cursor_offset', 'value': parse_arg_offset,
         'reason': 'captured original parser argument coordinate; preserved separately from entry_offset'},
        {'field': 'entry', 'value': entry, 'reason': 'binding.raw_base + ledger source.start'},
        {'field': 'ctx+0x434', 'value': param_base, 'reason': 'canonical RLiveRecordGate parameter base pointer'},
        {'field': 'ctx+0x653c', 'value': table, 'reason': 'canonical RLiveRecordDispatchHigh handler table pointer'},
        {'field': 'ledger.control_record_count', 'value': len(control_records),
         'reason': 'low opcode paired records retained as control records; high handler table only maps observed high calls'},
    ]
    constructed: List[Dict[str, Any]] = []
    if table_constructed:
        constructed.append({'field': 'handler_table', 'value': table,
                            'reason': 'unsafe or conflicting observed table base; explicit virtual table'})
    if workspace_constructed:
        constructed.append({'field': 'parameter_workspace', 'value': param_base,
                            'reason': 'observed parameter base unsafe; virtual uninitialized workspace'})
    provenance = {'direct': direct, 'derived': derived, 'constructed': constructed, 'unknown': unknowns}
    warnings: List[str] = []
    if parse_arg_offset != entry_offset + 1:
        warnings.append('captured parser cursor ' + str(parse_arg_offset) + ' is not source.start+1; entry_offset remains ledger source.start ' + str(entry_offset))
    if record.get('end') != ledger['source']['end']:
        warnings.append('ledger source.end differs from bundle record end; bundle record is used for dispatch metadata only')
    if workspace_constructed:
        warnings.append('parameter workspace address was constructed; observed parameter base was unsafe')
    if control_records:
        warnings.append(str(len(control_records)) + ' low-opcode control record(s) retained with high_calls=[]; high handler table excludes them')
    for record_view in ledger.get('unresolved_high_records', []):
        warnings.append('high opcode record ledger_line=' + str(record_view.get('ledger_line'))
                        + ' has empty high_calls; left unresolved')

    observed = {
        'ledger': ledger_view,
        'parse_event': {'volume': captured['parse_event'].get('volume'),
                        'line': captured['parse_event'].get('line', ledger['ref']['line']),
                        'seq': captured['parse_event'].get('seq', ledger['ref']['seq']),
                        'fields': {'parse_id': parse_fields.get('parse_id'),
                                   'record_ctx': parse_fields.get('record_ctx'),
                                   'source_arg': parse_fields.get('source_arg'),
                                   'thread_id': parse_fields.get('thread_id')}},
        'first_pair': {'call_id': first_pair['call']['call_id'],
                       'pre_volume': first_pair['pre'].get('volume'),
                       'pre_line': first_pair['pre']['line'],
                       'pre_seq': first_pair['pre']['seq'],
                       'post_volume': first_pair['post'].get('volume'),
                       'post_line': first_pair['post']['line'],
                       'post_seq': first_pair['post']['seq'],
                       'post_pair_status': post_fields.get('pair_status')},
        'pre_fields': {'opcode': opcode, 'handler_address': handler,
                       'handler_table': table_observed, 'param_base': param_base_observed,
                       'param_count': param_count, 'active_before': active_before,
                       'record_ctx': ledger['record_ctx']},
        'parameter_capture': param_capture,
        'post_handler_comparison': post_comparison,
        'return_comparison': return_comparison,
        'capture_files': captured['capture_files'],
        'capture_interval': captured['interval'],
    }

    source_region = {'base': source_base, 'size': source_size, 'writable': 0,
                     'owner': '52_RScenePlayerBuildMemory',
                     'adapter': 'RSceneSparseReadSourceBytes',
                     'same_range_reused': True, 'duplicate_region': False,
                     'reason': '52 loader creates the source range; attach adopts the same range'}
    sparse_memory = {
        'policy': 'UNKNOWN_INITIAL_MEMORY',
        'source_region': source_region,
        'regions': regions,
        'runtime_param_base': param_base,
        'runtime_handler_table': table,
        'target_workspaces': [{'owner': 'parameter_workspace', 'base': param_base, 'size': workspace_size}],
        'unknown_policy': 'allocated but unwritten bytes throw UNKNOWN_INITIAL_MEMORY; dirty writes are readable',
        'source_mapped_by': '52 RScenePlayerBuildMemory; adopted same range by RSceneSparseAttachWorld',
    }

    initial = {
        'schema': SCHEMA,
        'origin': 'observed_partial',
        'complete': False,
        'synthetic': False,
        'source_sha256': bundle.source_sha256,
        'bundle': {'id': bundle.bundle_id, 'source_name': bundle.source_name,
                   'source_size': bundle.source_size, 'source_sha256': bundle.source_sha256,
                   'manifest_path': bundle.manifest_path},
        'capture_identity': {'run_id': ledger['run_id'], 'pid': ledger['pid'], 'tid': ledger['thread_id']},
        'ledger': ledger_view,
        'entry': entry,
        'entry_offset': entry_offset,
        'observed_entry_cursor_offset': parse_arg_offset,
        'observed_record_parse_arg': source_arg_absolute,
        'source_load_base': source_base,
        'ctx': ctx,
        'observed_param_base': param_base_observed,
        'runtime_param_base': param_base,
        'observed_handler_table': table_observed,
        'runtime_handler_table': table,
        'native_handlers': native_handlers,
        'native_invoke': None,
        'memory': [],
        'include_source_region': 1,
        'sparse_memory': sparse_memory,
        'handlers': {'by_opcode': by_opcode, 'native_handlers': native_handlers,
                     'business_actions_proven': False,
                     'table_base_conflict': table_base_conflict,
                     'observed_table_values': sorted(table_values_all),
                     'low_control_record_count': len(control_records),
                     'only_high_opcodes_mapped': True},
        'first_expected_block': first_expected_block,
        'observed': observed,
        'provenance': provenance,
        'unknowns': unknowns,
        'warnings': warnings,
        'memory_construction': {'initial_memory_passed_to_52': [], 'attach_required': True,
                                'attach_function': 'RSceneSparseAttachWorld',
                                'source_region_is_not_duplicated': True},
        'runtime': {'initial_state_builder': 'RSceneSparseBuildInitialState',
                    'real_52_create_world': 'RScenePlayerCreateWorld(state, initial_state)',
                    'post_create_attach': 'RSceneSparseAttachWorld(state, world, spec)',
                    'create_and_attach': 'RSceneSparseCreateWorld(state, bundle, spec)',
                    'spec_global': 'RSceneSparseInitialMemorySpec',
                    'unknown_exception': 'UNKNOWN_INITIAL_MEMORY',
                    'handler_guard_exception': 'BLOCKED_HANDLER_ACTION_UNPROVEN'},
    }

    spec = {
        'schema': TJS_SCHEMA,
        'version': TJS_SCHEMA,
        'owner': 'observed_partial:' + bundle.bundle_id,
        'origin': 'observed_partial',
        'synthetic': 0,
        'complete': 0,
        'bundle_id': bundle.bundle_id,
        'source_sha256': bundle.source_sha256,
        'source_size': bundle.source_size,
        'source_cache_key': bundle.bundle_id + ':' + bundle.source_sha256,
        'source_load_base': source_base,
        'source_region_owner': '52_RScenePlayerBuildMemory',
        'entry': entry,
        'entry_offset': entry_offset,
        'observed_entry_cursor_offset': parse_arg_offset,
        'ctx': ctx,
        'observed_param_base': param_base_observed,
        'runtime_param_base': param_base,
        'observed_handler_table': table_observed,
        'runtime_handler_table': table,
        'regions': regions,
        'native_handlers': native_handlers,
        'provenance': provenance,
        'unknowns': unknowns,
        'first_expected_block': first_expected_block,
        'observed_summary': {'ledger': ledger_view,
                             'first_pair': observed['first_pair'],
                             'pre_fields': observed['pre_fields'],
                             'parameter_runtime_slots': param_capture.get('runtime_param_slots', []),
                             'parameter_used_as_initial_memory': False},
    }

    manifest = {
        'schema': MANIFEST_SCHEMA,
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'generator': {'name': os.path.basename(__file__),
                      'sha256': sha256_file(os.path.abspath(__file__)),
                      'argv': argv},
        'status': {'implemented': True, 'executed_here': False,
                   'origin': 'observed_partial', 'scene_complete': False,
                   'root_must_run': True},
        'inputs': {
            'bundle': {'path': bundle.path, 'manifest_path': bundle.manifest_path,
                       'manifest_sha256': bundle.manifest_sha256,
                       'records_path': bundle.records_path,
                       'source_sha256': bundle.source_sha256,
                       'source_size': bundle.source_size},
            'ledger': {'path': os.path.abspath(ledger['ledger_path']),
                       'sha256': ledger['ledger_sha256'],
                       'line': ledger['line_no'], 'type': ledger['type'],
                       'parse_id': ledger['parse_id'], 'pair_status': ledger['pair_status']},
            'capture_files': captured['capture_files'],
            'tjs_template': {'path': os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                  'templates', 'r_scene_sparse_initial_memory.tjs'),
                             'sha256': template_sha},
        },
        'closure': {'source_sha256': bundle.source_sha256,
                    'refs': {'parse': ledger['ref'], 'pre': observed['first_pair'],
                             'return': ledger['return_ref']},
                    'capture_volumes': [item['name'] for item in captured['interval'].get('volumes', [])],
                    'high_calls': ledger['high_calls'],
                    'identity': initial['capture_identity'],
                    'closed': True,
                    'candidate_count': ledger['candidate_count'],
                    'control_record_count': len(control_records),
                    'unresolved_high_record_count': len(ledger.get('unresolved_high_records', []))},
        'observations': {'ledger': ledger_view,
                         'first_pair': observed['first_pair'],
                         'pre_fields': observed['pre_fields'],
                         'parameter_capture': param_capture,
                         'post_handler_comparison': post_comparison,
                         'return_comparison': return_comparison,
                         'capture_interval': captured['interval']},
        'memory': {'origin': 'observed_partial', 'policy': 'UNKNOWN_INITIAL_MEMORY',
                   'regions': regions, 'source_region': source_region,
                   'runtime_param_base': param_base, 'runtime_handler_table': table},
        'handlers': {'by_opcode': by_opcode, 'native_handlers': native_handlers,
                     'table_base_conflict': table_base_conflict,
                     'low_control_record_count': len(control_records),
                     'only_high_opcodes_mapped': True,
                     'unproven_actions_blocked': True},
        'first_expected_block': first_expected_block,
        'unknowns': unknowns, 'warnings': warnings,
        'acceptance': {'generation_success_is_not_scene_completion': True,
                       'real_scene_complete': False,
                       'expected_partial_block': True,
                       'fake_handler_action_registered': False,
                       'all_zero_memory_substituted': False,
                       'unknown_reads_throw': 'UNKNOWN_INITIAL_MEMORY',
                       'post_handler_values_used_as_initial': False,
                       'parameter_first_2n_abi_words': True,
                       'low_opcode_control_records_preserved': True,
                       'high_handler_table_excludes_low_controls': True,
                       'cross_volume_capture_supported': True,
                       'raw_high_post_pair_status_protocols': 'matched_or_paired_after_identity_closure'},
        'outputs': {},
    }

    initial_text = json.dumps(initial, ensure_ascii=False, indent=2, sort_keys=False) + LF
    tjs_text = render_tjs(spec)
    probe_text = build_probe_fixture(spec)
    case_ids_text = json.dumps(PROBE_CASE_IDS, ensure_ascii=False, indent=2) + LF
    manifest['outputs'] = {
        'initial_state.json': {'sha256': sha256_bytes(initial_text.encode('utf-8')),
                               'size': len(initial_text.encode('utf-8'))},
        'r_scene_sparse_initial_memory.tjs': {'sha256': sha256_bytes(tjs_text.encode('utf-8')),
                                              'size': len(tjs_text.encode('utf-8'))},
        'r_scene_sparse_probe_fixture.tjs': {'sha256': sha256_bytes(probe_text.encode('utf-8')),
                                             'size': len(probe_text.encode('utf-8'))},
        'probe_case_ids.json': {'sha256': sha256_bytes(case_ids_text.encode('utf-8')),
                                'size': len(case_ids_text.encode('utf-8'))},
    }
    return {'initial': initial, 'initial_text': initial_text, 'tjs_text': tjs_text,
            'probe_text': probe_text, 'case_ids_text': case_ids_text,
            'manifest': manifest, 'template_sha': template_sha, 'spec': spec}


PROBE_TEMPLATE = r'''// Generated diagnostic probe for 53 observed_partial sparse bootstrap.
// It is not a new runner.  The existing r_native_index_query_target_verify.py
// loads canonical R, optional 54, 52 player/host/data and the generated sparse
// module, then calls RNIFixtureMain().  Cases use the existing C0 nonce lines.
// A blocked/unknown result is reported as blocked; it is never a business success.

var R53ProbeVersion = 'r53-probe/1';
var R53ProbeExpected = @@EXPECTED@@;
var R53ProbeCaseIds = @@CASE_IDS@@;
var R53ProbeNonce = 'r53probe';
var R53ProbeTotal = 0;
var R53ProbePass = 0;
var R53ProbeFail = 0;

function R53ProbeIsMissing(v)
{
    var t = typeof v;
    return (t == 'void' || t == 'undefined' || t == 'Undefined' || v === null);
}

function R53ProbeInt(v, fallback)
{
    if(typeof v == 'Integer') return v;
    return fallback;
}

function R53ProbeText(v, fallback)
{
    if(typeof v == 'String') return v;
    return fallback;
}

function R53ProbeOneLine(v)
{
    if(R53ProbeIsMissing(v)) return '';
    var text = '' + v;
    var out = '';
    var i = 0;
    while(i < text.length)
    {
        var ch = text.charAt(i);
        if(ch == '\n' || ch == '\r') out = out + ' ';
        else out = out + ch;
        i = i + 1;
    }
    if(out.length > 240) out = out.substring(0, 240);
    return out;
}

function R53ProbeErrorMessage(e)
{
    if(R53ProbeIsMissing(e)) return 'void';
    if(typeof e.message == 'String') return R53ProbeOneLine(e.message);
    return R53ProbeOneLine(e);
}

function R53ProbeEmit(caseId, ok, detail)
{
    R53ProbeTotal = R53ProbeTotal + 1;
    var suffix = '';
    if(!R53ProbeIsMissing(detail) && ('' + detail) != '') suffix = ' ' + R53ProbeOneLine(detail);
    if(ok == 1)
    {
        R53ProbePass = R53ProbePass + 1;
        Debug.message('C0_CASE ' + R53ProbeNonce + ' ' + caseId + ' PASS' + suffix);
    }
    else
    {
        R53ProbeFail = R53ProbeFail + 1;
        Debug.message('C0_CASE ' + R53ProbeNonce + ' ' + caseId + ' FAIL' + suffix);
    }
}

function R53ProbeBlockCode(st)
{
    if(R53ProbeIsMissing(st) || R53ProbeIsMissing(st.first_block)) return '';
    return R53ProbeText(st.first_block.code, '');
}

function R53ProbeBlockMessage(st)
{
    if(R53ProbeIsMissing(st) || R53ProbeIsMissing(st.first_block)) return '';
    return R53ProbeText(st.first_block.message, '');
}

function R53ProbeBlockOffset(st)
{
    if(R53ProbeIsMissing(st) || R53ProbeIsMissing(st.first_block)) return -1;
    return R53ProbeInt(st.first_block.source_offset, -1);
}

function R53ProbeBlockOpcode(st)
{
    if(R53ProbeIsMissing(st) || R53ProbeIsMissing(st.first_block)) return -1;
    return R53ProbeInt(st.first_block.opcode, -1);
}

function R53ProbeFindBundle(spec)
{
    if(R53ProbeIsMissing(spec) || R53ProbeIsMissing(spec.bundle_id)) return void;
    if(!R53ProbeIsMissing(global.RScenePlayerGetBundle))
    {
        try { return global.RScenePlayerGetBundle('' + spec.bundle_id); } catch(e) { }
    }
    if(!R53ProbeIsMissing(global.RSceneBundleData) && !R53ProbeIsMissing(global.RSceneBundleData.count))
    {
        var i = 0;
        while(i < global.RSceneBundleData.count)
        {
            var b = global.RSceneBundleData[i];
            if(!R53ProbeIsMissing(b) && !R53ProbeIsMissing(b.id) && ('' + b.id) == ('' + spec.bundle_id)) return b;
            i = i + 1;
        }
    }
    return void;
}

function R53ProbeStatusFor(state, world)
{
    if(R53ProbeIsMissing(state) || R53ProbeIsMissing(world)) return void;
    if(!R53ProbeIsMissing(global.RSceneSparseStatus)) return global.RSceneSparseStatus(state, world);
    if(!R53ProbeIsMissing(global.RScenePlayerStatus)) return global.RScenePlayerStatus(state, world.id);
    return void;
}

// Merge only through the existing 54 registration interface.  This function
// does not implement any native text/audio handler.  If 54 is absent, actions
// remain empty and 52 reaches its explicit blocked identity path.
function R53ProbeMergeRegisteredActions(spec)
{
    var result = %[available:0, installed:0, merged:0, error:''];
    if(R53ProbeIsMissing(global.RSourceTextRecordInstall)) return result;
    result.available = 1;
    if(R53ProbeIsMissing(spec) || R53ProbeIsMissing(spec.native_handlers)) return result;
    if(R53ProbeIsMissing(global.RSceneEngineHostRegisterAction))
    {
        result.error = 'RSceneEngineHostRegisterAction missing';
        return result;
    }
    var descriptors = void;
    try
    {
        descriptors = global.RSourceTextRecordInstall(global.RSceneEngineHostRegisterAction);
        result.installed = 1;
    }
    catch(e)
    {
        result.error = R53ProbeErrorMessage(e);
        return result;
    }
    if(R53ProbeIsMissing(descriptors) || R53ProbeIsMissing(descriptors.count)) return result;
    var i = 0;
    while(i < spec.native_handlers.count)
    {
        var h = spec.native_handlers[i];
        if(!R53ProbeIsMissing(h))
        {
            var j = 0;
            while(j < descriptors.count)
            {
                var d = descriptors[j];
                if(!R53ProbeIsMissing(d) && !R53ProbeIsMissing(d.address) && !R53ProbeIsMissing(d.action)
                 && R53ProbeInt(d.address, -1) == R53ProbeInt(h.address, -2)
                 && R53ProbeText(d.action, '') != '')
                {
                    h.action = '' + d.action;
                    h.blocked = 0;
                    h.action_registered = 1;
                    h.status = 'identity_and_registered_proven_action';
                    result.merged = result.merged + 1;
                }
                j = j + 1;
            }
        }
        i = i + 1;
    }
    return result;
}

function R53ProbeMain(nonce)
{
    R53ProbeNonce = R53ProbeText(nonce, 'r53probe');
    R53ProbeTotal = 0;
    R53ProbePass = 0;
    R53ProbeFail = 0;
    Debug.message('C0_BEGIN ' + R53ProbeNonce);

    var spec = void;
    var bundle = void;
    var state = void;
    var world = void;
    var setupError = '';
    var actions = %[available:0, installed:0, merged:0, error:''];
    if(!R53ProbeIsMissing(global.RSceneSparseInitialMemorySpec))
        spec = global.RSceneSparseInitialMemorySpec;
    actions = R53ProbeMergeRegisteredActions(spec);

    if(R53ProbeIsMissing(global.RScenePlayerCreate) || R53ProbeIsMissing(global.RSceneEngineHostMakeBackend)
     || R53ProbeIsMissing(global.RSceneSparseCreateWorld))
        setupError = '52 player/host or generated sparse module missing';
    else
    {
        try
        {
            bundle = R53ProbeFindBundle(spec);
            if(R53ProbeIsMissing(bundle)) throw new global.Exception('R53_PROBE_BUNDLE_MISSING');
            var backend = global.RSceneEngineHostMakeBackend('memory', %[fixture_only:1, r53_probe:1, real_audio_visual:0]);
            state = global.RScenePlayerCreate(bundle, backend, %[]);
            world = global.RSceneSparseCreateWorld(state, bundle, spec);
            if(R53ProbeIsMissing(world)) throw new global.Exception('R53_PROBE_WORLD_MISSING');
        }
        catch(e)
        {
            setupError = R53ProbeErrorMessage(e);
        }
    }

    var initialCursor = -1;
    var initialSourceBase = -1;
    if(!R53ProbeIsMissing(world))
    {
        initialCursor = R53ProbeInt(world.cursor, -1);
        initialSourceBase = R53ProbeInt(world.source_base, -1);
    }

    var unknownOk = 0;
    var unknownDetail = '';
    var writeOk = 0;
    var writeDetail = '';
    var probeAddress = -1;
    if(R53ProbeIsMissing(world) || R53ProbeIsMissing(world.memory) || R53ProbeIsMissing(spec)
     || R53ProbeIsMissing(spec.runtime_param_base))
    {
        unknownDetail = 'world/workspace missing';
        writeDetail = unknownDetail;
    }
    else if(R53ProbeIsMissing(global.RMemoryRead8) || R53ProbeIsMissing(global.RMemoryWrite8))
    {
        unknownDetail = 'canonical RMemoryRead8/Write8 missing';
        writeDetail = unknownDetail;
    }
    else
    {
        probeAddress = R53ProbeInt(spec.runtime_param_base, -1) + 0x80;
        try
        {
            var unexpected = global.RMemoryRead8(world.memory, probeAddress);
            unknownDetail = 'unexpected readable value=' + unexpected;
        }
        catch(e1)
        {
            var m1 = R53ProbeErrorMessage(e1);
            if(m1.indexOf('UNKNOWN_INITIAL_MEMORY') >= 0) unknownOk = 1;
            else unknownDetail = m1;
        }
        try
        {
            global.RMemoryWrite8(world.memory, probeAddress, 90);
            var value = global.RMemoryRead8(world.memory, probeAddress);
            var nextUnknown = 0;
            try { global.RMemoryRead8(world.memory, probeAddress + 1); }
            catch(e2) { if(R53ProbeErrorMessage(e2).indexOf('UNKNOWN_INITIAL_MEMORY') >= 0) nextUnknown = 1; }
            if(value == 90 && nextUnknown == 1) writeOk = 1;
            else writeDetail = 'value=' + value + ' nextUnknown=' + nextUnknown;
        }
        catch(e3)
        {
            writeDetail = R53ProbeErrorMessage(e3);
        }
    }

    var runError = '';
    var beforeStatus = R53ProbeStatusFor(state, world);
    if(R53ProbeIsMissing(state) || R53ProbeIsMissing(world))
        runError = setupError;
    else if(!R53ProbeIsMissing(global.RScenePlayerRun))
    {
        try { var runStatus = global.RScenePlayerRun(state, 1); }
        catch(e4) { runError = R53ProbeErrorMessage(e4); }
    }
    else if(!R53ProbeIsMissing(global.RScenePlayerStep))
    {
        try { var stepStatus = global.RScenePlayerStep(state, world.id); }
        catch(e5) { runError = R53ProbeErrorMessage(e5); }
    }
    else runError = 'RScenePlayerRun/Step missing';

    var st = R53ProbeStatusFor(state, world);
    var terminal = R53ProbeText(st.terminal, 'unavailable');
    var completed = R53ProbeInt(st.completed, 0);
    var fullScene = R53ProbeInt(st.full_scene_complete, 0);
    var steps = R53ProbeInt(st.steps, R53ProbeInt(world.steps, 0));
    var statusOffset = R53ProbeInt(st.source_offset, -1);
    var blockCode = R53ProbeBlockCode(st);
    var blockMessage = R53ProbeBlockMessage(st);
    var blockOffset = R53ProbeBlockOffset(st);
    var blockOpcode = R53ProbeBlockOpcode(st);
    var firstOpcode = blockOpcode;
    if(firstOpcode < 0) firstOpcode = R53ProbeInt(R53ProbeExpected.first_opcode, -1);
    var cursorOffset = -1;
    if(!R53ProbeIsMissing(world) && initialSourceBase >= 0 && !R53ProbeIsMissing(world.cursor))
        cursorOffset = R53ProbeInt(world.cursor, -1) - initialSourceBase;

    var actualTerminal = 'unknown';
    if(!R53ProbeIsMissing(st) && !R53ProbeIsMissing(st.terminal))
    {
        actualTerminal = R53ProbeOneLine(st.terminal);
        if(actualTerminal == '') actualTerminal = 'unknown';
    }
    var actualCode = 'unknown';
    if(blockCode != '') actualCode = R53ProbeOneLine(blockCode);
    var actualMessage = 'unknown';
    if(blockMessage != '') actualMessage = R53ProbeOneLine(blockMessage);
    var blockHandler = -1;
    if(!R53ProbeIsMissing(st) && !R53ProbeIsMissing(st.first_block))
    {
        blockHandler = R53ProbeInt(st.first_block.handler_address, -1);
        if(blockHandler < 0) blockHandler = R53ProbeInt(st.first_block.handler, -1);
    }
    var actualSteps = -1;
    if(!R53ProbeIsMissing(st) && !R53ProbeIsMissing(st.steps))
        actualSteps = R53ProbeInt(st.steps, -1);
    else if(!R53ProbeIsMissing(world) && !R53ProbeIsMissing(world.steps))
        actualSteps = R53ProbeInt(world.steps, -1);
    var actualCursor = -1;
    if(!R53ProbeIsMissing(st) && !R53ProbeIsMissing(st.cursor))
        actualCursor = R53ProbeInt(st.cursor, -1);
    else if(!R53ProbeIsMissing(world) && !R53ProbeIsMissing(world.cursor))
        actualCursor = R53ProbeInt(world.cursor, -1);
    Debug.message('R53_ACTUAL_STATUS ' + R53ProbeNonce
        + ' terminal=' + actualTerminal
        + ' code=' + actualCode
        + ' message=' + actualMessage
        + ' sourceoffset=' + ((blockOffset >= 0) ? ('' + blockOffset) : 'unknown')
        + ' opcode=' + ((blockOpcode >= 0) ? ('' + blockOpcode) : 'unknown')
        + ' handler=' + ((blockHandler >= 0) ? ('' + blockHandler) : 'unknown')
        + ' steps=' + ((actualSteps >= 0) ? ('' + actualSteps) : 'unknown')
        + ' cursor=' + ((actualCursor >= 0) ? ('' + actualCursor) : 'unknown'));

    Debug.message('[r53-probe] status=' + terminal + ' completed=' + completed
        + ' full_scene_complete=' + fullScene + ' steps=' + steps
        + ' source_offset=' + statusOffset + ' cursor_offset=' + cursorOffset
        + ' opcode=' + firstOpcode + ' first_block=' + blockCode
        + ' block_offset=' + blockOffset + ' block_message=' + R53ProbeOneLine(blockMessage));
    Debug.message('[r53-probe] entry_offset=' + R53ProbeInt(R53ProbeExpected.entry_offset, -1)
        + ' observed_cursor=' + R53ProbeInt(R53ProbeExpected.observed_entry_cursor_offset, -1)
        + ' actions54=' + actions.available + '/' + actions.installed + '/' + actions.merged
        + ' action_error=' + R53ProbeOneLine(actions.error));

    var entryOk = 0;
    if(!R53ProbeIsMissing(spec)
     && R53ProbeInt(spec.entry_offset, -1) == R53ProbeInt(R53ProbeExpected.entry_offset, -2)
     && R53ProbeInt(spec.observed_entry_cursor_offset, -1) == R53ProbeInt(R53ProbeExpected.observed_entry_cursor_offset, -2)
     && R53ProbeInt(spec.entry, -1) == R53ProbeInt(R53ProbeExpected.entry, -2)
     && initialCursor == R53ProbeInt(R53ProbeExpected.entry, -3))
        entryOk = 1;
    R53ProbeEmit(R53ProbeCaseIds[0], unknownOk, 'addr=' + probeAddress + ' ' + unknownDetail);
    R53ProbeEmit(R53ProbeCaseIds[1], writeOk, 'addr=' + probeAddress + ' ' + writeDetail);
    R53ProbeEmit(R53ProbeCaseIds[2], entryOk,
        'entry_offset=' + R53ProbeInt(R53ProbeExpected.entry_offset, -1)
        + ' observed_cursor=' + R53ProbeInt(R53ProbeExpected.observed_entry_cursor_offset, -1));

    var worldOk = 0;
    if(!R53ProbeIsMissing(world)
     && R53ProbeInt(world.initialized, 0) == 1
     && R53ProbeText(world.init_origin, '') == 'observed_partial'
     && R53ProbeInt(world.r_scene_sparse_attached, 0) == 1
     && !R53ProbeIsMissing(world.memory)
     && R53ProbeInt(world.ctx, -1) == R53ProbeInt(R53ProbeExpected.ctx, -2)
     && R53ProbeInt(world.source_base, -1) == R53ProbeInt(R53ProbeExpected.source_load_base, -2))
        worldOk = 1;
    R53ProbeEmit(R53ProbeCaseIds[3], worldOk, 'setup=' + R53ProbeOneLine(setupError));

    var attemptOk = 0;
    if(runError == '' && !R53ProbeIsMissing(world) && R53ProbeInt(world.steps, 0) >= 1) attemptOk = 1;
    R53ProbeEmit(R53ProbeCaseIds[4], attemptOk, 'steps=' + steps + ' run_error=' + R53ProbeOneLine(runError));

    var truthful = 1;
    if(R53ProbeIsMissing(st)) truthful = 0;
    if(completed == 1 && (terminal != 'complete' || fullScene != 1)) truthful = 0;
    if(fullScene == 1 && (terminal != 'complete' || completed != 1)) truthful = 0;
    if(terminal == 'blocked' && (R53ProbeIsMissing(st.first_block) || completed != 0)) truthful = 0;
    if(R53ProbeInt(st.final_scene_success_claimed, 0) != 0) truthful = 0;
    var guardText = blockCode + ' ' + blockMessage;
    if(guardText.indexOf('UNKNOWN_INITIAL_MEMORY') >= 0 || guardText.indexOf('BLOCKED_HANDLER_ACTION_UNPROVEN') >= 0)
    {
        if(terminal != 'blocked' || completed != 0 || fullScene != 0) truthful = 0;
    }
    R53ProbeEmit(R53ProbeCaseIds[5], truthful, 'terminal=' + terminal + ' block=' + blockCode);

    var noFalse = 0;
    if(!R53ProbeIsMissing(st) && R53ProbeInt(st.final_scene_success_claimed, 0) == 0)
    {
        var sourceEof = (terminal == 'complete' && !R53ProbeIsMissing(world)
                         && R53ProbeInt(world.cursor, -1) == R53ProbeInt(world.source_end, -2));
        if(fullScene == 0 && completed == 0) noFalse = 1;
        else if(fullScene == 1 && completed == 1 && sourceEof == 1) noFalse = 1;
        else noFalse = 0;
    }
    R53ProbeEmit(R53ProbeCaseIds[6], noFalse,
        'full_scene_complete=' + fullScene + ' source_eof=' + ((terminal == 'complete') ? 1 : 0)
        + ' real_scene_complete=0_unless_natural_eof');

    var verdict = (R53ProbeFail == 0) ? 'PASS' : 'FAIL';
    Debug.message('C0_VERDICT ' + R53ProbeNonce + ' ' + verdict
        + ' ' + R53ProbePass + '/' + R53ProbeTotal);
    return 1;
}

function RNIFixtureMain()
{
    var nonce = 'r53probe';
    try
    {
        if(!R53ProbeIsMissing(global.RNI_Nonce) && ('' + global.RNI_Nonce) != '')
            nonce = '' + global.RNI_Nonce;
    }
    catch(e) { }
    return R53ProbeMain(nonce);
}
'''


def build_probe_fixture(spec: Dict[str, Any]) -> str:
    expected = {
        'bundle_id': spec['bundle_id'],
        'source_sha256': spec['source_sha256'],
        'source_size': spec['source_size'],
        'entry': spec['entry'],
        'entry_offset': spec['entry_offset'],
        'observed_entry_cursor_offset': spec['observed_entry_cursor_offset'],
        'source_load_base': spec['source_load_base'],
        'ctx': spec['ctx'],
        'first_opcode': spec['first_expected_block']['opcode'],
        'first_handler': spec['first_expected_block']['handler_address'],
        'origin': 'observed_partial',
        'complete': 0,
    }
    text = PROBE_TEMPLATE.replace('@@EXPECTED@@', tjs_value(expected))
    text = text.replace('@@CASE_IDS@@', tjs_value(PROBE_CASE_IDS))
    if '@@' in text:
        fail('PROBE_TEMPLATE_MARKER_LEFT', 'probe template')
    return text


def validate_workspace(args) -> Tuple[str, str]:
    workspace = os.path.abspath(args.workspace)
    out = os.path.abspath(args.out)
    if not os.path.isdir(workspace):
        fail('WORKSPACE_NOT_FOUND', workspace)
    if drive_of(workspace) != 'E:':
        fail('E_WORKSPACE_REQUIRED', 'workspace must be on E:, got ' + drive_of(workspace) + ': ' + workspace)
    if not inside(out, workspace) or out == workspace:
        fail('OUT_NOT_INSIDE_WORKSPACE', out)
    if os.path.exists(out):
        if not os.path.isdir(out):
            fail('OUT_NOT_FRESH', out + ' exists and is not a directory')
        if os.listdir(out):
            fail('OUT_NOT_FRESH', out + ' is not empty')
    if not os.path.isfile(args.ledger):
        fail('LEDGER_NOT_FOUND', args.ledger)
    if not os.path.exists(args.capture):
        fail('CAPTURE_PATH_NOT_FOUND', args.capture)
    if not os.path.exists(args.bundle):
        fail('BUNDLE_PATH_NOT_FOUND', args.bundle)
    return workspace, out


def run_build(args) -> Dict[str, Any]:
    workspace, out = validate_workspace(args)
    bundle = load_bundle(args.bundle)
    ledger_lines, ledger_sha, ledger_size = read_ledger(args.ledger)
    ledger = select_ledger_record(ledger_lines, bundle, args)
    ledger['ledger_path'] = os.path.abspath(args.ledger)
    ledger['ledger_sha256'] = ledger_sha
    ledger['ledger_size'] = ledger_size
    line_base = args.line_base if args.line_base is not None else 1
    captured = scan_capture(args.capture, ledger, line_base)
    template_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 'templates', 'r_scene_sparse_initial_memory.tjs')
    template_sha = sha256_file(template_path)
    built = build_initial_state(bundle, ledger, captured, template_sha, list(sys.argv[1:]))
    built['out'] = out
    built['workspace'] = workspace
    built['bundle'] = bundle
    built['ledger'] = ledger
    built['captured'] = captured
    return built


def write_outputs(built: Dict[str, Any]) -> List[str]:
    out = built['out']
    if os.path.exists(out):
        if not os.path.isdir(out):
            fail('OUT_NOT_FRESH', out)
        if os.listdir(out):
            fail('OUT_NOT_FRESH', out)
    else:
        os.makedirs(out, exist_ok=False)
    paths = [
        ('initial_state.json', built['initial_text']),
        ('r_scene_sparse_initial_memory.tjs', built['tjs_text']),
        ('manifest.json', json.dumps(built['manifest'], ensure_ascii=False, indent=2, sort_keys=False) + LF),
        ('r_scene_sparse_probe_fixture.tjs', built['probe_text']),
        ('probe_case_ids.json', built['case_ids_text']),
    ]
    written: List[str] = []
    for name, text in paths:
        path = os.path.join(out, name)
        with open(path, 'wb') as handle:
            handle.write(text.encode('utf-8'))
        written.append(path)
    return written


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description='Build observed_partial R scene sparse initial state and diagnostic probe')
    parser.add_argument('--bundle', required=True, help='52 manifest.json or bundle directory; read-only')
    parser.add_argument('--ledger', required=True, help='D173 record_events.jsonl; read-only')
    parser.add_argument('--capture', required=True, help='raw capture events directory, capture root, or referenced JSONL; read-only')
    parser.add_argument('--out', required=True, help='fresh output directory inside --workspace')
    parser.add_argument('--workspace', required=True, help='E: workspace containing --out')
    parser.add_argument('--run-id', default=None)
    parser.add_argument('--pid', type=int, default=None)
    parser.add_argument('--tid', type=int, default=None)
    parser.add_argument('--scene', default=None)
    parser.add_argument('--line-base', type=int, choices=(0, 1), default=None)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    try:
        built = run_build(args)
        paths = write_outputs(built)
        initial = built['initial']
        summary = {'ok': True, 'origin': initial['origin'], 'complete': False,
                   'out': built['out'], 'source_sha256': initial['source_sha256'],
                   'bundle_id': initial['bundle']['id'],
                   'entry_offset': initial['entry_offset'],
                   'observed_entry_cursor_offset': initial['observed_entry_cursor_offset'],
                   'ledger_parse_id': initial['ledger']['parse_id'],
                   'control_record_count': initial['ledger']['control_record_count'],
                   'capture_volume_count': initial['observed']['capture_interval'].get('volume_count', 1),
                   'first_expected_block': initial['first_expected_block'],
                   'native_handler_count': len(initial['native_handlers']),
                   'unknown_count': len(initial['unknowns']),
                   'probe_case_ids': PROBE_CASE_IDS,
                   'outputs': paths}
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
        else:
            print('[r53] generated observed_partial initial state: ' + built['out'])
            print('[r53] source sha256=' + initial['source_sha256'] + ' entry_offset=' + str(initial['entry_offset']))
            print('[r53] observed parser cursor offset=' + str(initial['observed_entry_cursor_offset']))
            print('[r53] first block reason=' + str(initial['first_expected_block'].get('reason')))
            print('[r53] scene complete=false; root must run the generated probe and judge')
        return 0
    except BuildError as exc:
        print('[r53][FATAL] ' + exc.code + (': ' + exc.detail if exc.detail else ''), file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001
        print('[r53][FATAL] INTERNAL: ' + type(exc).__name__ + ': ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
