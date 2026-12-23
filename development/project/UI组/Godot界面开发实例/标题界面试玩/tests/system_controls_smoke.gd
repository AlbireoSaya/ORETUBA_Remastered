extends SceneTree

const UI = preload("res://system/system_ui.gd")
const SmoothScroll = preload("res://system/smooth_scroll.gd")

var _hover := 0
var _down := 0
var _actions := 0
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 960)
	var stage := Control.new()
	stage.size = Vector2(1280, 960)
	root.add_child(stage)

	var toggle := UI.make_button("02", "card")
	toggle.toggle_mode = true
	toggle.set_pressed_no_signal(true)
	toggle.position = Vector2(50, 50)
	toggle.size = Vector2(200, 70)
	stage.add_child(toggle)
	UI.wire_feedback(toggle, _mark_hover, _mark_down)
	toggle.pressed.connect(_mark_action)
	await process_frame

	var rest := toggle.get_theme_stylebox("normal")
	var selected := toggle.get_theme_stylebox("pressed")
	var hover := toggle.get_theme_stylebox("hover_pressed")
	_check(rest != selected and selected != hover, "A selected row has separate rest and hover skins")
	_move(Vector2(90, 80))
	_move(Vector2(91, 80))
	_check(_hover == 1 and toggle.get_draw_mode() == BaseButton.DRAW_HOVER_PRESSED, "Entering once uses selected hover skin")
	_button(Vector2(90, 80), true)
	_check(_down == 1 and _actions == 0, "Physical press emits only down")
	_check(toggle.get_theme_stylebox("normal") != rest, "Held selected row displays the held skin")
	_move(Vector2(300, 80), MOUSE_BUTTON_MASK_LEFT)
	_move(Vector2(90, 80), MOUSE_BUTTON_MASK_LEFT)
	_button(Vector2(90, 80), false)
	_check(_down == 1 and _actions == 0 and toggle.button_pressed, "Drag out and re-enter cancels activation without changing selection")
	_check(toggle.get_theme_stylebox("normal") == rest, "Cancelled button restores native skins")
	_button(Vector2(90, 80), true)
	_button(Vector2(90, 80), false)
	_check(_down == 2 and _actions == 1 and not toggle.button_pressed, "Valid release silently activates and updates the native toggle")
	toggle.disabled = true
	_move(Vector2(300, 80))
	var quiet_count := _hover
	_move(Vector2(90, 80))
	_button(Vector2(90, 80), true)
	_button(Vector2(90, 80), false)
	_check(_hover == quiet_count and _down == 2 and _actions == 1, "Disabled command produces no action or audio event")


	var command := UI.make_button("保存", "primary")
	command.position = Vector2(50, 160)
	command.size = Vector2(145, 44)
	stage.add_child(command)
	UI.wire_feedback(command, _mark_hover, _mark_down)
	command.pressed.connect(_mark_action)
	var tab := UI.make_button("音量", "tab")
	tab.toggle_mode = true
	tab.position = Vector2(50, 230)
	tab.size = Vector2(145, 44)
	stage.add_child(tab)
	UI.wire_feedback(tab, _mark_hover, _mark_down)
	var current_down := _down
	_move(command.get_global_rect().get_center())
	_check(command.get_draw_mode() == BaseButton.DRAW_HOVER, "Command uses hover style on entry")
	_button(command.get_global_rect().get_center(), true)
	_check(command.get_draw_mode() == BaseButton.DRAW_PRESSED, "Command uses held style before release")
	_button(command.get_global_rect().get_center(), false)
	_check(_down == current_down + 1 and _actions == 2, "Command activates exactly once on silent release")
	_move(tab.get_global_rect().get_center())
	_button(tab.get_global_rect().get_center(), true)
	_button(tab.get_global_rect().get_center(), false)
	_check(tab.button_pressed and tab.get("selection_mark") == UI.SELECTION_MARK, "Selected tab uses the independent artwork mark")

	var scroll := SmoothScroll.new()
	scroll.position = Vector2(300, 160)
	scroll.size = Vector2(430, 310)
	stage.add_child(scroll)
	var content := Control.new()
	content.custom_minimum_size = Vector2(400, 930)
	scroll.add_child(content)
	var slider := UI.make_slider()
	slider.position = Vector2(30, 30)
	slider.size = Vector2(250, 45)
	slider.min_value = 0.0
	slider.max_value = 100.0
	slider.step = 1.0
	content.add_child(slider)
	UI.wire_feedback(slider, _mark_hover, _mark_down)
	await process_frame
	await process_frame

	var start := Vector2(380, 214)
	var finish := Vector2(540, 214)
	_move(start)
	var before_slider_down := _down
	var thumb := slider.get_theme_icon("grabber_highlight")
	_button(start, true)
	_check(_down == before_slider_down + 1, "Starting slider drag emits a single down")
	_check(slider.get_theme_icon("grabber_highlight") != thumb, "Dragging uses distinct held thumb")
	_move(finish, MOUSE_BUTTON_MASK_LEFT)
	_button(finish, false)
	_check(slider.value > 75.0 and _down == before_slider_down + 1, "Native slider moves continuously and release adds no sound")
	_check(slider.get_theme_icon("grabber_highlight") == thumb, "Released slider retrieves hover thumb")
	var before_scroll := slider.value
	_button(finish, true, MOUSE_BUTTON_WHEEL_DOWN)
	_check(slider.value == before_scroll and scroll.scroll_vertical == 0, "Wheel over slider belongs to scroll tween")
	await create_timer(0.05).timeout
	var during := scroll.scroll_vertical
	_check(during > 0 and during < 74, "Scroll displayed an intermediate frame")
	_button(Vector2(400, 310), true, MOUSE_BUTTON_WHEEL_UP)
	await create_timer(0.20).timeout
	_check(scroll.scroll_vertical == 0, "Reverse from current scroll reaches the top")
	_button(Vector2(400, 310), true, MOUSE_BUTTON_WHEEL_DOWN)
	_button(Vector2(400, 310), true, MOUSE_BUTTON_WHEEL_DOWN)
	await create_timer(0.20).timeout
	_check(scroll.scroll_vertical == 148, "Two wheel detents accumulate on the same destination")
	scroll.scroll_to_offset(9999)
	var bar := scroll.get_v_scroll_bar()
	_check(scroll.scroll_vertical == int(bar.max_value - bar.page), "Offset is bounded by content extent")
	scroll.scroll_to_offset(200, true)
	await create_timer(0.05).timeout
	scroll.stop_scroll()
	var stopped := scroll.scroll_vertical
	await create_timer(0.2).timeout
	_check(scroll.scroll_vertical == stopped, "Stopping scroll preserves the visible tab offset")
	print("System controls: failures=%d hover=%d down=%d actions=%d intermediate_scroll=%d stopped_scroll=%d" % [_failures, _hover, _down, _actions, during, stopped])
	quit(0 if _failures == 0 else 1)


func _move(point: Vector2, mask := 0) -> void:
	var event := InputEventMouseMotion.new()
	event.position = point
	event.global_position = point
	event.button_mask = mask
	root.push_input(event, true)


func _button(point: Vector2, pressed: bool, index := MOUSE_BUTTON_LEFT) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = index
	event.pressed = pressed
	event.factor = 1.0
	root.push_input(event, true)


func _mark_hover() -> void:
	_hover += 1


func _mark_down() -> void:
	_down += 1


func _mark_action() -> void:
	_actions += 1


func _check(condition: bool, message: String) -> void:
	if not condition:
		_failures += 1
		printerr("FAIL: ", message)
