extends Node
## This controller travels with Artwork from TitleStartup to Player. It hears
## physical gestures, never selected.emit() replayed when queued actions run.
signal played(key: String, gain: float)

const Domain := preload("res://formal/progress_domain.gd")
const BUS := &"FormalInterface"
const NAV := [&"ui_up", &"ui_down", &"ui_left", &"ui_right", &"ui_focus_next", &"ui_focus_prev"]
var _title: Control
var _voices := {}
var _fx
var _prefs := {"operation_sound":true, "hover_sound":true, "mute_unfocused":true}
var _unfocused := false
var _motion := -1000
var _pointer := Vector2.INF
var _nav_frame := -1
var _last_touch := -1000
var _last_action := -1000
var _action_frame := -1
var _title_load_frame := -1


func mount(artwork: Control) -> void:
	name = "ParasolAudio"
	process_mode = PROCESS_MODE_ALWAYS
	_title = artwork.get_parent()
	artwork.add_child(self)
	# Startup has already selected its save domain. It controls Master in
	# _ready. Match Player's separate UI bus until Player owns its settings.
	var config := ConfigFile.new()
	var path := Domain.settings_path()
	if not path.is_empty():
		config.load(path)
	for key: String in _prefs:
		var value: Variant = config.get_value("formal_ui", key, true)
		if value is bool:
			_prefs[key] = value
	var volume: Variant = config.get_value("formal_ui", "ui_volume", .8)
	var gain := .8
	if (volume is float or volume is int) and is_finite(float(volume)):
		gain = clampf(float(volume), 0., 1.)
	var index := AudioServer.get_bus_index(BUS)
	if index < 0:
		AudioServer.add_bus()
		index = AudioServer.bus_count - 1
		AudioServer.set_bus_name(index, BUS)
		AudioServer.set_bus_send(index, &"Master")
		AudioServer.set_bus_volume_db(index, linear_to_db(maxf(.0001, gain)))
		AudioServer.set_bus_mute(index, gain <= 0.)
	for key: String in ["touch", "open", "return"]:
		var pcm := FileAccess.get_file_as_bytes("res://r40/parasol/sfx/" + key + ".pcm")
		if pcm.is_empty() or pcm.size() % 2:
			push_error("Missing or invalid title sound: " + key)
			continue
		var wave := AudioStreamWAV.new()
		wave.format = AudioStreamWAV.FORMAT_16_BITS
		wave.mix_rate = 32000
		wave.data = pcm
		var player := AudioStreamPlayer.new()
		player.name = key.capitalize()
		player.bus = BUS
		player.stream = wave
		add_child(player)
		_voices[key] = player
	for button in _title.find_children("*", "BaseButton", true, false):
		wire(button)
	# Includes early products and any new entries supplied after the handoff.
	get_tree().node_added.connect(wire)


func bind_player(fx: Node) -> void:
	_fx = fx
	# InterfaceAudio now forwards title controls through its own node_added.
	if get_tree().node_added.is_connected(wire):
		get_tree().node_added.disconnect(wire)
	for button in _fx._host._confirm.find_children("*", "BaseButton", true, false):
		button.focus_entered.connect(_exit_focus.bind(button))
	# After handoff InterfaceAudio sees navigation before PlayerUI can consume
	# Escape. Reset pointer arming so reparenting cannot manufacture a touch.
	set_process_input(false)
	_motion = -1000
	_nav_frame = -1


func owns(button: Node) -> bool:
	return _title.is_ancestor_of(button)


func _exit_focus(button: BaseButton) -> void:
	if is_exit(button):
		focus(button)


func wire(item: Node) -> void:
	if not item is BaseButton or not owns(item):
		return
	var button := item as BaseButton
	var press := _press.bind(button)
	if not button.pressed.is_connected(press):
		button.pressed.connect(press)
		button.mouse_entered.connect(hover.bind(button))
		button.focus_entered.connect(focus.bind(button))


func _notification(what: int) -> void:
	if is_instance_valid(_fx):
		return
	if what == NOTIFICATION_WM_WINDOW_FOCUS_OUT and _prefs.mute_unfocused:
		_unfocused = true
		stop()
	elif what == NOTIFICATION_WM_WINDOW_FOCUS_IN:
		_unfocused = false


func _input(event: InputEvent) -> void:
	observe(event)


