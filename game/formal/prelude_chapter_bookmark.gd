extends RefCounted

const Motion := preload("res://formal/prelude_bookmark_motion.gd")
const Paper := preload("res://formal/prelude_bookmark_paper.gd")
const VECTORS := ["pan_origin", "zoom_center", "position", "logical_anchor", "native_rot_offset"]
const NUMBERS := ["angle", "zoom", "processing_word", "slot", "alpha", "rank", "native_rot_angle"]
const HAZE_PAGE_ADAPTERS := ["res://candidate_stage_03.gd", "res://candidate_stage_03fill.gd"]
const RESTORED_INTRO_SIGNAL := "prelude_restored_intro_signal"


static func capture_stage(stage) -> Dictionary:
	var pages := []
	for page: Dictionary in stage.pages:
		var black_or_background := _capture_layer(page.background)
		if black_or_background.is_empty():
			return {}
		var actors := {}
		for slot: int in page.actors:
			var actor := _capture_layer(page.actors[slot])
			if actor.is_empty():
				return {}
			actors[str(slot)] = actor
		pages.append({"background": black_or_background, "actors": actors})
	var effects := {}
	var module: String = stage.get_script().resource_path
	if module == "res://candidate_stage_02.gd":
		for index: int in stage.effect_tasks:
			var task: Dictionary = stage.effect_tasks[index]
			match task.get("kind"):
				"paper":
					var paper := Paper.capture(stage, task, index)
					if paper.is_empty():
						return {}
					effects[str(index)] = paper
				"haze":
					effects[str(index)] = {"start": task.start}
				_:
					return {}
	elif module in HAZE_PAGE_ADAPTERS:
		for index: int in stage.haze_tasks:
			var task: Dictionary = stage.haze_tasks[index]
			if task.get("release", -1.0) != -1.0:
				return {}
			effects[str(index)] = {"start": task.start}
	var physical := {"pages": pages, "front": stage.front, "last_pc": stage.last_pc,
		"clock_ms": stage.clock_ms, "effects": effects}
	var tasks := Motion.capture(stage)
	if tasks.is_empty():
		return {}
	if Motion.has_tasks(tasks):
		if Motion.prepare(tasks, stage, pages, stage.clock_ms).is_empty():
			return {}
		physical["motion"] = tasks
	if module in HAZE_PAGE_ADAPTERS:
		physical["actor_page_known"] = stage.actor_page_known.duplicate()
	return physical


static func valid_wire(stage: Dictionary, audio: Dictionary, actual_stage) -> bool:
	if (not stage.get("pages") is Array or stage.pages.size() != 2 or stage.get("front") not in [0, 1]
			or not _number(stage.get("clock_ms")) or not _number(stage.get("last_pc"))
			or not stage.get("effects") is Dictionary or stage.effects.size() > 2
			or not audio.get("tracks") is Dictionary or audio.tracks.size() > 5
			or not _number(audio.get("bgm")) or not audio.get("body_se") is bool
			or not audio.get("bgm_loop") is String or not audio.get("loop_request") is String):
		return false
	for page: Variant in stage.pages:
		if not page is Dictionary or not page.get("background") is Dictionary or not page.get("actors") is Dictionary \
				or page.actors.size() > 16 or not _layer_valid(page.background):
			return false
		for slot: Variant in page.actors:
			if not slot is String or not page.actors[slot] is Dictionary or not _layer_valid(page.actors[slot]):
				return false
	for lane: Variant in audio.tracks.values():
		if (not lane is Dictionary or not lane.get("sha256") is String or not lane.get("physical_sha256") is String
				or not _number(lane.get("position")) or not _number(lane.get("gain"))
				or not lane.get("loop") is bool or not lane.get("playing") is bool):
			return false
	if stage.has("motion") and Motion.prepare(stage.motion, actual_stage, stage.pages, stage.clock_ms).is_empty():
		return false
	if not stage.effects.is_empty():
		var source_effect: Dictionary = actual_stage.rows.get(220, {})
		for index: Variant in stage.effects:
			var effect: Variant = stage.effects[index]
			if index not in ["0", "1"] or not effect is Dictionary or not _number(effect.get("start")) \
					or effect.start < 0.0 or effect.start > stage.clock_ms:
				return false
			if effect.has("paper_pc"):
				if not Paper.valid(actual_stage, stage, int(index), effect):
					return false
			elif source_effect.get("method") not in ["background_haze", "background_haze_begin"]:
				return false
	if stage.has("paper_quake"):
		var front_effect: Dictionary = stage.effects.get(str(stage.front), {})
		if not front_effect.has("paper_pc"):
			return false
	if actual_stage.get_script().resource_path in HAZE_PAGE_ADAPTERS:
		if not stage.get("actor_page_known") is Array or stage.actor_page_known.size() != 2 \
				or not stage.actor_page_known.all(func(value: Variant) -> bool: return value is bool):
			return false
	return true


