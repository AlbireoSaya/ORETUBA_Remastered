"""Per-process scheduling observations for startup and the original Continue action."""
from collections import defaultdict
from itertools import groupby
import json
import re
import sys
from diagnose import I, sha
from recheck import compare, evidence, identities


def clip(samples, start, end):
    """Report the inner interval and largest run of unchanged cumulative game CPU time."""
    inner = [(round(row[0]*1000,3),row[3]) for row in samples if start<=row[0]*1000<=end]
    if len(inner)<2:
        return {"sample_n":len(inner)}
    flat = []
    for _, group in groupby(inner,key=lambda r:r[1]):
        a = list(group)
        flat.append((round(a[-1][0]-a[0][0],3),round(a[0][0]-start,3),round(a[-1][0]-start,3)))
    length, offset, last = max(flat)
    return dict(sample_n=len(inner), approx_game_cpu_ms=round((inner[-1][1]-inner[0][1])*1000,3),
                sampled_wall_ms=round(inner[-1][0]-inner[0][0],3), longest_unchanged_cpu_ms=length,
                unchanged_offsets_ms=[offset,last], left_unsampled_ms=round(inner[0][0]-start,3),
                right_unsampled_ms=round(end-inner[-1][0],3))


def checked(tag):
    case = evidence(tag)
    d = I / "metrics" / tag
    raw = (d / "health.json").read_bytes()
    health = json.loads(raw)
    seat = json.loads((d/"seat.json").read_bytes())
    timing = json.loads((d/"timing.json").read_bytes())
    summary = json.loads((d/"summary.json").read_bytes())
    assert seat["fields"][0]=="seconds_since_created" and seat["fields"][3]=="process_cpu_s"
    a,b = health["before"],health["after"]
    cpu = {k:round(b["cpu"][k]-t,4) for k,t in a["cpu"].items()}
    base = sum(cpu[k] for k in ["user","system","idle"])
    reported = summary["host_cpu"]
    assert round(100*(1-cpu["idle"]/base),2)==reported["all_pct"]
    assert round(100*max(t[3] for t in seat["samples"])/base,2)==reported["game_pct"]
    q = case["summary"]
    origin = q["process_to_engine_ms"]
    m = {key:us/1000+origin for key,us in timing["marks"].items()}
    for k, events in q["engine_ms"].items():
        m[k] = origin+events[0]
    m["state"] = origin+timing["lines"][0]["state"]/1000
    windows = {}
    for first,last in (
        ("menu_draw","player_added"),("menu_draw","full_menu"),("dispatch","join"),
        ("continue_input","continue_pressed"),("continue_input","first_line"),
        ("continue","restore"),("restore","state"),("state","first_line"),
    ):
        if first not in m or last not in m:
            continue
        stats = clip(seat["samples"],m[first],m[last])
        stats["wall_ms"] = round(m[last]-m[first],3)
        windows[first+"-"+last] = stats
    frames = {e[0]:e[2] for e in timing["events"] if e[0] in ("continue_input","continue_pressed","start_input","start_pressed")}
    case.update(health_sha256=sha(raw), measured_host_cpu=reported,cpu_windows=windows,input_event_frames=frames)
    return case


if __name__=="__main__":
    if not __debug__ or not sys.dont_write_bytecode:
        raise SystemExit("Use python -B without -O")
    _, label, *specs = sys.argv
    assert re.fullmatch("[a-z0-9_-]+",label)
    result = dict(chains=identities(), pairs=[], cases={})
    for spec in specs:
        group = spec.split(",")
        assert 1<=len(group)<=2
        for name in group:
            if name not in result["cases"]:
                result["cases"][name]=checked(name)
        if len(group)==2:
            result["pairs"].append(compare(*(result["cases"][name] for name in group)))
    encoded=(json.dumps(result,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode()
    if label!="dry":
        with (I/"startup"/(label+".json")).open("xb") as f:
            f.write(encoded)
    print(sha(encoded))
    for key,v in result["cases"].items():
        w=v["cpu_windows"]
        print(key, "host_pct", v["measured_host_cpu"]["all_pct"], "queue", w.get("dispatch-join",{}).get("wall_ms"),
              "total", w.get("continue_input-first_line",{}).get("wall_ms"),"read", w.get("restore-state",{}))
