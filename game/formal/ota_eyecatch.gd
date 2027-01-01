extends RefCounted
## The two admitted chapter-11 EYECATCH mode-2 calls.

const SCENE := "11_1b"
const STEP := "ota:11_1b:1147"
const PARENT_SITE := 1147
const PARENT_RESUME := 1595
const CHILD_RET := 10336
const RECORD_SHA := "e671a6d6af4ea19cfeb36e97c872ece8189353dcd2d919de0ffd4e9ea2fd3c34"
const RESOURCE_SITE := "tob:1147:expr:1373"
const SECOND_RECORD_SHA := "a63a2ad979c0fb27dd90c72d1a5f2f5fc95d9f9df455c84c91d512de6c465850"
const SECOND_USE_IDS := {60873: 61177, 60874: 61178, 60875: 61179, 60876: 61180,
	60877: 61182, 60878: 61183, 60879: 61184, 60880: 61185, 60881: 61181}
const CANVAS := Vector2i(800, 600)
const CROSS_IN_MS := 500
const CROSS_OUT_MS := 1000
const HOLD_MS := 2000
const MOTION_MS := 750

# Original G273 compositor paints descending keys, and registration order
# within key 500. The photo is loaded and mounted but is transparent in the
# ordinary branch of these exact arguments (4776, 6092 -> 6784).
const DRAW_ORDER := [
	[60877, "ec_back.elg", Vector2i(259, 570), Vector2i(15, 17), 1500],
	[60878, "ec_bg19.elg", Vector2i(388, 570), Vector2i(15, 17), 1200],
	[60873, "ec1_bg.elg", Vector2i(800, 600), Vector2i(0, 0), 1000],
	[60875, "ec1_name1.elg", Vector2i(282, 24), Vector2i(800, 36), 500],
	[60879, "ec_line1.elg", Vector2i(474, 10), Vector2i(800, 60), 500],
	[60874, "ec1_chap.elg", Vector2i(227, 17), Vector2i(800, 71), 500],
	[60880, "ec_line2.elg", Vector2i(474, 10), Vector2i(800, 560), 500],
	[60876, "ec1_wing1.elg", Vector2i(101, 17), Vector2i(800, 570), 500],
	[60881, "ec_pro.elg", Vector2i(224, 24), Vector2i(800, 536), 500],
]
const MOTION_ORDER := [
	[60879, Vector2i(301, 60), 0, 7136],
	[60880, Vector2i(301, 560), 0, 7472],
	[60881, Vector2i(531, 536), 500, 8068],
	[60876, Vector2i(647, 570), 500, 8404],
	[60875, Vector2i(326, 36), 250, 8740],
	[60874, Vector2i(326, 71), 500, 9076],
]

var _stage: Control
var _overlay: ColorRect
var _card: TextureRect
var _surface: SubViewport
var _pictures: Dictionary = {}
var _phase := ""
var _phase_ms := 0.0
var _trace: Array[Dictionary] = []
var _session := 0
var _started := 0
var _active := false
var _paused := false
var _pressed_edge := false
var _modifier_held := false
var _modifier := KEY_SHIFT
var _parent_site := PARENT_SITE
var _parent_resume := PARENT_RESUME
var _second := false


func active() -> bool:
	return _active


func current_state() -> Dictionary:
	var pictures := {}
	for use_id: int in _pictures:
		var layer: TextureRect = _pictures[use_id]
		pictures[str(use_id)] = {"position": [roundi(layer.position.x), roundi(layer.position.y)],
			"size": [roundi(layer.size.x), roundi(layer.size.y)], "alpha": roundi(layer.modulate.a * 255.0)}
	var rect: Array = []
	if is_instance_valid(_card):
		rect = [_card.position.x, _card.position.y, _card.size.x, _card.size.y]
	return {"active": _active, "phase": _phase, "phase_ms": _phase_ms, "layers": pictures,
		"rect": rect, "trace": _trace.duplicate(true)}


func set_paused(paused: bool) -> void:
	_paused = paused
	if paused:
		clear_input()


func clear_input() -> void:
	_pressed_edge = false
	_modifier_held = false


func cancel() -> void:
	_session += 1
	_active = false
	_phase = ""
	clear_input()
	_release_layers()


func request_input(event: InputEvent) -> bool:
	if not _active or _paused:
		return false
	var key := event as InputEventKey
	if key != null:
		var code := key.keycode if key.keycode != 0 else key.physical_keycode
		if code == _modifier:
			if not key.is_echo():
				_modifier_held = key.pressed and not key.is_canceled()
			return true
		if code not in [KEY_ENTER, KEY_KP_ENTER]:
			return false
	elif not event is InputEventMouseButton or event.button_index != MOUSE_BUTTON_LEFT:
		return false
	if event.is_pressed() and not event.is_echo() and not event.is_canceled():
		_pressed_edge = true
	return true


