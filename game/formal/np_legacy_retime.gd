extends RefCounted

const Media := preload("res://formal/np_r10_media_access.gd")
const TABLE := "res://formal/np_r10_data/legacy_retime_r03.json"
const SHA := "0bb78a6635c296d9da5d191be2b5f7069a4e5d2ae0c0aa0bfb437e31f451dd27"
const PREFIX := "np-v101-bgi1539:data01100.arc:"
const STREAM := "se:np-legacy-stream4"
const STREAM_FADE := "np_legacy_se639_fade"
const EARLY := 10
const BGM_PAIR_GAIN := 110.0
const STREAM_PAIR_GAIN := 128.0
const FULL_MUTE_BANK := 128.0

var _loaded := false
var data: Dictionary = {}


func open() -> void:
	if _loaded:
		return
	_loaded = true
	if not FileAccess.file_exists(TABLE) or FileAccess.get_sha256(TABLE) != SHA:
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(TABLE))
	if parsed is Dictionary and parsed.get("schema") == "np-legacy-audio-time/1" \
			and parsed.get("graph_sha256") == Media.GRAPH_SHA:
		data = parsed


func early_phase(event: Dictionary, page: String, previous: Array) -> int:
	if event.get("source") != "NP" or event.has("np_r10_sha256") or event.get("kind") != "action":
		return -1
	var old: Dictionary = data.get("prior_audio", {}).get(event.get("step", ""), {})
	if old.is_empty() or old.get("after_legacy_page") != page or old.get("scene") != event.get("scene") \
			or previous != [event.get("scene"), event.get("epoch"), event.get("visit_id")]:
		return -1
	var current: Dictionary = event.get("action", {})
	for key: String in old["legacy"]:
		if current.get(key) != old["legacy"][key]:
			return -1
	return EARLY


func run_early(host: Node, event: Dictionary) -> Dictionary:
	var plan: Dictionary = data["prior_audio"][event["step"]]
	var mode: String = plan["mode"]
	var tag := String(event["scene"]).get_slice(":", 2)
	match mode:
		"reserve_bgm":
			if _verified_path(host, "bgm32a").is_empty() or _verified_path(host, "bgm32b").is_empty():
				return {}
			return _accepted("bgm32_reserved_until_original_936")
		"reserve_se":
			var cue := "se207" if tag == "a05_b1" else "se644"
			if not host._muted and _verified_path(host, cue).is_empty():
				return {}
			return _accepted(cue + "_reserved_until_original_picture")
		"start_stream":
			if host._muted:
				return _accepted("stream_audio_muted")
			var path := _verified_path(host, "se639")
			if path.is_empty() or host._start_sound(STREAM, path, true, 0.0, _paired_db(STREAM_PAIR_GAIN, FULL_MUTE_BANK)) == null:
				return {}
			return _accepted("a06_a0/CODE/512", {"use_id": 725769, "physical_lane": 4})
		"fade_and_se":
			var prior: String = data["legacy_bgm_prior"]
			var faded := _fade_owned(host, "bgm", prior, 0.5)
			var result := _short(host, "se234")
			if result.get("status") == "short_source_unavailable":
				return {}
			return _accepted("a06_b1/CODE/576", {"bgm_fade_488": faded, "short": result})
	return {}


