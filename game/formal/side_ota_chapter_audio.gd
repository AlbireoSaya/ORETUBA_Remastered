extends RefCounted
const FastSound := preload("res://fast/sound.gd")

const Program = preload("res://formal/side_ota_chapter_program.gd")
const Compiled = preload("res://formal/ota_compiled_program.gd")
const Mixer = preload("res://formal/presentation_audio_ot.gd")
const SE_META := &"ota_live_se"


static func run(host, location: Dictionary, action: Dictionary) -> Dictionary:
	var scene: String = location.get("scene", "")
	var origin: Dictionary = action.get("origin", {})
	var site: Dictionary = origin.get("site", {})
	var pc := int(site.get("offset", -1))
	var opcode := int(site.get("opcode", -1))
	var expected_sha := Program.original_tob_sha(scene)
	var trusted: bool = Compiled.admits(location, action) if Compiled.owns(location) else (
		not expected_sha.is_empty() and origin.get("source_sha256") == expected_sha)
	if (location.get("source") != "OTA" or not trusted
			or location.get("step") != Program.action_id(scene, pc) or action.get("id") != location.get("step")
			or action.get("native_dispatched") != true or origin.get("system") != "OTA"
			or site.get("coordinate") != "TOB_FILE"
			or String(site.get("record_sha256", "")).length() != 64 or not opcode in Program.AUDIO):
		return _failure("ota_audio_original_position_unbound", pc)
	if not Compiled.owns(location) and Program.BRANCH_AUDIO.has(scene) and not Program.branch_audio_bound(scene, action):
		return _failure("ota_audio_original_position_unbound", pc)
	var args: Dictionary = action["args"]
	match opcode:
		24:
			return _arm_voice(host, location, args, pc)
		115:
			return _switch_music(host, location, args, pc)
		116:
			return await _wait_music(host, pc)
		118:
			return _play_se(host, location, args, pc)
		120, 121:
			return _stop_se(host, args, pc, opcode == 120)
	return _failure("ota_audio_original_operation_unbound", pc)


static func _arm_voice(host, location: Dictionary, args: Dictionary, pc: int) -> Dictionary:
	var selected: Dictionary = args.get("performance", {}).get("selected", {})
	var voice_rows: Array = args.get("resources", [])
	var line: String = args.get("story_step", "")
	if selected.get("physical_slot") != 6 or not line.begins_with("line-"):
		return _failure("ota_unbound_voice_candidate", pc)
	host._armed_voice = {}
	if location.get("scene") == Program.CONTINUOUS_SCENE and selected.get("has_named_voice_operand") == false \
			and voice_rows.is_empty() and pc in [6557, 6657, 6979, 7078]:
		return _ok("no_named_voice_operand", pc).merged({"physical_slot": 6})
	if selected.get("has_named_voice_operand") != true or voice_rows.size() != 1:
		return _failure("ota_unbound_voice_candidate", pc)
	if not args.get("voice_enabled", true) or host._muted:
		return _ok("voice_setting_off", pc)
	var path := _path(host, location, voice_rows.front(), "voice_line")
	if path.is_empty():
		host._issue(location, voice_rows.front(), "voice", "ota_exact_voice_unavailable")
		return _ok("voice_unavailable", pc)
	host._armed_voice = {"step": line, "source": "OTA", "scene": location["scene"], "path": path}
	return _ok("armed", pc).merged({"use_id": int(voice_rows.front().use_id), "physical_slot": 6, "path": path})


static func _switch_music(host, location: Dictionary, args: Dictionary, pc: int) -> Dictionary:
	var request: Dictionary = args.get("performance", {}).get("selected", {})
	var track := int(request.get("track", -1))
	var duration := int(request.get("duration_ms", -1))
	if (track < 0 or duration < 0 or int(request.get("mode", -1)) != 1):
		return _failure("ota_bgm_request_unbound", pc)
	if host._muted:
		return _ok("muted", pc)
	if track == 0:
		return Mixer._stop(host, {"fade_ms": duration}, pc).merged({"selected_track": 0, "fade_ms": duration})
	var pair: Array = args.get("resources", [])
	var ordered: Array = args.get("performance", {}).get("source_request_order", [])
	if pair.size() != 2 or ordered.size() != 2 or pair[0].use_id != ordered[1] or pair[1].use_id != ordered[0]:
		return _failure("ota_bgm_original_pair_order_unbound", pc)
	var intro := _path(host, location, pair[0], "bgm")
	var loop := _path(host, location, pair[1], "bgm")
	if intro.is_empty() or loop.is_empty():
		return _failure("ota_bgm_original_pair_unavailable", pc)
	return Mixer._play(host, {"track": track, "fade_ms": duration, "intro": intro, "loop": loop,
		"loop_enabled": true}, pc).merged({"selected_track": track, "source_request_order": ordered})