func play(stage: Control, catalog, action: Dictionary, location: Dictionary) -> Dictionary:
	if _active:
		return _failure("ota_eyecatch_already_active")
	_second = location.get("scene") == "11_2a"
	_parent_site = 465 if _second else PARENT_SITE
	_parent_resume = 913 if _second else PARENT_RESUME
	if not _bound_parent(location, action) or not is_instance_valid(stage) or not stage.is_inside_tree():
		return _failure("ota_eyecatch_parent_unbound")
	var assets := _load_assets(location, catalog, action.get("args", {}).get("resources", []))
	if assets.size() != DRAW_ORDER.size():
		return _failure("ota_eyecatch_original_layers_unavailable")

	_stage = stage
	_session += 1
	var run := _session
	_started = Time.get_ticks_msec()
	_trace.clear()
	_active = true
	_pressed_edge = false
	_modifier_held = false
	var args: Dictionary = action["args"]
	_modifier = KEY_CTRL if args.get("confirm_modifier_ctrl", false) == true else KEY_SHIFT
	var fast: bool = args.get("initial_fast", false) == true
	_mark("prepare", 5332)
	if not fast:
		_mount(assets)
		_mark("cross_in", 5512)
		var ingress: bool = await _wait_phase(run, CROSS_IN_MS)
		if not _alive(run):
			return _failure("superseded")
		_card.modulate.a = 1.0

		_mark("motion", 9140)
		_trace.back()["registered_sites"] = MOTION_ORDER.map(func(row: Array) -> int: return row[3])
		_trace.back()["ingress_latched"] = ingress
		await _stage.get_tree().process_frame
		if not _alive(run):
			return _failure("superseded")
		if not ingress:
			await _wait_phase(run, MOTION_MS + int(MOTION_ORDER.back()[2]))
			if not _alive(run):
				return _failure("superseded")
		_apply_motion(MOTION_MS + int(MOTION_ORDER.back()[2]))
		_trace.back()["retire_site"] = 9364

		_mark("hold", 9440)
		await _wait_phase(run, HOLD_MS, true)
		if not _alive(run):
			return _failure("superseded")

		_mark("cross_out", 9696)
		await _wait_phase(run, CROSS_OUT_MS)
		if not _alive(run):
			return _failure("superseded")
		_card.modulate.a = 0.0

	_mark("clear", 9860)
	_release_layers()
	assets.clear()
	_mark("release", 10116)
	_trace.back()["asset_release_pc"] = 10296
	_mark("ret", CHILD_RET)
	_active = false
	_pressed_edge = false
	_modifier_held = false
	return {"ok": true, "status": "complete", "site": _parent_site, "child_ret": CHILD_RET,
		"return_site": _parent_resume, "released": true, "initial_fast": fast, "layers": DRAW_ORDER.size(),
		"trace": _trace.duplicate(true)}


func _bound_parent(location: Dictionary, action: Dictionary) -> bool:
	var site: Dictionary = action.get("origin", {}).get("site", {})
	var kind: Variant = action.get("args", {}).get("parameters")
	if not kind is Dictionary or not kind.get("args") is Array or kind["args"].size() != 5:
		return false
	var inputs: Array = [1, 0, 19, 12, 20] if _second else [1, 0, 19, -1, 0]
	for index in inputs.size():
		if kind["args"][index] != inputs[index]:
			return false
	var step: String = "ota:11_2a:465" if _second else STEP
	var record: String = SECOND_RECORD_SHA if _second else RECORD_SHA
	return location.get("source") == "OTA" and location.get("scene") == ("11_2a" if _second else SCENE) \
		and location.get("step") == step and action.get("id") == step and action.get("command") == "ota.chapter_visual" \
		and action.get("wait") == "complete" and site.get("coordinate") == "TOB_FILE" \
		and site.get("offset") == _parent_site and site.get("record_sha256") == record \
		and kind.get("mode") == 2 and kind.get("start") == _parent_site and kind.get("end") == _parent_resume


func _load_assets(location: Dictionary, catalog, resources: Array) -> Dictionary:
	var result := {}
	var expectations := {}
	if _second:
		for resource: Dictionary in resources:
			if resource.get("role") == "system.eye_draw_recipe_image":
				expectations[int(resource.use_id)] = resource.get("r05", {}).get("canonical_id", "")
	for row: Array in DRAW_ORDER:
		var use_id: int = SECOND_USE_IDS[row[0]] if _second else row[0]
		var filename: String = "ec_1220.elg" if _second and row[0] == 60881 else row[1]
		var wanted := {"use_id": use_id, "asset_key": "ota:sys.lpk:" + filename,
			"site": "tob:465:expr:691" if _second else RESOURCE_SITE, "role": "system.eye_draw_recipe_image"}
		var binding: Dictionary = catalog.find(location, wanted, "image", true)
		if binding.get("status") != "staged" or binding.get("reason") == "explicit_product_fallback" \
				or binding.get("operation") != "file":
			return {}
		if _second and (not expectations.has(use_id) or binding.get("r05_canonical_id") != expectations[use_id]):
			return {}
		var image: Texture2D = catalog.texture(catalog.descriptor(binding))
		if image == null or Vector2i(image.get_size()) != row[2]:
			return {}
		result[row[0]] = image
	return result


