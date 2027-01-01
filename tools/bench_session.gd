extends SceneTree
## Four confirmed lines from an ordinary OTA bookmark. A synthetic read
## bank varies profile size. No presentation, file writes or playback.
const Paths := preload("res://formal/data_paths.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Session := preload("res://formal/session.gd")
const Rating := preload("res://formal/age_rating.gd")
const CHAPTER := "OTA:31_1"
const LINES := 4
const ROUNDS := 5

var _session := Session.new()
var _trace := HashingContext.new()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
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
	print("Event and profile digest ", _trace.finish().hex_encode())
	quit(0)


func _measure(bookmark: Dictionary, count: int) -> bool:
	var pages := {}
	for i in count:
		pages[str(i)] = true
	var profile := {"np_r10_page_read": pages, "otv_cg_flags": {"1701": 1}, "ot_flags": {"test": 1}}
	var samples: Array[int] = []
	for repeat in ROUNDS:
		_session.load_profile(profile)
		var event := _session.restore(bookmark, true)
		var start := Time.get_ticks_usec()
		for i in LINES:
			if event.get("kind") != "line" or not event.has("ota_source_line"):
				return false
			event = _session.advance({"ota_wait_pc": event.ota_source_line.wait_pc, "confirmed": true}, true)
		samples.append(Time.get_ticks_usec() - start)
		if event.get("kind") != "action" or _session._profile.get("side_ota_read_count") != LINES \
				or _session._profile.get("np_r10_page_read") != pages:
			return false
		_trace.update(var_to_bytes([event.reference, _session._profile]))
	samples.sort()
	print("SESSION ", JSON.stringify({"entries": count, "rounds": ROUNDS, "lines": LINES,
			"advance_ms_per_line": samples[ROUNDS >> 1] / (1000.0 * LINES)}))
	return true
