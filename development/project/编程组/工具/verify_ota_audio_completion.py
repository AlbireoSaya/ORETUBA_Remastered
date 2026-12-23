#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static verification for the batch-58 OTA op113 production integration.

Pure read-only/offline.  It reuses the frozen 08 contracts, six records and the
already-captured 06/07 wait/resume log; it does not launch TVP, a desktop, a
window, a scene, GUI input or an audio device.  The four historical static
checks (coverage, support delta, provider surface, candidate artifacts) are
retained, plus the production ABI/install checks.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import sys
from typing import Any, Dict, List, Sequence

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inspect_ota_audio_completion_contract as ic  # noqa: E402
import build_ota_scene_candidate as scene  # noqa: E402

H = ic.H
OTA = ic.OTA
CANDIDATE = ic.CANDIDATE
GAME = ic.GAME
N_ROOT = ic.N_ROOT
D_ROOT = ic.D_ROOT
VERIFY_OUT = os.path.join(N_ROOT, 'verification.json')
D_CHECK_OUT = os.path.join(D_ROOT, 'check', 'verification.json')

FROZEN_HASHES = {
    'ota_audio_completion_native.tjs':
        '329679785943c33535fceaf6f7994f3287632341e6ce7e5076c0801ef36a54eb',
    'ota_audio_completion_adapter.tjs':
        '012d18268c2d6e7002c8e61173c4bde05404a7b0656c1ace0edfe06d1b827120',
    'verification.json':
        '49b899f6fbcd1ba6d8a56999c564add8a7ab90a1ef7e3f2778cb5ff868a27b55',
    'evidence/audio_completion_contract.json':
        'a37eadc9b2c5558d14dc26427834663d6b1694e47d4c29221dc14b8ebbe3e86d',
    'audio_completion_manifest.json':
        '55e1c516bcd1d106257ee76a82a2b1996298a49070006c5b4c02dd3f29c91c22',
    'support_delta.json':
        '9da981d7d2fe51c13a4252fd8fc2c449e8b724d9d346481688b8331a03e4c0af',
    'README.md':
        '2f8edd4cfc1ce75cde1e3683f7767914b9dd3657d2662dc4b5ed197b1b065208',
    'integration.patch':
        'c420bb90bb990f3af3d7f75a9fdadefaba2e13cdeebbfbcd932571fe897d8841',
    'build_candidate.py':
        '0e252ebfe7b31f0043a0bdfb47480aedc0ed00fc20b419e982bb627aecf53518',
    'inspect_audio_completion_contract.py':
        'e78ca51c1aefa3d78a324d68f7c2e71fc01a59ecea8569480bd3f9569a33a010',
    'verify_audio_completion.py':
        'd695039f40d1059ef661bbd614f5bbc909dd955e780377c69ff463d99a2ff5c3',
    'run_family.cmd':
        '3b4255db4f05d987134e533f88aeea589c45242b2d983ba5d9638d4055abf526',
}

