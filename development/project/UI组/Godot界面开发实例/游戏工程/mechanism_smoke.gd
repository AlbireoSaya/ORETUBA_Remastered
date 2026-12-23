extends RefCounted

const Story = preload("res://story.gd")

var _game: Control
var _viewport: Viewport
var _snapshots := ""
var _failures := PackedStringArray()
var _dialogue: Control
var _message: Label
var _choice: Control
var _ending: Control
var _history: Control
var _history_scroll: ScrollContainer
var _history_rows: Control
var _history_close: Button
var _flow: Control
var _flow_close: Button
var _flow_entry: Button


func run(game: Control) -> void:
	_init_run(game)
	var paths := [
		"Dialogue", "Dialogue/Message", "Choice", "Ending", "Tools/Flow",
		"LogOverlay", "LogOverlay/Card/Close", "LogOverlay/Card/Scroll",
		"LogOverlay/Card/Scroll/Entries", "FlowOverlay", "FlowOverlay/Card/Close",
	]
	for path in paths:
		_check(game.has_node(path), "mechanism control exists: " + path)
	if not _failures.is_empty():
		await _finish()
		return
	_dialogue = game.get_node("Dialogue")
	_message = game.get_node("Dialogue/Message")
	_choice = game.get_node("Choice")
	_ending = game.get_node("Ending")
	_history = game.get_node("LogOverlay")
	_history_scroll = game.get_node("LogOverlay/Card/Scroll")
	_history_rows = game.get_node("LogOverlay/Card/Scroll/Entries")
	_history_close = game.get_node("LogOverlay/Card/Close")
	_flow = game.get_node("FlowOverlay")
	_flow_close = game.get_node("FlowOverlay/Card/Close")
	_flow_entry = game.get_node("Tools/Flow")

	await _wait_layout()
	var initial_text := _message.text
	_check(_dialogue.visible and not _history.visible and not _flow.visible, "normal mode starts at dialogue")
	_check(_message.visible_characters >= 0, "first sentence is still typing")
	await _initial_history_checks(initial_text)
	_wheel(MOUSE_BUTTON_WHEEL_DOWN, _message)
	_check(_message.text == initial_text and _message.visible_characters == -1, "first wheel only completes typing")
	await _snapshot("opening")

	_click(_flow_entry)
	_check_flow("Common", [])
	await _snapshot("flow-opening")
	_key(KEY_SPACE)
	_key(KEY_L)
	_check(_flow.visible and not _history.visible and _message.text == initial_text, "flow overlay owns input")
	_click(_flow_close)
	_check(not _flow.visible and _message.text == initial_text, "flow return does not advance")

	var alley_history := _play_to_choice()
	_key(KEY_F)
	_check_flow("Fork", ["Common"])
	_key(KEY_1)
	_wheel(MOUSE_BUTTON_WHEEL_DOWN, _flow)
	_check(_flow.visible and _choice.visible, "branch key and chart zoom do not select a story choice")
	_key(KEY_ESCAPE)
	_check(not _flow.visible and _choice.visible, "flow Escape does not choose a branch")
	await _snapshot("choice")
	_key(KEY_1)
	_key(KEY_F)
	_check_flow("Alley", ["Common", "Fork"])
	_key(KEY_ESCAPE)
	await _play_to_ending(Story.ROUTE_ORDER[0], alley_history)
	_key(KEY_F)
	_check_flow("AlleyEnd", ["Common", "Fork", "Alley"])
	await _snapshot("flow-first-ending")
	_key(KEY_ESCAPE)
	await _snapshot("left-ending")

	var restart: Button = _ending.get_node("Restart")
	_click(restart)
	_check(_dialogue.visible and _message.text == initial_text, "restart restores opening")
	var history_entry: Button = game.get_node("Tools/Log")
	_click(history_entry)
	await _wait_layout()
	var first_row: Array[String] = [initial_text]
	_check(_history.visible, "history button opens overlay")
	_check_history_order(first_row, "restart clears")
	_click(_history_close)
	_key(KEY_F)
	_check_flow("Common", ["Fork", "Alley", "AlleyEnd"])
	await _snapshot("flow-after-restart")
	_key(KEY_ESCAPE)

	var station_history := _play_to_choice()
	var station: Button = _choice.get_node("Second")
	_click(station)
	_key(KEY_F)
	_check_flow("Station", ["Common", "Fork", "Alley", "AlleyEnd"])
	_key(KEY_ESCAPE)
	await _play_to_ending(Story.ROUTE_ORDER[1], station_history)
	_key(KEY_F)
	_check_flow("StationEnd", ["Common", "Fork", "Alley", "AlleyEnd", "Station"])
	await _snapshot("flow-both-endings")
	_key(KEY_ESCAPE)
	await _snapshot("right-ending")
	_click(restart)
	_check(_dialogue.visible and _message.text == initial_text, "restart from second ending")
	await _finish()


