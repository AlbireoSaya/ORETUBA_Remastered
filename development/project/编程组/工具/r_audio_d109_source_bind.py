#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''D109 local source binding for D67 handler RVA 0x264A0. Local only.'''

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HANDLER_RVA = 0x264A0
EXPECTED_HANDLER_CALLS = 28
MAX_NUL_SCAN = 256
BSLASH = chr(92)
NEWLINE = chr(10)
NUL = bytes([0])

SCRIPT_PATH = Path(__file__).resolve()
ASSEMBLED_DIR = SCRIPT_PATH.parent
W = ASSEMBLED_DIR.parent
ROOT = W.parents[2]
CATALOG_DIR = W / 'd67-native-source-catalog-d52-20261023-01'
RESOURCE_DIR = W / 'd100-resource-native-spans-d52-20261023-01'
CATALOG_PATH = CATALOG_DIR / 'native_calls.jsonl'
COVERAGE_PATH = CATALOG_DIR / 'coverage.json'
PROVENANCE_PATH = CATALOG_DIR / 'provenance.json'
RESOURCE_SPANS_PATH = RESOURCE_DIR / 'resource_native_spans.jsonl'
D100_SUMMARY_PATH = RESOURCE_DIR / 'summary.json'
SOURCE_ROOT = ROOT / '工程' / '我们没有翅膀R' / '语料' / 'R版SCRIPT'


