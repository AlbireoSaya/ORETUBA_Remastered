"""Delta after handoff07. Preserve the original cleared history path and read two exact legacy slots."""
import argparse
import hashlib
from pathlib import Path
import re
import batch_readback
import combined
import handoff
import isolate
import relay
import regress as base
from regress import HERE,F,I,WORK,USER,need,read,exact,sha,emit,leaf

PRIOR=HERE/"prior_filter.gdpart"
SUMMARY=WORK/"handoff07-review-v1.json"
GROUPS={"otr":0,"filter":4,"reverse":12}


def source(pin):
    raw=handoff.source()
    need(hashlib.sha256(raw).hexdigest()=="5e4b011abfed151d78b2e44a3a07c3469374cbcd2bdda961afab80d5bea6e7f0","handoff parent")
    text=raw.decode("utf8")
    for before,after in (
        ('var extra:=OS.get_environment("STORY_ACTORS_QA")',f'var extra:="{pin}"'),
        ('scenario!="poses"','scenario!="handoff"'),
        ('data.takes={}\n\tfor item:String in ["otr","mixed","filter","reverse"]:',
         'data.takes={}\n\tdata.entries={}\n\tfor item:String in ["otr","filter","reverse"]:\n\t\tif item=="reverse":_slot_base=12'),
        ('\t\tif not check(await _to_chapter(target) and _step()==_route.first,"formal-entry"):return',
         '''		var opened:bool=await _to_chapter(target)
		var expected:String="line-17" if scenario=="reverse" else _route.first
		data.entries[scenario]={"expected":expected,"opened":opened,"actual":_location()}
		if not check(opened and _step()==expected,"formal-entry"):return'''),
        ('\tscenario=group\n\t_prefix=""\n\tcheck(data.takes.size()==4 and not game._playing,"home")',
         '\tif not await _read_prior_filter():return\n\tscenario=group\n\t_prefix=""\n\tcheck(data.takes.size()==3 and not game._playing,"home")'),
    ):
        need(text.count(before)==1,"handoff anchors")
        text=text.replace(before,after)
    return text.encode()+b"\n"+PRIOR.read_bytes()


def previous_files():
    need(sha(exact(SUMMARY,WORK))=="9629de808a0e85b613b81507c422573d32e7c0bb8b32c518acef79f0556169fb","older trial")
    loc=WORK/"handoff07/handoff/roaming"/USER/"formal-saves-cleared"
    files={}
    for slot in ("slot-09","slot-12"):
        p=exact(loc/(slot+".a.save"),loc)
        files[p]=read(SUMMARY)["bookmarks"][slot]["sha"]
        need(sha(p)==files[p],"legacy slot identity")
    return files


def seed(job,env):
    dst=job/"roaming"/USER/"formal-saves-cleared"
    need(Path(env["APPDATA"])==job/"roaming","isolated profile")
    for p,value in previous_files().items():
        base.copy(p,dst/p.name,value)


