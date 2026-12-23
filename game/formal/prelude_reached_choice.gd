extends RefCounted
## Session-only custody of a real Prelude H484 wait and its two physical pages.

const AudioStage := preload("res://formal/prelude_chapter_bookmark.gd")
const ChoiceBridge := preload("res://formal/prelude_chapter_choice_bridge.gd")
const Domain := preload("res://formal/progress_domain.gd")
const Shell := preload("res://prelude_full_flow_shell.gd")

var _reached := {}
var _path: Array[String] = []
var _position := -1
var _last_operation := ""


func clear() -> void:
	_reached.clear()
	_path.clear()
	_position = -1
	_last_operation = ""


func capture(host) -> Dictionary:
	if not host._active or not host._product_chapters or not host._page.is_empty() or host._progress_mode != Domain.active_mode():
		return {}
	var context: Dictionary = host._chapter_choices.reached_context(host)
	if context.is_empty():
		return {}
	if context.operation_id == _last_operation:
		return _reached[_path[_position]].mark.duplicate(true)
	var following := _position + 1
	if following < _path.size() and _reached[_path[following]].mark.reference == host._cursor:
		# Playing the same answer can naturally reach the existing next menu.
		# Keep its original snapshot and accepted answer with its existing lease.
		_position = following
		_last_operation = context.operation_id
		return _reached[_path[_position]].mark.duplicate(true)
	var state: Dictionary = host._finish.retirement_state()
	if state.is_empty() or state.quake or state.audio_body_owned or state.audio_pending:
		return {}
	var stage: Control = host._stage
	var cross: Dictionary = stage.transition.duplicate(true)
	if not cross.is_empty() and not _valid_cross(stage, cross, stage.clock_ms, stage.front, stage.last_pc):
		return {}
	var picture := AudioStage.capture_stage(stage)
	var sound := AudioStage.capture_audio(host._audio)
	if picture.is_empty() or sound.is_empty():
		return {}
	var fade := {}
	if not state.audio_fades.is_empty():
		var pc: int = host._chapter_choices.reached_prepare_pc(host._frames.back())
		if pc < 0 or host._named_loop_fade(context, pc, state).is_empty():
			return {}
		fade = host._audio.fades["8"].duplicate(true)
		if not _valid_loop_fade(fade, sound.tracks.get("8", {})):
			return {}
	var lease := Crypto.new().generate_random_bytes(16).hex_encode()
	if lease.is_empty():
		return {}
	var mark := {"reference": host._cursor.duplicate(true), "epoch": host._epoch, "lease": lease}
	_reached[lease] = {"mark": mark, "answer": "", "context": context, "frames": host._frames.duplicate(true),
		"section": host._section, "stage": picture, "sound": sound, "cross": cross, "fade": fade,
		"dialogue_visible": host._dialogue.visible, "dialogue_alpha": host._dialogue.modulate.a,
		"message": host._message.text, "visible_characters": host._message.visible_characters}
	_path.append(lease)
	_position = _path.size() - 1
	_last_operation = context.operation_id
	return mark.duplicate(true)


