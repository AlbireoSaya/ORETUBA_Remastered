"""One assigned all-ages chapter under a dedicated Windows desktop."""
import argparse
import contextlib
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
from media_path import capture_path, ensure_unused, planned_path, reserve_master
from runtime_host import (JOBS, PROFILE, command, debug, digest, hashes, heavy, isolated,
                          launcher, media, output_path, pck, pin, require, save, sdk, src,
                          stage_host, workspace_path)

IDENTITY = {'Wingless.pck': pin,
            'Wingless.exe': 'd34d36f3be1a6c49c56525ae86469b92e4f417ddf0b43cf00dd80c385c4b0562'}
SCOPE_ASSETS = ('age-rating-r01.json', '影片合同-r01.json', '流程图/route-atlas-r01.json',
                'chapter-entry/chapter-entry-r01.bin', '流程图/产品入口.json', '执行稿/r07/manifest.json')
OBSERVER = src.parent / 'story/recording.gd'
QUICK = r'quick(?:-0[2-9]|-1[0-2])?'
MAX_RASTER = 10800
MAX_WALL = 12 * MAX_RASTER + 300


def utc():
    return datetime.now(timezone.utc).isoformat()


def validate_job(job):
    require(isinstance(job.get('job_id'), str) and job['job_id'].strip(), 'Missing job_id')
    require(job.get('release_pck_sha256', pin) == pin, 'Wrong production package')
    entry = job['entry']
    require(entry['kind'] in ('title', 'slot', 'chapter', 'menu'), 'Unsupported entry')
    require(bool(entry.get('seed_files')) == (entry['kind'] == 'slot'), 'Only slot jobs require seeds')
    stop = job['stop']
    require(stop['kind'] in ('before_scene', 'line', 'title', 'menu'), 'Invalid boundary')
    if stop['kind'] in ('before_scene', 'line'):
        require(stop['source'] and stop['scene'], 'Missing boundary scene')
    if stop['kind'] == 'line':
        require(stop['step'], 'Missing boundary step')
    require(20 <= int(job['max_raster_seconds']) <= MAX_RASTER, 'Invalid raster duration')
    require(30 <= float(job.get('max_wall_seconds', 1830)) <= MAX_WALL, 'Invalid worker timeout')
    require(1 <= int(job.get('ogv_keyframe_interval', 64)) <= 64, 'Invalid keyframe interval')
    require(int(job['max_bytes']) >= 1_000_000, 'Invalid media byte limit')
    require(int(job.get('min_free_bytes', 3 * 1024**3)) >= 268435456, 'Invalid reserve')


def claim(out, job, managed):
    if out.exists():
        require(managed and out.is_dir(), 'Output already exists')
        require(not ({p.name for p in out.iterdir()} - {'assignment.json', 'worker.log', 'capture-review.json'}),
                'Output has already been used')
        require(json.loads(workspace_path(out / 'assignment.json', file=True).read_bytes()) == job,
                'Assignment mismatch')
    else:
        out.mkdir(parents=True)
        save(out / 'assignment.json', job)
    # Exclusive creation also serializes competing claims of an existing assignment.
    with (out / 'executed.py').open('xb') as f:
        f.write(Path(__file__).read_bytes())


def effective_job(job, volume="X"):
    actual = dict(job)
    actual['max_wall_seconds'] = max(float(job.get('max_wall_seconds', 1830)),
                                     12 * int(job['max_raster_seconds']) + 300)
    actual['max_bytes'] = min(int(job['max_bytes']), int(os.getenv(f'WINGLESS_CAPTURE_{volume}_CAP', job['max_bytes'])))
    validate_job(actual)
    return actual


