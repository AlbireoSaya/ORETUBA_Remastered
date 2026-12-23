"""Strict bridge-r12 diagnostic only. One uninterrupted story run, then two isolated title fixtures."""
import argparse
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from regress import I,F,HERE,WORK,ASSET,PACK,copy,sha,exact,need,emit,read
import cold_case as cc
import cold07_pair as pair
import isolate,combined,readback

VERSION="coldbridge02"
STAGE=F/"bridge/staging/r12"
QA="19a90a37e5a2ca0ca2d86474014878f1126caddb194f48cef23ab83eda2e78f5"
EDGE="9931d09058f5cb18bbcefd05d1dd3db573610ec12fd329860d142153c0763411"
PREV="3a041bd30647458cfc0c881d367a78393448417c31787ffb550914c8d82d0edb"
ADAPTER="f3e7c0d986c468549b0188e894ec1bb2206d0f25739a914914b00d832d56f181"
PRIOR="b36962892ee7d32a4a8247ec212a3c1b0f7b18bbe45b8c075eed6cb17b2350b5"
OLD_EDGE="73d485e4fd805878e993ab15484bfb9d0f442b241372b957c971cff9449a274b"
ADD={"original-volume-and-tail","same-frame-revocation","revoked-before-park"}
LOSSES=("loss_on_rollback","stale_snapshot","parked_after_seek","audible_after_seek")

def source():
    need(sha(exact(HERE/"cold07_pair.py"))=="08183121a19d4ee7b72da773d1ac8770f59344be5207fddd7e59a5f47606612f","probe builder")
    raw=pair.source()
    need(cc.digest(raw)=="af95cb1a73f688ff3f7042d25d4a30338208c2a2dc056734c6b36c2768248a3c","timed route")
    # No changes to the measured portion, including the return to title. No scene shared between doubles.
    old=b'\tif not pin.is_empty():await _cold_tail(pin)'
    extra=r'''
	await _r12_edge()

func _r12_edge()->void:
	var expected:String=OS.get_environment("STORY_EDGE_SHA")
	var external:String=OS.get_executable_path().get_base_dir().path_join("coldedge.gd")
	if not check(expected.length()==64 and FileAccess.get_sha256(external)==expected and not game._playing
			and game._overlay==null and game._ui.artwork.is_visible_in_tree() and game.all_ages_enabled()
			and game._presentation._catalog!=null and data.checks.get("home",false),"edge-guard"):return
	var script12:Variant=load("res://coldedge.gd")
	if not check(script12!=null and script12.can_instantiate(),"edge-loaded"):return
	var proof:Dictionary=await script12.new().execute(self,game)
	data["edge"]={"script":expected,"test":proof}
	var seen12:Dictionary=proof.get("raw",{})
	var valid:bool=proof.get("ok",false) and proof.get("patched",false) and not game._playing and game._overlay==null
	valid=valid and game.all_ages_enabled() and game._ui.artwork.is_visible_in_tree()
	for key12:String in ["loss_on_rollback","stale_snapshot","parked_after_seek","audible_after_seek"]:
		valid=valid and seen12.get(key12,true)==false
	check(valid,"edge-restored")
'''
    need(raw.count(old)==1,"after home")
    out=raw.replace(old,old+extra.encode())
    for file,pin in [("qa.gd",QA),("edge.gd",EDGE)]:
        p=exact(STAGE/file,STAGE)
        need(sha(p)==pin,file)
        combined.parse_gd(p.read_bytes())
    combined.parse_gd(out)
    return out

def prior():
    _,r,z,p=readback.sealed("coldbridge01","cold")
    _,b,_,v=readback.sealed("coldedge01","edge")
    need(p==PRIOR and not z["incomplete"] and v==OLD_EDGE and b["fixture"]["script"]==EDGE,"original independent runs")
    seen=r["fixture"]["test"]["checked"]
    old=b["fixture"]["test"]
    need(len(seen)==len(set(seen))==32 and not ADD.intersection(seen) and old["patched"] is False and
         [old["raw"][k] for k in LOSSES]==[True,True,True,False],"old evidence retained")
    return sorted(set(seen)|ADD),old["raw"]

