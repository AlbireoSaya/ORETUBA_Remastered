extends RefCounted
## Two native pages may dissolve while a replacement portrait is a single layer.
## Keep the authored textures, layout, masks, visibility and game clock untouched.
const Motion := preload("res://motion/bridge.gd")
const Poses := preload("res://motion/actors/poses.gd")
const HOLD := ^"_PortraitDelay"
const ECHO := ^"_PortraitLayer"
const SOURCE := &"_formal_portrait_request"


# A short-lived drawing command, never a second character or a captured screen.
# It either retains the original approved texture or shares the live mesh/material.
class Layer extends Node2D:
	var target: CanvasItem
	var saved_tint: Color
	var picture := {}
	var donor: CanvasItem
	var remaining := 0.0
	var born := 0
	var rig: Variant
	var base: Texture2D
	var raw_box := Rect2()
	var tip: Sprite2D
	var frozen := false
	var stock_paused := false
	var resume_service: WeakRef

	func attach(node: CanvasItem, title: String) -> void:
		name = title
		target = node
		saved_tint = node.self_modulate
		node.self_modulate.a = 0.0
		# Determine the donor first, independently of the two viewport indices.
		process_priority = 120 if frozen else 121
		born = Engine.get_process_frames()
		node.add_child(self,false,Node.INTERNAL_MODE_BACK)
		if rewatch():
			refresh()

	func rewatch() -> bool:
		var context := Motion.stock_context(target)
		if not context.is_empty() and Motion.watch_stock(target,self,context):
			return true
		clear()
		return false

	func stock_status(status: int) -> void:
		if status < 0:
			clear()
		else:
			stock_paused = status == 0

	func clear() -> void:
		if is_queued_for_deletion():
			return
		if is_instance_valid(target) and get_parent() == target:
			target.self_modulate = saved_tint
			target.remove_child(self)
		target = null
		donor = null
		picture = {}
		material = null
		base = null
		rig = null
		hide()
		queue_free()

	func _process(delta: float) -> void:
		if not is_instance_valid(target) or target.is_queued_for_deletion():
			clear()
			return
		var tick := Motion.stock_state(self)
		if tick < 0:
			clear()
			return
		if tick == 0 or stock_paused:
			return
		if frozen:
			if Engine.get_process_frames() != born:
				remaining -= delta
			if remaining <= 0.0000001:
				var screen := target
				var restore: Variant = resume_service.get_ref() if resume_service else null
				clear()
				# Only natural expiry may reattach. Replacement, seek and reset
				# discard the old delay without publishing any stale callback.
				if restore != null and is_instance_valid(screen) and screen.is_inside_tree() \
						and screen.has_meta(SOURCE) and not screen.is_queued_for_deletion():
					var link: Dictionary = screen.get_meta(SOURCE)
					var host: Node = link.owner.get_ref()
					if host and Motion.service(host,"actors") == restore:
						restore.display(screen,link)
			return
		if not is_instance_valid(donor) or not donor.is_inside_tree() or donor.is_queued_for_deletion():
			clear()
			return
		refresh()

	func refresh() -> void:
		if absf(target.get_transform().determinant()) < 0.000001:
			return
		var into := target.get_transform().affine_inverse()
		if tip:
			tip.hide()
		rig = null
		if not frozen:
			var active: Variant = donor.get_node_or_null(^"MotionPortrait")
			var delay: Variant = donor.get_node_or_null(^"_PortraitDelay")
			if active != null and active.visible and active.is_ready_to_draw():
				transform = into * donor.get_transform() * active.transform
				material = active.material
				self_modulate = active.self_modulate
				rig = active._rig
				base = active._shown.base
				for crown: Sprite2D in active._crowns.values():
					if crown.visible:
						if not tip:
							tip = Sprite2D.new()
							tip.centered = false
							tip.show_behind_parent = true
							add_child(tip)
						tip.texture = crown.texture
						tip.material = crown.material
						tip.transform = crown.transform
						tip.show()
				queue_redraw()
				return
			if delay:
				picture = delay.picture
			else:
				picture = {"texture":donor.get("texture"), "rect":donor.get_rect() if donor is Sprite2D else Rect2(Vector2.ZERO,(donor as TextureRect).size),
					"material":donor.material,"pose":donor.get_transform(),"tint":donor.self_modulate}
		if picture.is_empty():
			return
		base = picture.texture
		material = picture.material
		raw_box = picture.rect
		transform = into * picture.pose
		self_modulate = picture.tint
		queue_redraw()

	func _draw() -> void:
		if not base:
			return
		if rig != null:
			RenderingServer.canvas_item_add_triangle_array(get_canvas_item(),rig.indices,
				rig.points,PackedColorArray([Color.WHITE]),rig.uv,PackedInt32Array(),PackedFloat32Array(),base.get_rid())
		else:
			draw_texture_rect(base,raw_box,false)