def checkpoint_files(profile, key):
    require(re.fullmatch(QUICK, key), 'Invalid quick slot identifier')
    selectors = []
    revision, mode = 0, 'personal'
    for side in ('a', 'b'):
        path = workspace_path(profile / f'formal-save-mode/active.{side}.dat')
        if not path.is_file():
            continue
        selectors.append(path)
        schema, name, sequence, signature = path.read_text('utf8').splitlines()
        identity = '\n'.join((schema, name, sequence))
        require(schema == 'formal-save-mode/1' and name in ('personal', 'cleared')
                and 1 <= int(sequence) <= 2147483647 and str(int(sequence)) == sequence
                and hashlib.sha256(identity.encode()).hexdigest() == signature, 'Bad progress selector')
        if int(sequence) > revision:
            revision, mode = int(sequence), name
    domain = profile / ('formal-saves-cleared' if mode == 'cleared' else 'formal-saves')
    files = [workspace_path(domain / f'{key}.{side}.save') for side in ('a', 'b')]
    files = [path for path in files if path.is_file()]
    require(files, 'Checkpoint missing from active domain')
    return [{'path': str(path), 'relative': path.relative_to(profile).as_posix(), 'sha256': digest(path)}
            for path in files + selectors]


def seed_profile(profile, entry):
    if entry['kind'] != 'slot':
        return
    seeds = entry['seed_files']
    first = Path(seeds[0]['path'])
    require(first.is_absolute(), 'Checkpoint must name its original absolute path')
    previous = output_path(first.parents[4])
    prior_profile = previous / 'roaming' / PROFILE
    prior = json.loads(workspace_path(previous / 'receipt.json', file=True).read_bytes())
    require(prior['status'] == 'recorded_review_pending' and prior['package'] == IDENTITY
            and prior['terminal']['all_ages'] and prior['terminal']['checkpoint_written']
            and prior['checkpoint_files'] == seeds, 'Need the complete same-build checkpoint receipt')
    key = prior['terminal']['checkpoint_key']
    require(entry.get('key', 'latest_quick') in (key, 'latest_quick'), 'Wrong quick slot')
    require(checkpoint_files(prior_profile, key) == seeds, 'Stale or substituted checkpoint')
    for spec in seeds:
        target = profile / spec['relative']
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(spec['path'], target)
        require(digest(target) == spec['sha256'], 'Checkpoint changed during copy')


def check_media(path, end):
    raw = subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format',
                                   '-of', 'json', str(path)], timeout=180, creationflags=subprocess.CREATE_NO_WINDOW)
    parsed = json.loads(raw)
    video, audio = [next((s for s in parsed['streams'] if s['codec_type'] == k), None)
                    for k in ('video', 'audio')]
    require(video and audio and (video['width'], video['height'], video['r_frame_rate']) == (1280, 960, '60/1')
            and (audio['sample_rate'], audio['channels']) == ('48000', 2), 'Invalid capture format')
    require(all(float(s['duration']) * 60 + .0001 >= end for s in (video, audio)), 'Truncated stream')
    return {'video': video, 'audio': audio, 'format': parsed['format']}


def force_stalled_private(status):
    # A PID can be recycled. Only terminate the launcher's *same* child through a creation-time checked handle.
    require(status['desktop_name'].startswith('d77_private_') and status['creation_time'], 'Missing launch identity')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x1001, False, status['pid'])
    if not handle:
        return False
    handle = ctypes.c_void_p(handle)
    try:
        times = [ctypes.c_uint64() for _ in range(4)]
        if (kernel.GetProcessTimes(handle, *[ctypes.byref(v) for v in times])
                and times[0].value == status['creation_time']):
            return bool(kernel.TerminateProcess(handle, 3))
        return False
    finally:
        kernel.CloseHandle(handle)


def reserve_bytes(job):
    return max(5 << 30, int(job.get('min_free_bytes', 0)))


def free_space(out, movie):
    roots = dict.fromkeys((out.anchor, movie.anchor))
    return {drive: shutil.disk_usage(drive).free for drive in roots}


