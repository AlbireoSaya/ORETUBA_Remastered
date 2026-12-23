extends RefCounted
## Original Prelude EyeCatch2/3 child, scoped to four verified chapter calls.

const Routes := preload("res://formal/prelude_chapter_routes.gd")
const CONTRACT := "prelude-long-eye-r01.json"
const CONTRACT_SHA := "4a3657bde1de664759aaa27091244febabff171b6afb80e4d6241966b44ffa88"
const CANVAS := Vector2(800.0, 600.0)

var _data := {}
var _root := ""
var _resolve_object := Callable()
var _overlay: Control
var _card: Control
var _curtain: ColorRect
var _stage: Control
var _draw := {}
var _trace: Array[Dictionary] = []
var _busy := false
var _paused := false
var _run := 0
var _lease := {}
var _gate := {}
var _completed := {}
var _ready := false
var _phase := ""


func configure(data_root: String, object_path := Callable()) -> bool:
	if _busy:
		return false
	var raw := FileAccess.get_file_as_bytes(data_root.path_join(CONTRACT))
	if _sha(raw) != CONTRACT_SHA:
		return false
	var parsed: Variant = JSON.parse_string(raw.get_string_from_utf8())
	if not parsed is Dictionary or parsed.get("schema") != "wingless-prelude-long-eye/1":
		return false
	_data = parsed
	_root = data_root
	_resolve_object = object_path
	return true


func parent_block(context: Dictionary, frame: Dictionary, previous: Dictionary,
		gate_receipt: Dictionary, child_receipt: Dictionary, routes) -> Dictionary:
	var parent := _live_parent(context, frame, routes)
	var block: Dictionary = parent.get("blocks", {}).get(str(int(context.get("pc", -1))), {})
	if block.is_empty() or context.raw_sha256 not in [block.first_sha256, block.range_sha256]:
		return {}
	var result := {"kind": block.kind, "next_pc": int(block.next_pc)}
	match block.kind:
		"prefix":
			if (not _same_visit(context, previous) or previous.get("status") != "completed"
				or previous.get("scene") != context.scene or previous.get("pc") != parent.previous.pc
				or previous.get("callee") != parent.previous.callee):
				return {}
			result["completed_call"] = int(parent.previous.pc)
		"address", "address_add", "write", "push":
			if not _is_our_gate(context, frame, parent, gate_receipt) or gate_receipt.get("play") != true:
				return {}
			if block.kind == "write":
				result["write"] = {"flag": 183, "index": 0, "value": int(parent.mode)}
		"cleanup":
			if not accepts_return(context, frame, gate_receipt, child_receipt, routes):
				return {}
			result["cleaned_bytes"] = 4
		"prepare_args":
			if not _is_our_gate(context, frame, parent, gate_receipt):
				return {}
			result["next_scene"] = parent.next_scene
	return result


func plan_parent(step: Dictionary, context: Dictionary, frame: Dictionary,
		flags: Dictionary, edge: Dictionary, routes) -> Dictionary:
	var parent := _live_parent(context, frame, routes)
	if not _at(parent.get("gate",{}), context) or step.get("id") != context.get("step"):
		return {}
	var gated = _fast_flags(flags)
	if gated == null or not _valid_edge(edge, context):
		return {}
	var play: bool = (not gated and not bool(edge.just_pressed))
	_gate = {"play":play, "target_pc":int(parent.gate.pc) + 12 if play else int(parent.gate_skip),
		"mode":int(parent.mode), "scene":context.scene, "epoch":context.epoch, "visit_id":context.visit_id,
		"frame_id":frame.id, "gate_pc":int(parent.gate.pc), "gate_sha":parent.gate.sha256,
		"gate_operation":context.operation_id, "device_frame":int(edge.device_frame),
		"cancel":edge.just_pressed, "flags":_flag_snapshot(flags)}
	return _gate.duplicate(true)


func reads_parent_input(context: Dictionary, frame: Dictionary, routes) -> bool:
	return _at(_live_parent(context,frame,routes).get("cancel",{}), context)


