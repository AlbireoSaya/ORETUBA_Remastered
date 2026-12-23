"""Generate the single formal handoff source from the checked settings02 adapter."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import candidates as c
import report as r
from candidates import replace

BASE_SHA = "b86486be97dee5822df35329ce18bdad9a45fab296f46fd3d3f6f0740db67a6e"
GUARD = '''
const MotionBridge := preload("res://motion/bridge.gd")
const PoseMode := preload("res://motion/actors/poses.gd")
const PUBLISH_AGE := &"_portrait_publish_ms"
const POSE_HOLD_MS := 150
var _pose_owner: int = -1
var _pose_age: int = 0
var _pose_deadline: int = POSE_HOLD_MS
var _pose_slots: Array[String] = []
var _pose_layers: Array[Dictionary] = []
var _pose_new := false


# Only inspect descriptors already owned by these source pages. A load may
# resume a timed page before any new line has been accepted by the player.
func _pose_context(location: Dictionary, spec: Dictionary, restoring: bool) -> Dictionary:
	if not _verify_scope(spec,location):
		return {}
	if restoring:
		var context := _scope(location)
		context["step"] = "ot-approx:%s:%d" % [location.scene,int(spec.site.offset)]
		return context
	var current := MotionBridge.stock_context(stage)
	for field: String in ["source","scene","step"]:
		if current.get(field) == null or current.get(field) != location.get(field):
			return {}
	for field: String in ["epoch","visit_id"]:
		if current.has(field) and location.has(field) and current[field] != location[field]:
			return {}
	return current


func _bound_pose(asset: Dictionary, scene: String) -> Dictionary:
	var request: Variant = asset.get("image_selection_request")
	if asset.get(Pictures.MARKER) != true or not request is Dictionary:
		return {}
	if request.get("scene") != scene or request.get("source") != "OT" \\
			or request.get("asset_key") != asset.get("asset_key") \\
			or request.get("role") not in ["portrait_pose","portrait_set"] \\
			or not _integer(request.get("site")) or not _integer(request.get("use_id")):
		return {}
	return request


func _pose_plan(recipe: Dictionary, prior: Dictionary, following: Dictionary,
		location: Dictionary, spec: Dictionary, catalog, restoring: bool) -> Dictionary:
	if recipe.get("kind") not in ["cross","rule"]:
		return {}
	var left: Dictionary = prior.get("layers",{})
	var right: Dictionary = following.get("layers",{})
	var bg: Dictionary = prior.get("background",{})
	if left.is_empty() or right.is_empty() or bg.is_empty() or following.get("background",{}).is_empty():
		return {}
	var order: Array = _ordered_layers(left)
	var pure: bool = recipe.kind == "cross" and _same(bg,following.background) and order == _ordered_layers(right)
	if bg.get("args",{}).has("source_noise") or (effects != null and not effects._state(bg).is_empty()):
		pure = false
	var context: Dictionary = {}
	var slots: Array[String] = []
	for slot: Variant in order:
		if not right.has(slot):
			pure = false
			continue
		var a: Dictionary = left[slot]
		var b: Dictionary = right[slot]
		var x: Dictionary = a.get("asset",{})
		var y: Dictionary = b.get("asset",{})
		if a.has("motion") or b.has("motion") or a.get("opacity",1.0) != 1.0 or b.get("opacity",1.0) != 1.0:
			pure = false
		if _same(x,y):
			if _target_rect(a,Vector2.ONE,false) != _target_rect(b,Vector2.ONE,false) \\
					or a.get("clip_to_canvas",false) != b.get("clip_to_canvas",false):
				pure = false
			continue
		var old_call := _bound_pose(x,location.scene)
		var new_call := _bound_pose(y,location.scene)
		if old_call.is_empty() or new_call.is_empty() or old_call.asset_key == new_call.asset_key:
			pure = false
			continue
		if restoring and int(spec.helper) == 115772 and new_call.site != spec.site.offset:
			return {}
		if context.is_empty():
			context = _pose_context(location,spec,restoring)
			if context.is_empty():
				return {}
		var before := _asset_texture(x,catalog)
		var after := _asset_texture(y,catalog)
		if before == null or after == null:
			return {}
		if PoseMode.pair(context,x,Vector2i(before.get_size()),y,Vector2i(after.get_size())) != "pose":
			pure = false
			continue
		slots.append(str(slot))
	if slots.is_empty():
		return {}
	return {"slots":slots,"pure":pure}


# Keep the native layer order on each page. A body and its rectangle move
# together. Existing page-specific background shaders keep their own clock.
func _pose_page(page: Dictionary, node: TextureRect, item: Dictionary) -> void:
	node.texture = item.texture
	node.position = Vector2(item.rect.position)
	node.size = Vector2(item.rect.size)
	node.modulate.a = item.opacity
	var viewport: SubViewport = page.viewport
	if viewport.render_target_update_mode != SubViewport.UPDATE_ALWAYS:
		viewport.render_target_update_mode = SubViewport.UPDATE_ONCE


func _swap_pose(use_new: bool) -> void:
	for pair: Dictionary in _pose_layers:
		var item: Dictionary = pair.after if use_new else pair.before
		_pose_page(pair.old_page,pair.before.node,item)
		_pose_page(pair.new_page,pair.after.node,item)
	_pose_new = use_new


func _install_pose(plan: Dictionary, former: Dictionary, incoming: Dictionary, recipe: Dictionary) -> void:
	if plan.is_empty():
		return
	_pose_owner = int(active.owner)
	_pose_deadline = mini(POSE_HOLD_MS,int(recipe.duration_ms))
	_pose_slots.assign(plan.slots)
	if plan.pure:
		return
	for slot: String in _pose_slots:
		var before: Dictionary = former.nodes[slot]
		var after: Dictionary = incoming.nodes[slot]
		_pose_layers.append({"before":before,"after":after,"old_page":former,"new_page":incoming})
	_swap_pose(false)


func _publish(chapter, catalog, owner: int) -> bool:
	if owner != _pose_owner:
		return chapter._install(active.new_frame,catalog)
	var times: Dictionary = {}
	for slot: String in _pose_slots:
		times[slot] = _pose_age
	var nested: bool = stage.has_meta(PUBLISH_AGE)
	var prior: Variant = stage.get_meta(PUBLISH_AGE) if nested else null
	stage.set_meta(PUBLISH_AGE,times)
	var ok: bool = chapter._install(active.new_frame,catalog)
	if nested:
		stage.set_meta(PUBLISH_AGE,prior)
	else:
		stage.remove_meta(PUBLISH_AGE)
	return ok

'''


def make():
    raw = (r.I / "base/project" / c.ADAPTER).read_bytes()
    assert c.p.sha(raw) == BASE_SHA
    s = raw.decode("utf8")
    s = replace(s, 'func _init(host, background_effects = null)', GUARD + 'func _init(host, background_effects = null)')
    s = replace(s, 'func _prepare_page(frame:Dictionary,catalog)->Dictionary:',
                'func _prepare_page(frame:Dictionary,catalog,paired:bool=false)->Dictionary:')
    s = replace(s, 'var needs_canvas:bool=effects!=null and (args.has("source_noise") or not effects._state(bg).is_empty())',
                'var needs_canvas:bool=paired or (effects!=null and (args.has("source_noise") or not effects._state(bg).is_empty()))')
    s = replace(s, 'entries.append({"asset":layers[slot].asset,"args":layers[slot]})',
                'entries.append({"asset":layers[slot].asset,"args":layers[slot],"slot":str(slot)})')
    s = replace(s, 'return {"frame":frame,"entries":entries,"raster":raster}',
                'return {"frame":frame,"entries":entries,"raster":raster,"paired":paired}')
    s = replace(s, '\tvar viewport:=SubViewport.new()', '''	var viewport:=SubViewport.new()
	if page.get("paired",false):
		page["nodes"]={}
		page["viewport"]=viewport''')
    s = replace(s, '\t\tvar node:TextureRect=stage._texture_node(viewport)', '''		var node:TextureRect=stage._texture_node(viewport)
		if page.get("paired",false) and entry.has("slot"):
			entry["node"]=node
			page.nodes[entry.slot]=entry''')
    s = replace(s, '\t\t\tif not chapter._install(active.new_frame,catalog):',
                '\t\t\tif not _publish(chapter,catalog,int(event.owner)):')
    s = replace(s, 'func _clear_render()->void:', '''func _clear_render()->void:
	_pose_owner = -1
	_pose_age = 0
	_pose_slots.clear()
	_pose_layers.clear()
	_pose_new = false''')
    s = replace(s, '\tmaterial.set_shader_parameter("phase",phase)', '''	var displayed := phase
	if not active.is_empty() and _pose_owner == int(active.owner):
		_pose_age = int(sample.elapsed_ms)
		var use_new := _pose_age >= _pose_deadline
		if _pose_layers.is_empty():
			displayed = 1.0 if use_new else 0.0
		elif use_new != _pose_new:
			_swap_pose(use_new)
	material.set_shader_parameter("phase",displayed)''')
    s = replace(s, 'func _show_pages(old_page:Dictionary,new_page:Dictionary,mask:Image,recipe:Dictionary,catalog)->void:',
                'func _show_pages(old_page:Dictionary,new_page:Dictionary,mask:Image,recipe:Dictionary,catalog,plan:Dictionary={})->void:')
    s = replace(s, '\tnew_texture=_make_effect_page(new_page,catalog)', '''	new_texture=_make_effect_page(new_page,catalog)
	_install_pose(plan,old_page,new_page,recipe)''')
    for prior, following, spec, restore in (('old','incoming','spec','false'),('restored.old_frame','restored.new_frame','restored.spec','true')):
        s = replace(s, f'\tvar old_page:=_prepare_page({prior},catalog)\n\tvar new_page:=_prepare_page({following},catalog)',
                    f'''	var plan := _pose_plan(recipe,{prior},{following},location,{spec},catalog,{restore})
	var old_page:=_prepare_page({prior},catalog,not plan.is_empty())
	var new_page:=_prepare_page({following},catalog,not plan.is_empty())
	if not plan.is_empty() and (old_page.is_empty() or new_page.is_empty()):
		plan = {{}}
		old_page = _prepare_page({prior},catalog)
		new_page = _prepare_page({following},catalog)''')
    assert s.count("_show_pages(old_page,new_page,m.image,recipe,catalog)") == 2
    s = s.replace("_show_pages(old_page,new_page,m.image,recipe,catalog)",
                  "_show_pages(old_page,new_page,m.image,recipe,catalog,plan)")
    assert c.p.parser.parse(s).data == "start"
    for forbidden in ("StreamDiag","sdiag_","41348","ASU04","KAZ","line-938","s01_02a"):
        assert forbidden not in s
    return s.encode("utf8")


def main():
    cli=argparse.ArgumentParser()
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--write",action="store_true")
    group.add_argument("--verify",action="store_true")
    opt=cli.parse_args()
    data=make()
    print(c.ADAPTER,len(data),c.p.sha(data))
    if opt.write or opt.verify:
        dest=r.HERE/"project"/c.ADAPTER
        assert dest.resolve().is_relative_to(r.HERE)
        if opt.write:
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb")as f:
                f.write(data)
        assert data==dest.read_bytes()


if __name__=="__main__":
    main()
