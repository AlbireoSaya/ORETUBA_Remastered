extends RefCounted
const FastSound := preload("res://fast/sound.gd")

# H657 starts A, uses B for the loop, and can retain both music owners
# during handoff. H659 waits for the transition rather than music EOF.
const MAIN := "bgm"
const OUTGOING := "bgm:out"
const FLOOR_GAIN := 0.0001
const CHAPTER := "s01_01a.sob"
const CHAPTER_SHA := "a23e271354cbb7cadf568099ba2b479e88edcf327884ffe6bafb4aa3382ef21f"
const CHAPTER_OPERATIONS := {868: "play", 5796: "stop", 5900: "wait"}
const CHAPTER_VOICE := &"ot_chapter_voice"
const CHAPTER_STOP_FRAME := &"ot_chapter_stop_frame"

const BGM88_SINGLE_KEY := "OT:BGM.LPK/bgm88.ogg"
const BGM88_SINGLE_SHA := "562e51f4cba4c51ad61dd47e3a3b198d3f5fc62e8b86672959f473276713bcce"
const BGM88_SINGLE_PATH := "res://media/56/" + BGM88_SINGLE_SHA + ".ogg"
const BGM88_SINGLE_CALLS := {
	"s01_14e.sob": {"source_sha256": "02766d976aea449d9768c394a03451f62a5613480f3760fef2ff543933e47ae4",
		"uses": {3352: 15418, 8048: 15453, 14500: 15505}},
	"s01_14f2.sob": {"source_sha256": "8bf727be0eafc74801e8862f0d0168716147fbceac4c90e807a8309eb0d3baa4",
		"uses": {12872: 15707}},
	"s01_14h.sob": {"source_sha256": "25aae81f46c25afa7c773e3c33513203ebd6ba0907fe14c231c256074109ba2f",
		"uses": {664: 16051, 3452: 16059}},
}


static func run(host, location: Dictionary, action: Dictionary) -> Dictionary:
	var args: Dictionary = action.get("args", {})
	var origin: Dictionary = action.get("origin", {}).get("site", {})
	var site := int(origin.get("offset", -1))
	if (location.get("source") != "OT" or origin.get("coordinate") != "SOB_CODE"
			or site < 0 or location.get("step") != action.get("id")):
		return _fail("ot_bgm_source_position_unbound", site)
	if args.has("chapter_audio") and location.get("scene") == CHAPTER and CHAPTER_OPERATIONS.has(site):
		return await _run_chapter_bgm(host, action, site)
	if host._muted:
		return _ok("muted", site)
	match args.get("operation"):
		"play":
			return _play(host, args, site, _bound_single_use(host, location, action, site))
		"stop":
			return _stop(host, args, site)
		"wait":
			var generation: int = host._generation
			while _transition_active(host) and generation == host._generation:
				await host.get_tree().process_frame
			if generation != host._generation:
				return _fail("superseded", site)
			return _ok("transition_complete", site)
	return _fail("ot_bgm_action_unbound", site)


static func _run_chapter_bgm(host, action: Dictionary, site: int) -> Dictionary:
	var args: Dictionary = action.get("args", {})
	var origin: Dictionary = action.get("origin", {})
	var context: Variant = args.get("chapter_audio")
	if (not context is Dictionary or not context.has_all(["g905", "remembered_track"])
			or origin.get("locator") != CHAPTER or origin.get("source_sha256") != CHAPTER_SHA
			or args.get("operation") != CHAPTER_OPERATIONS[site]):
		return _fail("ot_chapter_audio_context_unbound", site)
	var remembered_track := int(context["remembered_track"])
	var receipt := {
		"g905": int(context["g905"]), "g783": remembered_track,
		"raw_return_pc": int(args.get("call_return_pc", -1)),
		"post_cleanup_pc": int(args.get("after_cleanup_pc", -1)),
	}
	if receipt.g905 != 0:
		var skip_to := int(args.get("source_gate", {}).get("skip_to", -1))
		if site == 5900:
			return _ok("restore_wait_return", site).merged(receipt).merged({"helper_return_pc": 129772})
		receipt["raw_return_pc"] = null
		receipt["post_cleanup_pc"] = null
		return _ok("restore_request_bypassed", site).merged(receipt).merged({"resume_pc": skip_to})
	if site == 868 or site == 5796:
		var expected := 53 if site == 868 else 0
		var fade_ms := 0 if site == 868 else 1200
		if remembered_track != expected or int(args.get("track", -1)) != expected \
				or int(args.get("fade_ms", -1)) != fade_ms or args.get("loop_enabled") != true:
			return _fail("ot_chapter_numbered_request_unbound", site).merged(receipt)
		if host._muted:
			return _ok("muted", site).merged(receipt)
		var result := _play(host, args, site) if site == 868 else _stop(host, args, site)
		return result.merged(receipt).merged(chapter_bgm_state(host))
	if not context.has("immediate_wait"):
		return _fail("ot_chapter_wait_setting_unbound", site).merged(receipt)
	if host._muted:
		return _ok("muted", site).merged(receipt)
	var prior := chapter_bgm_state(host)
	receipt["h659_before"] = prior["h659"]
	if bool(context["immediate_wait"]):
		host._stop_sound(MAIN)
		host._stop_sound(OUTGOING)
		if prior["h659"] == 3:
			host.set_meta(CHAPTER_STOP_FRAME, Vector2i(host._generation, Engine.get_process_frames()))
		return _ok("immediate_stop", site).merged(receipt).merged(chapter_bgm_state(host))
	var generation: int = host._generation
	while _transition_active(host) and generation == host._generation:
		await host.get_tree().process_frame
	if generation != host._generation:
		return _fail("superseded", site).merged(receipt)
	return _ok("transition_complete", site).merged(receipt).merged(chapter_bgm_state(host))


