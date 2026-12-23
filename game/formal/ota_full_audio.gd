extends RefCounted

const AudioPayload := preload("res://formal/audio_payload_store.gd")
const Compiled = preload("res://formal/ota_compiled_program.gd")
const Chapter = preload("res://formal/side_ota_chapter_audio.gd")
const Program = preload("res://formal/side_ota_chapter_program.gd")
const Mixer = preload("res://formal/presentation_audio_ot.gd")
const VoicedChoice := preload("res://formal/ota_voiced_choice.gd")
const OPS := [20, 24, 115, 116, 118, 119, 120, 121, 124, 125]
const STATE := &"ota_full_audio"
const SE_META := &"ota_live_se"
const MANUAL_VOICE_META := &"ota_manual_voice"


static func dispatches(opcode: int) -> bool:
	return opcode in OPS


static func run(host, location: Dictionary, action: Dictionary) -> Dictionary:
	if not Compiled.owns(location):
		return await Chapter.run(host, location, action)
	var site: Dictionary = action.get("origin", {}).get("site", {})
	var pc := int(site.get("offset", -1))
	var opcode := int(site.get("opcode", -1))
	if (not Compiled.admits(location, action) or site.get("coordinate") != "TOB_FILE"
			or location.get("step") != Program.action_id(location.scene, pc)
			or not dispatches(opcode)):
		return _receipt(pc, "ota_audio_original_position_unbound", false)
	var args: Dictionary = action.get("args", {})
	var selected: Dictionary = args.get("performance", {}).get("selected", {})
	match opcode:
		20:
			return await _wait_timer(host, args, selected, pc)
		24:
			if VoicedChoice.cue_bound(location, action):
				return VoicedChoice.arm(host, location, action)
			return _arm(host, location, args, selected, pc)
		115:
			return _music(host, location, args, selected, pc)
		116:
			return await _wait_music(host, args, pc)
		118, 119:
			return _sound(host, location, args, selected, pc, opcode == 119)
		120, 121:
			return _stop_se(host, selected, pc, opcode == 120)
		124:
			return await _wait_se(host, args, selected, pc)
		125:
			return _manual_voice(host, location, args, selected, pc)
	return _receipt(pc, "ota_audio_original_operation_unbound", false)


static func _arm(host, location: Dictionary, args: Dictionary, selected: Dictionary, pc: int) -> Dictionary:
	var step: String = args.get("story_step", "")
	var resources: Array = args.get("resources", [])
	var named: Variant = selected.get("has_named_voice_operand")
	if (selected.get("physical_slot") != 6 or not named is bool or not step.begins_with("line-")
			or resources.size() != int(named)):
		return _receipt(pc, "ota_unbound_voice_candidate", false)
	# An explicit empty arm prevents the general line reader from selecting a fallback.
	host._armed_voice = {"step": step, "source": "OTA", "scene": location.scene, "path": ""}
	var result := _receipt(pc, "no_named_voice_operand").merged({"physical_slot": 6})
	if not named:
		return result
	if not args.get("voice_enabled", true) or host._muted:
		result.status = "voice_setting_off"
		return result
	var resource: Dictionary = resources.front()
	var path := Chapter._path(host, location, resource, "voice_line")
	if path.is_empty():
		return _missing(host, location, resource, "voice", pc)
	host._armed_voice.path = path
	host._armed_voice["audio_payload_owner"] = AudioPayload.owner("OTA", location.scene, pc, "voice_line",
		int(resource.use_id), str(resource.asset_key))
	return _receipt(pc, "armed").merged({"physical_slot": 6, "use_id": int(resource.use_id), "path": path})


