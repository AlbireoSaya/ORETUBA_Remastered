"""Optional offline Theora fallback for a verified local beta1 runtime. No downloads."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import portable_data


def probe(ffprobe, path):
    info = subprocess.check_output([
        ffprobe, '-v', 'error', '-protocol_whitelist', 'file', '-show_entries',
        'format=duration:stream=codec_type,width,height', '-of', 'json', str(path)])
    meta = json.loads(info)
    video = next(v for v in meta['streams'] if v['codec_type'] == 'video')
    return (video['width'], video['height'], any(s['codec_type'] == 'audio' for s in meta['streams']),
            float(meta['format']['duration']))


def convert(ffmpeg, ffprobe, source, target):
    original = probe(ffprobe, source)
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ffmpeg, '-nostdin', '-v', 'error', '-n', '-protocol_whitelist', 'file',
                    '-i', str(source), '-map', '0:v:0', '-map', '0:a:0?', '-map_metadata', '-1',
                    '-c:v', 'libtheora', '-q:v', '8', '-pix_fmt', 'yuv420p',
                    '-c:a', 'libvorbis', '-q:a', '6', '-f', 'ogg', str(target)], check=True)
    result = probe(ffprobe, target)
    if result[:3] != original[:3] or abs(result[-1] - original[-1]) > .20:
        raise ValueError('Unexpected converted video geometry, audio or duration ' + str(target))
    size = target.stat().st_size
    if not 0 < size <= portable_data.VOLUME_LIMIT:
        raise ValueError('Theora output does not fit in a portable volume ' + str(target))
    with target.open('rb') as f:
        return [size, hashlib.file_digest(f, 'sha256').hexdigest()]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True, help='A new directory outside the original installation')
    p.add_argument('--ffmpeg', default='ffmpeg')
    p.add_argument('--ffprobe', default='ffprobe')
    args = p.parse_args()
    source, out = args.runtime.resolve(), args.output.resolve()
    if out.is_relative_to(source) or out.exists():
        p.error('choose a new folder separate from the installation')
    rows, _ = portable_data.inventory()
    paths = {}
    for name, (length, digest) in rows.items():
        if not name.endswith('.mp4'):
            continue
        path = portable_data.checked_source(source, name, length)
        with path.open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != digest:
                raise ValueError('unexpected video ' + name)
        paths[name] = path
    out.mkdir(parents=True)
    extra = {}
    for name, path in sorted(paths.items()):
        relative = name[:-4] + '.ogv'
        extra[relative] = convert(args.ffmpeg, args.ffprobe, path, out / relative)
        print(relative, extra[relative][0], flush=True)
    portable_data.make_plan(rows | extra)
    (out / 'companions.json').write_text(json.dumps(extra, indent=2, sort_keys=True) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
