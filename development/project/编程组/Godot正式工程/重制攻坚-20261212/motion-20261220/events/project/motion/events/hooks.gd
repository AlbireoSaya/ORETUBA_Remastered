extends RefCounted
## Story display notices carry the original request, never decoded image data.
const Motion := preload("res://motion/bridge.gd")
const Contract := preload("res://motion/events/contract.gd")
const GROUP := &"_formal_event_candidates"
const TAG := &"_formal_event_request"
const VERIFIED := &"_wingless_verified_raster_id"
const LAYER := ^"MotionEvent"
const FIELDS := ["source","scene","site","use_id","asset_key","role"]
const ROLES := {
	"OT":["named_cg_or_overlay","sprite_effect_layer"], "OTA":["background_image"],
	"OTR":["background_image"], "NP":["scene_main"],
	"OTV":["stage-background","staged-picture","stage-sprite"]
}

static func discard(node: Node) -> void:
	var child := node.get_node_or_null(LAYER) as Node2D
	if child != null:
		child.hide()
		node.remove_child(child)
		child.queue_free()

static func forget(node: Node) -> void:
	if node.has_meta(TAG):
		node.remove_meta(TAG)
	if node.is_in_group(GROUP):
		node.remove_from_group(GROUP)

static func display(owner: Node, node: CanvasItem, asset: Dictionary = {}, args: Dictionary = {}) -> void:
	if not is_instance_valid(node):
		return
	discard(node)
	forget(node)
	if asset.is_empty() or args.get("clip_to_canvas") == true or args.get("source_native_background_clip") == true:
		return
	var source: Variant = asset.get("image_selection_request")
	if asset.get("source") == "NP" and asset.get("role") == "scene_main":
		source = asset
	if not source is Dictionary or not source.has_all(FIELDS):
		return
	var use: Variant = source.use_id
	if not (use is int or use is float) or not is_finite(float(use)) or int(use)!=use or not Contract.USES.has(int(use)):
		return
	if source.get("role") not in ROLES.get(source.get("source"),[]):
		return
	if asset.has("asset_key") and asset.get("asset_key") != source.asset_key:
		return
	var tex: Texture2D = node.get("texture")
	if tex == null or not tex.has_meta(VERIFIED):
		return
	var req := {}
	for key: String in FIELDS:
		req[key] = source[key]
	node.set_meta(TAG,{"image":tex.get_instance_id(),"request":req.duplicate(true),"front":args.get("event_front")})
	node.add_to_group(GROUP)
	var service: Variant = Motion.service(owner,"events")
	if service != null:
		service.observe(node)

static func still(node: Node) -> Node:
	# OTV effect 57 captures a retired source page. No child animation, no
	# registration or permission callback may become part of the capture.
	var layer := node.get_node_or_null(LAYER)
	if layer != null:
		node.remove_child(layer)
	var copy := node.duplicate()
	if layer != null:
		node.add_child(layer,false,Node.INTERNAL_MODE_BACK)
	forget(copy)
	return copy