FORBIDDEN = (
    '0x4416C0', '0x4416c0', '0x435370', '0x435370', '0x43E980', '0x43e980',
    '13153', '13182', '21595', '21624', '9825', '9854', '10791', '10820',
    '14178', '14207', '21409', '21438',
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


def check(checks: List[Dict[str, Any]], name: str, ok: bool,
          detail: Any = None) -> bool:
    checks.append({'check': name, 'ok': bool(ok), 'detail': detail})
    return bool(ok)


def frozen_source_ok() -> Dict[str, Any]:
    rows = {}
    ok = True
    for rel, expected in FROZEN_HASHES.items():
        path = os.path.join(H, rel.replace('/', os.sep))
        exists = os.path.isfile(path)
        actual = sha256_file(path) if exists else None
        match = exists and actual == expected
        ok = ok and match
        rows[rel] = {
            'exists': exists, 'bytes': os.path.getsize(path) if exists else 0,
            'sha256': actual, 'expected_sha256': expected, 'match': match,
        }
    return {'ok': ok, 'files': rows}


def provider_ok(native_text: str, adapter_text: str) -> Dict[str, Any]:
    def count(token: str) -> int:
        return native_text.count(token) + adapter_text.count(token)

    required_native = [
        'OTAAudioStartFade', 'OTAAudioTargetVolume',
        'RScenePlayerRequestWait', 'RScenePlayerResumeWait',
        'RScenePlayerStatus', 'world.bundle.records', 'next_cursor',
        'source_base', 'RSceneMemRead32', 'new Timer',
        'OTACompletionActionForOpcode', 'OTACompletionInstall',
        'done ? 1 : 0', 'resumed != 1',
        'OTA_EXT_COMPLETION_WAIT_TOKEN_EMPTY',
    ]
    required_adapter = [
        'OTAAudioStartFade', 'OTAAudioTargetVolume',
        'OTACompletionInstall', 'OTACompletionAdapterInstall',
    ]
    forbidden_hits = sorted({token for token in FORBIDDEN
                            if token in native_text or token in adapter_text})
    banned = ['new WaveSoundBuffer', 'RScenePlayerStep', 'RSceneVM',
              'op115', 'uiAudioPlayBgm']
    banned_hits = sorted({token for token in banned
                          if token in native_text or token in adapter_text})
    details = {
        'native_bytes': len(native_text.encode('utf-8')),
        'adapter_bytes': len(adapter_text.encode('utf-8')),
        'missing_native': [t for t in required_native
                           if t not in native_text],
        'missing_adapter': [t for t in required_adapter
                            if t not in adapter_text],
        'forbidden_hits': forbidden_hits,
        'banned_surface_hits': banned_hits,
        'resume_wait_calls': native_text.count(
            'resumed = RScenePlayerResumeWait('),
        'start_fade_calls': native_text.count(
            'fade(target, 0, duration, 1)'),
        'start_fade_assignment': 'global.OTAAudioStartFade' in native_text,
        'wait_request_assignment': 'global.RScenePlayerRequestWait' in
                                   native_text,
        'next_cursor_lookup': 'rows[ri].next_cursor' in native_text,
        'start_lookup': 'rows[ri].start' in native_text,
        'source_base_correction': 'source_base) + nextRel' in native_text,
        'throw_count': count('throw new global.Exception'),
    }
    ok = bool(
        not details['missing_native'] and
        not details['missing_adapter'] and
        not forbidden_hits and not banned_hits and
        details['resume_wait_calls'] == 1 and
        details['start_fade_calls'] == 1 and
        details['start_fade_assignment'] and
        details['wait_request_assignment'] and
        details['next_cursor_lookup'] and details['start_lookup'] and
        details['source_base_correction'] and details['throw_count'] >= 3)
    details['ok'] = ok
    return details


def candidate_ok(contract: Dict[str, Any]) -> Dict[str, Any]:
    start = os.path.join(CANDIDATE, 'start.cmd')
    readme = os.path.join(CANDIDATE, 'README_OTA.txt')
    metadata_path = os.path.join(D_ROOT, 'metadata', 'build.json')
    start_text = read_text(start) if os.path.isfile(start) else ''
    readme_text = read_text(readme) if os.path.isfile(readme) else ''
    metadata = read_json(metadata_path) if os.path.isfile(metadata_path) else {}
    base_exe = os.path.join(
        'D:\\E盘暂存\\codex借用\\临时',
        'ota-shared-se-family-production-20261101-55', 'candidate', 'runtime',
        'tvpwin32.exe')
    runtime_exe = os.path.join(CANDIDATE, 'runtime', 'tvpwin32.exe')
    base_exe_sha = sha256_file(base_exe) if os.path.isfile(base_exe) else None
    runtime_exe_sha = sha256_file(runtime_exe) if os.path.isfile(
        runtime_exe) else None
    audio_mute = os.path.isfile(os.path.join(GAME, 'audiomute.txt'))
    savedata = os.path.isdir(os.path.join(CANDIDATE, 'savedata'))
    logs = [name for name in os.listdir(CANDIDATE)
            if name.lower().endswith('.log')] if os.path.isdir(
                CANDIDATE) else []
    junctions = metadata.get('junctions') or []
    junction_ok = bool(junctions) and all(
        row.get('target_exists') for row in junctions)
    base_modules = contract['modules']
    modules_ok = all(row.get('match_base', True) for row in
                     base_modules.values())
    details = {
        'candidate_exists': os.path.isdir(CANDIDATE),
        'start_exists': os.path.isfile(start),
        'start_noauto': 'autoscene.txt' in start_text,
        'start_has_no_autorun': '-autorun' not in start_text,
        'readme_exists': os.path.isfile(readme),
        'readme_static_only': 'STATIC BUILD ONLY' in readme_text,
        'audiomute_present': audio_mute,
        'savedata_present': savedata,
        'log_files': logs,
        'metadata_no_run': metadata.get('no_run') is True,
        'runtime_launched': bool(metadata.get('runtime_launched')),
        'sound_launched': bool(metadata.get('sound_launched')),
        'runtime_exe_sha256': runtime_exe_sha,
        'base_runtime_exe_sha256': base_exe_sha,
        'runtime_exe_match': bool(runtime_exe_sha and
                                  runtime_exe_sha == base_exe_sha),
        'junction_count': len(junctions),
        'junction_targets_exist': junction_ok,
        'disk_bytes': contract['disk']['bytes'],
        'disk_under_64MiB': contract['disk']['bytes'] < 64 * 1024 * 1024,
        'base_modules_match': modules_ok,
    }
    ok = bool(
        details['candidate_exists'] and details['start_exists'] and
        details['start_noauto'] and details['start_has_no_autorun'] and
        details['readme_exists'] and details['readme_static_only'] and
        not audio_mute and not savedata and not logs and
        details['metadata_no_run'] and not details['runtime_launched'] and
        not details['sound_launched'] and details['runtime_exe_match'] and
        details['junction_targets_exist'] and details['disk_under_64MiB'] and
        details['base_modules_match'])
    details['ok'] = ok
    return details


def run_entry_ok() -> Dict[str, Any]:
    path = os.path.join(HERE, 'run_ota_audio_completion.cmd')
    text = read_text(path) if os.path.isfile(path) else ''
    details = {
        'path': path,
        'exists': os.path.isfile(path),
        'has_build': ':build' in text,
        'has_contract': ':contract' in text,
        'has_verify': ':verify' in text,
        'has_run_target': bool(re.search(r'^:run\b', text, re.M)),
        'mentions_tvpwin32': 'tvpwin32' in text,
        'mentions_start_cmd': 'start.cmd' in text,
        'mentions_start_auto': 'start_auto' in text,
    }
    details['ok'] = bool(
        details['exists'] and details['has_build'] and
        details['has_contract'] and details['has_verify'] and
        not details['has_run_target'] and not details['mentions_tvpwin32'] and
        not details['mentions_start_cmd'] and
        not details['mentions_start_auto'])
    return details


def verify() -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []
    contract = ic.build_contract()
    frozen = frozen_source_ok()
    check(checks, 'frozen_source_integrity', frozen['ok'], frozen)

    g_native = read_text(os.path.join(OTA,
                                      'ota_audio_completion_native.tjs'))
    g_adapter = read_text(os.path.join(OTA,
                                       'ota_audio_completion_adapter.tjs'))
    g_native_sha = sha256_file(os.path.join(
        OTA, 'ota_audio_completion_native.tjs'))
    g_adapter_sha = sha256_file(os.path.join(
        OTA, 'ota_audio_completion_adapter.tjs'))
    check(checks, 'g_source_frozen', bool(
        g_native_sha == FROZEN_HASHES['ota_audio_completion_native.tjs'] and
        g_adapter_sha == FROZEN_HASHES['ota_audio_completion_adapter.tjs']),
        {'native_sha256': g_native_sha, 'adapter_sha256': g_adapter_sha})

    cfg = contract['config']
    modules = contract['modules']
    install_ok = bool(
        cfg['install_order_increasing'] and
        cfg['completion_native_count'] == 1 and
        cfg['completion_adapter_count'] == 1 and
        all(name in cfg['execs'] for name in (
            'ota_scene_audio_native.tjs', 'ota_extended_audio_native.tjs',
            'ota_extended_audio_adapter.tjs',
            'ota_extended_actions_native.tjs',
            'ota_extended_actions_adapter.tjs',
            'ota_audio_completion_native.tjs',
            'ota_audio_completion_adapter.tjs')) and
        all(row.get('match_base', True) for row in modules.values()) and
        os.path.isfile(os.path.join(GAME, 'ota_audio_completion_native.tjs')) and
        os.path.isfile(os.path.join(GAME, 'ota_audio_completion_adapter.tjs')))
    check(checks, 'assembly_install_order', install_ok, {
        'install_order': cfg['install_order'],
        'positions': cfg['install_positions'],
        'execs': cfg['execs'],
        'completion_counts': [cfg['completion_native_count'],
                              cfg['completion_adapter_count']],
        'modules': {name: {
            'bytes': row['bytes'], 'sha256': row['sha256'],
            'match_base': row.get('match_base')}
            for name, row in modules.items()},
    })

    check(checks, 'selected_coverage', contract['records']['ok'],
          contract['records'])
    check(checks, 'support_delta', contract['support']['ok'],
          contract['support'])
    provider = provider_ok(g_native, g_adapter)
    check(checks, 'provider_surface', provider['ok'], provider)
    candidate = candidate_ok(contract)
    check(checks, 'candidate_artifacts', candidate['ok'], candidate)
    check(checks, 'abi_compatibility', bool(
        contract['abi']['all_checks'] and
        contract['abi']['all_abi_lines_identical']), contract['abi'])
    check(checks, 'no_fake_success', bool(
        provider['throw_count'] >= 3 and
        'done ? 1 : 0' in g_native and
        'resumed != 1' in g_native and
        'RScenePlayerResumeWait(' in g_native), {
            'throw_count': provider['throw_count'],
            'resume_wait_calls': provider['resume_wait_calls'],
            'start_fade_calls': provider['start_fade_calls'],
        })
    run_entry = run_entry_ok()
    check(checks, 'no_runtime_entry', run_entry['ok'], run_entry)
    check(checks, 'historical_wait_resume', contract['historical']['boundary_ok'],
          contract['historical'])

    static_names = {
        'frozen_source_integrity', 'g_source_frozen',
        'assembly_install_order', 'selected_coverage', 'support_delta',
        'provider_surface', 'candidate_artifacts', 'abi_compatibility',
        'no_fake_success', 'no_runtime_entry',
    }
    static_ok = all(row['ok'] for row in checks
                    if row['check'] in static_names)
    historical_ok = next(row['ok'] for row in checks
                         if row['check'] == 'historical_wait_resume')
    payload = {
        'schema': 'ota-audio-completion-production-verification/58',
        'batch': 58,
        'issue': 'ISSUE-20261011-02',
        'generated_at': utc_now(),
        'run_id': 'ota-audio-completion-production-20261101-58',
        'ok': False,
        'partial': True,
        'static_ok': static_ok,
        'runtime_ok': False,
        'historical_wait_resume_ok': historical_ok,
        'audio_fade_stop_proven': False,
        'scene_verified': False,
        'mode': 'pure_static_build_check_no_TVP_window_desktop_GUI_audio',
        'checks': checks,
        'counts': {
            'selected_opcodes': 1,
            'selected_records': 6,
            'selected_sources': 6,
            'implemented_opcodes_this_module': 1,
            'implemented_records_this_module': 6,
            'blocked_opcodes': 22,
            'blocked_records': 343,
            'remaining_unmapped_opcodes': 22,
            'frozen_implemented_opcodes': 4,
            'frozen_implemented_records': 19,
        },
        'hashes': {
            'g_native': g_native_sha,
            'g_adapter': g_adapter_sha,
            'candidate_native': sha256_file(os.path.join(
                GAME, 'ota_audio_completion_native.tjs')),
            'candidate_adapter': sha256_file(os.path.join(
                GAME, 'ota_audio_completion_adapter.tjs')),
            'config': cfg['sha256'],
            'contract': sha256_file(ic.CONTRACT_OUT),
            'historical_log': contract['historical']['log']['log_sha256'],
        },
        'historical': contract['historical'],
        'candidate': {
            'path': CANDIDATE,
            'normal_entry': contract['normal_entry'],
            'config': cfg,
            'disk': contract['disk'],
            'modules': contract['modules'],
        },
        'no_new_gui': True,
        'no_new_sound': True,
        'normal_launched': False,
        'limits': [
            'No TVP, desktop, window, scene, GUI input or audio device was '
            'started in this batch.',
            'The historical 06/07 log proves the wait/resume boundary only; '
            'BGM was already stopped at the action (bgm_before empty), so the '
            'audible fade/stop is not re-proven.',
            'The six records are code-integrated and statically checked; no '
            'whole scene, route, AV or ear pass is claimed.',
            '22 opcodes / 343 records remain blocked; op124/op125 are not '
            'implemented.',
            'normal candidate is fresh-built and static-checked only; it was '
            'not launched.',
        ],
        'stages': {
            'parsed': {'ok': True,
                       'detail': '6 op113 records / 6 sources / [0,750,1] '
                                 'from the frozen 08 contract'},
            'implemented': {'ok': True,
                            'detail': 'provider/adapter installed in the '
                                      'batch-58 normal config after 49/55/53'},
            'runtime': {'ok': False,
                        'detail': 'no runtime was launched in this batch'},
            'scene_verified': {'ok': False,
                               'detail': 'no whole scene/route/AV/ear pass'},
        },
    }
    write_json(VERIFY_OUT, payload)
    write_json(D_CHECK_OUT, payload)
    return payload


def main() -> int:
    try:
        payload = verify()
    except Exception as exc:
        print('[verify][FATAL] %s: %s' %
              (type(exc).__name__, str(exc)[:800]), file=sys.stderr)
        return 2
    print(json.dumps({
        'ok': payload['ok'],
        'partial': payload['partial'],
        'static_ok': payload['static_ok'],
        'runtime_ok': payload['runtime_ok'],
        'historical_wait_resume_ok': payload['historical_wait_resume_ok'],
        'audio_fade_stop_proven': payload['audio_fade_stop_proven'],
        'scene_verified': payload['scene_verified'],
        'checks': [{'check': row['check'], 'ok': row['ok']}
                   for row in payload['checks']],
        'hashes': payload['hashes'],
        'disk': payload['candidate']['disk'],
    }, ensure_ascii=False, indent=2))
    return 0 if payload['static_ok'] else 3


if __name__ == '__main__':
    sys.exit(main())
