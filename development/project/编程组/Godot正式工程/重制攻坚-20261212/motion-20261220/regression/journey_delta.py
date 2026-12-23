"""Bounded 08 continuation. The genuine menu autosave is the only prior progress file imported."""
import argparse
from pathlib import Path
import hashlib
import bundle
import combined
import cross_turns
import isolate
import regress as base
from regress import USER,WORK,HERE,leaf,sha,exact,read,need,emit

PART=HERE/"branch_return.gdpart"
PREV=WORK/"journey08/journey"
SAVE=PREV/"roaming"/USER/"formal-saves-cleared/auto-02.a.save"
ORIGINAL="0b33bf0aced28acdfecb6705e3c5a10d8335dd8cad6b32aaa57abe4512fc7ca7"
PROBE="58fd0f6d18e8a895a8975a18c199896883be1e485b4abc668105721475f46394"


def source():
    template=bundle.source("journey")
    need(hashlib.sha256(template).hexdigest()==PROBE==sha(PREV.parent/"probe.gd"),"old template")
    text=template.decode()
    start=text.index("func _pick(row:int,target:String)")
    end=text.index('\tif not check(_menu(),"menu"):return',start)
    text=text[:start]+PART.read_text("utf8")+'''
func branch()->void:
	if not check(await _from_menu(),"at-choice"):return
'''+text[end:]
    text=text.replace('\tawait press(back)\n\tif game._confirm.visible:await press(game._confirm.get_ok_button())',
        '''	if not check(await _branch_press(back,"back"),"back-sent"):return
	if game._confirm.visible:await press(game._confirm.get_ok_button())''')
    # Preserve the first failed probe, allow only still-unrun cases after a clean title release.
    text=text.replace('all.frozen={}','all.frozen={}\n\tall.failed={}')
    text=text.replace('''		await _execute_part(job)
		if not data.errors.is_empty():return''',
        '''		await _execute_part(job)
		if game.state_changed.is_connected(_trace_br):game.state_changed.disconnect(_trace_br)
		if not data.errors.is_empty():
			all.failed[job]=data.duplicate(true)
			if not game.all_ages_enabled() or game._state.get("kind") in ["blocked","age_intermission"] or game._status.is_visible_in_tree():return
			if game._overlay==game._navigation:game._close_overlay()
			if game._overlay!=null:return
			if game._playing and not await home():return
			if not game._ui.artwork.is_visible_in_tree() or not game._motion_bridge._stock_nodes.is_empty():return
			data=all
			scenario=group
			check(false,job+"-failed")
			continue''')
    need(text.count("back-sent")==1 and "all.failed[job]" in text and "await _from_menu()" in text,"new cases")
    return text.encode()


def seed(job,env):
    need(Path(env["APPDATA"])==job/"roaming","environment")
    base.copy(SAVE,job/"roaming"/USER/"formal-saves-cleared"/SAVE.name,ORIGINAL)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=leaf)
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    a.mode,a.sha,a.version="live",cross_turns.PCK,"combined08"
    need(sha(exact(SAVE,PREV))==ORIGINAL and sha(PREV/"result.json")==
         "ccfc027732e918b004c22075ea6f54a5690f03d24b6d5dfffe04ec126102e9d1","original evidence")
    old=read(PREV/"result.json")
    need(old["pin"]==a.sha and old["all_ages"] and old["profile"]=="cleared" and old["errors"]==["branch0"]
         and old["cards"][0]["position"]==["OT","s01_02c.sob","native-choice-15612"],"actual starting point")
    checks=isolate.configure()
    checks["donor"]=ORIGINAL
    raw=source()
    combined.parse_gd(raw)
    combined.authorize(cross_turns.DELTA)
    base.candidate(a.version,a.sha,a.mode)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),PART,HERE/"bundle.py",HERE/"isolate.py",HERE/"cross_turns.py")}
    checks["trial"]["generated"]=hashlib.sha256(raw).hexdigest()
    if a.label=="audit":
        print(checks["trial"])
        return
    need(a.scheduled and not (WORK/a.label).exists(),"seat")
    job,r=isolate.launch(a,"journey",raw,checks,seed_extra=seed)
    result=bundle.inspect(job,r,checks)
    trial=read(job/"branch.json")
    need([c["key"] for c in trial["inputs"]]==["row-0","back","row-1"]
         and all(len(c["signals"])==1 for c in trial["inputs"]),"button receipt")
    need([c["position"] for c in trial["cards"][:4]]==
         [trial["donor"],["OT","s01_02d1.sob","line-14"],trial["donor"],["OT","s01_02d2.sob","line-14"]],"location")
    isolate.close(job,result)


if __name__=="__main__":
    main()
