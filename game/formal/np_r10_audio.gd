extends RefCounted

signal native_audio_event(event: Dictionary)

const GRAPH_SHA := "528a2c9de65cad52d4759383f6c04df24a701bb93b9a2f6a0268e65776ff3733"
const Fields := preload("res://formal/receipt_fields.gd")
const SNAPSHOT_SCHEMA := "np-r10-audio-state/1"
const PAIR_LANES := [0, 1, 4]
const SHORT_LANES := [16, 17, 18]
const VOICE_LANE := 24
const PAIR_STAGES := ["intro", "loop"]
const STREAM_CACHE_SIZE := 32
const REQUEST_KEYS := ["graph_sha256", "node", "request", "epoch", "visit_id", "frame_id"]


class LaneClock extends Node:
	var step: Callable

	func _process(delta: float) -> void:
		if step.is_valid():
			step.call(delta)


var _owner: WeakRef
var _resolve_asset: Callable
var _clock: LaneClock
var _prepared: Dictionary = {}
var _lanes: Dictionary = {}
var _streams: Dictionary = {}
var _last_voice: Dictionary = {}
var _paused := false
var _muted := false
var _serial := 0


func configure(owner: Node, asset_resolver: Callable, muted := false) -> void:
	_owner = weakref(owner)
	_resolve_asset = asset_resolver
	_muted = muted
	_clock = LaneClock.new()
	_clock.name = "NPR10AudioClock"
	_clock.step = _tick
	owner.add_child(_clock)


func run(location: Dictionary, action: Dictionary, _context_provider: Variant = null) -> Dictionary:
	var request: Dictionary = action.get("np_request", {})
	var args: Dictionary = action.get("args", {})
	if action.get("command") != "np.r10.device" or not _owns(location, request, args):
		return _fail(request, "np_audio_request_identity")
	var semantic: Dictionary = args.get("semantics", {})
	var stage := String(args.get("receipt_kind", ""))
	match stage:
		"audio.prepare_pair":
			return _prepare(request, args, semantic)
		"audio.enable_prepared_pair":
			return _enable(request, args.get("prepared_request", {}), semantic)
		"audio.fade_dispatch":
			return _fade(request, String(args.get("operation", "")), semantic)
		"audio.stop_request":
			return _stop(request, String(args.get("operation", "")), semantic)
		"audio.queue_dispatch":
			return _short(request, args, semantic)
		"voice.original_1a8", "voice.first_miss":
			return _voice(request, args, semantic)
	return _fail(request, "np_audio_unsupported_stage")


func _prepare(request: Dictionary, args: Dictionary, semantic: Dictionary) -> Dictionary:
	var pair: Dictionary = semantic.get("pair", {})
	var lane := int(pair.get("physical_lane", -1))
	var order: Array = semantic.get("source_push_order", [])
	var logical := int(pair.get("logical_lane", -1))
	var group := String(pair.get("group", ""))
	if semantic.get("rule") != "paired_audio" or lane not in PAIR_LANES or order.size() != 6 \
			or int(order[0]) != logical or int(order[3]) != 1 \
			or not ((group == "bgm" and lane == logical) or (group == "stream_se" and lane == logical + 4)):
		return _fail(request, "np_audio_pair_contract")
	var ids: Array = [int(pair["intro_use_id"]), int(pair["loop_use_id"])]
	var rows := _use_rows(args, request, ids)
	if rows.size() != 2:
		return _fail(request, "np_audio_pair_media")
	var key := str(lane)
	var names: Array = [order[1], order[2]]
	var active: Dictionary = _lanes.get(key, {})
	var reuse: bool = active.get("source_row_valid", false) and active.get("pair_names") == names
	var reused_owner: Dictionary = active["request"] if reuse else {}
	_prepared.erase(key)
	if not reuse:
		_retire(key)
	var durations: Array[float] = []
	for row: Dictionary in rows:
		var original := _stream(row)
		if original == null:
			return _fail(request, "np_audio_pair_prepare_decode")
		durations.append(original.get_length())
	var gain := float(order[4]) / 100.0
	_prepared[key] = {"request": request.duplicate(true), "lane": lane, "rows": rows,
		"gain": gain, "fade_in_ms": float(order[5]), "durations": durations, "pair_names": names,
		"reused_owner": reused_owner.duplicate(true),
		"shared_loop": rows[0].get("asset_key") == rows[1].get("asset_key")}
	return _receipt(request, "prepared", "prepared", {"lane": lane, "use_ids": ids,
		"duration_s": durations, "prepared": true, "enabled": false, "active_pair_retained": reuse})