func bind_call(context: Dictionary, chapter_frame: Dictionary, child_frame: Dictionary,
		gate_receipt: Dictionary, routes) -> Dictionary:
	var parent := _live_parent(context, chapter_frame, routes)
	if (_busy or _ready or _lease.get("operation_id") == context.get("operation_id")
		or not _at(parent.get("call",{}), context) or not _is_our_gate(context,chapter_frame,parent,gate_receipt)
		or gate_receipt.get("play") != true or not _same_visit(context, child_frame)
		or child_frame.get("kind") != "H0" or child_frame.get("source") != "Prelude"
		or child_frame.get("caller_frame_id") != chapter_frame.id or child_frame.get("id","").is_empty()
		or child_frame.get("scene") != parent.child or child_frame.get("call_pc") != parent.call.pc
		or child_frame.get("resume_pc") != parent.resume.pc or child_frame.get("argument_bytes") != 4):
		return {}
	var child: Dictionary = _data.children[parent.child]
	var bytes: PackedByteArray = routes.source_bytes(parent.child, child.source_sha256)
	if (bytes.size() != child.source_bytes
		or Routes.code_sha(bytes, int(child.ret.pc), int(child.ret.end_pc)) != child.ret.sha256):
		return {}
	_lease = {"scene":context.scene, "epoch":context.epoch, "visit_id":context.visit_id,
		"operation_id":context.operation_id, "frame_id":chapter_frame.id, "child_frame_id":child_frame.id,
		"child":parent.child, "mode":int(parent.mode), "call_pc":int(parent.call.pc),
		"return_pc":int(parent.resume.pc), "ret_pc":int(child.ret.pc), "ret_sha":child.ret.sha256,
		"gate_operation":gate_receipt.gate_operation, "child_sha":child.source_sha256}
	_ready = true
	return _lease.duplicate(true)


func accepts_return(context: Dictionary, frame: Dictionary, gate_receipt: Dictionary,
		receipt: Dictionary, routes) -> bool:
	var parent := _live_parent(context, frame, routes)
	if (parent.is_empty() or context.pc != parent.resume.pc or receipt.get("ok") != true
		or receipt.get("released") != true or not _is_our_gate(context,frame,parent,gate_receipt)
		or gate_receipt.get("play") != true or _busy or receipt != _completed or receipt.get("lease") != _lease):
		return false
	var lease: Dictionary = receipt.lease
	var child: Dictionary = _data.children[parent.child]
	return (_same_visit(context, lease) and lease.get("scene") == context.scene and lease.frame_id == frame.id
		and lease.child == parent.child and lease.return_pc == parent.resume.pc
		and lease.ret_pc == child.ret.pc and lease.ret_sha == child.ret.sha256
		and lease.gate_operation == gate_receipt.gate_operation)


func active() -> bool:
	return _busy


func snapshot() -> Dictionary:
	var layers := {}
	for name: String in _draw:
		var node: TextureRect = _draw[name]
		if is_instance_valid(node):
			layers[name] = {"position":[node.position.x,node.position.y],
				"size":[node.size.x,node.size.y],"alpha":roundi(node.modulate.a * 255.0)}
	return {"active":_busy,"phase":_phase,"layers":layers,"trace":_trace.duplicate(true),
		"curtain":_curtain.color.a if is_instance_valid(_curtain) else 0.0,
		"card":_card.modulate.a if is_instance_valid(_card) else 0.0}


func set_paused(paused: bool) -> void:
	_paused = paused


func release() -> void:
	_run += 1
	_busy = false
	_ready = false
	_completed.clear()
	_paused = false
	_phase = ""
	_clear_visual()


