extends Control
const Pictures := preload("res://formal/ot_picture_calls.gd")

const Timeline = preload("res://formal/credits_layers_timeline.gd")
const CANVAS := Vector2(800, 600)
const RULE_SHADER_CODE := """
shader_type canvas_item;
uniform sampler2D rule_image : filter_linear;
uniform float progress = 0.0;
void fragment() {
	float threshold = texture(rule_image, UV).r;
	COLOR.a *= smoothstep(threshold - 0.015, threshold + 0.015, progress);
}
"""
const EARLY_RETURN_MS := 1200.0
const BGM_FADE_MS := 1100.0

enum Phase { IDLE, TRANSITION, HOLD, AUDIO_TAIL, RELEASE }

var _screen: Control
var _current: TextureRect
var _previous: TextureRect
var _cover: ColorRect
var _bgm: AudioStreamPlayer
var _actors: Array[TextureRect] = []
var _animations: Dictionary = {}
var _fill_cache: Dictionary = {}
var _catalog: Object
var _mask: Texture2D
var _rule_shader := Shader.new()
var _active := false
var _paused := false
var _seen := false
var _reference_candidate:=false
var _started := false
var _cancel_input := ""
var _cancel_phase := Phase.IDLE
var _phase := Phase.IDLE
var _clock := 0.0
var _phase_end := 0.0
var _operation := 0
var _caption_index := 0
var _active_caption := -1
var _current_pc := 0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_screen = Control.new()
	_screen.name = "NativeCanvas"
	_screen.size = CANVAS
	_screen.clip_contents = true
	_screen.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_screen)
	_previous = _texture_view("Previous", _screen)
	_current = _texture_view("Current", _screen)
	_previous.size = CANVAS
	_current.size = CANVAS
	_cover = ColorRect.new()
	_cover.name = "Cover"
	_cover.size = CANVAS
	_cover.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_cover.z_index = 200
	_cover.hide()
	_screen.add_child(_cover)
	_bgm = AudioStreamPlayer.new()
	_bgm.name = "BGM94"
	if not Engine.has_meta(&"wingless_movie_recording"):
		_bgm.bus = "FormalMusic"
	add_child(_bgm)
	_rule_shader.code = RULE_SHADER_CODE
	resized.connect(_layout)
	_layout()
	hide()
	set_process(false)


func active() -> bool:
	return _active


func play(program: Dictionary, args: Dictionary, catalog) -> Dictionary:
	if _active:
		return _unavailable("movie_busy", false)
	var timeline := Timeline.compile(program)
	if timeline.is_empty():
		return _unavailable("sr02_program_invalid")
	var music: AudioStream = catalog.audio(timeline["bgm"]["file"])
	var mask: Dictionary = timeline["mask"]
	var rule: Texture2D = Pictures.service_texture(catalog, "sr_02.sob", mask.pc, mask.get("key",mask.get("asset_key","")), mask.file,
		Pictures.RULE, mask.get("use_id"), {"native_size": mask.size, "raster_size": mask.get("raster_size",mask.size)})
	if music == null or rule == null or rule.get_size() != CANVAS:
		return _unavailable("sr02_opening_media_unavailable")

	_operation += 1
	var operation := _operation
	_catalog = catalog
	_mask = rule
	_active = true
	_started = false
	_seen = args.get("seen", false)
	_reference_candidate=program.get("schema")=="wingless-ot-sr02-source-layered/1"
	_cancel_input = ""
	_cancel_phase = Phase.IDLE
	_clock = 0.0
	_caption_index = 0
	_active_caption = -1
	_current_pc = 3948
	_bgm.volume_db = 0.0
	if music is AudioStreamOggVorbis:
		music = music.duplicate()
		music.loop = false
	_bgm.stream = music
	_bgm.play()
	_bgm.stream_paused = _paused
	show()
	set_process(true)

	for cue: Dictionary in timeline["cues"]:
		if not _owns(operation):
			return _unavailable("superseded")
		_current_pc = cue["pc"]
		var applied := await _apply_cue(cue, timeline["actors"], operation)
		if not _owns(operation):
			return _unavailable("superseded")
		if not _cancel_input.is_empty():
			return await _finish_early(operation)
		if not applied:
			return _finish("sr02_cue_media_unavailable", false)

	_current_pc = 20564
	await _finish_music(operation)
	if not _owns(operation):
		return _unavailable("superseded")
	if _cancel_input == "player_skip":
		return await _finish_early(operation)
	return _finish("ended", true)


