#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build/run the OTA op119 SE lane provider candidate.

Base: the frozen 49 production candidate (39E scene player + 39F audio module +
real audio_assets_ota junction).  Only the 12-lane ui_audio.tjs from the frozen
49/OTV audio backend, the new provider/adapter, a representative source slice
and the boot/test config are added.  No full game copy, no re-export, no asset
re-decode.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import stat
import struct
import subprocess
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = r'E:\ZCode Workspace\Galgame'
ISSUE = os.path.join(ROOT, '子代理工作区', 'ISSUE-20261011-02')
D_ROOT = (r'D:\E盘暂存\codex借用\ISSUE-20261011-02'
          r'\dispatch-20261101-node6-ota-extended-audio')
H0 = os.path.join(ISSUE, 'dispatch-20261031-node6-ota-bulk')
BASE = (r'D:\E盘暂存\codex借用\临时'
        r'\ota-story-audio-production-20261101-49\candidate')
BASE_GAME = os.path.join(BASE, 'game')
BASE_RUNTIME = os.path.join(BASE, 'runtime')
LANE_UI_AUDIO = (r'E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02'
                 r'\dispatch-20261031-node5-otv-normal-continuity\candidate\game'
                 r'\ui_audio.tjs')
SE_PRODUCT = (r'E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02'
              r'\dispatch-20261031-node5-ota-k11\candidate\game'
              r'\r_scene_se_audio_product.tjs')
OTA_AUDIO_ROOT = (r'E:\ZCode Workspace\Galgame\临时'
                  r'\k09-real-first-scene-assembly-20261031-complete-g0-19'
                  r'\game\audio_assets')
PRIVATE_DESKTOP = (r'E:\ZCode Workspace\Galgame\工程'
                   r'\我们没有翅膀——格雷塔迦露德与柳木原\编程组\工具'
                   r'\r_private_desktop_process.py')
CASES = {
    'op119_14_1b': {
        'source': '14_1b.tob', 'opcode': 119, 'offset': 8258,
        'resource': 'SE\\SE633.OGG', 'override': 'SE\\SE605.OGG',
    },
    'op119_42_3': {
        'source': '42_3.tob', 'opcode': 119, 'offset': 368,
        'resource': 'SE\\SE605.OGG', 'override': 'SE\\SE633.OGG',
    },
    'op119_51_1': {
        'source': '51_1.tob', 'opcode': 119, 'offset': 14248,
        'resource': 'SE\\SE772.OGG', 'override': 'SE\\SE633.OGG',
    },
}
CONTAINER_DIRS = {'audio_assets', 'audio_assets_ota', 'story', 'story_assets',
                  'story_assets_13_4g'}


class BuildError(Exception):
    pass


def _sha256(path: str) -> str:
    import hashlib
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def _write_json(path: str, value: Any) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write('\n')


def _write_text(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)


def _tjs_string(value: str) -> str:
    out = ['"']
    for ch in value:
        code = ord(ch)
        if ch == '\\':
            out.append('\\\\')
        elif ch == '"':
            out.append('\\"')
        elif ch == '\n':
            out.append('\\n')
        elif ch == '\r':
            out.append('\\r')
        elif ch == '\t':
            out.append('\\t')
        elif 32 <= code <= 126:
            out.append(ch)
        else:
            out.append('\\x%04x' % code)
    out.append('"')
    return ''.join(out)


def _is_reparse(path: str) -> bool:
    try:
        attrs = os.lstat(path).st_file_attributes
    except (AttributeError, OSError):
        return False
    return bool(attrs & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400))


def _junction(link: str, target: str) -> None:
    if os.path.exists(link) or os.path.islink(link):
        raise BuildError('junction exists: ' + link)
    command = 'mklink /J "%s" "%s"' % (link, target)
    proc = subprocess.run(command, shell=True, capture_output=True, text=True,
                          encoding='mbcs', errors='replace')
    if proc.returncode != 0 or not os.path.isdir(link):
        raise BuildError('junction failed: %s -> %s rc=%d %s' % (
            link, target, proc.returncode,
            (proc.stdout or proc.stderr or '')[:300]))
    if os.path.normcase(os.path.realpath(link)) != os.path.normcase(
            os.path.realpath(target)):
        raise BuildError('junction target mismatch: ' + link)


