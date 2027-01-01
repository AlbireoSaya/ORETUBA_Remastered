extends SceneTree
## Synthetic history only. No writes to player progress or preference files.
const History := preload("res://formal/navigation_history.gd")
const Prelude := preload("res://formal/prelude_read_log.gd")
const Internal := preload("res://formal/prelude_internal_read.gd")
const FIRST := "OT:first"
const OTHER := "OT:other"
const PRELUDE := "Prelude:intro"


func _initialize() -> void:
	if not _check_history() or not _check_prelude() or not _check_np() \
			or not _check_bookmark_ownership() or not _check_prelude_ownership():
		printerr("FAIL chapter lookup in live, compact or merged history")
		quit(1)
		return
	print("PASS history re-reads, old archives, merges, duplicate IDs, Prelude compaction, NP epochs and isolated bookmarks")
	if "--stress-history-lookup" in OS.get_cmdline_user_args() and not _stress_lookup():
		printerr("FAIL long history lookup")
		quit(1)
		return
	quit(0)


func _history() -> History:
	var history := History.new()
	history.catalog_ready = true
	history.epoch = "run"
	history._nodes = {FIRST: true, OTHER: true}
	history._display_members = {FIRST: true, OTHER: true, PRELUDE: true}
	return history


func _line(history: History, node: String, step: int) -> bool:
	var source := node.get_slice(":", 0)
	var ref := {"source": source, "scene": node.trim_prefix(source + ":"), "step": str(step)}
	var bookmark := {"runtime": {"reference": ref, "epoch": history.epoch, "visit_id": "v",
		"event": {"kind": "line", "text": "sample"}}, "presentation": {}}
	return history.note_line(history.epoch, {"visit_id": "v", "reference": ref, "text": "sample"}, bookmark)


func _check_history() -> bool:
	var h := _history()
	var candidates := {OTHER: true, FIRST: true}
	if h.latest_read_chapter(candidates) != "" or not _line(h, FIRST, 0) or not _line(h, OTHER, 0):
		return false
	if h.latest_read_chapter(candidates) != OTHER:
		return false
	# Re-reading the very same visit updates the preference, not row order.
	if not _line(h, FIRST, 0) or h.history_size() != 2 or h.latest_read_chapter(candidates) != FIRST:
		return false
	for sealed in [true, false]:
		var saved := h.export_history(sealed)
		var replay := _history()
		if not replay.import_history(saved) or replay.latest_read_chapter(candidates) != FIRST:
			return false
		saved.erase(History.RECENT_READ_KEY)
		if not sealed:
			# Duplicate rows force the incremental path. Only the first
			# occurrence of an ID may affect the archived order.
			saved.rows.append(saved.rows.front().duplicate(true))
		var old := _history()
		var plan := old.prepare_history(saved, "", true)
		if plan.is_empty() or plan.has("row_index") != sealed:
			return false
		old.commit_prepared_history(plan)
		if old.history_size() != 2 or old.latest_read_chapter(candidates) != OTHER:
			return false
		if old.latest_read_chapter({FIRST: true}) != FIRST or not old.latest_read_chapter({}).is_empty():
			return false
		var more := _history()
		for i in 16:
			if not _line(more, FIRST, i):
				return false
		var extra := more.export_history(sealed)
		extra.erase(History.RECENT_READ_KEY)
		if not old.import_history(extra) or old.history_size() != 17 or old.latest_read_chapter(candidates) != FIRST:
			return false
		if not old.was_line_read({"source": "OT", "scene": "first", "step": "15"}) \
				or old.was_line_read({"source": "OT", "scene": "other", "step": "15"}):
			return false
		if not old.import_history(saved) or old.latest_read_chapter(candidates) != FIRST:
			return false
	return true


func _prelude_row(node: String, step: String) -> Dictionary:
	return {"id": JSON.stringify(["run", "v", node, step]), "node_id": node, "step": step,
		"speaker": "", "text": "sample", "checkpoint": {}}


func _check_prelude() -> bool:
	var h := _history()
	var log := h._prelude_log
	var other := "Prelude:other"
	var sources := {PRELUDE: "test", other: "test"}
	# This invalid internal line must be removed before assigning positions.
	var internal: String = Internal.SCENES.keys().front()
	var saved := {"schema": Prelude.SCHEMA, "rows": [_prelude_row(PRELUDE, "0"),
		_prelude_row(internal, "missing"), _prelude_row(other, "1"), _prelude_row(PRELUDE, "2")]}
	if not log._restore_records(saved, sources) or log.size() != 3 or log._lines.last_index(PRELUDE) != 2 \
			or log._lines.last_index(internal) != -1 or not log.has_node(other) \
			or log.line_positions(PRELUDE, "2") != PackedInt32Array([2]) or not log.line_positions(internal, "missing").is_empty():
		return false
	if h.latest_read_chapter(sources) != PRELUDE:
		return false
	if not log.note({"scene": "other", "step": "3"}, {"epoch": "run", "visit_id": "v", "text": "sample"}, ""):
		return false
	if h.latest_read_chapter(sources) != other or log._lines.last_index(other) != 3:
		return false
	if not _line(h, FIRST, 1):
		return false
	h._recent_read_chapters.clear()
	var both := {FIRST: true, PRELUDE: true, other: true}
	if h.latest_read_chapter(both) != FIRST:
		return false
	h._note_latest_read(PRELUDE)
	return h.latest_read_chapter(both) == PRELUDE and h.latest_read_chapter({"missing": true}).is_empty()