func play(lease: Dictionary, stage: Control, still_live: Callable, inputs: Callable,
		commit_black := Callable()) -> Dictionary:
	if _busy or not _ready or lease.is_empty() or lease != _lease or not is_instance_valid(stage) or not stage.is_inside_tree():
		return {"ok":false,"reason":"prelude_eye_call_unbound"}
	if not still_live.is_valid() or not bool(still_live.call()) or not inputs.is_valid():
		return {"ok":false,"reason":"prelude_eye_inactive_parent"}

	_ready = false
	_completed.clear()
	_run += 1
	_clear_visual()
	_stage = stage
	_trace.clear()
	_busy = true
	var run := _run
	var child: Dictionary = _data.children[lease.child]
	var order: Array = _data.branch_slots[lease.mode]
	var assets := _textures(child.slots, order)
	if assets.size() != order.size():
		return _fail(run, "prelude_eye_source_asset_missing")

	_mount(child.slots, order, assets)
	assets.clear()
	_note("prepare", 1640, {"loads":order.map(func(name): return int(child.slots[name].actual_load.pc)),
		"state_slots_8_9_10":0, "mode":lease.mode})
	var incoming := await _cross(run, "cross_in", 1704, 1744, 500, still_live, inputs)
	if incoming == "":
		return _fail(run, "prelude_eye_incoming_superseded")
	var started: Dictionary = _render_motion(child.slots, order, 0)
	_note("motion", 2972, {"registered_sites": started, "prior_wait":incoming})
	if not await _motions(run, child.slots, order, incoming == "wait_interrupted", still_live):
		return _fail(run, "prelude_eye_motion_superseded")
	_note("task_retire", 3200, {"type":12003})
	var held := await _hold(run, 2000, still_live, inputs)
	if held == "":
		return _fail(run, "prelude_eye_hold_superseded")
	_note("hold_complete", 3240, {"cause":held})
	_note("prepare_solid_black", 3280)
	var outgoing := await _cross(run, "cross_out", 3344, 3384, 1000, still_live, inputs)
	if outgoing == "":
		return _fail(run, "prelude_eye_outgoing_superseded")
	if commit_black.is_valid() and commit_black.call() != true:
		return _fail(run, "prelude_eye_black_page_not_committed")
	# The completed surface remains black until the next scene adopts its stage.
	if is_instance_valid(_card):
		_card.hide()
		_card.queue_free()
		_card = null
	_draw.clear()
	_note("released", 3424, {"state_slots_8_9_10":1,"black_persisted":true})
	_note("ret", lease.ret_pc, {"return_pc":lease.return_pc, "child_frame_id":lease.child_frame_id})
	_phase = "complete"
	_busy = false
	_completed = {"ok":true,"released":true,"lease":lease.duplicate(true),"trace":_trace.duplicate(true)}
	return _completed.duplicate(true)


func _live_parent(context: Dictionary, frame: Dictionary, routes) -> Dictionary:
	var parent: Dictionary = _data.get("parents",{}).get(context.get("scene"),{})
	if (parent.is_empty() or context.get("source") != "Prelude" or not Routes.owns_chapter(frame,context)
		or frame.get("chapter_row") != parent.row or context.get("source_sha256") != parent.source_sha256):
		return {}
	var reached: Dictionary = context.get("source_reach",{})
	if reached.get("authority") != "actual_source_control" or str(context.get("operation_id","")).is_empty():
		return {}
	for key in ["epoch","visit_id","operation_id","pc","raw_sha256","source_sha256"]:
		if reached.get(key) != context.get(key):
			return {}
	var raw: PackedByteArray = routes.source_bytes(context.scene, parent.source_sha256)
	if raw.is_empty():
		return {}
	return parent


func _at(anchor: Dictionary, context: Dictionary) -> bool:
	return (not anchor.is_empty() and anchor.get("pc") == context.get("pc")
		and anchor.get("sha256") == context.get("raw_sha256"))


func _same_visit(a: Dictionary, b: Dictionary) -> bool:
	return a.get("epoch") == b.get("epoch") and a.get("visit_id") == b.get("visit_id")


func _is_our_gate(context: Dictionary, frame: Dictionary, parent: Dictionary, receipt: Dictionary) -> bool:
	return (not parent.is_empty() and not receipt.is_empty() and receipt == _gate and _same_visit(context,receipt)
		and receipt.get("scene") == context.scene and receipt.get("frame_id") == frame.id
		and receipt.get("gate_sha") == parent.gate.sha256 and receipt.get("gate_pc") == parent.gate.pc
		and receipt.get("mode") == parent.mode and not str(receipt.get("gate_operation","")).is_empty())


func _valid_edge(edge: Dictionary, context: Dictionary) -> bool:
	var device_frame: Variant = edge.get("device_frame")
	return (edge.get("just_pressed") is bool and _same_visit(edge,context)
		and (device_frame is int or device_frame is float) and is_finite(float(device_frame))
		and device_frame == floorf(float(device_frame)) and device_frame >= 0)


