extends RefCounted

const Eye := preload("res://formal/prelude_long_eye.gd")
const Routes := preload("res://formal/prelude_chapter_routes.gd")
const StageHandoff := preload("res://formal/prelude_chapter_stage_handoff.gd")

# Each complete tail retains H50, the caller's G183[0] write, H1, and the
# lexical RET. The four original spans use the same instruction widths.
const TAILS := {
	"02_01a.sob": [4264, "87211cf85b391b1aac400af5e69b1ae85fd37cb3f39ac9504aa61cff54cd3cb9"],
	"02_02a.sob": [59416, "1415ae14b500b7dd80b31ff2cf6dd89011afcd335540d185dd3538d62e81a78f"],
	"03_01a.sob": [4908, "1d8465edd2ebfe8a8501d1754044125746ecfd58cff60a09a741eb0cb48aaa32"],
	"03_02b.sob": [71160, "27ec1a3adb2d03583407ce5a415eee2d622ff2870b8f21b9ba566ba2ea512ff5"],
}

var _eye := Eye.new()
var _parents := {}
var _parts := {}
var _catalog: RefCounted
var _edge := {}
var _parent_input := {}
var _gate := {}
var _child_return := {}
var _prepare_args := {}


func configure(root: String, catalog: RefCounted) -> bool:
	_catalog = catalog
	_parents.clear()
	_parts.clear()
	clear_state()
	if not _eye.configure(root, _object_path):
		return false
	var doc = JSON.parse_string(FileAccess.get_file_as_string(root.path_join(Eye.CONTRACT)))
	if not doc is Dictionary or FileAccess.get_sha256(root.path_join(Eye.CONTRACT)) != Eye.CONTRACT_SHA:
		return false
	_parents = doc.parents
	for child: Dictionary in doc.children.values():
		for slot: Dictionary in child.slots.values():
			_parts[slot.sha256] = {"bytes": doc.objects[slot.sha256].bytes, "size": slot.geometry.native_size}
	return true


func _object_path(sha: String) -> String:
	var part: Dictionary = _parts.get(sha, {})
	if part.is_empty() or _catalog == null:
		return ""
	var actual: Dictionary = _catalog.verified_source_picture_part(
		"objects/%s/%s.png" % [sha.left(2), sha], sha, part.bytes, part.size)
	return actual.get("path", "")


func input_edge(epoch: String, visit: String) -> void:
	_edge = {"epoch": epoch, "visit_id": visit, "device_frame": Engine.get_process_frames()}


func _sample_edge(context: Dictionary) -> Dictionary:
	var frame := Engine.get_process_frames()
	var present: bool = (_edge.get("epoch") == context.epoch and _edge.get("visit_id") == context.visit_id
		and _edge.get("device_frame") == frame)
	return {"epoch": context.epoch, "visit_id": context.visit_id,
		"device_frame": frame, "just_pressed": present}


func set_paused(value: bool) -> void:
	_eye.set_paused(value)
	if value:
		_edge.clear()


func clear_state() -> void:
	_edge.clear()
	_parent_input.clear()
	_gate.clear()
	_child_return.clear()
	_prepare_args.clear()


func release() -> void:
	_eye.release()
	clear_state()


func handles(context: Dictionary) -> bool:
	var p: Dictionary = _parents.get(context.scene, {})
	if p.is_empty():
		return false
	var pc: int = context.pc
	var prepare_pc: int = int(p.prepare.pc)
	return (p.blocks.has(str(pc)) or pc in [int(p.cancel.pc), int(p.gate.pc), int(p.call.pc)]
		or pc - prepare_pc in [0, 16, 24, 36, 52, 64])