func _enable(request: Dictionary, prepared_request: Variant, semantic: Dictionary) -> Dictionary:
	var pair: Dictionary = semantic.get("pair", {})
	var lane := int(pair.get("physical_lane", -1))
	var key := str(lane)
	var pending: Dictionary = _prepared.get(key, {})
	if pending.is_empty() or prepared_request != pending["request"] or not _same_owner(request, pending["request"]) \
			or request["request"] == pending["request"]["request"] or pending["rows"].size() != 2:
		return _fail(request, "np_audio_enable_no_owned_preparation")
	var expected: Array = [int(pair["intro_use_id"]), int(pair["loop_use_id"])]
	if _ids(pending["rows"]) != expected:
		return _fail(request, "np_audio_enable_pair_changed")
	var prior_owner: Dictionary = pending.get("reused_owner", {})
	if not prior_owner.is_empty():
		var active: Dictionary = _lanes.get(key, {})
		if active.get("request") != prior_owner or active.get("source_row_valid") != true:
			return _fail(request, "np_audio_reused_pair_lost_owner")
		var updated_gain: float = pending["gain"]
		var gain_changed: bool = not is_equal_approx(float(active["source_gain"]), updated_gain)
		if gain_changed:
			active["source_gain"] = updated_gain
			active["envelope"] = _envelope(float(active["gain"]), updated_gain, 200.0, "gain")
		_prepared.erase(key)
		return _receipt(request, "enabled", "enabled", {"lane": lane, "use_ids": expected,
			"prepared_request": pending["request"]["request"], "prepared": true, "enabled": true,
			"duration_s": pending["durations"], "active_pair_retained": true, "new_playback": false,
			"gain_change_ms": 200 if gain_changed else 0, "playing_use_id": active["rows"][active["play_index"]]["use_id"]})
	var fade_ms := float(pending["fade_in_ms"])
	var shared: bool = pending.get("shared_loop", false)
	var slot := _slot(request, pending["rows"], "loop" if shared else "intro", float(pending["gain"]))
	slot["shared_loop"] = shared
	slot["pair_names"] = pending.get("pair_names", []).duplicate()
	slot["source_gain"] = float(pending["gain"])
	slot["source_row_valid"] = true
	if fade_ms > 0.0:
		slot["gain"] = 0.0
		slot["envelope"] = _envelope(0.0, float(pending["gain"]), fade_ms, "gain")
	if not _install(key, slot, 0.0):
		return _fail(request, "np_audio_enable_rejected")
	_prepared.erase(key)
	return _receipt(request, "enabled", "enabled", {"lane": lane, "use_ids": expected,
		"prepared_request": pending["request"]["request"], "prepared": true, "enabled": true,
		"duration_s": pending["durations"], "playing_use_id": expected[0], "new_playback": true, "shared_loop": shared})


