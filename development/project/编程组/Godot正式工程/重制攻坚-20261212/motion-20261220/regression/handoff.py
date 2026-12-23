"""Four independent cleared chapter transitions in one runtime. Disjoint slots, immutable per-title returns."""
import argparse
import hashlib
from pathlib import Path

import combined
import isolate
import relay
import relay_otr
from regress import HERE,I,leaf,sha,read,need,exact

GROUPS=("otr","mixed","filter","reverse")
PART=HERE/"handoff.gdpart"


def source():
    seed=relay_otr.source()
    need(hashlib.sha256(seed).hexdigest()=="17cebb9d7cee326971d78ebcf17d5085bdf3b86e7708a29c7a3273b7fde9c44a","OTR native")
    text=seed.decode("utf8")
    for old,new in (
        ('\t\t"front":await opening()','\t\t"handoff":await run_handoff()'),
        ('func check(ok:bool,label:String)->bool:\n','func check(ok:bool,label:String)->bool:\n\tlabel=_prefix+label\n'),
        ('var key:String=game.Storage.slot_key(i+1)','var key:String=game.Storage.slot_key(_slot_base+i+1)'),
    ):
        need(text.count(old)==1,"relay anchor")
        text=text.replace(old,new)
    return text.encode("utf8")+b"\n"+PART.read_bytes()


def inspect(job,v):
    need(set(v["takes"])==set(GROUPS),"takes")
    groups={}
    all_pictures={}
    slots=set()
    for i,name in enumerate(GROUPS):
        signature=v["takes"][name]
        path=exact(job/(name+".json"),job)
        need(sha(path)==signature["sha256"] and signature["released"],"sealed separate title")
        trial=read(path)
        need(trial["case"]==name and trial["released"] and trial["base"]==i*4 and
             trial["cards"][-1]["tag"]=="home" and not trial["cards"][-1]["live_nodes"] and
             trial["cards"][0]["tag"]=="previous","unexpected reuse")
        for ticket in trial["saved"].values():
            need(ticket["slot"] not in slots,"reused slot")
            slots.add(ticket["slot"])
        entry=relay.inspect(job,trial)
        need(not set(all_pictures).intersection(entry["images"]),"repeated frame")
        all_pictures.update(entry["images"])
        entry["take_sha256"]=signature["sha256"]
        groups[name]=entry
    need(len(all_pictures)==len(list(job.glob("frame_*.png"))),"foreign frame")
    return dict(takes=groups,frame_count=len(all_pictures),slots=sorted(slots),scope="Independent returns, not a judgment of visual quality.")


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=leaf)
    cli.add_argument("version",type=leaf)
    cli.add_argument("sha")
    cli.add_argument("--delta",required=True)
    cli.add_argument("--mode",choices=("live","off"),default="live")
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    a.case="handoff"
    checks=isolate.configure()
    checks["scenes"]={name:relay.inputs(name) for name in GROUPS}
    content=source()
    combined.parse_gd(content)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),HERE/"relay.py",HERE/"relay_otr.py",HERE/"isolate.py",HERE/"combined.py",relay.EXTRA,PART)}
    checks["trial"]["generated"]=hashlib.sha256(content).hexdigest()
    pack,side=combined.candidate(a.version,a.sha,a.mode,a.delta)
    modules=read(exact(I/"release"/a.version/"delta.json",I/"release"))["modules"]
    need(any(m.startswith(("performance:mix04:","performance:mix05:")) for m in modules),"require filter-capable package")
    if a.label=="audit":
        print(checks["trial"])
        return
    job,r=relay.launch(a,content,checks,pack,side)
    result=inspect(job,r)
    isolate.close(job,result)
    print("TAKES",result["frame_count"],[(k,g["runs"]["direct"]["internally_consistent"]) for k,g in result["takes"].items()])


if __name__=="__main__":
    main()