func after_draw(host: Node, dynamic: RefCounted, receipt: Dictionary) -> Dictionary:
	var draw: String = receipt.get("np_legacy_original_draw", "")
	var continuation := {}
	match draw:
		"a05_b1/CODE/11264":
			continuation["source_short_11352"] = _short(host, "se207")
			var began: Dictionary = await dynamic._renderer._quake({"node":"a05_b1/CODE/11416"}, "quake", [20, 2, 10], {})
			if began.get("ok") == true:
				dynamic._owner = "a05_b1/CODE/11416"
				continuation["source_quake_11416"] = true
		"a06_a0/CODE/832":
			var row := _exact_row(host, data["scroll_dependency"])
			var used: Array[Dictionary] = []
			if not row.is_empty():
				used.append(row)
			var scroll: Dictionary = await dynamic._renderer._background_motion({"node":"a06_a0/CODE/928"}, "scroll", [0,1198,1,0,1500,0,0], used)
			if scroll.get("ok") == true and scroll.get("active_use_id") == 718193:
				dynamic._owner = "a06_a0/CODE/928"
				continuation["source_scroll_928"] = scroll.get("active_use_id")
			continuation["source_fade_stream_976"] = _fade_owned(host, STREAM, _uri(data["media"]["se639"]), 0.4)
			continuation["source_short_1064"] = _short(host, "se644")
		"a06_b1/CODE/848":
			continuation["source_bgm_936"] = _play_pair(host)
	return receipt.merged(continuation)


func _short(host: Node, name: String) -> Dictionary:
	if host._muted:
		return {"status":"audio_muted"}
	var path := _verified_path(host, name)
	if path.is_empty() or host._start_sound("se:0", path, false, 0.0, 0.0) == null:
		return {"status":"short_source_unavailable","use_id":data["media"][name]["use_id"]}
	return {"status":"playing", "use_id":data["media"][name]["use_id"], "physical_lane":16, "start_offset":0.0}


func _play_pair(host: Node) -> Dictionary:
	if host._muted:
		return {"status":"muted"}
	var intro := _verified_path(host, "bgm32a")
	var loop := _verified_path(host, "bgm32b")
	if intro.is_empty() or loop.is_empty():
		return {"status":"source_bgm_parts_unavailable"}
	var active: AudioStreamPlayer = host._audio.get("bgm")
	var current: String = host._audio_paths.get("bgm", "")
	if is_instance_valid(active) and active.playing and (current == loop or (current == intro and host._bgm_successor == loop)):
		return {"status":"same_pair_retained"}
	var player: AudioStreamPlayer = host._start_sound("bgm", intro, false, 0.0, _paired_db(BGM_PAIR_GAIN, FULL_MUTE_BANK))
	if player == null:
		return {"status":"source_intro_decode_failed"}
	host._bgm_successor = loop
	player.set_meta("np_r01_pair", true)
	return {"status":"intro_enabled","intro_use_id":725785,"loop_use_id":725786,"offset":0.0}


func _fade_owned(host: Node, channel: String, path: String, time: float) -> bool:
	var player: AudioStreamPlayer = host._audio.get(channel)
	if not is_instance_valid(player) or host._audio_paths.get(channel) != path:
		return false
	var existing: Tween = host._sound_fades.get(channel)
	if existing != null:
		existing.kill()
	var fade := player.create_tween()
	host._sound_fades[channel] = fade
	player.set_meta("np_legacy_fade_seconds", time)
	var progress := func(amount: float) -> void:
		if channel == "bgm":
			player.volume_db = _paired_db(lerpf(BGM_PAIR_GAIN, 0.0, amount), FULL_MUTE_BANK)
		else:
			# StopStreamSE changes the mute bank. The current bank follows the
			# verified remainder of the original 400 ms linear retirement.
			var start_bank := FULL_MUTE_BANK * clampf(time / 0.4, 0.0, 1.0)
			player.volume_db = _paired_db(STREAM_PAIR_GAIN, lerpf(start_bank, 0.0, amount))
	progress.call(0.0)
	fade.tween_method(progress, 0.0, 1.0, time)
	fade.tween_callback(func():
		if host._audio.get(channel) == player:
			host._sound_fades.erase(channel)
			host._stop_sound(channel))
	if host._paused:
		fade.pause()
	return true


func donor_id(runtime: Dictionary, presentation: Dictionary) -> String:
	var ref: Dictionary = runtime.get("reference", {})
	if data.is_empty() or runtime.has("np_r10_sha256") or ref.get("source") != "NP" \
			or ref.get("scene") != PREFIX + "a06_b1" or ref.get("step") != "line-3" \
			or presentation.get("sounds", {}).get("bgm", {}).get("path") != data["legacy_bgm32a"]:
		return ""
	return JSON.stringify([runtime.get("epoch"),runtime.get("visit_id"),"NP:" + String(ref["scene"]),"line-2"])


