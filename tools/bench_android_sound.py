"""Benchmark a local FFmpeg + libvorbis with deterministic nonmusical noise only."""
import argparse
from contextlib import redirect_stderr
from collections import Counter
from unittest.mock import patch
import hashlib
import os
from pathlib import Path
import io
import tempfile
import time

import android_sound as sound
from test_android_sound import fixture, synthetic, FFMPEG


def benchmark(count):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        source = tmp / 'source'
        clips = [(i % 2, synthetic(i + 537, 44100, 1, seconds=3.5 + (i % 13) * .21, quality=4), False)
                 for i in range(count)]
        original, baseline, _ = fixture(source, clips)
        print('files', count, 'audio seconds', round(sum(3.5 + (i % 13) * .21 for i in range(count)), 2),
              'source bytes', sum(n for n, _ in baseline.values()), flush=True)
        del clips
        # Compare the old floating-point PTS expression on the same synthetic clips.
        original_run = sound._Encoders.run
        timing = Counter()

        def old_pts(self, args, src):
            args = [a.replace('asettb=1/sr,asetpts=N', 'asetpts=N/SR/TB') for a in args]
            candidate = original_run(self, args, src)
            diff = sound._inspect(candidate)[2] - sound._inspect(src)[2]
            timing[diff] += 1
            return candidate

        with patch.object(sound._Encoders, 'run', old_pts), redirect_stderr(io.StringIO()):
            prior = sound.convert(source, tmp / 'old', original.copy(), baseline.copy(), workers=2)
        print('old PTS delta histogram', dict(timing), 'kept', prior['reasons'], 'bytes', prior['after'], flush=True)
        identity = None
        for w in (1, 2, 4):
            members, files = original.copy(), baseline.copy()
            start = time.monotonic()
            with redirect_stderr(io.StringIO()):
                report = sound.convert(source, tmp / f'output{w}', members, files, workers=w)
            spent = time.monotonic() - start
            actual = (members, files, report)
            if identity is None:
                identity = actual
                serial = spent
            elif identity != actual:
                raise ValueError('worker counts produced different outputs')
            print(f'workers={w} wall={spent:.3f}s speedup={serial/spent:.2f}x '
                  f'clips/s={count/spent:.2f} kept={report["reasons"]} bytes={report["after"]} '
                  f'digest={hashlib.sha256(members["fast/sound.idx"]).hexdigest()[:12]}', flush=True)
        print('byte-identical inventories and members')
        if Path('/proc/self/fd').is_dir():
            print('open fds after benchmark', len(os.listdir('/proc/self/fd')))

    # Real fallback decisions for short synthetic clips can differ by FFmpeg version.
    with sound._Encoders(FFMPEG) as encoders:
        mono = synthetic(734, 44100, 1, seconds=.55, quality=6)
        small = sound._encode(encoders, mono, sound._inspect(mono)[2], 32)
        tiny = synthetic(743, 48000, 2, seconds=.016, quality=6)
        for src in (mono, small, tiny):
            ch, hz, samples = sound._inspect(src)
            candidate = sound._encode(encoders, src, samples, (40, 128)[ch-1])
            for label, data in [('source', src), ('candidate', candidate)]:
                c, rate, n = sound._inspect(data)
                length = len(sound._split(data)[-1])
                bitrate = length * 8 * rate / (1000 * n)
                print(f'{label} {c} ch {rate}Hz samples={n} bytes={length} kb/s={bitrate:.3f}')
            try:
                sound._candidate(encoders, src, sound._split(src)[-1], None, (40, 128))
            except sound.KeepOriginal as exc:
                print(f'keep original: {exc}')
            else:
                print('accepted')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--count', type=int, default=64)
    benchmark(parser.parse_args().count)
