extends Control

signal finished(receipt: Dictionary)

const OtrSr05=preload("res://formal/otr_sr05_credits.gd")
var _otr_sr05:RefCounted

const FFMPEG_STREAM_CLASS := &"FFmpegVideoStream"
const FFMPEG_EXTENSION := "res://addons/ffmpeg/ffmpeg.gdextension"

var _black: ColorRect
var _video: VideoStreamPlayer
var _surface: Control
var _previous: TextureRect
var _background: TextureRect
var _overlay: TextureRect
var _voice: AudioStreamPlayer
var _bgm: AudioStreamPlayer
var _motion: Tween
var _image_motion: Tween
var _background_motion: Tween
var _audio_fader: Tween
var _background_native_size := Vector2.ZERO
var _prior_native_size := Vector2.ZERO
var _background_offset := Vector2.ZERO
var _prior_offset := Vector2.ZERO
var _waiting_input := false
var _sequence_skip := ""
var _audio_tail := false
var _cue_accepts_repeat_cancel := false
var _cue_started_at := 0.0
var _cue_transition_seconds := 0.0
var _sequence_elapsed := 0.0
var _bgm_elapsed := 0.0
var _args: Dictionary
var _operation := 0
var _sequence := false
var _paused := false
var _started := false
var _attempted := false
var _decoder := ""
var _video_texture: Texture2D
var _video_skip_requested := false
var _frame_submissions := 0
var _play_start_msec := 0
var _first_frame_msec := 0
var _last_frame_msec := 0
var _video_size := Vector2.ZERO
var _overlay_rect := Rect2()
var _canvas := Vector2(800, 600)
var _last_receipt: Dictionary


func _ready() -> void:
	hide()
	mouse_filter = MOUSE_FILTER_IGNORE
	clip_contents = true
	_black = ColorRect.new()
	_black.color = Color.BLACK
	_black.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_black)
	_black.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_surface = Control.new()
	_surface.mouse_filter = MOUSE_FILTER_IGNORE
	_surface.clip_contents = true
	add_child(_surface)
	_previous = _texture(_surface)
	_background = _texture(_surface)
	_overlay = _texture(_surface)
	_video = VideoStreamPlayer.new()
	_video.expand = true
	_video.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_video)
	_video.finished.connect(_video_finished)
	_voice = AudioStreamPlayer.new()
	_bgm = AudioStreamPlayer.new()
	add_child(_voice)
	add_child(_bgm)
	resized.connect(_layout)
	set_process(false)


func _process(delta: float) -> void:
	if _sequence and not _paused:
		_sequence_elapsed += delta
		if _bgm.stream != null:
			_bgm_elapsed += delta


func _texture(parent: Control) -> TextureRect:
	var node := TextureRect.new()
	node.mouse_filter = MOUSE_FILTER_IGNORE
	node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	node.stretch_mode = TextureRect.STRETCH_SCALE
	parent.add_child(node)
	return node


func active() -> bool:
	return visible


func confirmation_ready() -> bool:
	return active() and _sequence and _waiting_input and _sequence_skip.is_empty()


func play_file(path: String, args: Dictionary, geometry: Dictionary) -> Dictionary:
	if active():
		return {"ok": false, "status": "movie_busy"}
	if path.is_empty() or path.get_extension().to_lower() != "mp4":
		return {"ok": false, "status": "movie_file_unavailable", "did_attempt_open": false, "did_start": false, "released": true}
	var stream := _open_video_stream(path)
	if stream == null:
		return {"ok": false, "status": "movie_decoder_unavailable", "did_attempt_open": false, "did_start": false, "released": true}
	_begin(args, false)
	_decoder = stream.get_class()
	_attempted = true
	_video_size = _pair(geometry.get("raster_size"), _pair(geometry.get("native_size"), Vector2(800, 600)))
	_video.volume_db = float(args.get("volume_db", float(args.get("volume_centibels", 0.0)) / 100.0))
	_video.stream = stream
	_observe_video_texture(false)
	_video.show()
	_layout()
	_play_start_msec = Time.get_ticks_msec()
	_video.play()
	if not _video.is_playing():
		_finish("native_open_error")
		return _last_receipt
	_video.paused = _paused
	if Engine.has_meta(&"wingless_movie_recording") and not _paused:
		_prime_capture(path)
	_watch_video.call_deferred(_operation)
	return await finished