static func _music(host, location: Dictionary, args: Dictionary, selected: Dictionary, pc: int) -> Dictionary:
	var track := int(selected.get("track", -1))
	var duration := int(selected.get("duration_ms", -1))
	var mode := int(selected.get("mode", -1))
	if track < 0 or duration < 0 or mode not in [0, 1]:
		return _receipt(pc, "ota_bgm_request_unbound", false)
	var previous := _selected_track(host)
	var state := _state(host)
	state["selected_track"] = track
	var identity := {"selected_track": track, "fade_ms": duration, "mode": mode}
	if host._muted:
		return _receipt(pc, "muted").merged(identity)
	if track == 0:
		# A second stop when the selected number is already zero clears any outgoing task.
		var fade := 0 if previous == 0 else duration
		return Mixer._stop(host, {"fade_ms": fade}, pc).merged(identity)
	if previous == track:
		return _receipt(pc, "retained").merged(identity)
	var resources: Array = args.get("resources", [])
	var ordered: Array = args.get("performance", {}).get("source_request_order", [])
	if (resources.size() not in [1, 2] or ordered.size() != resources.size()
			or resources[0].get("use_id") != ordered.back()
			or (resources.size() == 2 and resources[1].get("use_id") != ordered.front())):
		return _receipt(pc, "ota_bgm_original_order_unbound", false)
	var intro := Chapter._path(host, location, resources[0], "bgm")
	var loop := Chapter._path(host, location, resources[1], "bgm") if resources.size() == 2 else ""
	if intro.is_empty():
		return _missing(host, location, resources[0], "bgm", pc).merged(identity)
	if resources.size() == 2 and loop.is_empty():
		return _missing(host, location, resources[1], "bgm", pc).merged(identity)
	var result := Mixer._play(host, {"track": track, "fade_ms": duration, "intro": intro, "loop": loop,
		"loop_enabled": mode == 1}, pc)
	if not result.get("ok", false):
		return _missing(host, location, resources[0], "bgm", pc).merged(identity)
	return result.merged(identity).merged({"source_request_order": ordered})


static func _sound(host, location: Dictionary, args: Dictionary, selected: Dictionary, pc: int, fade: bool) -> Dictionary:
	var logical := int(selected.get("logical_slot", -2))
	var physical := int(selected.get("physical_slot", -1))
	var resources: Array = args.get("resources", [])
	var loop: Variant = true if fade else selected.get("loop")
	var duration := int(selected.get("duration_ms", -1)) if fade else 0
	if not loop is bool or resources.size() != 1 or duration < 0:
		return _receipt(pc, "ota_se_original_request_unbound", false)
	var state := _state(host)
	if logical == -1 and not fade and selected.get("physical_slot_source") == "story+4B0":
		physical = state.rotation
		state.rotation = 7 if physical == 10 else physical + 1
	elif not _dedicated_slot(logical, physical):
		return _receipt(pc, "ota_se_original_slot_unbound", false)
	var identity := {"logical_slot": logical, "physical_slot": physical, "use_id": int(resources.front().use_id)}
	var marks: Dictionary = state.loops
	if not args.get("se_enabled", true) or host._muted:
		if loop:
			marks[physical] = identity
		return _receipt(pc, "sound_setting_off").merged(identity)
	var resource: Dictionary = resources.front()
	var path := Chapter._path(host, location, resource, "se")
	if path.is_empty():
		return _missing(host, location, resource, "se", pc).merged(identity)
	var channel := "se:%d" % physical
	var gain_db := linear_to_db(Mixer.FLOOR_GAIN) if fade else 0.0
	var player: AudioStreamPlayer = host._start_sound(channel, path, loop, 0.0, gain_db)
	if player == null:
		return _missing(host, location, resource, "se", pc).merged(identity)
	if loop:
		marks[physical] = identity
	else:
		marks.erase(physical)
	player.set_meta(SE_META, identity)
	if fade:
		Mixer._fade(host, channel, _se_seconds(duration), 1.0, false)
	return _receipt(pc, "submitted").merged(identity).merged({"path": path, "loop": loop, "fade_ms": duration})


static func _stop_se(host, selected: Dictionary, pc: int, fade: bool) -> Dictionary:
	var logical := int(selected.get("logical_slot", -2))
	var physical := int(selected.get("physical_slot", -1))
	if not _dedicated_slot(logical, physical) and not (not fade and logical == -1 and physical == 1):
		return _receipt(pc, "ota_se_stop_slot_unbound", false)
	var duration := int(selected.get("duration_ms", -1)) if fade else 0
	if duration < 0:
		return _receipt(pc, "ota_se_fade_duration_unbound", false)
	var state := _state(host)
	state.loops.erase(physical)
	var channel := "se:%d" % physical
	var result := _receipt(pc, "stopped").merged({"logical_slot": logical, "physical_slot": physical})
	if fade:
		var old: Tween = host._sound_fades.get(channel)
		if old != null:
			old.kill()
			host._sound_fades.erase(channel)
		if host._audio.has(channel):
			Mixer._fade(host, channel, _se_seconds(duration), 0.0, true)
			result.status = "submitted"
	else:
		host._stop_sound(channel)
	return result


