"""Disjoint timing spans from art_visual's passive gallery observer.

No production import. This supplements, and does not replace, the interface
owner's assertions. A signal pair is not a direct measurement of GPU time.
"""
from collections import Counter
from pathlib import Path
import argparse
import json
import math
import re

from baseline import I, digest, read, require, unique

PHASES = {
    ("process","pre"): "process_to_pre",
    ("pre","post"): "pre_to_post",
    ("post","process"): "post_to_process",
}
REQUIRED = set(("us phase post_count selection title_id requested ticket shown paused unfocused "
                "layer step priming primed visible visible_id previous_alive previous_visible art "
                "pressed menu settings base busy decoded worker held pending callback_us clock").split())


def late_condition(scene,t):
    if scene == "kob28a":
        # The first summer blink holds fully shut between .80+.126 and .80+.182.
        return .78 < t < 1.4 and not .926 <= t <= .982
    if scene == "asu20":
        cycle = t/4.70+.188+.024*math.sin(t*.497)+.015*math.sin(t*.318)
        exhale = (cycle%1-.44)/.56
        a = min(1,max(0,exhale/.229))
        b = min(1,max(0,(exhale-.298)/(.945-.298)))
        return a*a*(3-2*a)*(1-b*b*(3-2*b)) > .001
    return False


def partition(rows,start,stop):
    edges = [r for r in rows if r["phase"] in {"process","pre","post"}]
    parts = Counter()
    longest = {}
    for u,v in zip(edges,edges[1:]):
        begin,end = max(start,u["us"]),min(stop,v["us"])
        if begin >= end:
            continue
        label = PHASES.get((u["phase"],v["phase"]),"unpaired")
        elapsed = end-begin
        parts[label] += elapsed
        if label not in longest or elapsed>longest[label]["us"]:
            longest[label] = dict(us=elapsed, begin_us=begin, end_us=end, clipped=begin!=u["us"] or end!=v["us"],
                                  step_before=u["step"],step_after=v["step"], decoded_before=u["decoded"],
                                  decoded_after=v["decoded"], worker_before=u["worker"],worker_after=v["worker"],
                                  prime_before=u["priming"],prime_after=v["priming"],visible_after=v["visible"])
    parts["unpaired"] += stop-start-sum(parts.values())
    require(parts["unpaired"]>=0 and sum(parts.values())==stop-start, "frame accounting")
    return dict(total_us=stop-start, by_phase_us=dict(parts), longest_portions=longest)


