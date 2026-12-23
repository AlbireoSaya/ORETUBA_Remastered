#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify the OTA op119 SE lane family.

Static: frozen 3-record/3-source coverage, support delta, assets, provider
surface, normal-entry config.  Runtime: three representative real source
records in muted private-desktop candidates; the existing 12-lane ui_audio
performs open/play/stop/override and the decoded lane state is logged.

`scene_verified` stays false: single-record representative dispatch only.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Sequence

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_candidate as bc  # noqa: E402

H = HERE
D = bc.D_ROOT
H0 = bc.H0
CASES = {
    'op119_14_1b': {
        'source': '14_1b.tob', 'offset': 8258,
        'resource': 'SE\\SE633.OGG', 'storage': 'audio_assets_ota/se/se633.ogg',
        'volume_raw': 200, 'override': 'SE\\SE605.OGG',
        'override_storage': 'audio_assets_ota/se/se605.ogg',
    },
    'op119_42_3': {
        'source': '42_3.tob', 'offset': 368,
        'resource': 'SE\\SE605.OGG', 'storage': 'audio_assets_ota/se/se605.ogg',
        'volume_raw': 3000, 'override': 'SE\\SE633.OGG',
        'override_storage': 'audio_assets_ota/se/se633.ogg',
    },
    'op119_51_1': {
        'source': '51_1.tob', 'offset': 14248,
        'resource': 'SE\\SE772.OGG', 'storage': 'audio_assets_ota/se/se772.ogg',
        'volume_raw': 1000, 'override': 'SE\\SE633.OGG',
        'override_storage': 'audio_assets_ota/se/se633.ogg',
    },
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


def parse_log(path: str) -> Dict[str, Any]:
    raw = open(path, 'rb').read() if os.path.isfile(path) else b''
    text = raw.decode('utf-16-le', errors='replace') if raw else ''
    lines = [line.strip() for line in text.splitlines()]
    actions = []
    observes = []
    stops = []
    overrides = []
    for line in lines:
        m = re.search(
            r'\[AUDIO\]\[119\] source=(\S+) mapped=(\S+) lane=(\d+) '
            r'native_channel=(\d+) volume_raw=(\d+) volume=(\d+) flag=(\d+) '
            r'mute=(\d+) status=(\S+) count=(\d+) dispatch=(\d+)', line)
        if m:
            actions.append({
                'source': m.group(1), 'mapped': m.group(2),
                'lane': int(m.group(3)), 'native_channel': int(m.group(4)),
                'volume_raw': int(m.group(5)), 'volume': int(m.group(6)),
                'flag': int(m.group(7)), 'mute': int(m.group(8)),
                'status': m.group(9), 'count': int(m.group(10)),
                'dispatch': int(m.group(11)),
            })
            continue
        m = re.search(
            r'\[AUDIO\]\[OBSERVE\] label=(\S+) lane=(-?\d+) path=(\S*) '
            r'volume=(-?\d+) status=(\S*) count=(-?\d+)', line)
        if m:
            observes.append({
                'label': m.group(1), 'lane': int(m.group(2)),
                'path': m.group(3), 'volume': int(m.group(4)),
                'status': m.group(5), 'count': int(m.group(6)),
            })
            continue
        m = re.search(
            r'\[AUDIO\]\[STOP\] lane=(\d+) ok=(\d+) current=(\S*) '
            r'stop_count=(\d+)', line)
        if m:
            stops.append({
                'lane': int(m.group(1)), 'ok': int(m.group(2)),
                'current': m.group(3), 'stop_count': int(m.group(4)),
            })
            continue
        m = re.search(
            r'\[AUDIO\]\[OVERRIDE\] lane=(\d+) mapped=(\S+) current=(\S*) '
            r'mute=(\d+)', line)
        if m:
            overrides.append({
                'lane': int(m.group(1)), 'mapped': m.group(2),
                'current': m.group(3), 'mute': int(m.group(4)),
            })
    return {
        'log_path': path,
        'log_exists': os.path.isfile(path),
        'log_bytes': len(raw),
        'log_sha256': sha256_file(path) if os.path.isfile(path) else None,
        'actions': actions,
        'observes': observes,
        'stops': stops,
        'overrides': overrides,
        'fail': [line for line in lines
                 if '[OTA][AUDIO][TEST][ERR]' in line or
                 ('OTA_EXT_AUDIO_' in line and 'FAILED' in line)],
        'block': [line for line in lines
                  if '[K09][BLOCK]' in line or '[OTA][BOOT][ERR]' in line],
    }


def observe_map(observes: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {row['label']: row for row in observes}


def verify(timeout: int) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []
    manifest = read_json(os.path.join(H, 'audio_family_manifest.json'))
    delta = read_json(os.path.join(H, 'support_delta.json'))
    contract = read_json(os.path.join(H, 'evidence', 'audio_contract.json'))
    entries = {e['source']: e for e in manifest['selected_family']['assets']}

    # 1. frozen selected coverage.
    records = contract['op119']['records']
    check(checks, 'selected_coverage', bool(
        len(records) == 3 and
        contract['op119']['count'] == 3 and
        sorted(contract['op119']['sources']) ==
        ['14_1b.tob', '42_3.tob', '51_1.tob'] and
        all(r['param_count'] == 4 and r['lane'] == 3 and r['flag'] == 0
            for r in records)),
        {'records': records})

    # 2. support delta.
    rows = delta['rows']
    status_counts: Dict[str, int] = {}
    record_counts: Dict[str, int] = {}
    for row in rows:
        status = row['after']
        status_counts[status] = status_counts.get(status, 0) + 1
        record_counts[status] = record_counts.get(status, 0) + int(row['records'])
    check(checks, 'support_delta', bool(
        delta['before_this_module']['unmapped_opcodes'] == 24 and
        delta['before_this_module']['unmapped_records'] == 352 and
        status_counts.get('implemented') == 1 and
        record_counts.get('implemented') == 3 and
        status_counts.get('blocked') == 23 and
        record_counts.get('blocked') == 349 and
        delta['after_this_module']['remaining_unmapped_opcodes'] == 23 and
        delta['frozen_26']['implemented_opcodes'] == 3 and
        delta['frozen_26']['implemented_records'] == 13),
        {'status_counts': status_counts, 'record_counts': record_counts,
         'after': delta['after_this_module']})

    # 3. assets.
    asset_bad = []
    for source, entry in entries.items():
        path = os.path.join(bc.OTA_AUDIO_ROOT, 'se',
                            entry['storage'].rsplit('/', 1)[-1])
        if not os.path.isfile(path):
            asset_bad.append({'source': source, 'error': 'missing'})
        elif sha256_file(path) != entry['sha256']:
            asset_bad.append({'source': source, 'error': 'sha_mismatch'})
        elif os.path.getsize(path) != entry['bytes']:
            asset_bad.append({'source': source, 'error': 'size_mismatch'})
    check(checks, 'audio_assets', bool(len(entries) == 3 and not asset_bad),
          {'assets': list(entries), 'bad': asset_bad})

    # 4. provider surface and normal entry.
    provider = open(os.path.join(H, 'ota_extended_audio_native.tjs'),
                    encoding='utf-8').read()
    adapter = open(os.path.join(H, 'ota_extended_audio_adapter.tjs'),
                   encoding='utf-8').read()
    forbidden = ('0x4417C0', '0x4417c0', '0x43E980', '0x43e980',
                 '0x43E7E0', '0x43e7e0', '0x4BBCD0', '0x4bbcd0',
                 '0x4BBD70', '0x4bbd70', '0x435370', '0x435370')
    normal = os.path.join(D, 'candidate', 'op119_14_1b')
    normal_cfg = os.path.join(normal, 'game', 'ota_config.tjs')
    normal_text = open(normal_cfg, encoding='utf-8').read() if os.path.isfile(
        normal_cfg) else ''
    normal_mute = os.path.isfile(os.path.join(normal, 'game', 'audiomute.txt'))
    check(checks, 'provider_and_normal_entry', bool(
        'uiAudioPlaySe' in provider and 'uiAudioStopSe' in provider and
        'new WaveSoundBuffer' not in provider and
        not any(token in provider or token in adapter for token in forbidden) and
        'op115' not in provider and 'op115' not in adapter and
        os.path.isdir(normal) and not normal_mute and
        'OTAExtAudioTestStart' not in normal_text and
        'mute=0' in normal_text),
        {'normal': normal, 'normal_mute': normal_mute,
         'normal_has_test': 'OTAExtAudioTestStart' in normal_text})

    # 5. runtime muted dispatch/stop/override.
    case_results = {}
    runtime_ok = True
    for case, expected in CASES.items():
        candidate = os.path.join(D, 'candidate', case + '_test')
        if not os.path.isdir(candidate):
            case_results[case] = {'ok': False, 'error': 'candidate_missing'}
            runtime_ok = False
            continue
        result = bc.run(candidate, timeout)
        log = result['log']
        parsed = parse_log(log['log_path'])
        action = parsed['actions'][0] if parsed['actions'] else None
        obs = observe_map(parsed['observes'])
        stops = parsed['stops']
        overrides = parsed['overrides']
        ok = bool(
            log['log_exists'] and action is not None and
            action['source'].replace('/', '\\').upper() ==
            expected['resource'].replace('/', '\\').upper() and
            action['mapped'] == expected['storage'] and
            action['lane'] == 3 and action['volume_raw'] == expected['volume_raw'] and
            action['volume'] == 0 and action['flag'] == 0 and
            action['mute'] == 1 and action['status'] == 'play' and
            action['count'] == 1 and
            obs.get('after_source', {}).get('path') == expected['storage'] and
            obs.get('after_source', {}).get('status') == 'play' and
            obs.get('after_source', {}).get('volume') == 0 and
            len(stops) >= 1 and stops[0]['ok'] == 1 and
            stops[0]['current'] == '' and
            obs.get('after_stop', {}).get('path') == '' and
            obs.get('after_stop', {}).get('status') == 'stop' and
            len(overrides) >= 1 and
            overrides[0]['mapped'] == expected['override_storage'] and
            overrides[0]['current'] == expected['override_storage'] and
            obs.get('after_override', {}).get('path') ==
            expected['override_storage'] and
            obs.get('after_override', {}).get('status') == 'play' and
            len(stops) >= 2 and stops[1]['ok'] == 1 and
            stops[1]['current'] == '' and
            obs.get('after_override_stop', {}).get('path') == '' and
            obs.get('after_override_stop', {}).get('status') == 'stop' and
            not parsed['fail'])
        runtime_ok = runtime_ok and ok
        case_results[case] = {
            'ok': ok,
            'expected': expected,
            'action': action,
            'observe': obs,
            'stops': stops[:2],
            'override': overrides[:1],
            'fail': parsed['fail'][:3],
            'post_dispatch_block': parsed['block'][:2],
            'log_path': log['log_path'],
            'log_sha256': log['log_sha256'],
            'launch': result['launch'],
        }
        if log['log_exists']:
            dst = os.path.join(D, 'evidence', case)
            os.makedirs(dst, exist_ok=True)
            import shutil
            shutil.copyfile(log['log_path'], os.path.join(dst, 'runtime.log'))
    check(checks, 'runtime_dispatch', runtime_ok, case_results)

    static_ok = all(row['ok'] for row in checks
                    if row['check'] != 'runtime_dispatch')
    ok = all(row['ok'] for row in checks)
    payload = {
        'schema': 'ota-extended-audio-verification/1',
        'generated_at': utc_now(),
        'run_id': 'bulk-20261031-01',
        'ok': ok,
        'static_ok': static_ok,
        'runtime_ok': runtime_ok,
        'stages': {
            'parsed': {'ok': True,
                       'detail': '3 op119 records / 3 sources / 3 SE assets '
                                 'from frozen bulk and existing cache'},
            'implemented': {'ok': runtime_ok,
                            'detail': 'real source player dispatched op119; '
                                      'uiAudioPlaySe lane 3 open/play/stop/'
                                      'override observed with volume 0'},
            'scene_verified': {'ok': False,
                               'detail': 'representative single-record dispatch '
                                         'only; no full scene/route/AV or ear pass'},
        },
        'checks': checks,
        'counts': {
            'selected_opcodes': 1,
            'selected_records': 3,
            'selected_sources': 3,
            'audio_assets': 3,
            'implemented_opcodes_this_module': 1,
            'implemented_records_this_module': 3,
            'blocked_opcodes': 23,
            'blocked_records': 349,
            'remaining_unmapped_opcodes': 23,
            'frozen_implemented_opcodes': 3,
            'frozen_implemented_records': 13,
        },
        'cases': case_results,
        'hashes': {
            'provider': sha256_file(os.path.join(
                H, 'ota_extended_audio_native.tjs')),
            'adapter': sha256_file(os.path.join(
                H, 'ota_extended_audio_adapter.tjs')),
            'manifest': sha256_file(os.path.join(
                H, 'audio_family_manifest.json')),
            'support_delta': sha256_file(os.path.join(H, 'support_delta.json')),
            'contract': sha256_file(os.path.join(
                H, 'evidence', 'audio_contract.json')),
            'lane_ui_audio': sha256_file(bc.LANE_UI_AUDIO),
        },
        'limits': [
            'single-record representative dispatch only; no whole scene/route/AV',
            'test was muted (audiomute.txt; volume 0); normal entry is static '
            'config-checked, not audibly run',
            'op113 blocking BGM fade remains blocked; no wait engine added',
            '23 opcodes / 349 records remain blocked with real offsets',
            'no op115/core/39/G modification; no system/user volume change',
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
        print('[verify][FATAL] %s: %s' % (type(exc).__name__,
                                         str(exc)[:800]),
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
                         'action': row.get('action'),
                         'observe': row.get('observe')}
                  for name, row in payload['cases'].items()},
    }, ensure_ascii=False, indent=2))
    return 0 if payload['ok'] else 3


if __name__ == '__main__':
    sys.exit(main())
