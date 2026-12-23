"""Audit diagnostic runs and compare only completed user-advance windows."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import report as r


def phases(events, start, end):
    val = r.delta(events[start], events[end])
    frames = []
    for k, sample in val.items():
        m = re.fullmatch(r"phase\.(\d+)\.(old|mixed|new)", k)
        if m:
            n, wall, elapsed = sample
            # Repeated identical buckets retain only the sum. Never invent individual times.
            frames.append({"progress": int(m[1]), "status": m[2], "n": n,
                           "age_ms_sum": elapsed, "wall_us_sum": wall})
    return sorted(frames, key=lambda x: x["progress"]), val


def analyse(name):
    result = r.dataset(name)
    events = r.read(r.I / "metrics" / name / "timing.json")["events"]
    print(name, "pck", result["pck"], "median first-draw us", result["median_draw_us"])
    for row in result["rows"]:
        a, b, c, d, e = row["markers"]
        sample, data = phases(events, a, d)
        after, later = phases(events, d, e)
        measured = {"phase": sample, "load_phase": after, "publication": data.get("publish.age"),
                    "load_publication": later.get("publish.age"), "final": data.get("phase.final")}
        row["cross"] = measured
        counts = row["click"]
        summary = {k:v for k,v in counts.items() if k.startswith(("declined.", "candidate.", "page.", "submit.", "transition._pose_plan"))}
        step = counts.get("candidate.pure", [0])[0] == 1
        full = counts.get("submit.cross.submitted", [0,0,-1])[2] == 300
        certain = all(f["n"] == 1 for f in sample)
        phase_ok = certain and bool(sample) and all(
            f["status"] == ("old" if f["age_ms_sum"] < 150 else "new") for f in sample)
        endpoints = bool(sample) and sample[0]["age_ms_sum"] == 0 and sample[-1]["age_ms_sum"] >= 300
        done = measured["final"] is not None and measured["publication"] is not None
        done = done and measured["final"][0] == measured["publication"][0] == 1
        done = done and measured["final"][2] == measured["publication"][2] >= 300
        measured["pass"] = bool(step and full and phase_ok and endpoints and done)
        print("draw/dispatch us",row["draw_us"],row["dispatch_us"],summary)
        print("phase",[(s["age_ms_sum"],s["status"],s["n"]) for s in sample], "publish",measured["publication"],"final",measured["final"],"pass",measured["pass"])
    return result


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("cases", nargs="+")
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--save")
    group.add_argument("--verify")
    ns = cli.parse_args()
    out = {"cases": {name:analyse(name) for name in ns.cases}, "metadata":r.METADATA,
           "meter_fields":["count","inclusive_us","units"],
           "phase_fields":["progress","status","n","age_ms_sum","wall_us_sum"]}
    serial = (json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode("utf8")
    if label := ns.save or ns.verify:
        assert re.fullmatch(r"comparison-r\d+\.json",label)
        path = r.TMP/label
        assert path.resolve().parent == r.TMP
        if ns.save:
            with path.open("xb") as f:
                f.write(serial)
        assert path.read_bytes() == serial
    print("sha256", hashlib.sha256(serial).hexdigest())


if __name__ == "__main__":
    main()