func _voice(request: Dictionary, args: Dictionary, semantic: Dictionary) -> Dictionary:
	var voice: Dictionary = semantic.get("voice", {})
	var use_id := int(voice.get("use_id", -1))
	if int(voice.get("lane", -1)) != VOICE_LANE or use_id < 0:
		return _fail(request, "np_voice_source_contract")
	if semantic.get("rule") == "voice_first_miss":
		var missing := _use_rows(args, request, [use_id], false)
		if missing.size() != 1 or missing[0].get("selection_status") != "missing":
			return _fail(request, "np_voice_missing_identity")
		_last_voice = {}
		return _receipt(request, "original_voice_first_miss", "accepted", {
			"lane": VOICE_LANE, "voice_use_id": use_id, "source_status": 0,
			"new_playback": false, "show_dialog": false, "preserved_other_lanes": true})
	if semantic.get("rule") != "voice_present":
		return _fail(request, "np_voice_source_contract")
	var rows := _use_rows(args, request, [use_id])
	if rows.size() != 1:
		return _fail(request, "np_voice_first_lookup_failed")
	var source_state: Dictionary = args.get("source_state", {})
	if source_state.get("voice_enabled", true) == false:
		_last_voice = {}
		return _receipt(request, "original_voice_disabled", "accepted", {
			"lane": VOICE_LANE, "voice_use_id": use_id, "source_status": 0, "new_playback": false})
	var order: Array = semantic.get("source_push_order", [])
	if order.size() != 4:
		return _fail(request, "np_voice_operands")
	var stream := _stream(rows[0])
	var duration := int(voice.get("original_duration_basis_ms", -1))
	if stream == null or duration <= 0:
		return _fail(request, "np_voice_second_lookup_or_prepare_failed")
	var wait_for_voice: bool = source_state.get("voice_wait_enabled", false) == true
	var slot := _slot(request, rows, "voice", float(order[2]) / 128.0)
	slot["page_voice_deadline_ms"] = duration
	slot["voice_wait_preference"] = wait_for_voice
	if not _install(str(VOICE_LANE), slot, 0.0):
		return _fail(request, "np_voice_enable_rejected")
	_last_voice = request.duplicate(true)
	return _receipt(request, "original_voice_enabled", "accepted", {"lane": VOICE_LANE,
		"new_playback": true, "voice_use_id": use_id, "source_status": duration,
		"original_duration_ms": duration, "audio_length_ms": int(round(stream.get_length() * 1000.0)),
		"voice_wait_enabled": wait_for_voice, "page_voice_wait_ms": duration if wait_for_voice else 0})


func _short(request: Dictionary, args: Dictionary, semantic: Dictionary) -> Dictionary:
	var order: Array = semantic.get("source_push_order", [])
	var lane := int(semantic.get("short_effect_physical_lane", -1))
	if order.size() != 6 or lane not in SHORT_LANES or lane != int(order[0]) + 16 \
			or int(order[3]) != 64 or int(order[4]) not in [0, 2]:
		return _fail(request, "np_audio_short_operand")
	var count := 1 if int(order[4]) == 0 else 2
	var rows := _use_rows(args, request, semantic.get("asset_uses", []))
	if rows.size() != count:
		return _fail(request, "np_audio_short_media")
	for row: Dictionary in rows:
		if _stream(row) == null:
			return _fail(request, "np_audio_short_prepare_failed")
	var slot := _slot(request, rows, "short", float(order[2]) / 128.0)
	slot["repeat_ms"] = float(order[5])
	slot["repeat_left_ms"] = float(order[5]) if count == 2 else -1.0
	if not _install(str(lane), slot, 0.0):
		return _fail(request, "np_audio_short_enable_failed")
	return _receipt(request, "short_submitted", "accepted", {"lane": lane, "count": count,
		"interval_ms": order[5], "use_ids": _ids(rows)})


func _fade(request: Dictionary, operation: String, semantic: Dictionary) -> Dictionary:
	var order: Array = semantic.get("source_push_order", [])
	if order.size() < 2:
		return _fail(request, "np_audio_fade_operand")
	var short := String(semantic.get("rule", "")) == "short_audio_fade"
	var lane := _physical_lane(operation, int(order[0]))
	if lane < 0 or (short and (lane not in SHORT_LANES or order.size() != 2)) \
			or (not short and (lane not in PAIR_LANES or order.size() != 3 or int(order[2]) != 0)):
		return _fail(request, "np_audio_fade_lane")
	var key := str(lane)
	var slot: Dictionary = _lanes.get(key, {})
	if slot.is_empty():
		return _receipt(request, "fade_no_active_lane", "accepted", {"lane": lane, "active": false})
	slot["repeat_left_ms"] = -1.0
	if not short:
		slot["source_row_valid"] = false
	slot["envelope"] = _envelope(float(slot["gain"]), 0.0, float(order[1]), "short_out" if short else "pair_out")
	return _receipt(request, "fade_dispatched", "accepted", {"lane": lane, "active": true,
		"duration_ms": order[1], "foreground_wait": false})


