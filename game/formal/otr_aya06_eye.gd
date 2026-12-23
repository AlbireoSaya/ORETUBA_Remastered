extends RefCounted
const FastArt := preload("res://fast/art.gd")
## One exact R style-3 child, adapted from the historical verified 06A
## fixture. Does not assert that projected parent words were read from x86.
const FILE := "presentation-otr-aya06-eye-r02.json"
const SHA := "1f8cbff98705abc0da952502e2529841bade5fc2b3efbbffde8d77b035d66e82"
const S := "s03c_06a.tob"
const CANVAS := Vector2(800,600)
const PHASES := [6768,10128,10364,10612]
var _plan: Dictionary = {}
var _stage: Control
var _serial := 0
var _active := false
var _phase := 0
var _trace: Array[int] = []
var _input_phase := 0
var _modifier := KEY_NONE

func configure(root: String) -> bool:
	var file := root.path_join(FILE)
	if not FastArt.exists(file) or FastArt.source_sha(file) != SHA:
		_plan = {}
		return false
	var v: Variant = JSON.parse_string(FileAccess.get_file_as_string(file))
	if not v is Dictionary or v.get("schema") != "wingless-otr-aya06-eye/1" or v.get("scene") != S 			or v.get("tob_sha256") != "395856960c0a3ab32ab99df8abc5776006c8f06bdb8781e6400a75afc28309d4":
		return false
	_plan = v
	return true

func cancel() -> void:
	_serial += 1
	_active = false
	_input_phase = 0
	_phase = 0
	_modifier = KEY_NONE

func request_input(event: InputEvent) -> bool:
	if not _active or not is_instance_valid(_stage) or _stage._paused or not _phase in PHASES:
		return false
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if event.is_pressed() and not event.is_canceled():
			_input_phase = _phase
		return true
	if event is InputEventKey and (event.keycode == _modifier or event.physical_keycode == _modifier):
		if _phase == 10128 and event.is_pressed() and not event.is_echo() and not event.is_canceled():
			_input_phase = _phase
		return true
	return false

func _mark(site: int) -> void:
	_phase = site
	_trace.append(site)

func _layers(catalog) -> Dictionary:
	var out := {}
	var cached := {}
	for row: Dictionary in _plan.layers:
		var req: Dictionary = row.request
		var p: Dictionary = row.asset
		var sha: String = p.part_sha256
		var name := "res://media/%s/%s.png" % [sha.left(2),sha]
		if not cached.has(sha):
			var local: String = catalog.physical_path(name)
			if local.is_empty() or FastArt.source_sha(local) != sha 					or catalog.verified_picture_texture(name,sha,p.part_bytes,p.raster_size) == null:
				return {}
			cached[sha] = name
		var id := str(int(req.use_id))
		var descriptor := {"asset_key":req.asset_key,"operation":"file","files":{"main":name},
			"geometry":{"native_size":p.native_size,"native_origin":p.native_origin}}
		var layer := {"slot":id,"asset":descriptor,"rect":row.rect,"canvas":[800,600],
			"z":row.z,"opacity":1.0,"clip_to_canvas":true,"motion":row.motion,
			"register_script":row.register_script,"register_pc":row.register_pc}
		out[id] = layer
	return out

func _settled_black() -> bool:
	var s: Dictionary = _stage.snapshot()
	return (s.get("background",{}).get("asset",{}).get("solid_color") == 0 and s.get("layers",{}).is_empty()
		and s.get("previous_background",{}).is_empty() and s.get("pending_background",{}).is_empty()
		and not _stage._chapter_visual().eye_transition_active())


func _result(ok: bool, status: String) -> Dictionary:
	return {"ok":ok,"status":status,"source_parent_guard":1591,"source_call":1835,"child_return":11344 if ok else null,
		"embedded_resume":2013 if ok else null,"body_entry":2159 if ok else null,"trace":_trace.duplicate()}