def one(item, columns):
    scene = item["id"]
    target = "" if scene=="auto" else scene
    rows = [dict(zip(columns,r,strict=True)) for r in item["rows"]]
    require(REQUIRED <= set(columns) and len(set(columns))==len(columns), "gallery schema")
    require(all(a["us"]<=b["us"] for a,b in zip(rows,rows[1:])), "time order")
    hidden = unique(x["us"] for x in rows if x["phase"]=="hidden")
    first = item["first_post_us"]
    after = [r for r in rows if r["phase"]=="post" and r["us"]>=hidden]
    require(hidden <= first and len(after) >= 4, "draw range")
    require(all(a["post_count"]+1 == b["post_count"] for a,b in zip(after,after[1:])), "missing posts")
    seen = [r for r in after if r["visible_id"]==target and r["menu"] and
            (r["visible"] if target else (r["base"] and not r["visible"]))]
    require(seen and seen[0]["us"] == first and seen == after[-len(seen):]
            and len(seen)==1+item["additional_posts"]>=4, "publication")
    stage = after[:-len(seen)]
    require(all(r["base"] and not r["visible"] for r in stage), "static fallback")
    require(all(not r["previous_visible"] and not r["busy"] and r["selection"]==scene for r in after), "old layer")
    require(all(r["layer"]==seen[0]["layer"] and r["shown"]==r["title_id"]==r["requested"]==target
                and r["menu"] and not r["settings"] and not r["paused"] and not r["unfocused"] for r in seen),
            "new layer")
    require(not after[-1]["previous_alive"] and not any(after[-1][k] for k in ("held","worker","pending")),
            "old instance or retained job")
    # Match frame_pre_draw/frame_post_draw by event order. Keep partial intervals
    # separate if capture starts in the middle of a frame. Do not impute a pre.
    spans = []
    pending = []
    for r in rows:
        if r["phase"]=="pre":
            pending.append(r)
        if r["phase"]!="post":
            continue
        if r["us"]>=hidden and len(pending)==1:
            pre, = pending
            spans.append(dict(start_us=pre["us"], post_us=r["us"], pre_to_post_us=r["us"]-pre["us"],
                              post_number=r["post_count"], priming=pre["priming"], primed=pre["primed"],
                              layer=pre["layer"], visible=pre["visible"], clock=pre["clock"]))
        pending.clear()
    front = unique(r for r in spans if r["post_us"]==first)
    require(front["visible"]==bool(target) and front["layer"]==seen[0]["layer"], "entry pre mismatch")
    prime = late = None
    if target:
        require(front["primed"] and front["layer"] and front["layer"]!=item["previous_layer"], "stale layer")
        prime = unique(r for r in spans if r["priming"] and not r["primed"] and not r["visible"]
                       and r["layer"]==front["layer"] and r["post_us"] < first)
        if scene in ("asu20","kob28a"):
            late = next((r for r in spans if r["visible"] and late_condition(scene,r["clock"])),None)
    else:
        require(not front["layer"], "static layer instance")
    durations = {}
    for edge in ("pick_down","pick_up","leave_down","leave_up"):
        durations[edge] = item[edge+"_return_us"]-item[edge+"_send_us"]
        require(durations[edge]>=0, "input edge")
    return dict(id=scene, dispatch_duration_us=durations, observation_start_us=hidden,
                before_publish=partition(rows,hidden,first),
                after_publish=partition(rows,first,after[-1]["us"]),
                offscreen=prime, visible=front, expected_first_delayed_shader=late,
                paired_frames=len(spans), observed_posts=len(after),
                prior_visible_at_any_post=any(r["previous_visible"] for r in after),
                prior_alive_posts=sum(bool(r["previous_alive"]) for r in after),
                menu_unpressed_posts_before_publish=sum(r["art"] and r["menu"] and not r["pressed"] for r in stage),
                process_ticks_before_publish=sum(r["phase"]=="process" and hidden<=r["us"]<first for r in rows),
                actual_probe_during_load=False)


def replay(folder):
    require(re.fullmatch("uiint[0-9]+",folder.name) and folder.parent==I/"interface-tests", "gallery folder")
    whole = read(folder/"summary.json")
    check = read(folder/"gallery/verification.json")
    require(whole["ok"] and whole["complete"] and whole["cleanup"] and whole["intact"]
            and check["ok"] and check["private"] and check in whole["cases"], "unverified gallery")
    result = read(folder/"gallery/result.json",check["report"])
    require(result["ok"] and result["complete"] and not result["leaks"] and result["case"]=="gallery", "result")
    timings = result["latency"]
    require(timings["timebase"] == "Time.get_ticks_usec", "units")
    runs = timings["runs"]
    approved = runs[0]["allowed"]
    require(len(approved)==len(set(approved))==15 and [r["id"] for r in runs]==approved+["auto"]
            and all(r["allowed"]==approved for r in runs), "admission list")
    records = [one(item,timings["columns"]) for item in runs]
    return dict(batch=folder.name, pck=read(folder/"inputs.json")["pck"],
                summary=digest(folder/"summary.json"), gallery_result=check["report"], records=records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch",help="verified uiint batch containing gallery")
    args = parser.parse_args()
    print(json.dumps(replay(I/"interface-tests"/args.batch),ensure_ascii=False,indent=2))