func _stop(request: Dictionary, operation: String, semantic: Dictionary) -> Dictionary:
	var order: Array = semantic.get("source_push_order", [])
	var lane := _physical_lane(operation, int(order[0])) if order.size() == 1 else -1
	if lane < 0:
		return _fail(request, "np_audio_stop_lane")
	var key := str(lane)
	var slot: Dictionary = _lanes.get(key, {})
	var active := not slot.is_empty()
	_prepared.erase(key)
	if active and lane in PAIR_LANES:
		slot["source_row_valid"] = false
		slot["mute_envelope"] = _envelope(float(slot["modulation"]), 0.0, 400.0, "retire_mute")
		return _receipt(request, "pair_stop_mute_dispatched", "accepted",
			{"lane": lane, "active": true, "released": false, "logical_released": true, "mute_ms": 400})
	_retire(key)
	return _receipt(request, "stopped" if active else "stop_no_active_lane", "accepted", {"lane": lane,
		"active": active, "released": true, "logical_released": true})


func _physical_lane(operation: String, logical: int) -> int:
	if operation.ends_with("StreamSE"):
		return logical + 4 if logical == 0 else -1
	if operation.ends_with("BGM"):
		return logical if logical in [0, 1] else -1
	if operation.ends_with("SE"):
		return logical + 16 if logical in [0, 1, 2] else -1
	return -1


func _slot(request: Dictionary, rows: Array, stage: String, gain: float) -> Dictionary:
	return {"request": request.duplicate(true), "rows": rows.duplicate(true), "stage": stage,
		"play_index": 0, "gain": gain, "modulation": 1.0, "envelope": {}, "mute_envelope": {},
		"repeat_left_ms": -1.0, "repeat_ms": 0.0}


func _install(key: String, slot: Dictionary, position: float, start := true) -> bool:
	var row: Dictionary = slot["rows"][slot["play_index"]]
	var stream := _stream(row)
	var host: Node = _owner.get_ref() if _owner != null else null
	if stream == null or host == null or position >= stream.get_length():
		return false
	var instance := _playback_stream(stream, slot["stage"] == "loop")
	if instance == null:
		return false
	_retire(key)
	_serial += 1
	var player := AudioStreamPlayer.new()
	if key == str(VOICE_LANE):
		player.bus = "FormalVoice"
	elif key in ["0", "1"] and slot["stage"] in PAIR_STAGES:
		if Engine.has_meta(&"wingless_movie_recording"):
			player.set_meta("j1_story_music", "np:bgm:" + key)
		else:
			player.bus = "FormalMusic"
	elif not Engine.has_meta(&"wingless_movie_recording"):
		player.bus = "FormalEffect"
	player.name = "NPR10Audio_%s_%d" % [key, _serial]
	host.add_child(player)
	player.stream = instance
	slot["player"] = player
	slot["serial"] = _serial
	_lanes[key] = slot
	_apply_gain(slot)
	player.finished.connect(_finished.bind(key, _serial))
	if not start:
		return true
	player.play(position)
	player.stream_paused = _paused
	if not player.playing:
		_retire(key)
		return false
	return true


func _playback_stream(original: AudioStream, loop: bool) -> AudioStream:
	if not original is AudioStreamOggVorbis:
		return null
	var stream := original.duplicate() as AudioStreamOggVorbis
	stream.loop = loop
	stream.loop_offset = 0.0
	return stream


func _finished(key: String, serial: int) -> void:
	var slot: Dictionary = _lanes.get(key, {})
	if slot.get("serial") != serial:
		return
	if slot["stage"] == "intro":
		slot["stage"] = "loop"
		slot["play_index"] = 1
		var request: Dictionary = slot["request"]
		if not _install(key, slot, 0.0):
			_retire(key)
			native_audio_event.emit(_fail(request, "np_audio_loop_enable_failed"))
			return
		native_audio_event.emit(_receipt(request, "audio.original_intro_boundary", "enabled", {
			"lane": int(key), "from_use_id": slot["rows"][0]["use_id"], "loop_use_id": slot["rows"][1]["use_id"],
			"native_eof": true, "playing": true}))
	elif float(slot["repeat_left_ms"]) < 0.0:
		_retire(key)
	else:
		slot["waiting_repeat"] = true


