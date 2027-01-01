extends ColorRect
## Run after the old/new OT pages are composited, below the eyecatch,
## screenplay and UI. No source texture or save-state data is rewritten.
const Bath = preload("res://formal/ot_bath_rating.gd")
const Safe = Bath.Kobato
const CANVAS := Vector2(800, 600)
const FRONT := 1
const LAST := 2
const OPAQUE := 4
var _rules := Bath.asset_rules()
var _poses := 0
var _cover := ColorRect.new()
var _backdrop := TextureRect.new()
var _page_id := 0
var _edges: Array[ColorRect] = []


func _init() -> void:
	name = "AllAgesSteam"
	mouse_filter = MOUSE_FILTER_IGNORE
	var fog := ShaderMaterial.new()
	fog.shader = preload("res://formal/ot_mirror_steam.gdshader")
	material = fog
	self_modulate.a = 0.0
	# Mode changes can leave an already composed page, an animated child
	# or a legacy widescreen texture under this surface. Cover the entire
	# stage, including the sides, until both outgoing and incoming pages clear.
	_cover.color = Color.BLACK
	_cover.modulate.a = 0.0
	_cover.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_cover)
	_backdrop.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_backdrop.stretch_mode = TextureRect.STRETCH_SCALE
	_backdrop.mouse_filter = MOUSE_FILTER_IGNORE
	_cover.add_child(_backdrop)
	# Even a decorative edge tint must not sample a restricted page.
	# Allocate the guards before frame_pre_draw just like the main cover.
	for side in 2:
		var edge := ColorRect.new()
		edge.mouse_filter = MOUSE_FILTER_IGNORE
		edge.color = Color("#0d1826")
		edge.modulate.a = 0.0
		_edges.append(edge)
		add_child(edge)


# ColorRect draw commands are queued. Allocate the full rectangle before
# frame_pre_draw, then only change material/alpha when a page turns.
func layout() -> void:
	var rect: Rect2 = get_parent()._scaled_rect(Rect2(Vector2.ZERO, CANVAS), CANVAS)
	position = rect.position
	size = rect.size
	_cover.position = -rect.position
	_cover.size = get_parent().size
	_backdrop.position = rect.position
	_backdrop.size = rect.size
	for side in 2:
		_edges[side].size = Vector2(maxf(0.0,rect.position.x),rect.size.y)
		_edges[side].position = Vector2(-rect.position.x if side==0 else rect.size.x,0)


func _background(entry: Dictionary) -> int:
	var asset: Dictionary = entry.get("asset", {})
	var replacement := Safe.replacement(asset)
	if replacement != 0:
		return replacement
	var rule: int = _rules.get(asset.get("asset_key"), 0)
	if rule == 0:
		rule = _rules.get(asset.get("files", {}).get("main"), 0)
	match rule:
		Bath.REFLECTION: return FRONT
		Bath.LAST_REFLECTION: return LAST
		Bath.HIDDEN: return OPAQUE
	return 0


func _page(frame: Dictionary) -> int:
	var result := _background(frame.get("background", {}))
	for layer: Dictionary in frame.get("layers", {}).values():
		var pose := _background(layer)
		if pose != 0:
			result |= OPAQUE | pose
	return result


func _cover_page(page: int) -> void:
	if page == _page_id:
		return
	_page_id = page
	if page == 0:
		_cover.modulate.a = 0.0
		_backdrop.texture = null
		return
	_cover.modulate.a = 1.0
	var view := get_parent().get_parent()
	var catalog: Variant = view.get("_catalog") if view != null else null
	_backdrop.texture = Safe.backdrop(catalog.get("_pictures") if catalog != null else null, page)


func _protect_edges(active: bool) -> void:
	for edge in _edges:
		edge.modulate.a = 1.0 if active else 0.0


func refresh() -> void:
	var stage = get_parent()
	if stage == null or not stage.all_ages:
		_cover_page(0)
		_protect_edges(false)
		self_modulate.a = 0.0
		return
	var poses := _background(stage._background_data)
	if not stage._previous_data.is_empty():
		poses |= _background(stage._previous_data)
	if stage._chapter01 != null and not stage._chapter01._prior.is_empty():
		poses |= _page(stage._chapter01._prior)
	if stage._ot_approx_host != null:
		var transition: Dictionary = stage._ot_approx_host.transition.active
		if not transition.is_empty():
			poses |= _page(transition.old_frame) | _page(transition.new_frame)
	for layer: Dictionary in stage._sprite_data.values():
		var pose := _background(layer)
		if pose != 0:
			poses |= OPAQUE | pose
	_cover_page(poses & (Safe.ROOM | Safe.HALL))
	_protect_edges(poses != 0)
	if poses == 0 or _page_id != 0:
		self_modulate.a = 0.0
		return
	if poses != _poses:
		_poses = poses
		material.set_shader_parameter("first_pose", poses & OPAQUE == 0 and poses & FRONT != 0)
		material.set_shader_parameter("last_pose", poses & OPAQUE == 0 and poses & LAST != 0)
	self_modulate.a = 1.0
