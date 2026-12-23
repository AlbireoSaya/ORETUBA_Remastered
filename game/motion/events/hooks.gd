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


# These six calls have no numeric use_id. Keep them disjoint from display()
# and take only the exact, already decoded original in the live stage.
static func prelude(stage: Variant, index: int) -> void:
	if index < 0 or index >= stage.pages.size() or index >= stage.page_nodes.size():
		return
	var bg: Dictionary = stage.pages[index].background
	if bg.get("unified_original_picture") != true or bg.get("operation") != "file":
		return
	var source: Dictionary = bg.get("source_bookmark_picture",{})
	var req: Dictionary = source.get("request",{})
	if not req.has_all(FIELDS) or req.source != "Prelude" or req.use_id != null or req.role not in ["named_picture","background_prepare"]:
		return
	if not req.site is Dictionary or req.site.get("coordinate") != "CODE" or bg.get("asset_key") != req.asset_key:
		return
	var pc: Variant = req.site.get("pc")
	if not (pc is int or pc is float) or not is_finite(float(pc)) or int(pc) != pc:
		return
	var site := "%s:%d" % [req.scene,int(pc)]
	if (req.role == "background_prepare") != (site == "p03_01d.sob:16908"):
		return
	if Contract.PRELUDE.get(site) != req.asset_key or stage.SourceSha != source.get("source_sha256"):
		return
	var page: Control = stage.page_nodes[index]
	if page.get_child_count() == 0 or bg.get("size") != Vector2(800,600) or bg.get("origin") != Vector2.ZERO:
		return
	var node := page.get_child(0) as TextureRect
	if node == null or node.texture == null or node.texture != bg.get("texture"):
		return
	var digest: String = source.get("parts",{}).get("main",{}).get("sha256","")
	if digest.is_empty() or digest != bg.get("sha256") or node.texture.get_meta(VERIFIED,"") != "sha256:"+digest:
		return
	node.set_meta(TAG,{"image":node.texture.get_instance_id(),"request":req.duplicate(true),"prelude":site,
		"stage":weakref(stage),"page":index,"source_sha256":source.source_sha256,
		"raw_sha256":source.get("raw_sha256"),"admission_index_sha256":source.get("admission_index_sha256"),
		"processing_word":bg.get("processing_word",0)})
	node.add_to_group(GROUP)
	var service: Variant = Motion.service(stage,"events")
	if service != null:
		service.observe(node)

static func prelude_ready(node: TextureRect, marker: Dictionary) -> bool:
	var stage: Variant = marker.stage.get_ref()
	var index: int = marker.page
	if not is_instance_valid(stage) or stage.is_queued_for_deletion() or stage.front != index:
		return false
	if stage.displays.size() != 2 or not stage.displays[index].is_visible_in_tree() or not stage.transition.is_empty() \
			or not stage.quake.is_empty() or not stage.background_tasks.is_empty():
		return false
	if marker.prelude in ["03_03b.sob:104","03_03b.sob:1028","p03_01d.sob:16908","p04_01c.sob:11092"]:
		# A prepared spare page is inert until the original stage promotes
		# it and finishes the transition. Suppress all actor composites.
		if not stage.pages[index].actors.is_empty() or stage.page_nodes[index].get_child_count() != 1:
			return false
		if stage.displays[index].material != null or stage.displays[index].modulate.a < 1.:
			return false
	if stage.page_nodes[index] != node.get_parent() or node.get_index() != 0 or node.flip_h or node.flip_v \
			or node.stretch_mode != TextureRect.STRETCH_SCALE or node.size != Vector2(800,600) \
			or node.position != Vector2.ZERO or node.rotation != 0.0 or node.scale != Vector2.ONE:
		return false
	var bg: Dictionary = stage.pages[index].background
	if bg.get("texture") != node.texture or bg.get("processing_word",0) != marker.processing_word \
			or stage.SourceSha != marker.source_sha256 or bg.get("asset_key") != marker.request.asset_key:
		return false
	if marker.processing_word == 0:
		return node.material == null
	var mat := node.material as ShaderMaterial
	return marker.processing_word == 1 and mat != null and mat.shader == stage.process_shader \
			and mat.get_shader_parameter("tone") == 1 and mat.get_shader_parameter("blur_radius") == 0.0
