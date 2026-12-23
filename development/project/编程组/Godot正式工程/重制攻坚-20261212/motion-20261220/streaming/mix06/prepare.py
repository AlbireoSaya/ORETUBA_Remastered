"""Narrow, optional live handoff over immutable mix05. No changes to scene data."""
from pathlib import Path
from ast import parse, Assign, literal_eval
import argparse
import sys

HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME.parent))
from candidates import ADAPTER,replace
import probe as p
import report as r

MIX05="8642cb17cafc1cacba9dacbb7f30a70c8d0a2960f8224ff21abc83397a69e686"
SOURCE=HOME.parent/"mix05/project"/ADAPTER
DEST=HOME/"project"/ADAPTER
EXPERIMENT=HOME.parent/"direct/project"/ADAPTER
ORIGINAL=HOME.parent/"direct/prepare.py"
ELIGIBLE='''
# Check the issued view's native placement. A wider drawing can have a
# different origin even when the same anchor is held. Never absorb a zoom,
# changed costume, body framing, native entrance, or pending movement.
func _same_stance(context: Dictionary, a: Dictionary, b: Dictionary) -> bool:
	var first := PoseMode.resolve(context,a.asset,Vector2i(a.texture.get_size()))
	var last := PoseMode.resolve(context,b.asset,Vector2i(b.texture.get_size()))
	if first.is_empty() or last.is_empty():
		return false
	for key: String in ["actor_id","character_id","camera","outfit"]:
		if str(first.get(key,"")).is_empty() or first.get(key) != last.get(key):
			return false
	var anchors: Array[Vector2i] = []
	for i: int in 2:
		var view: Dictionary = first if i == 0 else last
		var item: Dictionary = a if i == 0 else b
		var rect: Rect2i = item.rect
		var origin: Variant = view.get("native_origin")
		if not _pair_is(view.get("native_size"),rect.size.x,rect.size.y) or not origin is Array \\
				or origin.size() != 2 or not _integer(origin[0]) or not _integer(origin[1]) \\
				or not _pair_is(item.args.get("canvas"),800,600) or _outside_page(item.args):
			return false
		anchors.append(rect.position - Vector2i(int(origin[0]),int(origin[1])))
	return anchors[0] == anchors[1]


func _live_geometry(node: TextureRect, item: Dictionary) -> bool:
	var expected: Rect2 = stage._scaled_rect(Rect2(item.rect),Vector2(CANVAS))
	return node.position.is_equal_approx(expected.position) and node.size.is_equal_approx(expected.size) \\
			and not node.flip_h and not node.flip_v and not node.use_parent_material \\
			and node.z_index == 0 and node.pivot_offset.is_equal_approx(Vector2.ZERO)


func _still_permitted(held: Dictionary) -> bool:
	if stage._ot_visual_scope != held.scope:
		return false
	var now := MotionBridge.stock_context(stage)
	if now.get("source") != held.scope.source or now.get("scene") != held.scope.scene:
		return false
	for key: String in ["epoch","visit_id"]:
		if held.context.has(key) and now.get(key) != held.context[key]:
			return false
	return true


'''


def direct_fragment():
    assert r.sha(EXPERIMENT)=="b25e407910933a7a78c37779c13048d4f659a09cd8834b7db1c94db98eebf7a3"
    raw,=[literal_eval(x.value) for x in parse(ORIGINAL.read_text("utf8")).body if isinstance(x,Assign)
          and getattr(x.targets[0],"id","")=="DIRECT"]
    assert raw in EXPERIMENT.read_text("utf8")
    src=replace(raw,"func _retain_slot(",ELIGIBLE+"func _retain_slot(")
    src=replace(src,'''	if not former.has("entries") or not incoming.has("entries"):''',
                    '''	if stage._paused or not stage._layers.is_visible_in_tree() or not plan.entries.is_empty():
		return false
	var context := MotionBridge.stock_context(stage)
	if context.is_empty() or not _same(context,plan.direct):
		return false
	if not former.has("entries") or not incoming.has("entries"):''')
    src=replace(src,'if not plan.get("direct",false) or not plan.get("pure",false) or plan.slots.size() != 1:',
                'if not plan.get("direct") is Dictionary or not plan.get("pure",false) or plan.slots.size() != 1:')
    src=replace(src,'\t\tif a.slot != slot:', '''		if not _live_geometry(node,a) or a.args.z != b.args.z \\
				or not a.args.get("clip_to_canvas",false) or not b.args.get("clip_to_canvas",false):
			return false
		if a.slot != slot:''')
    src=replace(src,'if not _live_geometry(node,a) or a.args.z != b.args.z',
                'if not _live_geometry(node,a) or not a.args.has("z") or a.args.z != b.args.get("z")')
    src=replace(src,'\tvar ordinal := -1','''	for sibling: Node in stage._layers.get_children():
		if sibling is CanvasItem and sibling.visible and not stage._sprite_nodes.values().has(sibling):
			return false
	var ordinal := -1''')
    src=replace(src,'if a.texture != b.texture:',
                'if a.texture != b.texture or PoseMode.resolve(context,a.asset,Vector2i(a.texture.get_size())).is_empty():')
    src=replace(src,'\t\tproposal = {"key":slot,"old":node,"current":a,"next":b,"temporary":null}',
                 '''		if not _same_stance(context,a,b):
			return false
		proposal = {"key":slot,"old":node,"current":a,"next":b,"temporary":null,
			"scope":active.scope,"context":context,"former":former,"incoming":incoming}''')
    src=replace(src,'\tif not is_instance_valid(_direct_slot.old):',
                '\tif not _still_permitted(_direct_slot) or not is_instance_valid(_direct_slot.old):')
    src=replace(src,'or stage._sprite_nodes.get(slot) != old or old.texture != _direct_slot.current.texture:',
                'or stage._sprite_nodes.get(slot) != old or old.texture != _direct_slot.current.texture \\\n\t\t\tor not old.visible or not _live_geometry(old,_direct_slot.current):')
    src=replace(src,'if not commit and old.texture == held.current.texture and not MotionBridge.stock_context(stage).is_empty():',
                'if not commit and old.texture == held.current.texture and _still_permitted(held):')
    return src


