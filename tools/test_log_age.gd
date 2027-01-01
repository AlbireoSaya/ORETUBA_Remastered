extends SceneTree
## Simulate a restricted interval using an ordinary line. No saved profile,
## voice assets or mature source material are required.
const History := preload("res://formal/navigation_history.gd")
const Navigation := preload("res://formal/navigation.gd")
const Reader := preload("res://formal/ui/h12_reader.gd")
const Manuscript := preload("res://formal/manuscript.gd")
const REF := {"source": "OT", "scene": "s01_01a.sob", "step": "line-17"}
const NODE := "OT:s01_01a.sob"
const HIDDEN := {"text": "全年龄模式下隐藏此句。", "speaker": "", "can_jump": false}

var _nav := Navigation.new()
var _restricted := true
var _checks := 0


class ReaderHost:
	var _navigation: Navigation

	func _reference(state: Dictionary) -> Dictionary:
		return state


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
	var ok := _check_formal() and _check_prelude() and _check_reader() and _check_child_titles()
	_nav.free()
	if ok:
		print("PASS age gates, stale log IDs, live mode changes and read state after switching histories")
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
		if _nav._age_log_row(0, false) != HIDDEN or _nav._age_log_row(0, false, true) != HIDDEN \
				or Manuscript.last_error != "not queried":
			return false
		_checks = 0
		if not _nav._age_log_blocked(id, false) or not _nav._log_voice_descriptor(id).is_empty() or _checks != 2:
			return false
		_nav._choose_line(id)
		if _nav.has_confirmation() or not _nav._history._pending.is_empty():
			return false
		_restricted = false
		var shown := _nav._age_log_row(0, false)
		if shown.get("id") != id or _nav._age_log_blocked(id, false) \
				or _nav._age_log_row(0, false, true) != {"id": id, "favorite_key": shown.favorite_key, "speaker": shown.speaker}:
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
	if not h.has_prelude_line(id) or not _nav._age_log_blocked(id, true) \
			or _nav._age_log_row(0, true) != HIDDEN or _nav._age_log_row(0, true, true) != HIDDEN:
		return false
	# The read-only gallery can ask for Prelude voice while the formal
	# provider is active. Choose the archive by membership.
	_checks = 0
	if not _nav._log_voice_descriptor(id).is_empty() or _checks != 1:
		return false
	_restricted = false
	return not _nav._age_log_blocked(id, true) and not h.has_prelude_line(h.log_row_id(0))


func _check_child_titles() -> bool:
	# Use an ordinary line and a synthetic call frame. Only a verified
	# visit at the exact parent return address has a chapter title.
	var ref := {"source": "OTA", "scene": "31_1", "step": "line-2"}
	var node := "OTA:31_1"
	var line := Manuscript.lookup(ref)
	if line.is_empty():
		return false
	var chapters := History.Chapters.new()
	chapters.chapters["OTA:parent"] = {"title": "sample", "page": "p"}
	chapters.ordinary_children[node] = {"story_parent": "OTA:parent", "parent_page": "p", "callee_scene": ref.scene,
		"caller_scene": "parent", "call": {"parent_resume_pc": 128}, "parent_resume_record_sha256": "known"}
	var live := _history()
	live._chapter_directory = chapters
	live._nodes[node] = true
	for i in 5:
		var visit := str(i)
		var frame := {"native_graph": true, "epoch": "run", "callee": ref.scene, "callee_visit": visit,
			"caller": "parent", "caller_visit": "start", "resume_record_sha256": "known",
			"resume": {"source": "OTA", "scene": "parent", "original_offset": 128}}
		var local := {"mode": "ordinary", "epoch": "run", "subcalls": [frame]}
		match i:
			1: frame.callee_visit = "older"
			2: local.gallery_frame = true
			3: frame.resume.original_offset = 0
		var state := {"side": {"OTA": local}, "profile": {"unrelated": [1, 2]}}
		var typed: Dictionary[String, Variant] = {}
		typed.assign(state)
		var event := {"kind": "line", "speaker": line.speaker, "text": line.text, "reference": ref, "visit_id": visit}
		var runtime := {"epoch": "run", "reference": ref, "visit_id": visit, "event": event,
			"state": typed if i == 4 else state}
		if not live.note_line("run", event, {"runtime": runtime, "presentation": {"stage": {"item": 2}}}):
			return false
	var loaded := _history()
	loaded._nodes[node] = true
	loaded._chapter_directory = chapters
	if not loaded.import_history(live.export_history(true)):
		return false
	for h: History in [live, loaded]:
		for i in 5:
			if h.log_entry(i, true, func(_ref): return true) != {"age_locked": true} \
					or h.log_entry(i).get("title") != ("sample" if i == 0 or i == 4 else ""):
				return false
			var jump := h.read_confirmed_line_bookmark(h.log_row_id(i))
			if jump.is_empty() or jump.runtime.state.profile.unrelated != [1, 2] or jump.presentation.stage.item != 2:
				return false
	return true


func _check_reader() -> bool:
	var reader := Reader.new()
	reader.host = ReaderHost.new()
	reader.host._navigation = _nav
	reader.reading_note.attach(_nav)
	# Two histories with the same mode, length and final ID can still
	# disagree on earlier steps. A UI cache must not cross this boundary.
	for step in ["a", "b"]:
		_nav._history = _history()
		for key in [step, "last"]:
			var ref := REF.merged({"step": key}, true)
			var bookmark := {"runtime": {"reference": ref, "event": {"kind": "line", "text": "test"}},
				"presentation": {}}
			if not _nav._history.note_line("run", {"reference": ref, "text": "test", "visit_id": "v"}, bookmark):
				return false
		for key in ["a", "b", "last"]:
			if reader._already_logged(REF.merged({"step": key}, true)) != (key == step or key == "last"):
				return false
	# A stale Prelude transcript alone must not authorize skipping. A
	# later visit with text confirmed by the manuscript should count.
	var scene := "02_01a.sob"
	var steps := Manuscript._steps("Prelude", scene)
	for step: String in steps:
		var line := Manuscript.line("Prelude", scene, step)
		if line.is_empty() or line.text.is_empty():
			continue
		var ref := {"source": "Prelude", "scene": scene, "step": step}
		var view := {"epoch": "run", "visit_id": "v", "text": line.text + "!", "speaker": line.speaker}
		if not _nav._history._prelude_log.note(ref, view, "") or reader._already_logged(ref) \
				or not _nav._age_log_row(0, true, true).is_empty():
			return false
		view.visit_id = "again"
		view.text = line.text
		if not _nav._history._prelude_log.note(ref, view, "") or not reader._already_logged(ref):
			return false
		var shown := _nav._age_log_row(1, true)
		return shown.has("id") and _nav._age_log_row(1, true, true) == \
			{"id": shown.id, "favorite_key": shown.favorite_key, "speaker": shown.speaker}
	return false
