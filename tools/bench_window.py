"""Compare two trusted Wingless builds in visible windows. Leave the windows undisturbed."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
from statistics import median
import struct
import subprocess
import sys
import tempfile

import bench_linux_player as linux
import bench_windows_player as win
import pack
import portable_data

WINDOWS = sys.platform == 'win32'
PROBE = Path(__file__).with_name('bench_window.gd')
PREFIX = 'WINDOW_BENCH '
TIMES = ('menu_ms', 'ready_ms', 'uncovered_ms', 'max_frame_gap_ms', 'frame_gap_end_ms',
         'max_draw_gap_ms', 'draw_gap_end_ms', 'settle_ms', 'idle_ms', 'next_ms')
COUNTS = ('frames_between', 'draws', 'low', 'next_draws', 'next_low', 'inputs', 'resizes')
MAKER = ('maker_enter_ms', 'maker_release_ms')


def digest(path):
    with path.open('rb') as src:
        return hashlib.file_digest(src, 'sha256').hexdigest()


def stage(runtime, baseline, candidate, work):
    files, _ = portable_data.inventory()
    plan = portable_data.make_plan(files)
    print('Verifying beta1 data before timing...', flush=True)
    _, issues = portable_data.verify_runtime(plan, runtime)
    if issues:
        raise ValueError(f'{len(issues)} missing or invalid beta1 data files')
    clip = 'Navel.mp4'
    hashes = dict(data_plan=pack.sha(plan), clip=files[clip][1], probe=digest(PROBE))
    configs = {}
    for label, source in [('a', baseline), ('b', candidate)]:
        folder = work / label
        target = folder / 'Wingless.pck'
        if WINDOWS:
            configs[label], hashes[label] = win.stage(runtime, folder, source)
            # The Windows wrapper has a fixed probe slot in the temporary pack.
            game = pack.read(target.read_bytes())
            game['qa/bench_startup.gd'] = PROBE.read_bytes()
            target.write_bytes(pack.encode(game))
            del game
        else:
            hashes[label] = digest(baseline if label == 'a' else candidate / 'Wingless.pck')
            linux.stage(candidate, folder, baseline if label == 'a' else None, probe=PROBE.name)
            configs[label] = None
        # Older builds look beside the program, newer ones beside formal_data.
        shutil.copyfile(runtime / clip, folder / clip)
        if digest(folder / clip) != hashes['clip']:
            raise ValueError('Incorrect staged Navel.mp4')
        hashes['staged_' + label] = digest(target)
    if hashes['staged_a'] == hashes['staged_b']:
        raise ValueError('The two staged builds are identical')
    hashes['player'] = digest(work / 'b' / ('Wingless.exe' if WINDOWS else 'Wingless'))
    return configs, hashes


def timing(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def validate(row, baseline, intro):
    drivers = ('Windows',) if WINDOWS else ('X11', 'Wayland')
    if (not isinstance(row, dict) or row.get('driver') not in drivers or row.get('static') is not True
            or not isinstance(row.get('renderer'), str) or not row['renderer'].strip()
            or (row.get('width'), row.get('height'), row.get('cap')) != (800, 600, 60)):
        raise RuntimeError('Expected a static title in an 800x600 desktop window capped at 60 fps')
    if (not all(timing(row.get(k)) for k in TIMES)
            or not all(type(row.get(k)) is int and row[k] >= 0 for k in COUNTS)
            or not 0 < row['menu_ms'] < row['ready_ms'] or not row['frames_between']
            or row['settle_ms'] < 3000 or min(row['idle_ms'], row['next_ms']) <= 2700):
        raise RuntimeError('Incomplete or inconsistent post-draw timings')
    for prefix in ('', 'next_'):
        draws, low = row[prefix + 'draws'], row[prefix + 'low']
        if draws > 181 or low > 180 or (baseline and (low or draws < 175)):
            raise RuntimeError('Invalid idle sample or unexpected baseline rendering')
    uncovered = row['uncovered_ms']
    if (row.get('maker_seen', False) is not intro or row.get('menu_covered', False) is not intro
            or row.get('ready_covered') is not (row['ready_ms'] < uncovered)):
        raise RuntimeError('Unexpected intro coverage')
    if intro:
        if (not all(timing(row.get(k)) for k in MAKER)
                or not 0 < row['maker_enter_ms'] <= row['maker_release_ms'] <= uncovered
                or row['menu_ms'] >= row['maker_release_ms']):
            raise RuntimeError('Missing or inconsistent intro markers')
        # The pinned clip runs for about 15 s. A click can dismiss it early.
        if row['maker_release_ms'] - row['maker_enter_ms'] < 13000:
            raise RuntimeError('Intro lasted under 13 seconds. Let the movie finish without input.')
    elif uncovered != row['menu_ms'] or any(row.get(k) is not None for k in MAKER):
        raise RuntimeError('Title-only measurement was covered')
    trace = row.get('trace_ms')
    if not isinstance(trace, dict) or not all(timing(v) for v in trace.values()):
        raise RuntimeError('Invalid startup trace')
    fields = TIMES + COUNTS + MAKER + ('driver', 'renderer', 'static', 'width', 'height', 'cap',
                                       'maker_seen', 'menu_covered', 'ready_covered')
    result = {key: row[key] for key in fields if key in row}
    result['trace_ms'] = {k: trace[k] for k in ('maker', 'maker_enter', 'maker_release', 'player',
                                                'initialized') if k in trace}
    result['both_ms'] = max(row['ready_ms'], uncovered)
    return result


def parse_result(output, engine, profile, status, baseline, intro):
    combined = output + '\n' + engine
    if (status or (profile and 'PROFILE OK ' + profile not in combined.splitlines())
            or any(s in combined for s in ('ERROR:', 'SCRIPT ERROR', 'invalid UID', 'leaked', 'FAIL'))):
        raise RuntimeError(f'Player, profile or engine error (exit {status})')
    # Windows GUI exports may log exclusively to file or mirror the console.
    rows = []
    for stream in (output, engine):
        matches = [json.loads(line[len(PREFIX):]) for line in stream.splitlines() if line.startswith(PREFIX)]
        if len(matches) > 1 or (rows and matches and matches != rows):
            raise RuntimeError('Duplicate or inconsistent measurements')
        rows = rows or matches
    if not rows:
        raise RuntimeError('Missing window measurement')
    return validate(rows[0], baseline, intro)


def sample(folder, data, config, intro):
    parent = os.environ['APPDATA'] if WINDOWS else folder.parent
    with tempfile.TemporaryDirectory(prefix='WinglessBench-', dir=parent) as tmp:
        profile = Path(tmp).resolve()
        env = dict(os.environ, WINGLESS_WINDOW_BENCH='1')
        cmd = [folder / ('Wingless.exe' if WINDOWS else 'Wingless'), '--rendering-method',
               'gl_compatibility', '--audio-driver', 'Dummy', '--max-fps', '60']
        if WINDOWS:
            env['WINGLESS_BENCH_PROFILE'] = profile.name
            (folder / 'override.cfg').write_text(config + win.CONFIG.format(profile=profile.name),
                                                 encoding='utf-8')
            log = profile / 'window.log'
            cmd += ['--log-file', log.as_posix()]
        else:
            if (Path.home() / '.Xauthority').is_file():
                env.setdefault('XAUTHORITY', str(Path.home() / '.Xauthority'))
            env.update(HOME=str(profile), XDG_DATA_HOME=str(profile / 'data'),
                       XDG_CACHE_HOME=str(profile / 'cache'), XDG_CONFIG_HOME=str(profile / 'config'))
        cmd += ['--', '--formal-data-root=' + data.as_posix()]
        if not intro:
            cmd.append('--without-intro')
        child = subprocess.run(cmd, cwd=folder, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=180)
        engine = log.read_text(encoding='utf-8', errors='replace') if WINDOWS and log.exists() else ''
        return parse_result(child.stdout.decode(errors='replace'), engine, profile.name if WINDOWS else None,
                            child.returncode, folder.name == 'a', intro)


def compare(results):
    a, b = results['a'], results['b']
    if not a or len(a) != len(b):
        raise ValueError('Expected complete pairs')
    summary = {}
    for key in TIMES + COUNTS + MAKER + ('both_ms',):
        if all(row.get(key) is not None for row in a + b):
            summary[key] = dict(a=median(r[key] for r in a), b=median(r[key] for r in b),
                                b_lower=sum(y[key] < x[key] for x, y in zip(a, b)))
    return summary


def benchmark(runtime, baseline, candidate, rounds, output, without_intro=False):
    if not WINDOWS and not sys.platform.startswith('linux'):
        raise OSError('Run on Linux or native Windows')
    runtime = runtime.resolve(strict=True)
    if rounds < 1 or not (runtime / 'formal_data').is_dir():
        raise ValueError('Specify the beta1 game root and a positive round count')
    if (output.exists() or output.suffix.lower() != '.jsonl' or output.resolve().is_relative_to(runtime)
            or output.resolve().is_relative_to(candidate.resolve())):
        raise ValueError('Choose a new .jsonl file outside the game and client directories')
    client = candidate if WINDOWS else candidate / 'Wingless.pck'
    if not baseline.is_file() or not client.is_file() or (not WINDOWS and not (candidate / 'Wingless').is_file()):
        raise ValueError('Expected a Windows baseline PCK and a release for this platform')
    results = {'a': [], 'b': []}
    display = None
    with tempfile.TemporaryDirectory(prefix='WinglessWindow-') as tmp:
        work = Path(tmp).resolve()
        configs, hashes = stage(runtime, baseline, candidate, work)
        with output.open('x', encoding='utf-8') as report:
            def write(row):
                print(json.dumps(row, allow_nan=False), file=report, flush=True)

            write(dict(schema='wingless-window/1', rounds=rounds, intro=not without_intro, sha256=hashes))
            for run in range(1, rounds + 1):
                for label in ('ab' if run % 2 else 'ba'):
                    print(f'Pair {run}/{rounds}  {label.upper()}', flush=True)
                    row = sample(work / label, runtime / 'formal_data', configs[label], not without_intro)
                    current = row['driver'], row['renderer']
                    if display and current != display:
                        raise RuntimeError('Display driver or adapter changed between samples')
                    display = current
                    results[label].append(row)
                    write(dict(build=label, run=run, **row))
            summary = compare(results)
            write(dict(median=summary))
    for key in ('menu_ms', 'ready_ms', 'uncovered_ms', 'both_ms', 'draws', 'next_draws'):
        item = summary[key]
        print(f"{key}  A {item['a']:.2f}  B {item['b']:.2f}  B lower in {item['b_lower']}/{rounds} pairs")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True, type=Path, help='Complete extracted beta1 game root')
    parser.add_argument('--baseline', required=True, type=Path, help='Trusted agefix Windows PCK')
    parser.add_argument('--candidate', required=True, type=Path, help='Windows PCK or unpacked Linux client directory')
    parser.add_argument('--rounds', type=int, default=6)
    parser.add_argument('--output', required=True, type=Path, help='New .jsonl report outside the game')
    parser.add_argument('--without-intro', action='store_true', help='Measure title alone on both builds')
    try:
        benchmark(**vars(parser.parse_args()))
    except subprocess.TimeoutExpired:
        raise SystemExit('Window benchmark timed out')
    except (OSError, ValueError, RuntimeError, KeyError, struct.error) as exc:
        raise SystemExit(f'Window benchmark stopped. {exc}')
