#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''run_audio_reuse_probe.py

Dual-architecture smoke for the existing, unchanged ui_audio.tjs production
audio layer. It generates its own silence/tone WAV, encodes it to OGG with the
local ffmpeg CLI, stages a fresh krkrZ game with the matching wuvorbis.dll and
kropus.dll, and drives uiAudioInit / uiAudioPlayVoice / uiAudioPlayBgm through
the real engine.

The probe intentionally uses volume 0 to avoid noise. It proves load, state and
position/count transitions only; it makes no acoustic audibility or original
fidelity claim.
'''
import argparse
import importlib.util
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import time
import traceback
import uuid
import wave
from pathlib import Path

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_INPUT = 2

PROJECT = '我们没有翅膀——格雷塔迦露德与柳木原'
PROGRAM_GROUP = ('工程', PROJECT, '编程组')
BASE_TOOL_REL = PROGRAM_GROUP + ('工具', 'r_lpk_reader_verify.py')
UI_AUDIO_REL = PROGRAM_GROUP + ('krkr', 'game', 'ui_audio.tjs')
KRRKZ_REL = ('工具', 'krkrz', 'krkrz_20171225')
ENGINE_FMT = 'tvpwin%d.exe'
FIXTURE_NAME = 'audio_reuse_probe.tjs'
OGG_NAME = 'audio_reuse_probe.ogg'
WAV_NAME = 'audio_reuse_probe.wav'
EXPECTED_CASES = 5
DLL_NAMES = ('wuvorbis.dll', 'kropus.dll')


class InputError(Exception):
    '''Bad invocation or missing precondition. Exit code 2.'''


class BoundaryError(InputError):
    '''Write-boundary or guard violation. Exit code 2.'''


def log(message):
    print('[audio-reuse] ' + message, file=sys.stderr, flush=True)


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
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)


def read_text(path):
    path = Path(path)
    if not path.is_file():
        return ''
    return path.read_text(encoding='utf-8', errors='replace')


def is_reparse_point(path):
    try:
        info = os.lstat(str(path))
    except OSError:
        return False
    if getattr(info, 'st_file_attributes', 0) & 0x400:
        return True
    try:
        return Path(path).is_symlink()
    except OSError:
        return False


def find_workspace():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / 'AGENTS.md').is_file() and (parent / 'Galgame.md').is_file():
            return parent
    raise BoundaryError('workspace root not found above ' + str(here))


def load_module(name, path):
    path = Path(path)
    if not path.is_file():
        raise InputError('missing module: ' + str(path))
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise InputError('cannot load module: ' + str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pe_machine(path):
    try:
        with open(str(path), 'rb') as handle:
            if handle.read(2) != b'MZ':
                return None
            handle.seek(0x3C)
            raw = handle.read(4)
            if len(raw) != 4:
                return None
            offset = struct.unpack('<I', raw)[0]
            handle.seek(offset)
            if handle.read(4) != b'PE' + bytes([0, 0]):
                return None
            raw = handle.read(2)
            if len(raw) != 2:
                return None
            return struct.unpack('<H', raw)[0]
    except Exception:
        return None


def collect_plugin_dlls(root):
    result = dict((name, []) for name in DLL_NAMES)
    seen = set()
    roots = [
        root / '工具',
        root / '工程' / PROJECT / '编程组',
        root / '工程' / PROJECT / '工具',
    ]
    for base in roots:
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(str(base)):
            dirnames[:] = [d for d in dirnames if not is_reparse_point(Path(dirpath) / d)]
            lower = {}
            for name in filenames:
                lower[name.lower()] = name
            for needle in DLL_NAMES:
                actual = lower.get(needle.lower())
                if actual is None:
                    continue
                path = Path(dirpath) / actual
                key = str(path.resolve()).lower()
                if key in seen:
                    continue
                seen.add(key)
                result[needle].append(path)
    return result


def select_plugin_pair(dlls, arch):
    want = 0x14C if arch == 32 else 0x8664
    wuv = [p for p in dlls.get('wuvorbis.dll', []) if pe_machine(p) == want]
    kro = [p for p in dlls.get('kropus.dll', []) if pe_machine(p) == want]
    if not wuv or not kro:
        raise InputError('no matching ' + str(arch) + '-bit wuvorbis.dll + kropus.dll')
    key = lambda p: p.as_posix().lower()
    wuv = sorted(wuv, key=key)
    kro = sorted(kro, key=key)
    for a in wuv:
        for b in kro:
            if a.parent == b.parent:
                return [a, b]
    return [wuv[0], kro[0]]


def resolve_ffmpeg(raw):
    if raw:
        candidate = Path(raw)
        if candidate.is_file():
            return str(candidate)
        found = shutil.which(raw)
        if found:
            return found
        raise InputError('ffmpeg not found: ' + raw)
    found = shutil.which('ffmpeg')
    if not found:
        raise InputError('ffmpeg not found; pass --ffmpeg')
    return found


def write_probe_wav(path):
    rate = 44100
    duration = 0.90
    count = int(rate * duration)
    frames = bytearray()
    for index in range(count):
        t = index / float(rate)
        if 0.05 <= t < 0.80:
            sample = int(6000.0 * math.sin(2.0 * math.pi * 440.0 * t))
        else:
            sample = 0
        frames.extend(struct.pack('<h', sample))
    with wave.open(str(path), 'wb') as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(bytes(frames))


def encode_probe_ogg(ffmpeg, wav_path, ogg_path):
    commands = [
        [ffmpeg, '-y', '-hide_banner', '-loglevel', 'error', '-i', str(wav_path),
         '-c:a', 'libvorbis', '-q:a', '0', str(ogg_path)],
        [ffmpeg, '-y', '-hide_banner', '-loglevel', 'error', '-i', str(wav_path),
         '-c:a', 'vorbis', '-strict', 'experimental', '-q:a', '0', str(ogg_path)],
    ]
    last = ''
    for command in commands:
        if ogg_path.exists():
            ogg_path.unlink()
        try:
            process = subprocess.run(command, capture_output=True, text=True,
                                     errors='replace', timeout=20)
        except Exception as exc:
            last = type(exc).__name__ + ': ' + str(exc)
            continue
        if (process.returncode == 0 and ogg_path.is_file()
                and ogg_path.stat().st_size > 4
                and ogg_path.read_bytes()[:4] == b'OggS'):
            return
        last = (process.stderr or process.stdout or ('returncode=' + str(process.returncode)))[:400]
    raise InputError('ffmpeg failed to encode OGG: ' + last)


def strip_timestamp(line):
    if (len(line) >= 9 and line[0:2].isdigit() and line[2] == ':'
            and line[3:5].isdigit() and line[5] == ':' and line[6:8].isdigit()
            and line[8] == ' '):
        return line[9:]
    return line


POSITION_KEYS = ('voicePos', 'bgmPos', 'bgmBefore')
STATUS_KEYS = ('voiceStatus', 'bgmStatus')


def parse_position_token(value):
    text = value.strip()
    if not text:
        return None
    if text.lower() in ('nan', '+nan', '-nan', 'inf', '+inf', '-inf',
                        'infinity', '+infinity', '-infinity'):
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    if not math.isfinite(number) or not number.is_integer():
        return None
    return int(number)


def parse_info(text, nonce):
    prefix = 'C0_INFO ' + nonce + ' '
    rows = []
    for raw in text.replace(chr(0), '').splitlines():
        line = strip_timestamp(raw.strip())
        if not line.startswith(prefix):
            continue
        parts = line.split()
        row = {}
        for token in parts[2:]:
            if '=' not in token:
                continue
            key, value = token.split('=', 1)
            if key in STATUS_KEYS:
                row[key] = value
            elif key in POSITION_KEYS:
                parsed = parse_position_token(value)
                row[key] = parsed if parsed is not None else value
            else:
                try:
                    row[key] = int(value)
                except ValueError:
                    row[key] = value
        rows.append(row)
    return rows


def parse_timing(text, nonce):
    prefix = 'C0_TIMING ' + nonce + ' '
    rows = []
    for raw in text.replace(chr(0), '').splitlines():
        line = strip_timestamp(raw.strip())
        if not line.startswith(prefix):
            continue
        parts = line.split()
        row = {}
        for token in parts[2:]:
            if '=' not in token:
                continue
            key, value = token.split('=', 1)
            try:
                row[key] = int(value)
            except ValueError:
                row[key] = value
        rows.append(row)
    return rows


def summarize_timing(rows):
    cold = [row['coldSetupMs'] for row in rows
            if isinstance(row.get('coldSetupMs'), int)]
    gaps = [row['maxGapMs'] for row in rows
            if isinstance(row.get('maxGapMs'), int)]
    active = [row['activeMs'] for row in rows
              if isinstance(row.get('activeMs'), int)]
    return {
        'rows': rows,
        'coldSetupMs': max(cold) if cold else None,
        'maxGapMs': max(gaps) if gaps else None,
        'activeMs': max(active) if active else None,
    }


def run_parser_selftest():
    errors = []
    cases = [
        ('+0.0', 0),
        ('0', 0),
        ('120', 120),
        ('non-numeric', None),
        ('nan', None),
        ('1.5', None),
    ]
    for token, expected in cases:
        actual = parse_position_token(token)
        if actual != expected:
            errors.append('position:' + token + '=' + str(actual))
    rows = parse_info(
        'C0_INFO selftest step=voice_start voiceStatus=play bgmStatus=stop '
        'voicePos=+0.0 bgmPos=120 voiceCount=1 bgmBefore=-1',
        'selftest')
    if not rows:
        errors.append('parse_info:no_rows')
    else:
        row = rows[0]
        expected = {
            'voicePos': 0,
            'bgmPos': 120,
            'voiceCount': 1,
            'voiceStatus': 'play',
        }
        for key, value in expected.items():
            if row.get(key) != value:
                errors.append('parse_info:' + key + '=' + str(row.get(key)))
    return errors


STATUS_VALUES = ('play', 'stop', 'unload')
INFO_STEPS = ('init', 'voice_start', 'voice_empty', 'bgm_start',
              'bgm_repeat', 'stop_voice', 'stop_bgm')


def validate_info(rows):
    # krkrZ GetStatusString returns 'play'/'stop'/'unload' strings and never a
    # number, so statuses are whitelisted strings; positions/counts stay ints
    # and 'unknown' or a missing status is an explicit failure.
    by_step = {}
    for row in rows:
        step = row.get('step')
        if step in INFO_STEPS:
            by_step[step] = row
    errors = []
    for step in INFO_STEPS:
        row = by_step.get(step)
        if row is None:
            errors.append('missing_info:' + step)
            continue
        for key in ('voiceStatus', 'bgmStatus'):
            value = row.get(key)
            if not isinstance(value, str) or value not in STATUS_VALUES:
                errors.append('bad_status:' + step + ':' + key + '=' + str(value))
        for key in ('voicePos', 'bgmPos', 'voiceCount'):
            if not isinstance(row.get(key), int):
                errors.append('bad_int:' + step + ':' + key)
    if errors:
        return errors, by_step

    init = by_step['init']
    for key in ('voiceExists', 'bgmExists', 'linked', 'voiceOk', 'bgmOk'):
        if init.get(key) != 1:
            errors.append('init_flag:' + key)
    if init['voiceStatus'] == 'play' or init['bgmStatus'] == 'play':
        errors.append('init_claims_playing')

    voice = by_step['voice_start']
    if voice.get('voicePlay') != 1:
        errors.append('voice_play_not_true')
    if voice['voiceStatus'] != 'play':
        errors.append('voice_start_not_play:' + str(voice['voiceStatus']))
    if voice['voicePos'] < 0:
        errors.append('voice_position_missing')
    if voice['voiceCount'] < 1:
        errors.append('voice_count_not_incremented')

    empty = by_step['voice_empty']
    if empty['voiceStatus'] != 'play':
        errors.append('voice_empty_not_play:' + str(empty['voiceStatus']))
    if empty['voicePos'] < voice['voicePos']:
        errors.append('voice_position_regressed')
    if empty['voicePos'] <= 0:
        errors.append('voice_position_not_advanced')
    if empty['voiceCount'] != voice['voiceCount']:
        errors.append('voice_count_changed_on_empty')
    if str(empty.get('lastVoice', '')) != str(voice.get('lastVoice', '')):
        errors.append('voice_last_changed_on_empty')

    bgm = by_step['bgm_start']
    if bgm.get('bgmPlay') != 1:
        errors.append('bgm_play_not_true')
    if bgm['bgmStatus'] != 'play':
        errors.append('bgm_start_not_play:' + str(bgm['bgmStatus']))
    if bgm['bgmPos'] < 0:
        errors.append('bgm_position_missing')
    if str(bgm.get('bgmCur', '')) != OGG_NAME:
        errors.append('bgm_cur_not_track:' + str(bgm.get('bgmCur')))

    repeat = by_step['bgm_repeat']
    if repeat['bgmStatus'] != 'play':
        errors.append('bgm_repeat_not_play:' + str(repeat['bgmStatus']))
    before = repeat.get('bgmBefore')
    if not isinstance(before, int) or before <= 0:
        errors.append('bgm_repeat_before_not_positive')
    if repeat['bgmPos'] <= 0:
        errors.append('bgm_repeat_position_not_positive')
    if isinstance(before, int) and repeat['bgmPos'] < before:
        errors.append('bgm_position_restarted')
    if str(repeat.get('bgmCur', '')) != OGG_NAME:
        errors.append('bgm_cur_changed:' + str(repeat.get('bgmCur')))

    stop_voice = by_step['stop_voice']
    if stop_voice['voiceStatus'] != 'stop':
        errors.append('voice_not_stopped:' + str(stop_voice['voiceStatus']))
    if stop_voice['bgmStatus'] != 'play':
        errors.append('bgm_stopped_with_voice:' + str(stop_voice['bgmStatus']))
    if stop_voice['bgmPos'] < repeat['bgmPos']:
        errors.append('bgm_position_regressed_on_stop_voice')

    stop_bgm = by_step['stop_bgm']
    if stop_bgm['voiceStatus'] != 'stop':
        errors.append('voice_not_stopped_final:' + str(stop_bgm['voiceStatus']))
    if stop_bgm['bgmStatus'] != 'stop':
        errors.append('bgm_not_stopped_final:' + str(stop_bgm['bgmStatus']))
    return errors, by_step


def startup_text(nonce):
    # No System.exit() after Main: startup returns into the engine event loop
    # so the fixture's real Timer can drive the bounded async phases. The
    # fixture exits on its verdict; this catch exits on startup failure.
    return '''Debug.startLogToFile();