def materialize_game(src: str, dst: str) -> Dict[str, Any]:
    os.makedirs(dst)
    copied_files = 0
    copied_bytes = 0
    junctions = []
    for name in sorted(os.listdir(src)):
        sp = os.path.join(src, name)
        dp = os.path.join(dst, name)
        if os.path.isdir(sp):
            if _is_reparse(sp) or name in CONTAINER_DIRS:
                target = os.path.realpath(sp)
                _junction(dp, target)
                junctions.append({'name': name, 'target': target})
                continue
            for root, dirs, files in os.walk(sp):
                dirs[:] = [d for d in dirs
                           if not _is_reparse(os.path.join(root, d))]
                rel = os.path.relpath(root, sp)
                target_dir = dp if rel == '.' else os.path.join(dp, rel)
                os.makedirs(target_dir, exist_ok=True)
                for filename in files:
                    source_file = os.path.join(root, filename)
                    dest_file = os.path.join(target_dir, filename)
                    shutil.copy2(source_file, dest_file)
                    copied_files += 1
                    copied_bytes += os.path.getsize(source_file)
        else:
            shutil.copy2(sp, dp)
            copied_files += 1
            copied_bytes += os.path.getsize(sp)
    return {'copied_files': copied_files, 'copied_bytes': copied_bytes,
            'junctions': junctions}


def load_exporter() -> Any:
    sys.path.insert(0, H0)
    import ota_bulk_adapter as adapter
    return adapter, adapter.load_exporter()


def load_private_desktop() -> Any:
    spec = importlib.util.spec_from_file_location(
        'ota_audio_private_desktop', PRIVATE_DESKTOP)
    if spec is None or spec.loader is None:
        raise BuildError('private desktop import failed')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def slice_bundle(exporter: Any, adapter: Any, source: str,
                 opcode: int) -> Dict[str, Any]:
    path = os.path.join(adapter.SOURCE_ROOT, source)
    data = open(path, 'rb').read()
    bundle = exporter.build_bundle(
        data, source, workspace=ROOT,
        inline_reference=adapter.INLINE_REFERENCE,
        literal_reference=adapter.LITERAL_REFERENCE)
    index = None
    for i, record in enumerate(bundle.get('records') or []):
        if int(record.get('opcode') or 0) == opcode:
            index = i
            break
    if index is None:
        raise BuildError('opcode %d not found in %s' % (opcode, source))
    records = bundle['records'][index:index + 4]
    if not records:
        raise BuildError('empty slice for %s op%d' % (source, opcode))
    bundle['records'] = records
    bundle['record_count'] = len(records)
    entry_offset = int(records[0]['start'])
    return {
        'bundle': bundle,
        'entry_offset': entry_offset,
        'opcode': opcode,
        'source': source,
        'source_sha256': bundle['source']['sha256'],
        'bundle_id': bundle['id'],
        'record_start': entry_offset,
        'record_ordinal': int(records[0].get('ordinal') or 0),
        'record_count': len(records),
        'tjs': exporter.build_bundle_tjs(bundle),
    }


def _png_size(path: str) -> Tuple[int, int]:
    raw = open(path, 'rb').read(33)
    if raw[:8] != b'\x89PNG\r\n\x1a\n':
        raise BuildError('not a PNG: ' + path)
    width, height = struct.unpack('>II', raw[16:24])
    return int(width), int(height)


def audio_assets() -> List[Dict[str, Any]]:
    names = ['se633.ogg', 'se605.ogg', 'se772.ogg']
    out = []
    for name in names:
        path = os.path.join(OTA_AUDIO_ROOT, 'se', name)
        if not os.path.isfile(path):
            raise BuildError('SE asset missing: ' + path)
        out.append({
            'source': 'SE\\' + name.upper(),
            'storage': 'audio_assets_ota/se/' + name,
            'bytes': os.path.getsize(path),
            'sha256': _sha256(path),
        })
    return out