static func cancel(target: CanvasItem) -> void:
	if not is_instance_valid(target):
		return
	for path: NodePath in [HOLD,ECHO]:
		var layer := target.get_node_or_null(path) as Layer
		if layer:
			layer.clear()


static func previous(node: CanvasItem, asset: Dictionary = {}) -> Dictionary:
	if not is_instance_valid(node) or not node.get("texture") is Texture2D:
		return {}
	var hold := node.get_node_or_null(HOLD) as Layer
	if hold:
		var snapshot: Dictionary = hold.picture.duplicate()
		snapshot["remaining"] = hold.remaining
		snapshot["target"] = hold.target.get_meta(SOURCE,{}).get("asset",{})
		snapshot["target_size"] = Vector2i(node.get("texture").get_size())
		return snapshot
	if asset.is_empty() and node.has_meta(SOURCE):
		asset = node.get_meta(SOURCE).asset
	if asset.is_empty() or not (node is Sprite2D or node is TextureRect):
		return {}
	var live: Variant = node.get_node_or_null(^"MotionPortrait")
	return {"asset":asset, "texture":node.get("texture"),
		"rect":node.get_rect() if node is Sprite2D else Rect2(Vector2.ZERO,(node as TextureRect).size),
		"pose":node.get_transform(), "material":node.material,
		"tint":live.get_meta(&"_story_tint",Color.WHITE) if live else node.self_modulate}


static func mode(context: Dictionary, old: Dictionary, node: CanvasItem, asset: Dictionary) -> String:
	if old.is_empty() or context.is_empty() or not is_instance_valid(node) or not node.get("texture") is Texture2D:
		return ""
	return Poses.pair(context,old.asset,Vector2i(old.texture.get_size()),asset,Vector2i(node.get("texture").get_size()))


# No optional resources or service are opened by this path. An inhibited
# request or an unknown drawing stays with the native renderer.
static func retain(context: Dictionary, old: Dictionary, node: CanvasItem,
		asset: Dictionary, change: String, elapsed_ms := 0, paired := false) -> void:
	if node.has_node(^"MotionPortrait") or node.has_node(HOLD) or context.is_empty():
		return
	if change != "pose" and not (paired and change == "expression"):
		return
	var seconds := (0.150 if change == "pose" else 0.115) - elapsed_ms * 0.001
	if old.has("remaining") and Poses.pair(context,old.target,old.target_size,
			asset,Vector2i(node.get("texture").get_size())) in ["expression","same"]:
		seconds = minf(seconds,old.remaining)
	if seconds < 0.0000001:
		return
	var lag := Layer.new()
	lag.picture = old
	lag.remaining = seconds
	lag.frozen = true
	lag.attach(node,"_PortraitDelay")


static func mirror(former: CanvasItem, current: CanvasItem) -> void:
	if not is_instance_valid(former) or not is_instance_valid(current) or former == current \
			or former.has_node(^"MotionPortrait") or former.has_node(HOLD) or former.has_node(ECHO):
		return
	var echo := Layer.new()
	echo.donor = current
	echo.attach(former,"_PortraitLayer")


static func prelude(root: Node, actors: Dictionary, trailing: int) -> Dictionary:
	var cast := root.get_node_or_null("SourceCast")
	if cast != null:
		root = cast
		trailing = 0
	var result := {}
	var rows := actors.values()
	rows.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return int(a.rank) < int(b.rank))
	var offset := root.get_child_count()-rows.size()-trailing
	if offset < 0:
		return {}
	for i in rows.size():
		var node := root.get_child(offset+i) as TextureRect
		var row: Dictionary = rows[i]
		if not node or node.texture != row.get("texture"):
			return {}
		var key := str(row.get("slot",actors.find_key(row)))
		if result.has(key):
			return {}
		if row.has("source_bookmark_picture") and int(row.get("processing_word",0)) == 0:
			result[key] = {"node":node,"asset":{"source_bookmark_picture":row.source_bookmark_picture}}
	return result