try {
  global.C0Nonce = '%s';
  Scripts.execStorage('ui_audio.tjs');
  Scripts.execStorage('audio_reuse_probe.tjs');
  UIAudioReuseProbeMain();
} catch(e) {
  Debug.message('C0_FAIL ' + global.C0Nonce + ' ' + ((typeof e == 'Object') ? e.message : ('' + e)));
  System.exit();
}
''' % nonce


def run_arch(base, root, run_dir, arch, engine, ui_audio, fixture, ogg, plugins):
    arch_dir = Path(run_dir) / 'jobs' / ('engine' + str(arch))
    game = arch_dir / 'game'
    savedata = arch_dir / 'savedata'
    evidence = arch_dir / 'evidence'
    game.mkdir(parents=True, exist_ok=True)
    savedata.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)

    shutil.copyfile(str(ui_audio), str(game / 'ui_audio.tjs'))
    shutil.copyfile(str(fixture), str(game / FIXTURE_NAME))
    shutil.copyfile(str(ogg), str(game / OGG_NAME))

    plugin_rows = []
    for source in plugins:
        shutil.copyfile(str(source), str(game / source.name))
        shutil.copyfile(str(source), str(arch_dir / source.name))
        plugin_rows.append({
            'name': source.name,
            'source': rel_posix(source, root),
            'sha256': sha256_file(source),
            'machine': pe_machine(source),
        })

    nonce = uuid.uuid4().hex
    write_text(game / 'startup.tjs', startup_text(nonce))
    outcome = base.run_engine(engine, game, savedata, nonce, arch_dir, EXPECTED_CASES)
    text = read_text(evidence / 'console.utf8.txt')
    info_rows = parse_info(text, nonce)
    info_errors, by_step = validate_info(info_rows)
    timing_rows = parse_timing(text, nonce)
    timing = summarize_timing(timing_rows)
    timing_errors = [] if timing_rows else ['missing_timing']
    ok = bool(outcome.get('ok')) and not info_errors and not timing_errors
    return {
        'ok': ok,
        'engine': rel_posix(engine, root),
        'engine_sha256': sha256_file(engine),
        'engine_machine': pe_machine(engine),
        'plugins': plugin_rows,
        'nonce': nonce,
        'judged': outcome.get('judged'),
        'fresh': outcome.get('fresh'),
        'console_sha256': outcome.get('console_sha256'),
        'process': outcome.get('process'),
        'info_ok': not info_errors,
        'info_errors': info_errors,
        'timing_ok': not timing_errors,
        'timing_errors': timing_errors,
        'timing': timing,
        'info': {
            'rows': info_rows,
            'steps': by_step,
        },
    }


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
        prog='run_audio_reuse_probe.py',
        description='Dual-arch synthetic OGG smoke through the unchanged ui_audio.tjs')
    parser.add_argument('--out', default=None,
                        help='fresh output directory below 临时/ or 子代理工作区/ '
                             '(required unless --selftest)')
    parser.add_argument('--ffmpeg', default=None,
                        help='ffmpeg executable; defaults to shutil.which(ffmpeg)')
    parser.add_argument('--engine32', default=None, help='32-bit krkrZ engine')
    parser.add_argument('--engine64', default=None, help='64-bit krkrZ engine')
    parser.add_argument('--arch', choices=('both', '32', '64'), default='both',
                        help='architecture(s) to run; default both')
    parser.add_argument('--selftest', action='store_true',
                        help='run parser selftest only, without a workspace run')
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.selftest:
        errors = run_parser_selftest()
        print(json.dumps({
            'selftest_passed': not errors,
            'errors': errors,
        }, ensure_ascii=False))
        return EXIT_OK if not errors else EXIT_FAIL
    if not args.out:
        print(json.dumps({
            'passed': False,
            'failures': [{'kind': 'input', 'detail': '--out is required unless --selftest'}],
        }, ensure_ascii=False))
        return EXIT_INPUT
    summary = {
        'schema': 'run_audio_reuse_probe/1',
        'scope': 'synthetic OGG load/state smoke through unchanged ui_audio.tjs (arch=' + args.arch + ')',
        'passed': False,
        'failures': [],
        'notes': [
            'volume 0 is used to avoid noise; this is not an acoustic audibility claim',
            'synthetic local WAV/OGG only; no original audio assets or original fidelity claim',
            'production ui_audio.tjs is copied unchanged and is not replaced',
            'krkrZ GetStatusString is a string: only play/stop/unload pass; unknown or missing fails',
            'positions accept finite integral real strings such as +0.0; counts stay strict ints and statuses stay strings',
            'fixture waits on one real Timer (~40 ms); active phases use the original 2.5 s budget from first tick and cold setup has a separate bounded budget',
            '--arch selects both/32/64; failures are reported per selected arch and never hidden by the other arch',
        ],
        'arches': {},
    }
    run_dir = None
    try:
        root = find_workspace()
        base = load_module('_audio_reuse_base', root.joinpath(*BASE_TOOL_REL))
        try:
            guard_root, guard = base.resolve_workspace()
        except base.InputError as exc:
            raise BoundaryError(str(exc))
        if Path(guard_root).resolve() != root:
            raise BoundaryError('workspace guard mismatch')
        try:
            run_dir = base.prepare_run_dir(root, guard, args.out)
        except base.InputError as exc:
            raise BoundaryError(str(exc))
        summary['run_dir'] = rel_posix(run_dir, root)
        summary['tool_sha256'] = sha256_file(Path(__file__).resolve())

        base.bootstrap_paths(root)
        try:
            import performance_runtime
            summary['performance_runtime'] = True
        except Exception as exc:
            raise InputError('performance_runtime unavailable: ' + type(exc).__name__ + ': ' + str(exc))

        ui_audio = root.joinpath(*UI_AUDIO_REL)
        fixture = Path(__file__).resolve().parent / FIXTURE_NAME
        if not ui_audio.is_file():
            raise InputError('missing ui_audio.tjs: ' + rel_posix(ui_audio, root))
        if not fixture.is_file():
            raise InputError('missing fixture: ' + str(fixture))

        archs = [32, 64] if args.arch == 'both' else [int(args.arch)]
        engines = {}
        for arch in archs:
            raw = args.engine32 if arch == 32 else args.engine64
            path = (Path(raw) if raw
                    else root.joinpath(*KRRKZ_REL) / (ENGINE_FMT % arch))
            if not path.is_file():
                raise InputError('missing engine: ' + rel_posix(path, root))
            engines[arch] = path

        summary['ui_audio'] = {
            'path': rel_posix(ui_audio, root),
            'sha256': sha256_file(ui_audio),
        }
        summary['fixture'] = {
            'path': rel_posix(fixture, root),
            'sha256': sha256_file(fixture),
        }
        summary['requested_arch'] = args.arch
        summary['engines'] = dict(
            (str(arch), rel_posix(engines[arch], root)) for arch in archs)

        dlls = collect_plugin_dlls(root)
        summary['plugin_candidates'] = dict(
            (name, [rel_posix(p, root) for p in dlls.get(name, [])])
            for name in DLL_NAMES)

        ffmpeg = resolve_ffmpeg(args.ffmpeg)
        summary['ffmpeg'] = ffmpeg
        assets = Path(run_dir) / 'assets'
        assets.mkdir(parents=True, exist_ok=True)
        wav_path = assets / WAV_NAME
        ogg_path = assets / OGG_NAME
        write_probe_wav(wav_path)
        encode_probe_ogg(ffmpeg, wav_path, ogg_path)
        summary['assets'] = {
            'wav': {'path': rel_posix(wav_path, root), 'sha256': sha256_file(wav_path),
                    'bytes': wav_path.stat().st_size},
            'ogg': {'path': rel_posix(ogg_path, root), 'sha256': sha256_file(ogg_path),
                    'bytes': ogg_path.stat().st_size},
        }

        for arch in archs:
            engine = engines[arch]
            want = 0x14C if arch == 32 else 0x8664
            try:
                if pe_machine(engine) != want:
                    raise InputError('engine machine does not match arch ' + str(arch))
                plugins = select_plugin_pair(dlls, arch)
                outcome = run_arch(base, root, run_dir, arch, engine, ui_audio,
                                   fixture, ogg_path, plugins)
            except Exception as exc:
                outcome = {
                    'ok': False,
                    'error': type(exc).__name__ + ': ' + str(exc),
                    'traceback': traceback.format_exc()[-3000:],
                    'judged': None,
                    'info_errors': None,
                }
            summary['arches'][str(arch)] = outcome

        failures = []
        for arch in archs:
            key = str(arch)
            outcome = summary['arches'].get(key)
            if outcome is None or not outcome.get('ok'):
                outcome = outcome or {}
                failures.append({
                    'arch': key,
                    'error': outcome.get('error') or 'arch run failed',
                    'judged': outcome.get('judged'),
                    'info_errors': outcome.get('info_errors'),
                    'timing_errors': outcome.get('timing_errors'),
                    'process': outcome.get('process'),
                })
        summary['failures'] = failures
        summary['passed'] = bool(not failures and len(summary['arches']) == len(archs))
        write_text(Path(run_dir) / 'receipt.json',
                   json.dumps(summary, ensure_ascii=False, indent=2))
        if summary['passed']:
            log('PASS: synthetic OGG load/state smoke on arch=' + args.arch)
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