func dispatch(host, context: Dictionary, step: Dictionary, generation: int) -> bool:
	if host._frames.size() != 2 or not host._shell._live(step, context, "reached"):
		return _hold(host, context, "未收到这一原位的章父帧。")
	var frame: Dictionary = host._frames.back()
	var parent: Dictionary = _parents[context.scene]
	var pc: int = context.pc
	if _eye.reads_parent_input(context, frame, host._chapter_routes):
		_parent_input = _sample_edge(context)
		host._record("chapter_eye_input", context.scene, pc, _parent_input)
		return _advance(host, context, step, pc + 16)
	if pc == parent.gate.pc:
		var gate := _eye.plan_parent(step, context, frame, host._flags, _parent_input, host._chapter_routes)
		if gate.is_empty():
			return _hold(host, context, "原分歧缺少本次 H552 输入和原状态。")
		var case_id := "nonzero" if gate.play else "zero"
		var target: Dictionary = host._shell.store.next_reference(host._shell.document, step.id, case_id)
		if not _next_pc(host, context, target, gate.target_pc):
			return _hold(host, context, "原眼幕分歧的后继不一致。")
		_gate = gate
		host._record("chapter_eye_gate", context.scene, pc, gate.duplicate(true))
		return host._advance(context, {"case_id": case_id, "source_result": 1 if gate.play else 0})
	if pc == parent.call.pc:
		return await _call_child(host, context, step, frame, parent, generation)
	if pc >= parent.prepare.pc:
		return _tail_step(host, context, step, frame, parent)
	var block := _eye.parent_block(context, frame, host._previous_chapter_call, _gate,
		_child_return, host._chapter_routes)
	if block.is_empty():
		return _hold(host, context, "原操作数、实际任务退役或子返回票未通过。")
	if block.kind == "write":
		frame["route_state"] = block.write.value
	elif block.kind == "prepare_args":
		_prepare_args = {"frame_id": frame.id, "visit_id": context.visit_id, "next_scene": block.next_scene}
	elif block.kind == "cleanup":
		_eye.release()
	host._record("chapter_eye_operand", context.scene, pc, block)
	return _advance(host, context, step, block.next_pc)


func _call_child(host, context: Dictionary, step: Dictionary, frame: Dictionary,
		parent: Dictionary, generation: int) -> bool:
	if frame.get("route_state") != int(parent.mode):
		return _hold(host, context, "原 G183[0] 没有写到活动的章父帧。")
	var child: Dictionary = host._frame("H0", parent.child, int(parent.call.pc), int(parent.resume.pc), 4)
	var lease := _eye.bind_call(context, frame, child, _gate, host._chapter_routes)
	if lease.is_empty():
		return _hold(host, context, "原 H0 子场或返回位未通过。")
	host._frames.append(child)
	host._record("chapter_eye_call", context.scene, context.pc, lease)
	var same_child := func() -> bool:
		return (is_instance_valid(host) and host._active and host._generation == generation
			and host._held_context == context and host._frames.size() == 3 and host._frames.back() == child)
	var input := func() -> Dictionary:
		return {"G177": host._flags.get("177"), "G185": host._flags.get("185"), "G186": host._flags.get("186"),
			"h552": _sample_edge(context), "modifier_skip": false, "h8_0_0": false}
	var receipt := await _eye.play(lease, host._stage, same_child, input, _commit_black.bind(host))
	if not same_child.call():
		return false
	if receipt.get("ok") != true or receipt.get("lease") != lease:
		return _hold(host, context, str(receipt.get("reason", "原眼幕未交还同一子帧。")))
	host._frames.pop_back()
	_child_return = receipt
	host._record("chapter_eye_ret", lease.child, lease.ret_pc, receipt.duplicate(true))
	return _advance(host, context, step, lease.return_pc)


func _commit_black(host) -> bool:
	var stage: Control = host._stage
	if not StageHandoff.stage_is_idle(stage):
		return false
	for index in range(2):
		stage.pages[index] = {"background": {"solid": 0}, "actors": {}}
		if "actor_page_known" in stage:
			stage.actor_page_known[index] = true
		stage.rerender(index)
	stage._show_front()
	var frame: Dictionary = stage.snapshot()
	return frame.front == {"background": {"solid": 0}, "actors": {}} and frame.spare == frame.front