func _flag_snapshot(flags: Dictionary) -> Dictionary:
	var result := {}
	for flag in [177,185,186]:
		var raw: Variant = flags.get(flag,flags.get(str(flag),flags.get("G" + str(flag))))
		if (not (raw is int or raw is float) or not is_finite(float(raw)) or raw != floorf(float(raw))
			or raw < -2147483648 or raw > 4294967295):
			return {}
		result["G" + str(flag)] = int(raw)
	return result


func _fast_flags(flags: Dictionary) -> Variant:
	var value := _flag_snapshot(flags)
	if value.is_empty():
		return null
	return value.G177 != 0 or value.G185 != 0 or value.G186 != 0


func _sha(data: PackedByteArray) -> String:
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	ctx.update(data)
	return ctx.finish().hex_encode()


func _textures(slots: Dictionary, order: Array) -> Dictionary:
	var out := {}
	for name: String in order:
		var row: Dictionary = slots[name]
		var path := _root.path_join(row.path)
		if _resolve_object.is_valid():
			var resolved: Variant = _resolve_object.call(row.sha256)
			if not resolved is String or resolved.is_empty():
				return {}
			path = resolved
		var raw := FileAccess.get_file_as_bytes(path)
		if raw.is_empty() or _sha(raw) != row.sha256:
			return {}
		var image := Image.new()
		if image.load_png_from_buffer(raw) != OK or Vector2(image.get_size()) != _vec2(row.geometry.native_size):
			return {}
		out[name] = ImageTexture.create_from_image(image)
	return out


func _vec2(value: Array) -> Vector2:
	return Vector2(float(value[0]), float(value[1]))


func _mount(slots: Dictionary, order: Array, textures: Dictionary) -> void:
	_overlay = Control.new()
	_overlay.name = "PreludeOriginalEye"
	_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_overlay.clip_contents = true
	_overlay.size = CANVAS
	_overlay.z_index = 90
	_stage.add_child(_overlay)
	_stage.resized.connect(_fit)
	_fit()

	_card = Control.new()
	_card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_card.size = CANVAS
	_card.modulate.a = 0.0
	_overlay.add_child(_card)
	for name: String in ["bg","date","logo","line","name","ep"]:
		if name not in order:
			continue
		var row: Dictionary = slots[name]
		var sprite := TextureRect.new()
		sprite.name = "Eye_" + name
		sprite.texture = textures[name]
		sprite.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		sprite.stretch_mode = TextureRect.STRETCH_SCALE
		sprite.mouse_filter = Control.MOUSE_FILTER_IGNORE
		sprite.position = _vec2(row.draw.initial) if row.has("draw") else Vector2.ZERO
		sprite.size = _vec2(row.geometry.native_size)
		sprite.modulate.a = 0.0 if row.has("draw") else 1.0
		_card.add_child(sprite)
		_draw[name] = sprite

	_curtain = ColorRect.new()
	_curtain.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_curtain.size = CANVAS
	_curtain.color = Color(0,0,0,0)
	_overlay.add_child(_curtain)


func _fit() -> void:
	if not is_instance_valid(_stage) or not is_instance_valid(_overlay):
		return
	var factor := minf(_stage.size.x / CANVAS.x, _stage.size.y / CANVAS.y)
	_overlay.scale = Vector2.ONE * factor
	_overlay.position = (_stage.size - CANVAS * factor) * 0.5


func _clear_visual() -> void:
	if is_instance_valid(_stage) and _stage.resized.is_connected(_fit):
		_stage.resized.disconnect(_fit)
	if is_instance_valid(_overlay):
		_overlay.hide()
		_overlay.queue_free()
	_overlay = null
	_card = null
	_curtain = null
	_stage = null
	_draw.clear()


func _fail(run: int, reason: String) -> Dictionary:
	if run == _run:
		release()
	return {"ok":false,"reason":reason}


func _alive(run: int, live: Callable) -> bool:
	return (run == _run and _busy and is_instance_valid(_stage) and _stage.is_inside_tree()
		and live.is_valid() and live.call() == true)


