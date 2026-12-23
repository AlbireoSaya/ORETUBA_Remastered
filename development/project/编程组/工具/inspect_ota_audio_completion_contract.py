#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Inspect the batch-58 OTA op113 production contract (read-only/static).

It reads the frozen H source and the freshly assembled batch-58 candidate; it
does not launch TVP, a desktop, a window, a scene or an audio device.  The six
source records and the historical wait/resume boundary are reused from the
frozen 08 evidence, not re-scanned or re-run.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
OTA = os.path.join(ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
                   '编程组', '原作忠实层', 'OTA')
R = os.path.join(ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
                 '编程组', '原作忠实层', 'R')
H = os.path.join(ROOT, '子代理工作区', 'ISSUE-20261011-02',
                 'dispatch-20261101-node6-ota-audio-completion')
D_ROOT = os.path.join('D:\\E盘暂存\\codex借用\\临时',
                      'ota-audio-completion-production-20261101-58')
CANDIDATE = os.path.join(D_ROOT, 'candidate')
GAME = os.path.join(CANDIDATE, 'game')
N_ROOT = os.path.join(ROOT, '子代理工作区', 'ISSUE-20261011-02',
                      'ota-audio-completion58')
CONTRACT_OUT = os.path.join(N_ROOT, 'contract.json')

EXPECTED_OFFSETS = {
    'sc_04.tob': 13153, 'sc_06.tob': 21595, 'sc_07.tob': 9825,
    'sc_08.tob': 10791, 'sc_09.tob': 14178, 'sc_10.tob': 21409,
}
EXPECTED_PARAMS = [0, 750, 1]
EXPECTED_HASHES = {
    'ota_audio_completion_native.tjs':
        '329679785943c33535fceaf6f7994f3287632341e6ce7e5076c0801ef36a54eb',
    'ota_audio_completion_adapter.tjs':
        '012d18268c2d6e7002c8e61173c4bde05404a7b0656c1ace0edfe06d1b827120',
    'verification.json':
        '49b899f6fbcd1ba6d8a56999c564add8a7ab90a1ef7e3f2778cb5ff868a27b55',
}
BASE_MODULE_HASHES = {
    'ota_scene_audio_native.tjs':
        '9fad7b44403aea6ea2b7304c2c0591fd0d682346338ef73209e509e995a997c7',
    'ota_extended_audio_native.tjs':
        'bb833dd32ce8e50f205df90745daebf8f438ebaa689b0eba960c98c104855fc1',
    'ota_extended_audio_adapter.tjs':
        '69183b9148c35b0ec84d454b0835b889ffe24cdc8915768f8de6db133c13256c',
    'ota_extended_actions_native.tjs':
        '02ee7f74cd089aa16c9a7826efbc3572bd7a4961900654fa888e2ba756d478e8',
    'ota_extended_actions_adapter.tjs':
        '91304472524089ca95a94b921d875ee023d51426c777f692561c8986f0c8161a',
}
INSTALL_ORDER = [
    'ota_scene_audio_native.tjs',
    'OTAAudioInstall();',
    'ota_extended_audio_native.tjs',
    'ota_extended_audio_adapter.tjs',
    'ota_extended_actions_native.tjs',
    'ota_extended_actions_adapter.tjs',
    'ota_audio_completion_native.tjs',
    'ota_audio_completion_adapter.tjs',
    'ota_cold_declaration_bank_data.tjs',
]
PLAYER_ABI_LINES = (
    'function RScenePlayerCreateWorld(state,initState,bundleArg)',
    'function RScenePlayerStatus(state,worldId)',
    'function RScenePlayerRequestWait(state,worldId,ms,tag)',
    'function RScenePlayerResumeWait(state,worldId,token,ok)',
)


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat()


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: str) -> Any:
    with open(path, 'r', encoding='utf-8') as handle:
        return json.load(handle)


def write_json(path: str, value: Any) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write('\n')


def read_text(path: str) -> str:
    with open(path, 'r', encoding='utf-8', newline='') as handle:
        return handle.read()


def file_facts(path: str) -> Dict[str, Any]:
    return {'path': path, 'bytes': os.path.getsize(path),
            'sha256': sha256_file(path)}


def source_facts() -> Dict[str, Any]:
    facts = {}
    for name, expected in EXPECTED_HASHES.items():
        path = os.path.join(H, name)
        actual = sha256_file(path)
        facts[name] = {
            'path': path, 'bytes': os.path.getsize(path),
            'sha256': actual, 'expected_sha256': expected,
            'match': actual == expected,
        }
    facts['evidence/audio_completion_contract.json'] = file_facts(
        os.path.join(H, 'evidence', 'audio_completion_contract.json'))
    facts['audio_completion_manifest.json'] = file_facts(
        os.path.join(H, 'audio_completion_manifest.json'))
    facts['support_delta.json'] = file_facts(
        os.path.join(H, 'support_delta.json'))
    return facts