static func chapter_bgm_state(host) -> Dictionary:
	var stopped: Vector2i = host.get_meta(CHAPTER_STOP_FRAME, Vector2i(-1, -1))
	var cancelled_this_frame := stopped == Vector2i(host._generation, Engine.get_process_frames())
	return {
		"h659": 3 if _transition_active(host) or cancelled_this_frame else 0,
		"active_bgm": host._audio_paths.get(MAIN, ""),
		"outgoing_bgm": host._audio_paths.get(OUTGOING, ""),
	}


static func is_chapter_voice(location: Dictionary, line: Dictionary) -> bool:
	return location.get("source") == "OT" and location.get("scene") == CHAPTER and line.has("chapter_audio")


static func show_chapter_voice(host, location: Dictionary, line: Dictionary, _continue_voice: bool) -> void:
	host._voice_path = ""
	host._armed_voice = {}
	restore_chapter_voice(host, {"source_chapter": true})
	var context: Variant = line.get("chapter_audio")
	if not context is Dictionary:
		host._issue(location, {}, "voice", "ot_chapter_voice_context_unbound")
		return
	var use_id: Variant = context.get("voice_use_id")
	if use_id == null or context.get("skip_voice", false) or host._muted:
		# No new request. H673 can still observe the previous voice in slot 5.
		return
	var key: String = context.get("voice_asset_key", "")
	var pc := int(context.get("pc", -1))
	var wanted := {"asset_key": key, "use_id": use_id, "site": pc}
	if (not context.has_all(["voice_enabled", "voice_group_enabled", "voice_volume"])
			or not key.begins_with("OT:VOICE.LPK/tak") or pc < 912 or pc > 5512):
		host._issue(location, wanted, "voice", "ot_chapter_voice_context_unbound")
		return
	if not bool(context["voice_enabled"]) or not bool(context["voice_group_enabled"]):
		return
	# Once H676 admits a new file, it releases the former audio before trying
	# to load the replacement. Failed load never fires the H668 start.
	host._stop_sound("voice")
	var row: Dictionary = host._catalog.find(location, wanted, "audio", true)
	var path: String = host._main_file(row)
	if (path.is_empty() or row.get("status") != "staged" or row.get("operation") != "file"
			or row.get("reason") == "explicit_product_fallback"):
		host._issue(location, wanted, "voice", row.get("reason", "ot_chapter_voice_unbound"))
		return
	var volume := chapter_voice_db(int(context["voice_volume"]))
	# Godot's centered once playback follows the separate H676 / H668 stages.
	if host._start_sound("voice", path, false, 0.0, volume) == null:
		host._issue(location, wanted, "voice", "audio_decode_failed")
		return
	host._voice_path = path
	restore_chapter_voice(host, {"source_chapter": true, "path": path, "volume_db": volume})


static func chapter_voice_db(group_volume: int) -> float:
	var scale := clampf(float(group_volume) / 256.0, 0.0, 1.0)
	return linear_to_db(maxf(scale, FLOOR_GAIN))


static func chapter_voice_snapshot(host) -> Dictionary:
	var saved: Dictionary = host.get_meta(CHAPTER_VOICE, {})
	if not saved.get("source_chapter", false) or saved.get("path", "") != host._voice_path:
		return {}
	return saved.duplicate()


