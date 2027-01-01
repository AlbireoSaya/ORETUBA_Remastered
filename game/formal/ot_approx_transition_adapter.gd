extends RefCounted
const HD := preload("res://formal/hd_framing.gd")
var _backdrop:=preload("res://fast/backdrop.gd").new()
const FastMask := preload("res://fast/mask.gd")
const FastArt := preload("res://fast/art.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
const ChapterPictures := preload("res://formal/chapter_missing_pictures.gd")
const LegacyPortrait := preload("res://formal/legacy_ot_portrait.gd")
const MappedPortrait := preload("res://formal/pc_native_portrait_texture.gd")
const NamedCamera=preload("res://formal/ot_named_camera_preview.gd")
## Explicitly approximate realtime source transition adapter. Source recipe,
## indexed mask, scope/owner and clock remain pinned; raster interpolation,
## composite scaling and arbitrary count rounding are approximate.
## Ordinary stage pixels only; linked overlays remain independent and higher.
const Port=preload("res://ot_transition_port.gd")
const Clock=preload("res://ot_transition_clock.gd")
const CANVAS=Vector2i(800,600)
const Recipe=preload("res://ot_transition_approx_recipe.gd")
const ApproxClock=preload("res://ot_transition_approx_clock.gd")
const BasicShader=preload("res://ot_transition_basics.gdshader")
const ApproxShader=preload("res://ot_transition_approx.gdshader")
var material:ShaderMaterial
var old_texture:Texture2D
var new_texture:Texture2D
var mask_texture:ImageTexture
var effect_pages:Array[Dictionary]=[]
var effects
var cache:Dictionary={}
var cache_order:Array[String]=[]
var mask_cache:Dictionary={}
var mask_cache_order:Array[String]=[]
var stage
var port:=Port.new()
var overlay: TextureRect
var active:Dictionary={}
var last_frame:Image
var error:=""
var wait_context:Dictionary={}
var swaps:Array[Dictionary]=[]
var _first_strip_draw: Dictionary = {}


const MotionBridge := preload("res://motion/bridge.gd")
const PoseMode := preload("res://motion/actors/poses.gd")
const PUBLISH_AGE := &"_portrait_publish_ms"
const POSE_HOLD_MS := 150
var _pose_owner: int = -1
var _pose_age: int = 0
var _pose_deadline: int = POSE_HOLD_MS
var _pose_slots: Array[String] = []
var _entry_slots: Array[String] = []
var _pose_layers: Array[Dictionary] = []
var _pose_new := false
var _filter_pose_pages: Array[Control] = []


# Only inspect descriptors already owned by these source pages. A load may
# resume a timed page before any new line has been accepted by the player.
func _pose_context(location: Dictionary, spec: Dictionary, restoring: bool) -> Dictionary:
	if not _verify_scope(spec,location):
		return {}
	if restoring:
		var context := _scope(location)
		context["step"] = "ot-approx:%s:%d" % [location.scene,int(spec.site.offset)]
		return context
	var current := MotionBridge.cut_context(stage)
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
	if request.get("scene") != scene or request.get("source") != "OT" \
			or request.get("asset_key") != asset.get("asset_key") \
			or request.get("role") not in ["portrait_pose","portrait_set"] \
			or not _integer(request.get("site")) or not _integer(request.get("use_id")):
		return {}
	return request



# Keep the original background kernel and duration. A wave blends both
# backgrounds, while mosaic and horizontal blur switch at the midpoint.
# Verified pose changes always show one complete foreground at a time.
func _filter_bodies(frame: Dictionary, scene: String) -> bool:
	var layers: Dictionary = frame.get("layers",{})
	if layers.is_empty() or layers.size() > 6:
		return false
	for slot: Variant in layers:
		if str(slot) not in ["0","1","2","3","4","5"]:
			return false
		if _bound_pose(layers[slot].get("asset",{}),scene).is_empty():
			return false
	return true


func _split_foreground(page: Dictionary, front: bool) -> void:
	var group := Control.new()
	group.mouse_filter = Control.MOUSE_FILTER_IGNORE
	group.clip_contents = not HD.wide(stage.size)
	group.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	group.size = Vector2(CANVAS)
	group.visible = front
	overlay.add_child(group)
	_filter_pose_pages.append(group)
	# Entries are in original z order. Preserve original cropping, tint and
	# opacity. Neither group registers with the live portrait service.
	for entry: Dictionary in page.entries:
		if not entry.has("slot"):
			continue
		var node: TextureRect = stage._texture_node(group)
		node.set_meta(&"_source_pose_slot",entry.slot)
		node.texture = entry.texture
		_page_tone(node,entry)
		node.position = Vector2(entry.rect.position)
		node.size = Vector2(entry.rect.size)
		node.modulate.a = entry.opacity
		if not group.clip_contents: HD.page_actor(node)
	page.entries.resize(1)


func _cut_foreground(to_next: bool) -> void:
	_filter_pose_pages[0].visible = not to_next
	_filter_pose_pages[1].visible = to_next
	_pose_new = to_next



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


func _pose_plan(recipe: Dictionary, prior: Dictionary, following: Dictionary,
		location: Dictionary, spec: Dictionary, catalog, restoring: bool) -> Dictionary:
	var midpoint: bool = recipe.get("kind") == "filter" and recipe.get("filter_type") in [1,2,6] \
			and recipe.get("mode") == 0 and recipe.get("swap_at") == "end"
	if not midpoint and recipe.get("kind") not in ["cross","rule"]:
		return {}
	var left: Dictionary = prior.get("layers",{})
	var right: Dictionary = following.get("layers",{})
	var bg: Dictionary = prior.get("background",{})
	if left.is_empty() or right.is_empty() or bg.is_empty() or following.get("background",{}).is_empty():
		return {}
	if midpoint and (not _filter_bodies(prior,location.scene) or not _filter_bodies(following,location.scene)):
		return {}
	var order: Array = _ordered_layers(left)
	var pure: bool = recipe.kind == "cross" and _same(bg,following.background) and order == _ordered_layers(right)
	if bg.get("args",{}).has("source_noise") or (effects != null and not effects._state(bg).is_empty()):
		pure = false
	var context: Dictionary = {}
	var slots: Array[String] = []
	var entries: Array[String] = []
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
			if _target_rect(a,Vector2.ONE,false) != _target_rect(b,Vector2.ONE,false) \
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
		if _outside_page(a) or _outside_page(b):
			entries.append(str(slot))
			pure = false
			continue
		slots.append(str(slot))
	if slots.is_empty() and entries.is_empty():
		return {}
	var plan := {"slots":slots,"entries":entries,"pure":pure,"midpoint":midpoint and not slots.is_empty()}
	if pure and not restoring and slots.size() == 1 and entries.is_empty():
		plan["direct"] = context
	return plan


# Keep the native layer order on each page. A body and its rectangle move
# together. Existing page-specific background shaders keep their own clock.
func _page_tone(node: TextureRect, item: Dictionary) -> void:
	var word := MappedPortrait.view_word(item.asset) if item.texture is MappedPortrait else 0
	if word > 0:
		stage._update_sprite_clip(node,Vector2(CANVAS),false,word)
	elif node.material is ShaderMaterial and node.material.shader == stage._canvas_clip_shader:
		node.material = null


func _pose_page(page: Dictionary, node: TextureRect, item: Dictionary) -> void:
	node.texture = item.texture
	_page_tone(node,item)
	node.position = Vector2(item.rect.position)
	node.size = Vector2(item.rect.size)
	node.modulate.a = item.opacity
	var viewport: SubViewport = page.viewport
	if HD.wide(Vector2(viewport.size)): HD.page_actor(node)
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
	_entry_slots.assign(plan.entries)
	_pose_slots.assign(plan.slots)
	if _pose_slots.is_empty():
		return
	if plan.midpoint:
		# A wave has no authored page cut. Keep the ordinary pose delay.
		if int(recipe.filter_type) != 1:
			_pose_deadline = ceili(float(recipe.duration_ms) * 0.5)
		return
	if plan.pure:
		return
	for slot: String in _pose_slots:
		var before: Dictionary = former.nodes[slot]
		var after: Dictionary = incoming.nodes[slot]
		_pose_layers.append({"before":before,"after":after,"old_page":former,"new_page":incoming})
	_swap_pose(false)



const PortraitHooks := preload("res://motion/actors/hooks.gd")
var _direct_slot: Dictionary = {}


# These pages have already passed the normal scope, source, resolution and
# native-page checks. Reuse only the genuine visible nodes in their real order.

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
		if not _pair_is(view.get("native_size"),rect.size.x,rect.size.y) or not origin is Array \
				or origin.size() != 2 or not _integer(origin[0]) or not _integer(origin[1]) \
				or not _pair_is(item.args.get("canvas"),800,600) or _outside_page(item.args):
			return false
		anchors.append(rect.position - Vector2i(int(origin[0]),int(origin[1])))
	return anchors[0] == anchors[1]


func _live_geometry(node: TextureRect, item: Dictionary) -> bool:
	var expected: Rect2 = stage._scaled_rect(Rect2(item.rect),Vector2(CANVAS))
	return node.position.is_equal_approx(expected.position) and node.size.is_equal_approx(expected.size) \
			and not node.flip_h and not node.flip_v and not node.use_parent_material \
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



# H252 can update the parent texture before a portrait has completed its
# previous pose or expression. Check the drawing that is actually on screen,
# including every companion. Do not wake the optional service to inspect it.
func _settled_surface(node: TextureRect, item: Dictionary, view: Dictionary) -> bool:
	if view.is_empty() or not is_instance_valid(node) or node.is_queued_for_deletion() \
			or not node.is_visible_in_tree() or node.get_parent() != stage._layers \
			or stage._sprite_nodes.get(item.slot) != node or node.texture != item.texture \
			or not _live_geometry(node,item) or not is_equal_approx(node.modulate.a,1.0) \
			or not node.scale.is_equal_approx(Vector2.ONE) or not is_zero_approx(node.rotation) \
			or not stage._remaining_motion(item.slot).is_empty() \
			or node.has_node(PortraitHooks.Pages.HOLD) or node.has_node(PortraitHooks.Pages.ECHO):
		return false
	if node.material and (not node.material is ShaderMaterial or node.material.shader != stage._canvas_clip_shader):
		return false
	var link: Variant = node.get_meta(PortraitHooks.META,{})
	if not link is Dictionary or link.get("kind") != "stage" or link.get("key") != item.slot \
			or not link.get("texture") is WeakRef or link.texture.get_ref() != item.texture \
			or not link.get("owner") is WeakRef or link.owner.get_ref() != stage:
		return false
	var live: Variant = node.get_node_or_null(PortraitHooks.CHILD)
	if live == null:
		return is_equal_approx(node.self_modulate.a,1.0)
	var renderer_script: Script = live.get_script() as Script
	if renderer_script == null or renderer_script.resource_path != "res://motion/actors/slot.gd" \
			or live.is_queued_for_deletion() or not live.is_visible_in_tree() \
			or node.self_modulate.a != 0.0 or not is_equal_approx(live.modulate.a,1.0) \
			or not is_equal_approx(live.self_modulate.a,1.0) or not live.has_meta(&"_story_service") \
			or live.pending() or not live.is_ready_to_draw() \
			or live._hold_id != 0 or not live._frame_rect.has_area() \
			or live.label() != view.id or live.requested() != view.id:
		return false
	var service: Variant = live.get_meta(&"_story_service")
	if not service is WeakRef or not is_instance_valid(service.get_ref()):
		return false
	var shown: Variant = live._shown
	return is_instance_valid(shown) and not shown.is_queued_for_deletion() and shown.get_parent() == live \
			and shown.id == view.id and shown.source == item.texture and shown.same_view(view,item.texture)


func _retain_slot(plan: Dictionary, former: Dictionary, incoming: Dictionary, recipe: Dictionary) -> bool:
	if not plan.get("direct") is Dictionary or not plan.get("pure",false) or plan.slots.size() != 1:
		return false
	if recipe.get("kind") != "cross" or recipe.get("duration_ms",0) <= POSE_HOLD_MS \
			or recipe.get("prepare",{}).get("kind") != "externally_prepared_portrait":
		return false
	if stage._paused or not stage._layers.is_visible_in_tree() or not plan.entries.is_empty():
		return false
	var context := MotionBridge.stock_context(stage)
	if context.is_empty() or not _same(context,plan.direct):
		return false
	if not former.has("entries") or not incoming.has("entries"):
		return false
	if former.entries.size() != incoming.entries.size() or former.entries.size() != stage._sprite_nodes.size() + 1:
		return false
	if not stage._background.visible or stage._background.texture != former.entries[0].texture \
			or former.entries[0].texture != incoming.entries[0].texture:
		return false
	var slot: String = plan.slots[0]
	var proposal: Dictionary = {}
	for sibling: Node in stage._layers.get_children():
		if sibling is CanvasItem and sibling.visible and not stage._sprite_nodes.values().has(sibling):
			return false
	var retained: Array[Dictionary] = []
	var ordinal := -1
	for i: int in range(1,former.entries.size()):
		var a: Dictionary = former.entries[i]
		var b: Dictionary = incoming.entries[i]
		if a.get("slot") != b.get("slot") or a.asset.has("ot_portrait_effect_word") or b.asset.has("ot_portrait_effect_word"):
			return false
		var node: TextureRect = stage._sprite_nodes.get(a.slot)
		if not is_instance_valid(node) or not node.is_inside_tree() or node.get_index() <= ordinal:
			return false
		ordinal = node.get_index()
		if not a.args.has("z") or a.args.z != b.args.get("z") \
				or not a.args.get("clip_to_canvas",false) or not b.args.get("clip_to_canvas",false):
			return false
		if not a.texture is Texture2D or node.texture != a.texture:
			return false
		var view := PoseMode.resolve(context,a.asset,Vector2i(a.texture.get_size()))
		if not _settled_surface(node,a,view):
			return false
		retained.append({"node":node,"entry":a,"view":view,"ordinal":ordinal})
		if a.slot != slot:
			if a.texture != b.texture:
				return false
			continue
		if not b.texture is ImageTexture or not a.texture is ImageTexture or not b.args.get("clip_to_canvas",false):
			return false
		if not _same_stance(context,a,b):
			return false
		proposal = {"key":slot,"old":node,"current":a,"next":b,"temporary":null,
			"scope":active.scope,"context":context,"former":former,"incoming":incoming}
	if proposal.is_empty():
		return false
	proposal["retained"] = retained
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
	if not _still_permitted(_direct_slot) or not is_instance_valid(_direct_slot.old):
		return
	# A changed donor while the old pose is held falls back to the already
	# admitted native pages at this exact time, without resubmitting.
	for item: Dictionary in _direct_slot.retained:
		if not is_instance_valid(item.node) or not item.node.is_inside_tree() or item.node.get_index() != item.ordinal \
				or not _settled_surface(item.node,item.entry,item.view):
			return
	var slot: String = _direct_slot.key
	var old: TextureRect = _direct_slot.old
	if not is_instance_valid(old) or old.is_queued_for_deletion() or old.get_parent() != stage._layers \
			or stage._sprite_nodes.get(slot) != old or old.texture != _direct_slot.current.texture \
			or not old.visible or not _live_geometry(old,_direct_slot.current):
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
		if not commit and old.texture == held.current.texture and _still_permitted(held):
			PortraitHooks.offer(stage,old,held.current.asset,held.key,"stage",stage._canvas_clip_shader)


func _publish(chapter, catalog, owner: int, immediate_entries: Array) -> bool:
	var ongoing: bool = owner == _pose_owner
	if not ongoing and immediate_entries.is_empty():
		return chapter._install(active.new_frame,catalog)
	if ongoing:
		_release_direct(true)
	var times: Dictionary = {}
	if ongoing:
		for slot: String in _pose_slots:
			times[slot] = _pose_age
	# This field accounts only for the optional wait budget, not the clock.
	# Never reveal the outgoing offstage body on an immediate or early end.
	var native: Array = _entry_slots if ongoing else immediate_entries
	for slot: String in native:
		times[slot] = maxi(POSE_HOLD_MS,_pose_age) if ongoing else POSE_HOLD_MS
	var nested: bool = stage.has_meta(PUBLISH_AGE)
	var prior: Variant = stage.get_meta(PUBLISH_AGE) if nested else null
	stage.set_meta(PUBLISH_AGE,times)
	var ok: bool = chapter._install(active.new_frame,catalog)
	if nested:
		stage.set_meta(PUBLISH_AGE,prior)
	else:
		stage.remove_meta(PUBLISH_AGE)
	return ok

func _init(host, background_effects = null) -> void:
	stage=host
	effects=background_effects
	port.clock=ApproxClock.new()
	# Ensure original chapter nodes have already been allocated. Insert after
	# all ordinary pages, below EyeCatch, fade and any external linked UI.
	stage._chapter_visual()
	overlay=TextureRect.new()
	overlay.name="OTSourceTransitionOrdinaryComposite"
	overlay.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
	overlay.stretch_mode=TextureRect.STRETCH_SCALE
	overlay.mouse_filter=Control.MOUSE_FILTER_IGNORE
	overlay.texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST
	stage.add_child(overlay)
	stage.move_child(overlay,stage._eye_top.get_index() if stage._steam == null else stage._steam.get_index())
	overlay.hide()
	layout()

func layout()->void:
	if not is_instance_valid(overlay):
		return
	var box:Rect2=stage._scaled_rect(Rect2(Vector2.ZERO,Vector2(CANVAS)),Vector2(CANVAS))
	# A legacy CPU composite has no separate layers to reproject. Finish
	# that one wipe at its prepared aspect. Layered pages resize in place
	# without restarting clocks, changing source poses or reloading files.
	var full := HD.wide(stage.size) and not (old_texture is ImageTexture or new_texture is ImageTexture)
	if not effect_pages.is_empty():
		var raster: Vector2i = stage.transition_raster_size(CANVAS,full)
		for page: Dictionary in effect_pages:
			if HD.resize_page(page.viewport,raster):
				_paint_effect_page(page,null)
	overlay.position = Vector2.ZERO if full else box.position
	overlay.size = stage.size if full else box.size
	_layout_direct()
	for group: Control in _filter_pose_pages:
		group.clip_contents = not full
		for actor in group.get_children():
			HD.page_actor(actor)
		group.position = box.position - overlay.position
		group.scale = box.size / Vector2(CANVAS)

func is_active()->bool:
	return not active.is_empty()

func _fail(reason:String)->Dictionary:
	error=reason
	return {"ok":false,"status":reason}

func _ok(status:String,fields:Dictionary={})->Dictionary:
	error=""
	return {"ok":true,"status":status}.merged(fields)

func _integer(v:Variant)->bool:
	return v is int or (v is float and is_finite(v) and v==floor(v))

static func _same(a:Variant,b:Variant)->bool:
	# JSON save roundtrips serialize all integral words as float. Compare
	# exact numeric values and structure, not incidental Variant type.
	if (a is int or a is float) and (b is int or b is float):
		return is_finite(float(a)) and is_finite(float(b)) and float(a)==float(b)
	if a is Array and b is Array:
		if a.size()!=b.size():
			return false
		for i in range(a.size()):
			if not _same(a[i],b[i]):
				return false
		return true
	if a is Dictionary and b is Dictionary:
		if a.size()!=b.size():
			return false
		for k:Variant in a:
			if not b.has(k) or not _same(a[k],b[k]):
				return false
		return true
	return typeof(a)==typeof(b) and a==b

func _scope(location:Dictionary)->Dictionary:
	return {"source":location.get("source"),"scene":location.get("scene"),"visit_id":location.get("visit_id")}

func _verify_scope(spec:Dictionary,location:Dictionary)->bool:
	var site:Variant=spec.get("site")
	return spec.get("verified_source_cue")==true and _scope(location)==stage._ot_visual_scope and 		location.get("source")=="OT" and location.get("scene") is String and location.get("visit_id") is String and not String(location.visit_id).is_empty() and 		site is Dictionary and site.get("coordinate")=="SOB_CODE" and _integer(site.get("offset")) and site.offset>=0 and site.get("callee")==spec.get("helper")

func _pair_is(value:Variant,w:int,h:int)->bool:
	return value is Array and value.size()==2 and _integer(value[0]) and _integer(value[1]) and int(value[0])==w and int(value[1])==h

func _rect_is(value:Variant,x:int,y:int,w:int,h:int)->bool:
	return value is Array and value.size()==4 and _integer(value[0]) and _integer(value[1]) and _integer(value[2]) and _integer(value[3]) and int(value[0])==x and int(value[1])==y and int(value[2])==w and int(value[3])==h

func _verify_geometry(entry:Dictionary)->bool:
	var rect:Variant=entry.get("rect")
	var canvas:Variant=entry.get("canvas")
	if not rect is Array or rect.size()!=4 or not _pair_is(canvas,800,600):
		return false
	for v:Variant in rect:
		if not _integer(v):
			return false
	return rect[2]>0 and rect[3]>0

func _verified_file(path:String,catalog)->bool:
	if not path.begins_with("res://media/"):
		return false
	return _matching_file(path,catalog.physical_path(path))

func _matching_file(path:String,local:String)->bool:
	var digest:=path.get_file().get_basename()
	return digest.length()==64 and not local.is_empty() and FastArt.exists(local) and FastArt.source_sha(local)==digest

func _verified_page_files(asset:Dictionary,catalog)->bool:
	var files:Dictionary=asset.get("files",{})
	if files.is_empty():return false
	var missing:=0
	for path:Variant in files.values():
		if not path is String or not path.begins_with("res://media/"):return false
		var local:String=catalog.physical_path(path)
		if local.is_empty():
			missing+=1
		elif not _matching_file(path,local):
			return false
	if missing==0:return true
	# The catalogue only selects a chapter substitute for an absent original.
	# Never let a valid alternate mask a damaged or partial set of local files.
	if missing!=files.size():return false
	if ChapterPictures.texture(catalog,asset)!=null:return true
	var main:Variant=files.get("main")
	return main is String and not LegacyPortrait.part(catalog,asset,main.get_file().get_basename()).is_empty()

func _restored_background_texture(asset:Dictionary,catalog)->Texture2D:
	# A saved OT backdrop may use a different physical file, but only
	# the original saved source/channel and approved geometry can admit it.
	if asset.get("platform_saved_source")!="OT" or asset.get("platform_saved_channel")!="ot_saved_stage_background":
		return null
	return catalog._pictures.platform_snapshot_texture(asset,"OT","ot_saved_stage_background")

func _asset_texture(asset:Dictionary,catalog,canvas_view:=false)->Texture2D:
	if asset.has("solid_color"):
		if not _integer(asset.solid_color) or asset.solid_color<0 or asset.solid_color>16777215:return null
		return stage._background_texture(asset,catalog)
	var restored:=_restored_background_texture(asset,catalog)
	if restored!=null:return restored
	var files:Dictionary=asset.get("files",{})
	if files.is_empty() or asset.get("operation","file") not in ["file","source_over","replace_rgba"]:return null
	var t:Texture2D
	if not asset.has("ot_portrait_effect_word"):
		t=catalog.pc_miy_source_pixels(asset)
		if t==null:
			t=catalog.pc_five_source_pixels(asset)
		if t!=null:
			# The source pixels prove the original receipt. Display the same admitted view as the stage.
			var display:Texture2D=catalog.texture(asset)
			return t if display==null else display
	if t==null:
		if asset.get(Pictures.MARKER)!=true and not _verified_page_files(asset,catalog):return null
		if canvas_view and MappedPortrait.view_word(asset)>0:
			return catalog.texture(asset,{"pc_five_canvas_filter":true})
		t=catalog.texture(asset, {"pc_original_pixels":true}) if asset.has("ot_portrait_effect_word") else catalog.texture(asset)
	return t

func _asset_image(asset:Dictionary,catalog)->Image:
	return _source_pixels(_asset_texture(asset,catalog))

func _source_pixels(texture:Texture2D)->Image:
	if texture is MappedPortrait:
		texture=texture._original()
	if texture==null:return null
	var img:=FastArt.pixels(texture)
	if img==null or img.is_empty():return null
	img=img.duplicate()
	if img.is_compressed() and img.decompress()!=OK:return null
	img.convert(Image.FORMAT_RGBA8)
	return img

func _target_rect(entry:Dictionary,image_size:Vector2,is_bg:bool)->Rect2i:
	var canvas:Array=entry.get("canvas",[800,600])
	if canvas.size()!=2 or not (_integer(canvas[0]) and _integer(canvas[1])) or minf(float(canvas[0]),float(canvas[1]))<=0.0:return Rect2i()
	var r:Variant=entry.get("rect")
	if r is Array and r.size()==4:
		for n:Variant in r:
			if not (n is int or n is float) or not is_finite(float(n)):return Rect2i()
		return Rect2i(roundi(float(r[0])*800.0/float(canvas[0])),roundi(float(r[1])*600.0/float(canvas[1])),roundi(float(r[2])*800.0/float(canvas[0])),roundi(float(r[3])*600.0/float(canvas[1])))
	if not is_bg:return Rect2i()
	var scale:=minf(800.0/image_size.x,600.0/image_size.y)
	var sz:=Vector2i(roundi(image_size.x*scale),roundi(image_size.y*scale))
	return Rect2i((CANVAS-sz)/2,sz)

func _paint(dst:Image,img:Image,rect:Rect2i,opacity:float=1.0)->bool:
	var scale:=Vector2(dst.get_size())/Vector2(CANVAS)
	var first:=(Vector2(rect.position)*scale).round()
	var last:=(Vector2(rect.end)*scale).round()
	rect=Rect2i(Vector2i(first),Vector2i(last-first))
	if rect.size.x<=0 or rect.size.y<=0 or rect.size.x>8192 or rect.size.y>8192 or not is_finite(opacity) or opacity<0 or opacity>1:return false
	var clip:=rect.intersection(Rect2i(Vector2i.ZERO,dst.get_size()))
	if clip.size.x<=0 or clip.size.y<=0 or opacity==0:return true
	if img.get_size()!=rect.size:
		if ClassDB.class_exists(&"WinglessRaster"):
			# This path has an identity-keyed painted backdrop. Rehashing
			# an entire RGBA plane per layer costs more than scaling it.
			img=preload("res://fast/scale.gd").resize(img,rect.size)
		else:
			img=FastArt.resize_for_page(img,rect.size)
	if FastMask.composite(dst,img,rect,clip,opacity):
		return true
	if opacity<1.0:
		var bytes:=img.get_data()
		for n:int in range(3,bytes.size(),4):bytes[n]=roundi(bytes[n]*opacity)
		img=Image.create_from_data(img.get_width(),img.get_height(),false,Image.FORMAT_RGBA8,bytes)
	dst.blend_rect(img,Rect2i(clip.position-rect.position,clip.size),clip.position)
	return true

func _compose(frame:Dictionary,catalog,raster:Vector2i=CANVAS)->Image:
	# Prepared full-page texture rasterized ONCE, not per tick. Native canvas
	# coordinates stay 800x600 while the raster follows the display.
	# Pages with live background effects use the same sampler as the Stage
	# through _prepare_page. Static pages retain this cached raster path.
	var key:=JSON.stringify([raster.x,raster.y,frame])
	if cache.has(key):
		# Media is content-addressed. Check actual object identity before reusing
		# a composited page, including after a save/restore. No per-frame reads.
		var assets:Array=[frame.get("background",{}).get("asset",{})]
		for layer:Dictionary in frame.get("layers",{}).values():assets.append(layer.get("asset",{}))
		for asset:Dictionary in assets:
			# A bound original request resolves through the common picture
			# store on the cold path. Verify that same object on cache hits.
			if asset.get(Pictures.MARKER)==true:
				if catalog.texture(asset)==null:return null
				continue
			if _restored_background_texture(asset,catalog)!=null:
				continue
			if catalog.pc_five_source_pixels(asset)!=null or catalog.pc_miy_source_pixels(asset)!=null:
				continue
			if not asset.get("files",{}).is_empty() and not _verified_page_files(asset,catalog):return null
		cache_order.erase(key);cache_order.append(key)
		return cache[key]
	var out:Image
	var bg:Dictionary=frame.get("background",{})
	if bg.is_empty():
		out=Image.create_empty(raster.x,raster.y,false,Image.FORMAT_RGBA8)
		out.fill(Color.BLACK)
	else:
		var base:=_asset_texture(bg.get("asset",{}),catalog)
		if base==null:return null
		var placement:=_target_rect(bg.get("args",{}),base.get_size(),true)
		out=_backdrop.restore(base,raster,placement)
		if out==null:
			var im:=_source_pixels(base)
			if im==null:return null
			var size:=im.get_size()
			placement=_target_rect(bg.get("args",{}),Vector2(size),true)
			out=Image.create_empty(raster.x,raster.y,false,Image.FORMAT_RGBA8)
			out.fill(Color.BLACK)
			if not _paint(out,im,placement):return null
			_backdrop.remember(base,out,size,placement)
		var named:Dictionary=bg.get("args",{}).get("ot_approx_bg_effects",{}).get("named_camera",{})
		if not named.is_empty() and not NamedCamera.raster_overlay(out,named,catalog):return null
	var layers:Dictionary=frame.get("layers",{})
	for slot:Variant in _ordered_layers(layers):
		var layer:Dictionary=layers[slot]
		var im:=_asset_image(layer.get("asset",{}),catalog)
		if im==null or not _paint(out,im,_target_rect(layer,Vector2(im.get_size()),false),float(layer.get("opacity",1.0))):return null
	cache[key]=out;cache_order.append(key)
	while cache_order.size()>4:cache.erase(cache_order.pop_front())
	return out

func _ordered_layers(layers:Dictionary)->Array:
	var ordered:Array=layers.keys()
	var insertion:Dictionary={}
	for i:int in range(ordered.size()):insertion[ordered[i]]=i
	ordered.sort_custom(func(a,b):return int(layers[a].get("z",0))<int(layers[b].get("z",0)) if int(layers[a].get("z",0))!=int(layers[b].get("z",0)) else int(insertion[a])<int(insertion[b]))
	return ordered


func _prepare_page(frame:Dictionary,catalog,paired:bool=false)->Dictionary:
	var bg:Dictionary=frame.get("background",{})
	var args:Dictionary=bg.get("args",{})
	var raster:Vector2i=stage.transition_raster_size(CANVAS, true)
	# The display pages project the background and actors separately.
	# The cached native CPU path still serves original-aspect probes.
	var needs_canvas:bool=HD.wide(stage.size) or paired or (effects!=null and (args.has("source_noise") or not effects._state(bg).is_empty()))
	var layers:Dictionary=frame.get("layers",{})
	if not needs_canvas:
		for layer:Dictionary in layers.values():
			var asset:Dictionary=layer.get("asset",{})
			if MappedPortrait.wants_view(asset) and _asset_texture(asset,catalog,true) is MappedPortrait:
				needs_canvas=true
				break
	if not needs_canvas:
		# Native camera overlays are sampled by the stage's live shader when present.
		if not args.get("ot_approx_bg_effects",{}).get("named_camera",{}).is_empty():raster=CANVAS
		var image:=_compose(frame,catalog,raster)
		return {} if image==null else {"image":image}
	# The transition shader must blend already-processed pages. In particular
	# grain applies to the backdrop before portraits, and keeps animating on
	# both pages through a cross. Reuse the ordinary Stage effect sampler.
	var entries:Array=[]
	if not bg.is_empty():
		entries.append({"asset":bg.get("asset",{}),"args":args})
	for slot:Variant in _ordered_layers(layers):
		entries.append({"asset":layers[slot].asset,"args":layers[slot],"slot":str(slot)})
	for i:int in range(entries.size()):
		var entry:Dictionary=entries[i]
		var texture:=_asset_texture(entry.asset,catalog,entry.has("slot"))
		if texture==null:return {}
		var rect:=_target_rect(entry.args,texture.get_size(),not entry.has("slot"))
		var opacity:=float(entry.args.get("opacity",1.0))
		if rect.size.x<=0 or rect.size.y<=0 or rect.size.x>8192 or rect.size.y>8192 or not is_finite(opacity) or opacity<0.0 or opacity>1.0:return {}
		entry["texture"]=texture
		entry["rect"]=rect
		entry["opacity"]=opacity
	return {"frame":frame,"entries":entries,"raster":raster,"paired":paired}


func _make_effect_page(page:Dictionary,catalog)->Texture2D:
	if page.has("image"):
		return ImageTexture.create_from_image(page.image)
	var viewport:=SubViewport.new()
	if page.get("paired",false):
		page["nodes"]={}
		page["viewport"]=viewport
	viewport.size=page.raster
	viewport.disable_3d=true
	var bg:Dictionary=page.frame.get("background", {})
	var has_task:bool=not bg.is_empty() and effects!=null and not effects._state(bg).get("task",{}).is_empty()
	var legacy_noise:bool=bg.get("args", {}).has("source_noise")
	viewport.render_target_update_mode=SubViewport.UPDATE_ALWAYS if has_task or legacy_noise else SubViewport.UPDATE_ONCE
	var black:=ColorRect.new()
	black.color=Color.BLACK
	var field := HD.GATE if HD.wide(Vector2(viewport.size)) else HD.NORMAL
	black.position = field.position
	black.size = field.size
	viewport.add_child(black)
	var background:TextureRect
	var actors: Node
	for entry:Dictionary in page.entries:
		if entry.has("slot") and actors == null:
			actors = HD.cast_group(viewport)
		var node:TextureRect=stage._texture_node(actors if entry.has("slot") else viewport)
		if page.get("paired",false) and entry.has("slot"):
			entry["node"]=node
			page.nodes[entry.slot]=entry
		node.texture=entry.texture
		if entry.has("slot"):_page_tone(node,entry)
		node.position=Vector2(entry.rect.position)
		node.size=Vector2(entry.rect.size)
		node.modulate.a=entry.opacity
		if entry.has("slot") and actors != viewport:
			HD.page_actor(node)
		if not entry.has("slot"):
			background=node
			HD.bind_page(node,entry.asset,Rect2(entry.rect),HD.wide(Vector2(viewport.size)))
			if legacy_noise:
				stage._chapter_visual().paint_noise(node,entry.args,catalog)
	stage.add_child(viewport)
	HD.configure_page(viewport)
	var sampled:Dictionary={"viewport":viewport,"background":background,"frame":page.frame,"has_task":has_task,"legacy_noise":legacy_noise}
	effect_pages.append(sampled)
	_paint_effect_page(sampled,catalog)
	return viewport.get_texture()


func _paint_effect_page(page:Dictionary,catalog)->void:
	if effects==null or page.background==null:return
	var bg:Dictionary=page.frame.get("background", {})
	var node:TextureRect=page.background
	effects.paint(node,bg,catalog)
	var native:Variant=bg.get("asset",{}).get("geometry",{}).get("native_size")
	if effects._state(bg).has("pan_origin") and native is Array and native.size()==2:
		node.position=Vector2.ZERO
		node.size=Vector2(minf(800,float(native[0])),minf(600,float(native[1])))
		if HD.wide(Vector2(page.viewport.size)) and not HD.family(HD.key(bg.asset)).is_empty():
			HD.place(node, HD.GATE)


func advance_effect_pages(ms:float,catalog)->void:
	# Front/spare descriptors track the same physical old page until commit.
	# Advance the independently owned incoming page as well, so publishing it
	# continues at the phase drawn immediately before the swap.
	for frame:Dictionary in [active.old_frame,active.new_frame]:
		effects._advance(frame.get("background",{}),ms)
	for page:Dictionary in effect_pages:
		if not page.has_task:continue
		_paint_effect_page(page,catalog)
		if effects._state(page.frame.background).get("task",{}).is_empty():
			page.has_task=false
			if not page.legacy_noise:page.viewport.render_target_update_mode=SubViewport.UPDATE_ONCE


func _same_asset(a:Dictionary,b:Dictionary)->bool:
	return _same(a.get("files"),b.get("files")) and _same(a.get("geometry"),b.get("geometry")) and a.get("operation","file")==b.get("operation","file")

func _incoming(recipe:Dictionary,spec:Dictionary,bindings:Dictionary,old:Dictionary,chapter)->Dictionary:
	if recipe.has("solid_color"):return _pure_solid(int(recipe.solid_color))
	if not recipe.has("prepare"):return chapter._pending.duplicate(true)
	var prep:Dictionary=recipe.prepare
	if prep.kind=="copy_clear_portraits":
		var next:=old.duplicate(true);next.layers={};next.layouts={};return next
	if prep.kind=="externally_prepared_portrait":
		return chapter._pending.duplicate(true) if spec.get("prepared_by_source")==true else {}
	var key:String=spec.get("prepare_asset_key","")
	if prep.kind=="numbered" and prep.number==0 and prep.variant==0 and key.is_empty():
		if int(prep.get("appearance_word",0))==0:return _pure_solid(0)
		if spec.get("prepared_by_source")!=true or chapter._pending.get("background",{}).get("asset",{}).get("solid_color",-1)!=0:return {}
		var next:Dictionary=chapter._pending.duplicate(true);next.layers={};next.layouts={};return next
	var desc:Dictionary=bindings.get(key,{})
	if key.is_empty() or desc.is_empty():return {}
	if prep.kind=="named" and key.to_lower()!="ot:pic.lpk/"+String(prep.path).replace("\\","/").get_file().to_lower():return {}
	if int(prep.get("appearance_word",0))!=0:
		if spec.get("prepared_by_source")!=true or not _same_asset(chapter._pending.get("background",{}).get("asset",{}),desc):return {}
		var next:Dictionary=chapter._pending.duplicate(true);next.layers={};next.layouts={};return next
	var geo:Dictionary=desc.get("geometry",{})
	var size:Variant=geo.get("native_size")
	var origin:Variant=geo.get("native_origin")
	if not size is Array or size.size()!=2 or not origin is Array or origin.size()!=2:return {}
	var background:={"asset":desc.duplicate(true),"args":{"canvas":[800,600],"rect":[origin[0],origin[1],size[0],size[1]]}}
	if prep.kind=="numbered":
		preload("res://formal/ot_numbered_background.gd").set_initial_view(background,int(prep.number),int(prep.variant))
	return {"background":background,"layers":{},"layouts":{}}

func _mask(recipe:Dictionary,spec:Dictionary,bindings:Dictionary,catalog)->Dictionary:
	if recipe.kind!="rule":
		return {"ok":true,"image":null,"hash":"","descriptor":{}}
	var key:String=recipe.rule_asset_key
	var desc:Dictionary=bindings.get(key,{})
	var geo:Dictionary=desc.get("geometry",{})
	var source_hash:String=geo.get("native_bindings",{}).get("index_sha256","")
	if spec.get("mask_key")!=key or spec.get("index_sha256")!=source_hash or source_hash.length()!=64 or not _pair_is(geo.get("native_size"),800,600) or not _pair_is(geo.get("raster_size"),800,600) or geo.get("native_bindings",{}).get("elg_bpp")!=8:
		return {"ok":false}
	if desc.get("operation")!="file" or not desc.get("files",{}).has("main"):
		return {"ok":false}
	var path:String=desc.files.main
	var selected:Texture2D
	if desc.get(Pictures.MARKER)==true:
		selected=catalog.texture(desc)
		if selected==null:return {"ok":false}
	elif not _verified_file(path,catalog):
		return {"ok":false}
	var cache_key:=path+"|"+source_hash
	if mask_cache.has(cache_key):
		mask_cache_order.erase(cache_key);mask_cache_order.append(cache_key)
		return {"ok":true,"image":mask_cache[cache_key],"hash":source_hash,"descriptor":desc.duplicate(true)}
	var img:Image=FastArt.pixels(selected) if selected!=null else catalog._image(path)
	if img==null or img.get_size()!=CANVAS:
		return {"ok":false}
	img=img.duplicate()
	# The original content-addressed PNG was verified grayscale and opaque in
	# the source asset build; verify the actual PNG bytes above plus the exact
	# R8 source-index bytes here. Native Image conversion is fast; no per-pixel
	# script loop and no per-frame mask re-upload.
	img.convert(Image.FORMAT_R8)
	var h:=HashingContext.new()
	h.start(HashingContext.HASH_SHA256)
	h.update(img.get_data())
	if h.finish().hex_encode()!=source_hash:
		return {"ok":false}
	mask_cache[cache_key]=img
	mask_cache_order.append(cache_key)
	while mask_cache_order.size()>8:mask_cache.erase(mask_cache_order.pop_front())
	return {"ok":true,"image":img,"hash":source_hash,"descriptor":desc.duplicate(true)}

func _pure_solid(color:int)->Dictionary:
	return {"background":{"asset":{"solid_color":color},"args":{"canvas":[800,600],"rect":[0,0,800,600]}},"layers":{},"layouts":{}}

func _stage_clean()->bool:
	var chapter=stage._chapter_visual()
	# No inferred handoff from a concurrently active legacy effect.
	return chapter._transition.is_empty() and chapter._quake_state.is_empty() and chapter._flash.color.a==0.0 and stage._remaining_motion(chapter.FLASH).is_empty() and stage._previous_data.is_empty() and stage._remaining_motion(stage.TRANSITION_SLOT).is_empty()

func begin_source(spec:Dictionary,catalog,bindings:Dictionary,location:Dictionary,flags:Dictionary,input:Dictionary, now_ms := 0)->Dictionary:
	if not _verify_scope(spec,location) or (is_active() and active.scope!=_scope(location)):
		return _fail("ot_source_transition_scope_or_pin_unverified")
	if not flags.has("g905") or not _integer(flags.g905):
		return _fail("ot_source_transition_flags_unbound")
	# Restore path occurs before page/mask/input/renderer validation and does
	# not mutate the existing logical or physical page owner.
	if int(flags.g905)!=0:
		return _ok("restore_early_return")
	var recipe:=Recipe.resolve(int(spec.helper),spec.get("raw_stack",[]))
	if not recipe.get("ok",false) or recipe.kind=="wait":
		return _fail("ot_source_transition_source_wrapper_unproved")
	var backend:String=spec.get("backend","")
	if backend!="approx_realtime":
		return _fail("ot_source_transition_approx_backend_not_explicit")
	if not _stage_clean():
		return _fail("ot_source_transition_legacy_overlap_unproved")
	var chapter=stage._chapter_visual()
	var old:Dictionary=active.get("new_frame",chapter._capture()).duplicate(true)
	var incoming:Dictionary=_incoming(recipe,spec,bindings,old,chapter)
	if old.is_empty() or incoming.is_empty():
		return _fail("ot_source_transition_spare_unbound")
	# Preflight both native composites and the original mask before H252 or
	# any ordinary stage mutation. Failed replacement leaves prior owner alive.
	var plan := _pose_plan(recipe,old,incoming,location,spec,catalog,false)
	var old_page:=_prepare_page(old,catalog,not plan.get("slots",[]).is_empty())
	var new_page:=_prepare_page(incoming,catalog,not plan.get("slots",[]).is_empty())
	if not plan.is_empty() and (old_page.is_empty() or new_page.is_empty()):
		plan = {}
		old_page = _prepare_page(old,catalog)
		new_page = _prepare_page(incoming,catalog)
	if old_page.is_empty() or new_page.is_empty():
		return _fail("ot_source_transition_native_static_pages_unproved")
	if not chapter._frame_ready(old,catalog) or not chapter._frame_ready(incoming,catalog):
		return _fail("ot_source_transition_stage_resource_unbound")
	var m:=_mask(recipe,spec,bindings,catalog)
	if not m.ok:
		return _fail("ot_source_transition_mask_bytes_mismatch")
	var receipt:=port.clock.submit(recipe,flags,input)
	if receipt.status not in ["submitted","immediate"]:
		return _fail("ot_source_transition_"+String(receipt.status))
	var new_owner:=int(port.clock.serial)
	var next_record:={"owner":new_owner,"old_frame":old,"new_frame":incoming,"backend":backend,
		"scope":_scope(location),"spec":spec.duplicate(true),"mask_descriptor":m.descriptor,"mask_hash":m.hash}
	
	# Execute source owner receipts in order. The old owner may finalize even
	# when beginning a replacement. No earlier visible mutation occurred.
	for ev:Dictionary in receipt.events:
		if int(ev.owner)==new_owner and active.get("owner")!=new_owner:
			active=next_record
		var immediate_entries: Array = []
		if int(ev.owner) == new_owner and receipt.status == "immediate":
			immediate_entries = plan.get("entries",[])
		if not _apply_event(ev,catalog,immediate_entries):
			return _fail("ot_source_transition_physical_commit_failed")
	if receipt.status=="submitted":
		_hold_strip_until_draw(recipe, now_ms)
	if receipt.status=="immediate":
		active={}
		overlay.hide()
		last_frame=null
	else:
		_show_pages(old_page,new_page,m.image,recipe,catalog,plan)
	return _ok(receipt.status,{"owner":new_owner,"events":receipt.events,"recipe":recipe,"pixel_grade":"explicit approximate realtime shader path"})

func _apply_event(event:Dictionary,catalog,immediate_entries: Array = [])->bool:
	var chapter=stage._chapter_visual()
	if active.is_empty() or int(event.owner)!=int(active.owner):
		return false
	swaps.append(event.duplicate(true))
	if swaps.size()>256:swaps.pop_front()
	match event.event:
		"logical_swap":
			# Physical front stays the old page until H252 or final frame.
			# Incoming declarations are held by this owner; old front becomes
			# the logical spare immediately, so next source wrapper sees it.
			chapter._pending=active.old_frame.duplicate(true)
		"physical_swap":
			if not _publish(chapter,catalog,int(event.owner),immediate_entries):
				return false
			chapter._pending=active.old_frame.duplicate(true)
		"release_H251":
			active={}
			_first_strip_draw = {}
			overlay.hide()
			overlay.texture=null
			_clear_render()
		"register_H251":
			pass
		_:
			return false
	return true

func _clear_render()->void:
	_release_direct(false)
	_pose_owner = -1
	_pose_age = 0
	_pose_slots.clear()
	_entry_slots.clear()
	_pose_layers.clear()
	for group: Control in _filter_pose_pages:
		group.hide()
		group.queue_free()
	_filter_pose_pages.clear()
	_pose_new = false
	overlay.material=null
	for page:Dictionary in effect_pages:
		var viewport:SubViewport=page.viewport
		viewport.render_target_update_mode=SubViewport.UPDATE_DISABLED
		viewport.queue_free()
	effect_pages.clear()
	material=null
	old_texture=null
	new_texture=null
	mask_texture=null

func _show_pages(old_page:Dictionary,new_page:Dictionary,mask:Image,recipe:Dictionary,catalog,plan:Dictionary={})->void:
	_clear_render()
	if _retain_slot(plan,old_page,new_page,recipe):
		return
	if plan.get("midpoint",false):
		_split_foreground(old_page,true)
		_split_foreground(new_page,false)
	old_texture=_make_effect_page(old_page,catalog)
	new_texture=_make_effect_page(new_page,catalog)
	_install_pose(plan,old_page,new_page,recipe)
	mask_texture=ImageTexture.create_from_image(mask) if mask!=null else null
	material=ShaderMaterial.new()
	# Keep the large filter kernel out of the common crossfade and indexed-rule draws.
	material.shader=BasicShader if recipe.kind in ["cross","rule"] else ApproxShader
	material.set_shader_parameter("old_page",old_texture)
	material.set_shader_parameter("new_page",new_texture)
	material.set_shader_parameter("preserve_detail",old_texture.get_size() != Vector2(CANVAS) or new_texture.get_size() != Vector2(CANVAS))
	if mask_texture!=null:material.set_shader_parameter("index_mask",mask_texture)
	material.set_shader_parameter("recipe_kind",{"cross":0,"rule":1,"strips86":2,"scroll":3,"filter":4}[recipe.kind])
	material.set_shader_parameter("extent",int(recipe.get("extent",32)))
	material.set_shader_parameter("from_center",bool(recipe.get("from_center",false)))
	material.set_shader_parameter("scroll_direction",int(recipe.get("direction",2)))
	material.set_shader_parameter("filter_type",int(recipe.get("filter_type",0)))
	material.set_shader_parameter("filter_mode",int(recipe.get("mode",0)))
	material.set_shader_parameter("filter_a",int(recipe.get("param_a",0)))
	material.set_shader_parameter("filter_b",int(recipe.get("param_b",0)))
	material.set_shader_parameter("phase",0.0)
	material.set_shader_parameter("edge_rows",300 if recipe.get("from_center",false) else 0)
	overlay.texture=old_texture
	overlay.material=material
	layout()
	overlay.show()

func _material_sample(sample:Dictionary,catalog = null)->Dictionary:
	var phase:=clampf(float(sample.elapsed_ms)/float(sample.duration_ms),0.0,1.0)
	var recipe:Dictionary=sample.recipe
	var tick:=clampi(floori(phase*256.0),0,256)
	var rows:=floori(300.0*float(256-tick if recipe.get("from_center",false) else tick)/256.0)
	var cols:=floori(800.0*float(tick)/256.0)
	var displayed := phase
	if not active.is_empty() and _pose_owner == int(active.owner):
		_pose_age = int(sample.elapsed_ms)
		var use_new := _pose_age >= _pose_deadline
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
			return {"phase":phase,"edge_rows":rows,"new_columns":cols}
		if _pose_slots.is_empty():
			displayed = phase
		elif not _filter_pose_pages.is_empty():
			if use_new != _pose_new:
				_cut_foreground(use_new)
		elif _pose_layers.is_empty():
			displayed = 1.0 if use_new else 0.0
		elif use_new != _pose_new:
			_swap_pose(use_new)
	material.set_shader_parameter("phase",displayed)
	material.set_shader_parameter("edge_rows",rows)
	material.set_shader_parameter("new_columns",cols)
	return {"phase":phase,"edge_rows":rows,"new_columns":cols}

func _hold_strip_until_draw(recipe: Dictionary, now_ms: int) -> void:
	_first_strip_draw = {}
	if recipe.kind != "strips86":
		return
	# Keep the phase presented by _show_pages (or restore) through the first
	# actual H251 draw. Process ticks without a draw do not consume this phase.
	var pending := {"anchor_ms": now_ms, "draw_ms": now_ms}
	_first_strip_draw = pending
	stage.transition_draw_signal().connect(_start_strip_clock.bind(pending), CONNECT_ONE_SHOT)

func _start_strip_clock(pending: Dictionary) -> void:
	if not is_same(_first_strip_draw, pending) or port.clock.active.is_empty():
		return
	var clock: Dictionary = port.clock.active
	if clock.first_draw_ms == null:
		clock.first_draw_ms = pending.draw_ms
	else:
		# Preserve the saved elapsed value across the first restored draw.
		clock.first_draw_ms = int(clock.first_draw_ms) + pending.draw_ms - pending.anchor_ms
	_first_strip_draw = {}

func draw(now_ms:int,catalog,_proven_counts:Dictionary={})->Dictionary:
	if not is_active():return _ok("idle")
	if stage._paused:return _ok("paused")
	if (material==null and _direct_slot.is_empty()) or port.clock.active.is_empty():return _fail("ot_approx_transition_material_unbound")
	if active.has("last_source_ms") and now_ms<int(active.last_source_ms):return _fail("ot_source_transition_source_clock_regressed")
	if not _first_strip_draw.is_empty():
		_first_strip_draw.draw_ms = now_ms
		return _ok("awaiting_first_draw", {"events": []})
	var sample:=port.clock.draw_sample(now_ms)
	if sample.status!="frame":return _fail("ot_approx_transition_sample_unbound")
	var visual:=_material_sample(sample,catalog)
	active.last_source_ms=now_ms
	active.last_counts=visual
	var grade:="approx_realtime; exact source mask and owner/time, approximate compositing and interpolation"
	var receipt={"progress":sample.progress,"elapsed_ms":sample.elapsed_ms,"events":[],"pixel_grade":grade,"sample":visual}
	if sample.final_frame_ready:
		var events:=port.clock.after_draw(int(sample.owner))
		for ev:Dictionary in events:
			if not _apply_event(ev,catalog):return _fail("ot_source_transition_final_commit_failed")
		receipt.events=events
		return _ok("complete",receipt)
	return _ok("frame",receipt)

func begin_source_wait(spec:Dictionary,location:Dictionary,g905:int)->Dictionary:
	if spec.get("helper")!=105816 or not _verify_scope(spec,location):
		return _fail("ot_source_transition_wait_pin_unverified")
	if not wait_context.is_empty():
		return _fail("ot_source_transition_wait_already_active")
	var stack:Variant=spec.get("raw_stack")
	if not stack is Array or not Recipe.resolve(105816,stack).get("ok",false):
		return _fail("ot_source_transition_wait_source_args_unproved")
	var r:=port.clock.begin_wait(Recipe.resolve(105816,stack),g905)
	if r.status=="yield":
		wait_context={"scope":_scope(location),"spec":spec.duplicate(true)}
	return r

func poll_source_wait(location:Dictionary,input:Dictionary,catalog)->Dictionary:
	if wait_context.is_empty() or wait_context.scope!=_scope(location) or wait_context.scope!=stage._ot_visual_scope:
		return _fail("ot_source_transition_wait_scope_unverified")
	var r:=poll_wait(wait_context.spec.raw_stack,input,catalog)
	if r.status=="complete":
		wait_context={}
	return r

func begin_wait(stack:Array,g905:int)->Dictionary:
	# Internal fixture helper; production callers use pinned begin_source_wait.
	return port.clock.begin_wait(Recipe.resolve(105816,stack),g905)

func poll_wait(stack:Array,input:Dictionary,catalog)->Dictionary:
	var r:=port.clock.poll_wait(Recipe.resolve(105816,stack),input)
	for ev:Dictionary in r.get("events",[]):
		if not _apply_event(ev,catalog):
			return _fail("ot_source_transition_wait_commit_failed")
	return r

func dialogue_return(normal:bool,catalog)->Dictionary:
	var events:=port.normal_or_nonzero_dialogue_return(normal)
	for ev:Dictionary in events:
		if not _apply_event(ev,catalog):
			return _fail("ot_source_transition_dialogue_commit_failed")
	return _ok("complete" if normal else "owner_retained",{"events":events})

func snapshot(now_ms:int)->Dictionary:
	var clock_ms: int = _first_strip_draw.get("anchor_ms", now_ms)
	return {"schema":"wingless-ot-source-transition-state/1","active":active.duplicate(true),"port_clock":port.save_clock(clock_ms),"swaps":swaps.duplicate(true),"wait_context":wait_context.duplicate(true)}

func restore(state:Dictionary,catalog,now_ms:int,location:Dictionary)->Dictionary:
	if state.get("schema")!="wingless-ot-source-transition-state/1":
		return _fail("ot_source_transition_restore_schema")
	var candidate:Dictionary=state.get("active",{})
	var saved_clock:Dictionary=state.get("port_clock",{})
	var restored_wait:Dictionary=state.get("wait_context",{})
	if candidate.is_empty()!=saved_clock.get("active",{}).is_empty() or restored_wait.is_empty()!=(String(saved_clock.get("wait_state","")).is_empty()):
		return _fail("ot_source_transition_restore_owner_or_wait_mismatch")
	if not restored_wait.is_empty() and (restored_wait.scope!=_scope(location) or not _verify_scope(restored_wait.spec,location) or restored_wait.spec.helper!=105816 or not Recipe.resolve(105816,restored_wait.spec.raw_stack).get("ok",false)):
		return _fail("ot_source_transition_restore_wait_scope")
	if candidate.is_empty():
		reset()
		port.load_clock(state.get("port_clock",{}),now_ms)
		wait_context=restored_wait.duplicate(true)
		return _ok("idle")
	if candidate.get("scope")!=_scope(location) or candidate.get("scope")!=stage._ot_visual_scope or not _verify_scope(candidate.spec,location):
		return _fail("ot_source_transition_restore_scope")
	var new_port:=Port.new()
	new_port.clock=ApproxClock.new()
	new_port.load_clock(state.get("port_clock",{}),now_ms)
	if new_port.clock.active.is_empty() or int(new_port.clock.active.owner)!=int(candidate.owner):
		return _fail("ot_source_transition_restore_owner")
	var recipe:Dictionary=new_port.clock.active.recipe
	if not _same(recipe,Recipe.resolve(int(candidate.spec.helper),candidate.spec.raw_stack)):
		return _fail("ot_source_transition_restore_recipe_mismatch")
	var binds:Dictionary={}
	if recipe.kind=="rule":
		binds[recipe.rule_asset_key]=candidate.mask_descriptor
	var m:=_mask(recipe,candidate.spec,binds,catalog)
	if not m.ok or candidate.get("backend")!="approx_realtime":
		return _fail("ot_source_transition_restore_media_unproved")
	# Verify current physical stage page rather than installing a guessed page.
	var actual:Dictionary=stage._chapter_visual()._capture()
	var expected:Dictionary=candidate.new_frame if new_port.clock.active.physical_committed else candidate.old_frame
	if not _same(actual,expected) or not _same(stage._chapter_visual()._pending,candidate.old_frame):
		return _fail("ot_source_transition_restore_page_mismatch")
	# Restore exact owner-clock and approximate shader phase before showing.
	var sample:Dictionary={}
	if new_port.clock.active.first_draw_ms!=null:
		sample=new_port.clock.draw_sample(now_ms)
		if sample.status!="frame" or sample.final_frame_ready:return _fail("ot_source_transition_restore_sample_unproved")
	var restored:=candidate.duplicate(true)
	var plan := _pose_plan(recipe,restored.old_frame,restored.new_frame,location,restored.spec,catalog,true)
	var old_page:=_prepare_page(restored.old_frame,catalog,not plan.get("slots",[]).is_empty())
	var new_page:=_prepare_page(restored.new_frame,catalog,not plan.get("slots",[]).is_empty())
	if not plan.is_empty() and (old_page.is_empty() or new_page.is_empty()):
		plan = {}
		old_page = _prepare_page(restored.old_frame,catalog)
		new_page = _prepare_page(restored.new_frame,catalog)
	if old_page.is_empty() or new_page.is_empty():
		return _fail("ot_source_transition_restore_media_unproved")
	port=new_port
	active=restored
	if active.has("last_source_ms"):active.last_source_ms=now_ms
	_hold_strip_until_draw(recipe, now_ms)
	swaps.assign(state.get("swaps",[]))
	wait_context=restored_wait.duplicate(true)
	_show_pages(old_page,new_page,m.image,recipe,catalog,plan)
	if not sample.is_empty():_material_sample(sample)
	return _ok("restored_waiting_actual_draw")

func reset()->void:
	port=Port.new()
	port.clock=ApproxClock.new()
	active={}
	_first_strip_draw = {}
	last_frame=null
	_backdrop.clear()
	cache.clear();cache_order.clear()
	mask_cache.clear();mask_cache_order.clear()
	_clear_render()
	swaps.clear()
	wait_context={}
	error=""
	if is_instance_valid(overlay):
		overlay.texture=null
		overlay.hide()
