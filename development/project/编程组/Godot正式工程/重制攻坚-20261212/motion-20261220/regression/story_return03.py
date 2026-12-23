"""Retry the two unresolved fields of storyrest01, preserving its failure and all prior gates."""
import argparse
import hashlib
from pathlib import Path
from types import SimpleNamespace
from regress import WORK,HERE,exact,sha,read,need
import isolate,combined,story_remainder as r

LABEL="storyrest03"
OLD="58bb85cb468a5d4f9706d45609010322591ad2054e1b2f11794ac3f9149c047c"
PRIOR="547a437bae30a667d894c1a2acd106a8bf8373276b6631e20993c21cab7edebd"

def assemble():
    need(sha(HERE/"story_remainder.py")=="835e8f2621fca98e81d4a0a763bba9dd6a8fb5059eb84d6774783050d87e1470","old source")
    raw,checks=r.assemble()
    o=exact(WORK/"storyrest01",WORK)
    old=read(o/"candidate/result.json")
    need(sha(o/"candidate/result.json")==OLD and sha(o/"probe.gd")==checks["generated"]==PRIOR and
         old["errors"]==["hiy-window","store-failure-protection"] and old["slot_origin"]["sha256"]==r.prev.DONOR_SHA
         and old["pin"]==r.prev.CONFIG.sha and old["hiy_window"]["failure"]["gate"]=="mode-changed","old receipt")
    edits=[
        ('if run_mode!="base":prefs["motion_quality"]="off" if run_mode=="off" else "high"',
         'if run_mode!="live":return'),
        ('func _process(_dt:float)->void:', '''var _return_seen:bool=false
func _process(_dt:float)->void:
	if armed and deadline>0 and data.has("hiy_window") and is_instance_valid(game):
		if game._playing and game._prelude_active():_return_seen=true
		if _return_seen and not game._playing and game._overlay==game._navigation and game._title.visible and not game._confirm.visible:
			data["navigation_exit"]=Engine.get_process_frames()
			game._close_overlay()
			_return_seen=false'''),
        ('func _cut_resume()->void:', '''func _cut_resume()->void:
	var quality_source:Variant=game._ui.preferences
	data["quality"]={"requested_before":quality_source.settings_snapshot().get("motion_quality"),"bridge_before":_module(game.get_node_or_null("MotionBridge"))}
	if quality_source.settings_snapshot().get("motion_quality")!="high":quality_source._change("motion_quality","high")
	await wait_s(.45)
	data.quality["requested_after"]=game._ui.values.get("motion_quality")
	data.quality["bridge_after"]=_module(game.get_node_or_null("MotionBridge"))
	if not check(data.quality.requested_after=="high" and data.quality.bridge_after.get("mode")=="high"
			and not data.quality.bridge_after.get("paused",true),"actual-quality"):return'''),
        ('if not await wait_until(func()->bool:return _hw_title(),9000):return false',
         '''if not await wait_until(func()->bool:return _hw_title(),9000):
			data["cleanup_failed"]={"playing":game._playing,"title":game._title.visible,"nav":game._overlay==game._navigation,
				"overlay":game._overlay!=null,"confirm":game._confirm.visible,"voice":voice_state(),"policy":_module(game.get_node_or_null("MotionBridge"))}
			return false'''),
    ]
    for old,new in edits:
        need(raw.count(old.encode())==1,old)
        raw=raw.replace(old.encode(),new.encode())
    need(raw.endswith(r.hw.PART.read_bytes()) and raw.count(b'check(await _cut_storage(),"store-failure-protection")')==1,
         "unaltered frame and storage gates")
    checks["generated"]=hashlib.sha256(raw).hexdigest()
    checks["hiy_window"]=r.hw.inputs(raw)
    checks["resume_after"]={"failed":OLD,"original":PRIOR,"runner":sha(Path(__file__).resolve())}
    combined.parse_gd(raw)
    return raw,checks

def inspect(job,result):
    q=result["quality"]
    need(q["requested_after"]=="high" and q["bridge_after"]["mode"]=="high" and result["checks"]["actual-quality"],"mode")
    return r.inspect(job,result)|{"quality":q,"failed_earlier":OLD,"navigation_exit":result.get("navigation_exit")}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("label",choices=[LABEL])
    ap.add_argument("--scheduled",metavar="GENERATED_SHA256")
    opts=ap.parse_args()
    raw,checks=assemble()
    print("probe",checks["generated"],"runner",sha(Path(__file__).resolve()))
    if not opts.scheduled:return
    need(opts.scheduled==checks["generated"],"probe pin")
    options=SimpleNamespace(label=LABEL,mode="live",scheduled=True,**vars(r.prev.CONFIG))
    job,result=isolate.launch(options,r.CASE,raw,checks,r.seed,timeout=130)
    isolate.close(job,inspect(job,result))
if __name__=="__main__":main()