func source_input_ready(input_name:String)->bool:
	if not _reference_candidate:return false
	if not _active or _paused or not _started or not _cancel_input.is_empty():return false
	if _phase!=Phase.HOLD and _phase!=Phase.TRANSITION:return false
	if (_phase==Phase.TRANSITION and _clock>=_phase_end) or (_phase==Phase.HOLD and _clock>_phase_end):return false
	if input_name=="escape":return true
	if not _seen:return false
	return input_name=="confirm" or (_phase==Phase.HOLD and input_name=="cancel")


func skip(input_name: String) -> bool:
	if input_name == "player_skip" and _active:
		if _cancel_input.is_empty():
			_cancel_input = input_name
			_cancel_phase = _phase
		return true
	if not _active or _paused or not _started or not _cancel_input.is_empty():
		return false
	if _phase != Phase.HOLD and _phase != Phase.TRANSITION:
		return false
	if (_phase == Phase.TRANSITION and _clock >= _phase_end) or (_phase == Phase.HOLD and _clock > _phase_end):
		return false
	var repeat_input := input_name == "confirm" or (_phase == Phase.HOLD and input_name == "cancel")
	if input_name != "escape" and (not _seen or not repeat_input):
		return false
	_cancel_input = "escape" if input_name == "escape" else "repeat"
	_cancel_phase = _phase
	return true


func cancel() -> void:
	if not _active:
		return
	_operation += 1
	_finish("superseded", false)


func set_paused(paused: bool) -> void:
	_paused = paused
	_bgm.stream_paused = paused
	for tween: Tween in _animations.values():
		if tween.is_valid():
			if paused:
				tween.pause()
			else:
				tween.play()


func _process(delta: float) -> void:
	if _paused or not _active:
		return
	_clock += delta * 1000.0
	if _phase == Phase.HOLD and _cancel_input.is_empty():
		_update_caption()


func _apply_cue(cue: Dictionary, actors: Array, operation: int) -> bool:
	match cue["kind"]:
		"transition":
			if not _begin_transition(cue):
				return false
			_started = true
			await _wait_phase(Phase.TRANSITION, _clock + float(cue["duration"]), operation)
			if _owns(operation) and _cancel_input.is_empty():
				_settle_transition()
		"wipe":
			_show_cover(cue["fill"], int(cue["duration"]))
			await _wait_phase(Phase.TRANSITION, _clock + float(cue["duration"]), operation)
		"hold":
			await _wait_phase(Phase.HOLD, float(cue["until"]), operation)
		"actors":
			return _make_actors(actors)
		"motion":
			_animate_actor(cue)
		"clear_actors":
			_clear_actors()
			_current.texture = _solid(Color.WHITE)
			_cover.hide()
	return true


func _wait_phase(phase: Phase, deadline: float, operation: int) -> void:
	_phase = phase
	_phase_end = deadline
	while _owns(operation) and _cancel_input.is_empty():
		if (_clock > deadline if phase == Phase.HOLD else _clock >= deadline):
			break
		await get_tree().process_frame
	if _owns(operation):
		_phase = Phase.IDLE


func _begin_transition(cue: Dictionary) -> bool:
	var texture: Texture2D
	if cue["asset"].is_empty():
		texture = _solid(cue["fill"])
	else:
		texture = _texture(cue["asset"])
		if texture == null:
			return false
		if int(cue["crop_y"]) > 0:
			var cropped := AtlasTexture.new()
			cropped.atlas = texture
			var asset:Dictionary=cue["asset"]
			var native_size:=Vector2(asset["size"][0],asset["size"][1])
			var ratio:Vector2=texture.get_size()/native_size
			cropped.region = Rect2(Vector2(0, cue["crop_y"])*ratio, CANVAS*ratio)
			texture = cropped
	_previous.texture = _current.texture
	_current.texture = texture
	_current.material = null
	_current.modulate.a = 1.0
	var length := float(cue["duration"]) / 1000.0
	var tween := _tween("transition")
	if cue["rule"]:
		var material := ShaderMaterial.new()
		material.shader = _rule_shader
		material.set_shader_parameter("rule_image", _mask)
		material.set_shader_parameter("progress", -0.02)
		_current.material = material
		tween.tween_method(func(progress: float) -> void:
			material.set_shader_parameter("progress", progress)
		, -0.02, 1.02, length)
	else:
		_current.modulate.a = 0.0
		tween.tween_property(_current, "modulate:a", 1.0, length)
	return true


