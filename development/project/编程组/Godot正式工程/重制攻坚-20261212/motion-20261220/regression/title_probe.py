"""Run only the signed QA and the compile-only checks at the real initialized title. No route or save operation."""
import argparse
import hashlib
from pathlib import Path

import appendix as merged
import combined
import isolate
import relay
import regress as base
from regress import F,I,WORK,HERE,exact,read,need,sha,emit,leaf

AUX="c208fa3abef3e0b227e9addad16c476d2ba7a79dd00138953228ca70cd3b9dff"
TEST=F/"actors/tests/turns04c.gd"


def source(probes):
    raw=merged.source(AUX,probes)
    need(hashlib.sha256(raw).hexdigest()=="81c9632fe86a2a587013acd08bda007126cde0a848015069820d561c0ec7836e","title tests changed")
    text=raw.decode("utf8")
    for old,new in [
        ('"handoff":await run_handoff()','"post":await _only_title()'),
        ('scenario!="handoff"','scenario!="post"'),
    ]:
        need(text.count(old)==1,"mode guard")
        text=text.replace(old,new)
    text+='''
func _only_title()->void:
	if not check(not game._playing and game._overlay==null and game._ui.artwork.is_visible_in_tree() \\
			and game._presentation!=null and game._presentation._catalog!=null and game.all_ages_enabled(),"title-ready"):return
	if not await mark("home"):return
	var title:Dictionary=data.cards.back()
	check(not title.live_nodes and not title.actor_count and not title.voice.get("playing",false),"home")
'''
    return text.encode("utf8")


def details(job):
    v=read(job/"result.json")
    q=read(job/"actors-qa.json")
    load=read(job/"scheduled-loads.json")
    run=read(job.parent/"run.json")
    need(v["ok"] and v["pin"]==merged.PCK and v["case"]=="post" and v["profile"]=="cleared"
         and v["all_ages"] and not v["errors"] and all(v["checks"].values()) and len(v["cards"])==1
         and v["cards"][0]["tag"]=="home","title not ready")
    need(run["files"]["actors_qa.gd"]==q["script"]==AUX and q["prior"]==sha(job/"result.json")==load["story"]
         and load["actors"]==sha(job/"actors-qa.json") and q["all_ages"],"incorrect order or post-test")
    need({k:v["sha"] for k,v in load["loaded"].items()}=={"load_"+k+".gd":v for k,v in merged.SCHEDULE.items()},"precheck files")
    return {"scope":"real initialized title, then isolated tests and compile only","qa":q["test"]["ok"],
            "errors":q["test"]["errors"],"compile":{f:x["ok"] for f,x in load["loaded"].items()},
            "receipts":{k:sha(job/k) for k in ("result.json","actors-qa.json","scheduled-loads.json","seat.json")}}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=leaf)
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    a.case,a.version,a.mode,a.sha,a.delta="post","combined07","live",merged.PCK,merged.DELTA
    need(sha(exact(TEST,F/"actors/tests"))==AUX,"turns04c signature")
    pack,side=combined.candidate(a.version,a.sha,a.mode,a.delta)
    check=isolate.configure()
    probes=merged.profile_probes()
    data=source(probes)
    combined.parse_gd(data)
    check["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),TEST,HERE/"relay.py",HERE/"appendix.py",merged.PART)}
    check["trial"]["generated"]=hashlib.sha256(data).hexdigest()
    check["scheduled"]=merged.SCHEDULE
    if a.label=="audit":
        print(check["trial"])
        return
    need(a.scheduled and not (WORK/a.label).exists(),"new seat only")
    make,actor=base.provision,base.ACTORS_QA
    def prepare(out,pck,assets):
        host=make(out,pck,assets,AUX)
        for name,blob in probes.items():
            with (host/name).open("xb") as fp:fp.write(blob)
            need(sha(exact(host/name,host))==hashlib.sha256(blob).hexdigest(),"precheck signature")
        return host
    try:
        base.provision,base.ACTORS_QA=prepare,TEST
        job,_=relay.launch(a,data,check,pack,side)
    except RuntimeError:
        job=WORK/a.label/a.case
        if (job/"scheduled-loads.json").is_file() and (job/"actors-qa.json").is_file() and (job/"seat.json").is_file():
            report=details(job)
            emit(job/"partial.json",{"status":"QA or compilation failed","checks":report})
        raise
    finally:
        base.provision,base.ACTORS_QA=make,actor
    report=details(job)
    need(report["qa"] and all(report["compile"].values()),"later checks")
    isolate.close(job,report)
    print("TITLE_CHECKS",report["qa"],report["compile"])


if __name__=="__main__":
    main()