static func _manual_voice(host, location: Dictionary, args: Dictionary, selected: Dictionary, pc: int) -> Dictionary:
	var resources: Array = args.get("resources", [])
	if selected.get("physical_slot") != 6 or selected.get("has_named_voice_operand") != true or resources.size() != 1:
		return _receipt(pc, "ota_manual_voice_unbound", false)
	var old: AudioStreamPlayer = host._audio.get("voice")
	if (old != null and old.get_meta("ota_page_voice_active", false)
			and args.get("voice_stop_old_page", true)):
		host._stop_sound("voice")
	if old != null and is_instance_valid(old):
		old.remove_meta("ota_page_voice_active")
	host._voice_path = ""
	host._armed_voice = {}
	if not args.get("voice_enabled", true) or host._muted:
		return _receipt(pc, "voice_setting_off")
	var resource: Dictionary = resources.front()
	var path := Chapter._path(host, location, resource, "voice_manual")
	if path.is_empty():
		return _missing(host, location, resource, "voice", pc)
	var player: AudioStreamPlayer = host._start_sound("voice", path, false, 0.0, 0.0)
	if player == null:
		return _missing(host, location, resource, "voice", pc)
	player.set_meta(MANUAL_VOICE_META, true)
	return _receipt(pc, "submitted").merged({"physical_slot": 6, "use_id": int(resource.use_id), "path": path})


static func mark_page_voice(host, location: Dictionary) -> void:
	if not Compiled.owns(location):
		return
	var player: AudioStreamPlayer = host._audio.get("voice")
	if player != null and not host._voice_path.is_empty() and host._audio_paths.get("voice") == host._voice_path:
		player.set_meta("ota_page_voice_active", true)


static func _wait_timer(host, args: Dictionary, selected: Dictionary, pc: int) -> Dictionary:
	var duration := int(selected.get("duration_ms", -1))
	if duration < 0:
		return _receipt(pc, "ota_timer0_duration_unbound", false)
	var generation: int = host._generation
	var passed := 0
	var previous := Time.get_ticks_msec()
	if _input_state(args, "timer0").get("held", false):
		return _receipt(pc, "timer_skipped").merged({"owner": "timer0", "elapsed_ms": passed, "duration_ms": duration})
	while generation == host._generation:
		await host.get_tree().process_frame
		if generation != host._generation:
			break
		var now := Time.get_ticks_msec()
		if not host._audio_suspended:
			passed += now - previous
			var input := _input_state(args, "timer0")
			if input.get("abort", false):
				return _receipt(pc, "wait_aborted", false)
			if input.get("held", false) or input.get("confirm", false):
				return _receipt(pc, "timer_skipped").merged({"owner": "timer0", "elapsed_ms": passed, "duration_ms": duration})
			if passed > duration:
				return _receipt(pc, "timer_complete").merged({"owner": "timer0", "elapsed_ms": passed, "duration_ms": duration})
		previous = now
	return _receipt(pc, "superseded", false)


static func _wait_music(host, args: Dictionary, pc: int) -> Dictionary:
	var generation: int = host._generation
	var was_active := Mixer._transition_active(host)
	while generation == host._generation:
		if not host._audio_suspended:
			var input := _input_state(args, "bgm_transition")
			if input.get("abort", false):
				return _receipt(pc, "wait_aborted", false)
			if input.get("cancel", false):
				if _selected_track(host) == 0:
					host._stop_sound("bgm")
					host._stop_sound("bgm:out")
				return _receipt(pc, "transition_cancelled").merged({"owner": "bgm", "was_active": was_active})
			if not Mixer._transition_active(host):
				return _receipt(pc, "transition_complete").merged({"owner": "bgm", "was_active": was_active})
		await host.get_tree().process_frame
	return _receipt(pc, "superseded", false)