func _mount(assets: Dictionary) -> void:
	_overlay = ColorRect.new()
	_overlay.name = "OTAEyeCatch"
	_overlay.color = Color.BLACK
	_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_stage.add_child(_overlay)
	_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_surface = SubViewport.new()
	_surface.size = CANVAS
	_surface.world_2d = World2D.new()
	_surface.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_surface.gui_disable_input = true
	_overlay.add_child(_surface)
	var black := ColorRect.new()
	black.color = Color.BLACK
	black.size = Vector2(CANVAS)
	black.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_surface.add_child(black)
	_card = _image_control(_overlay, _surface.get_texture(), Vector2.ZERO, Vector2.ZERO, 0.0)
	for row: Array in DRAW_ORDER:
		var use_id: int = SECOND_USE_IDS[row[0]] if _second else row[0]
		_pictures[use_id] = _image_control(_surface, assets[row[0]], Vector2(row[2]), Vector2(row[3]),
			1.0 if row[4] >= 1000 and row[0] != 60878 else 0.0)
	_overlay.resized.connect(_layout)
	_layout()


func _image_control(parent: Node, image: Texture2D, image_size: Vector2, origin: Vector2, alpha: float) -> TextureRect:
	var layer := TextureRect.new()
	layer.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	layer.stretch_mode = TextureRect.STRETCH_SCALE
	layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.texture = image
	layer.size = image_size
	layer.position = origin
	layer.modulate.a = alpha
	parent.add_child(layer)
	return layer


func _layout() -> void:
	if not is_instance_valid(_overlay) or not is_instance_valid(_card):
		return
	var available := _overlay.size
	var factor := minf(available.x / CANVAS.x, available.y / CANVAS.y)
	_card.size = Vector2(CANVAS) * factor
	_card.position = (available - _card.size) * 0.5


func _wait_phase(run: int, duration: int, strict_end := false) -> bool:
	var tree := _stage.get_tree()
	var previous_us := Time.get_ticks_usec()
	while _alive(run):
		await tree.process_frame
		if not _alive(run):
			return false
		var now_us := Time.get_ticks_usec()
		var delta_ms := (now_us - previous_us) / 1000.0
		previous_us = now_us
		if _paused:
			continue
		if _pressed_edge or _modifier_held or Input.is_physical_key_pressed(_modifier):
			_pressed_edge = false
			_trace.back()["interrupted"] = true
			return true
		_phase_ms += delta_ms
		var amount := minf(_phase_ms / duration, 1.0)
		match _phase:
			"cross_in": _card.modulate.a = amount
			"motion": _apply_motion(int(_phase_ms))
			"cross_out": _card.modulate.a = 1.0 - amount
		if _phase_ms > duration or (not strict_end and _phase_ms >= duration):
			return false
	return false


func _apply_motion(milliseconds: int) -> void:
	for row: Array in MOTION_ORDER:
		var elapsed := milliseconds - int(row[2])
		if elapsed < 0:
			continue
		var progress := clampf(float(elapsed) / MOTION_MS, 0.0, 1.0)
		# Original curve -2 is eased out. Coordinates use nearest integer,
		# alpha uses a low-byte integer conversion.
		var factor := 1.0 - (1.0 - progress) * (1.0 - progress)
		var target: Vector2i = row[1]
		var use_id: int = SECOND_USE_IDS[row[0]] if _second else row[0]
		var layer: TextureRect = _pictures[use_id]
		layer.position = Vector2(roundi(lerpf(800.0, target.x, factor)), target.y)
		layer.modulate.a = float(int(255.0 * factor)) / 255.0


func _mark(phase: String, child_pc: int) -> void:
	_phase = phase
	_phase_ms = 0.0
	_pressed_edge = false
	_trace.append({"phase": phase, "child_pc": child_pc, "elapsed_ms": Time.get_ticks_msec() - _started})


func _alive(run: int) -> bool:
	return run == _session and _active and is_instance_valid(_stage) and _stage.is_inside_tree()


func _release_layers() -> void:
	_pictures.clear()
	if is_instance_valid(_overlay):
		_overlay.resized.disconnect(_layout)
		_overlay.hide()
		if _overlay.get_parent() != null:
			_overlay.get_parent().remove_child(_overlay)
		_overlay.queue_free()
	_stage = null
	_surface = null
	_overlay = null
	_card = null


func _failure(reason: String) -> Dictionary:
	return {"ok": false, "status": reason, "site": _parent_site, "released": not _active}
