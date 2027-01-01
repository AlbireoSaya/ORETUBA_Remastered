extends SceneTree
## Run the actual player callback with synthetic movie receipts. No media,
## save slots or external files are written.
const Library := preload("res://formal/ui/ending/library.gd")


class Route:
	extends RefCounted
	var reject := false

	func finish(_ref: Dictionary, step: Dictionary, _state: Dictionary, _epoch: String,
			_visit: String, _receipt: Dictionary) -> Dictionary:
		if reject:
			return {"kind": "blocked", "reason": "invalid return"}
		return {"kind": "action", "action": step}


class Player:
	extends "res://formal/player.gd"
	var shown := []

	func _present(state: Dictionary, _restored := false) -> void:
		shown.append(state.get("kind"))


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if Library.film("op00").is_empty() or Library.film("asuka").is_empty():
		printerr("Missing film index")
		quit(1)
		return
	var ok := true
	var cases := ["movie", "credits", "prelude", "stale", "failed", "blocked", "cancelled",
		"not_started", "not_released", "bad_flag", "other_film", "other_use", "unrelated", "exit",
		"wrong_trigger", "wrong_source", "wrong_cue", "bad_use", "unknown_asset"]
	for scenario: String in cases:
		if not _check(scenario):
			printerr("FAIL story receipt ", scenario)
			ok = false
	print("Film receipts ", cases.size(), " ", "PASS" if ok else "FAIL")
	var player := _player()
	var music := _check_music(player)
	player.free()
	print("Music progress and profile replacement ", "PASS" if music else "FAIL")
	quit(0 if ok and music else 1)


func _player() -> Player:
	var player := Player.new()
	player._session = Player.Session.new()
	player._completion = Player.StoryCompletion.new()
	player.add_child(player._completion)
	player._presentation = Player.Presentation.new()
	player.add_child(player._presentation)
	player._completion.bind_player(player)
	player._playing = true
	return player


func _check_music(player: Player) -> bool:
	var session := player._session
	session._state = {"profile": {}}
	player._presentation._audio_paths = {"bgm": "folder/current.ogg"}
	var source := {"playing": false}
	player._presentation._audio = {"bgm": source}
	var original := {"opaque": [{"x": 1}], Library.HEARD: {"old": true}, Library.SEEN: {"op03": true}}
	session.load_profile(original)
	player._completion.observe_receipt({}, {"ok": true})
	source.playing = true
	session._event = {"kind": "gallery"}
	player._completion.observe_receipt({}, {"ok": true})
	session._event = {}
	player._completion.observe_receipt({}, {"ok": false})
	if player._profile_dirty or session.profile() != original:
		return false
	# A load or a domain change can replace progress while the track path
	# stays the same. Preserve both the old runtime view and the caller's data.
	var expected := original.duplicate(true)
	Library.mark(expected, Library.HEARD, "current")
	for pass_id in 2:
		session.load_profile(original)
		var prior: Dictionary = session._state.profile
		var bytes := var_to_bytes(prior)
		player._profile_dirty = false
		player._completion.observe_receipt({}, {"ok": true})
		if not player._profile_dirty or session._profile != expected or session._state.profile != expected \
				or is_same(session._profile[Library.HEARD], session._state.profile[Library.HEARD]) \
				or var_to_bytes(prior) != bytes or var_to_bytes(original) != bytes:
			return false
		player._profile_dirty = false
		player._completion.observe_receipt({}, {"ok": true})
		if player._profile_dirty or session.profile() != expected:
			return false
	session._state.profile[Library.HEARD] = {"live": true}
	player._completion.observe_receipt({}, {"ok": true})
	return player._profile_dirty and session.profile()[Library.HEARD] == {"live": true, "current": true}


func _check(scenario: String) -> bool:
	var player := _player()
	var session := player._session
	var owner := Route.new()
	owner.reject = scenario == "blocked"
	session._ot_host = owner
	session._epoch = "epoch"
	session._visit_id = "1"
	var ending := scenario in ["credits", "wrong_trigger", "wrong_source", "wrong_cue", "bad_use"]
	var key := "asuka" if ending else "op03" if scenario == "prelude" else "op00"
	var row := Library.film(key)
	var location := {"source": "OT", "scene": row.get("trigger", "s01_05.sob"), "step": "cue"}
	var media := {"asset_key": row.key, "use_id": row.get("use")}
	match scenario:
		"wrong_trigger": location.scene = "other_scene"
		"wrong_source": location.source = "OTR"
		"wrong_cue": media.use_id = int(row.use) + 1
		"bad_use": media.use_id = str(int(row.use))
		"unknown_asset": media.asset_key = "unlisted"
	session._reference = location
	var action := {"id": "cue", "command": "movie.start", "media": media}
	if ending:
		action = {"id": "cue", "command": "control.service",
				"args": {"service": "ot-credits", "adapter_media": media}}
	if scenario == "unrelated":
		action.command = "stage.sprite_show"
	session._offer_action(action, action, "step", owner, {"operation_id": "current"})
	player._state = session.current()
	var token: String = player._state.token
	player._action_token = token
	var reply := {"ok": scenario != "failed", "operation_id": "old" if scenario == "stale" else "current",
		"epoch": session._epoch, "visit_id": session._visit_id, "asset_key": media.asset_key,
		"use_id": media.use_id, "state": "cancelled" if scenario == "cancelled" else "ended",
		"did_start": scenario != "not_started", "released": scenario != "not_released"}
	match scenario:
		"bad_flag": reply.did_start = 1
		"other_film": reply.asset_key = Library.film("op03").key
		"other_use": reply.use_id = "different"
		"exit":
			player.presentation_completed.connect(func(_receipt):
				player._playing = false
				player._state = {})
	if scenario == "prelude":
		player._completion.observe_receipt({"action": action, "location": location}, reply)
	else:
		player._action_completed(token, reply)
	var expected := scenario in ["movie", "credits", "prelude"]
	var profile := session.profile()
	var ok := player._profile_dirty == expected and Library.marked(profile, Library.SEEN, key) == expected
	if not expected:
		ok = ok and not profile.has(Library.SEEN)
	if scenario == "exit":
		ok = ok and player.shown.is_empty() and session.current().get("token") == token
	elif scenario != "prelude":
		var blocked := scenario in ["stale", "failed", "blocked"]
		ok = ok and player.shown == ["blocked" if blocked else "action"]
	player.free()
	return ok