func _settle_transition() -> void:
	_kill("transition")
	_current.modulate.a = 1.0
	_current.material = null
	_previous.texture = null


func _make_actors(definitions: Array) -> bool:
	for index in definitions.size():
		var asset: Dictionary = definitions[index]
		var image := _texture(asset)
		if image == null:
			return false
		var actor := _texture_view("Layer%02d" % index, _screen)
		actor.texture = image
		actor.size = Vector2(asset["size"][0],asset["size"][1])
		actor.position = Timeline.INITIAL_POSITIONS[index] if index < 6 else Vector2(asset["origin"][0], asset["origin"][1])
		actor.z_index = 30 if index >= 6 else (20 if index >= 3 else 10)
		actor.modulate.a = 1.0 if index >= 6 else 0.0
		actor.hide()
		_actors.append(actor)
	return true


func _animate_actor(cue: Dictionary) -> void:
	var index: int = cue["index"]
	var actor := _actors[index]
	var key := "actor-%d" % index
	var points: Array = cue["points"]
	var ending: Vector3 = points.back()
	if cue["reset"] is Vector2:
		actor.position = cue["reset"]
	actor.show()
	if points.size() == 2 or cue["reset"] is Vector2:
		actor.modulate.a = 0.0
	var tween := _tween(key)
	if int(cue["delay"]) > 0:
		tween.tween_interval(float(cue["delay"]) / 1000.0)
	var start := Vector3(actor.position.x, actor.position.y, actor.modulate.a)
	if points.size() == 2:
		start = points[0]
		tween.tween_callback(_set_actor_value.bind(start, actor))
	tween.tween_method(_set_actor_value.bind(actor), start, ending, float(cue["duration"]) / 1000.0)


func _set_actor_value(value: Vector3, actor: TextureRect) -> void:
	actor.position = Vector2(value.x, value.y)
	actor.modulate.a = value.z


func _update_caption() -> void:
	if _actors.is_empty():
		return
	var cues := Timeline.CAPTION_CUES
	while _caption_index < cues.size() and _clock >= float(cues[_caption_index][0]):
		if _active_caption >= 0:
			_actors[_active_caption].hide()
		_active_caption = cues[_caption_index][1]
		if _active_caption >= 0:
			_actors[_active_caption].show()
		_caption_index += 1


func _finish_music(operation: int) -> void:
	_phase = Phase.AUDIO_TAIL
	if not _bgm.playing:
		return
	# The service owns a single-shot BGM94. The adapter retires prior story
	# audio, leaving no second service channel that could keep H658 active.
	var length_ms := _bgm.stream.get_length() * 1000.0
	if _clock < length_ms + 1000.0:
		_fade_bgm()
		var released_at := _clock + EARLY_RETURN_MS
		while _owns(operation) and _cancel_input.is_empty() and _clock < released_at:
			await get_tree().process_frame
		if _owns(operation) and _cancel_input.is_empty():
			_bgm.stop()
	else:
		while _owns(operation) and _bgm.playing and _cancel_input.is_empty():
			await get_tree().process_frame


func _finish_early(operation: int) -> Dictionary:
	_phase = Phase.RELEASE
	_current_pc = 21004
	# A transition cancellation keeps its in-flight composition. In a hold
	# there is no captured framebuffer and the source discards its objects.
	for name: String in _animations.keys():
		_kill(name)
	if _cancel_phase == Phase.HOLD:
		_clear_actors()
	_fade_bgm()
	_show_cover(Color.BLACK, int(EARLY_RETURN_MS), true)
	await _wait_uninterruptible(EARLY_RETURN_MS, operation)
	if not _owns(operation):
		return _unavailable("superseded")
	return _finish("cancelled", true)


func _show_cover(color: Color, duration_ms: int, from_current := false) -> void:
	var start := _cover.color if from_current and _cover.visible else Color(color, 0.0)
	if from_current and _cover.visible:
		# Keep a partially drawn white transition under the final black fade.
		_start_final_black()
	else:
		_cover.color = start
		_cover.show()
		var tween := _tween("cover")
		tween.tween_property(_cover, "color", color, float(duration_ms) / 1000.0)


func _start_final_black() -> void:
	var shade := ColorRect.new()
	shade.name = "ExitBlack"
	shade.size = CANVAS
	shade.color = Color(Color.BLACK, 0.0)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	shade.z_index = _cover.z_index + 1
	_screen.add_child(shade)
	var tween := _tween("exit")
	tween.tween_property(shade, "color", Color.BLACK, EARLY_RETURN_MS / 1000.0)