class ValidationError(RuntimeError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


def as_int(value: Any, label: str) -> int:
    if isinstance(value, bool):
        raise ValidationError(label + ' is bool, not int')
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        require(text != '', label + ' empty')
        sign = 1
        body = text
        if body[0] in '+-':
            if body[0] == '-':
                sign = -1
            body = body[1:]
        if body.startswith('0x') or body.startswith('0X'):
            require(len(body) > 2, label + ' bad hex')
            digits = body[2:]
            require(all(ch in '0123456789abcdefABCDEF' for ch in digits), label + ' bad hex')
            return sign * int(digits, 16)
        require(body.isdigit(), label + ' not int')
        return sign * int(body, 10)
    raise ValidationError(label + ' unsupported type')


def as_u32(value: Any, label: str) -> int:
    result = as_int(value, label)
    if result < 0:
        result = result & 0xFFFFFFFF
    require(0 <= result <= 0xFFFFFFFF, label + ' u32 range')
    return result


def sha256_file(path: Path) -> Tuple[int, str]:
    digest = hashlib.sha256()
    total = 0
    with path.open('rb') as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            digest.update(chunk)
    return total, digest.hexdigest()


def sha256_str(value: str) -> str:
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def rel_to(base: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except Exception:
        return path.name


class InputRegistry:
    def __init__(self) -> None:
        self.entries: Dict[str, Dict[str, Any]] = {}

    def register(self, path: Path) -> Dict[str, Any]:
        candidate = Path(path)
        require(candidate.exists(), 'input missing: ' + str(candidate))
        require(candidate.is_file(), 'input not a file: ' + str(candidate))
        key = str(candidate.resolve())
        if key not in self.entries:
            size, digest = sha256_file(candidate)
            self.entries[key] = {
                'path': candidate,
                'bytes': size,
                'sha256_before': digest,
            }
        return self.entries[key]

    def verify_after(self) -> None:
        for entry in self.entries.values():
            size, digest = sha256_file(entry['path'])
            entry['bytes_after'] = size
            entry['sha256_after'] = digest
            require(size == entry['bytes'], 'input size changed: ' + str(entry['path']))
            require(digest == entry['sha256_before'], 'input sha changed: ' + str(entry['path']))

    def to_json(self, base: Path) -> List[Dict[str, Any]]:
        result: List[Dict[str, Any]] = []
        for entry in sorted(self.entries.values(), key=lambda item: str(item['path'])):
            path = entry['path'].resolve()
            try:
                path_text = path.relative_to(base.resolve()).as_posix()
            except Exception:
                path_text = path.name
            result.append({
                'path': path_text,
                'bytes': entry['bytes'],
                'bytes_after': entry.get('bytes_after'),
                'sha256_before': entry['sha256_before'],
                'sha256_after': entry.get('sha256_after'),
                'readonly_ok': entry['sha256_before'] == entry.get('sha256_after') and entry['bytes'] == entry.get('bytes_after'),
            })
        return result


def get_dict(obj: Any, key: str, label: str) -> Dict[str, Any]:
    require(isinstance(obj, dict), label + ' parent not object')
    value = obj.get(key)
    require(isinstance(value, dict), label + ' missing')
    return value


def get_nested(obj: Any, keys: List[str], default: Any = None) -> Any:
    current = obj
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current


def find_key_recursive(obj: Any, key: str) -> Any:
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for value in obj.values():
            found = find_key_recursive(value, key)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for value in obj:
            found = find_key_recursive(value, key)
            if found is not None:
                return found
    return None


def normalized_meta_name(value: Any) -> str:
    text = str(value).replace(BSLASH, '/').strip()
    while text.startswith('./'):
        text = text[2:]
    return text.lower()


def meta_basename(value: Any) -> str:
    return normalized_meta_name(value).rsplit('/', 1)[-1]


def is_within(child: Path, parent: Path) -> bool:
    try:
        child_text = os.path.normcase(str(child.resolve()))
        parent_text = os.path.normcase(str(parent.resolve()))
        return os.path.commonpath([child_text, parent_text]) == parent_text
    except Exception:
        return False


def normalize_source_file_rel(value: Any, label: str) -> str:
    require(isinstance(value, str) and value.strip() != '', label + ' missing')
    text = value.replace(BSLASH, '/').strip()
    while text.startswith('./'):
        text = text[2:]
    require(not text.startswith('/'), label + ' absolute')
    require(not (len(text) >= 2 and text[1] == ':' and text[0].isalpha()), label + ' drive')
    require(':' not in text, label + ' colon')
    parts = text.split('/')
    require(all(part not in ('', '.', '..') for part in parts), label + ' traversal/empty')
    return '/'.join(parts)


def resolve_source_file(source_file_value: Any) -> Tuple[Path, str, str]:
    rel = normalize_source_file_rel(source_file_value, 'source.file')
    candidates: List[str] = [rel]
    parts = rel.split('/')
    root_name = SOURCE_ROOT.name
    if len(parts) > 1:
        first = parts[0].lower()
        if first == root_name.lower() or first in ('script', 'scripts', 'r版script'):
            candidates.append('/'.join(parts[1:]))
    seen = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        path = (SOURCE_ROOT / candidate).resolve()
        if is_within(path, SOURCE_ROOT) and path.is_file():
            try:
                rel_out = path.relative_to(SOURCE_ROOT.resolve()).as_posix()
            except Exception:
                rel_out = candidate
            return path, rel_out, rel
    raise ValidationError('source file not found under SCRIPT root: ' + rel)


def validate_bound_string(raw: bytes) -> Tuple[str, str]:
    require(len(raw) > 0, 'empty bound string')
    for value in raw:
        require(0x20 <= value <= 0x7e, 'non printable ascii in bound string')
    text = raw.decode('ascii')
    require(not text.startswith('/'), 'bound string absolute')
    require(not (len(text) >= 2 and text[1] == ':' and text[0].isalpha()), 'bound string drive')
    norm = text.replace(BSLASH, '/')
    while norm.startswith('./'):
        norm = norm[2:]
    require(':' not in norm, 'bound string colon')
    parts = norm.split('/')
    require(all(part not in ('', '.', '..') for part in parts), 'bound string traversal/empty')
    return text, norm.lower()


def read_nul_ascii(path: Path, offset: int, size: int) -> Tuple[str, str, int]:
    require(0 <= offset < size, 'string offset out of range')
    with path.open('rb') as handle:
        handle.seek(offset)
        buffer = handle.read(MAX_NUL_SCAN)
    require(len(buffer) > 0, 'string range read empty')
    index = buffer.find(NUL)
    require(index >= 0, 'no NUL terminator within 256 bytes')
    raw = buffer[:index]
    text, norm = validate_bound_string(raw)
    return text, norm, len(raw)


def normalize_event_path(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None
    text = value.replace(BSLASH, '/').strip().lower()
    while text.startswith('./'):
        text = text[2:]
    if text == '':
        return None
    return text


def source_suffix_match(event_norm: Optional[str], source_norm: str) -> bool:
    if not event_norm or not source_norm:
        return False
    return event_norm == source_norm or event_norm.endswith('/' + source_norm)


def extract_code_base(source: Dict[str, Any]) -> int:
    source_ref = source.get('source_ref')
    require(isinstance(source_ref, dict), 'source.source_ref missing')
    binding = source_ref.get('binding_validation')
    require(isinstance(binding, dict), 'source_ref.binding_validation missing')
    require('code_base' in binding, 'binding_validation.code_base missing')
    return as_u32(binding['code_base'], 'binding_validation.code_base')


def extract_handler_rva(native_span: Dict[str, Any]) -> int:
    handler = native_span.get('handler')
    require(isinstance(handler, dict), 'native_span.handler must be object with rva')
    require('rva' in handler, 'native_span.handler.rva missing')
    rva = handler['rva']
    require(isinstance(rva, int) and not isinstance(rva, bool), 'native_span.handler.rva must be int')
    require(0 <= rva <= 0xFFFFFFFF, 'native_span.handler.rva u32 range')
    return rva


def parse_catalog(path: Path) -> List[Dict[str, Any]]:
    calls: List[Dict[str, Any]] = []
    line_no = 0
    with path.open('r', encoding='utf-8') as handle:
        for line in handle:
            line_no += 1
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except Exception as exc:
                raise ValidationError('catalog json line ' + str(line_no) + ': ' + str(exc))
            handler = obj.get('handler')
            if not isinstance(handler, dict) or 'rva' not in handler:
                continue
            rva = as_u32(handler['rva'], 'handler.rva')
            if rva != HANDLER_RVA:
                continue
            require(len(calls) < EXPECTED_HANDLER_CALLS, 'more than 28 handler calls')
            arg_frame = get_dict(obj, 'arg_frame', 'arg_frame')
            dwords = arg_frame.get('dwords')
            require(isinstance(dwords, list) and len(dwords) >= 2, 'arg_frame.dwords too short')
            channel = as_u32(dwords[0], 'arg_frame.dwords[0]')
            nameptr = as_u32(dwords[1], 'arg_frame.dwords[1]')
            seq = as_int(obj.get('seq'), 'seq')
            ret = get_dict(obj, 'return', 'return')
            return_seq = as_int(ret.get('seq'), 'return.seq')
            actual_eax = as_int(ret.get('actual_eax'), 'return.actual_eax')
            source = get_dict(obj, 'source', 'source')
            file_value = source.get('file')
            kind = source.get('kind')
            fileoffset = as_int(source.get('fileoffset'), 'source.fileoffset')
            codeoffset = as_int(source.get('codeoffset'), 'source.codeoffset')
            sha = source.get('sha256')
            require(isinstance(sha, str), 'source.sha256 missing')
            sha = sha.strip().lower()
            require(len(sha) == 64 and all(ch in '0123456789abcdef' for ch in sha), 'source.sha256 invalid')
            code_base = extract_code_base(source)
            calls.append({
                'catalog_line': line_no,
                'seq': seq,
                'handler_rva': rva,
                'arg_channel': channel,
                'nameptr': nameptr,
                'return_seq': return_seq,
                'return_actual_eax': actual_eax,
                'source': {
                    'file': file_value,
                    'kind': kind,
                    'fileoffset': fileoffset,
                    'codeoffset': codeoffset,
                    'sha256': sha,
                },
                'code_base': code_base,
            })
    require(len(calls) == EXPECTED_HANDLER_CALLS, 'expected 28 handler calls, got ' + str(len(calls)))
    seqs = [call['seq'] for call in calls]
    require(len(set(seqs)) == len(seqs), 'duplicate native call seq')
    calls.sort(key=lambda call: call['seq'])
    return calls


def bind_sources(calls: List[Dict[str, Any]], registry: InputRegistry) -> None:
    for call in calls:
        source = call['source']
        source_path, rel_out, _rel_in = resolve_source_file(source['file'])
        entry = registry.register(source_path)
        require(entry['sha256_before'].lower() == source['sha256'].lower(), 'source sha mismatch seq ' + str(call['seq']))
        size = entry['bytes']
        body_delta = source['fileoffset'] - source['codeoffset']
        string_offset = (call['nameptr'] - call['code_base']) + body_delta
        require(0 <= string_offset < size, 'string offset out of range seq ' + str(call['seq']))
        bound_string, source_path_norm, length = read_nul_ascii(source_path, string_offset, size)
        source['sha256_file'] = entry['sha256_before']
        source['sha_match'] = True
        source['body_delta'] = body_delta
        source['source_file_relative'] = rel_out
        call['string'] = {
            'fileoffset': string_offset,
            'length': length,
            'sha256': sha256_str(bound_string),
            'bound_string': bound_string,
            'source_path_norm': source_path_norm,
            'range_in_bounds': True,
            'nul_terminated': True,
            'ascii_valid': True,
            'relative_valid': True,
            'all_valid': True,
            'offset_formula': {
                'nameptr': call['nameptr'],
                'code_base': call['code_base'],
                'nameptr_minus_code_base': call['nameptr'] - call['code_base'],
                'fileoffset': source['fileoffset'],
                'codeoffset': source['codeoffset'],
                'body_delta': body_delta,
                'string_fileoffset': string_offset,
            },
        }


def load_json(path: Path, registry: InputRegistry) -> Any:
    registry.register(path)
    with path.open('r', encoding='utf-8') as handle:
        return json.load(handle)


def extract_trace_files(provenance: Any) -> List[Any]:
    trace_files = None
    if isinstance(provenance, dict):
        trace_files = provenance.get('trace_files')
    if not isinstance(trace_files, list):
        trace_files = find_key_recursive(provenance, 'trace_files')
    require(isinstance(trace_files, list), 'provenance.trace_files missing')
    return trace_files


def extract_event_files(summary: Any) -> List[Any]:
    files = get_nested(summary, ['inputs', 'events', 'files'])
    if not isinstance(files, list):
        events = get_nested(summary, ['inputs', 'events'])
        if isinstance(events, dict):
            files = events.get('files')
    if not isinstance(files, list):
        files = find_key_recursive(summary, 'files')
    require(isinstance(files, list), 'D100 summary inputs.events.files missing')
    return files


def compare_trace_files(trace_files: List[Any], event_files: List[Any]) -> List[Dict[str, Any]]:
    require(len(trace_files) == 4, 'provenance.trace_files count != 4')
    require(len(event_files) == 4, 'D100 events.files count != 4')
    used = set()
    matches: List[Dict[str, Any]] = []
    for trace_file in trace_files:
        require(isinstance(trace_file, dict), 'trace_file item not object')
        name = trace_file.get('name')
        require(name is not None, 'trace_file.name missing')
        trace_bytes = as_int(trace_file.get('bytes'), 'trace_file.bytes')
        trace_sha = trace_file.get('sha256')
        require(isinstance(trace_sha, str), 'trace_file.sha256 missing')
        trace_sha = trace_sha.strip().lower()
        require(len(trace_sha) == 64 and all(ch in '0123456789abcdef' for ch in trace_sha), 'trace_file.sha256 invalid')
        exact: List[int] = []
        base: List[int] = []
        for index, event_file in enumerate(event_files):
            if index in used:
                continue
            require(isinstance(event_file, dict), 'event file item not object')
            relative_path = event_file.get('relative_path')
            if normalized_meta_name(relative_path) == normalized_meta_name(name):
                exact.append(index)
            elif meta_basename(relative_path) == meta_basename(name):
                base.append(index)
        if len(exact) == 1:
            index = exact[0]
            mode = 'relative_path_exact'
        elif len(exact) == 0 and len(base) == 1:
            index = base[0]
            mode = 'unique_basename'
        else:
            raise ValidationError('trace file match ambiguous for ' + str(name))
        used.add(index)
        event_file = event_files[index]
        event_bytes = as_int(event_file.get('bytes'), 'event file bytes')
        event_sha = event_file.get('sha256')
        require(isinstance(event_sha, str), 'event file sha256 missing')
        event_sha = event_sha.strip().lower()
        require(trace_bytes == event_bytes, 'trace file bytes mismatch for ' + str(name))
        require(trace_sha == event_sha, 'trace file sha mismatch for ' + str(name))
        matches.append({
            'd67_name': str(name),
            'd100_relative_path': str(event_file.get('relative_path')),
            'bytes': trace_bytes,
            'sha256': trace_sha,
            'match_mode': mode,
        })
    require(len(used) == len(event_files), 'trace files not one-to-one')
    return matches


def extract_native_calls_sha(summary: Any) -> Tuple[str, Any]:
    native_calls = get_nested(summary, ['inputs', 'native_calls'])
    if isinstance(native_calls, dict):
        sha = native_calls.get('sha256')
        bytes_value = native_calls.get('bytes')
    elif isinstance(native_calls, str):
        sha = native_calls
        bytes_value = None
    else:
        sha = get_nested(summary, ['inputs', 'native_calls', 'sha256'])
        bytes_value = get_nested(summary, ['inputs', 'native_calls', 'bytes'])
    require(isinstance(sha, str), 'D100 summary inputs.native_calls.sha256 missing')
    sha = sha.strip().lower()
    require(len(sha) == 64 and all(ch in '0123456789abcdef' for ch in sha), 'D100 native_calls sha invalid')
    return sha, bytes_value


def collect_run_result_candidates(obj: Any) -> List[Dict[str, Any]]:
    found: List[Dict[str, Any]] = []

    def walk(value: Any, trail: Tuple[Any, ...]) -> None:
        if isinstance(value, dict):
            keys = {str(key).lower(): key for key in value.keys()}
            path_key = keys.get('path')
            if path_key is None:
                path_key = keys.get('local_path')
            if path_key is None:
                path_key = keys.get('file')
            sha_key = keys.get('sha256')
            if sha_key is None:
                sha_key = keys.get('sha')
            if path_key is not None and sha_key is not None:
                if any('run' in str(part).lower() for part in trail):
                    found.append({
                        'path_value': value[path_key],
                        'sha_value': value[sha_key],
                        'trail': [str(part) for part in trail],
                    })
            for key, child in value.items():
                walk(child, trail + (key,))
        elif isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, trail + (index,))

    walk(obj, ())
    deduped: List[Dict[str, Any]] = []
    seen = set()
    for item in found:
        key = (str(item['path_value']), str(item['sha_value']).lower())
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return deduped


def resolve_existing_path(value: Any) -> Optional[Path]:
    path = Path(str(value))
    if path.is_absolute():
        if path.exists() and path.is_file():
            return path
        return None
    candidates = [
        ROOT / path,
        W / path,
        PROVENANCE_PATH.parent / path,
        Path.cwd() / path,
    ]
    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            return candidate
    return None


def verify_run_results(candidates: List[Dict[str, Any]], registry: InputRegistry) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []
    all_ok = True
    resolved_count = 0
    for item in candidates:
        sha_expected = str(item['sha_value']).strip().lower()
        require(len(sha_expected) == 64 and all(ch in '0123456789abcdef' for ch in sha_expected), 'run_result sha invalid')
        path = resolve_existing_path(item['path_value'])
        if path is None:
            all_ok = False
            checks.append({
                'available': False,
                'path_value': str(item['path_value']),
                'sha256_expected': sha_expected,
                'trail': item['trail'],
            })
            continue
        entry = registry.register(path)
        actual = entry['sha256_before'].lower()
        ok = actual == sha_expected
        if not ok:
            all_ok = False
        resolved_count += 1
        checks.append({
            'available': True,
            'path': rel_to(W, path),
            'bytes': entry['bytes'],
            'sha256_expected': sha_expected,
            'sha256_actual': actual,
            'sha_match': ok,
            'trail': item['trail'],
        })
    if candidates:
        require(resolved_count > 0, 'run_result candidates none resolvable')
        require(all_ok, 'run_result sha mismatch or unresolved path')
    return {
        'available': len(candidates) > 0,
        'candidate_count': len(candidates),
        'resolved_count': resolved_count,
        'all_sha_match': bool(candidates) and all_ok,
        'checks': checks,
    }


def collect_run_id_values(obj: Any) -> List[Tuple[Tuple[str, ...], str]]:
    values: List[Tuple[Tuple[str, ...], str]] = []

    def walk(value: Any, trail: Tuple[str, ...]) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                key_lower = str(key).lower()
                if key_lower in ('run_id', 'runid'):
                    text = str(child).strip()
                    if text != '':
                        values.append((trail + (str(key),), text))
                else:
                    walk(child, trail + (str(key),))
        elif isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, trail + (str(index),))

    walk(obj, ())
    return values


def classify_open_result(candidates: List[Tuple[str, Any]]) -> Tuple[str, Optional[str], Any]:
    failed = {'failed', 'fail', 'failure', 'error', 'not_found', 'notfound', 'invalid', 'invalid_handle', 'open_failed', 'createfile_failed', 'false'}
    opened = {'opened', 'open', 'success', 'succeeded', 'ok', 'valid', 'valid_handle', 'opened_handle', 'true'}
    found: List[Tuple[str, str, Any]] = []
    for key, value in candidates:
        if value is None:
            continue
        entries: List[Tuple[str, Any]] = []
        if isinstance(value, dict):
            for sub in ('status', 'result', 'open_result', 'attempt_open_result', 'opened', 'failed'):
                if sub in value:
                    entries.append((key + '.' + sub, value[sub]))
        else:
            entries.append((key, value))
        for item_key, item_value in entries:
            if isinstance(item_value, bool):
                key_lower = item_key.lower()
                if 'fail' in key_lower or 'error' in key_lower:
                    found.append(('failed' if item_value else 'opened', item_key, item_value))
                elif 'open' in key_lower or 'success' in key_lower:
                    found.append(('opened' if item_value else 'failed', item_key, item_value))
            elif isinstance(item_value, str):
                text = item_value.strip().lower()
                if text in failed:
                    found.append(('failed', item_key, item_value))
                elif text in opened:
                    found.append(('opened', item_key, item_value))
    if not found:
        return 'unknown', None, None
    classes = set(item[0] for item in found)
    if len(classes) != 1:
        return 'unknown', 'conflict', None
    return found[0][0], found[0][1], found[0][2]


class ResourceSpanCollector:
    def __init__(self, calls_by_seq: Dict[int, Dict[str, Any]]) -> None:
        self.calls_by_seq = calls_by_seq
        self.attempts: Dict[int, Dict[str, Dict[str, Any]]] = {seq: {} for seq in calls_by_seq}
        self.run_ids = set()
        self.lines_scanned = 0
        self.relevant_lines = 0
        self.status_rejected = 0
        self.bound_rejected = 0
        self.duplicate_phase_lines = 0

    def add_line(self, obj: Any, line_no: int) -> None:
        self.lines_scanned += 1
        require(isinstance(obj, dict), 'resource span line not object ' + str(line_no))
        event = obj.get('event')
        native = obj.get('native_span')
        attempt = obj.get('attempt')
        require(isinstance(event, dict), 'event missing line ' + str(line_no))
        require(isinstance(native, dict), 'native_span missing line ' + str(line_no))
        phase_value = obj.get('phase')
        require(isinstance(phase_value, str), 'phase missing line ' + str(line_no))
        phase = phase_value.strip().lower()
        require(phase in ('entry', 'return'), 'phase invalid line ' + str(line_no))
        run_id = event.get('run_id')
        require(run_id is not None and str(run_id).strip() != '', 'event.run_id missing line ' + str(line_no))
        run_id_text = str(run_id)
        self.run_ids.add(run_id_text)
        status = native.get('status')
        if status != 'proven_same_thread_dynamic_extent':
            self.status_rejected += 1
            return
        require(isinstance(attempt, dict), 'attempt missing line ' + str(line_no))
        handler = extract_handler_rva(native)
        call_seq = as_int(native.get('call_seq'), 'native_span.call_seq')
        if handler != HANDLER_RVA:
            return
        if call_seq not in self.calls_by_seq:
            return
        self.relevant_lines += 1
        call = self.calls_by_seq[call_seq]
        return_seq = as_int(native.get('return_seq'), 'native_span.return_seq')
        native_tid = as_int(native.get('tid'), 'native_span.tid')
        event_seq = as_int(event.get('seq'), 'event.seq')
        event_tid = as_int(event.get('tid'), 'event.tid')
        if return_seq != call['return_seq'] or native_tid != event_tid or not (call_seq < event_seq < return_seq):
            self.bound_rejected += 1
            return
        attempt_id = attempt.get('attempt_id')
        require(attempt_id is not None, 'attempt_id missing line ' + str(line_no))
        aid = str(attempt_id)
        record = {
            'attempt_id': aid,
            'phase': phase,
            'event_seq': event_seq,
            'event_tid': event_tid,
            'event_run_id': run_id_text,
            'path_local': event.get('path_local'),
            'resource_basename': event.get('resource_basename'),
            'kind': event.get('kind'),
            'attempt_status': attempt.get('status'),
            'attempt_open_result': attempt.get('attempt_open_result'),
            'open_result': obj.get('open_result'),
            'native_call_seq': call_seq,
            'native_return_seq': return_seq,
            'native_tid': native_tid,
            'native_status': status,
            'handler_rva': handler,
            'line_no': line_no,
        }
        bucket = self.attempts[call_seq]
        if aid in bucket and phase in bucket[aid]:
            self.duplicate_phase_lines += 1
            return
        if aid not in bucket:
            bucket[aid] = {}
        bucket[aid][phase] = record


def read_resource_spans(path: Path, calls_by_seq: Dict[int, Dict[str, Any]]) -> ResourceSpanCollector:
    collector = ResourceSpanCollector(calls_by_seq)
    line_no = 0
    with path.open('r', encoding='utf-8') as handle:
        for line in handle:
            line_no += 1
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except Exception as exc:
                raise ValidationError('resource span json line ' + str(line_no) + ': ' + str(exc))
            collector.add_line(obj, line_no)
    require(len(collector.run_ids) == 1, 'D100 resource run_id count is ' + str(len(collector.run_ids)))
    return collector


def build_call_attempts(call: Dict[str, Any], bucket: Dict[str, Dict[str, Any]], d100_run_id: str) -> Tuple[List[Dict[str, Any]], int, int, List[str]]:
    source_norm = call['string']['source_path_norm']
    pairs: List[Dict[str, Any]] = []
    incomplete = 0
    rejected = 0
    rejected_reasons: List[str] = []
    for aid, record in bucket.items():
        entry = record.get('entry')
        ret = record.get('return')
        if entry is None or ret is None:
            incomplete += 1
            continue
        valid = True
        for line in (entry, ret):
            if line['native_call_seq'] != call['seq'] or line['native_return_seq'] != call['return_seq'] or line['handler_rva'] != HANDLER_RVA or line['native_status'] != 'proven_same_thread_dynamic_extent' or line['event_tid'] != line['native_tid'] or line['event_run_id'] != d100_run_id:
                valid = False
                break
        if not valid:
            rejected += 1
            rejected_reasons.append('native_identity_mismatch')
            continue
        if entry['event_seq'] >= ret['event_seq']:
            rejected += 1
            rejected_reasons.append('event_order_invalid')
            continue
        entry_norm = normalize_event_path(entry.get('path_local'))
        return_norm = normalize_event_path(ret.get('path_local'))
        if not entry_norm or not return_norm or entry_norm != return_norm:
            rejected += 1
            rejected_reasons.append('path_missing_or_mismatch')
            continue
        if not source_suffix_match(entry_norm, source_norm) or not source_suffix_match(return_norm, source_norm):
            rejected += 1
            rejected_reasons.append('source_suffix_mismatch')
            continue
        open_class, open_evidence, _open_raw = classify_open_result([
            ('return.open_result', ret.get('open_result')),
            ('return.attempt_open_result', ret.get('attempt_open_result')),
            ('entry.open_result', entry.get('open_result')),
            ('entry.attempt_open_result', entry.get('attempt_open_result')),
        ])
        attempt_status = ret.get('attempt_status')
        if attempt_status is None:
            attempt_status = entry.get('attempt_status')
        pairs.append({
            'attempt_id': aid,
            'status': attempt_status,
            'open_result': open_class,
            'open_result_evidence': open_evidence,
            'entry_seq': entry['event_seq'],
            'return_seq': ret['event_seq'],
            'entry_line': entry['line_no'],
            'return_line': ret['line_no'],
            'resource_basename': ret.get('resource_basename') if ret.get('resource_basename') is not None else entry.get('resource_basename'),
            'path_local': ret.get('path_local') if ret.get('path_local') is not None else entry.get('path_local'),
            'path_norm': return_norm,
            'kind': ret.get('kind') if ret.get('kind') is not None else entry.get('kind'),
            'attempt_open_result': ret.get('attempt_open_result') if ret.get('attempt_open_result') is not None else entry.get('attempt_open_result'),
            'event_run_id_sha256': sha256_str(d100_run_id),
        })
    return pairs, incomplete, rejected, rejected_reasons


def build_summary(calls: List[Dict[str, Any]], registry: InputRegistry, catalog_entry: Dict[str, Any], trace_matches: List[Dict[str, Any]], native_sha_expected: str, native_bytes_expected: Any, run_result_check: Dict[str, Any], d100_run_id: str, captured_run_id: Optional[str], run_id_direct: bool, identity_by_trace_fingerprints: bool, collector: ResourceSpanCollector, script_sha: str) -> Dict[str, Any]:
    channel_counts = Counter(call['arg_channel'] for call in calls)
    return_counts = Counter(call['return_actual_eax'] for call in calls)
    attempt_class_counts: Counter = Counter()
    total_pairs = 0
    calls_with_pairs = 0
    incomplete_total = 0
    rejected_total = 0
    for call in calls:
        pairs = call.get('matching_attempts', [])
        total_pairs += len(pairs)
        if pairs:
            calls_with_pairs += 1
        for attempt in pairs:
            attempt_class_counts[attempt['open_result']] += 1
        incomplete_total += call.get('incomplete_attempts', 0)
        rejected_total += call.get('rejected_attempt_pairs', 0)
    total = len(calls)
    source_sha_verified = sum(1 for call in calls if call['source'].get('sha_match'))
    range_ok = sum(1 for call in calls if call['string'].get('range_in_bounds'))
    nul_ok = sum(1 for call in calls if call['string'].get('nul_terminated'))
    ascii_ok = sum(1 for call in calls if call['string'].get('ascii_valid'))
    rel_ok = sum(1 for call in calls if call['string'].get('relative_valid'))
    formula_ok = sum(1 for call in calls if call['string'].get('all_valid'))
    body_nonneg = sum(1 for call in calls if call['source']['body_delta'] >= 0)
    bytes_match = True
    if native_bytes_expected is not None:
        bytes_match = as_int(native_bytes_expected, 'native_calls.bytes') == catalog_entry['bytes']
    return {
        'schema': 'd109-audio-source-bind-summary-v1',
        'handler_rva': HANDLER_RVA,
        'source_script_sha256': script_sha,
        'counts': {
            'expected_handler_calls': EXPECTED_HANDLER_CALLS,
            'processed_handler_calls': total,
            'source_bound_calls': formula_ok,
            'matching_attempt_pairs': total_pairs,
            'calls_with_matching_attempts': calls_with_pairs,
            'incomplete_attempts': incomplete_total,
            'rejected_attempt_pairs': rejected_total,
            'duplicate_phase_lines': collector.duplicate_phase_lines,
            'd100_lines_scanned': collector.lines_scanned,
            'd100_relevant_lines': collector.relevant_lines,
            'd100_status_rejected_lines': collector.status_rejected,
            'd100_bound_rejected_lines': collector.bound_rejected,
        },
        'channels': [{'channel': key, 'count': value} for key, value in sorted(channel_counts.items())],
        'returns': [{'actual_eax': key, 'count': value} for key, value in sorted(return_counts.items())],
        'offset_accuracy': {
            'total_calls': total,
            'source_sha_verified': source_sha_verified,
            'range_in_bounds': range_ok,
            'nul_terminated': nul_ok,
            'ascii_valid': ascii_ok,
            'relative_valid': rel_ok,
            'formula_valid': formula_ok,
            'body_delta_nonnegative': body_nonneg,
            'all_valid': formula_ok == total,
            'accuracy': (formula_ok / total) if total else 0.0,
        },
        'resource_attempts': {
            'paired_total': total_pairs,
            'open_result_counts': {
                'failed': attempt_class_counts.get('failed', 0),
                'opened': attempt_class_counts.get('opened', 0),
                'unknown': attempt_class_counts.get('unknown', 0),
            },
            'calls_with_matching_attempts': calls_with_pairs,
            'incomplete_attempts': incomplete_total,
            'rejected_pairs': rejected_total,
        },
        'source_consistency': {
            'trace_files': {
                'd67_count': 4,
                'd100_count': 4,
                'matched_count': len(trace_matches),
                'all_match': len(trace_matches) == 4,
                'matches': trace_matches,
            },
            'native_calls_sha256': {
                'actual': catalog_entry['sha256_before'],
                'expected': native_sha_expected,
                'match': catalog_entry['sha256_before'].lower() == native_sha_expected,
                'actual_bytes': catalog_entry['bytes'],
                'expected_bytes': native_bytes_expected,
                'bytes_match': bytes_match,
            },
            'run_result': run_result_check,
            'run_id': {
                'd100_unique_count': len(collector.run_ids),
                'd100_unique_sha256': sha256_str(d100_run_id),
                'd67_captured_sha256': sha256_str(captured_run_id) if captured_run_id is not None else None,
                'run_id_direct': run_id_direct,
                'identity_by_trace_fingerprints': identity_by_trace_fingerprints,
                'catalog_has_run_id': False,
            },
        },
        'input_files': registry.to_json(W),
        'boundaries': {
            'max_nul_scan': MAX_NUL_SCAN,
            'catalog_bytes': catalog_entry['bytes'],
            'resource_lines_scanned': collector.lines_scanned,
            'fresh_out_dir': True,
        },
        'limitations': {
            'native_return_0_proves_numeric_return_only': True,
            'direct_ogg_failure_does_not_prove_resource_absence': True,
            'lpk_fallback_unknown': True,
            'decode_unknown': True,
            'playback_unknown': True,
            'listening_unknown': True,
            'timing_unknown': True,
            'no_decoder_or_player_reconstructed': True,
            'no_large_trace_rerun': True,
        },
    }


def build_source_binding(calls: List[Dict[str, Any]], summary: Dict[str, Any], d100_run_id: str) -> Dict[str, Any]:
    binding_calls: List[Dict[str, Any]] = []
    for call in calls:
        source = call['source']
        string = call['string']
        binding_calls.append({
            'seq': call['seq'],
            'catalog_line': call['catalog_line'],
            'handler_rva': call['handler_rva'],
            'arg_channel': call['arg_channel'],
            'nameptr': call['nameptr'],
            'return_seq': call['return_seq'],
            'return_actual_eax': call['return_actual_eax'],
            'source': {
                'file': source.get('file'),
                'source_file_relative': source.get('source_file_relative'),
                'kind': source.get('kind'),
                'fileoffset': source['fileoffset'],
                'codeoffset': source['codeoffset'],
                'code_base': call['code_base'],
                'body_delta': source['body_delta'],
                'sha256_catalog': source['sha256'],
                'sha256_file': source['sha256_file'],
                'sha_match': source['sha_match'],
            },
            'string': {
                'fileoffset': string['fileoffset'],
                'length': string['length'],
                'sha256': string['sha256'],
                'source_path_norm': string['source_path_norm'],
                'bound_string': string['bound_string'],
                'offset_formula': string['offset_formula'],
            },
            'matching_attempts': call.get('matching_attempts', []),
            'matching_attempt_pairs': len(call.get('matching_attempts', [])),
            'incomplete_attempts': call.get('incomplete_attempts', 0),
            'rejected_attempt_pairs': call.get('rejected_attempt_pairs', 0),
            'rejected_reasons': call.get('rejected_reasons', []),
            'resource_run_id_sha256': sha256_str(d100_run_id),
        })
    return {
        'schema': 'd109-source-binding-v1',
        'handler_rva': HANDLER_RVA,
        'expected_handler_calls': EXPECTED_HANDLER_CALLS,
        'source_script_sha256': summary['source_script_sha256'],
        'calls': binding_calls,
        'source_consistency': summary['source_consistency'],
        'limitations': summary['limitations'],
    }


def build_sanitized(calls: List[Dict[str, Any]], summary: Dict[str, Any], d100_run_id: str, captured_run_id: Optional[str]) -> Dict[str, Any]:
    per_call: List[Dict[str, Any]] = []
    for call in calls:
        pairs = call.get('matching_attempts', [])
        per_call.append({
            'seq': call['seq'],
            'channel': call['arg_channel'],
            'nameptr': call['nameptr'],
            'return_seq': call['return_seq'],
            'return_actual_eax': call['return_actual_eax'],
            'source_sha256': call['source']['sha256_file'],
            'fileoffset': call['source']['fileoffset'],
            'codeoffset': call['source']['codeoffset'],
            'code_base': call['code_base'],
            'computed_fileoffset': call['string']['fileoffset'],
            'string_length': call['string']['length'],
            'string_sha256': call['string']['sha256'],
            'matching_attempt_pairs': len(pairs),
            'open_failed': sum(1 for attempt in pairs if attempt['open_result'] == 'failed'),
            'open_opened': sum(1 for attempt in pairs if attempt['open_result'] == 'opened'),
            'open_unknown': sum(1 for attempt in pairs if attempt['open_result'] == 'unknown'),
        })
    return {
        'schema': 'd109-sanitized-contract-v1',
        'handler_rva': HANDLER_RVA,
        'counts': summary['counts'],
        'channels': summary['channels'],
        'returns': summary['returns'],
        'source_evidence': {
            'source_file_sha256': sorted(set(call['source']['sha256_file'] for call in calls)),
            'per_call': per_call,
        },
        'source_consistency': {
            'trace_files_total': summary['source_consistency']['trace_files']['d67_count'],
            'trace_files_matched': summary['source_consistency']['trace_files']['matched_count'],
            'native_calls_sha_match': summary['source_consistency']['native_calls_sha256']['match'],
            'run_result_available': summary['source_consistency']['run_result']['available'],
            'run_result_all_sha_match': summary['source_consistency']['run_result']['all_sha_match'],
            'd100_run_id_unique': summary['source_consistency']['run_id']['d100_unique_count'] == 1,
            'run_id_direct': summary['source_consistency']['run_id']['run_id_direct'],
            'identity_by_trace_fingerprints': summary['source_consistency']['run_id']['identity_by_trace_fingerprints'],
            'catalog_has_run_id': False,
            'd100_run_id_sha256': sha256_str(d100_run_id),
            'd67_captured_run_id_sha256': sha256_str(captured_run_id) if captured_run_id is not None else None,
        },
        'source_script_sha256': summary['source_script_sha256'],
        'boundaries': summary['boundaries'],
        'limitations': summary['limitations'],
    }


def validate_out(raw: str) -> Path:
    require(isinstance(raw, str) and raw.strip() != '', '--out required')
    path = Path(raw)
    require(path.is_absolute(), '--out must be absolute')
    path = path.expanduser().resolve(strict=False)
    require(str(path.drive).upper() == str(W.drive).upper(), '--out must be on workspace drive')
    require(path.parent == W.resolve(), '--out must be direct child of W')
    require(path.name.startswith('d109-'), '--out name must start with d109-')
    require(path != W.resolve(), '--out cannot be W')
    require(not path.exists(), '--out exists')
    return path


def write_json(path: Path, obj: Any) -> None:
    with path.open('w', encoding='utf-8', newline=NEWLINE) as handle:
        json.dump(obj, handle, ensure_ascii=False, indent=2)
        handle.write(NEWLINE)


def run(out_value: str) -> None:
    out_dir = validate_out(out_value)
    require(W.exists(), 'workspace missing')
    require(ROOT.exists(), 'root missing')
    require(SOURCE_ROOT.exists() and SOURCE_ROOT.is_dir(), 'SCRIPT root missing')
    script_sha_before = sha256_file(SCRIPT_PATH)[1]
    registry = InputRegistry()
    catalog_entry = registry.register(CATALOG_PATH)
    registry.register(COVERAGE_PATH)
    provenance = load_json(PROVENANCE_PATH, registry)
    d100_summary = load_json(D100_SUMMARY_PATH, registry)
    registry.register(RESOURCE_SPANS_PATH)
    calls = parse_catalog(CATALOG_PATH)
    bind_sources(calls, registry)
    trace_files = extract_trace_files(provenance)
    event_files = extract_event_files(d100_summary)
    trace_matches = compare_trace_files(trace_files, event_files)
    native_sha_expected, native_bytes_expected = extract_native_calls_sha(d100_summary)
    require(catalog_entry['sha256_before'].lower() == native_sha_expected, 'D67 catalog sha != D100 summary native_calls sha')
    if native_bytes_expected is not None:
        require(as_int(native_bytes_expected, 'native_calls.bytes') == catalog_entry['bytes'], 'D67 catalog bytes != D100 summary native_calls bytes')
    run_result_candidates = collect_run_result_candidates(provenance)
    run_result_check = verify_run_results(run_result_candidates, registry)
    d67_run_values = collect_run_id_values(provenance)
    unique_d67 = sorted(set(value for _trail, value in d67_run_values if value.strip() != ''))
    captured_run_id: Optional[str] = None
    if len(unique_d67) == 1:
        captured_run_id = unique_d67[0]
    calls_by_seq = {call['seq']: call for call in calls}
    collector = read_resource_spans(RESOURCE_SPANS_PATH, calls_by_seq)
    d100_run_id = next(iter(collector.run_ids))
    run_id_direct = False
    if captured_run_id is not None:
        require(captured_run_id == d100_run_id, 'D67 captured run_id != D100 run_id')
        run_id_direct = True
    identity_by_trace_fingerprints = not run_id_direct
    for call in calls:
        bucket = collector.attempts.get(call['seq'], {})
        pairs, incomplete, rejected, reasons = build_call_attempts(call, bucket, d100_run_id)
        call['matching_attempts'] = pairs
        call['incomplete_attempts'] = incomplete
        call['rejected_attempt_pairs'] = rejected
        call['rejected_reasons'] = reasons
    registry.verify_after()
    script_sha_after = sha256_file(SCRIPT_PATH)[1]
    require(script_sha_before == script_sha_after, 'source script changed during run')
    summary = build_summary(calls, registry, catalog_entry, trace_matches, native_sha_expected, native_bytes_expected, run_result_check, d100_run_id, captured_run_id, run_id_direct, identity_by_trace_fingerprints, collector, script_sha_before)
    source_binding = build_source_binding(calls, summary, d100_run_id)
    sanitized = build_sanitized(calls, summary, d100_run_id, captured_run_id)
    require(not out_dir.exists(), '--out exists')
    out_dir.mkdir(mode=0o755, parents=False, exist_ok=False)
    write_json(out_dir / 'source-binding.json', source_binding)
    write_json(out_dir / 'summary.json', summary)
    write_json(out_dir / 'sanitized-contract.json', sanitized)


def write_failure(out_value: str, exc: Exception) -> None:
    try:
        path = Path(out_value)
        if not path.is_absolute():
            return
        path = path.expanduser().resolve(strict=False)
        if str(path.drive).upper() != str(W.drive).upper():
            return
        if path.parent != W.resolve():
            return
        if not path.name.startswith('d109-'):
            return
        if path.exists():
            if any(path.iterdir()):
                return
        else:
            path.mkdir(mode=0o755, parents=False, exist_ok=False)
        write_json(path / 'failure.json', {
            'schema': 'd109-audio-source-bind-failure-v1',
            'error_type': type(exc).__name__,
            'error': str(exc),
            'source_script_sha256': sha256_file(SCRIPT_PATH)[1],
        })
    except Exception:
        return


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description='D109 local source binding verifier')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    try:
        run(args.out)
    except Exception as exc:
        sys.stderr.write('ERROR: ' + str(exc) + NEWLINE)
        write_failure(args.out, exc)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
