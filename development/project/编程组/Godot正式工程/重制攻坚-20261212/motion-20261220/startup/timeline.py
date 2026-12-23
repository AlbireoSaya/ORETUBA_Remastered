"""Summarize process telemetry, monotonic startup markers and diagnostic log tags only."""
from collections import defaultdict
import json
import re
import sys
from diagnose import I, sha

BASE = "ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0"
WORK = ["stage_and_owners", "np_index", "ot_visual", "media_index", "story"]
POINTS = [
    ("probe_enter","menu_draw"), ("menu_draw","player_added"), ("player_added","ready_signal"),
    ("ready_signal","full_menu"), ("full_menu","start_input"), ("full_menu","continue_input"),
    ("start_input","start_pressed"), ("start_input","start_post"), ("start_post","opening_wait"),
    ("opening_wait","first_skip"), ("first_skip","last_skip"), ("last_skip","state"),
    ("continue_input","continue_pressed"), ("continue_pressed","first_line"),
    ("input","first_line"), ("input","state"), ("state","first_line"),
    ("background","mist"), ("art_begin","art_end"), ("menu_draw","dispatch"),
    ("dispatch","join"), ("player_request","install"), ("staging","staged"),
    ("install","attach"), ("attach","attached"), ("ui_begin","ui_end"),
    ("gallery","gallery_ready"), ("reader","preferences"), ("attached","ready_signal"),
    ("slot_scan","scan_ready"), ("continue","ranked"), ("ranked","open"),
    ("open","opened"), ("opened","focus"), ("focus","restore"),
    ("continue","restore"), ("restore","state"), ("restore","continue_pressed"),
]

def us(value):
    return round(value/1000,3)

def read_case(tag):
    assert re.fullmatch("[a-zA-Z0-9_-]+",tag)
    d = I / "metrics" / tag
    files = {k:(d/(k+".json")).read_bytes() for k in ("launch","seat","summary","timing","verdict")}
    job, seat, summary, t, verdict = map(json.loads,files.values())
    assert verdict['ok'] and not verdict["errors"] and t["ok"] and not t["failures"]
    assert job["settings02"] == BASE and job["sha256"] == summary["sha256"]
    assert t["case"] == summary["headline"]["case"] == job["case"] and job["probe"] == summary["probe"]
    assert t["lines"] and t["lines"][0]["state"] > 0
    m = dict(t["marks"])
    m["input"] = m.get("continue_input",m.get("start_input"))
    m["state"] = t["lines"][0]["state"]
    skips = [x[1] for x in t["events"] if x[0]=="skip_opening"]
    if skips:
        m["first_skip"],m["last_skip"] = skips[0],skips[-1]
    offset = summary["startup_ms"]["probe_enter"] - us(m["probe_enter"])
    logs = (d / "game.log").read_bytes()
    parsed = defaultdict(list)
    workers = {}
    for line in logs.decode("utf-8-sig",errors="replace").splitlines():
        mat = re.fullmatch(r"STARTUP01 ([a-z0-9_]+) (\d+)(?: (\d+))?",line.strip())
        if not mat:
            continue
        key, finish, start = mat.groups()
        finish = int(finish)
        if finish > m["first_line"]:
            continue
        if start:
            n = int(key.removeprefix("worker"))
            workers[WORK[n]] = dict(begin=us(int(start)), end=us(finish), elapsed=us(finish-int(start)))
        parsed[key].append(finish)
        m.setdefault(key,finish)
    if tag.startswith("open0") and job["case"] == "pair":
        revision = {"open01":"r01", "open02":"r02"}.get(tag.split("-")[0])
        if revision:
            delta = json.loads((I/"startup"/revision/"diagnostic/delta.json").read_bytes())
            assert delta["pck"] == job["sha256"] and delta["diagnostic"] and not delta["publishable"]
            assert len(workers) == 5 and all(key in m for key in ("continue","open","opened","focus","restore"))
    intervals = {a+"-"+b:us(m[b]-m[a]) for a,b in POINTS if a in m and b in m}
    first = t["lines"][0]
    frame_gaps = [dict(start=us(u[0]), end=us(v[0]), gap=us(v[0]-u[0]),phase=v[1])
                  for u,v in zip(t["frames"],t["frames"][1:])
                  if v[0]-u[0] >= 100_000 and u[0] < m["first_line"]]
    selected = {k:[us(v) for v in values] for k,values in parsed.items()}
    samples = seat["samples"]
    return dict(tag=tag, case=job["case"], hashes={k:sha(data) for k,data in files.items()}|{"log":sha(logs)},
                launch={k:job.get(k) for k in ("sha256","probe","seed","runner","seat","loops","warm_from","low","level")},
                first_observation_ms=round(1000*samples[0][0],3),
                process_to_engine_ms=round(offset,3), epoch_drift_ms=summary["clock_drift_ms"],
                early_cpu_s=samples[0][3], free_preflight_mib=seat["preflight"]["system_physical_available_mib"],
                external_window_ms=summary["headline"]["window_ms"], process_ms=summary["startup_ms"],
                engine_ms=selected, workers_ms=workers, spans_ms=intervals, frame_gaps_ms=frame_gaps,
                first_line=dict(ref=first["at"], history=first["history"], actors=first["actors"]),
                skipped_inputs=len(skips), marks_us={k:v for k,v in t["marks"].items() if v<=m["first_line"]})

if __name__ == "__main__":
    if not __debug__ or not sys.dont_write_bytecode:
        raise SystemExit("Use python -B without -O")
    _, label, *tags = sys.argv
    assert tags and re.fullmatch("[a-z0-9_-]+",label)
    cases = [read_case(tag) for tag in tags]
    for case in cases:
        print(case["tag"],case["spans_ms"],case["workers_ms"])
    encoded = (json.dumps(cases,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
    print("sha256",sha(encoded))
    if label != "dry":
        with (I / "startup" / (label+".json")).open("xb") as out:
            out.write(encoded)
