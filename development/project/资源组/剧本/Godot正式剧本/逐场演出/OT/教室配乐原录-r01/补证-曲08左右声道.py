"""只读复算 OT 教室 +32276 的五个不重叠短窗，使用左右声道之差。"""
from pathlib import Path
import json
import hashlib
import subprocess
import numpy as np


def side(path):
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-ac", "2",
           "-ar", "8000", "-f", "f32le", "pipe:1"]
    samples = np.frombuffer(subprocess.check_output(cmd), dtype="<f4").reshape(-1, 2)
    return samples[:, 0] - samples[:, 1]


def peak(signal, sample):
    y = sample.astype(float)
    x = signal.astype(float)
    y -= y.mean()
    n = len(y)
    fft = 1 << (len(x)+n-2).bit_length()
    dots = np.fft.irfft(np.fft.rfft(x,fft)*np.fft.rfft(y[::-1],fft),fft)[n-1:len(x)]
    sums = np.r_[0.,x.cumsum()]
    powers = np.r_[0.,(x*x).cumsum()]
    var = powers[n:]-powers[:-n]-(sums[n:]-sums[:-n])**2/n
    cor = dots / np.sqrt(np.maximum(var,1e-8)*np.dot(y,y))
    j = int(cor.argmax())
    best = cor[j]
    cor[max(0,j-800):j+801] = -1
    return j, float(best), float(cor.max())


record = Path(__file__).resolve().parent / "教室配乐原录.json"
report = json.loads(record.read_text(encoding="utf8"))
root = next(p for p in record.parents if (p/"Galgame.md").is_file())
item = next(r for r in report["events"] if r["pc"] == 32276)["bgm_intro"]
key = item["sha256"]
media = record.parents[5] / "游戏资源库/五源定稿候选/统一取件-r09/objects"
raw = media / key[:2] / (key+".ogg")
movie = root / report["movie"]
for path,digest in ((raw,key),(movie,report["movie_sha256"])):
    with path.open("rb") as f:
        assert hashlib.file_digest(f,"sha256").hexdigest() == digest
mix = side(movie)
source = side(raw)
for offset in (0.12,0.42,0.72,1.02,1.32):
    i = round(offset*8000)
    lo = 710*8000+i
    hi = 745*8000+i+1920
    j,r,alternative = peak(mix[lo:hi],source[i:i+1920])
    print(f"{offset:.2f} {(lo+j-i)/8000:.6f} {r:.4f} {alternative:.4f}")
