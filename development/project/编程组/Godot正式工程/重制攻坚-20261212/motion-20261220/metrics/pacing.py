"""Frame-boundary decomposition. The draw interval is not a GPU counter."""
import json
import sys
from collections import defaultdict
from compare import read
from seat import require
from summarize import dist,cadence

def phases(x):
    old=x["case"]=="cap"
    out=defaultdict(list)
    last={}
    for name,t,seq,v in x["events"]:
        if old:
            if name=="cap_start":
                label=v["label"]
                last={}
            elif name=="p":
                last={"process":t,"seq":seq}
            elif name=="pre" and last and seq==last["seq"]:
                last["pre"]=t
            elif name=="post" and last and seq==last["seq"] and "pre" in last:
                out[label].append((seq,v["drawn"],last["process"],last["pre"],v["tick"]))
        elif name=="pace":
            out[v["phase"]].append((seq,v["drawn"],v["process"],v["pre"],v["post"]))
    return out

def intervals(x):
    out={}
    for tag,rows in phases(x).items():
        if len(rows)<8:
            continue
        seq=[(a,b) for a,b in zip(rows,rows[1:]) if b[0]==a[0]+1 and b[1]==a[1]+1]
        if not seq:
            continue
        d=[(b[2]-a[4],b[3]-b[2],b[4]-b[3]) for a,b in seq]
        require(all(min(row)>=0 for row in d), "Non-monotonic frame")
        out[tag]={"interval":cadence(sum(row) for row in d),"post_to_process":dist(row[0] for row in d),
                  "process_to_pre":dist(row[1] for row in d),"pre_to_post":dist(row[2] for row in d)}
    return out

def inspect(label):
    s,j,x=read(label)
    require(j["case"]=="cap" or j.get("variant")=="pacing","Require an instrumented timing run")
    screen=[(t,v["phase"],v["device"]) for k,t,_,v in x["events"] if k=="display_transition"]
    if j["case"]!="cap":
        require(screen and all(d["focused"] for _,_,d in screen),"Missing focus or screen information")
    endpoints=[]
    if j["case"]=="event":
        endpoints=[v for k,_,_,v in x["events"] if k in ("event_first_frame","event_preload_end")]
        require(len(endpoints)==2*j["loops"] and all(k==endpoints[0] for k in endpoints),"Changed or missing event display points")
    return {"windows":screen,"points":endpoints,"segments":intervals(x)}

if __name__=="__main__":
    print(json.dumps({k:inspect(k) for k in sys.argv[1:]}))