func _envelope(from: float, target: float, duration_ms: float, mode: String) -> Dictionary:
	return {"from": from, "target": target, "duration_ms": duration_ms, "elapsed_ms": 0.0, "mode": mode}


func _tick(delta: float) -> void:
	if _paused:
		return
	var ms := delta * 1000.0
	for key: String in _lanes.keys():
		var slot: Dictionary = _lanes[key]
		var envelope: Dictionary = slot["envelope"]
		var mute: Dictionary = slot.get("mute_envelope", {})
		var volume_changed := false
		if not envelope.is_empty():
			var amount := _envelope_progress(envelope, ms)
			var gain := lerpf(float(envelope["from"]), float(envelope["target"]), amount)
			if envelope["mode"] == "retire_mute":
				slot["modulation"] = gain
			else:
				slot["gain"] = gain
			volume_changed = true
			if amount >= 1.0:
				match envelope["mode"]:
					"pair_out":
						slot["envelope"] = {}
						if mute.is_empty():
							slot["mute_envelope"] = _envelope(float(slot["modulation"]), 0.0, 50.0, "retire_mute")
					"short_out", "retire_mute":
						_retire(key)
						continue
					_:
						slot["envelope"] = {}
		if not mute.is_empty():
			var amount := _envelope_progress(mute, ms)
			slot["modulation"] = lerpf(float(mute["from"]), float(mute["target"]), amount)
			if amount >= 1.0:
				_retire(key)
				continue
			volume_changed = true
		if volume_changed:
			_apply_gain(slot)
		if float(slot["repeat_left_ms"]) >= 0.0:
			slot["repeat_left_ms"] = float(slot["repeat_left_ms"]) - ms
			if float(slot["repeat_left_ms"]) <= 0.0:
				slot["repeat_left_ms"] = -1.0
				slot["play_index"] = 1
				slot.erase("waiting_repeat")
				if _install(key, slot, 0.0):
					native_audio_event.emit(_receipt(slot["request"], "audio.short_repeat_started", "accepted",
						{"lane": int(key), "use_id": slot["rows"][1]["use_id"]}))


func _envelope_progress(envelope: Dictionary, ms: float) -> float:
	envelope["elapsed_ms"] = float(envelope["elapsed_ms"]) + ms
	var duration := float(envelope["duration_ms"])
	return 1.0 if duration == 0.0 else minf(1.0, float(envelope["elapsed_ms"]) / duration)


func _apply_gain(slot: Dictionary) -> void:
	var player: AudioStreamPlayer = slot["player"]
	var gain := float(slot["gain"]) * float(slot["modulation"])
	if slot["stage"] in PAIR_STAGES:
		# NP's source volume and mute are separate 0..128 banks. The other two
		# banks use full gain for this product's default mixer configuration.
		var source_gain := int(round(float(slot["gain"]) * 100.0))
		var mute := int(round(float(slot["modulation"]) * 128.0))
		var atten := int(float(256 - source_gain - mute) * 0.375)
		gain = 0.0 if atten >= 48 else db_to_linear(-float(atten))
	player.volume_linear = 0.0 if _muted else gain


func _retire(key: String) -> void:
	var old: Dictionary = _lanes.get(key, {})
	if old.is_empty():
		return
	_lanes.erase(key)
	var player: AudioStreamPlayer = old["player"]
	if is_instance_valid(player):
		player.stop()
		player.stream = null
		player.queue_free()


func set_paused(paused: bool) -> void:
	_paused = paused
	for slot: Dictionary in _lanes.values():
		slot["player"].stream_paused = paused


func set_muted(muted: bool) -> void:
	_muted = muted
	for slot: Dictionary in _lanes.values():
		_apply_gain(slot)


func voice_status(use_id := -1) -> Dictionary:
	var result := {"active": false, "matched": false, "voice_use_id": -1,
		"position_ms": 0.0, "remaining_ms": 0.0, "deadline_remaining_ms": 0.0, "voice_wait_preference": false}
	var slot: Dictionary = _lanes.get(str(VOICE_LANE), {})
	if slot.is_empty():
		return result
	var player: AudioStreamPlayer = slot["player"]
	result["active"] = player.playing
	result["voice_use_id"] = int(slot["rows"][0]["use_id"])
	result["position_ms"] = player.get_playback_position() * 1000.0
	result["matched"] = (use_id < 0 or use_id == result["voice_use_id"]) and slot["request"] == _last_voice
	if player.playing:
		result["remaining_ms"] = maxf(0.0, float(slot["page_voice_deadline_ms"]) - float(result["position_ms"]))
		if result["matched"]:
			result["deadline_remaining_ms"] = result["remaining_ms"]
			result["voice_wait_preference"] = slot.get("voice_wait_preference", false)
	return result