static func restore_chapter_voice(host, saved: Variant) -> void:
	if host.has_meta(CHAPTER_VOICE):
		host.remove_meta(CHAPTER_VOICE)
	if not saved is Dictionary or saved.get("source_chapter") != true:
		return
	if host._voice_path.is_empty() and saved.get("path", "").is_empty():
		host.set_meta(CHAPTER_VOICE, {"source_chapter": true})
	elif (saved.get("path") == host._voice_path
			and (saved.get("volume_db") is float or saved.get("volume_db") is int)):
		host.set_meta(CHAPTER_VOICE, saved.duplicate())


static func replay_chapter_voice(host) -> bool:
	var saved := chapter_voice_snapshot(host)
	if saved.is_empty():
		return false
	if not host._muted and saved.has("path"):
		host._start_sound("voice", saved["path"], false, 0.0, float(saved["volume_db"]))
	return true


# The original numbered request has one bgm_single archive use at each of these sites.
static func _bound_single_use(host, location: Dictionary, action: Dictionary, site: int) -> int:
	var args: Dictionary = action.get("args", {})
	if args.has("intro") or args.has("intro_asset_key") or args.get("track") != 88 \
			or args.get("loop_enabled") != true or args.get("loop_asset_key") != BGM88_SINGLE_KEY \
			or args.get("loop") != BGM88_SINGLE_PATH:
		return -1
	var scene: String = location.get("scene", "")
	var binding: Dictionary = BGM88_SINGLE_CALLS.get(scene, {})
	var source_use: int = binding.get("uses", {}).get(site, -1)
	var origin: Dictionary = action.get("origin", {})
	var gate: Dictionary = args.get("source_gate", {})
	if source_use < 0 or origin.get("system") != "OT" or origin.get("locator") != scene \
			or origin.get("source_sha256") != binding.source_sha256 or origin.get("site", {}).get("callee") != 128512 \
			or action.get("id") != "native-bgm-%s" % site or gate.get("flag") != 905 or gate.get("equals") != 0 \
			or gate.get("shape") != "numbered_request" or gate.get("remembered_number") != 88:
		return -1
	var physical: String = host._catalog.physical_path(BGM88_SINGLE_PATH)
	return source_use if not physical.is_empty() and FastSound.hash_file(physical) == BGM88_SINGLE_SHA else -1


static func _play(host, args: Dictionary, site: int, single_use: int = -1) -> Dictionary:
	var number := int(args.get("track", 0))
	var intro: String = args.get("intro", "")
	var loop: String = args.get("loop", "")
	var loop_enabled: bool = args.get("loop_enabled", false)
	var fade := float(args.get("fade_ms", 0)) / 1000.0
	var start_path := loop if single_use >= 0 else intro
	if (number <= 0 or fade < 0.0 or start_path.is_empty() or host._catalog.physical_path(start_path).is_empty()
			or (not loop.is_empty() and host._catalog.physical_path(loop).is_empty())):
		return _fail("ot_bgm_pair_unavailable", site)
	var old: AudioStreamPlayer = host._audio.get(MAIN)
	if old != null and not args.get("restart_same", false):
		if int(old.get_meta("ot_track", -1)) == number and host._audio_paths.get(MAIN) in [start_path, loop]:
			return _ok("retained", site).merged({"track": number})

	if old != null and fade > 0.0:
		_relocate_outgoing(host)
		_fade(host, OUTGOING, fade, 0.0, true)
	elif fade <= 0.0:
		host._stop_sound(MAIN)
		host._stop_sound(OUTGOING)
	var player: AudioStreamPlayer = host._start_sound(MAIN, start_path, loop_enabled and (loop.is_empty() or start_path == loop), 0.0,
		linear_to_db(FLOOR_GAIN) if fade > 0.0 else 0.0)
	if player == null:
		return _fail("ot_bgm_decode_failed", site)
	player.set_meta("ot_track", number)
	player.set_meta("ot_site", site)
	if loop_enabled and not loop.is_empty() and loop != start_path:
		host._bgm_successor = loop
	if fade > 0.0:
		_fade(host, MAIN, fade, 1.0, false)
	var receipt := _ok("playing", site).merged({"track": number, "intro": intro, "loop": loop, "fade_ms": int(args.get("fade_ms", 0))})
	if single_use >= 0:
		receipt["single_use_id"] = single_use
	return receipt


