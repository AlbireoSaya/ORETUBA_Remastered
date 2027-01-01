extends SceneTree
## Four confirmed lines from an ordinary OTA bookmark. A synthetic read
## bank varies profile size. No presentation, file writes or playback.
const Paths := preload("res://formal/data_paths.gd")
const History := preload("res://formal/navigation_history.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Session := preload("res://formal/session.gd")
const Rating := preload("res://formal/age_rating.gd")
const CHAPTER := "OTA:31_1"
const LINES := 4
const ROUNDS := 5

var _session := Session.new()
var _trace := HashingContext.new()
var _with_history := false


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_with_history = "--with-history" in OS.get_cmdline_user_args()
	var menu := Menu.new()
	var rating := Rating.new()
	if not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")) \
			or not rating.configure(Paths.root()) or rating.chapter_locked(CHAPTER) or not _session._prepare():
		printerr("Cannot prepare story benchmark")
		quit(1)
		return
	var mark: Dictionary = menu.selection(CHAPTER, null, {}).get("bookmark", {})
	if mark.is_empty() or not rating.protected_interval(mark.runtime.reference).is_empty():
		quit(1)
		return
	_session.set_age_rating(rating, true)
	_trace.start(HashingContext.HASH_SHA256)
	for count in [0, 1024, 4096, 16384]:
		if not _measure(mark.runtime, count):
			printerr("Unexpected page or read count with ", count, " entries")
			quit(1)
			return
	var digest := _trace.finish().hex_encode()
	print("Event and profile digest ", digest)
	quit(0 if digest == "eebae5727474f708bd04b3627523b42785c549f5a41639d7916806432dbbc43f" else 1)


func _measure(bookmark: Dictionary, count: int) -> bool:
	var pages := {}
	for i in count:
		pages[str(i)] = true
	var profile := {"np_r10_page_read": pages, "otv_cg_flags": {"1701": 1}, "ot_flags": {"test": 1}}
	var samples: Array[int] = []
	var snapshots: Array[int] = []
	var recordings: Array[int] = []
	for repeat in ROUNDS:
		_session.load_profile(profile)
		var event := _session.restore(bookmark, true)
		if event.get("kind") != "line":
			return false
		var history: History
		if _with_history:
			history = History.new()
			history.catalog_ready = true
			history.epoch = event.epoch
			history._nodes[CHAPTER] = true
		var snapshot_time := 0
		var record_time := 0
		var start := Time.get_ticks_usec()
		for i in LINES:
			if event.get("kind") != "line" or not event.has("ota_source_line"):
				return false
			if _with_history:
				var before := Time.get_ticks_usec()
				var runtime := _session.snapshot()
				var recorded := Time.get_ticks_usec()
				if not history.note_line(event.epoch, event, {"runtime": runtime, "presentation": {}}):
					return false
				record_time += Time.get_ticks_usec() - recorded
				snapshot_time += recorded - before
			event = _session.advance({"ota_wait_pc": event.ota_source_line.wait_pc, "confirmed": true}, true)
		samples.append(Time.get_ticks_usec() - start)
		if _with_history:
			snapshots.append(snapshot_time)
			recordings.append(record_time)
			if history.history_size() != LINES:
				return false
			for i in LINES:
				var saved := history.read_confirmed_line_bookmark(history.log_row_id(i))
				if saved.is_empty() or saved.runtime.state.profile.get("side_ota_read_count", 0) != i \
						or saved.runtime.state.profile.get("np_r10_page_read") != pages:
					return false
		if event.get("kind") != "action" or _session._profile.get("side_ota_read_count") != LINES \
				or _session._profile.get("np_r10_page_read") != pages:
			return false
		_trace.update(var_to_bytes([event.reference, _session._profile]))
	samples.sort()
	var result := {"entries": count, "rounds": ROUNDS, "lines": LINES}
	if _with_history:
		snapshots.sort()
		recordings.sort()
		result.snapshot_ms_per_line = snapshots[ROUNDS >> 1] / (1000.0 * LINES)
		result.record_ms_per_line = recordings[ROUNDS >> 1] / (1000.0 * LINES)
		result.total_ms_per_line = samples[ROUNDS >> 1] / (1000.0 * LINES)
	else:
		result.advance_ms_per_line = samples[ROUNDS >> 1] / (1000.0 * LINES)
	print("SESSION ", JSON.stringify(result))
	return true