static func extended(stage: Dictionary) -> bool:
	if stage.has("motion") or Paper.has_payload(stage):
		return true
	var pages: Variant = stage.get("pages")
	if not pages is Array:
		return false
	for page: Variant in pages:
		if page is Dictionary and page.get("background") is Dictionary \
				and (page.background.has("native_rotation") or page.background.has("native_rot_offset")):
			return true
	return false


static func _number(value: Variant) -> bool:
	return (value is float or value is int) and is_finite(float(value))


static func _layer_valid(value: Dictionary) -> bool:
	if value.has("solid"):
		return _number(value.solid) and value.solid == int(value.solid) and value.solid >= 0 and value.solid <= 0xffffff
	if value.has("native_rotation") and not Motion.valid_rotation(value.native_rotation):
		return false
	var source: Variant = value.get("source")
	if not source is Dictionary or not source.get("request") is Dictionary or not source.get("parts") is Dictionary:
		return false
	for name: String in VECTORS:
		if value.has(name):
			var pair: Variant = value[name]
			if not pair is Array or pair.size() != 2 or not _number(pair[0]) or not _number(pair[1]):
				return false
	for name: String in NUMBERS:
		if value.has(name) and not _number(value[name]):
			return false
	return true


static func apply_stage(value: Dictionary, pages: Array, stage) -> bool:
	var decoded := Motion.prepare(value.get("motion", {}), stage, pages, value.clock_ms)
	if decoded.is_empty():
		return false
	var module: String = stage.get_script().resource_path
	if not value.get("effects", {}).is_empty() and module != "res://candidate_stage_02.gd" and module not in HAZE_PAGE_ADAPTERS:
		return false
	stage.motions = decoded.actor
	stage.background_tasks = decoded.background
	stage.actor_zooms = decoded.zoom
	stage.quake.clear()
	stage.transition.clear()
	stage.pages = pages
	stage.front = int(value.front)
	stage.last_pc = int(value.last_pc)
	stage.clock_ms = float(value.get("clock_ms", stage.clock_ms))
	var row: Dictionary = stage.rows.get(220, {})
	if module == "res://candidate_stage_02.gd":
		stage.effect_tasks.clear()
		for key: String in value.effects:
			var effect: Dictionary = value.effects[key]
			if effect.has("paper_pc"):
				var frames: Array = pages[int(key)].get("paper_frames", [])
				if frames.size() != 8:
					return false
				pages[int(key)].erase("paper_frames")
				stage.effect_tasks[int(key)] = Paper.source_row(stage).args.merged({
					"kind": "paper", "start": effect.start, "frames": frames}, true)
				stage.quake = value.get("paper_quake", {}).duplicate(true)
			else:
				stage.effect_tasks[int(key)] = row.args.merged({"kind": "haze", "start": float(effect.start)}, true)
	elif module in HAZE_PAGE_ADAPTERS:
		stage.actor_page_known.assign(value.actor_page_known)
		stage.haze_tasks.clear()
		for key: String in value.effects:
			var args: Dictionary = row.args
			var bg: Dictionary = stage.pages[int(key)].background
			stage.haze_tasks[int(key)] = {"start": float(value.effects[key].start), "span": args.span,
				"period_ms": args.period_ms, "rise_ms": args.rise_ms, "fall_ms": args.fall_ms,
				"release": -1.0, "asset_key": bg.get("asset_key", "")}
	for index: int in range(2):
		stage.rerender(index)
	stage._show_front()
	return true


static func prepare_stage(value: Dictionary, pictures, context: Dictionary) -> Array:
	if value.get("pages", []).size() != 2 or value.get("front") not in [0, 1]:
		return []
	var pages := []
	for index: int in range(2):
		var page: Dictionary = value.pages[index]
		var background := _prepare_layer(page.background, pictures, context, index == int(value.front))
		if background.is_empty():
			return []
		var actors := {}
		for slot: String in page.actors:
			var actor := _prepare_layer(page.actors[slot], pictures, context)
			if actor.is_empty() or str(int(slot)) != slot or actor.get("slot") != int(slot):
				return []
			actors[int(slot)] = actor
		var prepared := {"background": background, "actors": actors}
		var effect: Dictionary = value.get("effects", {}).get(str(index), {})
		if effect.has("paper_pc"):
			var frames := Paper.prepare(effect, pictures, context)
			if frames.size() != 8:
				return []
			prepared["paper_frames"] = frames
		pages.append(prepared)
	return pages


static func capture_audio(audio) -> Dictionary:
	var tracks := {}
	for name: String in audio.players:
		var player: AudioStreamPlayer = audio.player(name)
		if name == "bgm_out" and is_instance_valid(player) and not player.playing:
			continue
		var sha: String = audio.current_paths.get(name, "")
		if is_instance_valid(player) and player.stream != null and not sha.is_empty():
			var resolution: Dictionary = player.get_meta("prelude_audio_resolution", {})
			if resolution.get("source_original_sha256") != sha:
				return {}
			tracks[name] = {"sha256": sha, "physical_sha256": resolution.resolved_byte_sha256,
				"position": player.get_playback_position() if player.playing else 0.0,
				"loop": player.stream.loop, "playing": player.playing, "gain": player.volume_db}
	return {"tracks": tracks, "bgm": audio.bgm_track, "bgm_loop": audio.bgm_loop.get("sha256", ""),
		"loop_request": audio.loop_request.get("sha256", ""), "body_se": audio.body_owner.get("body_se", false)}


