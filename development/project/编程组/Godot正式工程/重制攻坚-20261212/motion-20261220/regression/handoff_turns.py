"""Run signed turns06 after an orderly release, even if an earlier scene assertion failed."""
import argparse
import hashlib
from pathlib import Path
import combined
import isolate
import regress as base
import handoff_delta as delta
from regress import F,I,HERE,WORK,exact,need,sha,read,emit,leaf

PIN="a0e4e20e5b2666ab332a624e4b4e206d04623609e4ed3c7ae2b4a19bad83f1ae"
TEST=F/"actors/tests/turns06.gd"
PART=HERE/"retire.gdpart"
REQUIRED=(
    "actors:r06:4edeb95ca69d8fcbaf49c8a1e3e59fb57b7f3e8cd9b16432d4bdb3da1c1a6803",
    "bridge:r09:0205fe70711809d47dba6f9a0190b2769cd53025e57b901e6873f0efe4d9c7ca",
    "identity:r03:57f0908fd8831b31a82073a40720a6dcc5491cc388dae76c2f28d386ef13e6bb",
    "resources:r02:fe14e2dc917ef516405fdb24d6b6a10fda7478800e273735045ffec6550756f4",
)


def source():
    original=delta.source(PIN)
    need(hashlib.sha256(original).hexdigest()=="7ea213160c6718b0cd0c46edaa95ec6fa31aa21ef50c319f798ec226531d60fd","prior probe")
    txt=original.decode()
    start=txt.index("func run_handoff()->void:")
    stop=txt.index("# Old cleared saves",start)
    txt=txt[:start]+PART.read_text("utf8")+"\n\n"+txt[stop:]
    for before,after in (
        ('"handoff":await run_handoff()','"handoff":await _delta_actions()'),
        ('func _read_prior_filter() -> bool:\n\tdata.prior={}','func _read_prior_filter(only:String) -> bool:'),
        ('var key:String=item[0]','var key:String=item[0]\n\t\tif key!=only:continue'),
        ('if not extra.is_empty() and data.errors.is_empty():',
         '''if not data.errors.is_empty() and scenario!="handoff":
		if not await _retire_trial("post"):
			finish()
			return
		scenario="handoff"
		_prefix=""
	if not extra.is_empty():'''),
        ('or not game._ui.artwork.is_visible_in_tree() or data.cards.back().tag!="home"',
         'or not game._ui.artwork.is_visible_in_tree() or data.cards.is_empty() or data.cards.back().tag!="home"'),
        ('or data.cards.back().actor_count or data.cards.back().live_nodes:',
         '''or game._presentation==null or game._presentation._catalog==null or not game._motion_bridge._stock_nodes.is_empty() \\
			or data.cards.back().voice.get("playing",false) or data.cards.back().actor_count or data.cards.back().live_nodes:'''),
        ('data.ok=true\n\treport()\n\tsealed=true','data.ok=data.errors.is_empty()\n\treport()\n\tsealed=true'),
        ('get_tree().quit(0 if result.get("ok",false) and game.all_ages_enabled() else 19)',
         'get_tree().quit(11 if not data.ok else (0 if result.get("ok",false) and game.all_ages_enabled() else 19))'),
    ):
        need(txt.count(before)==1,before)
        txt=txt.replace(before,after)
    return txt.encode()


def post(job):
    q=read(job/"actors-qa.json")
    body=read(job/"result.json")
    run=read(job.parent/"run.json")
    seat=read(job/"seat.json")
    t=seat["terminal"]
    need(t["desktop_mode"]=="private" and t["desktop_closed"] and t["cleanup_ok"] and
         not t["timed_out"] and not seat["faults"] and not t["observer_errors"] and t["returncode"] in (0,11,19),"seat")
    need(run["pck"]==body["pin"] and body["profile"]=="cleared" and body["all_ages"] and
         q["script"]==PIN==run["files"]["actors_qa.gd"] and q["prior"]==sha(job/"result.json") and
         q["all_ages"] and run["probe"]==sha(job.parent/"probe.gd") and
         all(sha(exact(job.parent/"host"/k,job.parent/"host"))==v for k,v in run["files"].items()),"signed post")
    card=body["cards"][-1]
    need(card["tag"]=="home" and card["live_nodes"]==card["actor_count"]==0 and not card["voice"].get("playing"),"cleanup")
    need(all(sha(exact(job/(k+".json"),job))==r["sha256"] and r["released"] for k,r in body["takes"].items()),"scene receipt")
    return {"script":PIN,"result":q["prior"],"seat":sha(job/"seat.json"),"qa":sha(job/"actors-qa.json"),
            "exit":t["returncode"],"story_ok":body["ok"],"errors":body["errors"],"completed":body["takes"],
            "post_ok":bool(q["test"]["ok"] and not q["test"]["errors"]),"post_errors":q["test"]["errors"]}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=leaf)
    cli.add_argument("version",nargs="?",type=leaf)
    cli.add_argument("sha",nargs="?")
    cli.add_argument("--delta")
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    a.mode="live"
    checks=isolate.configure()
    need(sha(exact(TEST,F/"actors/tests"))==PIN,"QA pin")
    for member in REQUIRED:
        key,version,digest=member.split(":")
        need(sha(exact(F/key/"seals"/(version+".json")))==digest,member)
    checks["scenes"]={name:delta.relay.inputs(name) for name in delta.GROUPS}
    checks["legacy"]={p.name:v for p,v in delta.previous_files().items()}
    checks["post"]=PIN
    raw=source()
    combined.parse_gd(raw)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),PART,HERE/"handoff_delta.py",delta.PRIOR,
                     HERE/"handoff.py",HERE/"combined.py",HERE/"isolate.py",HERE/"batch_readback.py")}
    checks["trial"]["generated"]=hashlib.sha256(raw).hexdigest()
    if a.version:
        combined.candidate(a.version,a.sha,a.mode,a.delta)
        members=read(I/"release"/a.version/"delta.json")["modules"]
        need(set(REQUIRED)<=set(members),"module pins")
    if a.label=="audit":
        print(checks["trial"])
        return
    need(a.scheduled and a.version and a.delta and a.sha and not (WORK/a.label).exists(),"private slot")
    combined.authorize(a.delta)
    make,owner=base.provision,base.ACTORS_QA
    try:
        base.ACTORS_QA=TEST
        base.provision=lambda out,pack,side:make(out,pack,side,PIN)
        job,v=isolate.launch(a,"handoff",raw,checks,seed_extra=delta.seed)
    except RuntimeError:
        job=WORK/a.label/"handoff"
        if (job/"seat.json").is_file() and (job/"actors-qa.json").is_file():
            partial=post(job)
            if partial["story_ok"]:partial["assertions"]=delta.inspect(job,read(job/"result.json"),PIN)
            emit(job/"partial.json",partial)
            print("POST",partial["post_ok"],"STORY_ERRORS",partial["errors"],"POST_ERRORS",partial["post_errors"])
        raise
    finally:
        base.provision,base.ACTORS_QA=make,owner
    status=post(job)
    summary=delta.inspect(job,v,PIN)
    summary["retirement"]=status
    emit(job/"assertions.json",summary)
    print("CHECKS",summary["checks"],"POST",status["post_ok"])
    need(status["post_ok"] and summary["assertions_pass"],"process completed with failed observations")
    isolate.close(job,summary)


if __name__=="__main__":
    main()
