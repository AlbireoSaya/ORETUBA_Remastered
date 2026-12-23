extends RefCounted

const Story = preload("res://story.gd")

var _game: Control
var _viewport: Viewport
var _failures := PackedStringArray()


func run(game: Control) -> void:
	_game = game
	_viewport = game.get_viewport()
	var profile := OS.get_environment("WINGLESS_SMOKE_PROFILE").replace("\\", "/").to_lower()
	var settings_path := ProjectSettings.globalize_path("user://settings.cfg").replace("\\", "/").to_lower()
	if profile.is_empty() or not settings_path.begins_with(profile + "/") or FileAccess.file_exists("user://settings.cfg"):
		push_error("VN_GRAPH_WINDOW_FAIL requires a fresh isolated profile")
		game.get_tree().quit(1)
		return
	if DisplayServer.get_name() == "headless":
		push_error("VN_GRAPH_WINDOW_FAIL requires a rendered Windows run")
		game.get_tree().quit(1)
		return

	await _layout()
	await _test_window()
	await _test_graph()

	await _game.get_tree().create_timer(0.28).timeout
	for failure in _failures:
		push_error("VN_GRAPH_WINDOW_FAIL " + failure)
	if _failures.is_empty():
		print("VN_GRAPH_WINDOW_SMOKE_OK")
	_game.get_tree().quit(int(not _failures.is_empty()))


func _layout() -> void:
	await _game.get_tree().process_frame
	await _game.get_tree().process_frame


func _check(value: bool, label: String) -> void:
	if not value:
		_failures.append(label)


func _key(code: Key, destination: Viewport = null) -> void:
	var target := _viewport if destination == null else destination
	var event := InputEventKey.new()
	event.keycode = code
	event.pressed = true
	target.push_input(event, true)
	event = event.duplicate()
	event.pressed = false
	target.push_input(event, true)


func _click(control: Control, button := MOUSE_BUTTON_LEFT) -> void:
	var point := control.get_global_rect().get_center()
	_motion(point)
	_button(button, point, true)
	_button(button, point, false)


func _motion(point: Vector2, delta := Vector2.ZERO, buttons := 0) -> void:
	var event := InputEventMouseMotion.new()
	event.position = point
	event.global_position = point
	event.relative = delta
	event.button_mask = buttons
	_viewport.push_input(event, true)




func _test_window() -> void:
	var title: Control = _game.get_node("TitlePage")
	var settings: Control = _game.get_node("SettingsOverlay")
	var mode_option: OptionButton = settings.get_node("Card/WindowMode")
	var size_option: OptionButton = settings.get_node("Card/WindowSize")
	var window := _game.get_window()
	var start_size := DisplayServer.window_get_size()
	_check(title.visible and window.mode == Window.MODE_WINDOWED, "fresh run is windowed on the title")
	_check(start_size == Vector2i(1280, 720) and window.size == start_size, "native default client area 1280x720, got " + str(start_size))
	_check(not window.unresizable and not DisplayServer.window_get_flag(DisplayServer.WINDOW_FLAG_RESIZE_DISABLED), "native resize flag leaves border resizable")

	_click(title.get_node("Card/Settings"))
	await _layout()
	_check(settings.visible and mode_option.get_selected_id() == 0 and size_option.get_selected_id() == 2, "settings show default window mode and resolution")
	await _select_id(size_option, 0)
	await _wait_window(Window.MODE_WINDOWED, Vector2i(960, 540))

	var custom := Vector2i(1030, 540)
	DisplayServer.window_set_size(custom)
	await _wait_window(Window.MODE_WINDOWED, custom)
	await _layout()
	var custom_label := size_option.get_item_text(size_option.selected)
	_check(size_option.get_selected_id() == 5 and custom_label.contains("1030") and custom_label.contains("540"), "native resize appears as current custom size")

	await _select_id(mode_option, 1)
	await _wait_window(Window.MODE_FULLSCREEN)
	_check(mode_option.get_selected_id() == 1 and size_option.disabled, "fullscreen mode owns sizing")
	await _select_id(mode_option, 0)
	await _wait_window(Window.MODE_WINDOWED, custom)
	await _layout()
	_check(size_option.get_selected_id() == 5, "fullscreen return remembers custom size")
	var saved := ConfigFile.new()
	var loaded := saved.load("user://settings.cfg")
	_check(loaded == OK and saved.get_value("display", "fullscreen", true) == false and saved.get_value("display", "windowed_size", Vector2i.ZERO) == custom, "isolated profile saves restored windowed size")
	_click(settings.get_node("Card/Close"), MOUSE_BUTTON_RIGHT)
	_check(not settings.visible and title.visible, "window settings return to title")
	print("VN_WINDOW_OK native %sx%s resizable preset=960x540 custom=%sx%s fullscreen-roundtrip" % [start_size.x, start_size.y, window.size.x, window.size.y])


