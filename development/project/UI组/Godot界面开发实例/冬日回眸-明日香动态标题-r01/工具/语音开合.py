"""从单条本地干声生成校服试演使用的 PCM WAV 和 Godot 口型采样表。"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import wave

import numpy as np

RATE, HZ = 44100, 100
STEP = RATE // HZ


def aperture(pcm):
    """以 40 ms Hann 窗测人声能量，每 10 ms 输出一个开度。"""
    half = STEP * 2
    x = pcm.astype(np.float64) / 32768
    pad = (half, half + 1 + (-len(x)) % STEP)
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, pad), 2 * half + 1)[::STEP]
    w = np.hanning(frames.shape[1])
    freq = np.fft.rfftfreq(len(w), 1 / RATE)
    power = np.abs(np.fft.rfft(frames * w)) ** 2 * (2 / (len(w) * np.sum(w * w)))

    def band(low, high):
        return power[:, (freq >= low) & (freq < high)].sum(axis=1)

    # 元音低频占比高。弱化齿擦音与气声造成的大幅开口。
    low, mid, air = band(125, 1150), band(1150, 4000), band(4000, 10000)
    db = 10 * np.log10(np.maximum(low + .35 * mid + .055 * air, 1e-12))
    gate = np.clip((db + 38) / 10, 0., 1.)
    active = db[db > -38]
    if not active.size:
        return np.zeros_like(db)
    ref = np.percentile(active, 98)
    amplitude = 10 ** ((db - ref) / 20)
    voiced = np.sqrt(low / (low + mid + air + 1e-12))
    target = np.clip((.16 + .84 * amplitude ** .71) * gate * (.65 + .35 * voiced), 0., 1.)
    # 稍快张口、稍慢收口，在无声段回到精确的 0。
    weight = np.array([1, 3, 7, 12, 14, 12, 8, 5, 3, 1], dtype=float)
    lip = np.convolve(target, weight / weight.sum(), mode="full")[4:4 + len(target)]
    lip[0] = lip[-1] = 0.
    return np.where(lip < .035, 0., np.round(lip, 4))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path, help="本地单句人声文件")
    ap.add_argument("--out", type=Path, required=True, help="输出目录，已有同名文件时停止")
    ap.add_argument("--start", type=float, default=.74, help="起点秒数，默认 0.74")
    ap.add_argument("--duration", type=float, default=12.5, help="总秒数，默认 12.5")
    args = ap.parse_args()
    wav = args.out / "asuka.wav"
    gd = args.out / "asuka_curve.gd"
    if wav.exists() or gd.exists():
        ap.error("输出文件已存在，请指定新目录。")
    if not args.source.is_file():
        ap.error("找不到本地音频文件。")
    if not (math.isfinite(args.duration) and 0 <= args.start < args.duration):
        ap.error("需要 0 ≤ 起点 < 总时长。")
    start, count = round(RATE * args.start), round(RATE * args.duration)
    raw = subprocess.check_output([
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file,pipe",
        "-i", str(args.source.resolve()), "-map", "0:a:0", "-ac", "1", "-ar", str(RATE),
        "-f", "f32le", "pipe:1",
    ])
    source = np.frombuffer(raw, dtype="<f4").astype(np.float64)
    if not source.size or not np.isfinite(source).all() or start + source.size > count:
        ap.error("音频无效或总时长不足以容纳整句，未截断音频。")
    gain = 32767 / max(32767, 32768 * float(np.max(np.abs(source))))
    pcm = np.zeros(count, dtype="<i2")
    pcm[start:start + source.size] = np.rint(source * gain * 32768)
    levels = aperture(pcm)
    rows = ["    " + ", ".join(f"{x:.4f}" for x in levels[i:i + 12]) + ","
            for i in range(0, len(levels), 12)]
    script = ["extends RefCounted", "", f"const HZ := {HZ}", "const VALUES := [", *rows, "]", ""]
    args.out.mkdir(parents=True, exist_ok=True)
    with wav.open("xb") as f, wave.open(f, "wb") as stream:
        stream.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        stream.writeframes(pcm.tobytes())
    with gd.open("xb") as f:
        f.write("\n".join(script).encode("utf-8"))
    print(json.dumps(dict(rate=RATE, frames=count, start=start, source_frames=source.size,
                          gain=gain, samples=len(levels), active=int(np.count_nonzero(levels)),
                          sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                  for p in (args.source, wav, gd)}), indent=2))


if __name__ == "__main__":
    main()
