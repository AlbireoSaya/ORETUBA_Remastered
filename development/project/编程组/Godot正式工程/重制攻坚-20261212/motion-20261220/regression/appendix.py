"""Handoff07; then an independently signed post-title actor check; then compile-only checks of upcoming probes."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re

import bundle, combined, controller, cross, handoff, isolate, relay, rewind
import regress as base
from regress import F,HERE,I,WORK,leaf,sha,exact,read,need,emit

PART=HERE/"appendix.gdpart"
SCHEDULE={
    "talk":"fdb67d4f07e20313ab1dca9e59d8e7fa04f7566599ea7f7aea7f38361f9a8de9",
    "restores":"f46c566b262485b9c681c01e0c12da570011d2a681177a7272ad1342716bbc52",
    "journey":"58fd0f6d18e8a895a8975a18c199896883be1e485b4abc668105721475f46394",
    "side":"c24aa32f1713427e967542d06e5d39b8b36aac91f4ee71723efbef19b41ff7ec",
    "rewind":"8a0af532087ae6864bbf76ddc3a3bd535d2b72099c951900eefeba81174d9bc4",
}
QA_NAMES=("turns04b.gd","turns04c.gd")
PCK="be9f60fb269b427598fa4ac31bfe1ee5ed1d4c4719efda06e89db839d94f81b2"
DELTA="d299a55273076f017717f99f7f901ab6b4c5fc6b10a3cca9f8cd3fba2f81d341"


def profile_probes():
    material={key:bundle.source(key) for key in ("talk","restores","journey")}
    material.update(side=cross.source("full"),rewind=isolate.merged(rewind.EXTRA,"rewind","restore_prelude"))
    need({name:hashlib.sha256(content).hexdigest() for name,content in material.items()}==SCHEDULE,"future probes changed")
    return {"load_"+k+".gd":b for k,b in material.items()}


def source(pin,probes):
    raw=handoff.source()
    need(hashlib.sha256(raw).hexdigest()=="5e4b011abfed151d78b2e44a3a07c3469374cbcd2bdda961afab80d5bea6e7f0","real route changed")
    text=raw.decode("utf8")
    for old,new in (
        ('var extra:=OS.get_environment("STORY_ACTORS_QA")',f'var extra:="{pin}"'),
        ('scenario!="poses"','scenario!="handoff"'),
        ('\tget_tree().quit(0 if result.get("ok",false) and game.all_ages_enabled() else 19)',
         '''	var loaded:=_compile_probes(prior,qa)
	get_tree().quit(19 if not result.get("ok",false) else (0 if loaded else 20))'''),
    ):
        need(text.count(old)==1,"post-title anchor")
        text=text.replace(old,new)
    names={k:hashlib.sha256(v).hexdigest() for k,v in probes.items()}
    return text.encode("utf8")+b"\nconst SCHEDULED_SCRIPTS:="+json.dumps(names,sort_keys=True).encode()+b"\n"+PART.read_bytes()


def separate(job,pin):
    # The process remains failed if the later test failed. Preserve only the independently bound title returns.
    story=read(job/"result.json")
    configured=read(job.parent/"run.json")
    files=configured["files"]
    host=job.parent/"host"
    need(configured["pck"]==story["pin"]==PCK and files["actors_qa.gd"]==pin and
         all(sha(exact(host/name,host))==v for name,v in files.items()),"host changed")
    need(story["case"]=="handoff" and story["ok"] and not story["errors"] and story["all_ages"] and
         story["cards"][-1]["tag"]=="home" and all(c["age_ok"] and not c["motion_audio"] for c in story["cards"]),
         "story not complete")
    seat=read(job/"seat.json")
    term=seat["terminal"]
    need(term["desktop_mode"]=="private" and term["desktop_name"].startswith("d77_private_") and
         all(term[k] for k in ("desktop_owned","desktop_closed","desktop_handle_closed","cleanup_ok")) and
         not any(term[k] for k in ("observer_errors","launch_error","timed_out")) and not seat["faults"]
         and seat["windows"] and seat["samples"],"not a valid private seat")
    report=handoff.inspect(job,story)
    prior=sha(job/"result.json")
    if (job/"actors-qa.json").is_file():
        extra=read(job/"actors-qa.json")
        need(extra["prior"]==prior and extra["script"]==pin and extra["all_ages"],"wrong actor predecessor")
        report["post_title"]={"prior":prior,"file":sha(job/"actors-qa.json"),"pin":pin,
                              "ok":extra["test"]["ok"],"errors":extra["test"]["errors"]}
    else:
        report["post_title"]={"prior":prior,"ok":False,"error":"not completed"}
    if (job/"scheduled-loads.json").is_file():
        pages=read(job/"scheduled-loads.json")
        need(pages["story"]==prior and pages["actors"]==report["post_title"]["file"],"compile order")
        expected={"load_"+k+".gd":v for k,v in SCHEDULE.items()}
        need({k:v["sha"] for k,v in pages["loaded"].items()}==expected,"changed compile set")
        report["compile"]={"file":sha(job/"scheduled-loads.json"),"all":all(v["ok"] for v in pages["loaded"].values())}
    report["exit_code"]=term["returncode"]
    return report


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=leaf)
    cli.add_argument("file",choices=QA_NAMES)
    cli.add_argument("pin")
    cli.add_argument("--scheduled",action="store_true")
    opts=cli.parse_args()
    opts.case,opts.version,opts.mode,opts.sha,opts.delta="handoff","combined07","live",PCK,DELTA
    script=exact(F/"actors/tests"/opts.file,F/"actors/tests")
    need(re.fullmatch("[a-f0-9]{64}",opts.pin) and sha(script)==opts.pin,"actor test signature")
    pack,side=combined.candidate(opts.version,PCK,opts.mode,DELTA)
    need(set(controller.MEMBERS).issubset(read(pack.parent/"delta.json")["modules"]),"signed components")
    checks=isolate.configure()
    checks["scenes"]={k:relay.inputs(k) for k in handoff.GROUPS}
    extras=profile_probes()
    content=source(opts.pin,extras)
    combined.parse_gd(content)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),PART,script,HERE/"handoff.py",handoff.PART,
                     HERE/"isolate.py",HERE/"combined.py",HERE/"relay.py",relay.EXTRA,HERE/"relay_otr.py")}
    checks["trial"]["generated"]=hashlib.sha256(content).hexdigest()
    checks["compile_only"]=SCHEDULE
    if opts.label=="audit":
        print(checks["trial"])
        return
    need(opts.scheduled and not (WORK/opts.label).exists(),"new assigned seat only")
    make,actor=base.provision,base.ACTORS_QA
    def prepare(output,pck,attachments):
        host=make(output,pck,attachments,opts.pin)
        for name,raw in extras.items():
            with (host/name).open("xb") as target:target.write(raw)
            need(sha(exact(host/name,host))==hashlib.sha256(raw).hexdigest(),"compile probe")
        return host
    try:
        base.ACTORS_QA=script
        base.provision=prepare
        job,_=relay.launch(opts,content,checks,pack,side)
    except RuntimeError:
        job=WORK/opts.label/opts.case
        if (job/"seat.json").is_file() and (job/"result.json").is_file() and read(job/"result.json").get("ok"):
            result=separate(job,opts.pin)
            emit(job/"partial.json",{"status":"later check failed","run":sha(job.parent/"run.json"),
                "seat":sha(job/"seat.json"),"story":result})
        raise
    finally:
        base.provision,base.ACTORS_QA=make,actor
    result=separate(job,opts.pin)
    need(result["post_title"]["ok"] and result["compile"]["all"],"post-title issue")
    isolate.close(job,result)
    print("TAKES",result["frame_count"],"post",result["post_title"]["ok"],"compile",result["compile"]["all"])


if __name__=="__main__":
    main()