func bookmark_audio(runtime: Dictionary, presentation: Dictionary, history: RefCounted, valid_owner: Callable, prepared_line: Dictionary = {}) -> Dictionary:
	if data.is_empty() or runtime.has("np_r10_sha256"):
		return presentation
	var ref: Dictionary = runtime.get("reference", {})
	var sounds: Dictionary = presentation.get("sounds", {})
	var scene: String = ref.get("scene", "")
	var step: String = ref.get("step", "")
	if ref.get("source") != "NP" or scene not in [PREFIX + "a06_a0", PREFIX + "a06_b1"] \
			or not valid_owner.call(runtime):
		return presentation
	var result := presentation.duplicate(false)
	var mix := sounds.duplicate(false)
	result["sounds"] = mix
	if scene == PREFIX + "a06_a0":
		if step == "line-3":
			var stream: Dictionary = sounds.get("se:0", {})
			if stream.get("path") == _uri(data["media"]["se639"]) and _position(stream) >= 0.0 and not sounds.has(STREAM):
				mix.erase("se:0")
				mix[STREAM] = stream.merged({"loop":true,"volume_db":_paired_db(STREAM_PAIR_GAIN, FULL_MUTE_BANK)},true)
		elif _stream_checkpoint(runtime) and sounds.has(STREAM) and _stream_remaining(runtime, presentation) <= 0.0:
			mix.erase(STREAM)
		return result
	if scene != PREFIX + "a06_b1" or sounds.get("bgm", {}).get("path") != data["legacy_bgm32a"]:
		return presentation
	if step == "line-3":
		var prior := _previous_bgm(runtime, history, valid_owner, prepared_line)
		if not prior.is_empty():
			mix["bgm"] = prior
			result["bgm_successor"] = ""
			return result
	elif data["after_bgm_pages"].has(step):
		var bgm: Dictionary = sounds["bgm"]
		var position := _position(bgm)
		if position >= 0.0 and position < data["intro_seconds"]:
			mix["bgm"] = bgm.merged({"path":_uri(data["media"]["bgm32a"]),"loop":false,"volume_db":_paired_db(BGM_PAIR_GAIN, FULL_MUTE_BANK)},true)
			result["bgm_successor"] = _uri(data["media"]["bgm32b"])
			var effect: Dictionary = sounds.get("se:0",{})
			if effect.get("path") == _uri(data["media"]["se234"]) and _position(effect) >= 0.0:
				var elapsed := _position(effect) + 1.0
				if elapsed < data["se234_seconds"]:
					mix["se:0"] = effect.merged({"position":elapsed},true)
				else:
					mix.erase("se:0")
			return result
	return presentation


func _previous_bgm(runtime: Dictionary, history: RefCounted, valid_owner: Callable, prepared_line: Dictionary) -> Dictionary:
	if history == null:
		return {}
	var ref: Dictionary = runtime["reference"]
	var id := JSON.stringify([runtime.get("epoch"),runtime.get("visit_id"),"NP:" + String(ref["scene"]),"line-2"])
	if not history.has_method("read_confirmed_line_bookmark"):
		return {}
	var book: Dictionary = history.read_confirmed_line_bookmark(id)
	if book.is_empty():
		book = prepared_line
	if book.is_empty():
		return {}
	var previous: Dictionary = book.get("runtime",{})
	var audio: Dictionary = book.get("presentation",{}).get("sounds",{}).get("bgm",{})
	if previous.get("epoch") != runtime.get("epoch") or previous.get("visit_id") != runtime.get("visit_id") \
			or previous.get("reference") != {"source":"NP", "scene":ref["scene"], "step":"line-2"} \
			or not valid_owner.call(previous) or audio.get("path") != data["legacy_bgm_prior"] or _position(audio) < 0.0:
		return {}
	return audio


