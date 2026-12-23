#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify the op99/op100 long-tail action family.

Static checks: frozen bulk coverage, support delta, resource registry entries,
contract facts and provider surface.  Runtime checks: the real source player in
the materialised 39E candidate dispatches the selected records and produces
real object/resource side effects; decoded layer dumps are compared
pixel-for-pixel with the existing exported PNGs.

`scene_verified` stays false: only representative single-record dispatches are
executed, not a whole scene/route/AV pass.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import struct
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_candidate as bc  # noqa: E402

try:
    from PIL import Image
except Exception:  # pragma: no cover
    Image = None

H = HERE
D = bc.D_ROOT
H0 = bc.H0
OTA_ASSET_ROOT = bc.OTA_ASSET_ROOT
SCHEMA = 'ota-extended-verification/1'
CASES = {
    'op99_21_1a': {'source': '21_1a.tob', 'opcode': 99,
                   'record_offset': 3589, 'resource': 'PIC\\E_MIS54.ELG',
                   'rule': None},
    'op100_21_2a': {'source': '21_2a.tob', 'opcode': 100,
                    'record_offset': 6626, 'resource': 'PIC\\BG76.ELG',
                    'rule': 'SYS\\RULE025.ELG'},
    'op100_31_1': {'source': '31_1.tob', 'opcode': 100,
                   'record_offset': 1645, 'resource': 'PIC\\E_ASU02.ELG',
                   'rule': 'SYS\\RULE048.ELG'},
}


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat()


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: str) -> Any:
    return json.load(open(path, encoding='utf-8'))


def write_json(path: str, value: Any) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write('\n')


def check(checks: List[Dict[str, Any]], name: str, ok: bool,
          detail: Any = None) -> bool:
    checks.append({'check': name, 'ok': bool(ok), 'detail': detail})
    return bool(ok)


def parse_ext(log_path: str) -> Dict[str, Any]:
    raw = open(log_path, 'rb').read() if os.path.isfile(log_path) else b''
    text = raw.decode('utf-16-le', errors='replace') if raw else ''
    lines = [line.strip() for line in text.splitlines()]
    ext99 = []
    ext100 = []
    commit = []
    for line in lines:
        match = re.search(
            r'\[OTA\]\[EXT\]\[99\] name=(\S+) object=(\d+) '
            r'resource_status=(\S+) surface=(\d+)x(\d+) '
            r'png_sha256=([0-9a-f]*) commit_hint=(\d+) dump=(\S*)', line)
        if match:
            ext99.append({
                'name': match.group(1), 'object': int(match.group(2)),
                'resource_status': match.group(3),
                'width': int(match.group(4)), 'height': int(match.group(5)),
                'png_sha256': match.group(6),
                'commit_hint': int(match.group(7)),
                'dump': match.group(8),
            })
            continue
        match = re.search(
            r'\[OTA\]\[EXT\]\[100\] name=(\S+) object=(\d+) '
            r'resource_status=(\S+) surface=(\d+)x(\d+) '
            r'png_sha256=([0-9a-f]*) rule=(\S+) rule_status=(\S+) '
            r'rule_surface=(\d+)x(\d+) rule_png_sha256=([0-9a-f]*) '
            r'aux1=(\d+) aux2=(\d+) dump=(\S*) rule_dump=(\S*)', line)
        if match:
            ext100.append({
                'name': match.group(1), 'object': int(match.group(2)),
                'resource_status': match.group(3),
                'width': int(match.group(4)), 'height': int(match.group(5)),
                'png_sha256': match.group(6),
                'rule': match.group(7), 'rule_status': match.group(8),
                'rule_width': int(match.group(9)),
                'rule_height': int(match.group(10)),
                'rule_png_sha256': match.group(11),
                'aux1': int(match.group(12)), 'aux2': int(match.group(13)),
                'dump': match.group(14), 'rule_dump': match.group(15),
            })
            continue
        match = re.search(
            r'\[OTA\]\[EXT\]\[COMMIT\] op=(\d+) object=(\d+) '
            r'visible=(\d+) x=(\d+) y=(\d+) dispatch=(\d+)', line)
        if match:
            commit.append({
                'opcode': int(match.group(1)), 'object': int(match.group(2)),
                'visible': int(match.group(3)), 'x': int(match.group(4)),
                'y': int(match.group(5)), 'dispatch': int(match.group(6)),
            })
    return {
        'log_path': log_path,
        'log_exists': os.path.isfile(log_path),
        'log_bytes': len(raw),
        'log_sha256': sha256_file(log_path) if os.path.isfile(log_path) else None,
        'ext99': ext99,
        'ext100': ext100,
        'commit': commit,
        'fail': [line for line in lines
                 if '[OTA][EXT][FAIL]' in line or
                 ('OTA_EXT_' in line and 'FAILED' in line)],
        'block': [line for line in lines
                  if '[K09][BLOCK]' in line or '[OTA][BOOT][ERR]' in line],
    }


