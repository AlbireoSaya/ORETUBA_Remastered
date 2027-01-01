extends SceneTree
## Nine R01 page projections and the guide's runtime flag query. Use the
## real player callbacks but never mount a scene or load a player profile.
const Paths := preload("res://formal/data_paths.gd")
const Player := preload("res://formal/player.gd")
const Session := preload("res://formal/session.gd")
const History := preload("res://formal/navigation_history.gd")
const Fast := preload("res://fast/data.gd")
const Progress := preload("res://formal/flow_product_progress.gd")
const Additional := preload("res://formal/flow_ota_additional_entry.gd")
const ENTRIES := "d763571af808d614766162ab8c9be233a529f4ed01ef637fced5317953a2548a"
const REF := {"source": "OT", "scene": "s01_01a.sob", "step": "line-17"}
var _player := Player.new()
var _session := Session.new()
var _checks := []


func _initialize() -> void:
	_player._session = _session
	_player._all_ages = false
	var ok := _views() and _gates()
	_player.free()
	print("Flow progress ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _entry(row: Dictionary) -> bool:
	var ok := _player._flow_entry_available(row)
	_checks.append([row.kind, row.id, ok])
	return ok


func _views() -> bool:
	var history := History.new()
	var folder := Paths.flow_dir()
	if not history.configure(folder, Callable(), folder.path_join("chapter-directory-r01.json")):
		return false
	history.bind_entry_availability(_entry)
	var flags := {"1": 1, "2": 0, "3": 1, "681": 1}
	for i in range(791, 803):
		flags[str(i)] = i % 12
	_session._reference = REF
	_session._event = {"kind": "line", "reference": REF}
	_session._state = {"ot": {"flags": flags}}
	_player._playing = true
	for size in [0, 1024, 4096, 16384]:
		var pages := {}
		for i in size:
			pages[str(i)] = true
		_session.load_profile({"np_r10_page_read": pages, "side_ota": {"249": 0, "24": 1}, "ot_flags": flags,
			Progress.BANK: {"asuka": true, "kyo": true, "ai": true}})
		var samples: Array[int] = []
		for i in 7:
			var t := Time.get_ticks_usec()
			var read := _player._flow_guide_flags()
			samples.append(Time.get_ticks_usec() - t)
			if read != flags:
				return false
			read.clear()
		samples.sort()
		_checks.clear()
		var views := []
		var start := Time.get_ticks_usec()
		for page: Dictionary in history.pages:
			views.append(history.project_view(page.id))
		var elapsed := Time.get_ticks_usec() - start
		if views.size() != 9 or _checks.size() != 30 or Fast.sha(var_to_bytes(_checks)) != ENTRIES:
			printerr("Product entry results or order changed")
			return false
		print("MAP", size, " ", JSON.stringify({"ms": elapsed / 1000.0, "flags_ms": samples[3] / 1000.0}))
	return true


func _gates() -> bool:
	var normal := {"kind": "after_story", "id": "test", "page": "asuka"}
	var extra := {"kind": "ota_original", "id": Additional.OPENING}
	var saved := {Progress.BANK: {"asuka": true}, "side_ota": {"249": 0}, "ot_flags": {"3": 1}}
	var live := {Progress.BANK: {}, "side_ota": {"249": 1}}
	_player._playing = false
	_session._state = {}
	_session.load_profile(saved)
	if _player._flow_guide_flags() != {"1": 0, "2": 0, "3": 1, "681": 0}:
		return false
	_player._playing = true
	for mode in ["line", "action", "pending", "no_reference", "gallery", "replay"]:
		_session._reference = {} if mode == "no_reference" else REF
		_session._event.kind = mode if mode in ["action", "gallery"] else "line"
		_session._cg_span_pending = {"span": 1} if mode == "pending" else {}
		_session._state = {"ot": {"flags": {"1": 1, "791": 8, "792": "bad"}}, "profile": live}
		if mode == "replay":
			_session._state.ot["replay_context"] = {"active": true}
		var expected := {"1": 1, "791": 8} if mode == "line" else {}
		var archived: bool = mode in ["gallery", "replay"]
		if _player._flow_guide_flags() != expected or _player._flow_entry_available(normal) != archived \
				or _player._flow_entry_available(extra) != archived or _session._profile != saved:
			printerr("Unexpected flag, entry access or profile mutation in ", mode)
			return false
	return true