func _check_np() -> bool:
	var h := _history()
	var node := "NP:archive:scene"
	h._nodes[node] = true
	if not _line(h, FIRST, 0) or not _line(h, node, 0) or not _line(h, OTHER, 1) or not _line(h, node, 1):
		return false
	h.epoch = "second"
	if not _line(h, node, 0):
		return false
	var loaded := _history()
	loaded._nodes[node] = true
	if not loaded.import_history(h.export_history(true)):
		return false
	for log: History in [h, loaded]:
		if log.np_page_index("run", h.log_row_id(1)) != 0 or log.np_page_index("run", h.log_row_id(3)) != 1 \
				or log.np_page_index("second", h.log_row_id(4)) != 0 or log.np_page_index("run", h.log_row_id(4)) != -1 \
				or log.np_page_index("run", h.log_row_id(0)) != -1:
			return false
	return true


func _check_bookmark_ownership() -> bool:
	var h := _history()
	var ref := {"source": "OT", "scene": "first", "step": "1"}
	var mark := {"runtime": {"reference": ref, "epoch": "run", "visit_id": "v",
			"event": {"kind": "line", "text": "sample"}, "native_cursor": {"sites": [1]}},
			"presentation": {"voice": "res://media/test", "metadata": [{"x": 1}]}}
	if not h.note_line("run", {"visit_id": "v", "reference": ref, "text": "sample"}, mark):
		return false
	var id := h.log_row_id(0)
	var raw := h.export_history()
	var sealed := h.export_history(true)
	ref.step = "edited"
	mark.runtime.native_cursor.sites.append(2)
	mark.presentation.metadata[0].x = 2
	if h.export_history() != raw or h.export_history(true) != sealed:
		return false
	var visit: Dictionary = raw.rows[0].bookmark.duplicate(true)
	for input: Dictionary in [raw, sealed]:
		var loaded := _history()
		loaded.epoch = ""
		loaded._members[FIRST] = {}
		input.visits[FIRST] = {"title": "stable", "bookmark": visit.duplicate(true)}
		var plan := loaded.prepare_history(input)
		if plan.is_empty():
			return false
		input.visits[FIRST].title = "changed"
		input.visits[FIRST].bookmark.runtime.reference.step = "changed"
		if input.rows is Array:
			input.rows[0].bookmark.runtime.reference.step = "changed"
		loaded.commit_prepared_history(plan)
		var voice := loaded.read_confirmed_line_bookmark(id, true)
		var frames := loaded.preview_frames(FIRST)
		if voice.is_empty() or frames.is_empty() or voice.has("line"):
			return false
		voice.runtime.reference.step = "changed"
		frames[0].row_id = ""
		var jump := loaded.read_confirmed_line_bookmark(id)
		if jump.is_empty() or jump.runtime.reference.step != "1" or loaded.preview_frames(FIRST)[0].row_id != id \
				or loaded._visits[FIRST].title != "stable" or loaded._visits[FIRST].bookmark.runtime.reference.step != "1":
			return false
	return true


func _check_prelude_ownership() -> bool:
	var log := Prelude.new()
	var ref := {"source": "Prelude", "scene": "intro", "step": "1"}
	var mark := {"schema": "prelude-chapter-checkpoint/1", "reference": ref,
			"identity": {"source_sha256": "test", "chapter_row": 1}, "audio": {"volume": 8}}
	if not log.note(ref, {"epoch": "run", "visit_id": "v", "text": "sample", "checkpoint": mark}, "test"):
		return false
	var id: String = log.entry(0).id
	mark.audio.volume = 7
	var voice := log.line_checkpoint(id, "test", true)
	if voice.is_empty() or voice.audio.volume != 8:
		return false
	voice.audio.volume = 6
	voice.reference.step = "changed"
	return log.line_checkpoint(id, "test").get("audio", {}).get("volume") == 8


func _stress_lookup() -> bool:
	var h := _history()
	for i in 32768:
		if not _line(h, FIRST if i == 0 else OTHER, i):
			return false
	var saved := h.export_history(true)
	saved.erase(History.RECENT_READ_KEY)
	var replay := _history()
	if not replay.import_history(saved):
		return false
	for i in 2048:
		if not replay._prelude_log.note({"scene": "intro", "step": str(i)},
				{"epoch": "run", "visit_id": "v", "text": "sample"}, ""):
			return false
	var timing := {}
	for expected in [FIRST, PRELUDE, ""]:
		var candidates := {}
		for i in 150:
			candidates["OT:missing" + str(i)] = true
		if expected != "":
			candidates[expected] = true
		var times := []
		for i in 7:
			var start := Time.get_ticks_usec()
			if replay.latest_read_chapter(candidates) != expected:
				return false
			times.append(Time.get_ticks_usec() - start)
		times.sort()
		timing[expected if expected != "" else "miss"] = times[3] / 1000.0
	print("LOOKUP_MS ", JSON.stringify(timing))
	return true
