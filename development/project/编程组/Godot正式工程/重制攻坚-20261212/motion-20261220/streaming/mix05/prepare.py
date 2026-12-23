"""OT native entrances and exits retain the original whole-page transition."""
from pathlib import Path
import argparse
import sys

HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME.parent))
from candidates import ADAPTER,replace
import probe as p
import report as r
MIX04="620e13a1188b245f27e68684bb2b6ff6590fedd90a93079a88fe680c43ee972d"
SOURCE=HOME.parent/"mix04/project"/ADAPTER
DEST=HOME/"project"/ADAPTER
GUARD='''
# _layer_dict has already applied anchor, movement, and any active zoom.
# Match the exact integer destination used by both frozen native pages.
# Mirrors leave this footprint unchanged. Unknown geometry cannot prove
# absence; never guess from source dimensions, overlap or nearby actors.
func _outside_page(layer: Dictionary) -> bool:
	var opacity: float = float(layer.get("opacity",1.0))
	if opacity == 0.0:
		return true
	var box := _target_rect(layer,Vector2.ONE,false)
	if box.size.x <= 0 or box.size.y <= 0:
		return false
	return not Rect2i(Vector2i.ZERO,CANVAS).intersects(box)


'''

def make():
    assert r.sha(SOURCE)==MIX04
    s=SOURCE.read_text("utf8")
    s=replace(s,'var _pose_slots: Array[String] = []','var _pose_slots: Array[String] = []\nvar _entry_slots: Array[String] = []')
    s=replace(s,'func _pose_plan(',GUARD+'func _pose_plan(')
    s=replace(s,'\tvar slots: Array[String] = []','\tvar slots: Array[String] = []\n\tvar entries: Array[String] = []')
    s=replace(s,'''		slots.append(str(slot))
	if slots.is_empty():
		return {}
	return {"slots":slots,"pure":pure,"midpoint":midpoint}''',
              '''		if _outside_page(a) or _outside_page(b):
			entries.append(str(slot))
			pure = false
			continue
		slots.append(str(slot))
	if slots.is_empty() and entries.is_empty():
		return {}
	return {"slots":slots,"entries":entries,"pure":pure,"midpoint":midpoint and not slots.is_empty()}''')
    s=replace(s,'\t_pose_slots.assign(plan.slots)', '''	_entry_slots.assign(plan.entries)
	_pose_slots.assign(plan.slots)
	if _pose_slots.is_empty():
		return''')
    s=replace(s,'''func _publish(chapter, catalog, owner: int) -> bool:
	if owner != _pose_owner:
		return chapter._install(active.new_frame,catalog)
	var times: Dictionary = {}
	for slot: String in _pose_slots:
		times[slot] = _pose_age''',
              '''func _publish(chapter, catalog, owner: int, immediate_entries: Array) -> bool:
	var ongoing: bool = owner == _pose_owner
	if not ongoing and immediate_entries.is_empty():
		return chapter._install(active.new_frame,catalog)
	var times: Dictionary = {}
	if ongoing:
		for slot: String in _pose_slots:
			times[slot] = _pose_age
	# This field accounts only for the optional wait budget, not the clock.
	# Never reveal the outgoing offstage body on an immediate or early end.
	var native: Array = _entry_slots if ongoing else immediate_entries
	for slot: String in native:
		times[slot] = maxi(POSE_HOLD_MS,_pose_age) if ongoing else POSE_HOLD_MS''')
    for a in ('old','incoming','restored.old_frame','restored.new_frame'):
        s=replace(s,f'_prepare_page({a},catalog,not plan.is_empty())',
                    f'_prepare_page({a},catalog,not plan.get("slots",[]).is_empty())')
    s=replace(s,'''		if not _apply_event(ev,catalog):
			return _fail("ot_source_transition_physical_commit_failed")''',
              '''		var immediate_entries: Array = []
		if int(ev.owner) == new_owner and receipt.status == "immediate":
			immediate_entries = plan.get("entries",[])
		if not _apply_event(ev,catalog,immediate_entries):
			return _fail("ot_source_transition_physical_commit_failed")''')
    s=replace(s,'func _apply_event(event:Dictionary,catalog)->bool:',
                'func _apply_event(event:Dictionary,catalog,immediate_entries: Array = [])->bool:')
    s=replace(s,'_publish(chapter,catalog,int(event.owner))','_publish(chapter,catalog,int(event.owner),immediate_entries)')
    s=replace(s,'\t_pose_slots.clear()','\t_pose_slots.clear()\n\t_entry_slots.clear()')
    s=replace(s,'\t\tif not _filter_pose_pages.is_empty():',
              '''		if _pose_slots.is_empty():
			displayed = phase
		elif not _filter_pose_pages.is_empty():''')
    assert p.parser.parse(s).data=="start"
    assert all(name not in s for name in ["KIN03","s02_15c","s01_12c2","30600","10416","StreamDiag"])
    return s.encode("utf8")


if __name__ == "__main__":
    ap=argparse.ArgumentParser()
    ops=ap.add_mutually_exclusive_group()
    ops.add_argument("--write",action="store_true")
    ops.add_argument("--verify",action="store_true")
    ns=ap.parse_args()
    raw=make()
    if ns.write:
        assert DEST.resolve().is_relative_to(HOME)
        DEST.parent.mkdir(parents=True,exist_ok=True)
        with DEST.open("xb")as f:
            f.write(raw)
    if ns.write or ns.verify:
        assert DEST.read_bytes()==raw
    print(ADAPTER,len(raw),p.sha(raw))
