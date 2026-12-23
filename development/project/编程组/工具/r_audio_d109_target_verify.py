#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''r_audio_d109_target_verify.py

Desktop-profile dual-architecture verifier for the finite D109 audio wrapper
adapter candidate. --desktop-mode private (default) reuses the existing
r_native_index_query_target_verify.py run_engine_private launcher; hidden mode
reuses r_lpk_reader_verify.py run_engine (performance_runtime.execute). It also
reuses media-reuse/run_audio_reuse_probe.py helpers. It copies ui_audio.tjs
unchanged and stages only the thin adapter + fixture.
'''

import argparse
import importlib.util
import json
import os
import shutil
import sys
import time
import traceback
import uuid
from pathlib import Path

sys.dont_write_bytecode = True

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_INPUT = 2

PROJECT = '我们没有翅膀——格雷塔迦露德与柳木原'
PROGRAM_GROUP = ('工程', PROJECT, '编程组')
BASE_TOOL_REL = PROGRAM_GROUP + ('工具', 'r_lpk_reader_verify.py')
UI_AUDIO_REL = PROGRAM_GROUP + ('krkr', 'game', 'ui_audio.tjs')
AUDIO_HELPER_REL = PROGRAM_GROUP + ('工具', 'media-reuse', 'run_audio_reuse_probe.py')
KRRKZ_REL = ('工具', 'krkrz', 'krkrz_20171225')
ENGINE_FMT = 'tvpwin%d.exe'
NATIVE_HELPER_NAME = 'r_native_index_query_target_verify.py'
ADAPTER_NAME = 'r_audio_d109_adapter.tjs'
FIXTURE_NAME = 'r_audio_d109_target_fixture.tjs'
CANONICAL_MODULES_REL = PROGRAM_GROUP + ('原作忠实层', 'R')
CANONICAL_FIXTURE_REL = PROGRAM_GROUP + ('演出链路', 'R_资源演出接续_20261024', 'fixtures', FIXTURE_NAME)
VOICE_A_NAME = 'd109_voice_a.ogg'
VOICE_B_NAME = 'd109_voice_b.ogg'
BGM_NAME = 'd109_bgm.ogg'
PLAYBACK_NAMES = (VOICE_A_NAME, VOICE_B_NAME, BGM_NAME)

CASE_IDS = [
    'd109_init_audio',
    'd109_volume_zero',
    'd109_voice_normal',
    'd109_voice_log_exact',
    'd109_voice_position_progress',
    'd109_badchannel_negative',
    'd109_badchannel_high',
    'd109_nameptr0_reject',
    'd109_reject_no_host',
    'd109_reject_unchanged',
    'd109_load1_status2',
    'd109_load1_no_start',
    'd109_bgm_parallel',
    'd109_bgm_not_replaced',
    'd109_bgm_position_integer',
    'd109_voice_rename_count',
    'd109_voice_rename_last',
    'd109_stop_voice_keeps_bgm',
    'd109_spy_type2_override',
    'd109_spy_type4_formula',
    'd109_spy_clamp',
]
EXPECTED_CASES = len(CASE_IDS)


class InputError(Exception):
    pass


class BoundaryError(InputError):
    pass


def log(message):
    print('[d109-audio] ' + message, file=sys.stderr, flush=True)


def sha256_file(path):
    import hashlib
    digest = hashlib.sha256()
    with open(str(path), 'rb') as handle:
        while True:
            block = handle.read(1 << 20)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def rel_posix(path, root):
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except Exception:
        return str(path)


def write_text(path, text):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(str(target), 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)


def find_workspace():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / 'AGENTS.md').is_file() and (parent / 'Galgame.md').is_file():
            return parent
    raise BoundaryError('workspace root not found above ' + str(here))


def resolve_modules_dir(root, base, raw):
    if raw:
        path = Path(raw)
        if not path.is_absolute():
            path = Path.cwd() / path
        path = path.resolve()
        if not path.is_dir():
            raise InputError('missing --modules-dir: ' + str(path))
        if not base.is_inside(path, root):
            raise BoundaryError('--modules-dir outside workspace: ' + str(path))
        adapter = path / ADAPTER_NAME
        if not adapter.is_file():
            raise InputError('missing adapter in --modules-dir: ' + str(adapter))
        if not base.is_inside(adapter.resolve(), root):
            raise BoundaryError('adapter outside workspace: ' + str(adapter))
        return path
    canonical = root.joinpath(*CANONICAL_MODULES_REL)
    if canonical.is_dir() and (canonical / ADAPTER_NAME).is_file():
        return canonical.resolve()
    return Path(__file__).resolve().parent


def resolve_fixture(root, base, raw):
    if raw:
        path = Path(raw)
        if not path.is_absolute():
            path = Path.cwd() / path
        path = path.resolve()
        if not path.is_file():
            raise InputError('missing --fixture: ' + str(path))
        if not base.is_inside(path, root):
            raise BoundaryError('--fixture outside workspace: ' + str(path))
        return path
    canonical = root.joinpath(*CANONICAL_FIXTURE_REL)
    if canonical.is_file():
        return canonical.resolve()
    sibling = Path(__file__).resolve().with_name(FIXTURE_NAME)
    if not sibling.is_file():
        raise InputError('missing fixture: ' + str(sibling))
    if not base.is_inside(sibling.resolve(), root):
        raise BoundaryError('fixture outside workspace: ' + str(sibling))
    return sibling.resolve()


def load_module(name, path):
    target = Path(path)
    if not target.is_file():
        raise InputError('missing module: ' + str(target))
    spec = importlib.util.spec_from_file_location(name, str(target))
    if spec is None or spec.loader is None:
        raise InputError('cannot load module: ' + str(target))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_base(root):
    return load_module('_d109_base_harness', root.joinpath(*BASE_TOOL_REL))


def strip_timestamp(line):
    if (len(line) >= 9 and line[0:2].isdigit() and line[2] == ':'
            and line[3:5].isdigit() and line[5] == ':' and line[6:8].isdigit()
            and line[8] == ' '):
        return line[9:]
    return line


def parse_case_rows(text, nonce):
    prefix = 'C0_CASE ' + nonce + ' '
    rows = []
    for raw in text.replace(chr(0), '').splitlines():
        line = strip_timestamp(raw.strip())
        if not line.startswith(prefix):
            continue
        parts = line.split()
        if len(parts) >= 4:
            rows.append({
                'id': parts[2],
                'state': parts[3],
                'detail': ' '.join(parts[4:]),
            })
    return rows


def parse_verdict(text, nonce):
    prefix = 'C0_VERDICT ' + nonce + ' '
    for raw in text.replace(chr(0), '').splitlines():
        line = strip_timestamp(raw.strip())
        if not line.startswith(prefix):
            continue
        parts = line.split()
        if len(parts) >= 3:
            return {
                'state': parts[2],
                'counts': parts[3] if len(parts) >= 4 else '',
                'detail': ' '.join(parts[4:]),
            }
    return None


def startup_text(nonce):
    return '''Debug.startLogToFile();
