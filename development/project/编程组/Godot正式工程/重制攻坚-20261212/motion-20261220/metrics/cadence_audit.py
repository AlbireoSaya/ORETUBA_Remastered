"""Independent process/pre/post cadence audit. Keep frequency changes out of normal series."""
import json
import sys
from compare import read
from summarize import cadence
from seat import require

def inspect(label):
    s,j,x=read(label)
    require(j["case"]=="cap", "Expected an isolated cap study")
    result={}
    batch=None
    restored=None
    for name,t,frame,data in x["events"]:
        if name=="cap_start":
            require(not batch,"Unclosed batch")
            batch={k:[] for k in ("p","pre","post")}
            dev=data["device"]
            tag=data["label"]
            require(data["at"]=="s01_02a.sob/line-95" and dev["focused"] and
                    [dev["fps_cap"],dev["vsync"]]==data["expected"], "Wrong initial state")
        elif name=="restored":
            restored=data
        elif batch and name in batch:
            if name=="post":
                require(data["focus"],"Lost focus")
            batch[name].append((frame,t,data.get("drawn")))
        elif name=="cap_end":
            require(data["device"]==dev and tag==data["label"] and data["at"]=="s01_02a.sob/line-95","Changed state")
            stages={}
            for kind,rows in batch.items():
                require(len(rows) in (72,73), "Expected 72 or 73 frame points")
                require(all(b[0]==a[0]+1 for a,b in zip(rows,rows[1:])), "Process frame gap")
                if kind=="post":
                    require(all(b[2]==a[2]+1 for a,b in zip(rows,rows[1:])), "Draw frame gap")
                stages[kind]=cadence(b[1]-a[1] for a,b in zip(rows,rows[1:]))
            close=cadence(data["intervals"])
            require(close["n"]==72, "Missing post samples")
            result[tag]={"cap":dev["fps_cap"],"vsync":dev["vsync"],"post":close,"details":stages}
            batch=None
    require((list(result) in (["A","B","C","A2"],["A","B","C","A2","D"])) and
            restored["fps_cap"]==60 and restored["vsync"]==1 and restored["focused"],"Missing restoration")
    return result

if __name__=="__main__":
    print(json.dumps(inspect(sys.argv[1])))