func reset() -> void:
	for key: String in _lanes.keys():
		_retire(key)
	_prepared.clear()
	_last_voice.clear()
	_paused = false


func snapshot() -> Dictionary:
	var lanes := {}
	for key: String in _lanes:
		var slot: Dictionary = _lanes[key]
		var saved := slot.duplicate(true)
		var player: AudioStreamPlayer = saved["player"]
		saved.erase("player")
		saved.erase("serial")
		saved["position_s"] = player.get_playback_position() if player.playing else 0.0
		lanes[key] = saved
	return {"schema": SNAPSHOT_SCHEMA, "graph_sha256": GRAPH_SHA, "paused": _paused,
		"lanes": lanes, "prepared": _prepared.duplicate(true), "last_voice": _last_voice.duplicate(true)}


func validate_snapshot(saved: Dictionary) -> bool:
	if not Fields.matches(saved.get("schema"), SNAPSHOT_SCHEMA) or not Fields.matches(saved.get("graph_sha256"), GRAPH_SHA) \
			or not saved.get("lanes") is Dictionary or not saved.get("prepared") is Dictionary or not saved.get("paused") is bool:
		return false
	var last_voice: Variant = saved.get("last_voice")
	if not last_voice is Dictionary or (not last_voice.is_empty() and not _valid_request(last_voice)):
		return false
	for key: Variant in saved["lanes"]:
		if not key is String or not saved["lanes"][key] is Dictionary:
			return false
		var slot: Dictionary = saved["lanes"][key]
		var lane := String(key).to_int()
		if str(lane) != key or not _valid_slot(slot):
			return false
		var stage: String = slot.stage
		if stage in PAIR_STAGES and not (lane in PAIR_LANES and slot["rows"].size() == 2):
			return false
		if stage in PAIR_STAGES and slot.get("source_row_valid", false) and (not _pair_names(slot.get("pair_names"))
				or not _nonnegative(slot.get("source_gain")) or float(slot["source_gain"]) > 1.28):
			return false
		if stage == "voice" and not (lane == VOICE_LANE and slot["rows"].size() == 1 \
				and _nonnegative(slot.get("page_voice_deadline_ms"))):
			return false
		if stage == "short" and not (lane in SHORT_LANES and slot["rows"].size() in [1, 2]):
			return false
	for key: Variant in saved["prepared"]:
		if not key is String or key not in ["0", "1", "4"] or not saved["prepared"][key] is Dictionary:
			return false
		var pending: Dictionary = saved["prepared"][key]
		if not _valid_request(pending.get("request", {})) or not Fields.matches(pending.get("lane"), key.to_int()) \
				or not _valid_rows(pending.get("rows", []), pending["request"]) or pending["rows"].size() != 2 \
				or not _nonnegative(pending.get("gain")) or not _nonnegative(pending.get("fade_in_ms")) \
				or not pending.get("durations") is Array or pending["durations"].size() != 2 \
				or not _nonnegative(pending.durations[0]) or not _nonnegative(pending.durations[1]) \
				or not pending.get("shared_loop", false) is bool \
				or (pending.has("pair_names") and not _pair_names(pending.pair_names)):
			return false
		var reused: Variant = pending.get("reused_owner", {})
		if not reused is Dictionary or (not reused.is_empty() and not _valid_request(reused)):
			return false
	return true


