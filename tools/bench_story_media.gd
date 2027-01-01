extends SceneTree
## Measure gallery progress without decoding media, starting playback,
## loading a player profile or writing a save. Use a fresh personal domain.
const Player := preload("res://formal/player.gd")
const Library := preload("res://formal/ui/ending/library.gd")
const Storage := preload("res://formal/player_storage.gd")
const TRACKS := 32
const STEPS := 4096
var _player := Player.new()
var _paths := PackedStringArray()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_player._session = Player.Session.new()
	_player._session._state = {"profile": {}}
	_player._completion = Player.StoryCompletion.new()
	_player.add_child(_player._completion)
	_player._presentation = Player.Presentation.new()
	_player.add_child(_player._presentation)
	_player._completion.bind_player(_player)
	_player._playing = true
	_player._presentation._audio = {"bgm": {"playing": true}}
	for i in TRACKS:
		_paths.append("media/track-%d.ogg" % i)
	var ok := Storage.active_mode() == "personal"
	for size in [0, 4096, 16384]:
		ok = ok and _measure(size)
	ok = ok and _measure_films()
	_player.free()
	print("Story media progress ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _measure_films() -> bool:
	var films: Dictionary = Library.data().get("films", {})
	if films.size() != Library.PEOPLE.size() + Library.FEATURES.size():
		return false
	var samples := []
	for key: String in films:
		var row: Dictionary = films[key]
		var source := "OTR" if key == "ai" else "OTV" if key == "misaki" else "OT"
		var media := {"asset_key": row.key, "use_id": int(row.use)}
		var state := {"reference": {"source": source, "scene": row.trigger},
				"action": {"command": "movie.start", "media": media}}
		var reply := media.merged({"ok": true, "did_start": true, "released": true, "state": "ended"})
		samples.append([state, reply])
	_player._presentation._audio_paths = {}
	_player._session.load_profile({})
	var times := []
	for pass_id in 6:
		_player._profile_dirty = false
		var start := Time.get_ticks_usec()
		for sample: Array in samples:
			_player._completion.observe_receipt(sample[0], sample[1])
		times.append((Time.get_ticks_usec() - start) / 1000.0)
		if _player._profile_dirty != (pass_id == 0):
			return false
	var profile := _player._session.profile()
	for key: String in films:
		if not Library.marked(profile, Library.SEEN, key):
			return false
	var first: float = times.pop_front()
	times.sort()
	print("FILM_RECEIPTS ", JSON.stringify({"count": samples.size(), "first_ms": first, "repeat_ms": times[2]}))
	return true


func _measure(size: int) -> bool:
	var bank := {}
	for i in size:
		bank["node-%d" % i] = true
	_player._session.load_profile({"np_r10_page_read": bank})
	var reply := {"ok": true}
	var state := {}
	var paths := {"bgm": ""}
	_player._presentation._audio_paths = paths
	var times := []
	for pass_id in 3:
		_player._profile_dirty = false
		var start := Time.get_ticks_usec()
		if pass_id < 2:
			for path in _paths:
				paths.bgm = path
				_player._completion.observe_receipt(state, reply)
		else:
			for _step in STEPS:
				_player._completion.observe_receipt(state, reply)
		times.append((Time.get_ticks_usec() - start) / 1000.0)
		if _player._profile_dirty != (pass_id == 0):
			return false
	var profile := _player._session.profile()
	if profile.np_r10_page_read != bank or profile.get(Library.HEARD, {}).size() != TRACKS:
		return false
	for path in _paths:
		if not Library.marked(profile, Library.HEARD, path.get_file().get_basename()):
			return false
	print("MEDIA", size, " ", JSON.stringify({"first_ms": times[0], "repeat_ms": times[1], "same_ms": times[2]}))
	return true
