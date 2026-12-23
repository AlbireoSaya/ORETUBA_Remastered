extends RefCounted
const NativeEye := preload("res://formal/ot_native_eyecatch_scope.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
## The named EyeCatch call at OT s01_02a.sob+964, theme 1 and photo 39.

const MediaAddress := preload("res://formal/media_address.gd")
const FILE := "presentation-eyecatch-s01_02a.json"
const SCHEMA := "wingless-ot-eyecatch-s01-02a/1"
const SCENE := "s01_02a.sob"
const CHILD := "eyecatch.sob"
const CANVAS := [800, 600]
const REQUIRED_CUES := {
	6468: "cross_in", 6508: "wait_cross_in", 9504: "yield_after_motion_submission", 9552: "wait_motion_tail",
	9732: "finish_motion_group", 9772: "hold", 9812: "prepare_exit", 9860: "cross_out",
	9900: "wait_cross_out", 9992: "disable_secondary_plane", 10248: "release_drawables",
	10428: "release_bitmaps", 10488: "restore_flags", 10540: "restore_flags", 10592: "restore_flags", 10624: "return",
}

var _stage: Control
var _serial := 0
var _active := false
var _advance_requested := false
var _site := 0
var _trace: Array[int] = []
var _started_ms := 0
var _site_start_ms := 0


func _init(stage: Control) -> void:
	_stage = stage


func active() -> bool:
	return _active


func current_state() -> Dictionary:
	return {"active": _active, "site": _site, "trace": _trace.duplicate(),
		"start_ms": _started_ms, "site_start_ms": _site_start_ms}


func cancel() -> void:
	_serial += 1
	_active = false
	_site = 0
	_trace.clear()
	_advance_requested = false


func request_input(event: InputEvent) -> bool:
	if not _active or not event.is_pressed() or event.is_echo() or event.is_canceled():
		return false
	var key := event as InputEventKey
	var mouse := event as InputEventMouseButton
	var original_edge := (key != null and key.keycode in [KEY_ENTER, KEY_KP_ENTER, KEY_Z]) \
		or (mouse != null and mouse.button_index == MOUSE_BUTTON_LEFT and mouse.position.x >= 0
			and mouse.position.y >= 0)
	if not original_edge:
		return false
	if _site in [6508, 9552, 9772, 9900] and not _stage._paused:
		_advance_requested = true
	return true


func play(location: Dictionary, action: Dictionary, catalog) -> Dictionary:
	var args: Dictionary = action.get("args", {})
	var child: Variant = args.get("child")
	if _active or location.get("source") != "OT" or location.get("scene") != SCENE \
			or location.get("step") != action.get("id") or args.get("source") != "OT" \
			or args.get("scene") != SCENE or args.get("request_pc") != 964 or args.get("yield_pc") != 988 \
			or args.get("resume_pc") != 992 or args.get("eye_index") != 39 or args.get("eye_parameter") != 0 \
			or args.get("theme") != 1 or args.get("date") != 0 or not child is Dictionary or child.is_empty():
		return _failed("ot_eyecatch_parent_unbound")
	var bindings := _binding_data(catalog)
	if bindings.is_empty():
		return _failed("ot_eyecatch_source_contract_unbound")
	var layers := _materialize_layers(bindings["layers"], catalog)
	if layers.is_empty():
		return _failed("ot_eyecatch_original_layers_unavailable")

	return await _play_layers(args, bindings, layers, catalog)


func play_bound_parent(location: Dictionary, action: Dictionary, catalog) -> Dictionary:
	var recipe := NativeEye.for_action(catalog.root, location, action)
	if _active or recipe.is_empty():
		return _failed("ot_eyecatch_original_parent_mismatch")
	var rows: Array = recipe.loaded_layers
	var layers := NativeEye.materialize(catalog, rows)
	if layers.is_empty():
		return _failed("ot_eyecatch_original_layers_unavailable")
	var args: Dictionary = action.args
	var prior: Variant = _stage._ot_approx_host
	if recipe.dispatch.get("kind") == "after_exact_scskip_parent_from_predecessor":
		if not retained_14a_front(args.get("exact_previous_visit", "")):
			return _failed("ot_14a_previous_front_not_settled")
	elif args.get("retained_G864_zero") == true:
		if NativeEye.retained_pair(recipe).is_empty() or not _retained_front_settled(prior):
			return _failed("ot_eyecatch_inherited_page_not_settled")
	elif (prior == null or not prior.active() or prior.scope.get("scene") != recipe.scene
			or prior.scope.get("visit_id") != location.get("visit_id") or not _approx_settled(prior)):
		return _failed("ot_eyecatch_previous_page_not_settled")
	if prior != null and prior.active():
		prior.release_for_legacy()
	var timeline := {6468: {"args":{"duration_ms":recipe.clock.cross_in_ms}},
		9772: {"args":{"duration_ms":recipe.clock.hold_ms}}, 9860: {"args":{"duration_ms":recipe.clock.cross_out_ms}}}
	return await _play_layers(args, {"layers":rows, "timeline":timeline}, layers, catalog)


func retained_14a_front(previous_visit: String) -> bool:
	var prior: Variant = _stage._ot_approx_host
	return (not previous_visit.is_empty() and prior != null and prior.active()
		and prior.scope == {"source":"OT","scene":"s04_13b.sob","visit_id":previous_visit}
		and _retained_front_settled(prior))


func _approx_settled(prior) -> bool:
	return not prior.transition.is_active() and not prior.model.publication_pending and prior.effects.camera.is_empty()


func _retained_front_settled(prior) -> bool:
	# The original branch does not publish a new page. Fade from the actual
	# current front, including a settled frame carried from the previous scene.
	if (_stage._background_data.is_empty() or not _stage._previous_data.is_empty()
			or _stage._chapter_visual().eye_transition_active()):
		return false
	if prior != null and prior.active() and (_stage._ot_visual_scope != prior.scope or not _approx_settled(prior)):
		return false
	for tween: Tween in _stage._tweens.values():
		if is_instance_valid(tween) and tween.is_running():
			return false
	return true


func _play_layers(args: Dictionary, bindings: Dictionary, layers: Dictionary, catalog) -> Dictionary:
	var child: Dictionary = args.child
	_serial += 1
	var run := _serial
	_active = true
	_trace.clear()
	_started_ms = Time.get_ticks_msec()
	var visual: RefCounted = _stage._chapter_visual()
	var timeline: Dictionary = bindings["timeline"]
	var initial := layers.duplicate()
	for row: Dictionary in bindings["layers"]:
		if row.get("join_after_cross", false):
			initial.erase(row.name)
	_mark(6468)
	if not visual.present_eyecatch_layers(initial, float(timeline[6468].args.duration_ms) / 1000.0, catalog):
		cancel()
		return _failed("ot_eyecatch_cross_in_failed")
	_mark(6508)
	if not await _wait_cross(run, visual):
		return _failed("superseded")

	# H404 links the transparent drawables only after the first cross completes.
	for join_pc: int in [6860, 7076]:
		_mark(join_pc)
		for row: Dictionary in bindings["layers"]:
			if not row.get("join_after_cross", false) or (row.sort == 7000) != (join_pc == 7076):
				continue
			var spec: Dictionary = layers[row.name]
			var placement := {"slot":row.name, "rect":spec.rect, "canvas":spec.canvas,
				"z":spec.z, "opacity":spec.opacity, "clip_to_canvas":true}
			if not _stage._show_sprite("stage.sprite_show", placement, spec.asset, catalog):
				cancel()
				return _failed("ot_eyecatch_attach_failed")
	var motions: Array = bindings["layers"].filter(func(row: Dictionary) -> bool: return row["motion_pc"] != null)
	motions.sort_custom(func(left: Dictionary, right: Dictionary) -> bool: return left["motion_pc"] < right["motion_pc"])
	for row: Dictionary in motions:
		_mark(int(row["motion_pc"]))
	_mark(9504)
	await _stage.get_tree().process_frame
	if run != _serial:
		return _failed("superseded")
	_mark(9552)
	if not await _run_motions(run, motions):
		return _failed("superseded")
	_mark(9732)
	for row: Dictionary in motions:
		_place(row, _point(row["end"]))

	_mark(9772)
	if not await _hold(run, int(timeline[9772].args.duration_ms)):
		return _failed("superseded")
	_mark(9812)
	visual.prepare_eyecatch_layers({})
	_mark(9860)
	if not visual.present_prepared_eyecatch(float(timeline[9860].args.duration_ms) / 1000.0, catalog):
		cancel()
		return _failed("ot_eyecatch_black_cross_failed")
	_mark(9900)
	if not await _wait_cross(run, visual):
		return _failed("superseded")

	_mark(9992)
	_mark(10248)
	_mark(10428)
	visual.release_eyecatch_back_frame()
	for pc in [10488, 10540, 10592, 10624]:
		_mark(pc)
	var result := {"ok": true, "status": "complete", "site": args.request_pc, "request_pc": args.request_pc,
		"yield_pc": args.yield_pc, "resume_pc": args.resume_pc, "child": child.duplicate(true), "child_returned": true,
		"child_ret_pc": 10624, "black_committed": true, "original_sites": _trace.duplicate(),
		"elapsed_ms": Time.get_ticks_msec() - _started_ms}
	_active = false
	_advance_requested = false
	return result


func _binding_data(catalog) -> Dictionary:
	var path: String = catalog.root.path_join(FILE)
	if not FileAccess.file_exists(path):
		return {}
	var file: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not file is Dictionary or file.get("schema") != SCHEMA:
		return {}
	var canvas: Variant = file.get("canvas")
	if not canvas is Array or canvas.size() != 2 or canvas[0] != CANVAS[0] or canvas[1] != CANVAS[1]:
		return {}
	var entry: Dictionary = file.get("entry", {})
	if entry.get("source") != "OT" or entry.get("scene") != SCENE or entry.get("child") != CHILD \
			or entry.get("parent_call_pc") != 964 or entry.get("child_return_pc") != 10624 \
			or entry.get("parent_resume_pc") != 992 or entry.get("first_line") != "line-10":
		return {}
	var sites := {}
	for cue: Dictionary in file.get("cues", []):
		var pc := int(cue.get("pc", 0))
		if REQUIRED_CUES.get(pc, "") == cue.get("op"):
			sites[pc] = cue
	for pc: int in REQUIRED_CUES:
		if not sites.has(pc):
			return {}
	for pc in [6468, 9772, 9860]:
		var expected := {6468: 500, 9772: 2000, 9860: 1000}
		if int(sites[pc]["args"].get("duration_ms", -1)) != expected[pc]:
			return {}
	file["timeline"] = sites
	return file


func _materialize_layers(rows: Array, catalog) -> Dictionary:
	var result := {}
	var ids := []
	for row: Dictionary in rows:
		var use_id := int(row.get("use_id", 0))
		var name: String = row.get("name", "")
		var files: Dictionary = row.get("files", {})
		var path: String = files.get("main", "")
		if name.is_empty() or result.has(name) or not MediaAddress.is_canonical(path):
			return {}
		var size: Array = row.get("size", [])
		var start: Array = row.get("start", [])
		if size.size() != 2 or start.size() != 3 or row.get("end", []).size() != 3:
			return {}
		var descriptor := {"operation": "file", "files": files, "geometry": {"native_size": size}}
		var approved := Pictures.eyecatch_layer(catalog, descriptor, use_id)
		if not approved.ok:
			push_warning(str(approved))
			return {}
		descriptor = approved.asset
		var image: Texture2D = catalog.texture(descriptor)
		if image == null or (not Pictures.enabled(catalog) and image.get_size() != Vector2(float(size[0]), float(size[1]))):
			return {}
		ids.append(use_id)
		result[name] = {"asset": descriptor, "rect": [start[0], start[1], size[0], size[1]],
			"canvas": CANVAS, "z": -int(row["sort"]), "opacity": float(start[2]) / 255.0,
			"clip_to_canvas": true}
	ids.sort()
	return result if ids == range(5038, 5046) else {}


func _wait_cross(run: int, visual: RefCounted) -> bool:
	await _stage.get_tree().process_frame
	while run == _serial and visual.eye_transition_active():
		if _advance_requested:
			visual.settle_eye_transition()
			await _stage.get_tree().process_frame
			break
		await _stage.get_tree().process_frame
	return run == _serial


func _run_motions(run: int, rows: Array) -> bool:
	var starts := {}
	var elapsed := 0.0
	while run == _serial:
		await _stage.get_tree().process_frame
		if run != _serial:
			break
		if _stage._paused:
			continue
		if _advance_requested:
			return true
		var now := int(elapsed)
		var unfinished := false
		for row: Dictionary in rows:
			var name: String = row["name"]
			if now < int(row["delay_ms"]):
				unfinished = true
				continue
			if not starts.has(name):
				starts[name] = now
			var duration := int(row["duration_ms"])
			var phase := clampf(float(now - int(starts[name])) / float(duration), 0.0, 1.0)
			var eased := 1.0 - (1.0 - phase) * (1.0 - phase)
			_place(row, _point(row["start"]).lerp(_point(row["end"]), eased))
			unfinished = unfinished or phase < 1.0
		if not unfinished:
			return true
		elapsed += _stage.get_process_delta_time() * 1000.0
	return false


func _point(values: Array) -> Vector3:
	return Vector3(float(values[0]), float(values[1]), float(values[2]))


func _place(row: Dictionary, point: Vector3) -> void:
	var slot: String = row["name"]
	_stage._set_source_position(Vector2(int(point.x), int(point.y)), slot)
	var node: TextureRect = _stage._sprite_nodes[slot]
	node.modulate.a = float(int(point.z)) / 255.0


func _hold(run: int, milliseconds: int) -> bool:
	var remaining := float(milliseconds)
	while run == _serial and remaining > 0.0 and not _advance_requested:
		await _stage.get_tree().process_frame
		if not _stage._paused:
			remaining -= _stage.get_process_delta_time() * 1000.0
	return run == _serial


func _mark(pc: int) -> void:
	_site = pc
	_advance_requested = false
	_site_start_ms = Time.get_ticks_msec()
	_trace.append(pc)


func _failed(reason: String) -> Dictionary:
	return {"ok": false, "status": reason, "reason": reason, "site": 964}
