extends SceneTree
## Isolate the optional compiled first chapter without a scene, player or saves.
const Chapter := preload("res://formal/ot_chapter01_session.gd")
const REF := {"source": "OT", "scene": Chapter.SCENE, "step": "line"}
const ID := {"epoch": "run", "visit_id": "visit", "step": "line"}
const READY := {"native_ready": true, "glyph_ready": true, "chapter_wait_pc": 50}
var _chapter := Chapter.new()
var _checks := 0
var _errors := 0


func _initialize() -> void:
	_chapter._lines = {42: {"id": "line", "text_operand_pc": 44, "wait_pc": 50, "voice_use_id": null}}
	_chapter._line_steps = {"line": 42}
	_chapter._next_line_pc = {42: 60}
	_check_receipts()
	_check_restore()
	_check_prompt()
	print("Chapter line and prompt checks ", _checks, " errors ", _errors)
	quit(0 if _errors == 0 else 1)


func _check(ok: bool, label: String) -> void:
	_checks += 1
	if not ok:
		printerr("FAIL chapter ", label)
		_errors += 1


func _state() -> Dictionary:
	var frame := _chapter._frame("run", "visit", 42)
	var state := {"profile": {}, "ot": {"chapter01": frame, "flags": {"844": 1, "905": 0}}}
	_chapter._latch_read_state(state, frame, 42)
	return state


func _check_receipts() -> void:
	var auto := ID.merged(READY).merged({"timing_ready": true, "voice_idle": true, "kind": "auto"})
	var reveal := ID.merged(READY).merged({"kind": "revealed"})
	var state := _state()
	var event := ID.merged(_chapter.line_fields(REF.step, state))
	var before := var_to_bytes(state)
	for field: String in auto:
		for invalid in [null, [1], {}, 0, "wrong"]:
			var retry := auto.duplicate()
			retry[field] = invalid
			_check(not _chapter.advance_line(state, event, retry) and var_to_bytes(state) == before, field)
	for kind in ["auto", "skip", "confirm", "unrelated", null]:
		var request := reveal.merged({"kind": kind}, true)
		_check(not _chapter.note_reveal(state, event, request) and var_to_bytes(state) == before, "reveal kind")
	_check(_chapter.note_reveal(state, event, reveal) and state.profile[Chapter.READ_PROFILE].line, "valid retry")
	_check(state.ot.chapter01.line_runtime.terminal_revealed and not state.ot.chapter01.line_runtime.cached_read,
			"latched read status")
	for kind in ["confirm", "skip", "auto"]:
		var fresh := _state()
		var receipt := auto.merged({"kind": kind, "chapter_wait_pc": 50.0}, true)
		_check(_chapter.advance_line(fresh, event, receipt), "accepted " + kind)
		_check(fresh.ot.chapter01.pc == 60 and fresh.ot.chapter01.trace == [50], "cursor " + kind)
		_check(fresh.profile.has(Chapter.READ_PROFILE) == (kind != "skip"), "read " + kind)
		_check(not _chapter.advance_line(fresh, event, receipt), "duplicate " + kind)
	event.ot_chapter_line.skip_allowed = false
	_check(not _chapter.advance_line(state, event, auto.merged({"kind": "skip"}, true)), "skip lock")
	state.ot.flags["844"] = 0
	_check(not _chapter.advance_line(state, event, auto), "auto off")


func _check_restore() -> void:
	var state := _state()
	var event := ID.merged(_chapter.line_fields(REF.step, state))
	var receipt := ID.merged(READY).merged({"kind": "revealed"})
	_check(_chapter.valid_line_snapshot(state, REF, event, "run", "visit"), "snapshot")
	for field in ["contract", "epoch", "visit_id", "pc", "trace", "line_runtime"]:
		var broken := state.duplicate(true)
		broken.ot.chapter01[field] = 0
		_check(not _chapter.valid_line_snapshot(broken, REF, event, "run", "visit") \
				and not _chapter.note_reveal(broken, event, receipt), "snapshot " + field)
	for field in ["submit_pc", "operand_pc", "wait_pc"]:
		var wrong := event.duplicate(true)
		wrong.ot_chapter_line[field] = "42"
		_check(not _chapter.valid_line_snapshot(state, REF, wrong, "run", "visit") \
				and not _chapter.note_reveal(state, wrong, receipt), "anchor " + field)
	var legacy := {"profile": {Chapter.READ_PROFILE: []}, "ot": {"flags": state.ot.flags}}
	var old := ID.duplicate()
	_check(_chapter.valid_line_snapshot(legacy, REF, old, "run", "visit"), "legacy")
	_chapter.restore_line(legacy, REF, old, "run", "visit")
	_check(not old.ot_chapter_line.was_read and _chapter.note_reveal(legacy, old, receipt), "legacy restore")


func _check_prompt() -> void:
	var parent := {"stack_frame_id": "p", "epoch": "run"}
	var flags := {"369": 1, "370": 0, "786": 0, "806": 1, "905": 0}
	var state := {"ot": {"flags": flags, "parent": parent}}
	var plan := _chapter.next(state, "run", "visit")
	_check(plan.get("kind") == "action", "prompt created")
	var frame: Dictionary = state.ot.chapter01
	var action: Dictionary = plan.action
	var valid := {"status": "complete", "input_origin": "control", "ui_action": 1}
	var before := var_to_bytes(state)
	for field: String in valid:
		var invalid := valid.duplicate()
		invalid[field] = []
		_check(not _chapter.complete(state, action, invalid).is_empty() and var_to_bytes(state) == before, field)
	_check(_chapter.complete(state, action, valid).is_empty() and not frame.has("child") and frame.pc == 396,
			"prompt retry")