func _tail_step(host, context: Dictionary, step: Dictionary, frame: Dictionary, parent: Dictionary) -> bool:
	var tail := _tail(host, context, parent)
	if tail.is_empty() or _prepare_args.get("frame_id") != frame.id or _prepare_args.get("visit_id") != context.visit_id:
		return _hold(host, context, "原具名接续仍缺同章原操作数。")
	var offset: int = int(context.pc) - int(parent.prepare.pc)
	var next_offset: int = {0: 16, 16: 24, 24: 36, 36: 52, 52: 64, 64: 96}[offset]
	if Routes.code_sha(tail.bytes, context.pc, int(parent.prepare.pc) + next_offset) != context.raw_sha256:
		# The 03 compiler exposes the first instruction as well as the source span.
		if Routes.code_sha(tail.bytes, context.pc, int(context.pc) + (8 if offset == 16 else 12)) != context.raw_sha256:
			return _hold(host, context, "原具名接续的指令摘要不一致。")
	if offset == 0:
		var event: Dictionary = step.get("args", {}).get("source_event", {})
		var args: Array = event.get("stack_top_first", [])
		var state: Dictionary = host._finish.retirement_state()
		if (args.size() != 2 or args[0].get("value") != tail.name or host._audio.bgm_track != 0
				or not host._prepared_handoff.is_empty()
				or not host._named_stage_can_continue(state, context.scene, _prepare_args.next_scene, false, false)):
			return _hold(host, context, "原 H50 故事目标或实际图面、音频尚未就绪。")
		host._flags["89"] = tail.name
		host._prepared_handoff = {"frame_id": frame.id, "visit_id": context.visit_id,
			"target": _prepare_args.next_scene, "name": tail.name, "at_pc": context.pc,
			"dispatch_pc": int(parent.prepare.pc) + 96, "scene": context.scene}
		host._record("named_prepare", context.scene, context.pc, host._prepared_handoff.duplicate(true))
	elif offset == 52:
		if host._prepared_handoff.get("frame_id") != frame.id:
			return _hold(host, context, "写 G183[0] 时实际父帧已失效。")
		frame["route_state"] = 0
		host._prepared_handoff["write_pc"] = context.pc
		host._record("named_parent_state", context.scene, context.pc, {"source_global": 183, "value": 0, "frame_id": frame.id})
	else:
		host._record("chapter_eye_tail_operand", context.scene, context.pc, {"next_pc": int(parent.prepare.pc) + next_offset})
	return _advance(host, context, step, int(parent.prepare.pc) + next_offset)


func named_handoff(host, step: Dictionary, context: Dictionary, frame: Dictionary) -> Dictionary:
	var parent: Dictionary = _parents.get(context.scene, {})
	var tail := _tail(host, context, parent)
	if tail.is_empty() or not Routes.owns_chapter(frame, context) or int(context.pc) != int(parent.prepare.pc) + 96:
		return {}
	var event: Dictionary = step.get("args", {}).get("source_event", {})
	var callee: Dictionary = event.get("callee", {})
	if callee.get("family") != "H" or callee.get("value") != 1:
		return {}
	var profile: Dictionary = host._shell.scene_index.get(parent.next_scene, {})
	var target_sha: String = profile.get("source_sha256", "")
	var incoming: PackedByteArray = host._chapter_routes.source_bytes(parent.next_scene, target_sha)
	if incoming.is_empty() or Routes.code_sha(tail.bytes, context.pc, int(context.pc) + 16) != context.raw_sha256:
		return {}
	var target := {}
	for candidate: Dictionary in step.get("candidates", []):
		if candidate.get("source") == "Prelude" and candidate.get("scene") == parent.next_scene:
			if not target.is_empty() or candidate.get("step") not in ["pc:0", "prelude:%s:pc:0" % parent.next_scene]:
				return {}
			target = candidate
	if target.is_empty():
		return {}
	return {"target": target, "name": tail.name, "tail": {
		"target_source_sha256": target_sha, "RET_on_return_pc": int(context.pc) + 24,
		"source_G183_derived_write_pc": int(parent.prepare.pc) + 52}}


func _tail(host, context: Dictionary, parent: Dictionary) -> Dictionary:
	var spec: Array = TAILS.get(context.scene, [])
	if spec.is_empty() or parent.is_empty() or parent.prepare.pc != spec[0]:
		return {}
	var source: PackedByteArray = host._chapter_routes.source_bytes(context.scene, context.source_sha256)
	if Routes.code_sha(source, int(spec[0]) - 40, int(spec[0]) + 124) != spec[1]:
		return {}
	return {"bytes": source, "name": str(parent.next_scene).trim_suffix(".sob").to_upper()}


func _advance(host, context: Dictionary, step: Dictionary, pc: int) -> bool:
	var fields := {}
	var next: Dictionary
	if step.kind == "dispatch" and step.get("candidates", []).size() == 1:
		next = step.candidates[0]
		fields = {"target": next}
	elif step.kind == "action":
		next = host._shell.store.next_reference(host._shell.document, step.id)
	if not _next_pc(host, context, next, pc):
		return _hold(host, context, "原眼幕当前步的同场后继不一致。")
	return host._advance(context, fields)


func _next_pc(host, context: Dictionary, next: Dictionary, pc: int) -> bool:
	if next.get("source") != "Prelude" or next.get("scene") != context.scene:
		return false
	return host._shell._origin(host._shell.steps.get(next.get("step"), {})).get("pc") == pc


func _hold(host, context: Dictionary, reason: String) -> bool:
	host._hold(context.scene, context.pc, reason)
	return false