static func _wait_se(host, args: Dictionary, selected: Dictionary, pc: int) -> Dictionary:
	var logical := int(selected.get("logical_slot", -1))
	var physical := int(selected.get("physical_slot", -1))
	if not _dedicated_slot(logical, physical):
		return _receipt(pc, "ota_se_wait_slot_unbound", false)
	var channel := "se:%d" % physical
	var identity := {"owner": "se", "logical_slot": logical, "physical_slot": physical, "was_active": host._audio.has(channel)}
	var generation: int = host._generation
	var state := _state(host)
	if state.loops.has(physical):
		state.loops.erase(physical)
		host._stop_sound(channel)
		return _receipt(pc, "loop_stopped").merged(identity)
	while generation == host._generation:
		if not host._audio_suspended:
			var player: AudioStreamPlayer = host._audio.get(channel)
			if not _busy(player):
				return _receipt(pc, "slot_complete").merged(identity)
			var input := _input_state(args, "se_slot")
			if input.get("abort", false):
				return _receipt(pc, "wait_aborted", false)
			if input.get("cancel", false):
				host._stop_sound(channel)
				return _receipt(pc, "slot_cancelled").merged(identity)
		await host.get_tree().process_frame
	return _receipt(pc, "superseded", false)


static func _busy(player: AudioStreamPlayer) -> bool:
	return is_instance_valid(player) and player.stream != null \
		and (player.playing or player.get_meta("start_frame", -1) == Engine.get_process_frames())


static func _input_state(args: Dictionary, owner: String) -> Dictionary:
	var poll: Variant = args.get("wait_input")
	if poll is Callable and poll.is_valid():
		var value: Variant = poll.call(owner)
		if value is Dictionary:
			return value
	return {}


static func snapshot(host) -> Dictionary:
	return host.get_meta(STATE, {}).duplicate(true)


static func restore(host, value: Variant) -> void:
	if host.has_meta(STATE):
		host.remove_meta(STATE)
	if not value is Dictionary or value.is_empty():
		return
	var rotation := int(value.get("rotation", -1))
	var track := int(value.get("selected_track", -1))
	var loops: Variant = value.get("loops", {})
	if rotation not in [7, 8, 9, 10] or track < -1 or not loops is Dictionary:
		return
	var clean := {}
	for key: Variant in loops:
		var physical := int(str(key))
		if physical in [7, 8, 9, 10] and loops[key] is Dictionary and loops[key].get("physical_slot") == physical:
			clean[physical] = loops[key].duplicate(true)
	host.set_meta(STATE, {"rotation": rotation, "selected_track": track, "loops": clean})


static func voice_snapshot(player: AudioStreamPlayer) -> Dictionary:
	if player.has_meta(MANUAL_VOICE_META):
		return {"ota_manual_voice": true}
	if player.get_meta("ota_page_voice_active", false):
		return {"ota_page_voice_active": true}
	return {}


static func restore_voice(player: AudioStreamPlayer, value: Dictionary) -> void:
	if player == null:
		return
	if value.get("ota_manual_voice") == true:
		player.set_meta(MANUAL_VOICE_META, true)
	if value.get("ota_page_voice_active") == true:
		player.set_meta("ota_page_voice_active", true)


static func _state(host) -> Dictionary:
	if not host.has_meta(STATE):
		var loops := {}
		for slot in [7, 8, 9, 10]:
			var player: AudioStreamPlayer = host._audio.get("se:%d" % slot)
			if (player != null and player.get_meta("loop", false)
					and not player.get_meta("ot_fade", {}).get("stop", false)):
				loops[slot] = player.get_meta(SE_META, {"physical_slot": slot}).duplicate(true)
		host.set_meta(STATE, {"rotation": 7, "selected_track": -1, "loops": loops})
	return host.get_meta(STATE)


static func _selected_track(host) -> int:
	var state := _state(host)
	if state.selected_track >= 0:
		return state.selected_track
	var current: AudioStreamPlayer = host._audio.get("bgm")
	return int(current.get_meta("ot_track", 0)) if current != null else 0


static func _missing(host, location: Dictionary, resource: Dictionary, bus: String, pc: int) -> Dictionary:
	host._issue(location, resource, bus, "ota_exact_audio_unavailable")
	return _receipt(pc, "audio_unavailable").merged({"use_id": int(resource.get("use_id", -1))})


static func _dedicated_slot(logical: int, physical: int) -> bool:
	return logical in [0, 1, 2, 3] and physical == logical + 7


static func _se_seconds(duration: int) -> float:
	return float(duration if duration > 0 else 1000) / 1000.0


static func _receipt(pc: int, status: String, ok := true) -> Dictionary:
	return {"ok": ok, "status": status, "site": pc}