def config_facts() -> Dict[str, Any]:
    path = os.path.join(GAME, 'ota_config.tjs')
    text = read_text(path)
    execs = re.findall(r"execStorage\(['\"]([^'\"]+)['\"]\)", text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    positions = []
    for token in INSTALL_ORDER:
        at = text.find(token)
        positions.append(at)
    return {
        'path': path,
        'bytes': os.path.getsize(path),
        'sha256': sha256_file(path),
        'execs': execs,
        'install_order': INSTALL_ORDER,
        'install_positions': positions,
        'install_order_increasing': positions == sorted(positions) and
                                    all(p >= 0 for p in positions),
        'completion_native_count': text.count(
            'ota_audio_completion_native.tjs'),
        'completion_adapter_count': text.count(
            'ota_audio_completion_adapter.tjs'),
        'line_count': len(lines),
    }


def module_facts() -> Dict[str, Any]:
    modules = {}
    for name, expected in BASE_MODULE_HASHES.items():
        facts = file_facts(os.path.join(GAME, name))
        facts['expected_sha256'] = expected
        facts['match_base'] = facts['sha256'] == expected
        modules[name] = facts
    for name in ('ota_audio_completion_native.tjs',
                 'ota_audio_completion_adapter.tjs'):
        modules[name] = file_facts(os.path.join(GAME, name))
    return modules


def abi_facts() -> Dict[str, Any]:
    g_player = os.path.join(R, 'r_scene_source_player.tjs')
    c_player = os.path.join(GAME, 'r_scene_source_player.tjs')
    g_host = os.path.join(R, 'r_scene_engine_host.tjs')
    c_host = os.path.join(GAME, 'r_scene_engine_host.tjs')
    g_text = read_text(g_player)
    c_text = read_text(c_player)

    def line_with(text: str, prefix: str) -> str:
        for line in text.splitlines():
            if line.startswith(prefix):
                return line
        return ''

    line_compare = {}
    for prefix in PLAYER_ABI_LINES:
        g_line = line_with(g_text, prefix)
        c_line = line_with(c_text, prefix)
        line_compare[prefix] = {
            'present_g': bool(g_line), 'present_candidate': bool(c_line),
            'identical': bool(g_line) and g_line == c_line,
        }

    call_ctx = read_text(os.path.join(
        GAME, 'r_source_text_record_backend.tjs'))
    action_map = read_text(os.path.join(GAME, 'ota_action_native.tjs'))
    audio = read_text(os.path.join(GAME, 'ota_scene_audio_native.tjs'))
    ui_audio = read_text(os.path.join(GAME, 'ui_audio.tjs'))
    checks = {
        'request_wait': 'function RScenePlayerRequestWait(state,worldId,ms,tag)'
                        in c_text,
        'resume_wait': 'function RScenePlayerResumeWait(state,worldId,token,ok)'
                       in c_text,
        'status_source_offset': 'source_offset:rel' in c_text,
        'status_pending_wait': 'pending_wait:w.pending_wait' in c_text,
        'world_owner_state': 'owner:state,' in c_text,
        'record_at_start': 'function RScenePlayerRecordAt(bundle,rel)' in c_text,
        'bundle_records_next_cursor':
            all(token in read_text(os.path.join(
                GAME, 'ota_scene_bundle_data.tjs'))
                for token in ('"next_cursor"', '"start"')),
        'call_context_frame': 'frame: frame, state: state, world: world' in
                              call_ctx,
        'call_context_param_base': 'param_base: paramBase' in call_ctx,
        'base_action_map': 'function OTAActionForOpcode(op)' in action_map,
        'audio_start_fade': 'function OTAAudioStartFade(from, to, duration, stopEnd)'
                            in audio,
        'audio_target_volume': 'function OTAAudioTargetVolume()' in audio,
        'audio_fade_state': 'var OTAAudioFadeState = void;' in audio,
        'audio_install': 'function OTAAudioInstall()' in audio,
        'ui_audio_bgm': 'var UIAudioBgm' in ui_audio,
        'ui_audio_stop_bgm': 'function uiAudioStopBgm()' in ui_audio,
    }
    return {
        'g_player': file_facts(g_player),
        'candidate_player': file_facts(c_player),
        'g_host': file_facts(g_host),
        'candidate_host': file_facts(c_host),
        'player_abi_lines': line_compare,
        'all_abi_lines_identical': all(row['identical']
                                       for row in line_compare.values()),
        'checks': checks,
        'all_checks': all(checks.values()),
    }


def record_facts() -> Dict[str, Any]:
    contract = read_json(os.path.join(H, 'evidence',
                                      'audio_completion_contract.json'))
    records = contract['op113']['records']
    rows = []
    ok = True
    for row in records:
        match = (EXPECTED_OFFSETS.get(row['source']) == row['offset'] and
                 row['integer_params'] == EXPECTED_PARAMS and
                 row['param_count'] == 3 and
                 row['next_cursor'] == row['end'])
        ok = ok and match
        rows.append({
            'source': row['source'], 'ordinal': row['ordinal'],
            'offset': row['offset'], 'end': row['end'],
            'next_cursor': row['next_cursor'],
            'integer_params': row['integer_params'],
            'param_count': row['param_count'], 'match': match,
        })
    return {
        'count': len(rows), 'sources': sorted({r['source'] for r in rows}),
        'all_params_750': all(r['integer_params'] == EXPECTED_PARAMS
                              for r in rows),
        'all_offsets_expected': all(
            EXPECTED_OFFSETS.get(r['source']) == r['offset'] for r in rows),
        'all_next_cursor_is_end': all(r['next_cursor'] == r['end']
                                     for r in rows),
        'records': rows, 'ok': ok and len(rows) == 6,
    }


def support_facts() -> Dict[str, Any]:
    delta = read_json(os.path.join(H, 'support_delta.json'))
    rows = delta['rows']
    status_counts: Dict[str, int] = {}
    record_counts: Dict[str, int] = {}
    for row in rows:
        status_counts[row['after']] = status_counts.get(row['after'], 0) + 1
        record_counts[row['after']] = (
            record_counts.get(row['after'], 0) + int(row['records']))
    blocked_124_125 = [
        {'opcode': row['opcode'], 'after': row['after'],
         'records': row['records']}
        for row in rows if row['opcode'] in (124, 125)
    ]
    return {
        'rows': len(rows), 'status_counts': status_counts,
        'record_counts': record_counts,
        'before': delta['before_this_module'],
        'after': delta['after_this_module'],
        'frozen_26': delta['frozen_26'],
        'op113': next(({'opcode': row['opcode'], 'after': row['after'],
                        'records': row['records']}
                       for row in rows if row['opcode'] == 113), None),
        'blocked_124_125': blocked_124_125,
        'ok': bool(
            delta['before_this_module']['unmapped_opcodes'] == 23 and
            delta['before_this_module']['unmapped_records'] == 349 and
            status_counts.get('implemented') == 1 and
            record_counts.get('implemented') == 6 and
            status_counts.get('blocked') == 22 and
            record_counts.get('blocked') == 343 and
            delta['after_this_module']['remaining_unmapped_opcodes'] == 22 and
            delta['frozen_26']['implemented_opcodes'] == 4 and
            delta['frozen_26']['implemented_records'] == 19 and
            delta['frozen_26']['blocked_opcodes'] == 22 and
            delta['frozen_26']['blocked_records'] == 343 and
            all(row['after'] == 'blocked' for row in blocked_124_125)),
    }


def parse_historical(path: str) -> Dict[str, Any]:
    raw = open(path, 'rb').read() if os.path.isfile(path) else b''
    text = raw.decode('utf-16-le', errors='replace') if raw else ''
    lines = [line.strip() for line in text.splitlines()]
    comp = [line for line in lines if '[OTA][AUDIO][113]' in line]
    wait = [line for line in comp if '[WAIT]' in line]
    resume = [line for line in comp if '[RESUME]' in line]
    post = [line for line in comp if '[POST]' in line]
    action = [line for line in comp if '[ACTION]' in line]
    test = [line for line in lines if '[AUDIO][113][TEST]' in line]

    def grab(pattern: str, rows: Sequence[str]) -> int:
        for row in rows:
            match = re.search(pattern, row)
            if match:
                return int(match.group(1))
        return -1

    return {
        'log_path': path,
        'log_exists': os.path.isfile(path),
        'log_bytes': len(raw),
        'log_sha256': sha256_file(path) if os.path.isfile(path) else None,
        'source_offset': grab(r'source_offset=(\d+)', action),
        'wait_cursor': grab(r' cursor=(\d+)', wait),
        'wait_resume_target': grab(r'resume_target=(\d+)', wait),
        'wait_fade_active': grab(r'fade_active=(\d+)', wait),
        'resume_cursor': grab(r'cursor=(\d+)', resume),
        'resume_ok': grab(r'ok=(\d+)', resume),
        'resume_resumed': grab(r'resumed=(\d+)', resume),
        'post_cursor': grab(r'cursor=(\d+)', post),
        'post_waiting': grab(r'waiting=(\d+)', post),
        'pre_bgm_ok': grab(r'pre_bgm ok=(\d+)', test),
        'hold': any('auto_timer_stopped=1' in row for row in lines),
        'action_bgm_before_empty': any(
            'bgm_before= bgm_status=' in row for row in action),
        'action_bgm_status_stop': any('bgm_status=stop' in row
                                      for row in action),
        'not_rerun': True,
    }


def historical_facts() -> Dict[str, Any]:
    verification = read_json(os.path.join(H, 'verification.json'))
    log = parse_historical(os.path.join(
        H, 'evidence', 'op113_sc_04_test', 'runtime.log'))
    boundary_ok = bool(
        log['log_exists'] and
        log['source_offset'] == 13153 and
        log['wait_cursor'] == 13153 and
        log['wait_resume_target'] == 13182 and
        log['wait_fade_active'] == 1 and
        log['resume_cursor'] == 13182 and
        log['resume_ok'] == 1 and
        log['resume_resumed'] == 1 and
        log['post_cursor'] == 13182 and
        log['post_waiting'] == 0 and log['hold'])
    audio_fade_proven = bool(log['pre_bgm_ok'] == 1 and
                             not log['action_bgm_before_empty'])
    return {
        'verification': {
            'ok': verification.get('ok'),
            'partial': verification.get('partial'),
            'static_ok': verification.get('static_ok'),
            'runtime_ok': verification.get('runtime_ok'),
            'historical_wait_resume_ok':
                verification.get('historical_wait_resume_ok'),
            'audio_fade_stop_proven':
                verification.get('audio_fade_stop_proven'),
            'scene_verified': verification.get('scene_verified'),
        },
        'log': log,
        'boundary_ok': boundary_ok,
        'audio_fade_stop_proven': audio_fade_proven,
        'runtime_ok': False,
        'scene_verified': False,
        'reused_not_rerun': True,
    }


def disk_facts() -> Dict[str, Any]:
    total = 0
    files = 0
    junctions = 0
    largest = 0
    for base, dirs, names in os.walk(D_ROOT, followlinks=False):
        keep = []
        for name in dirs:
            path = os.path.join(base, name)
            try:
                st = os.lstat(path)
                attrs = getattr(st, 'st_file_attributes', 0)
                is_rep = bool(attrs & getattr(
                    __import__('stat'), 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400))
            except OSError:
                is_rep = False
            if is_rep:
                junctions += 1
            else:
                keep.append(name)
        dirs[:] = keep
        for name in names:
            path = os.path.join(base, name)
            try:
                st = os.lstat(path)
            except OSError:
                continue
            total += int(st.st_size)
            files += 1
            largest = max(largest, int(st.st_size))
    return {'bytes': total, 'files': files, 'junctions': junctions,
            'largest_file_bytes': largest}


def build_contract() -> Dict[str, Any]:
    if not os.path.isdir(GAME):
        raise RuntimeError('batch-58 candidate missing: ' + CANDIDATE)
    contract = {
        'schema': 'ota-audio-completion-production-contract/58',
        'batch': 58,
        'issue': 'ISSUE-20261011-02',
        'generated_at': utc_now(),
        'mode': 'static_read_only_no_TVP_window_desktop_GUI_audio',
        'source_h': H,
        'source_h_facts': source_facts(),
        'g_files': {
            'native': file_facts(os.path.join(
                OTA, 'ota_audio_completion_native.tjs')),
            'adapter': file_facts(os.path.join(
                OTA, 'ota_audio_completion_adapter.tjs')),
        },
        'candidate': CANDIDATE,
        'game': GAME,
        'normal_entry': os.path.join(CANDIDATE, 'start.cmd'),
        'config': config_facts(),
        'modules': module_facts(),
        'records': record_facts(),
        'support': support_facts(),
        'abi': abi_facts(),
        'historical': historical_facts(),
        'disk': disk_facts(),
        'evidence_boundaries': {
            'audio_fade_stop_proven': False,
            'runtime_ok': False,
            'scene_verified': False,
            'historical_wait_resume_only': True,
            'no_new_gui': True,
            'no_new_sound': True,
            'normal_not_launched': True,
        },
    }
    write_json(CONTRACT_OUT, contract)
    return contract


def main() -> int:
    try:
        contract = build_contract()
    except Exception as exc:
        print('[inspect][FATAL] %s: %s' %
              (type(exc).__name__, str(exc)[:800]), file=sys.stderr)
        return 2
    print(json.dumps({
        'contract': CONTRACT_OUT,
        'config_order_ok': contract['config']['install_order_increasing'],
        'records_ok': contract['records']['ok'],
        'support_ok': contract['support']['ok'],
        'abi_ok': contract['abi']['all_checks'] and
                  contract['abi']['all_abi_lines_identical'],
        'historical_boundary_ok': contract['historical']['boundary_ok'],
        'audio_fade_stop_proven':
            contract['historical']['audio_fade_stop_proven'],
        'disk': contract['disk'],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