def inspect(job,result,pin):
    need(result["ok"] and not result["errors"] and all(result["checks"].values()) and
         set(result["takes"])==set(GROUPS),"raw route validation")
    runs={}
    images=set()
    checks={}
    slots={"slot-09","slot-12"}
    for name,offset in GROUPS.items():
        entry=result["entries"][name]
        need(entry["opened"] and entry["actual"][-1]==entry["expected"] and entry["expected"]==
             {"otr":"line-2","filter":"line-15","reverse":"line-17"}[name],"native reference")
        file=exact(job/(name+".json"),job)
        take=read(file)
        need(take["case"]==name and take["base"]==offset and sha(file)==result["takes"][name]["sha256"]
             and take["released"] and take["cards"][-1]["tag"]=="home","segment identity")
        for x in take["saved"].values():
            need(x["slot"] not in slots,"legacy slot carried over")
            slots.add(x["slot"])
        observed=relay.inspect(job,take)
        need(not images.intersection(observed["images"]),"picture overlap")
        images.update(observed["images"])
        details=batch_readback.take(name,take,observed)
        needed=("direct","fast")
        checks[name+".pose"]=all(details["timing"][k]["pose_correct"] and details["timing"][k]["native_consistency"]
               and details["timing"][k]["before_ms"] and details["timing"][k]["after_ms"] for k in needed)
        checks[name+".no_delay"]=all(not details["timing"][k]["delayed"] for k in needed)
        checks[name+".storage"]=all(take["saved"].get(k,{}).get("restored") for k in ("anchor","settled"))
        checks[name+".fast"]=bool(take["fast_accepted"])
        details["take_sha256"]=sha(file)
        details["images"]=observed["images"]
        runs[name]=details
    need(len(images)==len(list(job.glob("frame_*.png"))),"extra frames")
    for p,value in previous_files().items():
        tag=p.name.split(".")[0]
        need(sha(job/"roaming"/USER/"formal-saves-cleared"/p.name)==value,"changed original slot")
        row=result["prior"][tag]
        target="line-65" if tag=="slot-09" else "line-79"
        need(row["wire"]["where"]==["OT","s02_13b.sob",target] and row["restored"],"old slot read")
        expected={"0":"hiy05h"} if tag=="slot-09" else {"0":"hiy01m","1":"ten02c"}
        checks[tag+".visible"]=all({k:v["art"] for k,v in row[state]["layers"].items()}==expected
                                and row[state]["where"]==row["wire"]["where"] for state in ("instant","held"))
        checks[tag+".new_wire"]=row["new_wire"]["layers"]==expected
    post={}
    if pin:
        path=job/"actors-qa.json"
        extra=read(path)
        need(extra["script"]==pin and extra["prior"]==sha(job/"result.json") and extra["all_ages"],"prior result")
        post={"sha256":sha(path),"errors":extra["test"]["errors"]}
        checks["post"]=bool(extra["test"]["ok"] and not post["errors"])
    return {"checks":checks,"assertions_pass":all(checks.values()),"takes":runs,"post":post,
            "entries":result["entries"],"prior":result["prior"]}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=leaf)
    cli.add_argument("version",type=leaf)
    cli.add_argument("sha")
    cli.add_argument("--delta",required=True)
    cli.add_argument("--post",choices=("turns06.gd","turns04d.gd"))
    cli.add_argument("--pin",default="")
    cli.add_argument("--scheduled",action="store_true")
    args=cli.parse_args()
    args.mode="live"
    need(bool(args.post)==bool(args.pin),"explicit post authorization")
    script=None
    if args.post:
        script=exact(F/"actors/tests"/args.post,F/"actors/tests")
        need(sha(script)==args.pin,"post signature")
    checks=isolate.configure()
    checks["scenes"]={name:relay.inputs(name) for name in GROUPS}
    checks["legacy"]={p.name:v for p,v in previous_files().items()}
    checks["post"]=args.pin
    content=source(args.pin)
    combined.parse_gd(content)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),PRIOR,HERE/"handoff.py",handoff.PART,
        HERE/"relay.py",relay.EXTRA,HERE/"relay_otr.py",HERE/"batch_readback.py",HERE/"combined.py",HERE/"isolate.py")}
    checks["trial"]["generated"]=hashlib.sha256(content).hexdigest()
    combined.candidate(args.version,args.sha,args.mode,args.delta)
    if args.label=="audit":
        print(checks["trial"])
        return
    modules=read(I/"release"/args.version/"delta.json")["modules"]
    need(any(re.fullmatch(r"actors:r(0[6-9]|[1-9][0-9]):[a-f0-9]{64}",t) for t in modules),"updated actors required")
    need(args.scheduled and not (WORK/args.label).exists(),"new private seat only")
    combined.authorize(args.delta)
    make,owner=base.provision,base.ACTORS_QA
    try:
        if script:
            base.ACTORS_QA=script
            base.provision=lambda out,pack,side:make(out,pack,side,args.pin)
        job,result=isolate.launch(args,"handoff",content,checks,seed_extra=seed)
    except RuntimeError:
        job=WORK/args.label/"handoff"
        if (job/"result.json").is_file() and (job/"seat.json").is_file() and read(job/"result.json").get("ok") and (job/"actors-qa.json").is_file():
            emit(job/"partial.json",dict(status="nonzero or invalid seat",seat=sha(job/"seat.json"),run=sha(job.parent/"run.json"),
                 summary=inspect(job,read(job/"result.json"),args.pin)))
        raise
    finally:
        base.provision,base.ACTORS_QA=make,owner
    summary=inspect(job,result,args.pin)
    emit(job/"assertions.json",summary)
    print("CHECKS",summary["checks"])
    need(summary["assertions_pass"],"process exited but not all assertions passed")
    isolate.close(job,summary)


if __name__=="__main__":
    main()