func _fade_bgm() -> void:
	var tween := _tween("audio")
	tween.tween_property(_bgm, "volume_db", -80.0, BGM_FADE_MS / 1000.0)


func _wait_uninterruptible(duration_ms: float, operation: int) -> void:
	var deadline := _clock + duration_ms
	while _owns(operation) and _clock < deadline:
		await get_tree().process_frame


func _finish(state: String, ok: bool) -> Dictionary:
	var receipt := _receipt(state, ok, true)
	_active = false
	_phase = Phase.IDLE
	for name: String in _animations.keys():
		_kill(name)
	_clear_actors()
	var exit_black := _screen.get_node_or_null("ExitBlack")
	if exit_black != null:
		_screen.remove_child(exit_black)
		exit_black.queue_free()
	_cover.hide()
	_current.material = null
	_current.texture = null
	_previous.texture = null
	_mask = null
	_catalog = null
	_bgm.stop()
	_bgm.stream = null
	_bgm.volume_db = 0.0
	set_process(false)
	hide()
	return receipt


func _receipt(state: String, ok: bool, released: bool) -> Dictionary:
	var status := state
	if state == "ended":
		status = "natural"
	elif state == "cancelled":
		status = "allowed_cancel"
	var value := {"ok": ok, "status": status, "state": state,
		"did_start": _started, "released": released, "last_pc": _current_pc,
		"input_released": released, "original_cleanup_completed": released and ok}
	if _reference_candidate:
		value["reference_visual_grade"]="approximate"
		value["source_timing_grade"]="source absolute holds and transition durations; target clock/device observation"
	if state == "ended":
		value["mark_pc"] = Timeline.NATURAL_MARK_PC
	if ok:
		value["return_pc"] = Timeline.RET_PC
	if state == "cancelled":
		value["cancel_input"] = _cancel_input
		value["transition_snapshot"] = _cancel_phase == Phase.TRANSITION
	return value


func _unavailable(state: String, released := true) -> Dictionary:
	return {"ok": false, "status": state, "state": state, "did_start": false, "released": released}


func _owns(operation: int) -> bool:
	return _active and _operation == operation


func _clear_actors() -> void:
	for index in _actors.size():
		_kill("actor-%d" % index)
		_screen.remove_child(_actors[index])
		_actors[index].queue_free()
	_actors.clear()
	_active_caption = -1


func _kill(name: String) -> void:
	var old: Tween = _animations.get(name)
	if old != null:
		old.kill()
	_animations.erase(name)


func _tween(name: String) -> Tween:
	_kill(name)
	var tween := create_tween()
	_animations[name] = tween
	if _paused:
		tween.pause()
	return tween


func _texture(asset: Dictionary) -> Texture2D:
	var raster:Array=asset.get("raster_size",asset["size"])
	var image: Texture2D = Pictures.service_texture(_catalog, "sr_02.sob", asset.pc, asset.get("key",asset.get("asset_key","")), asset.file,
		[], asset.get("use_id"), {"native_size": asset.size, "raster_size": raster})
	if image == null or (not Pictures.enabled(_catalog) and image.get_size() != Vector2(raster[0], raster[1])):
		return null
	return image


func _texture_view(view_name: String, parent: Control) -> TextureRect:
	var node := TextureRect.new()
	node.name = view_name
	node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	node.stretch_mode = TextureRect.STRETCH_SCALE
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(node)
	return node


func _solid(color: Color) -> Texture2D:
	if not _fill_cache.has(color):
		var image := Image.create_empty(1, 1, false, Image.FORMAT_RGBA8)
		image.fill(color)
		_fill_cache[color] = ImageTexture.create_from_image(image)
	return _fill_cache[color]


func _layout() -> void:
	var ratio := minf(size.x / CANVAS.x, size.y / CANVAS.y)
	_screen.scale = Vector2.ONE * ratio
	_screen.position = (size - CANVAS * ratio) * 0.5
	queue_redraw()


func _draw() -> void:
	if _screen == null:
		return
	var corner := _screen.position
	var opposite := size - corner
	draw_rect(Rect2(0, 0, corner.x, size.y), Color.BLACK)
	draw_rect(Rect2(opposite.x, 0, corner.x, size.y), Color.BLACK)
	draw_rect(Rect2(corner.x, 0, opposite.x - corner.x, corner.y), Color.BLACK)
	draw_rect(Rect2(corner.x, opposite.y, opposite.x - corner.x, corner.y), Color.BLACK)
