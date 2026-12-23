"""Separate the real guard07 story from four known post-title assertions. Never produce a seat PASS for guard07."""
from pathlib import Path
import re

import controller
import readback
import relay
from relay_readback import pixels,sleeve
from regress import I,WORK,HERE,sha,read,emit,exact,need

PCK="be9f60fb269b427598fa4ac31bfe1ee5ed1d4c4719efda06e89db839d94f81b2"
RESULT="9b7484c5e0c400f269b8edee80175bcdf00407d4af0db3a171ae07252deab7da"
PARTIAL="1d8961e02bfdad6ba4946c3f85fd3fc1083d19e27fa966a2383d0f4d1efd31bb"
DELTA="d299a55273076f017717f99f7f901ab6b4c5fc6b10a3cca9f8cd3fba2f81d341"
VOICE="res://media/75/7515be082d9b32dab99929821cd0f4d71fdcf41ec605d24a854b7dfff255d353.ogg"


def authenticate():
    folder=exact(WORK/"guard07",WORK)
    samples=exact(folder/"duet",folder)
    host=exact(folder/"host",folder)
    proof={k:sha(exact(samples/k,samples)) for k in
            ("seat.json","launch.json","seed.json","inputs.json","actors-qa.json","result.json","partial.json","game.log")}
    need(proof["result.json"]==RESULT and proof["partial.json"]==PARTIAL,"sealed partial")
    run=read(folder/"run.json")
    v=read(samples/"result.json")
    p=read(samples/"partial.json")
    q=read(samples/"actors-qa.json")
    seat=read(samples/"seat.json")
    terminal=seat["terminal"]
    launch=read(samples/"launch.json")
    proof["run.json"]=sha(folder/"run.json")
    need(p["run"]==proof["run.json"]==launch["run"] and p["seat"]==proof["seat.json"] and
         launch["seed"]==proof["seed.json"]==proof["inputs.json"],"chain")
    need(terminal["desktop_mode"]=="private" and terminal["desktop_name"].startswith("d77_private_") and
         all(terminal[k] for k in ("desktop_owned","desktop_closed","desktop_handle_closed","cleanup_ok")) and
         not any(terminal[k] for k in ("observer_errors","launch_error","timed_out")) and not seat["faults"] and
         terminal["returncode"]==19 and seat["windows"] and seat["samples"],"post-title exit and cleanup")
    need(not re.search("SCRIPT ERROR|ERROR:|Parse Error|正式剧情停止在",(samples/"game.log").read_text("utf8",errors="replace")),"log")
    need(run["case"]=="duet" and run["label"]=="guard07" and run["version"]=="combined07" and
         run["pck"]==PCK==v["pin"] and run["delta"]==DELTA==sha(I/"release/combined07/delta.json") and
         run["checks"]["scene"]==relay.inputs("duet"),"source")
    need(all(sha(exact(host/f,host))==h for f,h in run["files"].items()) and
         run["files"]["Wingless.pck"]==PCK and run["files"]["story_regression.gd"]==sha(folder/"probe.gd")==run["probe"]
         ==run["checks"]["trial"]["generated"] and run["files"]["actors_qa.gd"]==q["script"]==controller.PIN,"host")
    need(v["ok"] and v["mode"]=="live" and v["profile"]=="personal" and v["all_ages"] and
         not v["errors"] and all(v["checks"].values()) and all(x["age_ok"] and not x["motion_audio"] for x in v["cards"]),"story")
    expected={f"vita/{site}/{op}" for site in (45069,49281) for op in ("before-handoff","instant")}
    need(q["prior"]==RESULT and q["all_ages"] and not q["test"]["ok"] and
         set(q["test"]["errors"])==expected and len(q["test"]["errors"])==4,"failure attribution")
    need(controller.evidence(samples,v)==p["story"],"repeat partial evidence")
    return samples,v,p["story"],proof