static func _wait_music(host, pc: int) -> Dictionary:
	var generation: int = host._generation
	var was_active := Mixer._transition_active(host)
	while Mixer._transition_active(host) and generation == host._generation:
		await host.get_tree().process_frame
	if generation != host._generation:
		return _failure("superseded", pc)
	return _ok("transition_complete", pc).merged({"owner": "bgm", "was_active": was_active})


static func _play_se(host, location: Dictionary, args: Dictionary, pc: int) -> Dictionary:
	var selected: Dictionary = args.get("performance", {}).get("selected", {})
	var logical := int(selected.get("logical_slot", -1))
	var slot := int(selected.get("physical_slot", -1))
	var resources: Array = args.get("resources", [])
	if logical not in [0, 3] or slot != logical + 7 or resources.size() != 1 or not selected.get("loop") is bool:
		return _failure("ota_se_original_slot_unbound", pc)
	if not args.get("se_enabled", true) or host._muted:
		return _ok("sound_setting_off", pc).merged({"logical_slot": logical, "physical_slot": slot})
	var use: Dictionary = resources.front()
	var path := _path(host, location, use, "se")
	var channel := "se:%d" % slot
	if path.is_empty():
		host._issue(location, use, "se", "ota_exact_se_unavailable")
		return _ok("audio_unavailable", pc)
	var player: AudioStreamPlayer = host._start_sound(channel, path, selected.loop, 0.0, 0.0)
	if player == null:
		host._issue(location, use, "se", "ota_exact_se_decode_failed")
		return _ok("audio_unavailable", pc)
	var identity := {"logical_slot": logical, "physical_slot": slot, "use_id": int(use.use_id)}
	player.set_meta(SE_META, identity)
	return _ok("submitted", pc).merged(identity).merged({"path": path, "loop": selected.loop})


static func _stop_se(host, args: Dictionary, pc: int, fade: bool) -> Dictionary:
	var selected: Dictionary = args.get("performance", {}).get("selected", {})
	var logical := int(selected.get("logical_slot", -1))
	var slot := int(selected.get("physical_slot", -1))
	if logical not in [0, 3] or slot != logical + 7:
		return _failure("ota_se_stop_slot_unbound", pc)
	var channel := "se:%d" % slot
	var task := _ok("stopped", pc).merged({"logical_slot": logical, "physical_slot": slot})
	if fade:
		var duration := int(selected.get("duration_ms", -1))
		if duration < 0:
			return _failure("ota_se_fade_duration_unbound", pc)
		if host._audio.has(channel):
			var seconds := float(duration if duration > 0 else 1000) / 1000.0
			Mixer._fade(host, channel, seconds, 0.0, true)
			task["status"] = "submitted"
	else:
		host._stop_sound(channel)
	return task


static func repair_legacy_snapshot(host, value: Dictionary, context: Dictionary) -> Dictionary:
	if context.is_empty() or host._catalog == null:
		return value
	var scene: Dictionary = context.reference
	var ops: Dictionary = context.ops
	var output: Dictionary = host._catalog.migrate_saved_media(value.duplicate(true))
	var sounds: Dictionary = output.get_or_add("sounds", {})
	var music: Dictionary = ops.get("music", {})
	if not music.is_empty():
		_repair_old_music(host, scene, music, output, sounds)
	var voice: Dictionary = ops.get("voice", {})
	var correct_voice := ""
	if not voice.is_empty() and voice.args.resources.size() == 1 and context.get("voice_enabled", true):
		correct_voice = _path(host, _location(scene, voice), voice.args.resources.front(), "voice_line")
	output["voice"] = correct_voice
	output["armed_voice"] = {}
	var stock_voice: Dictionary = sounds.get("voice", {})
	if not stock_voice.is_empty() and not correct_voice.is_empty():
		if stock_voice.get("path") != correct_voice:
			stock_voice["position"] = 0.0
		stock_voice["path"] = correct_voice
	elif not context.get("voice_enabled", true) or (scene.get("scene") == Program.CONTINUOUS_SCENE
			and not voice.is_empty() and voice.args.resources.is_empty()):
		sounds.erase("voice")
	var retire: Dictionary = ops.get("retire_old_se", {})
	if not retire.is_empty():
		var expected := _path(host, _location(scene, retire), retire.args.resources.front(), "se")
		var expected_hash := _resource_sha(host, expected)
		for slot: String in sounds.keys():
			if slot.begins_with("se:") and not expected_hash.is_empty() \
					and _resource_sha(host, sounds[slot].get("path", "")) == expected_hash:
				sounds.erase(slot)
	return output