func _open_video_stream(path: String) -> VideoStream:
	if not ClassDB.class_exists(FFMPEG_STREAM_CLASS) and FileAccess.file_exists(FFMPEG_EXTENSION):
		GDExtensionManager.load_extension(FFMPEG_EXTENSION)
	if ClassDB.class_exists(FFMPEG_STREAM_CLASS) and ClassDB.can_instantiate(FFMPEG_STREAM_CLASS):
		var stream := ClassDB.instantiate(FFMPEG_STREAM_CLASS) as VideoStream
		if stream != null:
			stream.file = ProjectSettings.globalize_path(path) if path.begins_with("res://") else path
			return stream
	return null


func _watch_video(operation: int) -> void:
	var wait_seconds := 0.0
	while operation == _operation and active():
		await get_tree().process_frame
		if operation != _operation or not active():
			return
		if _video_skip_requested:
			await _retire_skipped_video(operation)
			return
		if _capture_film and not _paused:_pace_capture()
		_observe_video_texture(true)
		if not _paused and not _started:
			wait_seconds += get_process_delta_time()
		if not _started and wait_seconds > 15.0:
			_finish("movie_start_unconfirmed")
			return


func _retire_skipped_video(operation: int) -> void:
	# Hide the draw source before stopping the native playback. Hold its
	# resource until a second frame boundary so stop and destruction are distinct.
	_video.paused = true
	_video.hide()
	await get_tree().process_frame
	if operation != _operation or not active():
		return
	RenderingServer.force_sync()
	_video.stop()
	await get_tree().process_frame
	if operation != _operation or not active():
		return
	RenderingServer.force_sync()
	_finish("cancelled", "player_skip", true)


func _observe_video_texture(during_playback: bool) -> void:
	var current := _video.get_video_texture()
	if current == _video_texture or current == null:
		return
	if _video_texture != null:
		_video_texture.changed.disconnect(_frame_submitted)
	var had_previous := _video_texture != null
	_video_texture = current
	_video_texture.changed.connect(_frame_submitted)
	if during_playback and had_previous:
		_frame_submitted()


func _frame_submitted() -> void:
	if not active() or _sequence or _video_skip_requested or _video_texture == null:
		return
	var current_size := _video_texture.get_size()
	if current_size.x <= 1 or current_size.y <= 1:
		return
	if current_size != _video_size:
		_video_size = current_size
		_layout()
	var now := Time.get_ticks_msec()
	if not _started:
		_first_frame_msec = now
		_started = true
	_last_frame_msec = now
	_frame_submissions += 1
	if _capture_film:_mark_capture_frame()


func _video_finished() -> void:
	if active() and not _sequence and not _video_skip_requested:
		_finish("ended" if _started else "movie_start_unconfirmed")


func play_sequence(program: Dictionary, args: Dictionary, catalog) -> Dictionary:
	if active():
		return {"ok": false, "status": "movie_busy"}
	var sequence_args := args.duplicate()
	sequence_args["allow_skip"] = false
	sequence_args["allow_first_escape"] = args.get("allow_first_escape", false) or program.get("allow_skip", false)
	sequence_args["seen"] = args.get("seen", false) and (program.get("allow_skip", false) or program.get("scene") == "op.sob")
	_begin(sequence_args, true)
	var operation := _operation
	var steps: Array = program.steps
	for item: Dictionary in steps:
		if item.get("first_watch_only", false) and not args.get("first_watch", not args.get("seen", false)):
			continue
		_cue_accepts_repeat_cancel = item.get("repeat_cancel", item.has("absolute_threshold_ms"))
		_cue_started_at = _sequence_elapsed
		_cue_transition_seconds = float(item.get("transition_ms", 0.0)) / 1000.0
		if not _apply_cue(item, catalog):
			_finish("sequence_media_unavailable")
			return _last_receipt
		_started = true
		var seconds := float(item.get("wait_ms", 0)) / 1000.0
		if item.has("absolute_threshold_ms"):
			seconds = maxf(0.0, float(item.absolute_threshold_ms) / 1000.0 - _sequence_elapsed)
		await _wait_cue(seconds, operation)
		var wait_audio: String = item.get("wait_audio", "")
		var audio := _voice if wait_audio == "voice" else _bgm
		while not wait_audio.is_empty() and audio.playing and operation == _operation and active() and _sequence_skip.is_empty():
			await get_tree().process_frame
		if operation == _operation and active() and item.get("wait_input", false):
			_waiting_input = true
			while _waiting_input and operation == _operation and active() and _sequence_skip.is_empty():
				await get_tree().process_frame
		if operation != _operation:
			return {"ok": false, "status": "superseded"}
		if not active():
			return _last_receipt
		if not _sequence_skip.is_empty():
			break
	await _finish_sequence_audio(program.get("audio_tail", {}), operation)
	if operation != _operation:
		return {"ok": false, "status": "superseded"}
	if not active():
		return _last_receipt
	_finish("ended" if _sequence_skip.is_empty() else "cancelled", _sequence_skip)
	return _last_receipt