BOOT_PREFIX = '''// generated by build_candidate.py: OTA op119 SE lane representative boot
var OTAExpectedBundleId = %(bundle_id)s;
var OTAExpectedSourceSha = %(source_sha)s;
var OTAExpectedEntryOffset = %(entry_offset)d;
try {
    Scripts.execStorage('r_source_text_record_backend.tjs');
    Scripts.execStorage('ota_param_marshal.tjs');
    Scripts.execStorage('ota_action_native.tjs');
    Scripts.execStorage('ota_native_provider.tjs');
    Scripts.execStorage('ota_context_data.tjs');
    Scripts.execStorage('ota_context_native.tjs');
    Scripts.execStorage('ota_scene_bridge.tjs');
    Scripts.execStorage('ota_resource_native.tjs');
    Scripts.execStorage('ota_object_manager_native.tjs');
    Scripts.execStorage('ota_object_resource_data.tjs');
    Scripts.execStorage('ota_object_action_adapter.tjs');
    Scripts.execStorage('ota_object_effect_native.tjs');
    Scripts.execStorage('ota_object_effect_action_adapter.tjs');
    Scripts.execStorage('ota_renderer_transition_native.tjs');
    Scripts.execStorage('ota_renderer_transition_action_adapter.tjs');
    Scripts.execStorage('ota_first_scene_actions_native.tjs');
    OTASceneInstall();
    Scripts.execStorage('r_scene_se_audio_product.tjs');
    Scripts.execStorage('ota_scene_audio_native.tjs');
    OTAAudioInstall();
    Scripts.execStorage('ota_cold_declaration_bank_data.tjs');
    Scripts.execStorage('ota_extended_audio_native.tjs');
    Scripts.execStorage('ota_extended_audio_adapter.tjs');
    Debug.message('[OTA][BOOT] audio provider loaded case=%(case)s mute=%(mute)d');
} catch(e0) {
    Debug.message('[OTA][BOOT][ERR] audio adapter: ' + ((typeof e0.message == 'String') ? e0.message : ('' + e0)));
}
try {
    K09BuildBundleTarget = 'ota_ext_audio_case_bundle.tjs';
    K09BuildBundleId = %(bundle_id)s;
    K09BuildInitTarget = 'ota_initial_state.tjs';
    K09BuildServiceTarget = 'ota_services.tjs';
    K09BuildMode = 'diagnostic';
    K09BuildSourceProfile = 'ota-extended-audio';
    K09BuildDiagnosticLabel = %(label)s;
    K09BuildExpectedSourceSha = %(source_sha)s;
    K09BuildTaskId = %(task)s;
    K09BuildStepBudget = 4;
    K09BuildSkipPolicy = 'complete_current';
    K09BuildSyntheticOnly = 0;
    K09BuildAutostart = 1;
    Debug.message('[OTA][BOOT] start audio case=%(case)s bundle=' + K09BuildBundleId + ' entry_offset=%(entry_offset)d mute=%(mute)d');
    var st = K09ProductStart();
    Debug.message('[OTA][BOOT] K09ProductStart returned ' + ((typeof st == 'Object') ? ('terminal=' + st.terminal) : ('type=' + typeof st)));
} catch(e1) {
    Debug.message('[OTA][BOOT][ERR] start: ' + ((typeof e1.message == 'String') ? e1.message : ('' + e1)));
}
%(test_block)s
'''


TEST_BLOCK = '''try {
    OTAExtAudioTestStart(%(override)s);
    Debug.message('[OTA][AUDIO][TEST] test plan armed');
} catch(eT) {
    Debug.message('[OTA][AUDIO][TEST][ERR] ' + ((typeof eT.message == 'String') ? eT.message : ('' + eT)));
}
'''


def write_boot(path: str, case: str, info: Dict[str, Any],
               mute: int, test: bool, override: str) -> None:
    test_block = ''
    if test:
        test_block = TEST_BLOCK % {'override': _tjs_string(override)}
    _write_text(path, BOOT_PREFIX % {
        'bundle_id': _tjs_string(info['bundle_id']),
        'source_sha': _tjs_string(info['source_sha256']),
        'entry_offset': info['entry_offset'],
        'case': case,
        'mute': mute,
        'label': _tjs_string('ota-audio-' + case + ('-mute' if mute else '')),
        'task': _tjs_string('ota-audio-' + case + ('-mute' if mute else '')),
        'test_block': test_block,
    })


