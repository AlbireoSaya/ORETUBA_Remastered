extends SceneTree
## Use the normal title data and a fresh profile. Deliver the same disconnect
## signal as the platform backend without first sending a button-up.
const Bench := preload("bench_slots.gd")
const Gesture := preload("res://formal/cinema_gesture.gd")
var _errors := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, label: String) -> void:
	if not ok:
		_errors += 1
		printerr("FAIL ", label)


func _pad(device: int, button: JoyButton, pressed := true) -> InputEventJoypadButton:
	var event := InputEventJoypadButton.new()
	event.device = device
	event.button_index = button
	event.pressed = pressed
	return event


func _run() -> void:
	if not Bench.isolated():
		printerr("Use a fresh WinglessBench- profile")
		quit(2)
		return
	var initial := Input.joy_connection_changed.get_connections().size()
	var title := load("res://formal/title_startup.tscn").instantiate() as Control
	# A product list can arrive before the panel is in the tree. Its buttons
	# must not be wired again when the other title controls become ready.
	var early: Array[Dictionary] = [{"id": "main", "label": "本篇"}]
	title.get_node("Title").set_products(early, false)
	root.add_child(title)
	await process_frame
	_check_title(title)
	var deadline := Time.get_ticks_msec() + 90000
	while Time.get_ticks_msec() < deadline:
		await process_frame
		if current_scene and current_scene.name == "FormalPlayer" and current_scene._title_data_initialized:
			_check(current_scene._available, "title unavailable")
			_check_products(current_scene)
			_check_player(current_scene)
			current_scene.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
			current_scene.queue_free()
			for frame in 12:
				await process_frame
			_check(Input.joy_connection_changed.get_connections().size() == initial, "stale controller listener")
			print("Joypad disconnect ", "PASS" if _errors == 0 else "FAIL")
			quit(0 if _errors == 0 else 1)
			return
	printerr("FAIL title handoff stalled after disconnect")
	quit(1)


func _check_title(title: Control) -> void:
	var button: Button = title.get_node("Title/Artwork/Menu/Button1")
	var accept := _pad(1, JOY_BUTTON_A)
	var key := Gesture.physical_key(accept)
	button.grab_focus()
	root.push_input(accept, true)
	_check(button.button_pressed and title._has_pressed_button(), "title press not held")
	_check(title._opening._held.has(key), "startup did not observe the button")
	title._opening._cinema_gestures[key] = {"intent": "confirm"}
	Input.joy_connection_changed.emit(10, false)
	_check(button.button_pressed and title._opening._held.has(key), "unrelated pad canceled a title press")
	Input.joy_connection_changed.emit(1, false)
	_check(not title._opening._held.has(key) and not title._opening._cinema_gestures.has(key),
			"opening retained the confirmation")
	_check(not title._has_pressed_button() and button.has_focus() and title._product.is_empty(),
			"disconnect activated a button, blocked handoff or lost focus")
	Input.joy_connection_changed.emit(1, true)
	root.push_input(_pad(1, JOY_BUTTON_A, false), true)
	_check(title._product.is_empty(), "late release activated a button")
	root.push_input(accept, true)
	_check(button.button_pressed, "confirm not accepted after reconnect")
	paused = true
	root.push_input(_pad(1, JOY_BUTTON_A, false), true)
	paused = false
	_check(not button.button_pressed and button.has_focus() and not title._opening._held.has(key)
			and title._product.is_empty(), "stuck title press across a pause")
	var keyboard := InputEventKey.new()
	keyboard.keycode = KEY_ENTER
	keyboard.physical_keycode = KEY_ENTER
	keyboard.pressed = true
	_pause_title(title, button, keyboard)
	var mouse := InputEventMouseButton.new()
	mouse.position = button.get_global_transform_with_canvas() * (button.size * .5)
	mouse.global_position = mouse.position
	mouse.button_index = MOUSE_BUTTON_LEFT
	mouse.button_mask = MOUSE_BUTTON_MASK_LEFT
	mouse.pressed = true
	_pause_title(title, button, mouse)


func _pause_title(title: Control, button: Button, event: InputEvent) -> void:
	root.push_input(event, true)
	Input.joy_connection_changed.emit(1, false)
	_check(button.button_pressed, "unrelated disconnect or missing press for " + event.get_class())
	paused = true
	if event is InputEventMouseButton:
		event.button_mask = 0
		event.pressed = false
	elif event is InputEventKey:
		event.pressed = false
	root.push_input(event, true)
	paused = false
	_check(not title._has_pressed_button() and button.has_focus() and title._product.is_empty(),
			"lost title release during pause for " + event.get_class())


