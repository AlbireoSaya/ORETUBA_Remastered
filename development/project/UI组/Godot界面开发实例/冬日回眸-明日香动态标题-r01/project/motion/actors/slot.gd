extends Node2D
## One independently clocked actor. The host owns playback, pause and stepping.

const Motion := preload("res://motion.gd")
const Sheet := preload("res://actor/rig/sheet.gd")
const Mapped := preload("res://motion/actors/mapped.gd")
const Body := preload("res://motion/actors/body.gd")
const Drawing := preload("res://motion/actors/drawing.gd")
const Display := preload("res://motion/actors/display.gdshader")
const BACK := ["portrait:asu02", "portrait:asu02e", "portrait:asu02m", "portrait:asu02i", "portrait:extra_asu_035_v334"]
const CHIN := ["portrait:asu02j", "portrait:asu02c", "portrait:asu02k", "portrait:asu02g", "portrait:extra_asu_006_v499", "portrait:extra_asu_037_v319", "portrait:extra_asu_037_v332", "portrait:extra_asu_037"]
const WAIT := 0.150
const CHANGE := 0.230
const EPS := 1.0e-9

var anchor := Vector2(720, 1081)
var phase := 0.0
var _motion := Motion.new()
var _paint := ShaderMaterial.new()
var _shown: Drawing
var _prior: Drawing
var _next: Drawing
var _uniform: Sheet
var _rig: Variant
var _prepared: Variant
var _raised := false
var _wait := 0.0
var _age := CHANGE
var _original := false
var _last: Dictionary = {}
var _failure := ""
var _wire := false


func _reset_motion() -> void:
	_motion.reset()
	_motion.clock = phase
	_motion.set_amount("smile", 0.0)
	_motion.set_amount("wind", 0.38)


func _init() -> void:
	_reset_motion()
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	texture_repeat = CanvasItem.TEXTURE_REPEAT_DISABLED
	_paint.shader = Display
	material = _paint


func _prepare(item: Drawing, bound: Body) -> Variant:
	if not item.animated:
		return null
	if item.id in BACK or item.id in CHIN:
		if not _uniform:
			_uniform = Sheet.new()
		return _uniform if item.native == Sheet.SIZE else Mapped.new(_uniform, item.body)
	if _shown and _rig and item.is_pose(_shown) and item.body == _shown.body:
		return _rig
	return bound if bound else Body.new(item.body)


func _cancel() -> void:
	if _next:
		_next.queue_free()
	_next = null
	_prepared = null
	_wait = 0.0


func _finish_expression() -> void:
	if _prior:
		_prior.queue_free()
	_prior = null
	_age = CHANGE
	_paint.set_shader_parameter(&"previous_face", null)
	_paint.set_shader_parameter(&"expression", 1.0)


func _registered(a: Drawing, b: Drawing) -> bool:
	if not a.is_pose(b) or not a.animated or not b.animated:
		return false
	if not a.region.has_area() or not b.region.has_area():
		return false
	for joint in ["neck", "head"]:
		var left := (Body.xy(a.body[joint]) - a.pivot) * a.zoom
		var right := (Body.xy(b.body[joint]) - b.pivot) * b.zoom
		if left.distance_to(right) > 3.5:
			return false
	return true


func request(row: Dictionary, data: Dictionary, immediate: bool, prepared := {}) -> void:
	_failure = ""
	var id := str(row.get("id", ""))
	if not immediate:
		if _shown and _shown.id == id:
			_cancel()
			return
		if _next and _next.id == id:
			return
	var item := Drawing.new()
	if not item.setup(row, data, prepared.get("image")):
		_failure = item.error
		item.free()
		_cancel()
		return
	add_child(item)
	var remaining := _wait if _next and item.is_pose(_next) else WAIT
	_cancel()
	_next = item
	_prepared = _prepare(item, prepared.get("rig"))
	if not _shown or immediate:
		_reset_motion()
		_last = {}
		_commit(false)
	elif _registered(item, _shown):
		_commit(true)
	else:
		_wait = remaining


func _commit(expression: bool) -> void:
	var previous := _shown
	var start := 0.0
	if expression and _prior:
		if _next.id == _prior.id:
			start = CHANGE - _age
		elif _age < CHANGE * 0.5:
			previous.queue_free()
			previous = _prior
			_prior = null
	_finish_expression()
	_shown = _next
	_next = null
	_wait = 0.0
	_rig = _prepared
	_prepared = null
	_raised = _shown.id in CHIN
	position = anchor - _shown.pivot * _shown.zoom
	scale = Vector2.ONE * _shown.zoom
	_paint.set_shader_parameter(&"portrait", _shown.get_texture())
	if _rig:
		var cells: Vector2 = Sheet.CELLS if _rig is Sheet else _rig.cells
		_paint.set_shader_parameter(&"cells", cells)
	if expression and _registered(_shown, previous):
		_prior = previous
		_age = start
		_register_face()
	elif previous:
		previous.queue_free()
	# The host may advance immediately or leave the new drawing paused.
	if _last.is_empty():
		_sample(phase, 0.0, 0.0)
	_present()


