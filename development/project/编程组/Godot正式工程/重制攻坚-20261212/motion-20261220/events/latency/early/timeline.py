"""Offline, order-independent replay of original event, visible text and voice traces."""
from pathlib import Path
import argparse
import json
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from read_trace import open_case, event, track, base, exact, read, sha, need

PACKS={
    "combined01":"710a674a56c9b0ab6ee107bb7da185fc208010d670c2cd4d3c2017eebc9635b2",
    "combined04":"4c4e573d5f5da0a7bb807315208943ed677175373d726f727a6f4e387b5b304a",
    "combined-eventbench01":"3a5388f32f89b01c1b6a74d9ec196a4435734316d10f72b71ac4984b481c6949",
    "combined-eventbench02":"cb1be6d8ff8c758a6e9001967af18b36526e8e43c522a99f3d021b75089747b1",
}
OBS="11680128158ffec59121af2474e1cb8c3811fd008f5ea174e748389dd7b5489d"
CANCEL="d7d817215a4aeeca65da70b97914eda95ecefc6a1299aac7f030c65a36f5edb7"


def single(items,tag):
    need(len(items)==1,"expect one "+tag)
    return items[0]


def by_hook(seq,tag):
    return [row for row in seq if row["hook"]==tag]


def frame(seq,tag,number):
    return single([x for x in by_hook(seq,tag) if x["process"]==number],f"{tag}@{number}")


def duration(a,b):
    return round((b["us"]-a["us"])/1000,3)


def cancellations(r):
    states=r["lifecycle"]
    names=["real-before","queued","seek","reset","latest-only","rebind","real-restore"]
    need([p["label"] for p in states]==names and all(p["all_ages"] for p in states),"incomplete cancellation history")
    need([p["arrivals"] for p in states]==[0,0,0,0,1,2,2],"obsolete layer entered")
    need(states[1]["queued"]==1 and not states[1]["has_layer"],"not a queued candidate")
    need(all(states[n]["queued"]==states[n]["active"]==0 and not states[n]["has_layer"]
             for n in (2,3,6)),"stale on seek/reset/restore")
    need(states[0]["active"]==states[4]["active"]==1 and states[6]["step"]=="line-81","restore did not finish")
    return {"sample":"isolated service callbacks between real load and restore",
            "cases":[[p["label"],p["arrivals"],p["draws"],p["active"]] for p in states]}


