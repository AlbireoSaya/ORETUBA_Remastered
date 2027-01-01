extends SceneTree
## Exercise both log consumers with synthetic lines and a silent voice resolver.
const History := preload("res://formal/navigation_history.gd")
const COUNT := 4096
const NODE := "OT:unit"


class TestNav extends "res://formal/navigation.gd":
	var reads := 0
	var brief_reads := 0

	func _age_log_row(index: int, prelude: bool, brief := false) -> Dictionary:
		reads += 1
		if brief:
			brief_reads += 1
		if prelude:
			return {"id": "earlier", "text": "before", "speaker": "intro",
				"favorite_key": JSON.stringify(["prelude-intake", "Prelude", "intro", "1"])}
		if index == 5:
			return {"text": "hidden", "speaker": "", "can_jump": false}
		var step := str(2 if index == COUNT - 1 else index)
		return {"id": _history.log_row_id(index), "speaker": "" if index == 3 else "reader",
			"text": "needle" if index == 3 else "other", "title": "chapter",
			"favorite_key": JSON.stringify(["main", "OT", "unit", step])}

	func _log_voice_descriptor(_id: String) -> Dictionary:
		return {}


class TestGallery extends "res://gallery/gallery.gd":
	var silent_visit := ""

	func _resolve_voice(row: Dictionary) -> Dictionary:
		return {} if row.row_id == silent_visit else {"present": true}

	func _refresh() -> void:
		pass


class TestHost:
	var _navigation: TestNav
	var _ui := {"_history_from_gallery": true, "favorites": {}}


class TestHub:
	var host: TestHost
	var ui: Dictionary

	func wheel_scale() -> float:
		return 1.0


var _nav := TestNav.new()
var _host := TestHost.new()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.add_child(_nav)
	_host._navigation = _nav
	var hub := TestHub.new()
	hub.host = _host
	hub.ui = _host._ui
	_nav._speech_log.hub = hub
	var ok := _check_visits() and _seed() and _check_filters() and await _check_gallery()
	_nav.free()
	if ok:
		print("PASS favorite visits, merged archives, sparse and full scans, debounce, narrator and older voice")
	else:
		printerr("FAIL history filter or gallery result")
	quit(0 if ok else 1)


func _check_visits() -> bool:
	var lines := History.LineIndex.new()
	var mark := JSON.stringify(["main", "OT", "unit", "1"])
	var row := {"node_id": NODE, "step": "1"}
	for i in 4:
		lines.add(row, i)
	var visits := lines.positions(NODE, "1")
	if visits != PackedInt32Array([0, 1, 2, 3]):
		return false
	visits.clear()
	if lines.favorite_positions({mark: true}) != PackedInt32Array([0, 1, 2, 3]):
		return false
	for i in range(4, History.LineIndex.FAVORITE_LOOKUP_LIMIT + 1):
		lines.add(row, i)
	return lines.favorite_positions({mark: true}) == null


func _seed() -> bool:
	var log := _nav._history
	log.catalog_ready = true
	log._nodes[NODE] = true
	log.epoch = "run"
	for i in COUNT:
		var ref := {"source": "OT", "scene": "unit", "step": str(2 if i == COUNT - 1 else i)}
		var bookmark := {"runtime": {"reference": ref, "event": {"kind": "line", "text": "sample"}},
			"presentation": {}}
		if not log.note_line("run", {"reference": ref, "visit_id": str(i), "text": "sample"}, bookmark):
			return false
	if not log._prelude_log.note({"scene": "intro", "step": "1"},
			{"epoch": "run", "visit_id": "v", "text": "sample"}, ""):
		return false
	var marks := {"gallery": true, "[invalid": true}
	for row in [["main", "OT", "unit", "2"], ["main", "OT", "unit", "5"],
			["wrong-product", "OT", "unit", "7"], ["prelude-intake", "Prelude", "intro", "1"]]:
		marks[JSON.stringify(row)] = true
	_host._ui.favorites = marks
	var expected := PackedInt32Array([2, 5, 7, COUNT - 1])
	var replay := History.new()
	replay.catalog_ready = true
	replay._nodes[NODE] = true
	return log.favorite_positions(marks, false) == expected and replay.import_history(log.export_history(true)) \
		and replay.favorite_positions(marks, false) == expected


func _finish_scan(log: Control) -> bool:
	for i in COUNT:
		if not log._scanning:
			return true
		log._scan_rows()
	return false


func _check_filters() -> bool:
	var log: Control = _nav._speech_log
	_nav.open_log()
	var expected := PackedInt32Array([0, 3, COUNT])
	if not _finish_scan(log) or log._matched != expected or _nav.reads > 8 or _nav.brief_reads != 5:
		return false
	var marks: Dictionary = _host._ui.favorites
	for i in History.LineIndex.FAVORITE_LOOKUP_LIMIT:
		marks["art-" + str(i)] = true
	log._filter_favorites(true)
	if log._candidates != null or not _finish_scan(log) or log._matched != expected:
		return false
	for i in History.LineIndex.FAVORITE_LOOKUP_LIMIT:
		marks.erase("art-" + str(i))
	log.search.text = "other"
	log._filter_favorites(false)
	var before: int = log._scan_index
	log.search.text = "needle"
	log.search.text_changed.emit("needle")
	log._scan_rows()
	if before != log._scan_index:
		return false
	log.search.text_submitted.emit("needle")
	var brief_before := _nav.brief_reads
	if not _finish_scan(log) or log._matched != PackedInt32Array([4]) or _nav.brief_reads != brief_before:
		return false
	# Hidden and unavailable rows have no speaker. They are not narration.
	log.search.text = "旁白"
	log._start_filter()
	if not _finish_scan(log) or log._matched != PackedInt32Array([4]):
		return false
	_nav.close()
	return true


func _check_gallery() -> bool:
	var gallery := TestGallery.new()
	root.add_child(gallery)
	gallery.bind_player(_host)
	gallery.silent_visit = _nav._history.log_row_id(COUNT - 1)
	gallery._tab = "voice"
	gallery.show()
	_nav.reads = 0
	await gallery._build_voice_list()
	var rows := gallery._voice_entries
	var ok: bool = gallery._voices_ready and _nav.reads == 5 and rows.size() == 2 \
		and rows[0].row_id == _nav._history.log_row_id(2) and rows[1].row_id == "earlier"
	gallery.free()
	return ok