func observe(event: InputEvent) -> void:
	if not _title.is_visible_in_tree():
		return
	var host = _title.get_parent()
	if is_instance_valid(_fx) and (host._overlay != null or host.has_node("SystemSheet")):
		return
	if event is InputEventMouseMotion and event.relative != Vector2.ZERO and event.position != _pointer:
		_pointer = event.position
		_motion = Time.get_ticks_msec()
		_nav_frame = -1
		return
	if not event.is_pressed() or event.is_canceled():
		return
	_motion = -1000
	if event.is_action_pressed("ui_cancel") and not event.is_echo():
		# Hidden Artwork without the product card is the painting-only view.
		var card: bool = _title.get_node("Card").is_visible_in_tree()
		if not card and not get_parent().is_visible_in_tree():
			return
		var pending: bool
		if is_instance_valid(_fx):
			if host._confirm.visible:
				return # The modal owns its own close cue.
			pending = host._pending_title_action >= 0 or not host._pending_title_product.is_empty()
		else:
			pending = host._selected >= 0 or not host._product.is_empty()
		action("return" if card or pending else "open")
		return
	for key: StringName in NAV:
		if event.is_action_pressed(key, true):
			_nav_frame = Engine.get_process_frames()
			return
	if event is InputEventKey and event.keycode in [KEY_HOME, KEY_END]:
		_nav_frame = Engine.get_process_frames()


func hover(button: BaseButton) -> void:
	# A real motion can arrive after mouse_entered in the same dispatch.
	_touch.call_deferred(button, false)


func focus(button: BaseButton) -> void:
	if _nav_frame == Engine.get_process_frames():
		_touch.call_deferred(button, true)


func _touch(button: BaseButton, keyboard: bool) -> void:
	if not is_instance_valid(button) or button.disabled or not button.is_visible_in_tree() or not button.can_process():
		return
	if Input.get_mouse_button_mask() != 0 or (keyboard and not button.has_focus()):
		return
	var now := Time.get_ticks_msec()
	if not keyboard and now - _motion > 80:
		return
	var gap := now - _last_touch
	if gap < 125 or now - _last_action < 135 or not _enabled(true):
		return
	var gain := .52 if gap < 210 else .76 if gap < 315 else 1.
	_last_touch = now
	_motion = -1000
	_play("touch", gain)


func _press(button: BaseButton) -> void:
	if not button.disabled:
		action("return" if button.name == &"Back" else "open")


func is_exit(button: BaseButton = null) -> bool:
	if not _title.is_visible_in_tree() or not is_instance_valid(_fx):
		return false
	var host = _fx._host
	return host._overlay == null and host._confirm.dialog_text == "退出游戏？" \
		and (host._confirm.is_ancestor_of(button) if button != null else host._confirm.visible)


func route(key: String) -> bool:
	var host = _fx._host
	# Continue calls load_latest() once title data is ready. It opens Slots,
	# restores the story (hiding Title) and closes Slots in one transaction.
	# Match the actual load frame, not a possibly much earlier menu click.
	if key == "back" and _title_load_frame == Engine.get_process_frames() \
			and host._overlay == host._slots and host._storage_busy and host._playing:
		return true
	if not _title.is_visible_in_tree():
		return false
	if key == "close" and is_exit():
		action("return")
		return true
	# _open_overlay and _open_title_flow request paper before show(). Only
	# suppress this transition sound. Settings, auditions and nested panels
	# continue to use InterfaceAudio's regular sound set.
	if host._overlay == null:
		return false
	if is_instance_valid(host._prior_focus) and not owns(host._prior_focus):
		return false
	if key == "paper" and not host._overlay.visible:
		if host._overlay == host._slots and host._slot_mode == "load":
			_title_load_frame = Engine.get_process_frames()
		return true
	if key == "back":
		action("return")
		return true
	return false


func action(key: String) -> void:
	_motion = -1000
	_nav_frame = -1
	if is_instance_valid(_fx):
		_fx._last_motion = -1000
	var frame := Engine.get_process_frames()
	if _action_frame == frame or not _enabled(false):
		return
	_action_frame = frame
	_last_action = Time.get_ticks_msec()
	for previous: AudioStreamPlayer in _voices.values():
		if previous.playing:
			previous.stop()
	_play(key, 1.)


func _enabled(touch: bool) -> bool:
	if is_instance_valid(_fx):
		return _fx._audible() and not _fx._selection_open and _fx._solo.is_empty() \
			and (not touch or _fx._enabled("hover"))
	if _unfocused or not _prefs.operation_sound or (touch and not _prefs.hover_sound):
		return false
	for bus: StringName in [&"Master", BUS]:
		var idx := AudioServer.get_bus_index(bus)
		if idx < 0 or AudioServer.is_bus_mute(idx) or AudioServer.get_bus_volume_db(idx) <= -80.:
			return false
	return true


func _play(key: String, gain: float) -> void:
	if not _voices.has(key):
		return
	var player: AudioStreamPlayer = _voices[key]
	player.volume_linear = gain
	player.play()
	played.emit(key, gain)


func stop(only_hover := false) -> void:
	for key: String in _voices:
		if not only_hover or key == "touch":
			if is_instance_valid(_fx):
				_fx._cut(_voices[key])
			else:
				_voices[key].stop()