def make():
    assert r.sha(SOURCE)==MIX05
    s=SOURCE.read_text("utf8")
    fn="func _publish(chapter, catalog, owner: int, immediate_entries: Array) -> bool:"
    s=replace(s,fn,direct_fragment()+fn)
    s=replace(s,'\treturn {"slots":slots,"entries":entries,"pure":pure,"midpoint":midpoint and not slots.is_empty()}',
                '''	var plan := {"slots":slots,"entries":entries,"pure":pure,"midpoint":midpoint and not slots.is_empty()}
	if pure and not restoring and slots.size() == 1 and entries.is_empty():
		plan["direct"] = context
	return plan''')
    s=replace(s,"\tvar times: Dictionary = {}","\tif ongoing:\n\t\t_release_direct(true)\n\tvar times: Dictionary = {}")
    s=replace(s,"\toverlay.size=box.size","\toverlay.size=box.size\n\t_layout_direct()")
    s=replace(s,'func _clear_render()->void:\n','func _clear_render()->void:\n\t_release_direct(false)\n')
    s=replace(s,'\tif plan.get("midpoint",false):','''	if _retain_slot(plan,old_page,new_page,recipe):
		return
	if plan.get("midpoint",false):''')
    s=replace(s,'func _material_sample(sample:Dictionary)->Dictionary:',
                'func _material_sample(sample:Dictionary,catalog = null)->Dictionary:')
    s=replace(s,'\t\tvar use_new := _pose_age >= _pose_deadline','''		var use_new := _pose_age >= _pose_deadline
		if not _direct_slot.is_empty():
			# The native terminal draw immediately publishes its physical page.
			if use_new and not _pose_new and not sample.final_frame_ready:
				_switch_direct()
				if not _pose_new:
					# The accepted frames are still owned by this clock. A mode
					# change may withdraw optional animation before the cut.
					var held := _direct_slot
					var fallback := {"slots":_pose_slots.duplicate(),"entries":[],
						"pure":true,"midpoint":false}
					_show_pages(held.former,held.incoming,null,recipe,catalog,fallback)
					return _material_sample(sample,catalog)
			return {"phase":phase,"edge_rows":rows,"new_columns":cols}''')
    s=replace(s,'var visual:=_material_sample(sample)','var visual:=_material_sample(sample,catalog)')
    s=replace(s,'if material==null or port.clock.active.is_empty():return _fail("ot_approx_transition_material_unbound")',
                'if (material==null and _direct_slot.is_empty()) or port.clock.active.is_empty():return _fail("ot_approx_transition_material_unbound")')
    assert p.parser.parse(s).data=="start"
    assert all(w not in s for w in ["KAZ","s01_02a","line-938","line-942","StreamDiag","41348","30600"])
    return s.encode("utf8")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    opts=ap.add_mutually_exclusive_group()
    opts.add_argument("--write",action="store_true")
    opts.add_argument("--verify",action="store_true")
    ns=ap.parse_args()
    raw=make()
    if ns.write:
        assert DEST.resolve().is_relative_to(HOME)
        DEST.parent.mkdir(parents=True,exist_ok=True)
        with DEST.open("xb") as f:
            f.write(raw)
    if ns.write or ns.verify:
        assert DEST.read_bytes()==raw
    print(ADAPTER,len(raw),p.sha(raw))
