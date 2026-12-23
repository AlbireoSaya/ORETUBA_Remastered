"""Build or verify a small evidence manifest without copying the live game or test profile."""
import argparse
import json
import os
import re
from run import HERE,OUT,I,digest,check,require,confined,write
from compare import read
from cadence_audit import inspect

def entry(label):
    s,j,x=read(label)
    d=confined(OUT/label,OUT)
    files=["launch.json","seat.json","game.log","verdict.json","summary.json"]
    if x:
        files.append("timing.json")
    if (d/"health.json").exists():
        files.append("health.json")
    saved=json.loads((d/"summary.json").read_bytes())
    require(saved["headline"]==s["headline"],f"Summary changed {label}")
    record={"case":j["case"],"level":j["level"],"cpu":s["affinity"][0]["effective"],
            "files":{k:check(d/k) for k in files},"probe":j["probe"],"runner":j["runner"],
            "seat":j["seat"],"pack":j["sha256"],"quality":j.get("motion_quality"),"warm":j["warm_from"],
            "headline":s["headline"],"elapsed":s.get("elapsed_ms"),"drift_ms":s.get("clock_drift_ms")}
    if not x:
        return record
    require(all(v["focused"] for v in s["config"].values()) and not s["focus_samples"]["unfocused"],"Focus lost "+label)
    if j.get("variant")=="pacing":
        from pacing import inspect as inspect_pacing
        timings=inspect_pacing(label)
        require(timings["segments"],"No contiguous drawing intervals")
        record["pacing"]=timings
    if j.get("variant")=="crossing":
        cross=[(v["tag"],v["at"]) for k,_,_,v in x["events"] if k=="diagnostic" and v["tag"].startswith("cross_")]
        require(cross==[("cross_before","s01_01a.sob/line-115"),("cross_after","s01_02a.sob/line-10")],"Missing method samples")
    if j.get("variant") in ("queue","locked"):
        queue=[v for k,_,_,v in x["events"] if k=="startup_queue"]
        require(queue,"No startup samples")
        record["queue_observations"]=len(queue)
    if j.get("variant")=="natural":
        holds=[(row[1],row[0]) for row in x["frames"] if row[1]=="pose_hold"]
        require(holds and s["phases"]["pose_hold"]["number_of_intervals"]==2,"Missing natural transition hold")
    if j["case"]=="cap":
        record["diagnostic"]={k:v["post"] for k,v in inspect(label).items()}
    if j["case"]=="trip":
        require(s["cadence95"]["n"]==48 and len(s["crossing"])==1 and
                [r["op"] for r in x["runs"]]==["api_save","api_load","api_save","api_load","log_jump","flow_jump"],
                "Bad comparison trace")
    if j["case"] in ["intro","noise","pair","repeat","scene","event"]:
        require(sum(op["op"]=="ui_save" for op in x["runs"])==j["loops"] and
                sum(op["op"]=="ui_load" for op in x["runs"])==j["loops"],"Not all loops completed")
    if j["case"] in ["intro","repeat"]:
        require(s["modes"]["auto_cycle"]["active"] and s["modes"]["skip_cycle"]["active"],"Reading modes")
    if j["case"]=="pair":
        require(s["input_ms"]["two_actors_draw"]["n"]==j["loops"]*(2 if j.get("pair_api") else 1),"Missing two-actor line")
        if j.get("pair_api"):
            require(s["operations_ms"]["pair_api_load"]["post_us"]["n"]==j["loops"],"Missing direct 938 load")
    if j["case"]=="event":
        require(sum(k=="event_seen" and v["at"]=="s04_13b.sob/line-89" for k,_,_,v in x["events"])==j["loops"],
                "Missing ordinary event")
        require(s["input_ms"]["new_stage_to_line"]["n"]==j["loops"],"Missing event change")
    if j["case"]=="scene":
        require(s["input_ms"]["new_stage_to_line"]["n"]==j["loops"],"No stage change")
    if j["case"]=="page":
        require(any(k=="page_result" and v.get("focus") for k,_,_,v in x["events"]),"Page validation")
    record.update(frame_count=len(x["frames"]),focus=s["focus_samples"],motion=s["motion_samples"],
                  display=s.get("display_control"),health=s.get("host_cpu"),
                  observer_pct=s["observer_frame_share_pct"],crossing=s["crossing"],
                  cadence95=s["cadence95"],startup=s["startup_ms"],inputs=s["input_ms"])
    return record

def failed_labels(labels):
    """Keep abnormal exits visible without including them in successful distributions."""
    out={}
    for label in labels:
        require(re.fullmatch(r"[a-z0-9][-a-z0-9_]{0,42}",label),"Unexpected run name")
        root=confined(OUT/label,OUT)
        def load(k):
            p=root/(k+".json")
            return json.loads(p.read_bytes()) if p.is_file() else {}
        case,seat,data,verdict=map(load,["launch","seat","timing","verdict"])
        t=seat["terminal"]
        require(t["cleanup_ok"] and t["desktop_closed"] and t["desktop_handle_closed"],"Failed isolation")
        require(not verdict.get("ok") and (seat["faults"] or t["timed_out"] or verdict.get("errors") or data.get("reason") or data.get("failures")),"Unsubstantiated exception")
        require(not (root/"summary.json").exists(),"Conflicting success and failure")
        if data:
            require(data["pid"]==t["pid"] and data["case"]==case["case"],"Run identity")
        files={k:check(root/k) for k in ["launch.json","timing.json","seat.json","verdict.json","health.json","game.log"] if (root/k).is_file()}
        out[label]={"pack":case["sha256"],"case":case["case"],"probe":case["probe"],"timed_out":t["timed_out"],
                    "guard_faults":seat["faults"],"returncode":t["returncode"],"errors":verdict.get("errors"),
                    "phase":data.get("phase"),"reason":data.get("reason"),"failures":data.get("failures"),
                    "frames":len(data.get("frames",[])),"affinity":seat["affinity"],"files":files}
    return out

def build(labels,failed=()):
    require(labels and len(labels)==len(set(labels)),"Use distinct runs")
    sources={f.name:digest(f) for f in sorted(HERE.iterdir()) if f.suffix in {".py",".gd",".gdinc"} or f.name in ("fixtures.json","event.json")}
    require(not (set(failed)&set(labels)) and len(failed)==len(set(failed)),"Ambiguous label classification")
    return {"schema":2,"sources":sources,"runs":{l:entry(l) for l in labels},"excluded":failed_labels(failed)}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("labels",nargs="*")
    ap.add_argument("--failed",nargs="*",default=[])
    args=ap.parse_args()
    require(re.fullmatch("[a-z0-9_-]{1,36}",args.name),"Bad receipt name")
    confined(OUT)
    p=OUT/("evidence-"+args.name+".json")
    if args.labels:
        require(not os.path.lexists(p),"Manifest is append-only")
        result=build(args.labels,args.failed)
        write(p,result)
    require(p.resolve(strict=True)==p,"Unexpected link")
    old=json.loads(p.read_bytes())
    require(old==build(list(old["runs"]),list(old["excluded"])),"Evidence or source changed")
    print(p.name,len(old["runs"]),digest(p))

if __name__=="__main__":
    main()
