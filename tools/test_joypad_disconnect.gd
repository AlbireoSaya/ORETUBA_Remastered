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
			await _check_shortcuts(current_scene)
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


func _key(code: Key, modifier := "") -> InputEventKey:
	var event := InputEventKey.new()
	event.keycode = code
	event.pressed = true
	if not modifier.is_empty():
		event.set(modifier, true)
	return event


func _check_shortcuts(player: Node) -> void:
	var hub = player._ui.system_hub
	for modifier in ["ctrl_pressed", "alt_pressed", "meta_pressed"]:
		for code in [KEY_F1, KEY_F11]:
			_check(not hub.consume(_key(code, modifier)), "modified shortcut " + modifier + " " + OS.get_keycode_string(code))
	_check(hub.consume(_key(KEY_F1)) and player.has_node("SystemSheet"), "plain F1")
	if not player.has_node("SystemSheet"):
		return
	player.get_node("SystemSheet").dismiss()
	await process_frame
	player._ui._title_action(5)
	var panel = player._ui.preferences
	panel._activate(6)
	await process_frame
	var mapping: Dictionary = panel.settings_snapshot().bindings
	_check(player._overlay == player._settings and panel._device == "keyboard", "shortcut panel")
	var edit: Button = panel._binding_buttons[5].get_parent()
	edit.grab_focus()
	edit.pressed.emit()
	for event in [_key(KEY_V, "ctrl_pressed"), _key(KEY_META), _key(KEY_BACKSPACE, "alt_pressed")]:
		root.push_input(event, true)
		_check(player.has_node("SystemSheet"), "reserved key closed capture")
	root.push_input(_key(KEY_V), true)
	_check(not player.has_node("SystemSheet") and player._ui.values.bindings.keyboard[5] == KEY_V, "remap")
	await process_frame
	edit.pressed.emit()
	root.push_input(_key(KEY_A), true)
	var clash = player.get_node_or_null("SystemSheet")
	_check(clash != null and clash.accept != null, "missing collision prompt")
	if clash == null or clash.accept == null:
		return
	clash.accept.pressed.emit()
	_check(player._ui.values.bindings.keyboard[5] == KEY_A and player._ui.values.bindings.keyboard[2] == KEY_V, "swap")
	await process_frame
	panel._select_device(1)
	edit.pressed.emit()
	root.push_input(_pad(7, JOY_BUTTON_X), true)
	_check(player.has_node("SystemSheet"), "missing pad collision")
	if not player.has_node("SystemSheet"):
		return
	player.get_node("SystemSheet").cancel.pressed.emit()
	_check(player._ui.values.bindings.gamepad == mapping.gamepad, "cancel pad swap")
	await process_frame
	edit.pressed.emit()
	root.push_input(_pad(7, JOY_BUTTON_INVALID), true)
	_check(player.has_node("SystemSheet"), "invalid pad closed capture")
	root.push_input(_pad(7, JOY_BUTTON_PADDLE1), true)
	_check(player._ui.values.bindings.gamepad[5] == JOY_BUTTON_PADDLE1, "pad remap")
	await process_frame
	edit.pressed.emit()
	root.push_input(_key(KEY_BACKSPACE), true)
	_check(not player.has_node("SystemSheet") and player._ui.values.bindings.gamepad[5] == -1, "clear")
	await process_frame
	var saved := ConfigFile.new()
	_check(saved.load(player.settings_path()) == OK and saved.get_value("formal_ui", "bindings", {}) == player._ui.values.bindings,
			"shortcut changes were not saved")
	panel._change("bindings", mapping)
	player._close_overlay()
	_check(player._ui.values.bindings == mapping and player._overlay == null, "restored shortcuts")


func _check_player(player: Node) -> void:
	var hub = player._ui.system_hub
	var original: Dictionary = player._state
	player._title.hide()
	# Exercise the real input handlers synchronously. Never advance this
	# synthetic line or let a process frame save it.
	player._playing = true
	player._state = {"kind": "line"}
	var buttons: Array = player._ui.values.bindings.gamepad
	var original_skip: int = buttons[3]
	buttons[3] = -1
	_check(not hub.consume(_pad(10, JOY_BUTTON_INVALID)) and hub._skip_holds.is_empty(), "invalid pad matched unbound skip")
	buttons[3] = original_skip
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
	var gestures := [player._held_gestures, player._cinema_gestures, player._np_device_gestures,
			player._age_gestures, player._ui.quick_held]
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
	_check_quick_handoff(player)
	player._state = {"kind": "line", "np_r10_sha256": "synthetic"}
	player._input(_pad(1, JOY_BUTTON_RIGHT_SHOULDER))
	_check(not player._np_fast_input.is_empty(), "NP modifier not held")
	Input.joy_connection_changed.emit(1, false)
	_check(player._np_fast_input.is_empty(), "stuck NP modifier")
	_check_prompt(player)
	player._state = original
	player._playing = false