func _valid_slot(slot: Dictionary) -> bool:
	for flag: String in ["shared_loop", "source_row_valid", "waiting_repeat", "voice_wait_preference"]:
		if not slot.get(flag, false) is bool:
			return false
	if not _valid_request(slot.get("request", {})) or not _valid_rows(slot.get("rows", []), slot["request"]) \
			or slot.get("stage") not in ["intro", "loop", "short", "voice"] \
			or not _nonnegative(slot.get("position_s")) or not _nonnegative(slot.get("gain")) \
			or not _nonnegative(slot.get("modulation")) or not _nonnegative(slot.get("repeat_ms")) \
			or not _numeric(slot.get("repeat_left_ms")) or not slot.get("envelope") is Dictionary:
		return false
	var index: Variant = slot.get("play_index")
	if not _nonnegative(index) or int(index) != index or int(index) >= slot["rows"].size():
		return false
	if slot["stage"] == "loop" and index != (0 if slot.get("shared_loop", false) else 1):
		return false
	if slot.get("shared_loop", false) and (slot["stage"] != "loop" or slot["rows"].size() != 2
			or slot["rows"][0].get("asset_key") != slot["rows"][1].get("asset_key")):
		return false
	if slot["stage"] in ["intro", "voice"] and index != 0:
		return false
	# _tick promotes a pending repeat to row 1 even before the first clip
	# signals its end. A lone row must never arm this timer.
	if (slot.get("waiting_repeat", false) or slot.repeat_left_ms >= 0.0) and not (slot["stage"] == "short" and index == 0 \
			and slot["rows"].size() == 2 and float(slot["repeat_left_ms"]) >= 0.0):
		return false
	return _valid_envelope(slot["envelope"]) and _valid_envelope(slot.get("mute_envelope", {}))


func _valid_envelope(env: Variant) -> bool:
	return env is Dictionary and (env.is_empty() or (env.get("mode") in ["gain", "pair_out", "short_out", "retire_mute"]
		and _nonnegative(env.get("from")) and _nonnegative(env.get("target"))
		and _nonnegative(env.get("duration_ms")) and _nonnegative(env.get("elapsed_ms"))))


func _pair_names(names: Variant) -> bool:
	return names is Array and names.size() == 2 and names[0] is String and names[1] is String


func can_restore(saved: Dictionary) -> bool:
	if _owner == null or _owner.get_ref() == null or not validate_snapshot(saved):
		return false
	for lane: Dictionary in saved["lanes"].values():
		for row: Dictionary in lane["rows"]:
			if _stream(row) == null:
				return false
		if float(lane["position_s"]) >= _stream(lane["rows"][int(lane["play_index"])]).get_length():
			return false
	for pending: Dictionary in saved["prepared"].values():
		for row: Dictionary in pending["rows"]:
			if _stream(row) == null:
				return false
	return true


func restore(saved: Dictionary, before_audio := Callable()) -> bool:
	if not can_restore(saved):
		return false
	reset()
	_paused = saved["paused"]
	for key: String in saved["lanes"]:
		var slot: Dictionary = saved["lanes"][key].duplicate(true)
		var position := float(slot["position_s"])
		slot["play_index"] = int(slot["play_index"])
		if not _install(key, slot, position, false):
			reset()
			return false
	_prepared = saved["prepared"].duplicate(true)
	_last_voice = saved["last_voice"].duplicate(true)
	# Admit every saved lane before the host commits history. A synchronous
	# profile write can then finish before a short restored voice starts.
	if before_audio.is_valid():
		before_audio.call()
	for slot: Dictionary in _lanes.values():
		if not slot.get("waiting_repeat", false):
			var player: AudioStreamPlayer = slot["player"]
			player.play(float(slot["position_s"]))
			player.stream_paused = _paused
	return true


func _stream(row: Dictionary) -> AudioStream:
	var parts: Array = row.get("parts", [])
	if parts.size() != 1 or not parts[0] is Dictionary:
		return null
	var expected := String(parts[0].get("byte_sha256", parts[0].get("sha256", "")))
	if expected.length() != 64:
		return null
	var binding := JSON.stringify([row.get("use_id"), row.get("scene"), row.get("site"),
		row.get("asset_key"), row.get("canonical_id"), expected])
	if _streams.has(binding):
		return _streams[binding]
	if not _resolve_asset.is_valid():
		return null
	var resolved: Variant = _resolve_asset.call(row)
	if not resolved is Dictionary or resolved.get("byte_sha256") != expected:
		return null
	var clip: AudioStream = resolved.get("stream") as AudioStream
	if not clip is AudioStreamOggVorbis or not is_finite(clip.get_length()) or clip.get_length() <= 0.0:
		return null
	if _streams.size() >= STREAM_CACHE_SIZE:
		_streams.erase(_streams.keys()[0])
	_streams[binding] = clip
	return clip


