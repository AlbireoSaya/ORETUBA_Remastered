"""Reproduce the old release's three fixed voice windows on a finished J1 clip."""
from pathlib import Path
import runpy
import sys
import numpy as np

from render import OLD, local, need, sha, save
from qa import load_diagnostic, voice_file, FF

BASE = OLD / "录制"
CHECK = BASE / "check_ordinary_capture.py"
sys.path.insert(0, str(BASE))
try:
    OLD_CHECK = runpy.run_path(str(CHECK))
finally:
    sys.path.pop(0)
audio = OLD_CHECK["decode_audio"]
audio.__globals__["FFMPEG"] = str(FF)
peak = OLD_CHECK["waveform_peak"]


def windows(mix, row, start):
    src = voice_file(row["voice_path"])
    original = audio(src, .06, 1.08)
    spots = []
    for offset in (.06, .34, .66):
        index = round((offset-.06) * 8000)
        sample = original[index:index+3040]
        if len(sample) < 2100 or np.sqrt(np.mean(sample**2)) < .005:
            continue
        expected = round(((row["frame"]-start)/60 + offset) * 8000)
        left = max(0, expected - 880)
        delay, rho = peak(mix[left:expected+len(sample)+880], sample)
        lag = (left + delay - expected)/8
        spots.append({"offset_s": offset, "rho": round(rho,5), "lag_ms": lag,
                      "qualified": bool(rho >= .78 and abs(lag) <= 110)})
    return {"frame": row["frame"], "source_sha256": src.stem, "windows": spots,
            "qualified": any(p["qualified"] for p in spots)}


def diagnostic(job):
    t, enc, _ = load_diagnostic(job)
    mix = audio(job / "clip.mp4", 0, enc["duration_seconds"])
    evidence = []
    for track in t["tracks"]:
        if track["channel"] == "voice" and track["start"] < t["end"] and track["end"] > t["start"]:
            mark = windows(mix, {"voice_path": track["path"], "frame": track["start"]}, t["start"])
            evidence.append(dict(mark, voice=track["voice_hint"]))
    need(len(evidence) == 2, "Expected both spoken diagnostic cues")
    result = {"clip_sha256": enc["sha256"], "trace_sha256": enc["trace_sha256"], "matches": evidence,
              "script_sha256": sha(Path(__file__)), "legacy_sha256": sha(CHECK),
              "method": "8 kHz mono, 140 Hz high-pass, fixed 380 ms source windows at 60/340/660 ms. "
                        "At least one eligible window per voice with rho >= .78, abs(lag) <= 110 ms.",
              "qualified": all(m["qualified"] for m in evidence)}
    save(job / "voice-windows.json", result)
    print(t["take"], result["qualified"], evidence)
    return result["qualified"]


if __name__ == "__main__":
    need(len(sys.argv)>1, "Pass absolute diagnostic take directories")
    sys.exit(0 if all([diagnostic(local(Path(p))) for p in sys.argv[1:]]) else 3)
