#!/usr/bin/env python3
"""Read-only capture/install-input producer for the actual R bank2 result graph.

The live path reuses the existing read-only verifier process identity, image
verification and ReadProcessMemory helpers.  It reads global 0x5355e8, the
12-byte bank2 vector, and the DWORD cells pointed to by entry word 0.  It does
not launch, inject, drive UI, load the native PE, or write process memory.

A saved capture JSON can be materialized again later without a process.  The
captured instant and source-binding metadata are retained; no new read is
claimed in that mode.
"""
import argparse
import hashlib
import importlib.util
import json
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path

WORKSPACE = Path('E:/ZCode Workspace/Galgame')
HELPER = WORKSPACE / '工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/r_live_bank_reloc_verify.py'
GLOBAL_ADDRESS = 0x5355E8
ENTRY_STRIDE = 12
MAX_ENTRIES = 4096
CAPTURE_SCHEMA = 'r-runtime-result-bank-capture/1'
DATA_SCHEMA = 'r-runtime-result-bank-data/1'
DATA_GLOBAL = 'RSceneRuntimeResultBankData'
CAPTURE_ORIGIN = 'observed_partial'


class CaptureError(RuntimeError):
    pass


def _load_helper():
    if not HELPER.is_file():
        raise CaptureError('existing live-bank verifier helper missing: ' + str(HELPER))
    spec = importlib.util.spec_from_file_location('r_live_bank_reloc_verify_r90', str(HELPER))
    if spec is None or spec.loader is None:
        raise CaptureError('cannot import existing verifier helper')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name in ('Proc', 'runtime', 'prep', 'ready_info', 'findkey', 'EXE_PIN', 'PROCESS_ACCESS_NAME'):
        if not hasattr(mod, name):
            raise CaptureError('existing helper contract missing: ' + name)
    return mod


def _utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def _sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1048576), b''):
            h.update(chunk)
    return h.hexdigest()


def _as_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        try:
            return int(value, 0)
        except ValueError:
            return None
    return None


def _as_u32(value):
    n = _as_int(value)
    return n if n is not None and 0 <= n <= 0xFFFFFFFF else None


def _add32(a, b):
    a = _as_u32(a)
    b = _as_u32(b)
    if a is None or b is None or a + b > 0xFFFFFFFF:
        return None
    return a + b


def _reader_u32(reader, address):
    if address is None:
        return None
    try:
        return _as_u32(reader.u32(address))
    except Exception:
        return None


def _reader_read(reader, address, size):
    address = _as_u32(address)
    if address is None or not isinstance(size, int) or size < 0 or (size and address + size - 1 > 0xFFFFFFFF):
        return None
    try:
        data = reader.read(address, size)
    except Exception:
        return None
    if data is None or len(data) != size:
        return None
    return bytes(data)


def _entry_from_raw(raw):
    if raw is None or len(raw) != ENTRY_STRIDE:
        return [None, None, None]
    return list(struct.unpack('<III', raw))


def _alias_groups(rows):
    groups = {}
    for row in rows:
        address = row.get('cell_address')
        if not isinstance(address, int) or address == 0:
            continue
        g = groups.setdefault(address, {'address': address, 'rows': [], 'states': [], 'values': []})
        g['rows'].append(row.get('index'))
        g['states'].append(row.get('value_state'))
        g['values'].append(row.get('value'))
    out = []
    for address in sorted(groups):
        g = groups[address]
        if len(g['rows']) < 2:
            continue
        known = [v for v, s in zip(g['values'], g['states']) if s == 'known']
        unique = sorted(set(known))
        out.append({
            'address': address,
            'rows': g['rows'],
            'value': unique[0] if len(unique) == 1 else None,
            'value_state': 'known' if len(known) == len(g['rows']) and len(unique) == 1 else ('conflict' if len(unique) > 1 else 'unknown'),
        })
    return out