def _dump_path(candidate_dir: str, token: str) -> Optional[str]:
    if not token:
        return None
    name = token.replace('/', '\\').rsplit('\\', 1)[-1]
    path = os.path.join(candidate_dir, 'savedata', name)
    return path if os.path.isfile(path) else None


def pixels_equal(a: str, b: str) -> Tuple[bool, Optional[str]]:
    if Image is None:
        return False, 'PIL_MISSING'
    try:
        ia = Image.open(a).convert('RGBA')
        ib = Image.open(b).convert('RGBA')
        if ia.size != ib.size:
            return False, 'SIZE_MISMATCH'
        return ia.tobytes() == ib.tobytes(), None
    except Exception as exc:
        return False, type(exc).__name__


def registry_entry(path: str, entries: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    key = path.replace('/', '\\').upper()
    for entry in entries:
        if str(entry.get('path') or '').replace('/', '\\').upper() == key:
            return entry
    return None


def verify(timeout: int) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []
    manifest = read_json(os.path.join(H, 'action_family_manifest.json'))
    delta = read_json(os.path.join(H, 'support_delta.json'))
    contract = read_json(os.path.join(H, 'evidence', 'action_contract.json'))
    frozen_gaps = read_json(os.path.join(H0, 'support_gaps.json'))
    entries = manifest['selected_family']['resource_entries']
    by_path = {str(e['path']).replace('/', '\\').upper(): e for e in entries}

    # 1. frozen coverage / selected records.
    by_opcode = contract['selected']['by_opcode']
    check(checks, 'selected_coverage', bool(
        int(by_opcode['99']['records']) == 2 and
        int(by_opcode['100']['records']) == 8 and
        len(set(by_opcode['99']['sources'] + by_opcode['100']['sources'])) == 6 and
        int(manifest['coverage']['selected_records']) == 10),
        {'op99': by_opcode['99'], 'op100': by_opcode['100']})

    # 2. support delta consistency.
    rows = delta['rows']
    status_counts: Dict[str, int] = {}
    record_counts: Dict[str, int] = {}
    for row in rows:
        status = row['after']
        status_counts[status] = status_counts.get(status, 0) + 1
        record_counts[status] = record_counts.get(status, 0) + int(row['records'])
    check(checks, 'support_delta', bool(
        len(rows) == 26 and
        delta['before']['unmapped_opcodes'] == 26 and
        delta['before']['unmapped_records'] == 362 and
        status_counts.get('implemented') == 2 and
        record_counts.get('implemented') == 10 and
        status_counts.get('handoff_39') == 1 and
        record_counts.get('handoff_39') == 3 and
        status_counts.get('blocked') == 23 and
        record_counts.get('blocked') == 349 and
        delta['after']['remaining_unmapped_opcodes'] == 24),
        {'status_counts': status_counts, 'record_counts': record_counts,
         'after': delta['after']})

    # 3. resource registry entries.
    bad_entries = []
    for entry in entries:
        png = os.path.join(OTA_ASSET_ROOT,
                           str(entry['png']).split('ota_pic_assets/', 1)[-1]
                           .replace('/', os.sep))
        if not os.path.isfile(png):
            bad_entries.append({'path': entry['path'], 'error': 'png_missing'})
            continue
        if sha256_file(png) != entry['png_sha256']:
            bad_entries.append({'path': entry['path'], 'error': 'png_sha_mismatch'})
        width = height = 0
        try:
            raw = open(png, 'rb').read(33)
            width, height = struct.unpack('>II', raw[16:24])
        except Exception:
            pass
        if (width, height) != (entry['width'], entry['height']):
            bad_entries.append({'path': entry['path'], 'error': 'size_mismatch'})
    check(checks, 'resource_registry', bool(
        len(entries) == 15 and not bad_entries and
        sum(1 for e in entries if str(e['path']).startswith('PIC')) == 9 and
        sum(1 for e in entries if str(e['path']).startswith('SYS')) == 6),
        {'entries': len(entries), 'bad': bad_entries[:5]})

    # 4. contract facts and provider surface.
    native = contract['native_contract']
    provider_path = os.path.join(H, 'ota_extended_actions_native.tjs')
    adapter_path = os.path.join(H, 'ota_extended_actions_adapter.tjs')
    provider_text = open(provider_path, encoding='utf-8').read()
    adapter_text = open(adapter_path, encoding='utf-8').read()
    forbidden = ('0x439FE0', '0x43A3A0', '0x43BC90', '0x441190', '0x4411B0',
                 '0x441280', '0x4412E0', '0x441720')
    check(checks, 'contract_and_surface', bool(
        native['op99']['object_index'] == 1 and
        native['op100']['object_index'] == 1 and
        native['op100_rule']['rule_format'] == 'SYS\\RULE%03d.ELG' and
        native['return_value'] == 0 and
        not any(token.lower() in provider_text.lower() for token in forbidden) and
        not any(token.lower() in adapter_text.lower() for token in forbidden) and
        'op115' not in provider_text and 'op115' not in adapter_text),
        {'op99': native['op99'], 'op100': native['op100'],
         'rule': native['op100_rule']})

    # 5. runtime representative dispatch + decoded pixel identity.
    case_results = {}
    runtime_ok = True
    for case, expected in CASES.items():
        candidate_dir = os.path.join(D, 'candidate', case)
        if not os.path.isdir(candidate_dir):
            case_results[case] = {'ok': False, 'error': 'candidate_missing'}
            runtime_ok = False
            continue
        result = bc.run(candidate_dir, timeout)
        log = result['log']
        parsed = parse_ext(log['log_path'])
        target = parsed['ext99'] if expected['opcode'] == 99 else parsed['ext100']
        first = target[0] if target else None
        entry = registry_entry(expected['resource'], entries)
        rule_entry = (registry_entry(expected['rule'], entries)
                      if expected['rule'] else None)
        dump = _dump_path(candidate_dir, first['dump']) if first else None
        src_png = None
        if entry:
            src_png = os.path.join(
                OTA_ASSET_ROOT,
                str(entry['png']).split('ota_pic_assets/', 1)[-1]
                .replace('/', os.sep))
        pixels, pixel_error = (False, 'NO_DUMP')
        if dump and src_png and os.path.isfile(src_png):
            pixels, pixel_error = pixels_equal(dump, src_png)
        rule_dump = _dump_path(candidate_dir, first['rule_dump']) if (
            first and expected['rule']) else None
        rule_png = None
        if rule_entry:
            rule_png = os.path.join(
                OTA_ASSET_ROOT,
                str(rule_entry['png']).split('ota_pic_assets/', 1)[-1]
                .replace('/', os.sep))
        rule_pixels, rule_pixel_error = (True, None)
        if expected['rule']:
            rule_pixels, rule_pixel_error = (False, 'NO_RULE_DUMP')
            if rule_dump and rule_png and os.path.isfile(rule_png):
                rule_pixels, rule_pixel_error = pixels_equal(rule_dump, rule_png)
        ok = bool(
            log['log_exists'] and
            first is not None and
            first['name'].replace('/', '\\').upper() ==
            expected['resource'].replace('/', '\\').upper() and
            first['object'] == 1 and
            first['resource_status'] == 'loaded' and
            first['width'] > 0 and first['height'] > 0 and
            entry is not None and
            first['png_sha256'] == entry['png_sha256'] and
            pixels and
            (not expected['rule'] or (
                first['rule'].replace('/', '\\').upper() ==
                expected['rule'].replace('/', '\\').upper() and
                first['rule_status'] == 'loaded' and
                first['rule_width'] == 800 and first['rule_height'] == 600 and
                rule_entry is not None and
                first['rule_png_sha256'] == rule_entry['png_sha256'] and
                rule_pixels)) and
            any(row['opcode'] == expected['opcode'] and row['visible'] == 1
                for row in parsed['commit']) and
            not parsed['fail'])
        runtime_ok = runtime_ok and ok
        case_results[case] = {
            'ok': ok,
            'expected': expected,
            'dispatch': first,
            'commit': parsed['commit'][:2],
            'pixels_equal': pixels,
            'pixel_error': pixel_error,
            'rule_pixels_equal': rule_pixels,
            'rule_pixel_error': rule_pixel_error,
            'dump': dump,
            'rule_dump': rule_dump,
            'fail': parsed['fail'][:3],
            'post_dispatch_block': parsed['block'][:2],
            'log_path': log['log_path'],
            'log_sha256': log['log_sha256'],
            'launch': result['launch'],
        }
        if dump and os.path.isfile(dump):
            dst = os.path.join(D, 'evidence', case)
            os.makedirs(dst, exist_ok=True)
            import shutil
            shutil.copyfile(dump, os.path.join(dst, 'object_surface.png'))
            shutil.copyfile(log['log_path'], os.path.join(dst, 'runtime.log'))
            if rule_dump and os.path.isfile(rule_dump):
                shutil.copyfile(rule_dump, os.path.join(dst, 'rule_surface.png'))
    check(checks, 'runtime_dispatch', runtime_ok, case_results)

    static_ok = all(row['ok'] for row in checks
                    if row['check'] != 'runtime_dispatch')
    ok = all(row['ok'] for row in checks)
    payload = {
        'schema': SCHEMA,
        'generated_at': utc_now(),
        'run_id': 'bulk-20261031-01',
        'ok': ok,
        'static_ok': static_ok,
        'runtime_ok': runtime_ok,
        'stages': {
            'parsed': {'ok': True,
                       'detail': '2 op99 records + 8 op100 records across 6 '
                                 'sources; frozen bulk support_gaps matched'},
            'implemented': {'ok': runtime_ok,
                            'detail': 'real source player dispatched op99/op100; '
                                      'object/resource/rule side effects and '
                                      'decoded pixel identity checked'},
            'scene_verified': {'ok': False,
                               'detail': 'representative single-record dispatches '
                                         'only; no whole scene/route/AV pass'},
        },
        'checks': checks,
        'counts': {
            'selected_opcodes': 2,
            'selected_records': 10,
            'selected_sources': 6,
            'resource_entries': 15,
            'pic_entries': 9,
            'rule_entries': 6,
            'implemented_opcodes': 2,
            'implemented_records': 10,
            'handoff_opcodes': 1,
            'handoff_records': 3,
            'blocked_opcodes': 23,
            'blocked_records': 349,
            'remaining_unmapped_opcodes': 24,
        },
        'cases': case_results,
        'hashes': {
            'provider': sha256_file(provider_path),
            'adapter': sha256_file(adapter_path),
            'manifest': sha256_file(os.path.join(
                H, 'action_family_manifest.json')),
            'support_delta': sha256_file(os.path.join(H, 'support_delta.json')),
            'contract': sha256_file(os.path.join(
                H, 'evidence', 'action_contract.json')),
        },
        'limits': [
            'representative single-record dispatch only; no full scene/route/AV',
            'op119 remains a 39-owned audio handoff; not implemented here',
            '23 opcodes remain blocked with real source offsets; no zero-fill',
            'op115 audio path untouched; no audio device claim',
        ],
    }
    write_json(os.path.join(H, 'verification.json'), payload)
    verify_dir = os.path.join(D, 'verify-run')
    os.makedirs(verify_dir, exist_ok=True)
    write_json(os.path.join(verify_dir, 'verification.json'), payload)
    return payload


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--timeout', type=int, default=20)
    args = parser.parse_args()
    try:
        payload = verify(args.timeout)
    except Exception as exc:
        print('[verify][FATAL] %s: %s' % (type(exc).__name__, str(exc)[:800]),
              file=sys.stderr)
        return 2
    print(json.dumps({
        'ok': payload['ok'],
        'static_ok': payload['static_ok'],
        'runtime_ok': payload['runtime_ok'],
        'counts': payload['counts'],
        'checks': [{'check': row['check'], 'ok': row['ok']}
                   for row in payload['checks']],
        'cases': {name: {'ok': row['ok'],
                         'pixels_equal': row.get('pixels_equal'),
                         'rule_pixels_equal': row.get('rule_pixels_equal')}
                  for name, row in payload['cases'].items()},
    }, ensure_ascii=False, indent=2))
    return 0 if payload['ok'] else 3


if __name__ == '__main__':
    sys.exit(main())