def preflight(out, movie, job):
    space = free_space(out, movie)
    reserve = reserve_bytes(job)
    require(min(space.values()) > reserve, 'Capture volume below free-space reserve')
    require(space[movie.anchor] >= reserve + job['max_bytes'], 'Insufficient space for master budget')
    return space


def movie_command(game, out, movie):
    # All non-media files, including the engine log, remain under the X take.
    argv = command(game, out / 'record.ogv')
    argv[argv.index('--write-movie') + 1] = movie.as_posix()
    require(argv[argv.index('--log-file') + 1] == (out / 'engine.log').as_posix(), 'Wrong log location')
    return argv


class Monitor:
    def __init__(self, out, movie, job, module):
        self.out, self.movie, self.job, self.module = out, movie, job, module
        self.reserve = reserve_bytes(job)
        self.windows = []
        self.sizes = None
        self.progress_at = self.stop_at = self.notice = None
        self.forced = False

    def __call__(self, status):
        require(status['desktop_name'].startswith('d77_private_'), 'Expected private desktop')
        if not self.windows:
            self.windows = [w for w in self.module['owned_windows'](status['desktop_handle'], status['pid'])
                            if w['visible'] and tuple(w['client']) == (1280, 960)]
        now = status['elapsed_seconds']
        stop = self.out / 'STOP'
        if self.stop_at is not None:
            if now - self.stop_at > 60 and not self.forced:
                self.forced = force_stalled_private(status)
            return
        try:
            space = free_space(self.out, self.movie)
            sizes = tuple(path.stat().st_size if path.exists() else 0
                          for path in (self.movie, self.out / 'timeline.jsonl'))
        except OSError as error:
            self.notice = 'volume unavailable'
            space, sizes = {}, self.sizes
            self.stop_at = now
            stop.touch()
            save(self.out / 'watchdog.json', dict(reason=self.notice, error=str(error), elapsed=now, pid=status['pid']))
            return
        if sizes != self.sizes:
            self.progress_at, self.sizes = now, sizes
        if stop.exists():
            self.notice = 'external STOP'
        elif sizes[0] >= self.job['max_bytes']:
            self.notice = 'capture byte limit'
        elif min(space.values()) < self.reserve:
            self.notice = 'volume reserve'
        elif now - self.progress_at > 300:
            self.notice = 'no frame or timeline progress for 300 s'
        if self.notice:
            self.stop_at = now
            stop.touch()
            save(self.out / 'watchdog.json', dict(reason=self.notice, elapsed=now, bytes=sizes, free=space, pid=status['pid']))


def assets():
    return {name: digest(workspace_path(media / 'formal_data' / name, file=True)) for name in SCOPE_ASSETS}


SURGE_ROOT = JOBS / 'surge-ab24b7941c64'


def surge_vsync(out, receipt):
    job_id = receipt.get('job_id', '')
    if out.parent != SURGE_ROOT or out.name != job_id or not re.fullmatch(r'common-surge-[0-9]{3}-[0-9]{3}', job_id):
        return ''
    try:
        path = workspace_path(out.parent / 'VSYNC_OFF')
        info = path.stat()
        if not path.is_file() or info.st_nlink != 1 or info.st_size > 8192:
            return ''
        data = path.read_bytes()
        if job_id in data.decode('utf-8-sig').splitlines():
            receipt['vsync_list_sha256'] = hashlib.sha256(data).hexdigest()
            return 'disable'
    except (OSError, RuntimeError, ValueError):
        pass
    return ''


def optional_vsync_probe(game, env, receipt):
    key = 'WINGLESS_CAPTURE_VSYNC_PROBE'
    mode = os.getenv(key, '') or surge_vsync(game.parent, receipt)
    if not mode:
        return
    require(mode in ('observe', 'disable'), 'Unknown VSync test mode')
    target = game / 'vsync_probe.gd'
    with target.open('xb') as f:
        f.write(workspace_path(src / target.name, file=True).read_bytes())
    config = game / 'override.cfg'
    old = config.read_bytes()
    marker = b'[autoload]\r\n' if b'\r\n' in old else b'[autoload]\n'
    require(old.count(marker) == 1 and old.startswith(marker), 'Missing private autoload section')
    new = old.replace(marker, marker + b'CaptureVSync="*res://vsync_probe.gd"' + marker[10:])
    config.write_bytes(new)
    env[key] = mode
    receipt.update(vsync_probe=mode, vsync_probe_sha256=digest(target), override_sha256=digest(config))