func _owns(location: Dictionary, request: Dictionary, args: Dictionary) -> bool:
	if not _valid_request(request) or location.get("source") != "NP" or location.get("step") != request["node"]:
		return false
	for key: String in ["epoch", "visit_id"]:
		if location.has(key) and location[key] != request[key]:
			return false
	var node: Variant = args.get("node")
	var node_id := String(node.get("node", "")) if node is Dictionary else String(node)
	return node_id == request["node"]


func _valid_request(request: Variant) -> bool:
	if not request is Dictionary or request.size() != 6 or not Fields.matches(request.get("graph_sha256"), GRAPH_SHA):
		return false
	for key: String in REQUEST_KEYS:
		if not request.get(key) is String or (key != "frame_id" and request[key].is_empty()):
			return false
	return true


func _same_owner(first: Dictionary, second: Dictionary) -> bool:
	for key: String in REQUEST_KEYS:
		if key != "request" and first.get(key) != second.get(key):
			return false
	return true


func _use_rows(args: Dictionary, request: Dictionary, ids: Array, present := true) -> Array[Dictionary]:
	var resources: Variant = args.get("resources", [])
	var rows: Array[Dictionary] = []
	if not (resources is Dictionary or resources is Array):
		return rows
	for id: Variant in ids:
		var row: Dictionary = {}
		if resources is Dictionary:
			row = resources.get(str(int(id)), resources.get(int(id), {}))
		else:
			for found: Variant in resources:
				if found is Dictionary and int(found.get("use_id", -1)) == int(id):
					row = found
					break
		if not _valid_row(row, request, present) or int(row["use_id"]) != int(id):
			return []
		rows.append(row.duplicate(true))
	return rows


func _valid_rows(rows: Variant, request: Dictionary) -> bool:
	if not rows is Array or rows.is_empty():
		return false
	for row: Variant in rows:
		if not row is Dictionary or not _valid_row(row, request, true):
			return false
		var parts: Variant = row.get("parts")
		if not row.get("asset_key") is String or not parts is Array or parts.size() != 1 or not parts[0] is Dictionary:
			return false
		var digest: Variant = parts[0].get("byte_sha256", parts[0].get("sha256"))
		var path: Variant = parts[0].get("relative_path", parts[0].get("path"))
		if not digest is String or digest.length() != 64 or not digest.is_valid_hex_number(false) \
				or not path is String or path != "objects/%s/%s.ogg" % [digest.left(2), digest]:
			return false
	return true


func _valid_row(row: Dictionary, request: Dictionary, present: bool) -> bool:
	var pieces := String(request["node"]).split("/")
	if pieces.size() != 3 or not pieces[2].is_valid_int() or not Fields.matches(row.get("source", "NP"), "NP") \
			or not Fields.matches(row.get("kind"), "audio") or not _nonnegative(row.get("use_id")) or int(row.use_id) != row.use_id \
			or not row.get("scene") is String or row.scene.get_slice(":", 2) != pieces[0] or not row.get("site") is Dictionary \
			or not Fields.matches(row.site.get(pieces[1]), pieces[2].to_int()):
		return false
	return Fields.matches(row.get("selection_status"), "selected_original" if present else "missing")


func _ids(rows: Array) -> Array:
	var ids := []
	for row: Dictionary in rows:
		ids.append(int(row["use_id"]))
	return ids


func _numeric(value: Variant) -> bool:
	return (value is float or value is int) and is_finite(float(value))


func _nonnegative(value: Variant) -> bool:
	return _numeric(value) and float(value) >= 0.0


func _receipt(request: Dictionary, status: String, value: String, details: Dictionary = {}) -> Dictionary:
	return {"ok": true, "status": status, "np_request": request.duplicate(true), "value": value}.merged(details)


func _fail(request: Dictionary, status: String) -> Dictionary:
	return {"ok": false, "status": status, "reason": status, "np_request": request.duplicate(true)}