func _apply_cue(cue: Dictionary, catalog) -> bool:
	_canvas = _pair(cue.get("canvas"), _canvas)
	if cue.has("background") and cue.background is String:
		var texture: Texture2D = catalog.texture(cue.background_picture) if cue.has("background_picture") else _load_texture(catalog, cue.background)
		if texture == null:
			return false
		if not _set_background(texture, cue, catalog):
			return false
	elif cue.has("background_color") or cue.get("background_black", false):
		# Source card-credit color fill, not an invented media alias.
		var color:=Color.BLACK
		if cue.has("background_color"):
			var rgb:Variant=cue.background_color
			if not rgb is Array or rgb.size()!=3:return false
			for v in rgb:
				if not (v is int or v is float) or float(v)!=floor(float(v)) or int(v)<0 or int(v)>255:return false
			color=Color8(int(rgb[0]),int(rgb[1]),int(rgb[2]))
		var black := Image.create_empty(1, 1, false, Image.FORMAT_RGBA8)
		black.fill(color)
		var black_cue := cue.merged({"background_size": [_canvas.x, _canvas.y]}, true)
		if not _set_background(ImageTexture.create_from_image(black), black_cue, catalog):
			return false
	if cue.has("image") and cue.image is String:
		var texture: Texture2D = catalog.texture(cue.image_picture) if cue.has("image_picture") else _load_texture(catalog, cue.image)
		if texture == null:
			return false
		_overlay.texture = texture
		var raw: Variant = cue.get("rect")
		_overlay_rect = Rect2(0.0, 0.0, texture.get_width(), texture.get_height())
		if raw is Array and raw.size() == 4:
			_overlay_rect = Rect2(float(raw[0]), float(raw[1]), float(raw[2]), float(raw[3]))
		_set_image_motion(cue)
	elif not cue.get("retain_image", false):
		if _image_motion != null:
			_image_motion.kill()
		_overlay.texture = null
	if cue.get("bgm_stop", false):
		_bgm.stop()
	for name in ["voice", "bgm"]:
		var path: Variant = cue.get(name)
		if path is String and not path.is_empty():
			var player := _voice if name == "voice" else _bgm
			var stream: AudioStream = _clip_for(catalog,path)
			if stream == null:
				return false
			if name == "bgm":
				_bgm_elapsed = 0.0
				player.volume_db = 0
			player.stream = stream
			player.play()
			player.stream_paused = _paused
			if name == "bgm" and float(cue.get("bgm_transition_ms", 0)) > 0.0:
				player.volume_db = -80.0
				_audio_fader = _new_tween()
				_audio_fader.tween_property(player, "volume_db", 0.0, float(cue.bgm_transition_ms) / 1000.0)
	_layout()
	return true


