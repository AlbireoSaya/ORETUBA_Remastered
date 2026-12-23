extends "res://formal/otr_stage_renderer.gd"
## The original renderer owns the native phase, both physical pages, rule texture,
## snow and save state. Only its temporary portrait draw nodes share a pose.
const PortraitMotion = preload("res://motion/bridge.gd")
const PoseModes = preload("res://motion/actors/poses.gd")

var _pose_pairs := {}
var _poses_changed := false
var _awaiting_scope := false


func _show(a: Dictionary, b: Dictionary, mask: Image, r: Dictionary) -> void:
	super._show(a, b, mask, r)
	_pose_pairs.clear()
	_poses_changed = false
	_awaiting_scope = not active.is_empty()
	_sync_poses()


func _hide() -> void:
	_pose_pairs.clear()
	_poses_changed = false
	_awaiting_scope = false
	super._hide()


func _portrait_nodes(viewport: SubViewport, frame: Dictionary) -> Dictionary:
	# Use the native kind and slot. The z order only locates the corresponding
	# display node in Preview, whose first two children are the fill and backdrop.
	var layers: Dictionary = frame.get("layers", {})
	var ordered := layers.values()
	if viewport.get_child_count() < ordered.size()+2:
		return {}
	ordered.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return int(a.get("z",0)) < int(b.get("z",0)))
	var result := {}
	for i in ordered.size():
		var item: Dictionary = ordered[i]
		if int(item.get("native_kind",-1)) != 0 or int(item.get("native_slot",-1)) < 0:
			continue
		var key := "0:%d" % int(item.native_slot)
		var draw := viewport.get_child(i+2) as TextureRect
		if not is_same(item,layers.get(key)) or not draw or not draw.texture or draw.material:
			return {}
		var expected: Rect2i = preview._entry_rect(item.asset,item)
		if draw.position != Vector2(expected.position) or draw.size != Vector2(expected.size):
			return {}
		result[key] = {"node":draw, "texture":draw.texture, "asset":item.asset,
			"position":draw.position, "size":draw.size, "pivot":draw.pivot_offset,
			"scale":draw.scale, "rotation":draw.rotation}
	return result


func _identify() -> void:
	if preview._display_targets.size() != 2:
		return
	var context := PortraitMotion.stock_context(stage)
	if context.is_empty():
		return
	_awaiting_scope = false
	if context.get("source") != "OTR" or context.get("scene") != active.scope.get("scene"):
		return
	var former := _portrait_nodes(preview._display_targets[0],active.old_frame)
	var incoming := _portrait_nodes(preview._display_targets[1],active.new_frame)
	for key: String in former:
		if not incoming.has(key):
			continue
		var a: Dictionary = former[key]
		var b: Dictionary = incoming[key]
		if a.texture == b.texture and a.asset == b.asset:
			continue
		if PoseModes.pair(context,a.asset,Vector2i(a.texture.get_size()),
				b.asset,Vector2i(b.texture.get_size())) == "pose":
			_pose_pairs[key] = [a,b]


func _sync_poses() -> void:
	if active.is_empty():
		return
	var first := _awaiting_scope
	if first:
		_identify()
	if _pose_pairs.is_empty() or preview._display_targets.size() != 2:
		return
	var after := int(active.last_ms)-int(active.start_ms) >= 150
	if not first and after == _poses_changed:
		return
	_poses_changed = after
	for pair: Array in _pose_pairs.values():
		var visible: Dictionary = pair[1 if after else 0]
		for state: Dictionary in pair:
			var node: TextureRect = state.node
			node.texture = visible.texture
			node.size = visible.size
			node.pivot_offset = visible.pivot
			node.rotation = visible.rotation
			node.scale = visible.scale
			node.position = visible.position
	for viewport: SubViewport in preview._display_targets:
		if viewport.render_target_update_mode != SubViewport.UPDATE_ALWAYS:
			viewport.render_target_update_mode = SubViewport.UPDATE_ONCE


func sample(now_ms: int, ctx: Dictionary, catalog) -> Dictionary:
	var reply := super.sample(now_ms, ctx, catalog)
	if reply.ok and not active.is_empty():
		_sync_poses()
	return reply


func _finish(ctx: Dictionary, catalog, cause: String) -> Dictionary:
	if _pose_pairs.is_empty() or not _scope(ctx):
		return super._finish(ctx,catalog,cause)
	var ages := {}
	for key: String in _pose_pairs:
		ages[key] = maxi(0,int(active.last_ms)-int(active.start_ms))
	var existed: bool = stage.has_meta(&"_portrait_publish_ms")
	var saved: Variant = stage.get_meta(&"_portrait_publish_ms",{})
	stage.set_meta(&"_portrait_publish_ms",ages)
	var result := super._finish(ctx,catalog,cause)
	if existed:
		stage.set_meta(&"_portrait_publish_ms",saved)
	else:
		stage.remove_meta(&"_portrait_publish_ms")
	return result
