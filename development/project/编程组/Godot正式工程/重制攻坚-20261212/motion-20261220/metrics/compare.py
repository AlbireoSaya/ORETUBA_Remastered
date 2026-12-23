"""Read-only comparison of isolated runs. Never launches a game."""
import json
import re
import sys
from statistics import median
from run import OUT, require, confined, digest
from summarize import reduce,dist

def read(label):
    require(re.fullmatch(r"[a-z0-9][-a-z0-9_]{0,42}",label), "Expected one run ID")
    d=confined(OUT/label,OUT)
    def load(k):
        return json.loads((d/(k+".json")).read_bytes())
    summary=reduce(d)
    launch=load("launch")
    data=load("timing") if launch["probe"] else {}
    return summary,launch,data

def diagnostic(x):
    """Take differences only across the indicated transition. No addition of nested times."""
    prev=None
    diffs=[]
    for key,at,frame,d in x["events"]:
        if key!="diagnostic":
            continue
        if prev is not None:
            t,ref=prev
            delta={}
            for kind,objects in d["peek"].items():
                for name,end in objects.items():
                    base=ref["peek"].get(kind,{}).get(name,{})
                    change={k:end[k]-base.get(k,0) for k in ["count","us","units"] if k in end}
                    if any(change.values()):
                        delta[kind+"."+name]=change
            diffs.append({"before":ref["tag"],"after":d["tag"],"source":ref["at"],"target":d["at"],
                          "duration_us":at-t,"diff":delta})
        prev=(at,d)
    return diffs

def comparable(label):
    s,j,x=read(label)
    require(j["probe"] and not j["warm_from"], "Use only fresh, instrumented examples")
    dev={k:dict(v) for k,v in s["config"].items()}
    if j.get("sync_ui"):
        require(s.get("display_control",{}).get("restore"),"Unverified display control")
        dev["body"]["vsync"]="controlled"
    require(all(y["focused"] for y in dev.values()), "Lost menu or body focus")
    require(all(y.get("focus",True) for y in x["samples"]), "Lost focus during the run")
    ident={k:j[k] for k in ("case","level","loops","seed","seat","runner","probe","low")}
    ident.update(affinity=s["affinity"][0]["effective"],display_trial=bool(j.get("sync_ui")),
                 pair_api=j.get("pair_api",False),hold_ms=j.get("hold_ms",0),
                 config=dev,trace=s["trace"],api=[(r["op"],r.get("from"),r["to"]) for r in x["runs"]],
                 binary={k:h for k,h in j["binaries"].items() if k.endswith((".exe",".dll",".gd",".cfg"))},
                 scenes=[(v["at"],v["stage"],v["actors"]) for v in x["lines"] if v["phase"]=="manual"])
    elapsed=s["elapsed_ms"]
    obs=dict(label=label,sha256=j["sha256"],motion_quality=j.get("motion_quality"),sync_ui=j.get("sync_ui"),headline=s["headline"],startup=s["startup_ms"],
             elapsed=elapsed,observer=s["observer_callback_ms"],observer_pct=s["observer_frame_share_pct"],
             drift_ms=s["clock_drift_ms"],cadence95=s["cadence95"],inputs=s["input_ms"],gaps=s["longest_gaps"][:5],
             holds={k:v for k,v in s["frame_ms"].items() if k in ("title","noise","pair","pair_voice","intro","before_scene","event","before_event")},
             op=s["operations_ms"],crossing=s["crossing"],timing=digest(OUT/label/"timing.json"))
    return ident,obs,x

def compare(labels):
    require(labels and len(labels)==len(set(labels)),"Expected distinct IDs")
    group=None
    controls=[]
    series={}
    for label in labels:
        ident,obs,x=comparable(label)
        if group is None:
            group=ident
        require(ident==group,"Different conditions: "+label+" "+str([k for k in ident if group[k]!=ident[k]]))
        controls.append(obs)
        pair=(obs["sha256"],obs["motion_quality"],obs["sync_ui"])
        bucket=series.setdefault(pair,{})
        def add(key,t):
            if t is not None:
                bucket.setdefault(key,[]).append(t)
        for k,t in obs["elapsed"].items():
            add(k,t*1000)
        for r in x["runs"]:
            for name in ("direct_us","post_us","total_us"):
                add(r["op"]+"_"+name[:-3],r.get(name))
        adv=[r for r in x["calls"] if "draw" in r]
        for i,r in enumerate(adv):
            for k in ("dispatch","state","draw","stage_draw"):
                add(k,r.get(k))
            add("first_draw" if i==0 else "next_draw",r["draw"])
        for event in obs["crossing"]:
            add("crossing",event["draw_to_draw_ms"]*1000)
            add("crossing_peak_gap",event["gaps_ms"]["max"]*1000)
        if obs["cadence95"]:
            add("cadence95_p95",obs["cadence95"]["p95"]*1000)
    return {"ident":group,"runs":controls,"by_pack":[{"sha256":h,"motion_quality":mode,"sync_ui":sync,
        "series_ms":{k:dict(dist(v),median=round(median(v)/1000,3)) for k,v in bucket.items()}}
        for (h,mode,sync),bucket in series.items()]}

if __name__=="__main__":
    if sys.argv[1]=="trace":
        result={k:diagnostic(read(k)[2]) for k in sys.argv[2:]}
    else:
        result=compare(sys.argv[1:])
    print(json.dumps(result,ensure_ascii=False))