func _set_background(texture: Texture2D, cue: Dictionary, catalog) -> bool:
	if _motion != null:
		_motion.kill()
	if _background_motion != null:
		_background_motion.kill()
	_previous.texture = _background.texture
	_prior_native_size = _background_native_size
	_prior_offset = _background_offset
	_background.texture = texture
	_background_native_size = _pair(cue.get("background_size"), texture.get_size())
	_background_offset = (_canvas - _background_native_size) * 0.5
	_background.modulate.a = 1.0
	_background.material = null
	var length := float(cue.get("transition_ms", 0.0)) / 1000.0
	var mask_path: String = cue.get("transition_mask", "")
	if length > 0.0:
		_motion = _new_tween()
		if cue.get("transition_kind") == "rule" and not mask_path.is_empty():
			var mask: Texture2D = catalog.texture(cue.transition_mask_picture) if cue.has("transition_mask_picture") else _load_texture(catalog, mask_path)
			if mask == null:
				return false
			var shader := Shader.new()
			shader.code = "shader_type canvas_item; uniform sampler2D mask; uniform float sweep; void fragment(){float a=texture(mask,UV).r; COLOR.a*=smoothstep(a-0.015,a+0.015,sweep);}"
			var material := ShaderMaterial.new()
			material.shader = shader
			material.set_shader_parameter("mask", mask)
			material.set_shader_parameter("sweep", -0.02)
			_background.material = material
			_motion.tween_method(func(value: float) -> void: material.set_shader_parameter("sweep", value), -0.02, 1.02, length)
		else:
			_background.modulate.a = 0.0
			_motion.tween_property(_background, "modulate:a", 1.0, length)
		_motion.tween_callback(func() -> void:
			_previous.texture = null
			_background.material = null
		)
	else:
		_previous.texture = null
	var motion: Dictionary = cue.get("background_motion", {})
	if motion.has("from") and motion.has("to") and float(motion.get("duration_ms", 0)) > 0.0:
		_background_motion = _new_tween()
		_background_motion.tween_method(func(point: Vector2) -> void:
			_background_offset = point
			_layout()
		, _xy(motion.from, _background_offset), _xy(motion.to, _background_offset), float(motion.duration_ms) / 1000.0)
	return true


func _set_image_motion(cue: Dictionary) -> void:
	if _image_motion != null:
		_image_motion.kill()
	_overlay.modulate.a = 1.0
	var motion: Dictionary = cue.get("image_motion", {})
	var duration := float(motion.get("duration_ms", 0)) / 1000.0
	var transition := float(cue.get("image_transition_ms", 0)) / 1000.0
	if duration <= 0.0 and transition <= 0.0:
		return
	_image_motion = _new_tween().set_parallel()
	if duration > 0.0:
		var from := _xy(motion.get("from"), _overlay_rect.position)
		var to := _xy(motion.get("to"), _overlay_rect.position)
		_image_motion.tween_method(func(point: Vector2) -> void:
			_overlay_rect.position = point
			_layout()
		, from, to, duration)
	if transition > 0.0:
		_overlay.modulate.a = 0.0
		_image_motion.tween_property(_overlay, "modulate:a", 1.0, transition)


func _new_tween() -> Tween:
	var tween := create_tween()
	if _paused:
		tween.pause()
	return tween


func _finish_sequence_audio(tail: Dictionary, operation: int) -> void:
	if tail.is_empty():
		return
	_audio_tail = true
	var player := _voice if tail.get("channel") == "voice" else _bgm
	var margin := float(tail.get("length_margin_ms", 0.0)) / 1000.0
	var length := player.stream.get_length() if player.stream != null else 0.0
	if _sequence_skip.is_empty() and not (player.playing and _bgm_elapsed < length + margin):
		while player.playing and operation == _operation and active() and _sequence_skip.is_empty():
			await get_tree().process_frame
		if operation != _operation or not active() or _sequence_skip.is_empty():
			return
	if not _sequence_skip.is_empty() or (player.playing and _bgm_elapsed < length + margin):
		if not _sequence_skip.is_empty():
			_surface.hide()
		if player.playing:
			if _audio_fader != null:
				_audio_fader.kill()
			_audio_fader = _new_tween()
			_audio_fader.tween_property(player, "volume_db", -80.0, float(tail.get("fade_ms", 0.0)) / 1000.0)
		await _wait_cue(float(tail.get("fade_wait_ms", 0.0)) / 1000.0, operation, true)


func _load_texture(catalog, path: String) -> Texture2D:
	return catalog.texture({"files": {"main": path}})


func _wait_cue(remaining: float, operation: int, ignore_skip := false) -> void:
	while remaining > 0.0 and operation == _operation and active() and (ignore_skip or _sequence_skip.is_empty()):
		await get_tree().process_frame
		if not _paused:
			remaining -= get_process_delta_time()


func _begin(args: Dictionary, sequence: bool) -> void:
	_operation += 1
	_started = false
	_attempted = false
	_video_skip_requested = false
	_decoder = ""
	_frame_submissions = 0
	_play_start_msec = 0
	_first_frame_msec = 0
	_last_frame_msec = 0
	_sequence = sequence
	_args = args
	_last_receipt = {}
	_waiting_input = false
	_sequence_skip = ""
	_sequence_elapsed = 0.0
	_audio_tail = false
	_surface.show()
	set_process(sequence)
	_video.hide()
	show()