func prepare(host, mark: Dictionary) -> Dictionary:
	if (not host._active or not host._product_chapters or host._progress_mode != Domain.active_mode()
			or mark.get("epoch") != host._epoch or not mark.get("lease") is String or host._frames.size() != 2
			or (host._page.is_empty() and host._chapter_choices.reached_context(host).is_empty())):
		return {}
	var saved: Dictionary = _reached.get(mark.lease, {})
	if saved.is_empty() or saved.mark != mark:
		return {}
	var shell := Shell.new()
	var old_shell: Shell = host._shell
	var reference: Dictionary = mark.reference
	if (not shell.configure(old_shell.base, old_shell._configured_registry_path, old_shell.receipt_verifier)
			or shell.register(reference.scene).get("ok") != true):
		return {}
	var step: Dictionary = shell.steps.get(reference.step, {})
	if step.get("kind") != "choice":
		return {}
	var original: Dictionary = shell._origin(step)
	var context: Dictionary = saved.context.duplicate(true)
	if (original.get("pc") != context.pc or original.get("raw_sha256") != context.raw_sha256
			or shell.scene_index[reference.scene].source_sha256 != context.source_sha256):
		return {}
	var visit: String = "%s/%d" % [host._epoch, host._visit_number + 1]
	var operation: String = "%s/%d" % [host._epoch, host._seq + 1]
	var frames: Array[Dictionary] = saved.frames.duplicate(true)
	for frame: Dictionary in frames:
		frame["visit_id"] = visit
	context["visit_id"] = visit
	context["operation_id"] = operation
	context["H8_6_0_enabled"] = host._actual_effects_enabled
	context.source_reach.merge({"visit_id": visit, "operation_id": operation}, true)
	if context.has("source_entry"):
		context.source_entry["visit_id"] = visit
	var bridge := ChoiceBridge.new()
	if not bridge.configure(host._chapter_root.path_join("prelude-long-choice"), host._chapter_routes):
		return {}
	var flags: Dictionary = context.flags.duplicate(true)
	var menu := bridge.prepare_reached_menu(step, context, frames.back(), flags, host._chapter_routes)
	if menu.is_empty():
		return {}
	var stage := shell.new_candidate_stage()
	if not is_instance_valid(stage):
		return {}
	var picture: Dictionary = saved.stage
	if not AudioStage.valid_wire(picture, saved.sound, stage):
		stage.free()
		return {}
	var pages := AudioStage.prepare_stage(picture, host._pictures, context)
	var sound := AudioStage.prepare_audio(saved.sound, host._audio)
	if pages.is_empty() or sound.is_empty():
		stage.free()
		return {}
	stage.hide()
	stage.process_mode = Node.PROCESS_MODE_DISABLED
	var canvas: CanvasLayer = host._canvas
	canvas.add_child(stage)
	stage.position = host._stage.position
	stage.size = host._stage.size
	if (not AudioStage.apply_stage(picture, pages, stage)
			or not _apply_cross(stage, saved.cross)):
		stage.free()
		return {}
	return {"stage": stage, "shell": shell, "sound": sound, "context": context, "frames": frames,
		"flags": flags, "bridge": bridge, "menu": menu, "saved": saved}


func reopen(lease: String, operation: String) -> void:
	_position = _path.find(lease)
	_last_operation = operation


func note_answer(operation: String, option: String) -> void:
	if _position < 0 or _last_operation != operation:
		return
	var saved: Dictionary = _reached[_path[_position]]
	if not saved.answer.is_empty() and saved.answer != option:
		for lease: String in _path.slice(_position + 1):
			_reached.erase(lease)
		_path.resize(_position + 1)
	saved.answer = option


static func _valid_cross(stage: Control, cross: Dictionary, clock: float, front: int, last_pc: int) -> bool:
	var row: Dictionary = stage.rows.get(last_pc, {})
	var args: Dictionary = row.get("args", {})
	var start: Variant = cross.get("start")
	return (cross.size() == 7 and cross.get("kind") == "cross" and args.get("transition") == "cross"
		and cross.get("duration_ms", 0) > 0 and cross.duration_ms == args.get("duration_ms")
		and cross.get("new") == front and cross.get("old") == 1 - front
		and cross.get("direction") == 2 and cross.get("from_center") == false
		and start is float and is_finite(start) and start <= clock and clock < start + cross.duration_ms)


static func _valid_loop_fade(fade: Dictionary, track: Dictionary) -> bool:
	if (not fade.get("ms") is int or fade.ms <= 0 or not fade.get("elapsed_ms") is float
			or not is_finite(fade.elapsed_ms) or fade.elapsed_ms < 0.0 or fade.elapsed_ms >= fade.ms
			or fade.get("target") != -100.0 or not fade.get("initial_db") is float or not is_finite(fade.initial_db)
			or not fade.get("restore") is float or not is_finite(fade.restore)
			or track.get("loop") != true or track.get("playing") != true
			or track.get("sha256") != fade.source.stream_sha256):
		return false
	return is_equal_approx(float(track.gain), lerpf(fade.initial_db, fade.target, fade.elapsed_ms / fade.ms))


static func _apply_cross(stage: Control, cross: Dictionary) -> bool:
	if cross.is_empty():
		return true
	if not _valid_cross(stage, cross, stage.clock_ms, stage.front, stage.last_pc):
		return false
	stage.front = cross.old
	stage._start_transition(cross.duration_ms, "cross")
	stage.transition["start"] = cross.start
	stage._update_transition()
	return stage.transition == cross