def build(case: str, candidate_dir: str, mute: bool, test: bool) -> Dict[str, Any]:
    if case not in CASES:
        raise BuildError('unknown case: ' + case)
    if os.path.exists(candidate_dir):
        raise BuildError('candidate exists (history not overwritten): ' +
                         candidate_dir)
    if not os.path.isdir(BASE_GAME):
        raise BuildError('49 base candidate missing: ' + BASE_GAME)
    if not os.path.isfile(LANE_UI_AUDIO):
        raise BuildError('lane ui_audio missing: ' + LANE_UI_AUDIO)
    os.makedirs(candidate_dir)
    game = os.path.join(candidate_dir, 'game')
    runtime = os.path.join(candidate_dir, 'runtime')
    materialized = materialize_game(BASE_GAME, game)
    shutil.copytree(BASE_RUNTIME, runtime)
    shutil.copyfile(LANE_UI_AUDIO, os.path.join(game, 'ui_audio.tjs'))
    shutil.copyfile(SE_PRODUCT, os.path.join(game, 'r_scene_se_audio_product.tjs'))

    adapter, exporter = load_exporter()
    info = slice_bundle(exporter, adapter, CASES[case]['source'],
                        CASES[case]['opcode'])
    _write_text(os.path.join(game, 'ota_ext_audio_case_bundle.tjs'), info['tjs'])
    shutil.copyfile(os.path.join(HERE, 'ota_extended_audio_native.tjs'),
                    os.path.join(game, 'ota_extended_audio_native.tjs'))
    shutil.copyfile(os.path.join(HERE, 'ota_extended_audio_adapter.tjs'),
                    os.path.join(game, 'ota_extended_audio_adapter.tjs'))
    if mute:
        open(os.path.join(game, 'audiomute.txt'), 'wb').close()
    write_boot(os.path.join(game, 'ota_config.tjs'), case, info,
               1 if mute else 0, test, CASES[case]['override'])
    with open(os.path.join(candidate_dir, 'start.cmd'), 'wb') as handle:
        handle.write((
            '@echo off\r\ncd /d "%~dp0runtime"\r\n'
            'if not exist "%~dp0savedata" mkdir "%~dp0savedata"\r\n'
            '"%~dp0runtime\\tvpwin32.exe" "%~dp0game" '
            '-datapath="%~dp0savedata\\" -logdir="%~dp0savedata\\" '
            '-userconf=no\r\n').encode('ascii'))
    meta = {
        'schema': 'ota-extended-audio-candidate/1',
        'case': case,
        'candidate_dir': candidate_dir,
        'game': game,
        'runtime': runtime,
        'mute': 1 if mute else 0,
        'test_plan': 1 if test else 0,
        'materialized': materialized,
        'bundle': {
            'source': info['source'],
            'source_sha256': info['source_sha256'],
            'bundle_id': info['bundle_id'],
            'entry_offset': info['entry_offset'],
            'record_ordinal': info['record_ordinal'],
            'record_count': info['record_count'],
            'storage': 'ota_ext_audio_case_bundle.tjs',
        },
        'audio_assets': audio_assets(),
        'base_candidate': BASE,
        'lane_ui_audio': {
            'path': LANE_UI_AUDIO,
            'bytes': os.path.getsize(LANE_UI_AUDIO),
            'sha256': _sha256(LANE_UI_AUDIO),
        },
        'runtime_exe_sha256': _sha256(os.path.join(runtime, 'tvpwin32.exe')),
        'provider_sha256': _sha256(os.path.join(
            game, 'ota_extended_audio_native.tjs')),
        'adapter_sha256': _sha256(os.path.join(
            game, 'ota_extended_audio_adapter.tjs')),
        'config_sha256': _sha256(os.path.join(game, 'ota_config.tjs')),
    }
    _write_json(os.path.join(candidate_dir, 'build.json'), meta)
    return meta