func _sample(inputs: Callable) -> Dictionary:
	var value: Variant = inputs.call()
	return value if value is Dictionary else {}


func _edge_active(sample: Dictionary) -> bool:
	var edge: Variant = sample.get("h552")
	return edge is Dictionary and _valid_edge(edge, _lease) and edge.just_pressed


func _cross(run: int, phase: String, pc: int, wait_pc: int, duration: int,
		live: Callable, inputs: Callable) -> String:
	var sample := _sample(inputs)
	var fast = _fast_flags(sample)
	if fast == null:
		return ""
	var immediate: bool = bool(fast) or sample.get("h8_0_0") == true or _edge_active(sample)
	_note(phase,pc,{"duration_ms":duration,"instant":immediate})
	_note("cross_wait",wait_pc,{"h552_polled":false,"native_wait_mode":3})
	var elapsed := 0
	var previous := Time.get_ticks_msec()
	while _alive(run,live):
		var flags := {"G185":0,"G186":0} if _paused else _flag_snapshot(_sample(inputs))
		if flags.is_empty():
			return ""
		var status: bool = flags.G185 != 0 or flags.G186 != 0
		var progress := 1.0 if immediate or bool(status) else clampf(float(elapsed) / duration,0,1)
		if phase == "cross_in":
			_card.modulate.a = progress
		else:
			_curtain.color.a = progress
		if progress == 1.0:
			return "immediate" if immediate else ("wait_interrupted" if bool(status) else "complete")
		await _stage.get_tree().process_frame
		var now := Time.get_ticks_msec()
		if not _paused:
			elapsed += now - previous
		previous = now
	return ""


func _render_motion(slots: Dictionary, order: Array, elapsed: int) -> Dictionary:
	var active_sites := {}
	for name: String in order:
		if not slots[name].has("draw"):
			continue
		var spec: Dictionary = slots[name].draw
		var node: TextureRect = _draw[name]
		var initial := _vec2(spec.initial)
		var target := _vec2(spec.target) if bool(spec.move_xy) else initial
		var t := clampf((elapsed - float(spec.delay_ms)) / float(spec.duration_ms),0,1)
		if int(spec.easing) == -2:
			t = 1.0 - (1.0 - t) * (1.0 - t)
		node.position = initial.lerp(target,t).round()
		node.modulate.a = roundf(t * float(spec.target[2])) / 255.0
		active_sites[name] = int(spec.pc)
	return active_sites


func _motions(run: int, slots: Dictionary, order: Array, instant: bool, live: Callable) -> bool:
	var total := 0
	for name: String in order:
		if slots[name].has("draw"):
			var s: Dictionary = slots[name].draw
			total = maxi(total,int(s.duration_ms) + int(s.delay_ms))
	var elapsed := 0
	var previous := Time.get_ticks_msec()
	while _alive(run,live):
		await _stage.get_tree().process_frame
		if not _alive(run,live):
			return false
		var now := Time.get_ticks_msec()
		if not _paused:
			elapsed += now - previous
		previous = now
		if instant or elapsed >= total:
			_render_motion(slots,order,total)
			return true
		_render_motion(slots,order,elapsed)
	return false


func _hold(run: int, duration: int, live: Callable, inputs: Callable) -> String:
	var entry_flags = _fast_flags(_sample(inputs))
	if entry_flags == null:
		return ""
	_note("hold",3240,{"duration_ms":duration,"strict_greater":true})
	if bool(entry_flags):
		return "original_mode"
	var elapsed := 0
	var previous := Time.get_ticks_msec()
	while _alive(run,live):
		await _stage.get_tree().process_frame
		if not _alive(run,live):
			return ""
		var now := Time.get_ticks_msec()
		if not _paused:
			elapsed += now - previous
			var sample := _sample(inputs)
			if elapsed > duration:
				return "clock"
			if _edge_active(sample):
				return "H552"
			if sample.get("modifier_skip") == true:
				return "H539_H566"
		previous = now
	return ""


func _note(phase: String, pc: int, extras := {}) -> void:
	_phase = phase
	_trace.append({"event":phase,"pc":pc,"ticks_ms":Time.get_ticks_msec()}.merged(extras))