def capture(out, job, managed, receipt):
    require(digest(workspace_path(media / 'Wingless.exe', file=True)) == IDENTITY['Wingless.exe'], 'EXE drift')
    keyframe = int(job.get('ogv_keyframe_interval', 64))
    volume = receipt['capture_volume']
    movie = planned_path(out, volume)
    preflight(out, movie, job)
    workspace_path(OBSERVER, file=True)
    game = stage_host(out, OBSERVER, 'Recorder', keyframe)
    env = isolated(out)
    env['WINGLESS_RECORD'] = out.as_posix()
    optional_vsync_probe(game, env, receipt)
    profile = out / 'roaming' / PROFILE
    seed_profile(profile, job['entry'])
    shutil.copyfile(src / 'media_path.py', out / 'media_path.py')
    receipt.update(media_path_sha256=digest(out / 'media_path.py'), reserve_bytes=reserve_bytes(job))
    argv = movie_command(game, out, movie)
    module = launcher(out, game)
    run_private = module['LAUNCH']['run_private_observed']
    # This runpy namespace belongs only to this worker. Do not modify the shared guard on disk.
    run_private.__globals__['MAX_OBSERVED_RUN_SECONDS'] = MAX_WALL
    monitor = Monitor(out, movie, job, module)
    receipt.update(argv=argv, package=IDENTITY, engine_sha256=hashes[sdk.name], video_decoder_sha256=hashes[debug],
                   release_assets=assets(), observer_sha256=digest(game / OBSERVER.name),
                   launcher_sha256=digest(out / 'executed.py'), runtime_sha256=digest(out / 'runtime_host.py'),
                   frames_per_second=60, size=[1280, 960], audio_sample_rate=48000, audio_channels=2,
                   ogv_keyframe_interval=keyframe, runtime_link_fallbacks=[], resource_root=str(media / 'formal_data'),
                   max_wall_seconds=job['max_wall_seconds'], managed=managed)
    with (contextlib.nullcontext() if managed else heavy()):
        require(not (out / 'STOP').exists(), 'STOP before launch')
        receipt['free_before'] = preflight(out, movie, job)
        require(reserve_master(out, volume) == movie, 'Wrong master location')
        save(out / 'invocation.json', receipt)
        ensure_unused(out, volume, movie)
        require(not (out / 'STOP').exists(), 'STOP before launch')
        started = time.time()
        launch = run_private(argv, game, env, timeout=job['max_wall_seconds'], observer=monitor, poll_interval=.5)
        ended = time.time()
    receipt.update(desktop=launch, closed=launch['desktop_closed'], forced_stop=monitor.forced)
    if monitor.notice:
        receipt['storage_notice' if monitor.notice in ('volume reserve', 'volume unavailable', 'capture byte limit') else 'stop_notice'] = monitor.notice
    save(out / 'desktop.json', dict(started=started, ended=ended, launch=launch, managed=managed,
                                    windows=monitor.windows, command=argv))
    if (out / 'terminal.json').is_file():
        terminal = json.loads((out / 'terminal.json').read_bytes())
        receipt['terminal'] = terminal
        for key in ('start_frame', 'end_frame_exclusive', 'segments'):
            receipt[key] = terminal.get(key)
    require(launch['returncode'] == 0 and launch['desktop_owned'] and launch['desktop_closed']
            and launch['cleanup_ok'] and monitor.windows and not monitor.notice and not (out / 'STOP').exists()
            and not any(launch[k] for k in ('timed_out', 'observer_errors', 'launch_error', 'errors')),
            'Incomplete private capture')
    if 'vsync_probe' in receipt:
        report = workspace_path(out / 'vsync.jsonl', file=True)
        require(report.stat().st_size > 0, 'Missing VSync sample')
        receipt['vsync_log_sha256'] = digest(report)
    terminal = receipt['terminal']
    end = terminal['end_frame_exclusive']
    require(terminal['code'] == 0 and terminal['all_ages'] is True and 0 <= terminal['start_frame'] < end
            and isinstance(terminal['segments'], list), 'Invalid terminal, chapter range or rating')
    require(not re.search(r'(?:SCRIPT ERROR|ERROR):', (out / 'engine.log').read_text('utf8', errors='replace')),
            'Godot errors')
    require(receipt['release_assets'] == assets() and digest(game / pck.name) == pin, 'Runtime data drift')
    require(capture_path(out, receipt) == movie, 'Unexpected master path')
    require(movie.stat().st_size <= job['max_bytes'], 'Final media over byte limit')
    receipt.update(media=check_media(movie, end), capture_bytes=movie.stat().st_size, capture_sha256=digest(movie),
                   timeline_sha256=digest(out / 'timeline.jsonl'), terminal_sha256=digest(out / 'terminal.json'),
                   desktop_sha256=digest(out / 'desktop.json'))
    if job.get('checkpoint_at'):
        require(terminal.get('checkpoint_written'), 'Required checkpoint not written')
    if terminal.get('checkpoint_written'):
        receipt['checkpoint_files'] = checkpoint_files(profile, terminal['checkpoint_key'])


