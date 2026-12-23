"""Offline only. Decode isolated native clips on X, never play or copy audio."""
import hashlib
import math
import os
from pathlib import Path
import struct
import subprocess
import wave
from io import BytesIO

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
STAGE = ROOT / '临时/Wingless-FullMotion-20261219/formal/voice'
DATA = ROOT / '成品/我们没有翅膀 重制版/formal_data'
FFMPEG = ROOT / '临时/全年龄正式分章录制-20261211/发行/工具/ffmpeg-9.1-essentials_build/bin/ffmpeg.exe'
RATE, HZ = 16000, 50
HOP, SIZE = 160, 640
WINDOW = np.hanning(SIZE)
FREQ = np.fft.rfftfreq(SIZE, 1 / RATE)
WEIGHT = np.array([1, 3, 7, 12, 14, 12, 8, 5, 3, 1], dtype=np.float64)
WEIGHT /= WEIGHT.sum()


def require(test, reason):
    if not test:
        raise ValueError(str(reason))


def inspect(path):
    p = path.resolve(strict=True)
    require(p.is_relative_to(DATA) and p.suffix in ('.wav', '.ogg'), path)
    raw = p.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == p.stem, 'unexpected bytes ' + p.stem)
    if p.suffix == '.ogg':
        head = raw.index(b'\x01vorbis')
        tail = raw.rindex(b'OggS')
        require(raw.startswith(b'OggS') and raw[tail + 5] & 4, p.stem)
        channels = raw[head + 11]
        rate = struct.unpack_from('<I', raw, head + 12)[0]
        frames = struct.unpack_from('<Q', raw, tail + 6)[0]
    else:
        with wave.open(BytesIO(raw), 'rb') as f:
            rate, channels, frames = f.getframerate(), f.getnchannels(), f.getnframes()
    require(8000 <= rate <= 96000 and 1 <= channels <= 2 and 0 < frames <= 180 * rate, p.stem)
    return (frames * RATE + rate - 1) // rate


def decode(paths):
    """Each clip has its own input, resampler and output span, no carry between clips."""
    require(1 <= len(paths) <= 64 and ROOT.drive.upper() == 'X:', 'invalid work scope')
    sizes = [inspect(p) for p in paths]
    args = [str(FFMPEG), '-nostdin', '-hide_banner', '-v', 'error', '-xerror',
            '-filter_complex_threads', '1', '-filter_threads', '1']
    graph = []
    for i, (p, n) in enumerate(zip(paths, sizes)):
        args += ['-threads', '1', '-protocol_whitelist', 'file', '-i', os.path.relpath(p, STAGE)]
        graph.append(f'[{i}:a:0]aresample={RATE},aformat=sample_fmts=flt:channel_layouts=mono,'
                     f'apad=whole_len={n},atrim=end_sample={n},asetpts=N/SR/TB[c{i}]')
    graph.append(''.join(f'[c{i}]' for i in range(len(paths))) +
                 f'concat=n={len(paths)}:v=0:a=1[out]')
    args += ['-filter_complex', ';'.join(graph), '-map', '[out]', '-f', 'f32le', 'pipe:1']
    env = dict(os.environ, TEMP=str(STAGE), TMP=str(STAGE), TMPDIR=str(STAGE))
    env.pop('FFREPORT', None)
    raw = subprocess.check_output(args, env=env, cwd=STAGE, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW | subprocess.IDLE_PRIORITY_CLASS)
    pcm = np.frombuffer(raw, '<f4')
    require(len(pcm) == sum(sizes) and np.isfinite(pcm).all(), 'batch duration or decode')
    return np.split(pcm, np.cumsum(sizes)[:-1])


def curve(x):
    # 40 ms Hann, 10 ms analysis hop. Low vowels dominate fricatives.
    pad = (SIZE // 2, SIZE // 2 + (-len(x)) % HOP)
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, pad), SIZE)[::HOP]
    power = np.abs(np.fft.rfft(frames * WINDOW)) ** 2 * (2 / (SIZE * np.sum(WINDOW ** 2)))
    def band(a, b):
        return power[:, (FREQ >= a) & (FREQ < b)].sum(axis=1)
    low, mid, air = band(125, 1150), band(1150, 4000), band(4000, 8000)
    db = 10 * np.log10(np.maximum(low + .35 * mid + .055 * air, 1e-12))
    active = db[db > -38]
    n = math.ceil(len(x) * HZ / RATE) + 1
    data = np.zeros(n + (n % 2), dtype=np.uint8)
    if active.size:
        gate = np.clip((db + 38) / 10, 0., 1.)
        intensity = 10 ** ((db - np.percentile(active, 98)) / 20)
        vowel = np.sqrt(low / (low + mid + air + 1e-12))
        target = np.clip((.16 + .84 * intensity ** .71) * gate * (.65 + .35 * vowel), 0., 1.)
        lip = np.convolve(target, WEIGHT, mode='full')[4:4 + len(target)]
        data[1:n-1] = np.rint(15 * lip[2:2*(n-1):2]).astype(np.uint8)
    return (data[::2] | (data[1::2] << 4)).tobytes()


def unpack(data):
    raw = np.frombuffer(data, 'u1')
    return np.column_stack((raw & 15, raw >> 4)).ravel()