static func prepare_audio(value: Dictionary, audio) -> Dictionary:
	var tracks := {}
	for name: String in value.get("tracks", {}):
		var lane: Dictionary = value.tracks[name]
		var pin := {"sha256": lane.sha256}
		var resolution: Dictionary = audio._resolution(pin)
		if name not in ["5", "6", "7", "8", "bgm"] or resolution.get("resolved_byte_sha256") != lane.physical_sha256:
			return {}
		var stream: AudioStreamOggVorbis = audio.decode(pin)
		if stream == null or not is_finite(lane.position) or lane.position < 0.0:
			return {}
		tracks[name] = lane.merged({"resolution": resolution, "stream": stream}, true)
	var bgm_loop := {"sha256": value.bgm_loop} if not str(value.bgm_loop).is_empty() else {}
	var loop_request := {"sha256": value.loop_request} if not str(value.loop_request).is_empty() else {}
	for pin: Dictionary in [bgm_loop, loop_request]:
		if not pin.is_empty() and audio._resolution(pin).is_empty():
			return {}
	return {"tracks": tracks, "bgm": int(value.bgm), "bgm_loop": bgm_loop,
		"loop_request": loop_request, "body_se": value.body_se == true}


static func apply_audio(prepared: Dictionary, audio, context: Dictionary, replay_voice: bool, voice_enabled: bool) -> void:
	var previous_bgm: AudioStreamPlayer = audio.player("bgm")
	if is_instance_valid(previous_bgm) and previous_bgm.has_meta(RESTORED_INTRO_SIGNAL):
		var old_intro: Callable = previous_bgm.get_meta(RESTORED_INTRO_SIGNAL)
		if previous_bgm.finished.is_connected(old_intro):
			previous_bgm.finished.disconnect(old_intro)
		previous_bgm.remove_meta(RESTORED_INTRO_SIGNAL)
	audio.clear()
	audio.bgm_track = prepared.bgm
	audio.bgm_loop = prepared.bgm_loop
	audio.loop_request = prepared.loop_request
	audio.body_owner = {"scene": context.scene, "epoch": context.epoch, "visit_id": context.visit_id,
		"pc": context.pc, "body_se": prepared.body_se}
	for name: String in prepared.tracks:
		if name == "5" and not voice_enabled:
			continue
		var lane: Dictionary = prepared.tracks[name]
		var player: AudioStreamPlayer = audio._player(name)
		var stream: AudioStreamOggVorbis = lane.stream
		stream.loop = lane.loop
		player.stream = stream
		player.volume_db = lane.gain
		player.set_meta("prelude_audio_resolution", lane.resolution)
		audio.buffers[name] = stream
		audio.current_paths[name] = lane.sha256
		if lane.playing or (name == "5" and replay_voice):
			var at: float = 0.0 if name == "5" and replay_voice else clampf(lane.position, 0.0, stream.get_length())
			player.play(at)
			player.stream_paused = audio.paused
		if name == "bgm" and not lane.loop and not audio.bgm_loop.is_empty() \
				and lane.sha256 != audio.bgm_loop.sha256:
			var intro := Callable(audio, "_finish_intro").bind(audio.bgm_serial, player, audio.bgm_loop, lane.gain)
			player.finished.connect(intro, CONNECT_ONE_SHOT)
			player.set_meta(RESTORED_INTRO_SIGNAL, intro)


static func _capture_layer(layer: Dictionary) -> Dictionary:
	if layer.has("solid"):
		return {"solid": layer.solid}
	if not layer.get("source_bookmark_picture") is Dictionary:
		return {}
	var value := {"source": layer.source_bookmark_picture.duplicate(true)}
	if layer.has("native_rotation"):
		value["native_rotation"] = layer.native_rotation.duplicate(true)
	for name: String in VECTORS:
		if layer.has(name):
			var point: Vector2 = layer[name]
			value[name] = [point.x, point.y]
	for name: String in NUMBERS:
		if layer.has(name):
			value[name] = layer[name]
	return value


static func _prepare_layer(value: Dictionary, pictures, context: Dictionary, front_background := false) -> Dictionary:
	if value.has("solid"):
		return {"solid": int(value.solid)}
	var layer: Dictionary = pictures.restore_owned_picture(value.get("source", {}), context, front_background)
	if layer.is_empty():
		return {}
	if value.has("native_rotation"):
		layer["native_rotation"] = value.native_rotation.duplicate(true)
	for name: String in VECTORS:
		if value.has(name):
			var point: Array = value[name]
			layer[name] = Vector2(point[0], point[1])
	for name: String in NUMBERS:
		if value.has(name):
			layer[name] = value[name]
	return layer