func _check_flow(current: String, explored: Array[String]) -> void:
	_check(_flow.visible, "flow is open for " + current)
	var ending_names := {
		"AlleyEnd": Story.ROUTES[Story.ROUTE_ORDER[0]]["ending"],
		"StationEnd": Story.ROUTES[Story.ROUTE_ORDER[1]]["ending"],
	}
	for node_id in ["Common", "Fork", "Alley", "Station", "AlleyEnd", "StationEnd"]:
		var card := _flow.get_node("Card/Viewport/Canvas/" + node_id)
		var label: Label = card.get_node("Status")
		var state := "待探索"
		if node_id == current:
			state = "当前位置"
		elif explored.has(node_id):
			state = "已走过"
		_check(label.text == state, "%s flow %s is %s (found %s)" % [current, node_id, state, label.text])
		_check(card.disabled == (state == "待探索"), "%s jump access reflects its visit state" % node_id)
		if ending_names.has(node_id):
			var title: Label = card.get_node("Title")
			var expected: String = "结局未揭晓" if state == "待探索" else ending_names[node_id]
			_check(title.text == expected, "%s flow %s title %s (found %s)" % [current, node_id, expected, title.text])
	print("VN_MECHANISM_FLOW current=%s explored=%s" % [current, ",".join(explored)])


func _init_run(game: Control) -> void:
	_game = game
	_viewport = game.get_viewport()
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--evidence-dir="):
			_snapshots = argument.trim_prefix("--evidence-dir=")
	if not _snapshots.is_empty():
		_check(DirAccess.dir_exists_absolute(_snapshots), "snapshot directory exists")
		_check(DisplayServer.get_name() != "headless", "snapshot run has a renderer")


func _check(condition: bool, label: String) -> void:
	if not condition:
		_failures.append(label)


func _finish() -> void:
	# The simulation can skip several lines in one frame. Let the audio thread
	# retire streams stopped by dialogue updates before this diagnostic exits.
	OS.delay_msec(280)
	await _wait_layout()
	if _failures.is_empty():
		print("VN_MECHANISM_SMOKE_OK")
		_game.get_tree().quit()
		return
	for failure in _failures:
		push_error("VN_MECHANISM_SMOKE_FAIL " + failure)
	_game.get_tree().quit(1)


func _wait_layout() -> void:
	await _game.get_tree().process_frame
	await _game.get_tree().process_frame


func _advance_wheel() -> void:
	var line := _message.text
	if _message.visible_characters != -1:
		_wheel(MOUSE_BUTTON_WHEEL_DOWN, _message)
		_check(_message.text == line and _message.visible_characters == -1, "wheel reveals the line")
	_wheel(MOUSE_BUTTON_WHEEL_DOWN, _message)


func _play_to_choice() -> Array[String]:
	var expected: Array[String] = []
	for line in Story.OPENING:
		var text: String = line["text"]
		_check(_dialogue.visible and _message.text == text, "opening in story order: " + text)
		expected.append(text)
		_advance_wheel()
	_check(_choice.visible and not _dialogue.visible, "wheel reaches the choice")
	_wheel(MOUSE_BUTTON_WHEEL_DOWN, _choice)
	_check(_choice.visible and not _dialogue.visible, "wheel-down does not activate a choice")
	return expected


func _play_to_ending(route: String, expected: Array[String]) -> void:
	var lines: Array = Story.ROUTES[route]["lines"]
	for line in lines:
		var text: String = line["text"]
		_check(_dialogue.visible and _message.text == text, "branch %s dialogue: %s" % [route, text])
		expected.append(text)
		if text == lines.back()["text"]:
			_key(KEY_L)
			if route == Story.ROUTE_ORDER[0]:
				await _long_history_checks(expected)
			else:
				await _wait_layout()
				_check(_history.visible, "history opens in the replay route")
				_check_history_order(expected, "second branch")
				_key(KEY_ESCAPE)
			_check(_dialogue.visible and _message.text == text, "history closing does not skip final line")
		_advance_wheel()
	var title: Label = _ending.get_node("Title")
	var ending_text: String = Story.ROUTES[route]["ending"]
	_check(_ending.visible and not _dialogue.visible and title.text == ending_text, "route-specific ending " + ending_text)
	_wheel(MOUSE_BUTTON_WHEEL_DOWN, _ending)
	_check(_ending.visible and title.text == ending_text, "wheel-down does not leave an ending")
	print("VN_MECHANISM_ROUTE %s %s %d dialogue rows" % [route, ending_text, expected.size()])


func _initial_history_checks(initial_text: String) -> void:
	var expected: Array[String] = [initial_text]
	var characters_before_open := _message.visible_characters
	_wheel(MOUSE_BUTTON_WHEEL_UP, _message)
	_check(_history.visible, "wheel-up from dialogue opens history")
	await _wait_layout()
	_check_history_order(expected, "initial")
	_key(KEY_SPACE)
	_check(_history.visible and _message.text == initial_text, "space is confined to history")
	_key(KEY_ESCAPE)
	_check(not _history.visible and _message.text == initial_text, "history Escape closes without advancing")
	_check(_message.visible_characters == characters_before_open, "history preserves the typewriter position")
	_wheel(MOUSE_BUTTON_WHEEL_UP, _message)
	await _wait_layout()
	_check_history_order(expected, "reopened")
	_click(_history_close)
	_check(not _history.visible and _message.text == initial_text, "history return closes without advancing")
	_wheel(MOUSE_BUTTON_WHEEL_UP, _message)
	await _wait_layout()
	_key(KEY_ENTER)
	_check(not _history.visible and _message.text == initial_text, "history Enter closes without advancing")
	_wheel(MOUSE_BUTTON_WHEEL_UP, _message)
	await _wait_layout()
	_wheel(MOUSE_BUTTON_WHEEL_DOWN, _history_scroll)
	_check(not _history.visible and _message.text == initial_text, "bottom wheel closes without advancing")
	print("VN_MECHANISM_HISTORY initial/reopen no duplicate rows, all closes isolate input")


