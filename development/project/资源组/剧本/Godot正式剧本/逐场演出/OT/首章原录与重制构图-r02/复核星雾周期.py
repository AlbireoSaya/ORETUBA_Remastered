from pathlib import Path
import json
import runpy
import subprocess

import numpy as np

HERE = Path(__file__).resolve().parent
source = runpy.run_path(str(HERE / "复核双边时标.py"))["M"]

def measure(asset, start):
    crop = "crop=960:720:160:0," if asset == "CAND" else ""
    roi = crop + "scale=80:60:flags=area,crop=56:29:12:11,format=gray"
    raw = subprocess.check_output([str(source["FFMPEG"]), "-v", "error", "-ss", str(start),
                                   "-threads", "2", "-i", str(source[asset]), "-an", "-vf", roi,
                                   "-frames:v", "900", "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1"])
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(900, 29*56).astype(np.float32)
    frames -= frames.mean(axis=0)
    correlation = []
    for lag in range(1,241):
        a,b = frames[lag:], frames[:-lag]
        correlation.append(round(float((a*b).sum()/np.sqrt((a*a).sum()*(b*b).sum())),6))
    peaks = [k for k in range(2,240) if correlation[k-2] < correlation[k-1] >= correlation[k]]
    return {"source":asset, "video_start_s":start, "frames":900, "lag_peaks_frames":peaks,
            "correlation_lags_1_to_240":correlation}

if __name__ == "__main__":
    result = {"stage_downsample":[80,60], "roi_xywh":[12,11,56,29], "fps":30,
              "method":"Each pixel time series is centered within its 900-frame window. Correlation is the normalized dot product across all overlapping frames and pixels at each lag.",
              "windows":[measure(k,s) for k,s in [("ORIG",396),("CAND",308),("ORIG",650),("CAND",600)]]}
    (HERE/"星雾重复周期.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
