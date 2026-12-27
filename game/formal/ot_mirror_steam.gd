extends ColorRect
## Run after the old/new OT pages are composited, below the eyecatch,
## screenplay and UI. No source texture or save-state data is rewritten.
const Bath = preload("res://formal/ot_bath_rating.gd")
const CANVAS := Vector2(800, 600)
const FRONT := 1
const LAST := 2
const OPAQUE := 4
var _rules := Bath.asset_rules()
var _poses := 0


func _init() -> void:
	name = "AllAgesSteam"
	mouse_filter = MOUSE_FILTER_IGNORE
	var fog := ShaderMaterial.new()
	fog.shader = preload("res://formal/ot_mirror_steam.gdshader")
	material = fog
	self_modulate.a = 0.0


# ColorRect draw commands are queued. Allocate the full rectangle before
# frame_pre_draw, then only change material/alpha when a page turns.
func layout() -> void:
	var rect: Rect2 = get_parent()._scaled_rect(Rect2(Vector2.ZERO, CANVAS), CANVAS)
	position = rect.position
	size = rect.size


func _background(entry: Dictionary) -> int:
	var asset: Dictionary = entry.get("asset", {})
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
		if _background(layer) != 0:
			return OPAQUE
	return result


func refresh() -> void:
	var stage = get_parent()
	if stage == null or not stage.all_ages:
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
		if _background(layer) != 0:
			poses |= OPAQUE
	if poses == 0:
		self_modulate.a = 0.0
		return
	if poses != _poses:
		_poses = poses
		material.set_shader_parameter("first_pose", poses & OPAQUE == 0 and poses & FRONT != 0)
		material.set_shader_parameter("last_pose", poses & OPAQUE == 0 and poses & LAST != 0)
	self_modulate.a = 1.0
