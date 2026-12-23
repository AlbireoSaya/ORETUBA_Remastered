"""Reconcile the three completed story segments from handoff07, guarded by their actual nonzero exits."""
from compression import zstd
import hashlib
import re
import struct
import json
from pathlib import Path
import relay
import batch_readback
from regress import WORK,HERE,DATA,read,sha,need,emit,exact

PCK="be9f60fb269b427598fa4ac31bfe1ee5ed1d4c4719efda06e89db839d94f81b2"
DELTA="d299a55273076f017717f99f7f901ab6b4c5fc6b10a3cca9f8cd3fba2f81d341"
PIN={
    "handoff07/run.json":"07591a6c85f760aac50dfc42bb6065bc925ec61886ea1a70dc0e5334ef2283ca",
    "handoff07/handoff/result.json":"04cc6429e3515c5cda7b7994308276a571629c0244f038ab2eda66559de66ae8",
    "handoff07/handoff/seat.json":"c0b225dd988642300c417083bc3f54fc32c5010f3b1e9adb7f9d0061d37bc9b7",
    "post07/run.json":"8c8ef9642e7d873c907db6b3576ff4c0d7dc4b6878d6133b2eae2c04f0333190",
    "post07/post/seat.json":"898d1e2482f5ee84534de1d24d98de1cc1dac5c9971f9ec83d1d06f9434bdb48",
    "post07/post/result.json":"540ae17a0ddc54f174934fd99d650f9c1a54bcfc47b260795e4ea996d1aeaedb",
    "post07/post/actors-qa.json":"5f474ec90294b7ee50bdd27a74d5981f981d88700ca844d049cb890d5ffce569",
    "post07/post/scheduled-loads.json":"cff40614a679000e6ef00a6a11da5f7b980b458f8808e7e1931ec2f322b3dcff",
    "guard07-story-v1.json":"2ece1714e03bd133ebe0842f9eb943d96e48946e1fc708b6b42744ef8ffbfa0d",
}

def trial(name,code):
    d=exact(WORK/(name+"07")/name,WORK)
    run=read(d.parent/"run.json")
    seat=read(d/"seat.json")
    t=seat["terminal"]
    need(t["returncode"]==code and t["desktop_mode"]=="private" and t["desktop_closed"] and t["cleanup_ok"]
         and not t["timed_out"] and not seat["faults"],name)
    v=read(d/"result.json")
    need(v["case"]==name and v["all_ages"] and v["pin"]==run["pck"]==PCK and run["delta"]==DELTA
         and run["version"]=="combined07" and run["mode"]=="live","version")
    host=d.parent/"host"
    need(sha(d.parent/"probe.gd")==run["probe"] and all(sha(exact(host/p,host))==value
         for p,value in run["files"].items()),"host")
    need(not any(msg in (d/"game.log").read_text("utf8",errors="replace") for msg in ("SCRIPT ERROR","Parse Error:")),"log")
    return d,v

def raw_slot(p):
    data=p.read_bytes()
    fmt,meta,n=struct.unpack_from("<III",data)
    need(fmt==0x57534602 and len(data)==12+meta+n and n>0,"save format")
    return zstd.decompress(data[12+meta:])

def navigation(d):
    folder=d/"roaming/Wingless/Candidate-20261212-RC02/formal-saves-cleared"
    name=b"OT:s02_13b.sob"
    bank=exact(DATA/"chapter-entry/chapter-entry-r01.bin")
    need(sha(bank)==relay.BANK,"entry bank")
    source=bank.read_bytes()
    start=source.index(name)
    pos=source.index(b"\x28\xb5\x2f\xfd",start)
    n=struct.unpack_from("<I",source,pos-4)[0]
    row=zstd.decompress(source[pos:pos+n])
    need(len(row)==48556 and b"line-15" in row and b"HIY05" in row and b"HIY05I" not in row
         and b"0.0\x00" not in row and b"0\x00\x00\x00" in row[row.index(b"layers"):row.index(b"layers")+36],"native line 15")
    report={}
    key=b"\x04\x00\x00\x00\x03\x00\x00\x000.0\x00"
    for tag,step in (("auto-03",15),("auto-04",17),("profile",17),("slot-09",65),("slot-12",79)):
        fn=exact(folder/(tag+".a.save"),folder)
        data=raw_slot(fn)
        ix=data.index(name,data.index(b"visits\x00")) if tag=="profile" else 0
        loc=data.index(b"s02_13b.sob",ix+(len(name) if tag=="profile" else 0))
        need(loc-ix<1000 and b"step" in data[loc+11:loc+30] and
             data[loc+32:loc+39]==("line-"+str(step)).encode("ascii"),"bookmark "+tag)
        entry=dict(sha=sha(fn),step=step,reference_offset=loc)
        if tag.startswith("slot"):
            points=[m.start() for m in re.finditer(re.escape(key),data)]
            need(len(points)==4 and all(b"9031c245dd34c67cae5eddd6612f95a2f6cb3a94c14aeb2e83584a17547f8df0" in data[p:p+220] for p in points),"stale layer")
            entry["float_alias_offsets"]=points
        report[tag]=entry
    return report

