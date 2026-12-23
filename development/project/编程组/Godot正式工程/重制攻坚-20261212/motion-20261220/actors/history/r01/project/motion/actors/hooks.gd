extends RefCounted
## Story stages continue owning their original texture, clip, visibility and layout.
## A binding holds only the presentation request and weak links to the actual node.
const Motion := preload("res://motion/bridge.gd")
const META := &"_formal_portrait_request"
const GROUP := &"_formal_portrait_candidates"
const CHILD := ^"MotionPortrait"
const ROLES := {
	"OT":["portrait_set","portrait_pose"],"OTA":["portrait_image","foreground_image"],
	"OTR":["character_image"],"OTV":["character_pose","character_staged_pose"],
	"NP":["bustshot"],"Prelude":["character_image"]
}


static func _applicable(asset: Dictionary) -> bool:
	var q: Variant = asset.get("image_selection_request",asset.get("request",asset))
	if asset.has("source_bookmark_picture"):
		var record: Variant = asset.source_bookmark_picture
		q = record.get("request") if record is Dictionary else null
	if not q is Dictionary:
		return false
	if q.has("role"):
		return q.role in ROLES.get(q.get("source"),[])
	# Complete original descriptors and restored markers are checked by Identity.
	return asset.has("files") or asset.has("scoped_pc_portrait") or asset.has("np_original_expression_request")


static func offer(owner: Node, node: CanvasItem, asset: Dictionary, key: String,
		kind: String, clip: Shader = null, page: CanvasItem = null) -> void:
	if not is_instance_valid(node):
		return
	if asset.is_empty() or not _applicable(asset) or not node.get("texture") is Texture2D or not is_instance_valid(owner):
		drop(node,false)
		return
	var request := asset
	if asset.has("source_bookmark_picture"):
		request = {"source_bookmark_picture":asset.source_bookmark_picture}
	elif asset.has("texture"):
		request = asset.duplicate()
		request.erase("texture")
	var link := {"owner":weakref(owner),"key":key,"kind":kind,"asset":request.duplicate(true),
		"texture":weakref(node.get("texture")),"clip":weakref(clip) if clip else null,
		"page":weakref(page) if page else null}
	node.set_meta(META,link)
	if not node.is_in_group(GROUP):
		node.add_to_group(GROUP)
	var service: Variant = Motion.service(owner,"actors")
	if service != null:
		service.display(node,link)
	else:
		release(node,false)


static func release(node: Node, keep: bool) -> void:
	var child := node.get_node_or_null(CHILD)
	if child and child.has_meta(&"_story_service"):
		var service: Variant = child.get_meta(&"_story_service").get_ref()
		if service != null:
			service.retire(node,keep)


static func drop(node: Node, keep := true) -> void:
	if not is_instance_valid(node) or not node.has_meta(META):
		return
	release(node,keep)
	node.remove_meta(META)
	if node.is_in_group(GROUP):
		node.remove_from_group(GROUP)


static func still(node: Node) -> Node:
	# A transition capture belongs to the native renderer and has no clock.
	var child := node.get_node_or_null(CHILD)
	if child:
		node.remove_child(child)
	var copy := node.duplicate()
	if child:
		node.add_child(child,false,Node.INTERNAL_MODE_BACK)
	if child and child.has_meta(&"_story_tint"):
		(copy as CanvasItem).self_modulate = child.get_meta(&"_story_tint")
	if copy.has_meta(META):
		copy.remove_meta(META)
	if copy.is_in_group(GROUP):
		copy.remove_from_group(GROUP)
	return copy