def parse_log(path: str) -> Dict[str, Any]:
    raw = open(path, 'rb').read() if os.path.isfile(path) else b''
    text = raw.decode('utf-16-le', errors='replace') if raw else ''
    lines = [line.strip() for line in text.splitlines()]
    audio = [line for line in lines if '[OTA][AUDIO]' in line]
    return {
        'log_path': path,
        'log_exists': os.path.isfile(path),
        'log_bytes': len(raw),
        'log_sha256': _sha256(path) if os.path.isfile(path) else None,
        'audio': audio,
        'action': [line for line in audio if '[AUDIO][119]' in line],
        'observe': [line for line in audio if '[AUDIO][OBSERVE]' in line],
        'stop': [line for line in audio if '[AUDIO][STOP]' in line],
        'override': [line for line in audio if '[AUDIO][OVERRIDE]' in line],
        'fail': [line for line in lines
                 if '[OTA][AUDIO][TEST][ERR]' in line or
                 'OTA_EXT_AUDIO_' in line and 'FAILED' in line],
        'block': [line for line in lines
                  if '[K09][BLOCK]' in line or '[OTA][BOOT][ERR]' in line],
    }


def run(candidate_dir: str, timeout: int) -> Dict[str, Any]:
    meta = json.load(open(os.path.join(candidate_dir, 'build.json'),
                          encoding='utf-8'))
    savedata = os.path.join(candidate_dir, 'savedata')
    os.makedirs(savedata, exist_ok=True)
    log_path = os.path.join(savedata, 'krkr.console.log')
    if os.path.exists(log_path):
        os.remove(log_path)
    runner = load_private_desktop()
    env = os.environ.copy()
    env['TMP'] = savedata
    env['TEMP'] = savedata
    env['TMPDIR'] = savedata
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    command = [
        os.path.join(meta['runtime'], 'tvpwin32.exe'), meta['game'],
        '-datapath=' + savedata + os.sep,
        '-logdir=' + savedata + os.sep,
        '-userconf=no',
    ]
    launch = runner.run_private(command, cwd=ROOT, env=env, timeout=timeout)
    parsed = parse_log(log_path)
    result = {
        'schema': 'ota-extended-audio-run/1',
        'case': meta['case'],
        'candidate_dir': candidate_dir,
        'mute': meta['mute'],
        'test_plan': meta['test_plan'],
        'launch': launch,
        'log': parsed,
    }
    _write_json(os.path.join(candidate_dir, 'run.json'), result)
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', choices=sorted(CASES), required=True)
    parser.add_argument('--candidate-dir', default=None)
    parser.add_argument('--mute', action='store_true')
    parser.add_argument('--test', action='store_true')
    parser.add_argument('--build-only', action='store_true')
    parser.add_argument('--run-only', action='store_true')
    parser.add_argument('--timeout', type=int, default=20)
    args = parser.parse_args(argv)
    candidate_dir = args.candidate_dir or os.path.join(
        D_ROOT, 'candidate', args.case + ('_test' if args.test else ''))
    try:
        if not args.run_only:
            meta = build(args.case, candidate_dir, args.mute, args.test)
            print('[ota-audio] built %s bundle=%s entry=%d mute=%d test=%d' % (
                candidate_dir, meta['bundle']['bundle_id'],
                meta['bundle']['entry_offset'], meta['mute'],
                meta['test_plan']))
            if args.build_only:
                return 0
        result = run(candidate_dir, args.timeout)
        print(json.dumps({
            'case': result['case'],
            'mute': result['mute'],
            'test_plan': result['test_plan'],
            'launch': result['launch'],
            'action': result['log']['action'][:3],
            'observe': result['log']['observe'][:6],
            'stop': result['log']['stop'][:4],
            'override': result['log']['override'][:2],
            'fail': result['log']['fail'][:3],
            'block': result['log']['block'][:3],
        }, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print('[ota-audio][FATAL] %s: %s' % (type(exc).__name__,
                                            str(exc)[:800]),
              file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