static func _repair_old_music(host, scene: Dictionary, music: Dictionary, output: Dictionary, sounds: Dictionary) -> void:
	var selected: Dictionary = music.args.performance.get("selected", {})
	var track := int(selected.get("track", -1))
	if track == 0:
		sounds.erase("bgm")
		sounds.erase("bgm:out")
		output["bgm_successor"] = ""
		return
	var resources: Array = music.args.get("resources", [])
	if track < 0 or resources.size() != 2:
		return
	var site := int(music.origin.site.offset)
	var where := _location(scene, music)
	var intro := _path(host, where, resources[0], "bgm")
	var loop := _path(host, where, resources[1], "bgm")
	if intro.is_empty() or loop.is_empty():
		return
	var previous: Dictionary = sounds.get("bgm", {})
	var interval: float = float(previous.get("position", 0.0))
	var playing_loop: bool = previous.get("path") == loop
	var phase: Dictionary = previous.duplicate(true)
	if previous.get("path") not in [intro, loop]:
		interval = 0.0
		phase = {}
		sounds.erase("bgm:out")
	phase.merge({"path": loop if playing_loop else intro, "loop": playing_loop,
		"position": interval, "volume_db": float(previous.get("volume_db", 0.0)),
		"ot_track": track, "ot_site": site}, true)
	sounds["bgm"] = phase
	output["bgm_successor"] = "" if playing_loop else loop


static func apply_restore_settings(value: Dictionary, context: Dictionary) -> Dictionary:
	var voice_enabled: bool = context.get("voice_enabled", true)
	var se_enabled: bool = context.get("se_enabled", true)
	if voice_enabled and se_enabled:
		return value
	var result := value.duplicate(true)
	var sounds: Dictionary = result.get("sounds", {})
	if not voice_enabled:
		result["voice"] = ""
		result["armed_voice"] = {}
		sounds.erase("voice")
	if not se_enabled:
		for channel: String in sounds.keys():
			if channel.begins_with("se:"):
				sounds.erase(channel)
	return result


static func _location(scene: Dictionary, cue: Dictionary) -> Dictionary:
	return {"source": scene.source, "scene": scene.scene, "step": cue.id}


static func _resource_sha(host, path: String) -> String:
	var physical: String = host._catalog.physical_path(path)
	if not physical.is_empty() and FastSound.exists(physical):
		return FastSound.hash_file(physical)
	return ""


static func snapshot_fields(player: AudioStreamPlayer, tween: Tween) -> Dictionary:
	if not player.has_meta(SE_META):
		return {}
	var fields := {"ota_se": player.get_meta(SE_META)}
	if player.has_meta("ot_fade") and tween != null and tween.is_valid():
		var fade: Dictionary = player.get_meta("ot_fade").duplicate()
		fade["duration"] = maxf(0.0, float(fade.duration) - tween.get_total_elapsed_time())
		fields["ota_se_fade"] = fade
	return fields


static func restore_fields(host, channel: String, player: AudioStreamPlayer, fields: Dictionary) -> void:
	var se: Variant = fields.get("ota_se")
	if player == null or not se is Dictionary or channel != "se:%d" % int(se.get("physical_slot", -1)):
		return
	player.set_meta(SE_META, se)
	var fade: Dictionary = fields.get("ota_se_fade", {})
	if not fade.is_empty():
		Mixer._fade(host, channel, float(fade.duration), float(fade.target), fade.stop)


static func _path(host, location: Dictionary, resource: Dictionary, role: String) -> String:
	if resource.get("kind") != "audio" or resource.get("role") != role:
		return ""
	var wanted := {"asset_key": resource.get("asset_key"), "use_id": resource.get("use_id"), "site": resource.get("site")}
	var result: Dictionary = host._catalog.find(location, wanted, "audio", true)
	var canonical: String = resource.get("r05", {}).get("canonical_id", "")
	if Compiled.owns(location):
		canonical = Compiled.resource_canonical(resource)
	elif Program.BRANCH_AUDIO.has(location.get("scene")):
		var binding: Dictionary = resource.get("asset_binding", {})
		if binding.get("status") != "selected_original":
			return ""
		canonical = binding.get("canonical_id", "")
	if canonical.is_empty() or result.get("status") != "staged" or result.get("r05_canonical_id") != canonical:
		return ""
	return result.get("files", {}).get("main", "")


static func _ok(status: String, site: int) -> Dictionary:
	return {"ok": true, "status": status, "site": site}


static func _failure(status: String, site: int) -> Dictionary:
	return {"ok": false, "status": status, "site": site}
