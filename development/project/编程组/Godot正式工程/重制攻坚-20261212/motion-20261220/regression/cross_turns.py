"""combined08 cross.full, then the independent turns06b measurements at a released title."""
import argparse
import hashlib
from pathlib import Path
import combined
import cross
import isolate
import regress as base
from regress import I,F,HERE,WORK,need,leaf,read,exact,emit,sha

PCK="20ba6bc8f34294987f291fc57b6e70a42f79a160c421a2b8ec8135da3abe9ba5"
DELTA="ce018fa110ebfb05d1ed6aa8c096a777e2c7e90120b4d23b491f3b3ebabc14ce"
PIN="148b1387755d2df750bced4f60f92c58c9119bae9f1be1203edd5a589a529b4e"
TEST=F/"actors/tests/turns06b.gd"


def source():
    original=cross.source("full")
    need(hashlib.sha256(original).hexdigest()=="c24aa32f1713427e967542d06e5d39b8b36aac91f4ee71723efbef19b41ff7ec","preloaded cross")
    text=original.decode()
    for before,after in (
        ('var extra:=OS.get_environment("STORY_ACTORS_QA")',f'var extra:="{PIN}"'),
        ('scenario!="poses"','scenario!="full"'),
        ('if not extra.is_empty() and data.errors.is_empty():','''if not data.errors.is_empty() and not data.checks.has("home"):
		if not game.all_ages_enabled() or game._state.get("kind") in ["blocked","age_intermission"] or game._status.is_visible_in_tree():
			finish()
			return
		if game._overlay==game._navigation:game._close_overlay()
		if game._overlay!=null:
			finish()
			return
		if game._playing:
			if not await home():
				finish()
				return
		elif not await mark("home"):
			finish()
			return
	if not extra.is_empty():'''),
        ('or not game._ui.artwork.is_visible_in_tree() or data.cards.back().tag!="home"',
         'or not game._ui.artwork.is_visible_in_tree() or data.cards.is_empty() or data.cards.back().tag!="home"'),
        ('or data.cards.back().actor_count or data.cards.back().live_nodes:',
         '''or not game._motion_bridge._stock_nodes.is_empty() or data.cards.back().voice.get("playing",false) \\
			or data.cards.back().actor_count or data.cards.back().live_nodes:'''),
        ('data.ok=true\n\treport()\n\tsealed=true','data.ok=data.errors.is_empty()\n\treport()\n\tsealed=true'),
        ('get_tree().quit(0 if result.get("ok",false) and game.all_ages_enabled() else 19)',
         'get_tree().quit(11 if not data.ok else (0 if result.get("ok",false) and game.all_ages_enabled() else 19))'),
    ):
        need(text.count(before)==1,before)
        text=text.replace(before,after)
    return text.encode()


def verify_post(job):
    info=read(job/"actors-qa.json")
    r=read(job/"result.json")
    cfg=read(job.parent/"run.json")
    s=read(job/"seat.json")
    t=s["terminal"]
    need(t["desktop_mode"]=="private" and t["desktop_closed"] and t["cleanup_ok"] and not t["timed_out"]
         and not s["faults"] and not t["observer_errors"] and t["returncode"] in (0,11,19),"seat")
    need(cfg["pck"]==r["pin"]==PCK and r["all_ages"] and r["case"]=="full" and r["profile"]=="cleared"
         and info["script"]==PIN==cfg["files"]["actors_qa.gd"] and info["all_ages"] and
         info["prior"]==sha(job/"result.json") and cfg["probe"]==sha(job.parent/"probe.gd") and
         all(sha(exact(job.parent/"host"/k,job.parent/"host"))==v for k,v in cfg["files"].items()),"authorization")
    title=r["cards"][-1]
    need(title["tag"]=="home" and title["actor_count"]==title["live_nodes"]==0 and not title["voice"].get("playing"),"release")
    return {"run":sha(job.parent/"run.json"),"process_exit":t["returncode"],"seat":sha(job/"seat.json"),
            "story_ok":r["ok"],"story_errors":r["errors"],"prior":info["prior"],"post":sha(job/"actors-qa.json"),
            "post_ok":bool(info["test"]["ok"] and not info["test"]["errors"]),"post_errors":info["test"]["errors"]}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=leaf)
    cli.add_argument("--scheduled",action="store_true")
    opts=cli.parse_args()
    opts.mode,opts.sha,opts.version="live",PCK,"combined08"
    need(sha(exact(TEST,F/"actors/tests"))==PIN and sha(exact(I/"release/load-08/verdict.json"))==
         "c0182e9e0493efcb4575d96dc42394d48cfe6ad8ae8cfcabd5710947f3474dd7","test or preload")
    checks=isolate.configure()
    checks["scene"]=cross.inputs("full")
    raw=source()
    combined.parse_gd(raw)
    combined.authorize(DELTA)
    base.candidate(opts.version,PCK,"live")
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),TEST,HERE/"cross.py",HERE/"combined.py",HERE/"isolate.py",cross.PART)}
    checks["trial"]["generated"]=hashlib.sha256(raw).hexdigest()
    if opts.label=="audit":
        print(checks["trial"])
        return
    need(opts.scheduled and not (WORK/opts.label).exists(),"assigned seat only")
    make,owner=base.provision,base.ACTORS_QA
    try:
        base.ACTORS_QA=TEST
        base.provision=lambda out,pack,side:make(out,pack,side,PIN)
        job,r=isolate.launch(opts,"full",raw,checks,timeout=360)
    except RuntimeError:
        job=WORK/opts.label/"full"
        if (job/"actors-qa.json").exists() and (job/"seat.json").exists():
            post=verify_post(job)
            emit(job/"partial.json",post)
            print("PARTIAL",post)
        raise
    finally:
        base.provision,base.ACTORS_QA=make,owner
    post=verify_post(job)
    emit(job/"post.json",post)
    need(post["post_ok"],"strict view")
    report=cross.inspect(r)
    isolate.close(job,report)
    print("POST",post["post_ok"],"CASES",[(k,s.get("native",s.get("correct_sides"))) for k,s in report["cases"].items()])
    need(set(report["cases"])=={"entrance","same","ota-wave","ota-return","np-return"} and
         all(s["native"] and not s["tail_delays"] if "native" in s else
             s["correct_sides"] and s["both_sides"] and s["settled"] and (not s["expected"] or s["dual_consistency"])
             for s in report["cases"].values()),"incomplete cross observations")


if __name__=="__main__":
    main()