# Four former slot continuations now enter through the preceding chapter.
# Only the new chapter jobs import the route owner's canonical validator.
CLEARED_IDS = {'common-170-alt-472', 'common-189', 'common-232-alt-585', 'common-028-alt-193'}
CLEARED_MODULE = src.parent / 'routes/cleared.py'


def cleared_validator(assigned, receipt):
    ident = assigned['job_id']
    chapter = assigned['entry']['kind'] == 'chapter'
    if 'cleared_cut' not in assigned and not (chapter and ident in CLEARED_IDS):
        return None
    require(chapter and assigned.get('id') == ident and ident in CLEARED_IDS
            and assigned.get('cleared_cut') == 'ab24b7941c64-r01', 'Invalid cleared-cut assignment')
    import runpy
    module = workspace_path(CLEARED_MODULE, file=True)
    version = digest(module)

    # make_jobs imports route helpers lazily during the post-capture callback.
    # Scope imports to the two route calls, never to the actual recording.
    def with_routes(function, *args):
        previous = sys.path.copy()
        sys.path.insert(0, str(src.parent / 'routes'))
        try:
            return function(*args)
        finally:
            sys.path[:] = previous

    route = with_routes(runpy.run_path, str(module))
    require(set(route['CUTS']) == CLEARED_IDS and digest(module) == version, 'Cleared validator drift')
    receipt.update(cleared_cut=assigned['cleared_cut'], cleared_validator_sha256=version)

    def check(out, assignment, timeline_sha256):
        return with_routes(route['validate_assignment'], out, assignment, timeline_sha256)

    return check


STALE_215 = 'cfbc99dd5aa4a1f5de533bea15f6d5c169c83e78200133fb3a1ba5c9df238553'
FIRST_215 = JOBS / 'production/takes/common-215-234-1-7b2bec6d80'


