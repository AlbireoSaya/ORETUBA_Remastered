extends SceneTree
## Simulate a restricted interval using an ordinary line. No saved profile,
## voice assets or mature source material are required.
const History := preload("res://formal/navigation_history.gd")
const Navigation := preload("res://formal/navigation.gd")
const Manuscript := preload("res://formal/manuscript.gd")
const REF := {"source": "OT", "scene": "s01_01a.sob", "step": "line-17"}
const NODE := "OT:s01_01a.sob"
const HIDDEN := {"text": "全年龄模式下隐藏此句。", "speaker": "", "can_jump": false}

var _nav := Navigation.new()
var _restricted := true
var _checks := 0


func _initialize() -> void:
	_run.call_deferred()


func _history() -> History:
	var h := History.new()
	h.catalog_ready = true
	h.epoch = "run"
	h._nodes[NODE] = true
	h._display_members[NODE] = true
	return h


func _locked(ref: Dictionary) -> bool:
	_checks += 1
	return _restricted and (ref == REF or ref.get("source") == "Prelude")


func _run() -> void:
	root.add_child(_nav)
	_nav.bind_age_mode(Callable(), _locked)
	var ok := _check_formal() and _check_prelude()
	_nav.free()
	if ok:
		print("PASS age gate before manuscript access, formal and Prelude actions, stale IDs and live mode changes")
	else:
		printerr("FAIL log restriction or recovery")
	quit(0 if ok else 1)


func _check_formal() -> bool:
	var h := _history()
	var line := Manuscript.lookup(REF)
	if line.is_empty():
		return false
	var item := {"reference": REF, "text": line.text, "speaker": line.speaker, "visit_id": "v"}
	var bookmark := {"runtime": {"epoch": "run", "visit_id": "v", "reference": REF,
		"event": {"kind": "line", "text": line.text}}, "presentation": {}}
	if not h.note_line("run", item, bookmark):
		return false
	for id in [h.log_row_id(0), "legacy", JSON.stringify(["run", "v", NODE, "line-999"])]:
		var saved := h.export_history()
		saved.rows[0].id = id
		_nav._history = _history()
		if not _nav._history.import_history(saved):
			return false
		_restricted = true
		Manuscript.last_error = "not queried"
		if _nav._age_log_row(0, false) != HIDDEN or Manuscript.last_error != "not queried":
			return false
		_checks = 0
		if not _nav._age_log_blocked(id, false) or not _nav._log_voice_descriptor(id).is_empty() or _checks != 2:
			return false
		_nav._choose_line(id)
		if _nav.has_confirmation() or not _nav._history._pending.is_empty():
			return false
		_restricted = false
		if _nav._age_log_row(0, false).get("id") != id or _nav._age_log_blocked(id, false):
			return false
		_nav.open_log()
		_nav._choose_line(id)
		if not _nav.has_confirmation():
			return false
		_restricted = true
		# A change between the click and confirmation must also be checked
		# if an old dialog is still present before the UI refresh.
		_nav._confirm_jump()
		if _nav.has_confirmation() or _nav._restoring:
			return false
		_nav.age_mode_changed()
		if _nav.has_confirmation() or _nav._age_log_row(0, false) != HIDDEN:
			return false
		_nav.close()
	return _nav._age_log_row(-1, false).is_empty() and _nav._age_log_blocked("absent", false)


func _check_prelude() -> bool:
	var h := _nav._history
	if not h._prelude_log.note({"scene": "intro", "step": "1"},
			{"epoch": "run", "visit_id": "v", "text": "sample"}, ""):
		return false
	var id: String = h._prelude_log.entry(0).id
	if not h.has_prelude_line(id) or not _nav._age_log_blocked(id, true) or _nav._age_log_row(0, true) != HIDDEN:
		return false
	# The read-only gallery can ask for Prelude voice while the formal
	# provider is active. Choose the archive by membership.
	_checks = 0
	if not _nav._log_voice_descriptor(id).is_empty() or _checks != 1:
		return false
	_restricted = false
	return not _nav._age_log_blocked(id, true) and not h.has_prelude_line(h.log_row_id(0))