func play(scope: Dictionary, host, fx: Dictionary) -> Dictionary:
	var entry: Dictionary = scope.get("eye_entry",{})
	if _plan.is_empty() or entry.get("mode") not in ["verified_named_initial","confirmed_flow_preamble"] 			or scope.get("scene") != S or scope.get("step") != "line-2" 			or entry.get("epoch") != scope.get("epoch") or entry.get("visit_id") != scope.get("visit_id") 			or entry.get("source_owner") != scope.get("source_owner") or _active:
		return _result(false,"aya06_eye_entry_unbound")
	_stage = host._stage
	if fx.get("H564_held",false) == true:
		return {"ok":true,"status":"aya06_eye_original_configured_key_skip","source_parent_guard":1591,"body_entry":2159}
	if not fx.has("app_EB8") or not fx.app_EB8 in [0,1]:
		return _result(false,"aya06_eye_modifier_configuration_unbound")
	var layers := _layers(host._catalog)
	if layers.size() != 9:
		return _result(false,"aya06_eye_exact_layers_unavailable")
	# Route admission is independent of the displayed pixels. The old
	# archive predecessor can lack its original committed black page.
	# Do not override an unclosed producer or drop its live tasks.
	if not _settled_black():
		var before: Dictionary = _stage.snapshot()
		if entry.mode == "confirmed_flow_preamble" and before.get("background",{}).is_empty() 				and before.get("layers",{}).is_empty() and before.get("previous_background",{}).is_empty() 				and before.get("pending_background",{}).is_empty():
			if not _stage._chapter_visual()._install({"background":{"asset":{"solid_color":0},
					"args":{"canvas":[800,600],"rect":[0,0,800,600]}},"layers":{},"layouts":{}},host._catalog):
				return _result(false,"aya06_eye_flow_black_seed_failed")
		else:
			return {"ok":true,"status":"aya06_eye_held_predecessor_front_not_settled","source_parent_guard":1591,"body_entry":2159}
	# The original parent stops the voice lane (H676(6)); the child itself
	# has no soundtrack requests. Preserve the predecessor's BGM semantics.
	host.stop_voice()
	# The child disables the ordinary source controls (H4 8/9/10).
	# The next original body line restores the normal product textbox.
	if host._source_ui.attached():
		host._source_ui.dialogue.hide()
		host._source_ui.nameplate.hide()
		if is_instance_valid(host._source_ui.shortcuts):
			host._source_ui.shortcuts.hide()
	var visual = _stage._chapter_visual()
	var first := {}
	for row: Dictionary in layers.values():
		if row.register_script == "func_lib":
			first[row.slot] = row
	if first.size() != 2:
		return _result(false,"aya06_eye_initial_layer_count")
	_serial += 1
	var serial := _serial
	var generation: int = host._generation
	_active = true
	_trace.clear()
	_input_phase = 0
	_modifier = KEY_CTRL if fx.app_EB8 == 1 else KEY_SHIFT
	_mark(6556)
	_mark(6732)
	if not visual.present_eyecatch_layers(first,float(_plan.clock.cross_in)/1000,host._catalog):
		cancel()
		return _result(false,"aya06_eye_cross_in_failed")
	_mark(6768)
	if not await _wait_cross(serial,generation,host,visual):
		return _result(false,"aya06_eye_cross_in_interrupted")
	var latch := _input_phase == 6768
	_mark(6960)
	_mark(7052)
	_mark(7144)
	var moves: Array[Dictionary] = []
	for row: Dictionary in layers.values():
		if row.register_script == "func_lib":
			continue
		_mark(int(row.register_pc))
		if not _stage._show_sprite("stage.sprite_show",row,row.asset,host._catalog):
			cancel()
			return _result(false,"aya06_eye_child_sprite_failed")
		moves.append(row)
	moves.sort_custom(func(a: Dictionary,b: Dictionary) -> bool: return a.motion.source_pc < b.motion.source_pc)
	for row: Dictionary in moves:
		_mark(int(row.motion.source_pc))
	_mark(10128)
	if not await _motion(serial,generation,host,moves,latch):
		return _result(false,"aya06_eye_motion_interrupted")
	_mark(10324)
	_mark(10364)
	if not await _hold(serial,generation,host):
		return _result(false,"aya06_eye_hold_interrupted")
	_mark(10612)
	if not visual.present_eyecatch_layers({},float(_plan.clock.cross_out)/1000,host._catalog) 			or not await _wait_cross(serial,generation,host,visual):
		return _result(false,"aya06_eye_cross_out_interrupted")
	visual.release_eyecatch_back_frame()
	if not _settled_black():
		cancel()
		return _result(false,"aya06_eye_black_endpoint_missing")
	_mark(11344)
	var receipt := _result(true,"aya06_eye_child_returned")
	cancel()
	return receipt

func _bound(serial: int, generation: int, host) -> bool:
	return _active and serial == _serial and generation == host._generation

func _wait_cross(serial: int, generation: int, host, visual) -> bool:
	await _stage.get_tree().process_frame
	while _bound(serial,generation,host) and visual.eye_transition_active():
		if not _stage._paused and _input_phase == _phase:
			visual.settle_eye_transition()
		await _stage.get_tree().process_frame
	return _bound(serial,generation,host)

func _motion(serial: int, generation: int, host, moves: Array[Dictionary], latched: bool) -> bool:
	var elapsed := 0.0
	while _bound(serial,generation,host):
		if not _stage._paused:
			var ended := latched or _input_phase == 10128 or elapsed >= float(_plan.clock.motion)
			for row: Dictionary in moves:
				var task: Dictionary = row.motion
				var r: Array = row.rect
				var from := Vector2(r[0],r[1])
				var dest: Array = task.get("end_xy",task.get("end_xy_alpha",[]))
				var goal := Vector2(dest[0],dest[1])
				var t := clampf((elapsed-float(task.delay_ms))/float(task.duration_ms),0,1)
				var at := goal if ended else from.lerp(goal,1.0-(1.0-t)*(1.0-t))
				if not _stage._sprite_data.has(row.slot):
					return false
				_stage._sprite_data[row.slot]["rect"] = [at.x,at.y,r[2],r[3]]
				_stage._layout_sprite(row.slot)
			if ended:
				return true
			elapsed += _stage.get_process_delta_time()*1000.0
		await _stage.get_tree().process_frame
	return false

func _hold(serial: int, generation: int, host) -> bool:
	var elapsed := 0.0
	while _bound(serial,generation,host):
		if not _stage._paused:
			if _input_phase == 10364 or elapsed > float(_plan.clock.hold_strictly_gt):
				return true
			elapsed += _stage.get_process_delta_time()*1000.0
		await _stage.get_tree().process_frame
	return false