func _register_face() -> void:
	# Map old features to the new drawing through the shared stage pivot.
	# This also handles a padded high-resolution canvas for the same pose.
	var ratio := _shown.zoom / _prior.zoom
	var shift := _prior.pivot - _shown.pivot * ratio
	var before := Rect2((_prior.region.position - shift) / ratio, _prior.region.size / ratio)
	var area := _shown.region.merge(before)
	var center := area.get_center() / _shown.native
	var radius := area.size * 0.5 / _shown.native
	var factor := _shown.native * ratio / _prior.native
	var bias := shift / _prior.native
	_paint.set_shader_parameter(&"previous_face", _prior.get_texture())
	_paint.set_shader_parameter(&"previous_uv", Vector4(factor.x, factor.y, bias.x, bias.y))
	_paint.set_shader_parameter(&"face_box", Vector4(center.x, center.y, radius.x, radius.y))


func _sample(t: float, delta: float, mouth: float) -> void:
	_last = _motion.sample(t, delta, true, _wire)
	_last.smile = (1.0 - cos(1.18 * t + 0.21 * sin(0.74 * t))) * (0.146 + 0.024 * cos(0.59 * t))
	_last.mouth = mouth


func advance(delta: float, state: Dictionary) -> void:
	var t := float(state.t) + phase if state.has("t") else _motion.clock + delta
	var mouth := clampf(float(state.get("mouth", 0.0)), 0.0, 1.0) if state.get("voice", true) else 0.0
	if delta == 0.0 and not _last.is_empty() and t == _motion.clock and not state.get("blink", false) \
			and _wire == bool(state.get("wire", false)) and _original == bool(state.get("original", false)) \
			and mouth == _last.mouth:
		return
	# Replaying speech rewinds authored motion but must not replay an old
	# manual blink, discard a pending pose or restart its delay.
	if t < _motion.clock - 0.00001:
		_reset_motion()
	_motion.clock = t
	if state.get("blink", false):
		_motion.trigger("blink", state.get("paused", false))
	_wire = bool(state.get("wire", false))
	_original = bool(state.get("original", false))
	_sample(t, delta, mouth)
	if _next:
		_wait = maxf(0.0, _wait - delta)
		if _wait <= EPS:
			_commit(false)
			return
	if _prior:
		_age += delta
		if _age + EPS >= CHANGE:
			_finish_expression()
	_present()


func _present() -> void:
	if not _shown:
		return
	_shown.present(_last, _original)
	if _prior:
		if not _original:
			_prior.present(_last, false)
		_paint.set_shader_parameter(&"expression", 1.0 if _original else smoothstep(0.0, CHANGE, _age))
	if not _original and _rig:
		_rig.sample(_last, _raised)
	_paint.set_shader_parameter(&"wire", _wire and not _original and _rig != null)
	queue_redraw()


func _draw() -> void:
	if not _shown:
		return
	var portrait := _shown.get_texture()
	if _original or not _rig:
		draw_texture(portrait, Vector2.ZERO)
	else:
		RenderingServer.canvas_item_add_triangle_array(get_canvas_item(), _rig.indices,
			_rig.points, PackedColorArray([Color.WHITE]), _rig.uv,
			PackedInt32Array(), PackedFloat32Array(), portrait.get_rid())


func stage_at(src: Vector2) -> Vector2:
	var delta: Vector2 = _rig.offset_at(src) if _rig and not _original else Vector2.ZERO
	return position + (src + delta) * scale


func snapshot() -> Dictionary:
	if not _shown:
		return {"ready": false, "id": "", "mode": "static", "error": _failure}
	var dynamic := _shown.animated and not _original
	var face := _shown.face.snapshot() if dynamic and _shown.facial else {}
	return {
		"id": _shown.id, "target": _next.id if _next else _shown.id,
		"ready": _failure.is_empty(), "mode": "dynamic" if dynamic else "static",
		"error": _failure if not _failure.is_empty() else _shown.error,
		"pose": _shown.pose, "camera": _shown.camera, "pose_pending": _next != null, "pose_wait": _wait,
		"expression_mix": smoothstep(0.0, CHANGE, _age) if not _original else 1.0,
		"size": _shown.native, "recipe_id": _shown.recipe, "anchor": anchor, "scale": _shown.zoom, "face": face,
		"t": _last.t, "breath": _last.breath if dynamic else 0.0,
		"blink": face.get("blink", 0.0), "mouth": face.get("mouth", 0.0),
		"wire": _wire and dynamic, "original": _original,
		"vertices": _rig.uv.size() if dynamic else 0,
	}