def capture_from_reader(reader, process_meta=None, source_binding=None, captured_at=None, mode='live'):
    """Capture one bounded bank2 instant from an object exposing u32/read."""
    captured_at = captured_at or _utc_now()
    cap = {
        'schema': CAPTURE_SCHEMA,
        'origin': CAPTURE_ORIGIN,
        'mode': mode,
        'state': 'unavailable',
        'captured_at_utc': captured_at,
        'global_address': GLOBAL_ADDRESS,
        'descriptor_address': None,
        'vector_address': None,
        'vector_end': None,
        'entry_stride': ENTRY_STRIDE,
        'entry_count': 0,
        'row_limit': MAX_ENTRIES,
        'rows': [],
        'aliases': [],
        'missing_value_count': 0,
        'missing_entry_count': 0,
        'stable': False,
        'descriptor_reread': {'descriptor_address': None, 'vector_address': None, 'vector_end': None, 'first_entry_stable': False},
        'process': process_meta or {},
        'source_binding': source_binding or {},
        'errors': [],
        'notes': ['read-only single-instant capture', 'no launch/injection/UI/native PE load', 'unknown/missing cells are preserved, never filled with zero'],
    }

    descriptor = _reader_u32(reader, GLOBAL_ADDRESS)
    cap['descriptor_address'] = descriptor
    if descriptor is None:
        cap['errors'].append('global_unreadable')
        return cap
    if descriptor == 0:
        cap['errors'].append('global_zero')
        return cap

    vector_address = _reader_u32(reader, _add32(descriptor, 4))
    vector_end = _reader_u32(reader, _add32(descriptor, 8))
    cap['vector_address'] = vector_address
    cap['vector_end'] = vector_end
    if vector_address is None:
        cap['errors'].append('vector_unreadable')
        return cap
    if vector_end is None:
        cap['errors'].append('end_unreadable')
        return cap
    if vector_address == 0:
        cap['errors'].append('vector_zero')
        return cap
    if vector_end < vector_address:
        cap['errors'].append('end_before_vector')
        return cap
    delta = vector_end - vector_address
    if delta % ENTRY_STRIDE != 0:
        cap['errors'].append('entry_stride_mismatch')
        return cap
    entry_count = delta // ENTRY_STRIDE
    if entry_count > MAX_ENTRIES:
        cap['errors'].append('entry_limit_exceeded')
        return cap
    cap['entry_count'] = entry_count

    rows = []
    table_raw = _reader_read(reader, vector_address, entry_count * ENTRY_STRIDE) if entry_count else b''
    for index in range(entry_count):
        if table_raw is not None:
            raw_entry = table_raw[index * ENTRY_STRIDE:(index + 1) * ENTRY_STRIDE]
        else:
            raw_entry = _reader_read(reader, _add32(vector_address, index * ENTRY_STRIDE), ENTRY_STRIDE)
        f0, f1, f2 = _entry_from_raw(raw_entry)
        cell_address = f0
        value = None
        value_state = 'entry_unreadable' if f0 is None else 'unknown'
        if f0 is not None and f0 == 0:
            value_state = 'null_pointer'
        elif f0 is not None:
            value = _reader_u32(reader, f0)
            value_state = 'known' if value is not None else 'unreadable'
        rows.append({
            'index': index,
            'entry': [f0, f1, f2],
            'entry_ok': f0 is not None and f1 is not None and f2 is not None,
            'cell_address': cell_address,
            'value': value,
            'value_state': value_state,
        })
    cap['rows'] = rows
    cap['aliases'] = _alias_groups(rows)
    cap['missing_value_count'] = sum(1 for r in rows if r['value_state'] != 'known')
    cap['missing_entry_count'] = sum(1 for r in rows if not r['entry_ok'])

    descriptor2 = _reader_u32(reader, GLOBAL_ADDRESS)
    vector2 = _reader_u32(reader, _add32(descriptor, 4)) if descriptor2 is not None else None
    end2 = _reader_u32(reader, _add32(descriptor, 8)) if descriptor2 is not None else None
    first_raw = _reader_read(reader, vector_address, ENTRY_STRIDE) if entry_count else None
    first_now = _entry_from_raw(first_raw) if entry_count else []
    first_stable = True if entry_count == 0 else (first_now == rows[0]['entry'])
    cap['descriptor_reread'] = {
        'descriptor_address': descriptor2,
        'vector_address': vector2,
        'vector_end': end2,
        'first_entry_stable': first_stable,
    }
    cap['stable'] = bool(descriptor2 == descriptor and vector2 == vector_address and end2 == vector_end and first_stable)
    cap['state'] = 'captured'
    return cap


def build_data(capture):
    rows = []
    for row in capture.get('rows') or []:
        entry = row.get('entry')
        if not isinstance(entry, list) or len(entry) != 3:
            entry = [None, None, None]
        rows.append({
            'index': row.get('index'),
            'entry': entry,
            'entry_ok': 1 if row.get('entry_ok') else 0,
            'cell_address': row.get('cell_address'),
            'value': row.get('value'),
            'value_state': row.get('value_state'),
        })
    return {
        'schema': DATA_SCHEMA,
        'origin': capture.get('origin'),
        'state': capture.get('state'),
        'captured_at_utc': capture.get('captured_at_utc'),
        'capture_mode': capture.get('mode'),
        'global_address': capture.get('global_address'),
        'descriptor_address': capture.get('descriptor_address'),
        'vector_address': capture.get('vector_address'),
        'vector_end': capture.get('vector_end'),
        'entry_stride': capture.get('entry_stride'),
        'entry_count': capture.get('entry_count'),
        'stable': 1 if capture.get('stable') else 0,
        'missing_value_count': capture.get('missing_value_count'),
        'missing_entry_count': capture.get('missing_entry_count'),
        'alias_count': len(capture.get('aliases') or []),
        'aliases': capture.get('aliases') or [],
        'source_binding': capture.get('source_binding') or {},
        'rows': rows,
    }


