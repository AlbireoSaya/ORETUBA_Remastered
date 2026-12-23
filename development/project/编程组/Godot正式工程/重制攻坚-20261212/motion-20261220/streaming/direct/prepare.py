"""Single-owner experimental delta over mix02. Never modifies the formal handoff."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from candidates import ADAPTER, replace
import probe as p
import report as r

MIX02 = "953b2c5fe8423a1ee383d3a5a995a52dd5d63101ff08347d48fe44c82c04067c"
SOURCE = r.HERE/"mix02/project"/ADAPTER
DIRECT = '''
const PortraitHooks := preload("res://motion/actors/hooks.gd")
var _direct_slot: Dictionary = {}


# These pages have already passed the normal scope, source, resolution and
# native-page checks. Reuse only the genuine visible nodes in their real order.
func _retain_slot(plan: Dictionary, former: Dictionary, incoming: Dictionary, recipe: Dictionary) -> bool:
	if not plan.get("direct",false) or not plan.get("pure",false) or plan.slots.size() != 1:
		return false
	if recipe.get("kind") != "cross" or recipe.get("duration_ms",0) <= POSE_HOLD_MS \\
			or recipe.get("prepare",{}).get("kind") != "externally_prepared_portrait":
		return false
	if not former.has("entries") or not incoming.has("entries"):
		return false
	if former.entries.size() != incoming.entries.size() or former.entries.size() != stage._sprite_nodes.size() + 1:
		return false
	if not stage._background.visible or stage._background.texture != former.entries[0].texture \\
			or former.entries[0].texture != incoming.entries[0].texture:
		return false
	var slot: String = plan.slots[0]
	var proposal: Dictionary = {}
	var ordinal := -1
	for i: int in range(1,former.entries.size()):
		var a: Dictionary = former.entries[i]
		var b: Dictionary = incoming.entries[i]
		if a.get("slot") != b.get("slot") or a.asset.has("ot_portrait_effect_word") or b.asset.has("ot_portrait_effect_word"):
			return false
		var node: TextureRect = stage._sprite_nodes.get(a.slot)
		if not is_instance_valid(node) or node.is_queued_for_deletion() or node.get_parent() != stage._layers \\
				or not node.visible or node.get_index() <= ordinal or node.texture != a.texture \\
				or not node.scale.is_equal_approx(Vector2.ONE) or not is_zero_approx(node.rotation) \\
				or not is_equal_approx(node.modulate.a,1.0) or node.has_node(PortraitHooks.Pages.HOLD) or node.has_node(PortraitHooks.Pages.ECHO):
			return false
		if node.material and (not node.material is ShaderMaterial or node.material.shader != stage._canvas_clip_shader):
			return false
		ordinal = node.get_index()
		if a.slot != slot:
			if a.texture != b.texture:
				return false
			continue
		if not b.texture is ImageTexture or not a.texture is ImageTexture or not b.args.get("clip_to_canvas",false):
			return false
		proposal = {"key":slot,"old":node,"current":a,"next":b,"temporary":null}
	if proposal.is_empty():
		return false
	_direct_slot = proposal
	_install_pose(plan,former,incoming,recipe)
	overlay.hide()
	overlay.texture = null
	return true


func _layout_direct() -> void:
	var node: TextureRect = _direct_slot.get("temporary")
	if not is_instance_valid(node):
		return
	var box: Rect2 = stage._scaled_rect(Rect2(_direct_slot.next.rect),Vector2(CANVAS))
	node.position = box.position
	node.size = box.size
	stage._update_sprite_clip(node,Vector2(CANVAS),true,0)


# The old node stays in the stage's saved physical page until the source's
# commit event. Only the transient presentation changes at the pose deadline.
func _switch_direct() -> void:
	if _direct_slot.is_empty() or _direct_slot.temporary != null:
		return
	if not is_instance_valid(_direct_slot.old):
		return
	var slot: String = _direct_slot.key
	var old: TextureRect = _direct_slot.old
	if not is_instance_valid(old) or old.is_queued_for_deletion() or old.get_parent() != stage._layers \\
			or stage._sprite_nodes.get(slot) != old or old.texture != _direct_slot.current.texture:
		return
	var prior := PortraitHooks.Pages.previous(old,_direct_slot.current.asset)
	var node: TextureRect = stage._texture_node(stage._layers)
	node.texture = _direct_slot.next.texture
	node.modulate = old.modulate
	node.texture_filter = old.texture_filter
	stage._layers.move_child(node,old.get_index()+1)
	_direct_slot.temporary = node
	_layout_direct()
	PortraitHooks.drop(old,true)
	old.hide()
	var nested: bool = stage.has_meta(PUBLISH_AGE)
	var saved: Variant = stage.get_meta(PUBLISH_AGE) if nested else null
	var ages: Dictionary = {}
	ages[slot] = _pose_age
	stage.set_meta(PUBLISH_AGE,ages)
	var rows: Dictionary = {}
	rows[slot] = {"node":node,"asset":_direct_slot.next.asset}
	var before: Dictionary = {}
	before[slot] = prior
	PortraitHooks.publish_rows(stage,rows,before,"stage",stage._canvas_clip_shader)
	if nested:
		stage.set_meta(PUBLISH_AGE,saved)
	else:
		stage.remove_meta(PUBLISH_AGE)
	_pose_new = true


func _release_direct(commit: bool) -> void:
	if _direct_slot.is_empty():
		return
	var held: Dictionary = _direct_slot
	_direct_slot = {}
	if not is_instance_valid(held.temporary):
		return
	var node: TextureRect = held.temporary
	PortraitHooks.drop(node,commit)
	node.hide()
	node.queue_free()
	if not is_instance_valid(held.old):
		return
	var old: TextureRect = held.old
	if not old.is_queued_for_deletion() and stage._sprite_nodes.get(held.key) == old:
		old.show()
		if not commit and old.texture == held.current.texture and not MotionBridge.stock_context(stage).is_empty():
			PortraitHooks.offer(stage,old,held.current.asset,held.key,"stage",stage._canvas_clip_shader)


'''


def make():
    assert r.sha(SOURCE)==MIX02
    s=SOURCE.read_text("utf8")
    s=replace(s,"func _publish(chapter, catalog, owner: int) -> bool:",DIRECT+"func _publish(chapter, catalog, owner: int) -> bool:")
    s=replace(s,'\treturn {"slots":slots,"pure":pure,"midpoint":midpoint}',
              '\treturn {"slots":slots,"pure":pure,"midpoint":midpoint,"direct":pure and not restoring}')
    s=replace(s,"\tvar times: Dictionary = {}", "\t_release_direct(true)\n\tvar times: Dictionary = {}")
    s=replace(s,"\toverlay.size=box.size", "\toverlay.size=box.size\n\t_layout_direct()")
    s=replace(s,"func _clear_render()->void:\n", "func _clear_render()->void:\n\t_release_direct(false)\n")
    s=replace(s,'\tif plan.get("midpoint",false):',"""	if _retain_slot(plan,old_page,new_page,recipe):
		return
	if plan.get("midpoint",false):""")
    s=replace(s,'\t\tif not _filter_pose_pages.is_empty():',"""		if not _direct_slot.is_empty():
			if use_new and not _pose_new:
				_switch_direct()
			return {"phase":phase,"edge_rows":rows,"new_columns":cols}
		if not _filter_pose_pages.is_empty():""")
    s=replace(s,'if material==null or port.clock.active.is_empty():return _fail("ot_approx_transition_material_unbound")',
              'if (material==null and _direct_slot.is_empty()) or port.clock.active.is_empty():return _fail("ot_approx_transition_material_unbound")')
    assert p.parser.parse(s).data == "start"
    for label in ("KAZ","s01_02a","line-938","41348","StreamDiag","DIRECT_ONLY","test_mode"):
        assert label not in s
    return s.encode("utf8")


def main():
    ap=argparse.ArgumentParser()
    op=ap.add_mutually_exclusive_group()
    op.add_argument("--write",action="store_true")
    op.add_argument("--verify",action="store_true")
    ns=ap.parse_args()
    raw=make()
    path=HERE/"project"/ADAPTER
    if ns.write or ns.verify:
        assert path.resolve().is_relative_to(HERE)
        if ns.write:
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as f:
                f.write(raw)
        assert path.read_bytes()==raw
    print(len(raw),p.sha(raw))


if __name__=="__main__":
    main()