func after_bookmark(host: Node, runtime: Dictionary, presentation: Dictionary) -> void:
	if data.is_empty() or runtime.has("np_r10_sha256"):
		return
	if _stream_checkpoint(runtime):
		var remaining := _stream_remaining(runtime, presentation)
		if remaining > 0.0:
			_fade_owned(host, STREAM, _uri(data["media"]["se639"]), remaining)
		return
	if runtime.get("reference",{}).get("scene") != PREFIX + "a06_b1":
		return
	var player: AudioStreamPlayer = host._audio.get("bgm")
	if is_instance_valid(player) and host._audio_paths.get("bgm") == _uri(data["media"]["bgm32a"]) \
			and presentation.get("bgm_successor") == _uri(data["media"]["bgm32b"]):
		player.set_meta("np_r01_pair",true)


func capture_bookmark(host: Node, runtime: Dictionary, presentation: Dictionary) -> void:
	if data.is_empty() or not _stream_checkpoint(runtime):
		return
	var track: AudioStreamPlayer = host._audio.get(STREAM)
	var fade: Tween = host._sound_fades.get(STREAM)
	var saved: Dictionary = presentation.get("sounds", {}).get(STREAM,{})
	if not is_instance_valid(track) or fade == null or saved.get("path") != _uri(data["media"]["se639"]):
		return
	var left := float(track.get_meta("np_legacy_fade_seconds", 0.0)) - fade.get_total_elapsed_time()
	if left > 0.0 and left <= 0.4:
		presentation[STREAM_FADE] = {"source":"a06_a0/CODE/976", "epoch":runtime["epoch"], "visit_id":runtime["visit_id"], "remaining":left}


func _stream_checkpoint(runtime: Dictionary) -> bool:
	var ref: Dictionary = runtime.get("reference",{})
	return not runtime.has("np_r10_sha256") and ref.get("source") == "NP" and ref.get("scene") == PREFIX + "a06_a0" \
		and ref.get("step") in ["line-5","line-7","line-8","line-9","line-10","line-11","line-12"]


func _stream_remaining(runtime: Dictionary, presentation: Dictionary) -> float:
	var contract: Variant = presentation.get(STREAM_FADE)
	if not contract is Dictionary or contract.get("source") != "a06_a0/CODE/976" or contract.get("epoch") != runtime.get("epoch") \
			or contract.get("visit_id") != runtime.get("visit_id") \
			or presentation.get("sounds",{}).get(STREAM,{}).get("path") != _uri(data["media"]["se639"]):
		return 0.0
	var left: Variant = contract.get("remaining")
	return float(left) if (left is int or left is float) and left > 0.0 and left <= 0.4 else 0.0


# Same default mixer banks as the original NP paired audio host.
static func _paired_db(source_gain: float, mute: float) -> float:
	var atten := int(float(256 - roundi(source_gain) - roundi(mute)) * 0.375)
	return -INF if atten >= 48 else -float(atten)


func _position(record: Dictionary) -> float:
	var value: Variant = record.get("position")
	return float(value) if (value is int or value is float) and is_finite(float(value)) else -1.0


func _uri(request: Dictionary) -> String:
	return "res://media/" + String(request["parts"][0]["path"]).trim_prefix("objects/")


func _verified_path(host: Node, name: String) -> String:
	var expected: Dictionary = data["media"][name]
	var row := _exact_row(host, expected)
	if row.is_empty() or host._np_r10._media.audio(row).is_empty():
		return ""
	return _uri(row)


func _exact_row(host: Node, expected: Dictionary) -> Dictionary:
	var row: Dictionary = host._np_r10._media.material(int(expected["use_id"]))
	if row.is_empty():
		return {}
	for key: String in expected:
		if row.get(key) != expected[key]:
			return {}
	return row


func _accepted(source: String, extra := {}) -> Dictionary:
	return {"ok":true,"status":"complete","np_legacy_audio_time":source}.merged(extra)
