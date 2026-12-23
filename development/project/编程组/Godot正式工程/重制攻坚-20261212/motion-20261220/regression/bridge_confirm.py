"""Only coldbridge03. Reuse the measured r12 trajectory, append the genuine dialog and lifecycle checks."""
import argparse,json,re
from pathlib import Path
from types import SimpleNamespace
import cold12 as base
from cold12 import cc,pair,combined,readback,isolate,F,I,WORK,sha,exact,need,read,PACK,copy,QA
VERSION="coldbridge03"
STAGE=F/"bridge/staging/r13"
EDGE="22f20805874308d7221d332bd774d8f9bc22d543e60f95abf2e30c4ba50469d8"
OWNER12="e86e83908b8dc1ecad9caa68cb6ef293703b33471a158df83716579889ca3f25"
DONE12="8350c27f6914db72f8b08c8473e1d691d2875825c5a30fd9554bd2a9e55e3ebd"
ADAPTER="dca9f52872b7b3f143acecdc3e1f781f9e39a95e130b9065b3c7df23ba4095f1"
DIALOG=r'''# The original cold, readback and second-load clocks have already ended.
var _confirm13_count:int=0

func _confirm13_task()->void:
	_confirm13_count+=1

func _confirm13_point(label:String,modal:bool,count:int)->bool:
	var host13:Variant=game._presentation
	var a13:AudioStreamPlayer=host13._audio.get("voice")
	var ch13:Dictionary=_channel(a13)
	var ok13:bool=is_instance_valid(a13) and not ch13.is_empty()
	var row13:Dictionary={"at":label,"frame":Engine.get_process_frames(),"ts":Time.get_ticks_usec(),
		"cell":_location(),"visible":game._confirm.is_visible_in_tree(),"task":game._confirmation_task.is_valid(),
		"paused":game._motion_bridge._paused,"suspended":host13._audio_suspended,"voice":ch13,
		"id":str(a13.get_instance_id()) if ok13 else "","path":host13._audio_paths.get("voice",""),
		"offset":a13.get_meta("start_offset",-1.0) if ok13 else -1.0,"page":host13._voice_path,
		"callback":_confirm13_count,"held":not host13._portrait_voice.is_empty()}
	data.real_confirm.append(row13)
	var origin13:Dictionary=data.real_confirm[0]
	return ok13 and _line() and row13.cell==["OT","s03_03e.sob","line-415"] and not row13.suspended and not row13.held \
		and row13.visible==modal and row13.task==modal and row13.paused==modal and row13.callback==count \
		and ch13.playing and not ch13.paused and ch13.bus=="FormalVoice" and row13.page.is_empty() \
		and row13.id==origin13.id and row13.path==origin13.path and ch13.stream==origin13.voice.stream \
		and ch13.start==origin13.voice.start and row13.offset==origin13.offset

func _confirm13_story()->bool:
	data["real_confirm"]=[]
	if not game._ui.values.get("ask_title",true) or not _confirm13_point("hot",false,0):return false
	# The actual title command with its real task. Cancel before it can execute.
	game._request_title()
	var valid13:bool=_confirm13_point("opened",true,0)
	await RenderingServer.frame_post_draw
	valid13=_confirm13_point("drawn",true,0) and valid13
	await get_tree().process_frame
	game._confirm._finish(false)
	await get_tree().process_frame
	valid13=_confirm13_point("cancelled",false,0) and valid13
	if not _line() or game._confirm.visible:return false
	# The same production dialog with a no-op counter replacing the title action.
	game._ask("返回标题？当前未保存的位置会丢失。",_confirm13_task)
	valid13=_confirm13_point("repeat",true,0) and valid13
	game._confirm._finish(true)
	await get_tree().process_frame
	return _confirm13_point("confirmed",false,1) and valid13
'''

def source():
    need(sha(exact(cc.HERE/"cold12.py"))=="ea9313b3042598c06cd772333b0e7fc834410ddfaf45a66fb839ed9cee28961d","shared builder")
    core=base.source()
    need(cc.digest(core)=="054d2849d76ca2467af71d8cc9efcc6a692a50d5756c9bb9182b234adcb172de","prior probes")
    gate=b'\tif not check(await _cold_load("slot-02","hot"),"same-restore"):return'
    need(core.count(gate)==1,"hot anchor")
    raw=core.replace(gate,gate+b'\n\tcheck(await _confirm13_story(),"real-dialog")')+b"\n"+DIALOG.encode()
    combined.parse_gd(raw)
    return raw