func _check_history_order(expected: Array[String], stage: String) -> void:
	_check(_history_rows.get_child_count() == expected.size(), stage + " history row count")
	for i in mini(expected.size(), _history_rows.get_child_count()):
		var rendered := _node_text(_history_rows.get_child(i))
		_check(rendered.contains(expected[i]), "%s history row %d" % [stage, i + 1])


func _node_text(node: Node) -> String:
	if node is Label:
		return node.text
	if node is RichTextLabel:
		return node.get_parsed_text()
	var text := ""
	for child in node.get_children():
		text += _node_text(child)
	return text


func _at_history_bottom(bar: VScrollBar) -> bool:
	return bar.value + bar.page >= bar.max_value - 0.5


func _long_history_checks(expected: Array[String]) -> void:
	await _wait_layout()
	var bar := _history_scroll.get_v_scroll_bar()
	_check(_history.visible and bar.max_value > bar.page, "long history overflows")
	_check_history_order(expected, "long")
	_check(_at_history_bottom(bar), "long history opens at latest")
	await _snapshot("history-latest")

	var bottom := bar.value
	_wheel(MOUSE_BUTTON_WHEEL_UP, _history_scroll)
	await _wait_layout()
	_check(_history.visible and bar.value < bottom, "long history wheel-up browses older rows")
	_key(KEY_HOME)
	_check(_history.visible and is_equal_approx(bar.value, bar.min_value), "Home reaches oldest history")
	await _snapshot("history-older")
	_key(KEY_END)
	_check(_history.visible and _at_history_bottom(bar), "End reaches latest without closing history")
	_wheel(MOUSE_BUTTON_WHEEL_UP, _history_scroll)
	_key(KEY_ESCAPE)
	_check(not _history.visible, "Escape returns from older history")
	_key(KEY_L)
	await _wait_layout()
	_check(_history.visible and _at_history_bottom(bar), "reopening is positioned at newest history")

	_wheel(MOUSE_BUTTON_WHEEL_UP, _history_scroll)
	await _wait_layout()
	var older_value := bar.value
	_check(not _at_history_bottom(bar), "before scroll: list is above the bottom")
	_wheel(MOUSE_BUTTON_WHEEL_DOWN, _history_scroll)
	await _wait_layout()
	_check(_history.visible and bar.value > older_value, "downstroke that reaches bottom keeps history open")
	for _step in 24:
		if not _history.visible or _at_history_bottom(bar):
			break
		_wheel(MOUSE_BUTTON_WHEEL_DOWN, _history_scroll)
		await _wait_layout()
	_check(_history.visible and _at_history_bottom(bar), "scrolling back reaches and holds bottom")
	_wheel(MOUSE_BUTTON_WHEEL_DOWN, _history_scroll)
	_check(not _history.visible, "one downstroke at bottom closes history")


func _snapshot(name: String) -> void:
	if _snapshots.is_empty() or DisplayServer.get_name() == "headless":
		return
	await RenderingServer.frame_post_draw
	var path := _snapshots.path_join(name + ".png")
	var image := _viewport.get_texture().get_image()
	_check(image != null and not image.is_empty(), "nonempty snapshot " + name)
	if image == null or image.is_empty():
		return
	var saved := image.save_png(path)
	_check(saved == OK, "saved snapshot " + name)
	print("VN_MECHANISM_FRAME %s %sx%s" % [name, image.get_width(), image.get_height()])


func _key(code: Key) -> void:
	var pressed := InputEventKey.new()
	pressed.keycode = code
	pressed.pressed = true
	_viewport.push_input(pressed, true)
	var released: InputEventKey = pressed.duplicate()
	released.pressed = false
	_viewport.push_input(released, true)


func _click(control: Control) -> void:
	var point := control.get_global_rect().get_center()
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	_viewport.push_input(motion, true)
	_pointer_button(MOUSE_BUTTON_LEFT, point)


func _wheel(direction: MouseButton, control: Control) -> void:
	_pointer_button(direction, control.get_global_rect().get_center())


func _pointer_button(button: MouseButton, point: Vector2) -> void:
	var pressed := InputEventMouseButton.new()
	pressed.button_index = button
	pressed.position = point
	pressed.global_position = point
	pressed.pressed = true
	_viewport.push_input(pressed, true)
	var released: InputEventMouseButton = pressed.duplicate()
	released.pressed = false
	_viewport.push_input(released, true)
