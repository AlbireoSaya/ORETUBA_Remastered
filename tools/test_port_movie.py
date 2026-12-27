"""Exercise the movie controller with synthetic colors and optional channel markers."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import movie_companions
import pack


def audio_tail(path, *, continuous=False):
    # 48 kHz. The two trailing pulses extend beyond the last picture.
    # The long test also has 12 timing pulses and a 5.55 s reference level.
    end = 278400 if continuous else 48000
    left = '+'.join(f'between(n,{i},{i + 2399})' for i in range(12000, end if continuous else 14400, 24000))
    right = (('between(n,4800,271199)+' if continuous else '') +
             f'between(n,{end + 1920},{end + 4319})+between(n,{end + 7872},{end + 10303})')
    markers = f"aevalsrc='0.4*({left})|0.4*({right})':s=48000,atrim=end_sample={end + 10304}"
    subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i',
                    f'color=blue:s=160x96:r=30:d={end / 48000:g}', '-f', 'lavfi', '-i', markers,
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-threads', '1',
                    '-c:a', 'aac', '-b:a', '160k', '-movie_timescale', '48000',
                    '-video_track_timescale', '48000', str(path)], check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--linux', type=Path, required=True, help='unpacked x86_64 Linux player directory')
    p.add_argument('--godot', default='godot')
    p.add_argument('--check-audio-tail', action='store_true',
                   help='Require the locally patched FFmpeg extension to drain audio at EOF')
    p.add_argument('--measure-audio-continuity', action='store_true',
                   help='Also measure gaps and pulse spacing under the Dummy mixer at 60, 24 and 15 FPS')
    args = p.parse_args()
    tools = Path(__file__).resolve().parent
    base = args.linux.resolve()
    with tempfile.TemporaryDirectory(prefix='wingless-film-') as work:
        root = Path(work)
        env = dict(os.environ, HOME=work, XDG_DATA_HOME=str(root / 'data'),
                   XDG_CACHE_HOME=str(root / 'cache'), XDG_CONFIG_HOME=str(root / 'config'))
        path = root / '合成视频.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i',
                        'testsrc2=size=160x96:rate=24:duration=1.25', '-an', '-c:v', 'libx264',
                        '-threads', '2', '-pix_fmt', 'yuv420p', str(path)], check=True)
        ogg = path.with_suffix('.ogv')
        row = movie_companions.convert('ffmpeg', 'ffprobe', path, ogg)
        tail = root / 'tail.mp4'
        extra = []
        if args.check_audio_tail or args.measure_audio_continuity:
            audio_tail(tail)
            extra.append(tail)
        if args.measure_audio_continuity:
            reference = root / 'continuous.mp4'
            audio_tail(reference, continuous=True)
            extra.append(reference)
        members = pack.read((base / 'Wingless.pck').read_bytes())
        for lib in base.glob('lib*.so*'):
            shutil.copyfile(lib, root / lib.name)
        for decoder in ['FFmpegVideoStream', 'VideoStreamTheora']:
            if decoder == 'VideoStreamTheora':
                members['ports/portable_movies.json'] = json.dumps({ogg.name: row}, ensure_ascii=False).encode()
            archive = root / 'movie-test.pck'
            archive.write_bytes(pack.encode(members))
            result = subprocess.run([args.godot, '--headless', '--audio-driver', 'Dummy', '--max-fps', '60',
                '--main-pack', str(archive), '--script', tools/'test_port_movie.gd', '--',
                '--formal-data-root=' + str(root/'formal_data'), path, decoder,
                *(extra if decoder == 'FFmpegVideoStream' else [])],
                env=env, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=65)
            if result.returncode or 'ERROR:' in result.stdout or 'PASS ' not in result.stdout:
                raise ValueError(f'{decoder} exited {result.returncode}\n{result.stdout}')
            for line in result.stdout.splitlines():
                if line.startswith(('PASS ', 'Audio tail ', 'Audio continuity ')):
                    print(line)


if __name__ == '__main__':
    main()
