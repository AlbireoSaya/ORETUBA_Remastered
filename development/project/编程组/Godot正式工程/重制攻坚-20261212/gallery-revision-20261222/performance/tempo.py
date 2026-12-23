"""Read only the shipped audio. Estimate the period of the repeated attacks."""
import hashlib
import json
from pathlib import Path
import subprocess
import numpy as np

ROOT = next(p for p in Path(__file__).resolve().parents if (p/'Galgame.md').is_file())
DATA = ROOT/'成品/我们没有翅膀 重制版/formal_data'
CUES = DATA/'prelude-chapter-finish/prelude-chapter-audio-bindings-r01.json'


def load(ogg):
    key = 'Prelude:BGM.LPK/' + ogg + '.ogg'
    [row] = [r for r in json.loads(CUES.read_bytes())['bindings'] if key in r['source_asset_keys']]
    path = DATA / row['runtime_relative_path']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == row['catalog_byte_sha256']
    cmd = ['ffmpeg', '-hide_banner', '-v', 'error', '-i', str(path),
           '-f', 'f32le', '-ac', '1', '-ar', '16000', 'pipe:1']
    data = subprocess.check_output(cmd, creationflags=subprocess.CREATE_NO_WINDOW)
    return np.frombuffer(data, '<f4')


def attacks(x):
    # Five milliseconds per frame, focus on rising spectral energy.
    windows = np.lib.stride_tricks.sliding_window_view(x,512)[::80]
    bins = np.abs(np.fft.rfft(windows * np.hanning(512), axis=1))
    v = np.maximum(0,np.diff(np.log1p(bins*10),axis=0))
    out = np.array([v[:,a:b].sum(axis=1) for a,b in [(1,6),(6,30),(30,110),(110,243)]])
    return out / np.maximum(out.std(axis=1, keepdims=True),0.001)


def candidates(a, cycle=1):
    # Fundamental peaks, including subdivisions. Do not fold to a preferred BPM.
    y = (a-a.mean(axis=1, keepdims=True))*np.hanning(a.shape[1])
    n = 65536
    rate = np.fft.rfftfreq(n,0.005)*60/cycle
    bass = np.abs(np.fft.rfft(y,n,axis=-1)).sum(axis=0)
    loc = np.flatnonzero((bass>np.roll(bass,1))&(bass>np.roll(bass,-1))&(rate>60)&(rate<225))
    return [(round(float(rate[i]),2),round(float(bass[i]))) for i in sorted(loc,key=lambda i:-bass[i])[:6]]


if __name__ == '__main__':
    for name in ['bgm52','bgm49a','bgm49b']:
        x=load(name)
        a=attacks(x)
        print(name,len(x)/16000,candidates(a),candidates(a,2))
        for stage in [a[:,:3000],a[:,3000:6000],a[:,6000:]]:
            if stage.shape[1]>700:
                print('segment',candidates(stage)[:3],candidates(stage,2)[:3])
