"""Refuse a live handoff while any retained physical slot is changing."""
import argparse
from pathlib import Path
import sys

HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME.parent))
from candidates import ADAPTER,replace
import probe as p
import report as r

MIX06="3fe28b92fd2e8bf0e33007ec4f138bfc5449bfcb723ed0094063704e1e7f5f1f"
SOURCE=HOME.parent/"mix06/project"/ADAPTER
DEST=HOME/"project"/ADAPTER
GUARD='''
# H252 can update the parent texture before a portrait has completed its
# previous pose or expression. Check the drawing that is actually on screen,
# including every companion. Do not wake the optional service to inspect it.
func _settled_surface(node: TextureRect, item: Dictionary, view: Dictionary) -> bool:
	if view.is_empty() or not is_instance_valid(node) or node.is_queued_for_deletion() \\
			or not node.is_visible_in_tree() or node.get_parent() != stage._layers \\
			or stage._sprite_nodes.get(item.slot) != node or node.texture != item.texture \\
			or not _live_geometry(node,item) or not is_equal_approx(node.modulate.a,1.0) \\
			or not node.scale.is_equal_approx(Vector2.ONE) or not is_zero_approx(node.rotation) \\
			or not stage._remaining_motion(item.slot).is_empty() \\
			or node.has_node(PortraitHooks.Pages.HOLD) or node.has_node(PortraitHooks.Pages.ECHO):
		return false
	if node.material and (not node.material is ShaderMaterial or node.material.shader != stage._canvas_clip_shader):
		return false
	var link: Variant = node.get_meta(PortraitHooks.META,{})
	if not link is Dictionary or link.get("kind") != "stage" or link.get("key") != item.slot \\
			or not link.get("texture") is WeakRef or link.texture.get_ref() != item.texture \\
			or not link.get("owner") is WeakRef or link.owner.get_ref() != stage:
		return false
	var live: Variant = node.get_node_or_null(PortraitHooks.CHILD)
	if live == null:
		return is_equal_approx(node.self_modulate.a,1.0)
	var renderer_script: Script = live.get_script() as Script
	if renderer_script == null or renderer_script.resource_path != "res://motion/actors/slot.gd" \\
			or live.is_queued_for_deletion() or not live.is_visible_in_tree() \\
			or node.self_modulate.a != 0.0 or not is_equal_approx(live.modulate.a,1.0) \\
			or not is_equal_approx(live.self_modulate.a,1.0) or not live.has_meta(&"_story_service") \\
			or live.pending() or not live.is_ready_to_draw() \\
			or live._hold_id != 0 or not live._frame_rect.has_area() \\
			or live.label() != view.id or live.requested() != view.id:
		return false
	var service: Variant = live.get_meta(&"_story_service")
	if not service is WeakRef or not is_instance_valid(service.get_ref()):
		return false
	var shown: Variant = live._shown
	return is_instance_valid(shown) and not shown.is_queued_for_deletion() and shown.get_parent() == live \\
			and shown.id == view.id and shown.source == item.texture and shown.same_view(view,item.texture)


'''

def make():
    assert r.sha(SOURCE)==MIX06
    s=SOURCE.read_text("utf8")
    s=replace(s,"func _retain_slot(",GUARD+"func _retain_slot(")
    s=replace(s,"\tvar ordinal := -1","\tvar retained: Array[Dictionary] = []\n\tvar ordinal := -1")
    start=s.index("\t\tif not is_instance_valid(node)",s.index("func _retain_slot("))
    end=s.index('\t\tif not _live_geometry(node,a) or not a.args.has("z")',start)
    s=s[:start]+'''		if not is_instance_valid(node) or not node.is_inside_tree() or node.get_index() <= ordinal:
			return false
		ordinal = node.get_index()
'''+s[end:].replace('if not _live_geometry(node,a) or not a.args.has("z")','if not a.args.has("z")',1)
    s=replace(s,'''		if a.slot != slot:
			if a.texture != b.texture or PoseMode.resolve(context,a.asset,Vector2i(a.texture.get_size())).is_empty():''',
              '''		if not a.texture is Texture2D or node.texture != a.texture:
			return false
		var view := PoseMode.resolve(context,a.asset,Vector2i(a.texture.get_size()))
		if not _settled_surface(node,a,view):
			return false
		retained.append({"node":node,"entry":a,"view":view,"ordinal":ordinal})
		if a.slot != slot:
			if a.texture != b.texture:''')
    s=replace(s,"\t_direct_slot = proposal",'\tproposal["retained"] = retained\n\t_direct_slot = proposal')
    s=replace(s,"\tvar slot: String = _direct_slot.key",'''	# A changed donor while the old pose is held falls back to the already
	# admitted native pages at this exact time, without resubmitting.
	for item: Dictionary in _direct_slot.retained:
		if not is_instance_valid(item.node) or not item.node.is_inside_tree() or item.node.get_index() != item.ordinal \\
				or not _settled_surface(item.node,item.entry,item.view):
			return
	var slot: String = _direct_slot.key''')
    assert p.parser.parse(s).data=="start"
    assert all(x not in s for x in ["KAZ","s01_02b","s03_14e","18544","18708","18872","StreamDiag"])
    return s.encode("utf8")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ops=ap.add_mutually_exclusive_group()
    ops.add_argument("--write",action="store_true")
    ops.add_argument("--verify",action="store_true")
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
