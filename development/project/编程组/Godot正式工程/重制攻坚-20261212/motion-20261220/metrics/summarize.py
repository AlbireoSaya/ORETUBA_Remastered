"""Post-run only: microsecond samples -> milliseconds, nearest-rank tails."""
import hashlib
import json
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

from seat import I, confined, require, write

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def dist(us):
    a=sorted(x/1000 for x in us if x is not None)
    if not a:
        return {"n":0}
    def p(q):
        return round(a[math.ceil(len(a)*q)-1],3)
    return {"n":len(a),"p50":p(.5),"p95":p(.95),"p99":p(.99),"max":round(a[-1],3),
            "mean":round(st.mean(a),3),"tail_below_100":len(a)<100}

def cadence(us):
    a=list(us)
    if not a:
        return {"n":0}
    target=1_000_000/30
    return dict(dist(a),fps=round(1e6*len(a)/sum(a),3),over_30hz=sum(x>target for x in a),
                over_50ms=sum(x>50000 for x in a),over_100ms=sum(x>100000 for x in a),
                over_250ms=sum(x>250000 for x in a),
                p95_within_30hz=sorted(a)[math.ceil(.95*len(a))-1]<=target,
                abs_diff=dist(abs(x-y) for x,y in zip(a,a[1:])))

def reduce(folder):
    folder=confined(folder,I/"metrics")
    def load(name):
        return json.loads((folder/name).read_bytes())
    s=load("seat.json")
    terminal=s["terminal"]
    job=load("launch.json")
    rows=s["samples"]
    require(load("verdict.json")["ok"] and not s["faults"] and not terminal["returncode"],"Failed run excluded")
    require(terminal["desktop_closed"] and terminal["cleanup_ok"] and not terminal["observer_errors"],"Seat failure")
    require(s["windows"] and rows, "No observed window")
    for key,h in job["binaries"].items():
        require(digest(folder/"host"/key)==h,key)
    h={"case":job["case"],"level":job["level"],"low":job["low"],"client":s["windows"][-1]["client"],
       "window_ms":round(1000*s["windows"][0]["t"],1),
       "max_rss_mib":round(max(r[4] for r in rows)/2**20,2),"max_private_mib":round(max(r[2] for r in rows)/2**20,2)}
    memory={}
    for sec in (1,3,5,10,15,20,30,45,60,90,120):
        row=next((r for r in rows if r[0]>=sec),None)
        if row:
            memory[str(sec)]={"rss_mib":round(row[1]/2**20,2),"private_mib":round(row[2]/2**20,2),"cpu_s":row[3]}
    result={"method":"nearest rank ms, same-phase adjacent frames","headline":h,
            "sha256":job["sha256"],"probe":job["probe"],"affinity":s["affinity"],
            "memory":memory,"seed":job["seed"],"motion_quality":job.get("motion_quality"),"shader_cache_seed":job.get("warm_from"),
            "sync_ui":job.get("sync_ui"),"delta":job.get("delta")}
    if (folder/"health.json").is_file():
        host=load("health.json")
        a,b=host["before"],host["after"]
        cpu={k:round(b["cpu"][k]-t,4) for k,t in a["cpu"].items()}
        budget=cpu["user"]+cpu["system"]+cpu["idle"]
        require(budget>0 and b["stamp_ns"]>a["stamp_ns"],"Bad CPU interval")
        result["host_cpu"]={"all_pct":round(100*(1-cpu["idle"]/budget),2),
                            "game_pct":round(100*max(t[3] for t in rows)/budget,2),
                            "free_mib_before":round(a["free_mib"]),"free_mib_after":round(b["free_mib"])} 
    if job["case"]=="plain":
        require(job['probe'] is None and s['controls'][0]['posted'],"Control instrumentation")
        return result
    x=load("timing.json")
    require(x["ok"] and x["pid"]==terminal["pid"] and x["case"]==job["case"] and not x['failures'], "Unverified probe")
    require(x["config"] and all(not dev["user_args"] and not dev["test_profile"] and dev["display_override"] for dev in x["config"].values()), "Display sidecar inactive")
    origin=x["first_us"]-round(1e6*(x["first_unix"]-(terminal["creation_time"]/1e7-11644473600)))
    stamps=x["marks"]
    startup={k:round((stamps[k]-origin)/1000,3) for k in (
        "probe_enter","first_draw","startup_added","menu_draw","player_added","full_menu","ready_signal",
        "start_input","start_pressed","start_post","opening_wait","continue_input","continue_pressed","first_line",
        "prepare_script","session_script","player_request","title_work","staged_player","continue_enabled","continue_admitted",
        *(f"ring{i}_{k}" for i in (0,1) for k in ("busy","ready","hidden"))) if k in stamps}
    h["menu_ms"]=startup.get("menu_draw")
    h["ready_ms"]=startup.get("full_menu")
    h["line_ms"]=startup.get("first_line")
    def interval(a,b):
        return round((stamps[b]-stamps[a])/1000,3)
    intervals={}
    for a,b in (("start_input","start_pressed"),("start_input","start_post"),("start_input","first_line"),
                ("continue_input","continue_post"),("continue_input","first_line"),("continue_confirm","first_line"),
                ("return_input","return_post"),("return_input","returned"),("return_confirm","returned")):
        if a in stamps and b in stamps and stamps[b]>=stamps[a]:
            intervals[a+"→"+b]=interval(a,b)
    result.update(config=x["config"],startup_ms=startup,elapsed_ms=intervals,
        clock_drift_ms=round(1000*(x["last_unix"]-x["first_unix"])-(x["last_us"]-x["first_us"])/1000,3))
    if job.get("sync_ui"):
        want=int(job["sync_ui"]=="on")
        conf={k:f for k,t,fr,f in x["events"] if k.startswith("sync_")}
        for tag,desired in [("sync_set_done",want),("sync_restore_done",1)]:
            step=conf[tag]
            require(step["via_ui"] and step["closed"] and step["device"]["vsync"]==desired and step["device"]["fps_cap"]==60,
                    "Display UI did not apply or restore")
        body=x["config"]["body"]
        require(body["vsync"]==want and body["fps_cap"]==60,"Display control did not persist to gameplay")
        active=[v for v in x["samples"] if v["phase"] in ("intro","pair","pair_voice","noise","event","manual","save","load")]
        require(active and all(v["vsync"]==want and v["fps_cap"]==60 for v in active),"Display changed during gameplay")
        result["display_control"]={"gameplay_samples":len(active),"vsync":want,"fps_cap":60,"restore":True}
    groups=defaultdict(list)
    difference=defaultdict(list)
    frames=x["frames"]
    for a,b in zip(frames,frames[1:]):
        require(b[0]>=a[0],"non-monotonic clock")
        if a[1]==b[1]:
            groups[b[1]].append(b[0]-a[0])
    result["frame_ms"]={k:cadence(v) for k,v in groups.items()}
    for a,b,c in zip(frames,frames[1:],frames[2:]):
        if a[1]==b[1]==c[1]:
            difference[b[1]].append(abs(c[0]-2*b[0]+a[0]))
    for k,values in result["frame_ms"].items():
        values["abs_diff"]=dist(difference[k])
    result["motion_samples"]={}
    for row in x["samples"]:
        if not "bridge" in row:
            continue
        mode,active,paused,seeking=row["bridge"]
        record=result["motion_samples"].setdefault(row["phase"],dict(n=0,modes=[],active={},paused=0,seeking=0,cache_bytes=0))
        if mode not in record["modes"]:
            record["modes"].append(mode)
        record["n"]+=1
        record["paused"]+=int(bool(paused))
        record["seeking"]+=int(bool(seeking))
        for k,count in (active or {}).items():
            record["active"][k]=max(record["active"].get(k,-1),count)
        size=row.get("motion",{}).get("cache_bytes")
        if isinstance(size,(int,float)):
            record["cache_bytes"]=max(size,record["cache_bytes"])
    result["focus_samples"]={"n":sum("focus" in v for v in x["samples"]),
                             "unfocused":sum(v.get("focus") is False for v in x["samples"])}
    result["crossing"]=[]
    for a,b in zip(x["lines"],x["lines"][1:]):
        if (a["at"],b["at"])!=("s01_01a.sob/line-115","s01_02a.sob/line-10"):
            continue
        seq=[f[0] for f in frames if a["t"]<=f[0]<=b["t"]]
        require(seq[0]==a["t"] and seq[-1]==b["t"] and len(seq)>1,"Missing crossing endpoints")
        result["crossing"].append({"draw_to_draw_ms":round((b["t"]-a["t"])/1000,3),
                                    "gaps_ms":cadence(y-x for x,y in zip(seq,seq[1:]))})
    result["observer_callback_ms"]=dist(f[2] for f in frames)
    result["phases"]={}
    for name in groups:
        runs=[]
        old=None
        for f in frames:
            if f[1]==name:
                when=(f[0]-origin)/1e6
                if old!=name:
                    runs.append([when,when])
                else:
                    runs[-1][1]=when
            old=f[1]
        subset=[q for q in rows if any(a<=q[0]<=b for a,b in runs)]
        if not subset:
            continue
        result["phases"][name]={"n":len(subset),"rss_peak_mib":round(max(q[1] for q in subset)/2**20,2),
            "private_peak_mib":round(max(q[2] for q in subset)/2**20,2),
            "private_start_mib":round(subset[0][2]/2**20,2),"private_end_mib":round(subset[-1][2]/2**20,2),
            "number_of_intervals":len(runs)}
    result["line_state_to_draw_ms"]=dist(v["t"]-v["state"] for v in x["lines"] if 0<v["state"]<=v["t"])
    result["first_line_state_to_draw_ms"]=None
    if x["lines"] and 0<x["lines"][0]["state"]<=x["lines"][0]["t"]:
        result["first_line_state_to_draw_ms"]=round((x["lines"][0]["t"]-x["lines"][0]["state"])/1000,3)
    result["observer_frame_share_pct"]=round(100*x["observer_us"]/(x["last_us"]-x["first_us"]),4)
    result["longest_gaps"] = sorted(([round((b[0]-a[0])/1000,3),a[1],b[1],a[0]] for a,b in zip(frames,frames[1:])),reverse=True)[:15]
    result["cadence95"]=next((cadence(d["intervals"]) for name,_,_,d in x["events"] if name=="cadence"),None)
    calls=x["calls"]
    adv=[r for r in calls if not r.get("same")]
    result["input_ms"]={
        "all_post":dist(r["post"] for r in calls),
        "same_post":dist(r["post"] for r in calls if r.get("same")),
        "advance_post":dist(r["post"] for r in adv),"advance_state":dist(r["state"] for r in adv),
        "advance_draw":dist(r["draw"] for r in adv),
        "dispatch":dist(r["dispatch"] for r in adv),
        "two_actors_draw":dist(r["draw"] for r in adv if r["actors"]>=2),
        "playing_voice_draw":dist(r["draw"] for r in adv if r["voice"]),
        "new_stage_to_line":dist(r["draw"] for r in adv if r["changed"]),
        "new_stage_first_post":dist(r["stage_draw"] for r in adv if r["changed"])}
    result["trace"]=[(r["from"],r["to"]) for r in adv]
    result["line_trace"]=[r["at"] for r in x["lines"]]
    result["lines"]={"n":len(x["lines"]),"voice_playing":sum(r["voice_playing"] for r in x["lines"]),
        "two_actors":sum(r["actors"]>=2 for r in x["lines"]),
        "max_history":max([r["history"] for r in x["lines"]]+[0])}
    result["operations_ms"]={}
    for op in sorted({r["op"] for r in x["runs"]}):
        subset=[r for r in x["runs"] if r["op"]==op]
        require(all(r["verified"] for r in subset),op)
        result["operations_ms"][op]={k:dist(r[k] for r in subset if k in r) for k in ("direct_us","first_us","post_us","total_us","open_us") if k in subset[0]}
    result["modes"]={name:d for name,t,f,d in x["events"] if name in ("auto_cycle","skip_cycle")}
    result["cache_highwater"]={k:max(r[k] for r in x["samples"] if k in r) for k in
        ("tex_count","scenes","video_B","textures_B","static_B","pic_weak","pic_held","pic_scenes","base_B","preflight","retained_B","nodes") if any(k in r for r in x["samples"])}
    if adv:
        h["click_ms"]=result["input_ms"]["advance_draw"]
    if result["cadence95"]:
        h["cadence95_ms"]=result["cadence95"]["p95"]
    for k in ("api_save","api_load","ui_save","ui_load"):
        if k in result["operations_ms"]:
            h[k+"_ms"]=result["operations_ms"][k]["direct_us"]["p50"]
    return result

if __name__=="__main__":
    for label in sys.argv[1:]:
        output=I/"metrics"/label
        r=reduce(output)
        print(json.dumps(r["headline"],ensure_ascii=False))
