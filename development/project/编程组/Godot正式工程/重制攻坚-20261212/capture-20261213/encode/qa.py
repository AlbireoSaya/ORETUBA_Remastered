"""Check two diagnostic clips against each other's distinct source voices and their own mix."""
import argparse
from functools import cache
from pathlib import Path
import re
import runpy
import subprocess
import sys

import numpy as np

from render import ROOT, DIST, OLD, PCK, need, local, read, save, sha

MEDIA = ROOT / "成品/我们没有翅膀 重制版/formal_data"
FF = DIST / "工具/ffmpeg-9.1-essentials_build/bin/ffmpeg.exe"
RATE = 12000
CORR = runpy.run_path(str(OLD.parent / "全年龄画质样片-20261210/录制/check.py"))["correlation"]
WANTED = {"A": ["ASU1433", "ASU1434"], "B": ["Y141001", "Y141002"]}


def decode(*args):
    return subprocess.check_output([str(FF), "-hide_banner", "-nostdin", "-v", "error", "-xerror",
                                    "-filter_threads", "1", "-threads:v", "1", *map(str, args), "-"],
                                   creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)


def mono(path, start=0, count=None):
    af = f"atrim=start_sample={start*800}"
    if count is not None:
        af += f":end_sample={(start+count)*800}"
    raw = decode("-i", path, "-map", "0:a:0", "-af", af + ",asetpts=N/SR/TB", "-ar", RATE, "-ac", "1", "-f", "f32le")
    data = np.frombuffer(raw, dtype="<f4")
    need(np.all(np.isfinite(data)) and len(data) > 0, "Missing audio samples")
    if count is not None:
        need(len(data) == 200 * count, "Truncated decoded audio")
    return data


@cache
def aliases():
    return {row["old_uri"]:row for row in read(MEDIA/"audio-exact-byte-aliases.json")["aliases"]}


def voice_file(name, expected=None):
    if name.startswith(("res://media/build16-fallback/", "res://media/r05/objects/")):
        row = aliases().get(name)
        need(row and row["sha256"]==Path(name).stem and (not expected or expected==row["sha256"]),
             "Missing exact-byte voice alias")
        expected, name = row["sha256"], row["chosen_uri"]
    match = re.fullmatch(r"(?:res://)?media/([a-f0-9]{2})/([a-f0-9]{64})\.(ogg|wav|mp3)", name)
    need(match and match[2].startswith(match[1]), "Unsupported voice source")
    source = MEDIA / name.removeprefix("res://")
    need(source.resolve() == source and sha(source) == match[2] and (not expected or expected == match[2]),
         "Voice identity changed")
    return source


def measure(mix, sample, expected, radius):
    lo = max(0, expected - radius)
    right = min(len(mix), expected + radius + len(sample))
    need(right-lo >= len(sample) >= RATE // 10, "Insufficient voice anchor")
    index, rho = CORR(mix[lo:right].astype(float), sample.astype(float))
    return {"lag_ms": round((index + lo - expected) * 1000 / RATE, 3), "correlation": round(rho, 5),
            "match_at_seconds": round((index+lo) / RATE, 6)}


def voice_mark(mix, source, frame, other=None):
    voice = mono(source)
    start = RATE // 20
    sample = voice[start:min(len(voice) - RATE//50, RATE*5//4)]
    mark = measure(mix, sample, frame*200+start, 1800)
    mark["qualified"] = mark["correlation"] >= .78 and abs(mark["lag_ms"]) <= 110
    mark["within_one_frame"] = abs(mark["lag_ms"]) <= 1000/60
    mark["source_sha256"] = source.stem
    if other is not None:
        mark["cross"] = measure(other, sample, 0, len(other))
        mark["cross"]["flag"] = mark["cross"]["correlation"] >= .25
        end = round(frame*200 + len(voice) + mark["lag_ms"] * RATE / 1000)
        mark["tail_margin_ms"] = round((len(mix)-end) * 1000 / RATE, 3)
        mark["tail_clipped"] = end > len(mix)
        mark["qualified"] &= not mark["cross"]["flag"] and not mark["tail_clipped"]
    return mark


def load_diagnostic(job):
    trace = read(local(job / "trace.json"))
    enc = read(local(job / "encode.json"))
    path = local(job / "clip.mp4")
    need(enc["ok"] is True and enc["sha256"] == sha(path) and trace["pck"] == PCK
         and sha(job / "trace.json") == enc["trace_sha256"]
         and sha(local(job / "take.ogv")) == enc["master_sha256"] == trace["movie_sha256"]
         and sha(local(job / "timeline.jsonl")) == trace["timeline_sha256"]
         and enc["start"] == trace["start"] and enc["end"] == trace["end"], "Clip/trace mismatch")
    return trace, enc, mono(path, 0, enc["frames"])


def correlation_at_zero(a, b):
    a, b = a.astype(float), b.astype(float)
    a -= a.mean()
    b -= b.mean()
    return float(np.sum(a*b) / max(1e-12, np.sqrt(np.sum(a*a)*np.sum(b*b))))


def compare(job, own, other):
    t, enc, mix = own
    master = mono(job / "take.ogv", enc["start"], enc["frames"])
    r = correlation_at_zero(master, mix)
    marks = []
    for row in t["tracks"]:
        if row["channel"] != "voice" or row["end"] <= t["start"] or row["start"] >= t["end"]:
            continue
        src = voice_file(row["path"], row.get("source_sha256"))
        mark = voice_mark(mix, src, row["start"]-t["start"], other[2])
        mark.update(voice=row["voice_hint"], frame=row["start"], end_frame=row["end"])
        marks.append(mark)
    need([m["voice"] for m in marks] == WANTED[t["take"]], "Unexpected voice sequence")
    return {"take": t["take"], "path": str(job), "trace_sha256": enc["trace_sha256"],
            "clip_sha256": enc["sha256"], "master_sha256": enc["master_sha256"],
            "other_clip_sha256": other[1]["sha256"], "master_mix_correlation": round(r,6),
            "matches": marks, "qualified": r >= .97 and all(m["qualified"] for m in marks)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jobs", type=Path, nargs=2)
    args = parser.parse_args()
    a, b = map(local, args.jobs)
    x, y = map(load_diagnostic, (a,b))
    need(x[0]["take"] != y[0]["take"], "Provide one A and one B")
    results = [compare(a, x, y), compare(b, y, x)]
    report = {"pck": PCK, "script_sha256": sha(Path(__file__)), "results": results,
              "qualified": all(r["qualified"] for r in results),
              "method": "12 kHz mono. Match 50..1250 ms (or shorter) of each original voice in its clip +/-150 ms, "
                        "then search the entire other clip. Own rho >= 0.78, lag <= 110 ms, cross rho < 0.25, "
                        "whole mix rho >= 0.97, projected tail in cut. Low-level leakage or masking is not excluded."}
    for job, other in [(a,y),(b,x)]:
        target = local(job / ("cross-" + other[1]["sha256"][:12] + ".json"))
        if target.exists():
            need(read(target) == report, "Previous measurement differs")
        else:
            save(target, report)
        print(target)
    for row in results:
        print(row["take"], row["qualified"], row["master_mix_correlation"],
              [(m["voice"], m["lag_ms"], m["correlation"], m["cross"]["correlation"]) for m in row["matches"]])
    return 0 if report["qualified"] else 3


if __name__ == "__main__":
    sys.exit(main())