func _video_bounds(native: Vector2) -> Rect2:
	if preload("res://system/visual_options.gd").fill_video:
		return Rect2(Vector2.ZERO, size)
	return _fit(native)


func _layout() -> void:
	var box := _video_bounds(_video_size)
	if _video != null:
		_video.position = box.position
		_video.size = box.size
	if _surface == null:
		return
	var canvas_box := _fit(_canvas)
	_surface.position = canvas_box.position
	_surface.size = canvas_box.size
	var scale_factor := canvas_box.size / _canvas
	_previous.position = _prior_offset * scale_factor
	_previous.size = _prior_native_size * scale_factor
	_background.position = _background_offset * scale_factor
	_background.size = _background_native_size * scale_factor
	_overlay.position = _overlay_rect.position * scale_factor
	_overlay.size = _overlay_rect.size * scale_factor


func _fit(value: Vector2) -> Rect2:
	if value.x <= 0.0 or value.y <= 0.0:
		return Rect2(Vector2.ZERO, size)
	var scale_factor := minf(size.x / value.x, size.y / value.y)
	var fitted := value * scale_factor
	return Rect2((size - fitted) * 0.5, fitted)


func _pair(value: Variant, fallback: Vector2) -> Vector2:
	return _xy(value, fallback).max(Vector2.ONE)


func _xy(value: Variant, fallback: Vector2) -> Vector2:
	if value is Array and value.size() == 2 and value[0] != null and value[1] != null:
		return Vector2(float(value[0]), float(value[1]))
	return fallback


func play_otr_sr05(program:Dictionary,args:Dictionary,catalog,location:Dictionary)->Dictionary:
	if active():return {"ok":false,"status":"movie_busy"}
	var owner=OtrSr05.new(self)
	_otr_sr05=owner
	var receipt:Dictionary=await owner.play(program,args,catalog,location)
	if _otr_sr05==owner:_otr_sr05=null
	return receipt


func otr_sr05_input_ready(input_name:String)->bool:
	return _otr_sr05!=null and _otr_sr05.ready_input(input_name)


func skip(input_name: String) -> bool:
	if _otr_sr05!=null:return _otr_sr05.accept_input(input_name)
	if input_name == "player_skip":
		return _request_player_skip()
	if not active() or not _started or _audio_tail or not _sequence_skip.is_empty():
		return false
	if _waiting_input and input_name in ["confirm", "start_edge"]:
		_waiting_input = false
		return true
	var first_escape: bool = input_name == "escape" and _args.get("allow_first_escape", false)
	var repeat_allowed: bool = _args.get("seen", false)
	var input_list: Variant = _args.get("skip_inputs")
	if input_list is Array:
		repeat_allowed = repeat_allowed and input_name in input_list
	if _sequence and input_name == "cancel":
		repeat_allowed = repeat_allowed and _cue_accepts_repeat_cancel and _sequence_elapsed - _cue_started_at >= _cue_transition_seconds
	if not _args.get("allow_skip", false) and not repeat_allowed and not first_escape:
		return false
	if _sequence:
		_sequence_skip = input_name
		return true
	_finish("cancelled", input_name)
	return true


func _request_player_skip() -> bool:
	if not active():
		return false
	if _sequence:
		if _sequence_skip.is_empty():
			_sequence_skip = "player_skip"
			if _audio_tail:
				_surface.hide()
	else:
		_video_skip_requested = true
	return true


func cancel() -> void:
	if active():
		_finish("superseded")


func set_paused(paused: bool) -> void:
	_paused = paused
	_video.paused = paused
	_voice.stream_paused = paused
	_bgm.stream_paused = paused
	for tween: Tween in [_motion, _image_motion, _background_motion, _audio_fader]:
		if tween != null and tween.is_valid():
			if paused:
				tween.pause()
			else:
				tween.play()


