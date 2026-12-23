extends RefCounted
const FastSound := preload("res://fast/sound.gd")
## Paired physical audio state for one ordinary R24 reading boundary.
const Audio := preload("res://formal/otr_audio_runtime.gd")
const SCENE := "s03_24.tob"
const CHANNELS := ["otr:bgm", "otr:bgm:out", "otr:se:8", "otr:se:9", "otr:se:11"]


static func capture(runtime, sounds: Dictionary) -> Dictionary:
	var state: Dictionary = runtime.snapshot()
	state["consumed"] = runtime.consumed.keys()
	state["fades"] = runtime.fades.duplicate(true)
	state["playing"] = {}
	for channel: String in CHANNELS:
		if sounds.has(channel):
			state.playing[channel] = sounds[channel].duplicate(true)
		else:
			# A short lane may already have reached EOF before its callback
			# has run in the host. Capture the sampled physical device.
			state.fades.erase(channel)
	for slot: int in state.lanes:
		state.lanes[slot]["active"] = state.playing.has("otr:se:%d" % slot)
	return state


static func prepare(host, saved: Dictionary, sounds: Dictionary, source, cursor: Dictionary) -> Dictionary:
	if saved.get("schema") != "otr-source-audio-reference-state/1" or saved.get("epoch") != cursor.epoch \
			or saved.get("source_owner") != cursor.source_owner or not saved.get("playing") is Dictionary \
			or not saved.get("bgm") is Dictionary or not saved.get("lanes") is Dictionary \
			or not saved.get("fades") is Dictionary or not saved.get("consumed") is Array:
		return {}
	var restores := {}
	var expected: Array = []
	var registry := {}
	var bgm_row := {}
	var outgoing := {}
	var known_se := {}
	var latest_se := {}
	for pc: int in source._audio:
		if pc >= cursor.source_pc:
			continue
		var row: Dictionary = source.audio_row(pc)
		if row.is_empty():
			return {}
		registry[row.id] = row
		expected.append("%s:%s" % [cursor.visit_id, row.id])
		if row.method == "otr_bgm_request":
			outgoing = bgm_row
			bgm_row = row
		if row.method == "otr_se_request":
			var selector: Variant = row.source_operand_values[1]
			var physical := 8 if selector == null else (9 if selector == 1 else 11)
			known_se[pc] = physical
			latest_se[physical] = row
	if expected != saved.consumed or bgm_row.is_empty():
		return {}
	var bgm: Dictionary = saved.bgm
	var phase: String = bgm.get("phase", "")
	if bgm.get("source_row_id") != bgm_row.id or bgm.get("owner") != cursor.source_owner \
			or not bgm.get("serial") is int or bgm.get("track") != int(bgm_row.source_operand_values[0]) \
			or saved.get("track") != bgm.track or phase not in ["intro", "loop", "stopped", "configuration_denied"]:
		return {}
	if phase in ["intro", "loop"]:
		if bgm_row.media.size() != 2 or bgm.get("intro_media") != bgm_row.media[0] \
				or bgm.get("loop_media") != bgm_row.media[1] or not _level(bgm.get("volume_db")):
			return {}
		var bgm_player: Variant = saved.playing.get(Audio.BG)
		var media: Dictionary = bgm_row.media[0 if phase == "intro" else 1]
		if not _device(host, restores, Audio.BG, bgm_player, media, phase == "loop") \
				or (phase == "intro" and not _physical(host, bgm_row.media[1])):
			return {}
	elif saved.playing.has(Audio.BG) or (phase == "stopped") != (bgm.track == 0):
		return {}
	if saved.playing.has(Audio.OUT):
		var player: Variant = saved.playing[Audio.OUT]
		var media := _find_media(outgoing, player)
		if not player is Dictionary or media.is_empty() or not saved.fades.has(Audio.OUT) \
				or not _device(host, restores, Audio.OUT, player, media, media == outgoing.media[1]):
			return {}
	for slot: Variant in saved.lanes:
		if not slot is int or not latest_se.has(slot):
			return {}
		var lane: Variant = saved.lanes[slot]
		var latest: Dictionary = latest_se[slot]
		if not lane is Dictionary or lane.get("owner") != cursor.source_owner \
				or lane.get("script_row_id") != latest.id or lane.get("script_source_pc") != latest.origin_site.start \
				or lane.get("script_media") != latest.media[0] or lane.get("script_mode_word") != latest.source_operand_values[3]:
			return {}
		var channel := "otr:se:%d" % slot
		var descriptor: Variant = lane.get("media")
		if descriptor is Dictionary:
			var pc: Variant = lane.get("source_pc")
			var row: Dictionary = registry.get("otr-source:%s:%d" % [SCENE, int(pc)], {}) if pc is int else {}
			if known_se.get(pc) != slot or row.is_empty() or descriptor != row.media[0] \
					or lane.get("source_mode_word") != row.source_operand_values[3] or not _physical(host, descriptor):
				return {}
			if saved.playing.has(channel) != (lane.get("active") == true):
				return {}
			if saved.playing.has(channel) and not _device(host, restores, channel, saved.playing[channel],
					descriptor, lane.source_mode_word == 1):
				return {}
		elif lane.get("active") == true or saved.playing.has(channel):
			return {}
	for channel: String in CHANNELS:
		if saved.playing.get(channel) != sounds.get(channel) or saved.playing.has(channel) != restores.has(channel):
			return {}
	if saved.playing.size() != restores.size():
		return {}
	for channel: Variant in saved.fades:
		var fade: Variant = saved.fades[channel]
		if not restores.has(channel) or not fade is Dictionary or channel not in [Audio.BG, Audio.OUT, "otr:se:11"] \
				or not fade.get("stop") is bool or fade.stop != (channel != Audio.BG) or not _level(fade.get("restore_db")):
			return {}
		var duration: Variant = fade.get("duration_ms")
		var elapsed: Variant = fade.get("elapsed_ms", 0.0)
		if not duration is int or duration <= 0 or duration > 2000 or not _number(elapsed) or elapsed < 0 or elapsed >= duration:
			return {}
		# A later save after loading may capture only the restarted tail of
		# this fade. It can be shorter than the original command.
		if channel == Audio.OUT and (bgm_row.source_operand_values[1] == null or duration > int(bgm_row.source_operand_values[1])):
			return {}
		if channel == "otr:se:11" and (not registry.has("otr-source:s03_24.tob:1515") or duration > 2000):
			return {}
	return {"state":saved, "devices":restores, "registry":registry}