def binding(a):
    for key in ("delta","pck","seal"):need(re.fullmatch("[a-f0-9]{64}",getattr(a,key) or ""),key)
    need(sha(exact(F/"release/tools08/cold13.py"))==ADAPTER,"r13 adapter")
    prior,rows,summary,pin=readback.sealed("coldbridge02","cold")
    need(pin==DONE12 and not summary["incomplete"] and all(base.adjudicate(rows).values()),"r12 archived cases")
    receipt=exact(STAGE/"seal.json",STAGE)
    need(sha(receipt)==a.seal and a.seal not in (base.PREV,OWNER12),"isolated owner")
    parent=cc.baseline.candidate(cc.CONFIG)
    scheme=cc.verify(VERSION,"bridge",a.delta,a.pck,parent,cc.BRIDGE)
    folder=I/"release"/VERSION
    meta=read(folder/"delta.json")
    doc=read(receipt)
    need(meta["owner_seal_sha256"]==a.seal and meta["owner_seal_utf8"].encode("utf8")==receipt.read_bytes()
         and meta["first_trial_sha256"]==base.PREV==doc["r11"] and meta["previous_trial_sha256"]==OWNER12==doc["r12"]
         and meta["adapter_sha256"]==ADAPTER and meta["tool_sha256"]=="81a273069e2e662eaf62a6ccd41d4fa26d6544de267917148bbc3b86ec978733"
         and meta["qa_marker_sha256"]==meta["request_sha256"] and meta["modules_scope"]=="parent only"
         and meta["modules"]==read(cc.MOTION/"delta.json")["modules"] and doc["production"] is False
         and doc["module"]=="bridge" and doc["version"]=="r13" and doc["parent_pck"]==cc.CONFIG.sha
         and set(doc["files"])==cc.BRIDGE,"owner and exact parent")
    from motion_pack import pk
    marker=json.loads(pk.parse((folder/PACK).read_bytes())[meta["diagnostic_marker"]])
    need(marker.items()<=meta.items() and {"owner_seal_sha256","previous_trial_sha256","first_trial_sha256",
         "adapter_sha256","qa_patch","parent_pck","parent_delta","diagnostic","publishable","label"}<=marker.keys(),"owner marker")
    for key,row in meta["qa_patch"].items():
        need(row.items()<=doc["files"][key].items() and sha(exact(STAGE/"project"/key,STAGE))==row["sha256"],key)
    return scheme|dict(owner_seal=a.seal,adapter=ADAPTER)

def seed(job,env,checks):
    pair.seed(job,env,checks)
    env["STORY_COLD_QA"]=QA
    env["STORY_EDGE_SHA"]=EDGE
    copy(STAGE/"qa.gd",job.parent/"host/coldqa.gd",QA)
    copy(STAGE/"edge.gd",job.parent/"host/coldedge.gd",EDGE)

def dialog(r):
    rows=r["real_confirm"]
    ref=next(v for v in r["ticks"] if v["op"]=="hot" and v["label"]=="before-card")
    pattern=[("hot",False,0),("opened",True,0),("drawn",True,0),("cancelled",False,0),
             ("repeat",True,0),("confirmed",False,1)]
    if [(x["at"],x["visible"],x["callback"]) for x in rows]!=pattern:return False
    return all((x["cell"]==["OT","s03_03e.sob","line-415"] and x["voice"]["playing"] is True
       and x["voice"]["paused"] is False and x["held"] is False and x["suspended"] is False
       and x["paused"] is x["visible"] and x["task"] is x["visible"]
       and x["id"]==ref["voice"]["player"] and x["path"]==cc.CUE and x["page"]==""
       and x["offset"]==ref["voice"]["offset"] and x["voice"]["stream"]==ref["voice"]["stream"]
       and x["voice"]["start"]==ref["voice"]["start"] and x["voice"]["bus"]=="FormalVoice") for x in rows)

def inspect(job,r,checks):
    ret=pair.inspect(job,r,checks)
    controls=ret["observations"]
    state=base.adjudicate(r)
    state.pop("edge_r12")  # Verify this revision against its new, separately pinned edge file below.
    controls.update(state)
    controls["real_dialog"]=dialog(r)
    test=r["edge"]["test"]
    controls["edge_r13"]=r["edge"]["script"]==EDGE and test["ok"] is True and test["patched"] is True and test["errors"]==[]
    for name in ("modal","domain","rebuilt"):
        controls["injected/"+name]=test["raw"][name].get("ok") is True
    early=read(job/"cold-prior.json")
    controls["before_fixtures"]=sha(job/"cold-prior.json")==r["fixture"]["prior"] and not early["errors"] and all(
        early[k]==r[k] for k in ("cards","loaded","ticks","snap","timeline","fast","pause_good","real_confirm"))
    ret["incomplete"]=[k for k,v in controls.items() if v is not True]
    return ret|dict(prior_run=DONE12,prior_edge=base.OLD_EDGE,actual_dialog=r["real_confirm"],
        isolated_tests=r["fixture"]["test"]["checked"],isolated_edge=test["raw"])

def main():
    cli=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    cli.add_argument("label",choices=[VERSION])
    for k in ("delta","pck","seal"):cli.add_argument(k,nargs="?")
    cli.add_argument("--scheduled",metavar="PROBE_SHA256")
    a=cli.parse_args()
    checks=isolate.configure()
    raw=source()
    need(sha(exact(STAGE/"qa.gd",STAGE))==QA and sha(exact(STAGE/"edge.gd",STAGE))==EDGE,"new owner accessory")
    combined.parse_gd((STAGE/"edge.gd").read_bytes())
    checks.update(generated=cc.digest(raw),runner=sha(Path(__file__).resolve()),warm=None,
                  fixture=cc.baseline.SLOT,previous=DONE12,prior_edge=base.OLD_EDGE,qa=QA,edge=EDGE,expected=base.prior()[0])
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