try {
  global.C0Nonce = '%s';
  Scripts.execStorage('ui_audio.tjs');
  Scripts.execStorage('%s');
  Scripts.execStorage('%s');
  RAudioD109FixtureMain();
} catch(e) {
  Debug.message('C0_FAIL ' + global.C0Nonce + ' ' + ((typeof e == 'Object') ? e.message : ('' + e)));
  System.exit();
}
''' % (nonce, ADAPTER_NAME, FIXTURE_NAME)


def run_arch(base, native, audio, root, run_dir, arch, engine, ui_audio, adapter,
             fixture, playback_files, plugins, desktop_mode):
    arch_dir = Path(run_dir) / 'jobs' / ('engine' + str(arch))
    game = arch_dir / 'game'
    savedata = arch_dir / 'savedata'
    evidence = arch_dir / 'evidence'
    game.mkdir(parents=True, exist_ok=True)
    savedata.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)

    shutil.copyfile(str(ui_audio), str(game / 'ui_audio.tjs'))
    shutil.copyfile(str(adapter), str(game / ADAPTER_NAME))
    shutil.copyfile(str(fixture), str(game / FIXTURE_NAME))
    playback_rows = []
    copy_ok = True
    for name in PLAYBACK_NAMES:
        source = Path(playback_files[name])
        staged = game / name
        shutil.copyfile(str(source), str(staged))
        source_sha = sha256_file(source)
        staged_sha = sha256_file(staged)
        if source_sha != staged_sha:
            copy_ok = False
        playback_rows.append({
            'playback_name': name,
            'source': rel_posix(source, root),
            'source_bytes': source.stat().st_size,
            'source_sha256': source_sha,
            'staged_sha256': staged_sha,
            'copy_only': True,
        })

    plugin_rows = []
    for source in plugins:
        shutil.copyfile(str(source), str(game / source.name))
        shutil.copyfile(str(source), str(arch_dir / source.name))
        plugin_rows.append({
            'name': source.name,
            'source': rel_posix(source, root),
            'sha256': sha256_file(source),
            'machine': audio.pe_machine(source),
        })

    nonce = uuid.uuid4().hex
    write_text(game / 'startup.tjs', startup_text(nonce))
    if desktop_mode == 'hidden':
        outcome = base.run_engine(engine, game, savedata, nonce, arch_dir,
                                  EXPECTED_CASES)
        process_source = 'r_lpk_reader_verify.run_engine'
    else:
        if native is None or getattr(native, 'run_engine_private', None) is None:
            raise InputError('native run_engine_private unavailable')
        outcome = native.run_engine_private(engine, game, savedata, nonce, arch_dir,
                                            EXPECTED_CASES)
        process_source = 'r_native_index_query_target_verify.run_engine_private'

    console_path = evidence / 'console.utf8.txt'
    if console_path.is_file():
        text = console_path.read_text(encoding='utf-8', errors='replace')
    else:
        text = ''
    case_rows = parse_case_rows(text, nonce)
    verdict = parse_verdict(text, nonce)

    receipt = outcome.get('process') if isinstance(outcome.get('process'), dict) else {}
    returncode = receipt.get('returncode')
    cleanup_ok = receipt.get('cleanup_ok') is True
    desktop_closed = receipt.get('desktop_closed') is True
    desktop_name = receipt.get('desktop_name')
    timed_out = bool(receipt.get('timed_out'))
    launch_error = receipt.get('launch_error')
    process_error = outcome.get('process_error')
    judged = outcome.get('judged') if isinstance(outcome.get('judged'), dict) else {}
    judged_cases = judged.get('cases')
    try:
        judged_cases = int(judged_cases)
    except Exception:
        judged_cases = -1
    judged_ok = bool(judged.get('ok')) and judged_cases == EXPECTED_CASES
    if judged.get('failed') not in (None, 0):
        judged_ok = False
    if desktop_mode == 'private':
        ids_ok = bool(outcome.get('case_ids') == CASE_IDS
                      and outcome.get('id_ok') is True)
    else:
        ids_ok = bool(outcome.get('case_ids') is None
                      and judged_cases == EXPECTED_CASES)
    case_order_ok = bool([row['id'] for row in case_rows] == CASE_IDS)
    case_state_ok = bool(len(case_rows) == EXPECTED_CASES
                         and all(row['state'] == 'PASS' for row in case_rows))
    verdict_ok = bool(verdict is not None
                      and verdict.get('state') == 'PASS'
                      and verdict.get('counts') == ('%d/%d' % (EXPECTED_CASES, EXPECTED_CASES)))
    process_common_ok = bool(returncode == 0
                             and cleanup_ok
                             and not timed_out
                             and not launch_error
                             and process_error is None)
    if desktop_mode == 'private':
        process_ok = bool(process_common_ok
                          and desktop_closed
                          and isinstance(desktop_name, str)
                          and bool(desktop_name.strip()))
    else:
        process_ok = process_common_ok
    fresh = outcome.get('fresh') is True
    ok = bool(outcome.get('ok') and judged_ok and ids_ok and case_order_ok
              and case_state_ok and verdict_ok and process_ok and fresh and copy_ok)
    return {
        'ok': ok,
        'arch': arch,
        'desktop_mode': desktop_mode,
        'process_source': process_source,
        'playback': playback_rows,
        'playback_copy_ok': copy_ok,
        'engine': rel_posix(engine, root),
        'engine_sha256': sha256_file(engine),
        'engine_machine': audio.pe_machine(engine),
        'plugins': plugin_rows,
        'nonce': nonce,
        'fresh': fresh,
        'judged': judged,
        'case_ids': outcome.get('case_ids'),
        'id_ok': outcome.get('id_ok'),
        'case_order_ok': case_order_ok,
        'case_state_ok': case_state_ok,
        'case_rows': case_rows,
        'verdict': verdict,
        'verdict_ok': verdict_ok,
        'process_error': process_error,
        'process': receipt,
        'desktop': ({
            'name': desktop_name if isinstance(desktop_name, str) and desktop_name.strip() else None,
            'closed': desktop_closed,
            'source': 'process_receipt',
        } if desktop_mode == 'private' else {
            'mode': 'hidden',
            'source': process_source,
        }),
        'console_sha256': outcome.get('console_sha256'),
        'volume_zero_case': next((row['state'] for row in case_rows
                                  if row['id'] == 'd109_volume_zero'), None),
    }


def check_local_ogg(raw, root, base, label):
    '''Validate an optional local OGG input; it is only copied, never re-encoded.'''
    path = Path(raw)
    if not path.is_absolute():
        raise InputError('%s OGG must be an absolute path: %s' % (label, raw))
    if not path.is_file():
        raise InputError('missing %s OGG: %s' % (label, raw))
    if not base.is_inside(path.resolve(), root):
        raise BoundaryError('%s OGG outside workspace: %s' % (label, raw))
    try:
        with open(str(path), 'rb') as handle:
            magic = handle.read(4)
    except OSError as exc:
        raise InputError('%s OGG unreadable: %s: %s' % (label, raw, exc))
    if magic != b'OggS':
        raise InputError('%s is not an Ogg stream (magic=%r): %s' % (label, magic, raw))
    return path


def finish(run_dir, summary, code):
    summary['finished_unix'] = int(time.time())
    receipt = None
    if run_dir is not None:
        receipt = Path(run_dir) / 'receipt.json'
        write_text(receipt, json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps({
        'passed': bool(summary.get('passed')),
        'failures': summary.get('failures', []),
        'receipt': str(receipt) if receipt is not None else None,
    }, ensure_ascii=False))
    return code


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog='r_audio_d109_target_verify.py',
        description='Finite D109 audio adapter + unchanged ui_audio private-desktop verifier')
    parser.add_argument('--out', required=True,
                        help='fresh absolute directory below 临时/ or 子代理工作区/')
    parser.add_argument('--arch', choices=('both', '32', '64'), default='both',
                        help='architecture(s) to run; default both')
    parser.add_argument('--desktop-mode', choices=('private', 'hidden'),
                        default='private',
                        help='explicit desktop profile; default private; hidden uses '
                             'r_lpk_reader_verify.run_engine; never auto-fallback')
    parser.add_argument('--ffmpeg', default=None,
                        help='ffmpeg executable; defaults to shutil.which(ffmpeg)')
    parser.add_argument('--engine32', default=None, help='32-bit krkrZ engine')
    parser.add_argument('--engine64', default=None, help='64-bit krkrZ engine')
    parser.add_argument('--modules-dir', default=None,
                        help='optional directory containing %s inside the workspace; defaults to canonical 工程/.../编程组/原作忠实层/R, then candidate sibling' % ADAPTER_NAME)
    parser.add_argument('--fixture', default=None,
                        help='optional %s path inside the workspace; defaults to canonical fixtures path, then candidate sibling' % FIXTURE_NAME)
    parser.add_argument('--voice-a', default=None,
                        help='optional local OGG staged as %s (copied byte-for-byte, '
                             'never re-encoded; default synthetic probe OGG)' % VOICE_A_NAME)
    parser.add_argument('--voice-b', default=None,
                        help='optional local OGG staged as %s (copied byte-for-byte, '
                             'never re-encoded; default synthetic probe OGG)' % VOICE_B_NAME)
    parser.add_argument('--bgm', default=None,
                        help='optional local OGG staged as %s (copied byte-for-byte, '
                             'never re-encoded; default synthetic probe OGG)' % BGM_NAME)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    summary = {
        'schema': 'r_audio_d109_target_verify/1',
        'scope': ('finite D109 audio wrapper adapter + unchanged ui_audio.tjs on '
                  'desktop_mode=' + args.desktop_mode + ' krkrZ'),
        'passed': False,
        'failures': [],
        'case_ids': list(CASE_IDS),
        'expected_cases': EXPECTED_CASES,
        'requested_arch': args.arch,
        'desktop_mode': args.desktop_mode,
        'notes': [
            'adapter is a finite candidate, not production and not a full-fidelity claim',
            'ui_audio.tjs is copied unchanged; it remains the only player implementation',
            'volume is forced to 0 through UISettingGet vol_voice/vol_bgm=0 and mute off',
            'synthetic OGG by default; --voice-a/--voice-b/--bgm may copy one local OGG byte-for-byte (no re-encode) for state-only evidence',
            'root cause fixed in fixture: TJS2 Array exposes .count, .length is void, so the old host pending guard was always false and uiAudioPlayVoice received an empty name',
            'fixture-only role map is 8=voice (target host) and 1=bgm (synthetic test channel); original bgm role remains unproven',
            'D67 static binding evidence maps all 28 4264A0 calls to channel8 and frame[1] resource pointer; codec/timing remains unproven',
            'host.load returning >0 is treated only as numeric status 2; it is not a real decoder callback',
            'type2/type4/clamp formula cases use a spy host and are not real media counts',
            'host.stop records then calls the matching ui_audio stop; duplicate stop is allowed',
            'one real Timer at about 40 ms drives fixture phases; 10 s cold and 10 s active budgets',
            'desktop_mode is explicit and never auto-falls back: private uses r_private_desktop_process via native run_engine_private; hidden uses r_lpk_reader_verify.run_engine + performance_runtime.execute',
        ],
        'role_mapping': {
            'synthetic': {'8': 'voice', '1': 'bgm_synthetic'},
            'original': 'channel8 voice binding evidenced; bgm role unknown',
            'note': 'target host maps channel8 to voice; channel1 is synthetic fixture BGM only',
        },
        'volume': {
            'forced': 0,
            'settings': {
                'vol_voice': 0,
                'vol_bgm': 0,
                'mute_vol_voice': 'off',
                'mute_vol_bgm': 'off',
            },
        },
        'desktop_environment': {
            'mode': args.desktop_mode,
            'explicit': True,
            'fallback': False,
            'private_desktop_required': args.desktop_mode == 'private',
            'source': ('r_private_desktop_process via native run_engine_private'
                       if args.desktop_mode == 'private'
                       else 'r_lpk_reader_verify.run_engine via performance_runtime.execute'),
        },
        'boundaries': [
            'original 4264A0/464860 binary behavior not fully proven',
            'D67 static binding supports channel8 + frame[1] VOICE resource pointer; original codec/timing not proven',
            'original load/codec/LPK resolution not proven',
            'original wait scheduling not proven',
            'adapter does not create a player, timer, sleep, clock or IR',
            'no audible output; volume 0; desktop_mode=' + args.desktop_mode,
        ],
        'arches': {},
    }
    run_dir = None
    try:
        if os.name != 'nt':
            raise InputError('Windows required')
        out = Path(args.out)
        if not out.is_absolute():
            raise InputError('--out must be absolute')
        root = find_workspace()
        base = load_base(root)
        try:
            guard_root, guard = base.resolve_workspace()
        except base.InputError as exc:
            raise BoundaryError(str(exc))
        if Path(guard_root).resolve() != root:
            raise BoundaryError('workspace guard mismatch')
        base.bootstrap_paths(root)
        try:
            run_dir = base.prepare_run_dir(root, guard, args.out)
        except base.InputError as exc:
            raise BoundaryError(str(exc))
        summary['run_dir'] = rel_posix(run_dir, root)
        summary['tool_sha256'] = sha256_file(Path(__file__).resolve())

        native_path = Path(__file__).resolve().with_name(NATIVE_HELPER_NAME)
        native = None
        if args.desktop_mode == 'private':
            native = load_module('_d109_native_target_verify', native_path)
            if getattr(native, 'run_private', None) is None:
                raise InputError('native run_private unavailable: %s'
                                 % getattr(native, '_RUN_PRIVATE_IMPORT_ERROR', 'unknown'))
            native.BASE = base
            native.CASE_IDS[:] = list(CASE_IDS)
            native.EXPECTED_CASES = EXPECTED_CASES

        audio_path = root.joinpath(*AUDIO_HELPER_REL)
        audio = load_module('_d109_audio_reuse_probe', audio_path)

        ui_audio = root.joinpath(*UI_AUDIO_REL)
        modules_dir = resolve_modules_dir(root, base, args.modules_dir)
        adapter = modules_dir / ADAPTER_NAME
        fixture = resolve_fixture(root, base, args.fixture)
        for label, path in (('ui_audio', ui_audio), ('adapter', adapter),
                            ('fixture', fixture)):
            if not path.is_file():
                raise InputError('missing %s: %s' % (label, path))
            if not base.is_inside(path.resolve(), root):
                raise BoundaryError('%s outside workspace: %s' % (label, path))

        archs = [32, 64] if args.arch == 'both' else [int(args.arch)]
        engines = {}
        for arch in archs:
            raw = args.engine32 if arch == 32 else args.engine64
            path = (Path(raw) if raw else
                    root.joinpath(*KRRKZ_REL) / (ENGINE_FMT % arch))
            if not path.is_file():
                raise InputError('missing engine: ' + rel_posix(path, root))
            engines[arch] = path

        modules = {
            'ui_audio': {
                'path': rel_posix(ui_audio, root),
                'sha256': sha256_file(ui_audio),
                'unchanged_copy': True,
            },
            'adapter': {
                'path': rel_posix(adapter, root),
                'sha256': sha256_file(adapter),
                'status': 'finite candidate, not production or full fidelity',
            },
            'fixture': {
                'path': rel_posix(fixture, root),
                'sha256': sha256_file(fixture),
            },
            'audio_reuse_helper': {
                'path': rel_posix(audio_path, root),
                'sha256': sha256_file(audio_path),
            },
        }
        if args.desktop_mode == 'private':
            modules['native_helper'] = {
                'path': rel_posix(native_path, root),
                'sha256': sha256_file(native_path),
            }
        summary['modules'] = modules
        summary['engines'] = dict((str(arch), rel_posix(engines[arch], root))
                                  for arch in archs)

        dlls = audio.collect_plugin_dlls(root)
        summary['plugin_candidates'] = dict(
            (name, [rel_posix(p, root) for p in dlls.get(name, [])])
            for name in audio.DLL_NAMES)

        try:
            ffmpeg = audio.resolve_ffmpeg(args.ffmpeg)
        except Exception as exc:
            raise InputError('ffmpeg: %s' % exc)
        summary['ffmpeg'] = ffmpeg

        assets = Path(run_dir) / 'assets'
        assets.mkdir(parents=True, exist_ok=True)
        wav_path = assets / 'd109_probe.wav'
        ogg_path = assets / 'd109_probe.ogg'
        audio.write_probe_wav(wav_path)
        audio.encode_probe_ogg(ffmpeg, wav_path, ogg_path)
        summary['assets'] = {
            'wav': {
                'path': rel_posix(wav_path, root),
                'sha256': sha256_file(wav_path),
                'bytes': wav_path.stat().st_size,
            },
            'ogg': {
                'path': rel_posix(ogg_path, root),
                'sha256': sha256_file(ogg_path),
                'bytes': ogg_path.stat().st_size,
            },
            'playback_names': list(PLAYBACK_NAMES),
            'note': 'default synthetic OGG copied to the three playback names; optional '
                    'local OGG inputs are copied byte-for-byte without re-encoding',
        }

        playback_files = dict((name, ogg_path) for name in PLAYBACK_NAMES)
        overrides = (
            (VOICE_A_NAME, args.voice_a),
            (VOICE_B_NAME, args.voice_b),
            (BGM_NAME, args.bgm),
        )
        for name, raw in overrides:
            if raw:
                playback_files[name] = check_local_ogg(raw, root, base, name)
        summary['assets']['playback_sources'] = dict(
            (name, {
                'source': rel_posix(playback_files[name], root),
                'sha256': sha256_file(playback_files[name]),
                'bytes': playback_files[name].stat().st_size,
                'copy_only': True,
                'local_input': playback_files[name] != ogg_path,
            }) for name in PLAYBACK_NAMES)
        summary['assets']['local_inputs'] = [
            name for name in PLAYBACK_NAMES if playback_files[name] != ogg_path]
        summary['assets']['claim'] = (
            'state/metadata evidence only; one local sample playing through the '
            'unchanged ui_audio host is not proof of original timing, original '
            'LPK resolution or an equivalent codec path')

        for arch in archs:
            engine = engines[arch]
            want = 0x14C if arch == 32 else 0x8664
            try:
                if audio.pe_machine(engine) != want:
                    raise InputError('engine machine does not match arch ' + str(arch))
                plugins = audio.select_plugin_pair(dlls, arch)
                outcome = run_arch(base, native, audio, root, run_dir, arch, engine,
                                   ui_audio, adapter, fixture, playback_files, plugins,
                                   args.desktop_mode)
            except Exception as exc:
                outcome = {
                    'ok': False,
                    'arch': arch,
                    'error': type(exc).__name__ + ': ' + str(exc),
                    'traceback': traceback.format_exc()[-3000:],
                }
            summary['arches'][str(arch)] = outcome

        failures = []
        for arch in archs:
            key = str(arch)
            outcome = summary['arches'].get(key) or {}
            if not outcome.get('ok'):
                failures.append({
                    'arch': key,
                    'error': outcome.get('error') or 'arch run failed',
                    'judged': outcome.get('judged'),
                    'case_ids': outcome.get('case_ids'),
                    'verdict': outcome.get('verdict'),
                    'process': outcome.get('process'),
                    'process_error': outcome.get('process_error'),
                })
        summary['failures'] = failures
        summary['passed'] = bool(not failures and len(summary['arches']) == len(archs))

        write_text(Path(run_dir) / 'receipt.json',
                   json.dumps(summary, ensure_ascii=False, indent=2))
        if summary['passed']:
            log('PASS: D109 adapter + ui_audio desktop_mode=' + args.desktop_mode
                + ' verification arch=' + args.arch)
            return EXIT_OK
        log('FAIL: see receipt.json')
        return EXIT_FAIL
    except BoundaryError as exc:
        summary['failures'].append({'kind': 'boundary', 'detail': str(exc)})
        return finish(run_dir, summary, EXIT_INPUT)
    except InputError as exc:
        summary['failures'].append({'kind': 'input', 'detail': str(exc)})
        return finish(run_dir, summary, EXIT_INPUT)
    except Exception as exc:
        summary['failures'].append({
            'kind': 'internal',
            'detail': type(exc).__name__ + ': ' + str(exc),
            'traceback': traceback.format_exc()[-4000:],
        })
        return finish(run_dir, summary, EXIT_FAIL)


if __name__ == '__main__':
    sys.exit(main())