def reconstruct(name):
    pin,run,seat,r=open_case(name)
    need(PACKS[run["version"]]==run["pck"] and run["probe"] in (OBS,CANCEL),"pack or observer drift")
    need(not seat["faults"] and seat["terminal"]["desktop_mode"]=="private" and seat["terminal"]["cleanup_ok"],"seat")
    need(r["experiment"]["window"]=="(1920, 1080)" and r["experiment"]["renderer"]=="gl_compatibility","incompatible display")
    need(all(x["age_ok"] and x["actor_count"]==0 and not x["layers"] and not x["motion_audio"]
             for x in r["cards"] if x["tag"] in ("target89","before81")),"pose/voice interference")
    trace,trail=r["clock_trace"],r["trail"]
    on=single(by_hook(trace,"mesh_on"),"bound mesh")
    draw=single(by_hook(trace,"mesh_draw"),"canvas notification")
    entered=single(by_hook(trace,"layer_enter"),"event")
    mesh_pre=frame(trace,"pre",draw["process"])
    mesh_post=frame(trace,"post",draw["process"])
    need(entered["us"]<=on["us"]<=draw["us"]<=mesh_pre["us"]<=mesh_post["us"],"invalid mesh chronology")
    need(on["extra"]["surface"]==1 and on["extra"]["tex"]==mesh_post["extra"]["tex"],"wrong mesh/texture instance")
    speech=single([x for x in by_hook(trail,"audio_added") if x["item"]["bus"]=="FormalVoice"],"voice add")
    ended=single([x for x in by_hook(trail,"finished") if x["item"]["bus"]=="FormalVoice"],"voice retirement")
    first=next(x for x in trail if x["sound"].get("voice")==track.VOICE and x["voice"].get("playing"))
    text=next(x for x in by_hook(trace,"post") if x["extra"]["step"]=="line-89" and
              x["extra"]["message"] and x["extra"]["letters"]!=0)
    text_pre=frame(trace,"pre",text["process"])
    ref=frame(trail,"draw",text["process"])
    need(speech["us"]<=first["us"]<=text["us"] and first["us"]<ended["us"] and first["step"]=="line-89",
         "voice missing or start not observed before the first text draw")
    need(speech["item"]==ended["item"] and abs(speech["item"]["duration"]-2.42449)<.001,"stream changed")
    for row in trail:
        v=row["voice"]
        if not v.get("playing"):
            continue
        need(v["stream"]==speech["item"]["stream"] and v["start"]==speech["item"]["start"] and
             not v["paused"] and row["sound"].get("voice")==track.VOICE,"voice replaced, paused or changed")
    for row in (mesh_post,text):
        q=row["extra"]
        need(q["visible"] and q["alpha"]==1 and q["motion"] and q["asset"]==event.KEY and
             q["tag"]=="sha256:"+event.IMAGE and q["tex"]==on["extra"]["tex"],"unverified visible layer")
    need(ref["step"]=="line-89" and ref["bg"]==event.KEY and text["extra"]["voice"].get("playing")==ref["voice"].get("playing"),
         "inconsistent display evidence")
    # no dependency on the order between the mesh frame and the voice frame
    order=("mesh-before-voice" if mesh_post["us"]<speech["us"] else
           "voice-before-mesh" if first["us"]<mesh_post["us"] else "concurrent")
    overlap=track.summarize(r)["voice_draws"]
    until=[a for a in by_hook(trail,"draw") if a["us"]<=text["us"]]
    need(len(until)>1,"missing transition")
    longest=max(duration(a,b) for a,b in zip(until,until[1:]))
    start=r["static_reference"]["ms"]
    text_at=round((r["trace_start"]+text["us"])/1000,3)
    voice_at=text["extra"]["voice"]
    return dict(case=name,seal=pin,pck=run["pck"],version=run["version"],observer=run["probe"],order=order,
        window_first_s=seat["windows"][0]["t"],overall_cpu_s=seat["samples"][-1][3],overall_observed_s=seat["samples"][-1][0],
        engine_to_81_ms=start,engine_to_text_ms=text_at,from_81_to_text_ms=round(text_at-start,3),
        max_draw_gap_ms=longest,mesh_ms=duration(mesh_pre,mesh_post),text_ms=duration(text_pre,text),
        voice_node_to_text_ms=duration(speech,text),mesh_before_text_ms=duration(mesh_post,text),
        sequence_ms={k:[v["process"],v["us"]/1000] for k,v in
                     (("mount",entered),("canvas",draw),("mesh_pre",mesh_pre),("mesh_post",mesh_post),
                      ("voice_added",speech),("voice_playing",first),("text",text),("finished",ended))},
        status={"voice_started":True,"duration_s":speech["item"]["duration"],"first_seconds":first["voice"]["seconds"],
                "voice_active_at_text":voice_at.get("playing",False),"seconds_at_text":voice_at.get("seconds"),
                "voice_draws":overlap,"distinct_sample_hashes":len({x["hash"] for x in r["event_frames"]})},
        invalidation=cancellations(r) if run["probe"]==CANCEL else None)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cases",nargs="+",type=base.leaf)
    cli.add_argument("--brief",action="store_true")
    args=cli.parse_args()
    for label in args.cases:
        record=reconstruct(label)
        if args.brief:
            print(label, record["order"], *[record[x] for x in ("engine_to_text_ms","from_81_to_text_ms","max_draw_gap_ms",
                  "mesh_ms","text_ms","voice_node_to_text_ms")],record["status"]["seconds_at_text"],
                  record["status"]["voice_draws"],record["invalidation"])
        else:
            print(json.dumps(record,indent=2,ensure_ascii=False))