static func apply(host, runtime, plan: Dictionary, owner: Dictionary) -> bool:
	if not runtime.bind_owner(owner.epoch, owner.source_owner):
		return false
	var saved: Dictionary = plan.state
	runtime.program.rows = plan.registry.duplicate()
	runtime.track = saved.track
	runtime.bgm = saved.bgm.duplicate(true)
	runtime.serial = maxi(runtime.serial, int(runtime.bgm.serial)) + 1
	runtime.bgm["serial"] = runtime.serial
	runtime.lanes = saved.lanes.duplicate(true)
	for key: String in saved.consumed:
		runtime.consumed[key] = true
	for slot: int in runtime.lanes:
		var media: Dictionary = runtime.lanes[slot].get("media", {})
		if not media.is_empty():
			runtime.retained_buffers[slot] = runtime._stream(host, media)
	for channel: String in plan.devices:
		var pin: Dictionary = plan.devices[channel]
		if host._muted:
			if channel.begins_with("otr:se:"):
				runtime.lanes[int(channel.get_slice(":", 2))].active = false
			continue
		var sound: Dictionary = pin.sound
		var player: AudioStreamPlayer = runtime._start(host, channel, pin.media, sound.loop, sound.volume_db, sound.position)
		if player == null:
			return false
		if channel == Audio.BG and runtime.bgm.phase == "intro":
			var stamp: int = runtime.bgm.serial
			player.finished.connect(func(): runtime._bgm_finished(host, player, stamp), CONNECT_ONE_SHOT)
		if channel.begins_with("otr:se:"):
			var slot := int(channel.get_slice(":", 2))
			var pc: int = runtime.lanes[slot].source_pc
			player.finished.connect(func():
				# The host's finished callback retires the device first.
				# The logical lane still belongs to this original request.
				if runtime.epoch == owner.epoch and runtime.source_owner == owner.source_owner \
						and runtime.lanes.get(slot, {}).get("source_pc") == pc:
					runtime.lanes[slot].active = false
					runtime._cancel_fade(channel), CONNECT_ONE_SHOT)
		var fade: Dictionary = saved.fades.get(channel, {})
		if not fade.is_empty():
			var remaining := maxi(1, ceili(float(fade.duration_ms) - float(fade.get("elapsed_ms", 0.0))))
			runtime._fade(host, channel, remaining, -100.0 if fade.stop else float(fade.restore_db), fade.stop, fade.restore_db)
	if host._muted and runtime.bgm.phase in ["intro", "loop"]:
		runtime.bgm.phase = "configuration_denied"
	return true


static func _find_media(row: Dictionary, player: Variant) -> Dictionary:
	if not player is Dictionary:
		return {}
	for pin: Dictionary in row.get("media", []):
		if player.get("path") == pin.path:
			return pin
	return {}


static func _physical(host, media: Dictionary) -> bool:
	var path: String = media.path
	var digest: String = media.sha256
	if path != "res://media/%s/%s.ogg" % [digest.left(2), digest] \
			or FastSound.hash_file(host._catalog.physical_path(path)) != digest:
		return false
	return host._catalog.audio(path) is AudioStreamOggVorbis


static func _device(host, devices: Dictionary, channel: String, sound: Variant, media: Dictionary, loop: bool) -> bool:
	if not sound is Dictionary or sound.get("path") != media.path or sound.get("loop") != loop \
			or not _level(sound.get("volume_db")) or not _number(sound.get("position")) or not _physical(host, media):
		return false
	var playback := float(sound.position)
	if playback < 0.0 or playback > host._catalog.audio(media.path).get_length() + 0.05:
		return false
	devices[channel] = {"sound":sound,"media":media}
	return true


static func _number(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value))


static func _level(value: Variant) -> bool:
	return _number(value) and float(value) >= -120.0 and float(value) <= 24.0