func _select_id(option: OptionButton, id: int) -> void:
	var index := option.get_item_index(id)
	_check(index >= 0 and not option.is_item_disabled(index), "enabled window setting item %s=%d" % [option.name, id])
	if index < 0 or option.is_item_disabled(index):
		return
	_click(option)
	await _layout()
	var popup := option.get_popup()
	_check(popup.visible, "native option menu opens: " + String(option.name))
	if not popup.visible:
		return
	popup.set_focused_item(index)
	var enter := InputEventKey.new()
	enter.keycode = KEY_ENTER
	enter.physical_keycode = KEY_ENTER
	enter.pressed = true
	Input.parse_input_event(enter)
	Input.flush_buffered_events()
	var release: InputEventKey = enter.duplicate()
	release.pressed = false
	Input.parse_input_event(release)
	Input.flush_buffered_events()
	await _layout()
	_check(option.get_selected_id() == id and not popup.visible, "choosing option sets its item ID")


func _wait_window(mode: Window.Mode, size := Vector2i.ZERO) -> void:
	var window := _game.get_window()
	for _frame in 48:
		if window.mode == mode and (size == Vector2i.ZERO or DisplayServer.window_get_size() == size):
			return
		await _game.get_tree().process_frame
	_check(false, "window transition expected mode %s size %s, got mode %s size %s" % [mode, size, window.mode, DisplayServer.window_get_size()])


func _test_graph() -> void:
	var title: Control = _game.get_node("TitlePage")
	var dialogue: Control = _game.get_node("Dialogue")
	var message: Label = _game.get_node("Dialogue/Message")
	var flow: Control = _game.get_node("FlowOverlay")
	var clip: Control = flow.get_node("Card/Viewport")
	var canvas: Control = clip.get_node("Canvas")
	var vertical: VScrollBar = flow.get_node("Card/ScrollVertical")
	var horizontal: HScrollBar = flow.get_node("Card/ScrollHorizontal")

	_check(title.visible, "normal start and settings return to title")
	_click(title.get_node("Card/Start"))
	_check(dialogue.visible and message.text == Story.OPENING[0]["text"], "title starts opening")
	_key(KEY_F)
	await _layout()
	_check(flow.visible, "F opens flow chart")
	var opening := message.text
	var branch_a: Control = canvas.get_node("Alley")
	var branch_b: Control = canvas.get_node("Station")
	var common_y: float = canvas.get_node("Common").position.y
	var fork_y: float = canvas.get_node("Fork").position.y
	var end_y: float = canvas.get_node("AlleyEnd").position.y
	_check(common_y < fork_y and fork_y < minf(branch_a.position.y, branch_b.position.y) and maxf(branch_a.position.y, branch_b.position.y) < end_y, "flow chart runs from top to bottom")
	var left_route: String = Story.ROUTE_ORDER[0]
	var right_route: String = Story.ROUTE_ORDER[1]
	_check(String(branch_a.get_node("Title").text).contains(Story.ROUTES[left_route]["choice"]), "left tile shows its actual choice text")
	_check(String(branch_b.get_node("Title").text).contains(Story.ROUTES[right_route]["choice"]), "right tile shows its actual choice text")
	_check(canvas.get_node("Common/Status").text == "当前位置", "opening tile is marked current")
	_check(canvas.get_node("Station/Status").text == "待探索", "unvisited tile is marked")

	var point := clip.get_global_rect().get_center()
	var original_scale := canvas.scale.x
	_wheel(MOUSE_BUTTON_WHEEL_UP, point)
	await _layout()
	var enlarged_scale := canvas.scale.x
	_check(enlarged_scale > original_scale, "wheel-up zooms in")
	_wheel(MOUSE_BUTTON_WHEEL_DOWN, point)
	await _layout()
	_check(canvas.scale.x < enlarged_scale, "wheel-down zooms out")
	for _step in 14:
		_wheel(MOUSE_BUTTON_WHEEL_UP, point)
	await _layout()
	_check(vertical.visible and horizontal.visible, "native vertical and horizontal scrollbars are visible")
	_check(vertical.max_value - vertical.page > 48 and horizontal.max_value - horizontal.page > 48, "zoom makes both axes scrollable")
	var maximum_scale := canvas.scale.x
	var scrollbar_point := vertical.get_global_rect().get_center()
	_wheel(MOUSE_BUTTON_WHEEL_DOWN, scrollbar_point)
	_check(canvas.scale.x < maximum_scale, "wheel over scrollbar still zooms")
	_wheel(MOUSE_BUTTON_WHEEL_UP, scrollbar_point)

	var value_before := vertical.value
	_drag_vertical_thumb(vertical)
	await _layout()
	_check(absf(vertical.value - value_before) > 5, "dragging the right thumb moves vertical view")
	_check_bar_sync(canvas, vertical, horizontal, "right thumb")
	var before_pan := Vector2(horizontal.value, vertical.value)
	var delta := Vector2(
		-54 if horizontal.value < (horizontal.max_value - horizontal.page) / 2.0 else 54,
		-60 if vertical.value < (vertical.max_value - vertical.page) / 2.0 else 60
	)
	_drag(point, point + delta)
	await _layout()
	_check(absf(horizontal.value - before_pan.x) > 5 and absf(vertical.value - before_pan.y) > 5, "canvas drags both axes")
	_check_bar_sync(canvas, vertical, horizontal, "two-axis canvas drag")
	_check(flow.visible and message.text == opening, "panning does not jump or advance")
	print("VN_GRAPH_NAV_OK vertical zoom %.2f->%.2f thumbs and two-axis pan" % [original_scale, canvas.scale.x])

	for _step in 16:
		_wheel(MOUSE_BUTTON_WHEEL_DOWN, point)
	await _layout()

	var confirm: Control = flow.get_node("Confirm")
	for tile_name in ["Fork", "Alley", "Station", "AlleyEnd", "StationEnd"]:
		_check(canvas.get_node(tile_name).disabled, "unvisited tile is locked: " + tile_name)
	var common: Button = canvas.get_node("Common")
	await _reveal_tile(branch_a, clip)
	_click(branch_a)
	_check(flow.visible and not confirm.visible and message.text == opening, "locked chart tile has no jump")
	await _reveal_tile(common, clip)
	_check(not common.disabled and clip.get_global_rect().has_point(common.get_global_rect().get_center()), "visited opening can be selected")
	_click(common)
	_check(confirm.visible and flow.visible, "visited tile asks before jumping")
	_click(confirm.get_node("Card/Yes"))
	_check(not flow.visible and dialogue.visible and message.text == opening and message.visible_characters != -1, "confirmed jump returns without a leaked click")
	_key(KEY_SPACE)
	_check(message.text == opening and message.visible_characters == -1, "reading resumes from jumped line")
	print("VN_GRAPH_JUMPS_OK opening confirmed, unvisited stages locked")