func _check_products(player: Node) -> void:
	var title = player._title
	var trigger: Button = title.get_node("Artwork/Products")
	trigger.grab_focus()
	root.push_input(_pad(10, JOY_BUTTON_A), true)
	root.push_input(_pad(10, JOY_BUTTON_A, false), true)
	_check(title.get_node("Card").visible, "ordinary activation after handoff")
	var button := root.gui_get_focus_owner() as Button
	_check(button != null and title.get_node("Card/Products").is_ancestor_of(button), "product focus")
	if button:
		root.push_input(_pad(10, JOY_BUTTON_A), true)
		_check(button.button_pressed, "product press")
		Input.joy_connection_changed.emit(10, false)
		_check(not button.button_pressed and button.has_focus() and not player._playing
				and title.get_node("Card").visible, "product disconnect after title handoff")
	title.show_menu()


func _check_player(player: Node) -> void:
	var hub = player._ui.system_hub
	var original: Dictionary = player._state
	player._title.hide()
	# Exercise the real input handlers synchronously. Never advance this
	# synthetic line or let a process frame save it.
	player._playing = true
	player._state = {"kind": "line"}
	var ctrl := InputEventKey.new()
	ctrl.keycode = KEY_CTRL
	ctrl.physical_keycode = KEY_CTRL
	ctrl.device = 1
	ctrl.location = KEY_LOCATION_LEFT
	ctrl.pressed = true
	player._input(ctrl)
	for pad in [1, 10]:
		player._input(_pad(pad, JOY_BUTTON_RIGHT_SHOULDER))
	_check(hub._skip_holds.size() == 2 and player._force_skip_keys.size() == 3, "overlapping holds")
	var held := Gesture.physical_key(_pad(1, JOY_BUTTON_A))
	var other := Gesture.physical_key(_pad(10, JOY_BUTTON_A))
	var gestures := [player._held_gestures, player._cinema_gestures, player._np_device_gestures, player._age_gestures]
	for state: Dictionary in gestures:
		state[held] = true
		state[other] = true
	Input.joy_connection_changed.emit(1, false)
	for state: Dictionary in gestures:
		_check(not state.has(held) and state.has(other), "wrong device removed from a gesture table")
	_check(hub._skip_holds.size() == 1 and player._force_skip_keys.size() == 2, "first disconnect")
	Input.joy_connection_changed.emit(10, false)
	_check(hub._skip_holds.is_empty() and player._force_skip_keys.size() == 1
			and player._force_skip_keys.has(Vector2i(1, KEY_LOCATION_LEFT)), "keyboard hold lost")
	ctrl.pressed = false
	player._input(ctrl)
	_check(player._force_skip_keys.is_empty() and player._chapter_modifier_keys.is_empty()
			and player._reference_audio_context._held.is_empty() and player._reference_effect_context._held.is_empty(),
			"stuck skip modifier after all releases")
	_check_pause(player, ctrl)
	player._state = {"kind": "line", "np_r10_sha256": "synthetic"}
	player._input(_pad(1, JOY_BUTTON_RIGHT_SHOULDER))
	_check(not player._np_fast_input.is_empty(), "NP modifier not held")
	Input.joy_connection_changed.emit(1, false)
	_check(player._np_fast_input.is_empty(), "stuck NP modifier")
	player._state = original
	player._playing = false


func _check_pause(player: Node, ctrl: InputEventKey) -> void:
	ctrl.pressed = true
	player._input(ctrl)
	player._input(_pad(1, JOY_BUTTON_RIGHT_SHOULDER))
	_check(player._force_skip_keys.size() == 2, "pause setup")
	paused = true
	ctrl.pressed = false
	root.push_input(ctrl, true)
	root.push_input(_pad(1, JOY_BUTTON_RIGHT_SHOULDER, false), true)
	paused = false
	_check(player._ui.system_hub._skip_holds.is_empty() and player._force_skip_keys.is_empty()
			and player._chapter_modifier_keys.is_empty() and player._reference_audio_context._held.is_empty()
			and player._reference_effect_context._held.is_empty(), "release lost while paused")
	player._input(_pad(1, JOY_BUTTON_RIGHT_SHOULDER))
	_check(player._force_skip_keys.size() == 1 and player._reference_audio_context._held.size() == 1
			and player._reference_effect_context._held.size() == 1, "new press ignored after resume")
	player._input(_pad(1, JOY_BUTTON_RIGHT_SHOULDER, false))
	_check(player._force_skip_keys.is_empty(), "release ignored after resume")