def stale_215_retry(out, assigned, original):
    # Only the frozen legacy coordinator's new attempt. Never open the active take for writing.
    if (assigned.get('job_id') != 'common-215-234-1' or 'required_line_steps' in assigned
            or out.parent != FIRST_215.parent or out == FIRST_215
            or not re.fullmatch(r'common-215-234-1-[0-9a-f]{10}', out.name)
            or hashlib.sha256(original).hexdigest() != STALE_215):
        return False
    try:
        if json.loads(workspace_path(FIRST_215 / 'assignment.json', file=True).read_bytes()) != assigned:
            return False
        if digest(workspace_path(FIRST_215 / 'invocation.json', file=True)) != (
                '2454211c2faebbd21a714c5e6354eaa5e17b0811ec5e4e7d5e3af8d37726dc77'):
            return False
        with workspace_path(FIRST_215 / 'timeline.jsonl', file=True).open('rb') as stream:
            start = json.loads(stream.readline(4096))
        if start.get('event') != 'start' or start.get('process_id') != 31164:
            return False
        data = media / 'formal_data'
        scene = workspace_path(data / '执行稿/r07/scenes/OT-ac60c0fa6a4807bdab89.json', file=True).read_bytes()
        patch = workspace_path(data / 'manuscript-r01/supplement.json', file=True).read_bytes()
        if (hashlib.sha256(scene).hexdigest() != 'a7285b223664e578c9da7bf08c4d84b389b2f0a92c640856da63a9301ac31f70'
                or hashlib.sha256(patch).hexdigest() != '5934f62cdd1e7c52a0189db8eccf203081256ede673eefc73ed7837f7b20e2e2'):
            return False
        raw = json.loads(scene)
        groups = json.loads(patch)['scenes']['s03_23a.sob']['before']
        extra = [(g['anchor'], a['id']) for g in groups for a in g['actions'] if a['kind'] == 'line']
        return (sum(step['kind'] == 'line' for step in raw['steps']) ==
                assigned['required_completed_lines']['OT:s03_23a.sob'] == 25
                and extra == [('line-26', 'ot.source.line:s03_23a.sob:1420'),
                              ('line-66', 'ot.source.line:s03_23a.sob:3260')])
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, AttributeError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--job', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(args.job.is_absolute(), 'Absolute job path required')
    original = workspace_path(args.job, file=True).read_bytes()
    assigned = json.loads(original)
    validate_job(assigned)
    out = output_path(args.out)
    managed = os.environ.get('WINGLESS_CAPTURE_MANAGED') == '1'
    volume = os.getenv('WINGLESS_CAPTURE_MEDIA_VOLUME', 'X')
    movie = planned_path(out, volume)
    claim(out, assigned, managed)
    receipt = dict(started_utc=utc(), job_id=assigned['job_id'], capture_volume=volume, capture_path=str(movie))
    try:
        job = effective_job(assigned, volume)
        save(out / 'job.json', job)
        if stale_215_retry(out, assigned, original):
            receipt.update(rejected_before_launch=True, assignment_sha256=STALE_215, prior_take=FIRST_215.name,
                           reason='obsolete_215_line_plan', expected_line_count=27, assigned_line_count=25)
            raise ValueError('Superseded common-215 plan: use the corrected 27-step required_line_steps assignment')
        if job.get('defer_handoff') and not (out / 'capture-review.json').exists():
            save(out / 'capture-review.json', dict(status='awaiting-author-signed-handoff', owner='acceptance',
                 scope='fixed job requests explicit review', blocks_auto_adoption_only=True))
        validate_cut = cleared_validator(assigned, receipt)
        capture(out, job, managed, receipt)
        if validate_cut is not None:
            validate_cut(out, assigned, receipt['timeline_sha256'])
            receipt['cleared_cut_verified'] = True
        receipt['status'] = 'recorded_review_pending'
    except Exception as exc:
        receipt.update(status='retry_or_review', error=f'{type(exc).__name__}: {exc}')
    receipt['ended_utc'] = utc()
    save(out / 'receipt.tmp', receipt)
    (out / 'receipt.tmp').rename(out / 'receipt.json')
    print(json.dumps(dict(path=str(out), status=receipt['status'], error=receipt.get('error')), ensure_ascii=False),
          flush=True)
    return 0 if receipt['status'] == 'recorded_review_pending' else 3


if __name__ == '__main__':
    raise SystemExit(main())
