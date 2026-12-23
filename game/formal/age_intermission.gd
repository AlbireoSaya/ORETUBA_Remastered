extends ColorRect

signal confirmed

const FADE_SECONDS := 0.18
const MAX_FADE_SAMPLE_SECONDS := 0.06
enum Phase { HIDDEN, FADE_IN, HOLD, FADE_OUT, COMPLETE }

var phase := Phase.HIDDEN
var _texture: TextureRect
var _token := ""
var _started_here := false
var _manual := false
var _drive := ""
var _waited := 0.0
var _last_tick_usec := -1
var _awaiting_draw := false
var _clock_paused := false


func _ready() -> void:
	name = "AgeIntermission"
	color = Color.BLACK
	mouse_filter = Control.MOUSE_FILTER_STOP
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_texture = TextureRect.new()
	_texture.name = "Artwork"
	_texture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_texture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_texture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_texture)
	_texture.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	hide()


func show_image(image: Texture2D, token: String) -> void:
	retire()
	_token = token
	_texture.texture = image
	_texture.modulate.a = 0.0
	show()
	_enter_phase(Phase.FADE_IN)


func request_manual() -> void:
	if phase in [Phase.FADE_IN, Phase.HOLD, Phase.FADE_OUT]:
		_manual = true


func cancel_advance() -> void:
	_started_here = false
	_manual = false
	_drive = ""
	_waited = 0.0
	if phase == Phase.FADE_OUT:
		_enter_phase(Phase.FADE_IN)


func focus_lost() -> void:
	_started_here = false
	if _manual and phase != Phase.COMPLETE:
		cancel_advance()


func set_clock_paused(paused: bool) -> void:
	if paused == _clock_paused:
		return
	_clock_paused = paused
	_last_tick_usec = -1
	if paused:
		_disconnect_draw_wait()
	else:
		_wait_for_draw()


func tick(drive: String, delay: float) -> String:
	if _clock_paused or _token.is_empty():
		return ""
	if _awaiting_draw:
		if _can_draw():
			return ""
		_disconnect_draw_wait()
	var now := (floori(float(Engine.get_process_frames()) * 1000000.0 / 60.0) if Engine.has_meta(&"wingless_movie_recording") else Time.get_ticks_usec())
	if _last_tick_usec < 0:
		_last_tick_usec = now
		return ""
	var elapsed := float(now - _last_tick_usec) / 1000000.0
	_last_tick_usec = now
	var fade_step := minf(elapsed, MAX_FADE_SAMPLE_SECONDS) / FADE_SECONDS
	match phase:
		Phase.FADE_IN:
			_texture.modulate.a = move_toward(_texture.modulate.a, 1.0, fade_step)
			if _texture.modulate.a >= 1.0:
				_drive = drive
				_enter_phase(Phase.HOLD)
			elif fade_step > 0.0:
				_wait_for_draw()
		Phase.HOLD:
			if drive != _drive:
				_drive = drive
				_waited = 0.0
			else:
				_waited += elapsed
			if _manual or (not drive.is_empty() and _waited >= delay):
				_enter_phase(Phase.FADE_OUT)
		Phase.FADE_OUT:
			if not _manual and (drive.is_empty() or drive != _drive):
				cancel_advance()
				return ""
			_texture.modulate.a = move_toward(_texture.modulate.a, 0.0, fade_step)
			if _texture.modulate.a <= 0.0:
				_enter_phase(Phase.COMPLETE)
			elif fade_step > 0.0:
				_wait_for_draw()
		Phase.COMPLETE:
			var completed := _token
			_token = ""
			return completed
	return ""


func _enter_phase(next: Phase) -> void:
	phase = next
	_last_tick_usec = -1
	_wait_for_draw()


func _can_draw() -> bool:
	return RenderingServer.render_loop_enabled and DisplayServer.window_can_draw(get_window().get_window_id())


func _wait_for_draw() -> void:
	if not _awaiting_draw and _can_draw():
		_awaiting_draw = true
		RenderingServer.frame_post_draw.connect(_after_draw, CONNECT_ONE_SHOT)


func _after_draw() -> void:
	_awaiting_draw = false
	if _last_tick_usec < 0:
		_last_tick_usec = (floori(float(Engine.get_process_frames()) * 1000000.0 / 60.0) if Engine.has_meta(&"wingless_movie_recording") else Time.get_ticks_usec())


func _disconnect_draw_wait() -> void:
	if _awaiting_draw:
		RenderingServer.frame_post_draw.disconnect(_after_draw)
	_awaiting_draw = false


func retire() -> void:
	_disconnect_draw_wait()
	_last_tick_usec = -1
	_clock_paused = false
	_token = ""
	phase = Phase.HIDDEN
	cancel_advance()
	_texture.texture = null
	hide()


func observe_click(click: InputEventMouseButton) -> void:
	if click.pressed and not click.is_canceled():
		_started_here = true
		return
	var allowed := _started_here and not click.is_canceled()
	_started_here = false
	if allowed:
		confirmed.emit()


func _gui_input(event: InputEvent) -> void:
	var click := event as InputEventMouseButton
	if click != null and click.button_index == MOUSE_BUTTON_LEFT:
		accept_event()
		observe_click(click)
