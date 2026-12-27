"""Prepare only the MP4 replacements and movie checks for the offline Android APK.

Call convert() on the Android build's own copies of members and inventory after
verification and before GDScript compression. No network access or source edits.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


WINDOWS = os.name == 'nt'
LOGO = 'Navel.mp4'
MOVIE_COUNT = 13
AUDIO_KBPS = 128
BRIDGE = 'ports/android_movie.gd'
TEMPLATE = Path(__file__).with_name('ports') / 'android_movie.gd'
CHECK = 'preload("res://ports/android_movie.gd")'
# Keep the original logical path, source identity, source size and the 1080p
# catalog contract. Only the byte check and actual decoder geometry change.
PATCHES = {
    'formal/prelude_main_movieplay.gd': (
        ('FileAccess.get_size(path) == VIDEO_BYTES and FileAccess.get_sha256(path) == VIDEO_SHA',
         CHECK + '.preflight(path, VIDEO_SHA, VIDEO_BYTES)'),
        ('reply.get("raster_width") != 1920 or reply.get("raster_height") != 1080',
         'not ' + CHECK + '.matches_raster(VIDEO_SHA, reply.get("raster_width"), reply.get("raster_height"))'),
    ),
    'formal/ui/ending/film.gd': (
        ('FileAccess.get_sha256(movie_path)==entry.sha', CHECK + '.preflight(movie_path, entry.sha)'),
    ),
    # Hash once per playback attempt, directly before entering the decoder.
    # A corrupt file must still produce the ending player's wrong_movie status.
    'formal/presentation_movie.gd': (
        ('\tvar stream := _open_video_stream(path)',
         '\tif not ' + CHECK + '.verified_file(path, path.get_file().get_basename()):\n'
         '\t\treturn {"ok": false, "status": "wrong_movie", "did_attempt_open": true, '
         '"did_start": false, "released": true}\n\tvar stream := _open_video_stream(path)'),
    ),
}


def _patch(members):
    if BRIDGE in members or 'ports/portable_movies.json' in members:
        raise ValueError('Expected a fresh Android build without companion movies')
    changes = {}
    for name, pairs in PATCHES.items():
        body = members.get(name, b'').decode('utf-8')
        for old, new in pairs:
            if body.count(old) != 1:
                raise ValueError('Unexpected Android movie script ' + name)
            body = body.replace(old, new)
        changes[name] = body.encode('utf-8')
    template = TEMPLATE.read_text(encoding='utf-8')
    if template.count('const FILMS := {}') != 1:
        raise ValueError('Unexpected Android movie template')
    return changes, template


def _pin(path):
    with path.open('rb') as handle:
        return [path.stat().st_size, hashlib.file_digest(handle, 'sha256').hexdigest()]


def _probe(path):
    data = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-protocol_whitelist', 'file', '-show_entries',
        'format=duration:stream=codec_type,codec_name,width,height,pix_fmt,nb_frames,'
        'duration,start_time,channels,sample_rate,bit_rate:stream_side_data=rotation',
        '-of', 'json', path.name], cwd=path.parent))
    streams = data['streams']
    video = [s for s in streams if s['codec_type'] == 'video']
    if len(video) != 1 or any(s['codec_type'] not in ('video', 'audio', 'subtitle') for s in streams):
        raise ValueError('Unexpected MP4 tracks in ' + str(path))
    if any(s.get('rotation', 0) for s in video[0].get('side_data_list', [])):
        raise ValueError('Unexpected rotated MP4 in ' + str(path))
    duration = float(data['format']['duration'])
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError('Invalid MP4 duration in ' + str(path))
    return duration, streams, video[0]


def _check_options(max_height, copy_audio):
    if type(max_height) is not int or max_height not in (720, 1080):
        raise ValueError('Expected a maximum height of 720 or 1080')
    if type(copy_audio) is not bool:
        raise ValueError('Expected a boolean copy_audio option')


def _geometry(video, *, max_height=720):
    """Largest exact even raster that fits the original and the 16:9 limit."""
    _check_options(max_height, False)
    width, height = video['width'], video['height']
    if min(width, height) < 2:
        raise ValueError('Invalid video dimensions')
    divisor = math.gcd(width, height)
    x, y = width // divisor, height // divisor
    factor = min(divisor, (max_height * 16 // 9) // x, max_height // y)
    factor -= factor % 2
    if not factor:
        raise ValueError('No exact 4:2:0 size for this aspect ratio')
    return x * factor, y * factor


def _timestamps(path):
    # Compare presentation order, independent of the encoder's B-frame order.
    data = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-protocol_whitelist', 'file', '-select_streams', 'v:0',
        '-show_entries', 'packet=pts_time', '-of', 'json', path.name], cwd=path.parent))
    return sorted(float(packet['pts_time']) for packet in data['packets'])


def _audio_digest(path, index):
    """Hash the ordered, fixed-size AAC packet hashes with bounded memory."""
    command = [
        'ffprobe', '-v', 'error', '-protocol_whitelist', 'file', '-select_streams', f'a:{index}',
        '-show_entries', 'packet=data_hash', '-show_data_hash', 'sha256', '-of', 'default=nw=1',
        path.name,
    ]
    digest = hashlib.sha256()
    count = 0
    with subprocess.Popen(command, cwd=path.parent, stdout=subprocess.PIPE) as process:
        for line in process.stdout:
            packet = line.strip()
            if not re.fullmatch(rb'data_hash=SHA256:[0-9a-f]{64}', packet):
                raise ValueError('Invalid AAC packet hash in ' + str(path))
            digest.update(packet)
            count += 1
        if process.wait():
            raise subprocess.CalledProcessError(process.returncode, command)
    if not count:
        raise ValueError('Missing AAC packets in ' + str(path))
    return count, digest.digest()


def _validate(original, converted, *, max_height=720):
    before, old_tracks, old_video = original
    after, tracks, video = converted
    if abs(after - before) > 0.10:
        raise ValueError('MP4 duration changed')
    if (video['codec_name'] != 'h264' or video['pix_fmt'] != 'yuv420p'
            or (video['width'], video['height']) != _geometry(old_video, max_height=max_height)
            or int(video.get('nb_frames', 0)) < 1 or video.get('nb_frames') != old_video.get('nb_frames')):
        raise ValueError('Unexpected MP4 geometry, video codec or frame count')
    if len(old_tracks) != len(tracks):
        raise ValueError('MP4 track count changed')
    for old, new in zip(old_tracks, tracks):
        kind = old['codec_type']
        if new['codec_type'] != kind:
            raise ValueError('MP4 track order changed')
        if kind == 'audio' and (new['codec_name'] != 'aac' or new['channels'] != old['channels']
                                or new['sample_rate'] != old['sample_rate']):
            raise ValueError('Unexpected MP4 audio stream')
        if kind == 'subtitle' and new['codec_name'] != old['codec_name']:
            raise ValueError('Unexpected MP4 subtitle stream')
        for field in ('duration', 'start_time'):
            if field in old and (field not in new or not math.isclose(
                    float(new[field]), float(old[field]), abs_tol=0.06)):
                raise ValueError('Unexpected MP4 track ' + field)


def _encode(source, target, original, video_kbps, *, max_height=720, copy_audio=False):
    _check_options(max_height, copy_audio)
    width, height = _geometry(original[2], max_height=max_height)
    audio = [s for s in original[1] if s['codec_type'] == 'audio']
    if copy_audio and any(s['codec_name'] != 'aac' for s in audio):
        raise ValueError('Expected AAC audio for stream copy in ' + str(source))
    audio_args = (['-c:a', 'copy'] if copy_audio else
                  ['-c:a', 'aac', '-b:a', f'{AUDIO_KBPS}k', '-threads:a', '1'])
    # Work one folder below the private clip folder. Only safe, ordinary
    # source paths are passed as absolute arguments to Windows builds.
    src = '../' + source.name if source.parent == target.parent else str(source)
    common = [
        'ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-n', '-protocol_whitelist', 'file',
        '-copyts', '-threads', '2', '-filter_threads', '1', '-i', src,
    ]
    # Retain VFR timestamps and the whole soundtrack, including audio tails.
    # Both passes have a private working directory for x264 analysis files.
    video = [
        '-vf', f'scale={width}:{height}:flags=lanczos', '-pix_fmt', 'yuv420p',
        '-c:v', 'libx264', '-threads:v', '2', '-preset', 'slow' if max_height == 1080 else 'medium',
        '-fps_mode:v', 'passthrough', '-enc_time_base:v', '-1',
        '-b:v', f'{video_kbps}k', '-passlogfile:v', 'movie',
    ]
    with tempfile.TemporaryDirectory(dir=target.parent) as work:
        # x264 appends the output stream index to its stats file. Keep the
        # same ordering even when an audio track comes before the video.
        subprocess.run(common + ['-map', '0', *video, '-pass:v', '1', '-c:a', 'copy',
                       '-c:s', 'copy', '-f', 'null', '-'],
                       cwd=work, check=True)
        subprocess.run(common + ['-map', '0', *video, '-pass:v', '2', '-c:s', 'copy',
                       *audio_args,
                       '-map_metadata', '-1', '-movflags', '+faststart', '-f', 'mp4', '../' + target.name],
                       cwd=work, check=True)
    result = _probe(target)
    _validate(original, result, max_height=max_height)
    before, after = _timestamps(source), _timestamps(target)
    if len(before) != len(after) or not before or any(
            not math.isclose(a, b, abs_tol=0.001) for a, b in zip(before, after)):
        raise ValueError('MP4 presentation timestamps changed in ' + str(source))
    if copy_audio:
        for index in range(len(audio)):
            if _audio_digest(source, index) != _audio_digest(target, index):
                raise ValueError(f'AAC packet sequence changed in {source} track {index}')
    return result[2]


def _long_path(path, reserve=0):
    # MAX_PATH counts UTF-16 code units, including the trailing NUL.
    return WINDOWS and len(str(path).encode('utf-16-le')) // 2 + reserve >= 260


def _convert_clip(path, staged, expected, video_kbps, *, max_height=720, copy_audio=False):
    _check_options(max_height, copy_audio)
    # Give the encoder and its two-pass logs a short private working path.
    # Windows FFmpeg builds differ in how they handle Unicode argv. Supply
    # the original through an ASCII relative filename when necessary. Only
    # one such copy is live, even with a complete installation.
    base = None if _long_path(staged.parent, 48) else staged.parent
    with tempfile.TemporaryDirectory(prefix='wl-', dir=base) as work:
        clip = Path(work)
        if WINDOWS and (not str(path).isascii() or _long_path(path)):
            local = clip / 'input.mp4'
            shutil.copyfile(path, local)
            if _pin(local) != expected:
                raise ValueError('Mismatched local movie copy ' + str(path))
            path = local
        target = clip / 'output.mp4'
        meta = _probe(path)
        if copy_audio:
            picture = meta[2]
            if (picture['codec_name'] == 'h264' and picture['pix_fmt'] == 'yuv420p'
                    and 0 < int(picture.get('bit_rate', 0)) <= video_kbps * 1000
                    and (picture['width'], picture['height']) == _geometry(picture, max_height=max_height)):
                # Decode before accepting the original. Container metadata
                # alone cannot establish that the clip is readable to EOF.
                _validate(meta, meta, max_height=max_height)
                subprocess.run([
                    'ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-protocol_whitelist', 'file',
                    '-threads', '2', '-filter_threads', '1', '-i', path.name,
                    '-map', '0:v', '-map', '0:a?', '-f', 'null', '-',
                ], cwd=path.parent, check=True)
                return None, picture
        video = _encode(path, target, meta, video_kbps, max_height=max_height, copy_audio=copy_audio)
        if target.stat().st_size >= expected[0]:
            return None, meta[2]
        shutil.move(target, staged)
        return _pin(staged), video


def convert(source: Path, output: Path, members: dict[str, bytes], files: dict[str, list],
            *, video_kbps: int = 2000, max_height: int = 720, copy_audio: bool = False) -> dict:
    """Publish a sparse overlay. The caller merges unchanged files from source."""
    if type(video_kbps) is not int or video_kbps <= 0:
        raise ValueError('Expected a positive integer video bitrate in kbps')
    _check_options(max_height, copy_audio)
    source, output = source.resolve(strict=True), output.resolve()
    if output.is_relative_to(source):
        raise ValueError('Place Android movie replacements outside the source installation')
    names = sorted(name for name in files if name.endswith('.mp4') and name != LOGO)
    if len(names) != MOVIE_COUNT or LOGO not in files:
        raise ValueError('Incomplete beta1 MP4 inventory')
    changes, template = _patch(members)
    for name in names:
        size, digest = files[name]
        if (not re.fullmatch('[0-9a-f]{64}', digest)
                or name != f'formal_data/media/{digest[:2]}/{digest}.mp4'
                or type(size) is not int or size <= 0):
            raise ValueError('Invalid movie inventory entry ' + name)
        path = source / name
        if path.resolve() != path or not path.is_file() or _pin(path) != files[name]:
            raise ValueError('Unexpected source movie ' + name)
        dest = output / name
        if dest.resolve() != dest or dest.exists() or dest.is_symlink():
            raise ValueError('Expected a new movie destination ' + name)

    before = files[LOGO][0] + sum(files[name][0] for name in names)
    output.mkdir(parents=True, exist_ok=True)
    replacements = {}
    films = {}
    with tempfile.TemporaryDirectory(prefix='movies-', dir=output) as stage:
        for name in names:
            size, digest = files[name]
            target = Path(stage) / (digest + '.mp4')
            row, video = _convert_clip(source / name, target, files[name], video_kbps,
                                       max_height=max_height, copy_audio=copy_audio)
            if row is not None:
                replacements[name] = row
            films[digest] = [size, *(row or files[name]), video['width'], video['height']]
        changes[BRIDGE] = template.replace(
            'const FILMS := {}', 'const FILMS := ' + json.dumps(films, sort_keys=True)).encode('utf-8')
        for name in replacements:
            dest = output / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            (Path(stage) / dest.name).rename(dest)

    saved = sum(files[key][0] - row[0] for key, row in replacements.items())
    members.update(changes)
    files.update(replacements)
    return dict(count=len(names), converted=len(replacements), kept=len(names) - len(replacements),
                before=before, after=before - saved, saved=saved, video_kbps=video_kbps,
                audio_kbps=None if copy_audio else AUDIO_KBPS, max_height=max_height, copy_audio=copy_audio)