def _valid_identifier(key):
    if not isinstance(key, str) or not key:
        return False
    first = key[0]
    if not (first.isalpha() or first == '_'):
        return False
    return all(c.isalnum() or c == '_' for c in key[1:])


def _tjs_literal(value):
    if value is None:
        return 'void'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=True)
    if isinstance(value, (list, tuple)):
        return '[' + ','.join(_tjs_literal(v) for v in value) + ']'
    if isinstance(value, dict):
        parts = []
        for key, val in value.items():
            k = key if _valid_identifier(key) else json.dumps(str(key), ensure_ascii=True)
            parts.append(k + ':' + _tjs_literal(val))
        return '%[' + ','.join(parts) + ']'
    raise CaptureError('unsupported TJS literal type: ' + str(type(value)))


def data_tjs(capture):
    data = build_data(capture)
    header = (
        '// Generated by capture_r_result_bank.py. Local numeric snapshot only.\n'
        '// origin=' + str(capture.get('origin')) + ' captured_at=' + str(capture.get('captured_at_utc')) + '\n'
        '// Do not transmit this generated file or raw game memory data outside the local workspace.\n'
    )
    return header + 'var ' + DATA_GLOBAL + ' = ' + _tjs_literal(data) + ';\n'


def write_bundle(out_dir, capture, capture_bytes=None, extra_summary=None):
    out_dir = Path(out_dir)
    if capture_bytes is None:
        capture_bytes = (json.dumps(capture, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf-8')
    else:
        capture_bytes = bytes(capture_bytes)
    (out_dir / 'capture.json').write_bytes(capture_bytes)
    tjs_text = data_tjs(capture)
    (out_dir / 'r_runtime_result_bank_data.tjs').write_text(tjs_text, encoding='utf-8')
    summary = {
        'ok': True,
        'schema': 'r-runtime-result-bank-summary/1',
        'capture_schema': capture.get('schema'),
        'data_schema': DATA_SCHEMA,
        'capture_sha256': _sha_bytes(capture_bytes),
        'capture_json': str(out_dir / 'capture.json'),
        'data_tjs': str(out_dir / 'r_runtime_result_bank_data.tjs'),
        'origin': capture.get('origin'),
        'state': capture.get('state'),
        'captured_at_utc': capture.get('captured_at_utc'),
        'descriptor_address': capture.get('descriptor_address'),
        'vector_address': capture.get('vector_address'),
        'entry_count': capture.get('entry_count'),
        'missing_value_count': capture.get('missing_value_count'),
        'missing_entry_count': capture.get('missing_entry_count'),
        'stable': capture.get('stable'),
        'source_binding': capture.get('source_binding'),
    }
    if extra_summary:
        summary.update(extra_summary)
    (out_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    return summary


def _validate_snapshot(obj):
    if not isinstance(obj, dict):
        raise CaptureError('snapshot root is not an object')
    if obj.get('schema') != CAPTURE_SCHEMA:
        raise CaptureError('snapshot schema mismatch')
    if obj.get('global_address') != GLOBAL_ADDRESS:
        raise CaptureError('snapshot global_address mismatch')
    if obj.get('entry_stride') != ENTRY_STRIDE:
        raise CaptureError('snapshot entry_stride mismatch')
    count = obj.get('entry_count')
    if isinstance(count, bool) or not isinstance(count, int) or count < 0 or count > MAX_ENTRIES:
        raise CaptureError('snapshot entry_count invalid')
    rows = obj.get('rows')
    if not isinstance(rows, list) or len(rows) != count:
        raise CaptureError('snapshot rows count mismatch')
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or row.get('index') != i:
            raise CaptureError('snapshot row index mismatch')
    if not isinstance(obj.get('origin'), str) or not obj.get('origin'):
        raise CaptureError('snapshot origin missing')
    if not isinstance(obj.get('captured_at_utc'), str) or not obj.get('captured_at_utc'):
        raise CaptureError('snapshot captured_at_utc missing')


def load_snapshot(path):
    raw = Path(path).read_bytes()
    try:
        obj = json.loads(raw.decode('utf-8'))
    except Exception as exc:
        raise CaptureError('snapshot JSON invalid: ' + str(exc))
    _validate_snapshot(obj)
    return obj, raw


def _clean_scalar(value):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float, str)):
        return value
    return None


def _source_binding(helper, manifest, run_id):
    def pick(names):
        if not isinstance(manifest, dict):
            return None
        try:
            return _clean_scalar(helper.findkey(manifest, names))
        except Exception:
            return None

    return {
        'origin': CAPTURE_ORIGIN,
        'manifest_state': 'present' if isinstance(manifest, dict) else 'absent',
        'run_id': run_id,
        'bundle_id': pick(('bundle_id', 'bundleId')),
        'source_sha256': pick(('source_sha256', 'source_sha', 'sourceSha256')),
        'source_size': pick(('source_size', 'sourceSize')),
        'entry': pick(('entry',)),
        'entry_offset': pick(('entry_offset', 'entryOffset')),
        'vm_pc': pick(('vm_pc', 'vmPc')),
        'source_offset': pick(('source_offset', 'sourceOffset')),
        'manifest_origin': pick(('origin', 'diagnostic_origin')),
    }


def _process_meta(helper, proc, ready_path, ready_sha, run_id):
    return {
        'pid': proc_creation_pid(proc),
        'creation_time_filetime': int(proc.creation),
        'creation_time_hex': hex(int(proc.creation)),
        'image_path': proc.image,
        'image_sha256': helper.EXE_PIN,
        'open_rights': helper.PROCESS_ACCESS_NAME,
        'ready_manifest': str(ready_path.resolve()) if ready_path is not None else None,
        'ready_manifest_sha256': ready_sha,
        'run_id': run_id,
    }


def proc_creation_pid(proc):
    # Proc keeps the pid only in its constructor local; the caller supplies it
    # separately and overwrites this field before serialization.
    return None


def _cli_u32(text):
    try:
        value = int(text, 0)
    except ValueError:
        raise argparse.ArgumentTypeError('expected integer or 0x-prefixed u32')
    if value < 0 or value > 0xFFFFFFFF:
        raise argparse.ArgumentTypeError('u32 out of range')
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description='Read-only capture/materialization of R bank2 result state')
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--ready', type=Path, help='existing owned run ready.json manifest')
    source.add_argument('--snapshot', type=Path, help='explicit local saved capture JSON')
    parser.add_argument('--pid', type=_cli_u32, help='existing owned live PID when --ready is not used')
    parser.add_argument('--creation-time', help='process creation FILETIME or ISO time used with --pid')
    parser.add_argument('--out', type=Path, required=True, help='fresh output directory inside the workspace')
    args = parser.parse_args(argv)

    try:
        helper = _load_helper()
        out_dir = helper.prep(str(args.out))
        if args.snapshot is not None:
            if args.pid is not None or args.creation_time is not None:
                raise CaptureError('--snapshot does not accept live process arguments')
            capture, raw = load_snapshot(args.snapshot)
            summary = write_bundle(out_dir, capture, raw, {
                'mode': 'saved_snapshot',
                'source_snapshot': str(args.snapshot.resolve()),
                'source_snapshot_sha256': _sha_bytes(raw),
                'materialized_at_utc': _utc_now(),
                'new_process_read': False,
            })
            print(json.dumps({'ok': True, 'mode': 'saved_snapshot', 'summary': summary['capture_json'], 'data_tjs': summary['data_tjs']}))
            return 0

        manifest = None
        ready_path = None
        ready_sha = None
        run_id = None
        if args.ready is not None:
            if not args.ready.is_file():
                raise CaptureError('ready manifest not found')
            ready_path = args.ready
            ready_sha = _sha_file(ready_path)
            manifest, run_id, pid, creation = helper.ready_info(ready_path)
            if args.pid is not None and args.pid != pid:
                raise CaptureError('--pid does not match ready manifest')
        else:
            if args.pid is None or args.creation_time is None:
                raise CaptureError('live capture requires --ready or both --pid and --creation-time')
            pid = args.pid
            creation = args.creation_time

        runtime = helper.runtime()
        proc = helper.Proc(pid, creation, runtime)
        try:
            source_binding = _source_binding(helper, manifest, run_id)
            process = _process_meta(helper, proc, ready_path, ready_sha, run_id)
            process['pid'] = pid
            captured_at = _utc_now()
            capture = capture_from_reader(proc, process, source_binding, captured_at, mode='live')
            capture['process'] = process
            capture['process']['bytes_read'] = proc.total
        finally:
            proc.close()

        summary = write_bundle(out_dir, capture, extra_summary={
            'mode': 'live',
            'new_process_read': True,
            'ready_manifest': str(ready_path.resolve()) if ready_path is not None else None,
            'run_id': run_id,
        })
        print(json.dumps({'ok': True, 'mode': 'live', 'summary': summary['capture_json'], 'data_tjs': summary['data_tjs']}))
        return 0
    except Exception as exc:
        print('ERROR: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
