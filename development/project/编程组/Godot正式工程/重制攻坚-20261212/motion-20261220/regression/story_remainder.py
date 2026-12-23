"""Fresh title -> sanctioned HIY window -> storage failure/retry only. Existing failed record remains immutable."""
import argparse
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import isolate
import combined
from regress import F,HERE,WORK,USER,ASSET,sha,read,copy,exact,need
import story_cutover as sc
import story_cutover_review as prev
import hiy_window02 as hw

LABEL="storyrest01"
CASE="candidate"
PART=HERE/"story_remainder.gdpart"
PINS={
    HERE/"story_cutover_review.py":"c0c61bb896af5e20ba7529be0b759682bf35a461f2335f06f016f630fc8f2154",
    HERE/"story_cutover.py":"063fcd0b614aabbcf407d8806ea3280d77515bc2a97d161d5b2784ee41357a12",
    PART:"93f96a2d7a10d8175a3c27b89275f9d7228431ac3ffcc7a3126ad9d5802cc13b",
    sc.PART:"93b9a065cc3268bd8e221d3c9c4a99d780f6f4bcffa9de37f12eaa87e68ebd4d",
    sc.H/"hiy_window02.py":"65e4342314667a253ad75084c7623ff1da67b03ab5fe07253b906d74ad53e26c",
    sc.H/"hiy_window02.gdpart":"764c9f43c8b8d12facb2c8f825b6d5f39cbad7cbff8b74575e09187b69dbc34f",
    prev.RECEIPT:"a2ef7ce0caea46476f68c0d91403241beb6b66393e460d2b29f980163e42eae4"
}

def assemble():
    checks=isolate.configure()
    for p,s in PINS.items():need(sha(exact(p))==s,p)
    need(Path(hw.__file__).resolve()==sc.H/"hiy_window02.py" and hw.PART==sc.H/"hiy_window02.gdpart","HIY source")
    current=prev.review()
    need(current==read(prev.RECEIPT) and current["trials"]["storyprod01"]["rc"]==11,"original observations")
    checks["production"]=current["production"]
    checks["supplement"]={p.name:k for p,k in PINS.items()}
    checks["supplement"][Path(__file__).name]=sha(Path(__file__).resolve())
    checks["donor"]=prev.DONOR_SHA
    storage=sc.PART.read_text("utf8")
    tail=storage[storage.index("class SaveChecks extends Node:"):].encode("utf8")
    source=isolate.merged(PART,CASE,"_cut_resume")+b"\n\n"+tail
    merged=hw.attach(source,case=CASE)
    old=b'\t\tif not check(await _hw_run(),"hiy-window"):\n\t\t\tfinish()\n\t\t\treturn'
    new=b'\t\tcheck(await _hw_run(),"hiy-window")\n\t\tcheck(await _cut_storage(),"store-failure-protection")'
    need(merged.count(old)==1,"changed HIY host hook")
    raw=merged.replace(old,new,1)
    need(tail in raw and raw.count(b"save_png(")==1 and b"final_story()" not in raw,"narrow scope")
    checks["hiy_window"]=hw.inputs(raw)
    combined.parse_gd(raw)
    checks["generated"]=hashlib.sha256(raw).hexdigest()
    return raw,checks

def seed(job,env):
    location=exact(job/"roaming"/USER/"formal-saves-cleared",job)
    target=location/prev.DONOR.name
    need(not any(location.iterdir()) and sc.independent(prev.DONOR),"independent cleared domain")
    copy(prev.DONOR,target,prev.DONOR_SHA)
    need(sc.independent(target) and not target.samefile(prev.DONOR),"isolated donor")

def inspect(job,r):
    saves=exact(job/"roaming"/USER/"formal-saves-cleared",job)
    need(not (saves.parent/"formal-saves").exists() and
         all(sc.independent(p) for p in saves.rglob("*") if p.is_file()),"isolated saves only")
    target=saves/prev.DONOR.name
    need(sha(prev.DONOR)==sha(target)==prev.DONOR_SHA and not target.samefile(prev.DONOR)
         and sha(job.parent/"host"/ASSET)==sc.SIDE,"unchanged manual slot and package")
    need(r["slot_origin"]==dict(key="slot-31",sequence=1,backup=False,headers=1,domain="cleared",
         where=["OT","s03_03e.sob","line-415"],sha256=prev.DONOR_SHA),"donor")
    need(len(r["cards"])==1 and r["cards"][0]["tag"]=="home" and r["checks"]["home"]
         and r["checks"]["hiy-window"] and r["checks"]["store-failure-protection"],"independent checks")
    area=r["fault_host"]
    need(area["home"] and area["mode"]=="cleared" and area["slot"]==prev.DONOR_SHA
         and area["hiy_passed"],"real title after HIY")
    observed=r["protected"]
    need(observed["ok"] and observed["slot_sha"]==prev.DONOR_SHA and observed["preserved"]
         and observed["bad_over_good"]==[False,1,False,1] and not observed["empty"] and
         [i[1:] for i in observed["writes"]]==[["blocked",False],["ready",True],["choice",False],["choice",True]]
         and not observed["line_after_denial"] and not observed["choice_after_denial"]
         and len(observed["feedback"])==2,"generation or retry")
    need(read(job.parent/"run.json")["checks"]["production"]==read(prev.RECEIPT)["production"],"candidate")
    return dict(first=sha(prev.RECEIPT),failed_original=prev.META["storyprod01"][2],
                source=prev.DONOR_SHA,storage=observed,hiy_window=hw.assess(job,r))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("label",choices=[LABEL])
    ap.add_argument("--scheduled",metavar="GENERATED_SHA256")
    args=ap.parse_args()
    raw,checks=assemble()
    print("probe",checks["generated"],"runner",sha(Path(__file__).resolve()))
    if args.scheduled is None:return
    need(args.scheduled==checks["generated"],"pinned probe")
    opts=SimpleNamespace(label=args.label,mode="live",scheduled=True,**vars(prev.CONFIG))
    job,r=isolate.launch(opts,CASE,raw,checks,seed,timeout=130)
    isolate.close(job,inspect(job,r))

if __name__=="__main__":main()