def binding(a):
    for k in ("delta","pck","seal"):need(re.fullmatch("[0-9a-f]{64}",getattr(a,k) or ""),k)
    need(sha(exact(F/"release/tools08/cold08.py"))==ADAPTER,"diagnostic adapter")
    receipt=exact(STAGE/"seal.json",STAGE)
    need(a.seal==sha(receipt) and a.seal!=PREV,"fresh diagnostic only")
    parent=cc.baseline.candidate(cc.CONFIG)
    scheme=cc.verify(VERSION,"bridge",a.delta,a.pck,parent,cc.BRIDGE)
    folder=I/"release"/VERSION
    meta=read(folder/"delta.json")
    doc=read(receipt)
    need(meta["owner_seal_sha256"]==a.seal and meta["owner_seal_utf8"].encode("utf8")==receipt.read_bytes()
         and meta["previous_trial_sha256"]==PREV==doc["r11"] and meta["adapter_sha256"]==ADAPTER
         and meta["tool_sha256"]=="81a273069e2e662eaf62a6ccd41d4fa26d6544de267917148bbc3b86ec978733"
         and meta["qa_marker_sha256"]==meta["request_sha256"] and meta["modules_scope"]=="parent only"
         and meta["modules"]==read(cc.MOTION/"delta.json")["modules"] and doc["production"] is False
         and doc["module"]=="bridge" and doc["version"]=="r12" and doc["parent_pck"]==cc.CONFIG.sha
         and set(doc["files"])==cc.BRIDGE,"owner and exact parent")
    from motion_pack import pk
    raw=pk.parse((folder/PACK).read_bytes())[meta["diagnostic_marker"]]
    marker=json.loads(raw)
    need(marker.items()<=meta.items() and {"owner_seal_sha256","previous_trial_sha256","adapter_sha256",
         "qa_patch","parent_pck","parent_delta","diagnostic","publishable","label"}<=marker.keys(),"owner marker")
    for key,row in meta["qa_patch"].items():
        need(row.items()<=doc["files"][key].items() and sha(exact(STAGE/"project"/key,STAGE))==row["sha256"],key)
    return scheme|dict(owner_seal=a.seal,adapter=ADAPTER)

def seed(job,env,checks):
    pair.seed(job,env,checks)
    env["STORY_COLD_QA"]=QA
    env["STORY_EDGE_SHA"]=EDGE
    copy(STAGE/"qa.gd",job.parent/"host/coldqa.gd",QA)
    copy(STAGE/"edge.gd",job.parent/"host/coldedge.gd",EDGE)

def adjudicate(r):
    wanted,old=prior()
    turn=r["fixture"]["test"]
    edge=r["edge"]["test"]
    evidence=edge["raw"]
    out={"qa_35":r["fixture"]["script"]==QA and turn["ok"] is True and turn["errors"]==[]
                         and sorted(turn["checked"])==wanted,
         "edge_r12":r["edge"]["script"]==EDGE and edge["ok"] is True and edge["patched"] is True and edge["errors"]==[],
         "cue_before":evidence["valid_before"]==old["valid_before"]}
    out.update({"absent/"+k:evidence[k] is False for k in LOSSES})
    for k in ("same","prelude","foreign","blocked"):
        case=evidence[k]
        expected=k in ("same","prelude")
        out["rollback/"+k]=(case["case"]==k and case["captured"]==old[k]["captured"]==old["valid_before"]
            and case["same"] is expected and case["playing"] is expected and case["setup"] is True
            and case["pending"] is False and case["page_unchanged"] is True)
    return out

def inspect(job,r,checks):
    ret=pair.inspect(job,r,checks)
    controls=ret["observations"]
    controls.update(adjudicate(r))
    early=read(job/"cold-prior.json")
    controls["before_fixtures"]=sha(job/"cold-prior.json")==r["fixture"]["prior"] and not early["errors"] and all(
        early[k]==r[k] for k in ("cards","loaded","ticks","snap","timeline","fast","pause_good"))
    ret["incomplete"]=[k for k,v in controls.items() if v is not True]
    return ret|dict(prior_run=PRIOR,prior_edge=OLD_EDGE,observed=r["edge"]["test"]["raw"],
                    isolated_tests=r["fixture"]["test"]["checked"])

def main():
    cli=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    cli.add_argument("label",choices=[VERSION])
    for k in ("delta","pck","seal"):cli.add_argument(k,nargs="?")
    cli.add_argument("--scheduled",metavar="PROBE_SHA256")
    a=cli.parse_args()
    checks=isolate.configure()
    raw=source()
    checks.update(generated=cc.digest(raw),runner=sha(Path(__file__).resolve()),warm=None,
                  fixture=cc.baseline.SLOT,previous=PRIOR,prior_edge=OLD_EDGE,qa=QA,edge=EDGE,expected=prior()[0])
    print("probe",checks["generated"],"runner",checks["runner"],"audio cases",len(checks["expected"]))
    if a.delta is None:
        need(not a.scheduled,"missing package")
        return
    checks["diagnostic"]=binding(a)
    print("pinned",VERSION,a.pck)
    if not a.scheduled:return
    need(a.scheduled==checks["generated"],"probe identity")
    combined.authorize(a.delta)
    cfg=SimpleNamespace(version=VERSION,label=VERSION,mode="live",sha=a.pck,scheduled=True)
    job,r=isolate.launch(cfg,"cold",raw,checks,lambda j,e:seed(j,e,checks),timeout=160)
    result=inspect(job,r,checks)
    isolate.close(job,result)
    print("incomplete",result["incomplete"])
    need(not result["incomplete"],"review incomplete observations")

if __name__=="__main__":main()