func _finish(state: String, input_name := "", playback_stopped := false) -> void:
	hide()
	set_process(false)
	if _video_texture != null:
		_video_texture.changed.disconnect(_frame_submitted)
		_video_texture = null
	if not playback_stopped:
		_video.stop()
	_video.stream = null
	_voice.stop()
	_voice.stream = null
	_bgm.stop()
	_bgm.stream = null
	for tween: Tween in [_motion, _image_motion, _background_motion, _audio_fader]:
		if tween != null:
			tween.kill()
	_motion = null
	_image_motion = null
	_background_motion = null
	_audio_fader = null
	_waiting_input = false
	_background.texture = null
	_background.modulate.a = 1.0
	_background.material = null
	_previous.texture = null
	_overlay.texture = null
	var ok := state in ["ended", "cancelled", "native_open_error"]
	_last_receipt = {
		"ok": ok, "state": state, "status": state, "did_start": _started, "did_attempt_open": _attempted,
		"released": true, "input_released": true, "new_escape": input_name == "escape",
		"new_repeat_input": input_name in ["confirm", "start_edge", "cancel"],
		"cancel_input": "repeat" if input_name in ["confirm", "start_edge", "cancel"] else input_name,
		"abandoned_before_start": input_name == "player_skip" and _attempted and not _started,
		"decoder": _decoder, "raster_width": int(_video_size.x), "raster_height": int(_video_size.y),
		"old_G0_movie_seen": _args.get("seen", false), "original_cleanup_completed": ok,
	}
	if not _sequence:
		_last_receipt["texture_submissions"] = _frame_submissions
		_last_receipt["first_frame_ms"] = _first_frame_msec - _play_start_msec if _started else null
		var observed_ms := _last_frame_msec - _first_frame_msec
		if observed_ms > 0:
			_last_receipt["observed_texture_fps"] = float(_frame_submissions - 1) * 1000.0 / observed_ms
	if _capture_film:_last_receipt["capture_film"]=_capture_report()
	finished.emit(_last_receipt)


## Capture-only. The plugin consumes already queued frames *before* asking
## its decoder for more. Queue and display PTS 0 while the writing clock is
## still on this tick. Do not start ticking the player again until that draw.
var _capture_film:=false
var _film_spacing:=0
var _film_tick:=0
var _film_first:=-1
var _film_drawn:=-1
var _film_times:=PackedInt32Array()


func _prime_capture(path:String)->void:
	_capture_film=true
	_film_first=-1
	_film_drawn=-1
	_film_times.clear()
	_film_spacing=8400 if path.get_file()=="6116e060552d3ac2077b03db2b24b5c577546c0784f539d7528447d2abada4e2.mp4" else 4700
	_video.set_process_internal(false)
	# Godot advances by zero on the initial process notification. Keep
	# subsequent polling at the same PTS, two microseconds inside the
	# frame to avoid rounding either way at an exact 30/60 Hz boundary.
	# The smallest off-grid PTS in this library is 33.33 us from a tick.
	_video.notification(NOTIFICATION_INTERNAL_PROCESS)
	_video.speed_scale=0.00012
	var deadline:=Time.get_ticks_usec()+1250000
	while _frame_submissions==0 and Time.get_ticks_usec()<deadline and _video.is_playing():
		_video.notification(NOTIFICATION_INTERNAL_PROCESS)
		_video.speed_scale=0.0
		if _frame_submissions==0:OS.delay_usec(1000)
	if _frame_submissions==1:
		# Give the asynchronous decoder an initial queue for the second
		# picture. No engine / writer tick or PCM block elapses here.
		OS.delay_msec(34)
		_video.notification(NOTIFICATION_INTERNAL_PROCESS)
	_video.speed_scale=1.0
	_film_tick=Time.get_ticks_usec()
	RenderingServer.frame_post_draw.connect(_activate_capture.bind(_operation),CONNECT_ONE_SHOT)


func _activate_capture(operation:int)->void:
	if _capture_film and operation==_operation and active() and not _paused and not _video_skip_requested and _video.is_playing():
		_video.set_process_internal(true)


func _pace_capture()->void:
	# Very fast preroll may outrun the separate codec thread. The wall
	# floor never changes delta or retimes video, a cue, or a mix sample.
	var delay:=_film_tick+_film_spacing-Time.get_ticks_usec()
	if delay>0:OS.delay_usec(delay)
	_film_tick=Time.get_ticks_usec()


func _mark_capture_frame()->void:
	var draw:=Engine.get_frames_drawn()
	if _film_first<0:
		_film_first=Engine.get_process_frames()
		_film_drawn=draw
	_film_times.append(draw-_film_drawn)


func _capture_report()->Dictionary:
	var value:={"first":_film_first,"draw":_film_drawn,"ticks":Marshalls.raw_to_base64(_film_times.to_byte_array())}
	_capture_film=false
	_film_times.clear()
	return value

var _opening_clips:Dictionary={}
func _clip_for(catalog,path:String)->AudioStream:
	if _opening_clips.has(path):return _opening_clips[path]
	return catalog.audio(path)