def details(job,trial,summary,coefficient):
    results={}
    all_images=set()
    for tag,run in trial["runs"].items():
        frames=run["frames"]
        need(run["ended"] and run["target"] and run["stable"] and not run["error"] and
             all(b["frame"]==a["frame"]+1 for a,b in zip(frames,frames[1:])),"continuous capture")
        active=[r for r in frames if r["clock"]["on"]]
        target=[r for r in frames if r["where"][-1]=="line-942"]
        done=[r for r in target if not r["clock"]["on"]]
        need(target and done and all(r["where"][:2]==["OT","s01_02a.sob"] for r in frames),"scope")
        recorded=[]
        for row in frames:
            if "file" not in row:continue
            fn=row["file"]
            need(fn not in all_images and fn in summary["images"],"file ownership")
            all_images.add(fn)
            rgb=pixels(job,fn,summary["images"],row["crop"])
            value=coefficient(rgb)
            c=row["clock"]
            new=(c["elapsed"]>=150 if c["on"] else row["where"][-1]=="line-942")
            recorded.append({"file":fn,"frame":row["frame"],"source_ms":c["elapsed"],"target":"A" if new else "B",
                             "projection":value,"single_endpoint":abs(value-int(new))<.05})
        clocks=[r["clock"] for r in active]
        commits=[r["clock"]["physical"] for r in target]
        delay=[[r["frame"],a["id"],a["target"],round(a["wait"]*1000,3)] for r in done for a in r["actors"]
               if a["pending"] or a["wait"]>0 or a["target"]!=a["id"]]
        midpoint=all(c["duration"]==300 and c["index"]==c["pose"] and c["site"]==41348 and c["threshold"]==150
                     and c["slots"]==["1"] and c["overlay"] and c["age"]==c["elapsed"] and c["draw"]==int(c["elapsed"]>=150)
                     for c in clocks)
        live=all(sorted(a["id"] for a in r["actors"])==["portrait:asu08d","portrait:kaz01a"]
                 and set(r["keys"])=={"asu08d","kaz01a"} and not r["clock"]["overlay"] for r in done)
        speaker=max([a["mouth"] for r in done for a in r["actors"] if a["id"]=="portrait:kaz01a"] or [0])
        listener=max([a["mouth"] for r in done for a in r["actors"] if a["id"]=="portrait:asu08d"] or [0])
        bound=all(r["voice"].get("playing") and not r["voice"].get("paused") and r["path"].get("voice")==VOICE for r in target)
        num=len({(r["voice"].get("stream"),r["voice"].get("start")) for r in target})
        commit_age=done[0]["clock"]["clock"]-clocks[0]["first"] if clocks else None
        tail=round(done[-1]["ms"]-done[0]["ms"],3)
        flags={"expected_clock":midpoint if tag!="restore-settled" else not clocks,
              "first_due_draw":(bool(clocks and clocks[-1]["elapsed"]<300<=commit_age and
                                 done[0]["frame"]==active[-1]["frame"]+1) if tag!="restore-settled" else not clocks),
              "one_publication":all(x<=y for x,y in zip(commits,commits[1:])) and
                  commits[-1]-commits[0]==int(tag!="restore-settled"),
              "steady_new_actors":live and not delay,"at_least_500ms":tail>=500,
              "single_native_voice":bound and num==1,"no_intrusion":listener==0 and speaker>.1,
              "pixels_agree":bool(recorded and all(r["single_endpoint"] for r in recorded))}
        results[tag]={"flags":flags,"observed":len(frames),"post_commit_frames":len(done),"last_old_time":max(
            (c["elapsed"] for c in clocks if c["elapsed"]<150),default=None),
            "first_new_time":min((c["elapsed"] for c in clocks if c["elapsed"]>=150),default=None),
            "actual_commit_ms":commit_age,"publication_frame":done[0]["frame"],"stable_ms":tail,
            "extra_pose_wait":delay,"speaker_peak":speaker,"listener_peak":listener,
            "samples":[[r["frame"],r["clock"]["elapsed"],r["clock"]["draw"]] for r in active],
            "measurements":recorded}
    need(all_images==set(summary["images"]),"retained images")
    return results