static func _stop(host, args: Dictionary, site: int) -> Dictionary:
	var fade := float(args.get("fade_ms", 0)) / 1000.0
	if fade < 0.0:
		return _fail("ot_bgm_stop_duration_unbound", site)
	if fade == 0.0:
		host._stop_sound(MAIN)
		host._stop_sound(OUTGOING)
		return _ok("stopped", site)
	if host._audio.has(MAIN):
		_relocate_outgoing(host)
		_fade(host, OUTGOING, fade, 0.0, true)
	return _ok("fading_out" if host._audio.has(OUTGOING) else "stopped", site)


static func _relocate_outgoing(host) -> void:
	host._stop_sound(OUTGOING)
	var player: AudioStreamPlayer = host._audio[MAIN]
	if not host._bgm_successor.is_empty():
		player.set_meta("ot_successor", host._bgm_successor)
	var fade: Tween = host._sound_fades.get(MAIN)
	if fade != null:
		fade.kill()
	host._sound_fades.erase(MAIN)
	var old_finish := Callable(host, "_retire_sound").bind(MAIN, player)
	if player.finished.is_connected(old_finish):
		player.finished.disconnect(old_finish)
	player.finished.connect(Callable(host, "_retire_sound").bind(OUTGOING, player), CONNECT_ONE_SHOT)
	host._audio[OUTGOING] = player
	host._audio_paths[OUTGOING] = host._audio_paths[MAIN]
	host._audio.erase(MAIN)
	host._audio_paths.erase(MAIN)
	if host._parked_sounds.has(MAIN):
		host._parked_sounds[OUTGOING] = host._parked_sounds[MAIN]
		host._parked_sounds.erase(MAIN)
	host._bgm_successor = ""


static func _fade(host, channel: String, duration: float, target: float, stop: bool) -> void:
	var player: AudioStreamPlayer = host._audio.get(channel)
	if player == null:
		return
	if duration <= 0.0:
		if stop:
			host._stop_sound(channel)
		else:
			player.volume_db = linear_to_db(maxf(target, FLOOR_GAIN))
		return
	var tween := player.create_tween()
	host._sound_fades[channel] = tween
	player.set_meta("ot_fade", {"duration": duration, "target": target, "stop": stop})
	var from := db_to_linear(player.volume_db)
	if from <= FLOOR_GAIN:
		from = 0.0
	tween.tween_method(_fade_gain.bind(player), from, target, duration)
	tween.tween_callback(_fade_completed.bind(host, channel, player, stop))
	if host._audio_suspended:
		tween.pause()


static func _fade_gain(gain: float, player: AudioStreamPlayer) -> void:
	player.volume_db = linear_to_db(maxf(gain, FLOOR_GAIN))


static func _fade_completed(host, channel: String, player: AudioStreamPlayer, stop: bool) -> void:
	# The callback owns this tween only while the player remains in the lane.
	if host._audio.get(channel) != player:
		return
	host._sound_fades.erase(channel)
	player.remove_meta("ot_fade")
	if stop:
		host._stop_sound(channel)


static func _transition_active(host) -> bool:
	for channel in [MAIN, OUTGOING]:
		var tween: Tween = host._sound_fades.get(channel)
		if tween != null and tween.is_valid():
			return true
	return false


static func snapshot_fields(player: AudioStreamPlayer, tween: Tween) -> Dictionary:
	if not player.has_meta("ot_track"):
		return {}
	var result := {"ot_track": player.get_meta("ot_track"), "ot_site": player.get_meta("ot_site", -1)}
	if player.has_meta("ot_successor"):
		result["ot_successor"] = player.get_meta("ot_successor")
	if player.has_meta("ot_fade") and tween != null and tween.is_valid():
		var fade: Dictionary = player.get_meta("ot_fade").duplicate()
		fade.duration = maxf(0.0, float(fade.duration) - tween.get_total_elapsed_time())
		result["ot_fade"] = fade
	return result


static func restore_fields(host, channel: String, player: AudioStreamPlayer, fields: Dictionary) -> void:
	if player == null or not fields.has("ot_track"):
		return
	player.set_meta("ot_track", int(fields.ot_track))
	player.set_meta("ot_site", int(fields.get("ot_site", -1)))
	if fields.has("ot_successor"):
		player.set_meta("ot_successor", fields.ot_successor)
	var fade: Dictionary = fields.get("ot_fade", {})
	if not fade.is_empty():
		_fade(host, channel, float(fade.duration), float(fade.target), fade.stop)


static func _ok(status: String, site: int) -> Dictionary:
	return {"ok": true, "status": status, "site": site}


static func _fail(reason: String, site: int) -> Dictionary:
	return {"ok": false, "status": reason, "reason": reason, "site": site}
