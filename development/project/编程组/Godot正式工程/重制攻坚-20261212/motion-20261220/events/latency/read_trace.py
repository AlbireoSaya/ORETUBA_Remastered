"""Offline re-reader. A tree-visible layer is not necessarily in the current canvas draw."""
from pathlib import Path
import json
import sys
from profile_event import WORK, base, exact, read, need, sha, event, track

COLD_SHA="07e6baaa23beac899ba1dcdf0150f3aaa5a2c8f0a941f4784fa6b96c31b57b4f"
WARM_SHA="bbb5d8cf97638676c86270ed360d039fa4a955008c9e8d282dc78ce8e25f9918"
FIXTURE="f4e492a8e94717365a8816818d3db37a6d688771ba5704430063b877da285f72"


def open_case(name):
    folder = exact(WORK/base.leaf(name), WORK)
    job = exact(folder/"event", folder)
    complete = exact(folder/"complete.json",folder)
    commit = read(complete)
    receipt = read(job/"verified.json")
    run = read(folder/"run.json")
    need(commit["verified"]==sha(exact(job/"verified.json",job)) and commit["run"]==receipt["run"]==sha(exact(folder/"run.json",folder)),"changed receipt")
    need(all(sha(exact(job/name,job))==pin for name,pin in receipt["evidence"].items()),"changed raw evidence")
    need(run["probe"]==sha(exact(folder/"probe.gd",folder)) and run["seed"]==FIXTURE,"different probe/seed")
    seat=read(job/"seat.json")
    base.terminal_ok(seat)
    r = read(job/"result.json")
    need(r["ok"] and r["all_ages"] and r["pin"]==run["pck"] and r["mode"]=="live" and not r["errors"],"bad release condition")
    event.inspect(job,r)
    return sha(complete), run, seat, r


def timings(name):
    pin, run, seat, r = open_case(name)
    series = r["clock_trace"]
    def at(hook, start=0):
        return next(row for row in series if row["hook"]==hook and row["us"]>=start)
    enter=at("layer_enter")
    pre_mount=next(row for row in reversed(series) if row["hook"]=="pre" and row["us"]<=enter["us"])
    ready=at("layer_ready")
    mesh=at("mesh_on")
    draw=at("mesh_draw")
    pre=at("pre",draw["us"])
    post=at("post",pre["us"])
    # Do not identify the older post where the node merely existed as its first canvas draw.
    need(pre["process"]==post["process"]==draw["process"] and post["extra"]["tex"]==mesh["extra"]["tex"]
         and post["extra"]["tag"]=="sha256:"+event.IMAGE and post["extra"]["motion"],"need a consistent mesh/texture frame")
    text=next(row for row in series if row["hook"]=="post" and row["extra"]["step"]=="line-89" and
              row["extra"]["message"] and row["extra"]["letters"]!=0 and row["us"]>=post["us"])
    audio=track.summarize(r)
    need(audio["voice_added"]==audio["voice_finished"]==1 and audio["samples_with_expected_voice"] and
         any(row["sound"].get("voice")==track.VOICE and row["voice"].get("playing") and row["step"]=="line-89"
             and row["us"]<=post["us"] for row in r["trail"]), "cannot establish start of original voice")
    blank=r["experiment"].get("blank",{})
    offset=r["static_reference"]["ms"]
    abs_ms=round((r["trace_start"]+text["us"])/1000,3)
    gap=lambda frm,to:round((to["us"]-frm["us"])/1000,3)
    return dict(case=name, receipt=pin, package=run["pck"], seed=run["seed"], probe=run["probe"],
        mode=r["experiment"], first_window_s=seat["windows"][0]["t"], process_observed_s=seat["samples"][-1][0],
        process_cpu_s=seat["samples"][-1][3], startup_to_81_engine_ms=offset, startup_to_89_engine_ms=abs_ms,
        at81_to_text_ms=round(abs_ms-offset,3), blank_all_ms=(blank["returned"]-blank["start"])/1000 if blank else 0,
        blank_draw_ms=(blank["post"]-blank["pre"])/1000 if blank else 0,
        phase_ms=dict(prepare=gap(pre_mount,enter),ready=gap(enter,ready),bind_until_visible=gap(ready,mesh),
                      voice_node_to_text=gap(at("voice_node"),text),mesh_frame=gap(pre,post)),
        frames=dict(mount=enter["process"],mesh_draw=draw["process"],text=text["process"]),
        voice=dict(added=audio["voice_added"],finished=audio["voice_finished"],overlap_frames=audio["voice_draws"],
                   playing_before=pre["extra"]["voice"].get("playing"),seconds_before=pre["extra"]["voice"].get("seconds"),
                   playing_at_text=text["extra"]["voice"].get("playing"),seconds_at_text=text["extra"]["voice"].get("seconds"),
                   duration=pre["extra"]["voice"].get("duration")))


def baseline():
    pair = [timings(case) for case in ("phase01","phase02")]
    need([r["receipt"] for r in pair]==[COLD_SHA,WARM_SHA],"receipt changed")
    need(all(pair[0][k]==pair[1][k] for k in ("probe","package","seed")),"different comparison inputs")
    return pair


if __name__=="__main__":
    print(json.dumps([timings(k) for k in sys.argv[1:]] if sys.argv[1:] else baseline(), ensure_ascii=False,indent=2))