def otr_frames(d, take, files):
    import numpy as np
    from PIL import Image
    direct=take["runs"]["direct"]["frames"]
    crop=direct[0]["crop"]
    def sample(frame):
        name=frame["file"]
        need(frame["crop"]==crop and frame["bg"]=="bg41a" and set(frame["keys"])<={"asu02","asu02j"}
             and len(frame["keys"])==1 and frame["where"][:2]==["OTR","s03c_06a.tob"]
             and frame["where"][2] in ("line-75","line-76") and files[name]==sha(exact(d/name,d)),"otr crop")
        with Image.open(d/name) as im:
            return np.asarray(im)[:,:,:3].astype("float64")
    old=sample(direct[1])
    end=next(r for r in direct if r["clock"]["on"] and r["clock"]["elapsed"]>=150 and r["where"][-1]=="line-76" and "file" in r)
    new=sample(end)
    changed=np.max(np.abs(new-old),axis=2)>80
    need(changed.sum()>500,"insufficient endpoint contrast")
    a,b=old[changed],new[changed]
    delta=b-a
    items={}
    for k,value in take["runs"].items():
        rows=[]
        for r in value["frames"]:
            if not r.get("file"):continue
            rgb=sample(r)[changed]
            m=r["clock"]
            row={"frame":r["frame"],"ms":m.get("elapsed") if m.get("on") else None,
                 "new":round(float(np.sum((rgb-a)*delta)/np.sum(delta*delta)),6),
                 "mae_old":round(float(np.abs(rgb-a).mean()),4),"mae_new":round(float(np.abs(rgb-b).mean()),4),
                 "slots":m.get("slots",[]),"fast":r.get("fast")}
            rows.append(row)
        items[k]=rows
    return dict(crop=crop,start=direct[1]["frame"],end=end["frame"],pixels=int(changed.sum()),runs=items)

def summarize():
    need(all(sha(exact(WORK/k,WORK))==v for k,v in PIN.items()),"take pins")
    d,v=trial("handoff",11)
    need(v["profile"]=="cleared" and not v["ok"] and v["errors"]==["reverse.formal-entry"] and
         [k for k,b in v["checks"].items() if not b]==v["errors"],"stop")
    need(set(v["takes"])=={"otr","mixed","filter"},"case set")
    out={"tool":sha(Path(__file__)),"evidence":PIN,"pck":PCK,"release_pass":False,"segment":{},
         "return_codes":{"guard":19,"post":19,"handoff":11},"not_reached":"reverse","bookmarks":navigation(d)}
    g=read(WORK/"guard07-story-v1.json")
    need(g["story_ok"] and not g["combined_pass"] and g["process_exit"]==19,"guard")
    out["guard"]={k:g[k] for k in ("story_ok","same_seed_and_14_cards","pixels","checks","original_failure")}
    p,post=trial("post",19)
    q=read(p/"actors-qa.json")
    loads=read(p/"scheduled-loads.json")
    need(post["ok"] and q["all_ages"] and q["prior"]==loads["story"]==sha(p/"result.json")
         and loads["actors"]==sha(p/"actors-qa.json")
         and q["script"]==sha(p.parent/"host/actors_qa.gd")
         and len(loads["loaded"])==5 and all(s["ok"] and sha(p.parent/"host"/k)==s["sha"] for k,s in loads["loaded"].items()),"post loads")
    s=q["test"]["turns"]["sizes"]
    need(len(s["observed"])==s["truncate_first"]==182 and s["vs_identity"]==105 and
         q["test"]["errors"]==["vita/"+str(i)+"/"+tag for i in (45069,49281) for tag in ("before-handoff","instant")],"atlas")
    out["post"]={"compiled":loads["loaded"],"errors":q["test"]["errors"],"sizes":{k:v for k,v in s.items() if k!="observed"}}
    for name,item in v["takes"].items():
        target=exact(d/(name+".json"),d)
        need(item["sha256"]==sha(target),"segment SHA")
        take=read(target)
        home=take["cards"][-1]
        need(take["case"]==name and home["tag"]=="home" and not home["voice"].get("playing")
             and take["released"] and item["released"] and take["fast_accepted"] and home["live_nodes"]==home["actor_count"]==0
             and item["frames"]==take["intervals"]==sum(len(t["frames"]) for t in take["runs"].values()),"release")
        checked=relay.inspect(d,take)
        summary=batch_readback.take(name,take,checked)
        summary.update(item,images=checked["images"])
        if name=="otr":
            px=otr_frames(d,take,checked["images"])
            rows={k:[r for r in vs if r["ms"] is not None] for k,vs in px["runs"].items()}
            need([r["new"] for r in rows["direct"]]==[0,0,1,1,1,1] and px["pixels"]==30824
                 and len(rows["fast"])==4 and all(abs(r["new"]-r["ms"]/300)<.004 and not r["slots"] for r in rows["fast"]),"OTR fade")
            summary["otr_pixels"]=px
            summary["restored_layers"]={k:[t["layers"],t["after_wire"]["layers"]] for k,t in take["saved"].items()}
        if name=="mixed":
            need(all(summary["timing"][k]["pose_correct"] and summary["timing"][k]["native_consistency"]
                 and not summary["timing"][k]["delayed"] for k in ("direct","fast")),"mixed")
        if name=="filter":
            origins=[k for k in take["path"] if k[0][-1]=="g08:ot_s02_13b:stage[3]"]
            need(len(origins)>=1 and not checked["images"] and set(take["saved"]["anchor"]["layers"])=={"0","0.0"},"filter")
            summary["first_alias_origin_candidate"]=origins[0]
            summary["alias_layers"]={k:t["layers"] for k,t in take["saved"].items()}
        out["segment"][name]=summary
    return json.loads(json.dumps(out,allow_nan=False))


def main():
    obj=summarize()
    dst=WORK/"handoff07-review-v1.json"
    if not dst.exists():emit(dst,obj)
    need(read(dst)==obj,"sealed result")
    print(dst.name,sha(dst))


if __name__=="__main__":
    main()