func _check_quick_handoff(player: Node) -> void:
	var ui = player._ui
	var hub = ui.system_hub
	player._input(_pad(1, JOY_BUTTON_RIGHT_SHOULDER))
	var synthetic := Gesture.physical_key(hub._skip_holds.values()[0])
	hub._suppressed[MOUSE_BUTTON_RIGHT] = true
	var key := _key(KEY_ENTER)
	var held := Gesture.physical_key(key)
	var other := Gesture.physical_key(_pad(10, JOY_BUTTON_A))
	player._held_gestures[held] = true
	player._np_device_gestures[other] = true
	player._np_fast_input[Vector2i.ZERO] = true
	player._handoff_quick_input()
	_check(hub._skip_holds.is_empty() and hub._suppressed.is_empty() and player._force_skip_keys.is_empty()
			and player._np_fast_input.is_empty() and player._held_gestures.is_empty()
			and player._np_device_gestures.is_empty() and not ui.quick_held.has(synthetic),
			"quick restore left a skip or pointer active")
	_check(ui.quick_held.has(held) and ui.quick_held.has(other), "quick restore lost physical presses")
	ui.pending_quick_load = 17
	ui._input(_pad(1, JOY_BUTTON_A))
	Input.joy_connection_changed.emit(1, false)
	_check(not ui.quick_held.has(Gesture.physical_key(_pad(1, JOY_BUTTON_A))) and ui.quick_held.has(other),
			"quick restore lost another controller")
	ui.pending_quick_load = null
	key.echo = true
	ui._input(key)
	_check(ui.quick_held.has(held), "accepted repeat after quick restore")
	key.echo = false
	key.pressed = false
	ui._input(key)
	_check(not ui.quick_held.has(held), "quick restore lost release")
	ui._input(_pad(10, JOY_BUTTON_A))
	_check(not ui.quick_held.has(other), "quick restore blocked fresh press")


func _check_prompt(player: Node) -> void:
	var reader = player._ui.reader
	var accept: JoyButton = player._ui.values.bindings.gamepad[0]
	var story_visible: bool = player._story.visible
	player._story.show()
	player._state = {"kind": "choice", "prompt": "风从屋檐吹过。".repeat(75),
			"options": [{"id": "left", "text": "左"}, {"id": "right", "text": "右"}]}
	for reason: String in ["disconnect", "pause", "focus", "settings", "page", "dialog", "confirm"]:
		player._show_choices(player._state)
		_check(reader.pages.page_count() > 3 and root.gui_get_focus_owner() == player._dialogue, "prompt focus")
		player._input(_pad(1, accept))
		match reason:
			"disconnect":
				Input.joy_connection_changed.emit(1, false)
			"pause":
				paused = true
				paused = false
			"focus":
				player.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_OUT)
				player.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_IN)
			"settings":
				player._open_overlay(player._settings)
				var panel = player._ui.preferences
				panel._activate(1)
				var slider: HSlider = panel._pages[1].find_children("Slider", "HSlider", true, false)[0]
				slider.grab_focus()
				panel._apply_range("text_size", 40 if slider.value != 40 else 24)
				_check(root.gui_get_focus_owner() == slider, "reflow took slider focus")
				player._close_overlay()
				_check(root.gui_get_focus_owner() == player._dialogue, "prompt focus on return")
			"page":
				reader.advance_page()
			"dialog":
				player._confirm.show()
				player._input(_pad(1, accept, false))
				player._confirm.hide()
			"confirm":
				player._ask("继续？", func(): pass)
				player._confirm._finish(false)
		var page: int = reader.pages.page
		player._input(_pad(1, accept, false))
		_check(reader.pages.page == page, "late prompt release after " + reason)
		page = reader.pages.page
		player._input(_pad(10, accept))
		Input.joy_connection_changed.emit(1, false)
		player._input(_pad(1, accept, false))
		_check(reader.pages.page == page, "other controller released a prompt press")
		player._input(_pad(10, accept, false))
		_check(reader.pages.page == page + 1, "fresh prompt press after " + reason)
	player._show_choices(player._state)
	var first: int = reader.pages.page
	var key := _key(KEY_ENTER)
	root.push_input(key, true)
	key = _key(KEY_ENTER)
	key.ctrl_pressed = true
	key.pressed = false
	root.push_input(key, true)
	key = _key(KEY_ENTER)
	key.pressed = false
	root.push_input(key, true)
	_check(reader.pages.page == first, "modified key-up left a prompt press")
	root.push_input(_key(KEY_ENTER), true)
	root.push_input(key, true)
	_check(reader.pages.page == first + 1, "keyboard prompt turn")
	var touch := InputEventScreenTouch.new()
	touch.index = 3
	touch.position = Vector2(300, 300)
	touch.pressed = true
	player._input(touch)
	touch.pressed = false
	touch.canceled = true
	player._input(touch)
	touch.canceled = false
	player._input(touch)
	_check(reader.pages.page == first + 1, "canceled touch turned a prompt page")
	for i in reader.pages.page_count():
		if not reader.advance_page():
			break
	var option: Button = player._choice_rows.get_child(1)
	option.grab_focus()
	player._open_overlay(player._settings)
	player._close_overlay()
	_check(player._choice.visible and root.gui_get_focus_owner() == option, "restore selected option")
	player._story.visible = story_visible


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