func _wheel(button: MouseButton, point: Vector2) -> void:
	_button(button, point, true)
	_button(button, point, false)


func _drag(origin: Vector2, destination: Vector2) -> void:
	_motion(origin)
	_button(MOUSE_BUTTON_LEFT, origin, true)
	_motion(destination, destination - origin, MOUSE_BUTTON_MASK_LEFT)
	_button(MOUSE_BUTTON_LEFT, destination, false)


func _drag_vertical_thumb(bar: VScrollBar) -> void:
	var rect := bar.get_global_rect()
	var thumb_length := rect.size.y * bar.page / maxf(bar.max_value - bar.min_value, 1.0)
	var travel := maxf(rect.size.y - thumb_length, 0.0)
	var limit := maxf(bar.max_value - bar.page - bar.min_value, 1.0)
	var offset := thumb_length * 0.5 + travel * (bar.value - bar.min_value) / limit
	var center := Vector2(rect.get_center().x, rect.position.y + offset)
	var motion := 48.0 if center.y < rect.get_center().y else -48.0
	_drag(center, center + Vector2(0.0, motion))


func _check_bar_sync(canvas: Control, vertical: VScrollBar, horizontal: HScrollBar, stage: String) -> void:
	_check(absf(vertical.value + canvas.position.y) < 1.1 and absf(horizontal.value + canvas.position.x) < 1.1, "view offset agrees with scrollbar positions: " + stage)


func _reveal_tile(tile: Control, clip: Control) -> void:
	var view := clip.get_global_rect()
	var center := view.get_center()
	var limit := view.size * 0.32
	for _step in 8:
		var tile_center := tile.get_global_rect().get_center()
		if view.grow(-6).has_point(tile_center):
			return
		var shift := (center - tile_center).clamp(-limit, limit)
		_drag(center, center + shift)
		await _layout()


func _button(button: MouseButton, point: Vector2, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = button
	event.position = point
	event.global_position = point
	event.pressed = pressed
	_viewport.push_input(event, true)