def compare():
    folder,v,summary,proof=authenticate()
    prev,old,prior,receipt=readback.sealed("guard06","duet")
    need(receipt=="44e4235fa15e6511abb1f761a0b04f4a3777a197a6b7c62fcf94603fbaf4cebc" and
         sha(prev/"inputs.json")==proof["inputs.json"],"identical clean input")
    def framing(record):
        return [[t["tag"],t["body"],t["position"],t["background"],t["layers"],t["order"]] for t in record["cards"]]
    need(len(v["cards"])==14 and framing(v)==framing(old),"cross-version art and body")
    math=sleeve()
    negative=details(prev,old,prior,math)
    positive=details(folder,v,summary,math)
    need(not negative["ctrl"]["flags"]["pixels_agree"] and len(negative["ctrl"]["extra_pose_wait"])==4,"known failure")
    slots={}
    for name,entry in v["saved"].items():
        keys=("active","background","layers","elapsed","site","duration","where")
        slots[name]={"ms":entry["elapsed"],"equivalent":entry.get("written") and entry.get("restored") and
            all(entry[k]==entry["read"][k]==entry["after_wire"][k] for k in keys)}
    gates={}
    for name in ("ctrl","button"):
        inputs=v["inputs"][name]
        report=summary["scope_checks"][name]
        actions=[a for a in v["input_changes"] if a["phase"]==name and a["kind"]=="action"]
        records=v["runs"][name]["frames"]
        arrival=next(x for x in records if x["where"][-1]=="line-942")
        release=next(x for x in records if x["frame"]==arrival["frame"]+1)
        gates[name]={"release_frame":arrival["frame"],"next_frame":release["frame"],
               "correct":inputs["accepted"] and not inputs["emergency_stop"] and len(actions)==1 and
               actions[0]["command"]=="ot.stage_approx" and actions[0]["cut"].get("step")=="ot-approx:s01_02a.sob:41348"
               and report["action_callbacks"]==report["observed_fresh"]==report["observed_cut"]==1 and
               not any(report[k] for k in ("invalid_origin","stale_cut","leaked_gates")) and not release["fast"]
               and not release["policy"]["ctrl"] and not release["policy"]["cut"] and not release["policy"]["fresh_cut"]
               and (arrival["policy"]["ctrl"]==1 if name=="ctrl" else arrival["fast"])}
    suspension=summary["navigation"]
    cards=v["cards"]
    flags={"all_frames":all(all(r["flags"].values()) for r in positive.values()),
           "inputs":all(x["correct"] for x in gates.values()),
           "restored":all(x["equivalent"] for x in slots.values()) and len(slots)==4,
           "pause":all(suspension[k] for k in ("paused","layers_unchanged","return_inactive","released")) and
                   suspension["frozen_ms"]==[0,0,0] and suspension["resumed_ms"]==0,
           "home":cards[-1]["tag"]=="home" and not cards[-1]["voice"].get("playing") and
                  not cards[-1]["actor_count"] and not cards[-1]["live_nodes"]}
    return {"scope":"Real story only. Four post-title failures kept. No overall process success.",
            "story_checks":flags,"story_ok":all(flags.values()),"post_title":summary["after_title"],"process_exit":19,
            "combined_pass":False,"evidence":proof,"tool":sha(Path(__file__)),"original":receipt,
            "source":PCK,"same_seed_and_14_cards":True,"checks":len(v["checks"]),"inputs":gates,"slots":slots,
            "pause":suspension,"sleeve_roi_xyxy":[817,493,1018,744],"pixels":10055,
            "original_failure":negative["ctrl"],"current":positive}


if __name__=="__main__":
    data=compare()
    out=WORK/"guard07-story-v1.json"
    emit(out,data)
    need(read(out)==data,"readback")
    print(sha(out),data["story_checks"],"post_title_ok",data["post_title"]["ok"])
