"""Title-only isolated bridge edge observations. Does not resume story or run timed shader work."""
import argparse
from pathlib import Path
from types import SimpleNamespace
import cold_case as cc
import combined,isolate,readback
from regress import HERE,F,WORK,USER,sha,exact,need,copy

VERSION="coldbridge01"
LABEL="coldedge01"
QA=F/"bridge/staging/r12/edge.gd"
DELTA="fc3824334c72b07bca16b10a599e0b01c26123946dfb56a235dec5e59cc0a8da"
PCK="bd65d38cc5acd6d74cc9b6c8be68f9a3952b29b8b55bc9c661dd715d683a8644"
PREFIX="b36962892ee7d32a4a8247ec212a3c1b0f7b18bbe45b8c075eed6cb17b2350b5"

def source():
    need(sha(HERE/"cold_case.py")=="5b4a39be09106ca7258a6c105cdab3ec35e331cfec0340f6b2faddb04578af75" and
         sha(cc.PART)=="42852c6065ddbff3ac8d9d94e2a8412cc294b9859344a3af3331d0f7e076ba8b","original runner")
    # Keep the exact prior title gate and QA implementation. No story cases dispatched.
    text=isolate.merged(cc.PART,"edge","_only_title").decode()
    raw=(text[:text.index("# In-memory, metadata-only observation")]+'''
func _only_title()->void:
	if not check(not game._playing and game._overlay==null and game._ui.artwork.is_visible_in_tree()
			and game._presentation!=null and game._presentation._catalog!=null and game.all_ages_enabled()
			and game._navigation._history.progress_mode=="cleared","title-ready"):return
	if not await mark("home"):return
	var title:Dictionary=data.cards.back()
	if not check(not title.live_nodes and not title.actor_count and not title.voice.get("playing",false)
			and title.age_ok and not title.motion_audio,"home"):return
	await _cold_tail(OS.get_environment("STORY_COLD_QA"))

'''+text[text.index("func _cold_tail(pin:String)"):]).encode("utf8")
    combined.parse_gd(raw)
    return raw

def audit(pin):
    previous=readback.sealed(VERSION,"cold")
    need(previous[3]==PREFIX and not previous[2]["incomplete"],"independent original")
    checks=isolate.configure()
    parent=cc.baseline.candidate(cc.CONFIG)
    checks["composition"]=cc.verify(VERSION,"bridge",DELTA,PCK,parent,cc.BRIDGE)
    need(sha(exact(QA))==pin,"owner-approved smoke script")
    combined.parse_gd(QA.read_bytes())
    checks["edge"]={"pin":pin,"predecessor":PREFIX,"script":sha(Path(__file__).resolve())}
    return checks

def seed(job,env,pin):
    need(not list((job/"roaming"/USER/"formal-saves-cleared").iterdir()),"fresh cleared profile only")
    env["STORY_COLD_QA"]=pin
    copy(QA,job.parent/"host/coldqa.gd",pin)

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("label",choices=[LABEL])
    cli.add_argument("pin")
    cli.add_argument("--scheduled",metavar="HOST_SHA256")
    a=cli.parse_args()
    checks=audit(a.pin)
    raw=source()
    checks["generated"]=cc.digest(raw)
    print("probe",checks["generated"],"runner",checks["edge"]["script"])
    if not a.scheduled:return
    need(a.scheduled==checks["generated"],"exact title probe")
    combined.authorize(DELTA)
    cfg=SimpleNamespace(version=VERSION,sha=PCK,label=LABEL,mode="live",scheduled=True)
    job,r=isolate.launch(cfg,"edge",raw,checks,lambda job,env:seed(job,env,a.pin),timeout=90)
    outcome=r["fixture"]["test"]
    need(r["fixture"]["script"]==a.pin and sha(job/"cold-prior.json")==r["fixture"]["prior"]
         and outcome["ok"] and len(r["cards"])==1 and r["cards"][0]["tag"]=="home","isolated title only")
    isolate.close(job,dict(scope="edge reproduction only",fixture=r["fixture"],full_run=PREFIX))
    print("inspect fixture.test.raw; completion is not a production pass")

if __name__=="__main__":main()
