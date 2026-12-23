"""Replay guard06 against the new public, stage-bound cut token. Keep the Ctrl handoff visible past physical commit."""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path

import combined
import guard
import isolate
import relay
from regress import HERE, I, exact, sha, leaf, read, need

BRIDGE="bridge:r06:6ebeb0431379fc225feb14c770fd70407af22f2b5f23cefa451ca664913e816c"


def source():
    need(sha(HERE/"guard.py")=="92872864ba4eea2169987a2af97e8eb6f5a64e9ad1cbb46c237ed2c3d304515d","original input test")
    raw=guard.source()
    need(hashlib.sha256(raw).hexdigest()=="3f94ffdbb38f10a34b5ff5fe4605ae3f4ad10b1863c9aa572492fb436a9a0a29","original event path")
    text=raw.decode("utf8")
    for old,new in (
        ("var _key_down:=false",'const PublicCut:=preload("res://motion/bridge.gd")\nvar _key_down:=false'),
        ('"fresh_cut":owner._fresh_cut,','"fresh_cut":owner._cut_token!="" and owner._cut_token==game._action_token and owner._cut_token==game._state.get("token"),'),
        ('"cut":owner._stock_context(true),','"cut":PublicCut.cut_context(game._presentation._stage),"outside":PublicCut.cut_context(game),"unstaged":owner._stock_context(true),'),
        ('\tif save and _screen_tally<(35 if holding else 8):_relay_shot(row)',
         '''	var held_input:=_segment in ["button","ctrl"]
	if held_input and target and (ongoing or tail>=0 and tail<180):save=true
	if save and _screen_tally<(35 if holding or held_input else 8):_relay_shot(row)'''),
    ):
        need(text.count(old)==1,"unexpected source")
        text=text.replace(old,new)
    return text.encode("utf8")


def verify(job,data):
    result=guard.verify(job,data)
    by_phase={}
    for tag in ("ctrl","button"):
        rows=data["runs"][tag]["frames"]
        policies=[r["policy"] for r in rows]+[r for r in data["input_changes"] if r["phase"]==tag]
        actions=[x for x in policies if x["command"]=="ot.stage_approx"]
        denied=[x for x in policies if x["kind"]!="action" or x["command"]!="ot.stage_approx" or not x["fresh_cut"]
                or x["restoring"] or x["applying"] or x["quick"] or x["pre_pending"] or x["overlay"]]
        fast=[x for x in policies if x["fast"] or x["seeking"]]
        active=[r for r in rows if r["clock"]["on"] and r["clock"]["site"]==41348]
        done=[r for r in rows if r["where"][-1]=="line-942" and not r["clock"]["on"]]
        by_phase[tag]=dict(action_callbacks=len(actions),observed_fresh=sum(bool(x["fresh_cut"]) for x in actions),
                          observed_cut=sum(bool(x["cut"]) for x in actions),
                          invalid_origin=sum(bool(x["outside"] or x["unstaged"]) for x in policies),
                          stale_cut=sum(bool(x["cut"]) for x in denied),
                          leaked_gates=sum(bool(x["stock"] or x["live"]) for x in fast),
                          immediately_visible=[r["file"] for r in done if "file" in r],
                          active_ms=[r["clock"]["elapsed"] for r in active],
                          delay_ms=[round(a["wait"]*1000,2) for r in done for a in r["actors"] if a["pending"] or a["wait"]>0])
    result["scope_checks"]=by_phase
    return result


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=leaf)
    cli.add_argument("version",type=leaf)
    cli.add_argument("sha")
    cli.add_argument("--delta",required=True)
    cli.add_argument("--mode",choices=("live","off"),default="live")
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    a.case="duet"
    checks=isolate.configure()
    checks["scene"]=relay.inputs(a.case)
    content=source()
    combined.parse_gd(content)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),HERE/"guard.py",HERE/"relay.py",HERE/"isolate.py",HERE/"combined.py",relay.EXTRA,guard.PART)}
    checks["trial"]["generated"]=hashlib.sha256(content).hexdigest()
    pack,side=combined.candidate(a.version,a.sha,a.mode,a.delta)
    need(BRIDGE in read(exact(I/"release"/a.version/"delta.json",I/"release"))["modules"],"requires signed r06")
    if a.label=="audit":
        print(checks["trial"])
        return
    job,r=relay.launch(a,content,checks,pack,side)
    result=verify(job,r)
    isolate.close(job,result)
    print("CONTROL",result["physical_input"],result["scope_checks"])


if __name__=="__main__":
    main()
