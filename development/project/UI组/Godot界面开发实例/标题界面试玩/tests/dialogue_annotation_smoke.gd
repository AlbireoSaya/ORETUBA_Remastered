extends SceneTree

const DIALOGUE = preload("res://dialogue/dialogue.tscn")
const EVIDENCE := "res://test_evidence/dialogue-annotation-r01"
const STAGE := Vector2(156, 480)
const AUTO := Vector2(1094, 870)
const FAST := Vector2(1190, 870)
var _demo: Control
var _badge: Control
var _popup: Control
var _reading: Timer
var _failed := false
var _sounds: Array[String] = []


func _initialize() -> void:
	_test.call_deferred()


func _test() -> void:
	root.size = Vector2i(1280, 960)
	if _captures_enabled():
		root.set_flag(Window.FLAG_NO_FOCUS, true)
	change_scene_to_packed(DIALOGUE)
	await scene_changed
	_demo = current_scene
	_badge = _demo.get_node("AnnotationBadge")
	_popup = _demo.get_node("AnnotationPopup")
	_reading = _demo.get_node("ReadingTimer")
	_demo.sound_requested.connect(func(kind: String) -> void: _sounds.append(kind))
	var mark := _badge.get_global_rect().get_center()
	var lines := _read_lines()
	var speaker := _demo.get_node("Speaker") as Label
	var speaker_box := speaker.get_global_rect()
	_check(_demo.page_index == 0 and _badge.visible and not _popup.visible, "Annotated first page is readable")
	_check(_badge.get_global_rect().end.y < speaker_box.position.y, "Badge is above the unshifted speaker")
	_check(_state() == 0, "Rest artwork")
	await _capture("question-rest")

	_pointer(mark)
	_pointer(mark + Vector2(1, 0))
	_check(_state() == 1 and _sounds == ["hover"], "Hover artwork and one soft hover cue")
	await _capture("question-hover")
	_mouse(mark, MOUSE_BUTTON_LEFT, true)
	_check(_state() == 2 and not _popup.visible and _sounds == ["hover", "down"], "Physical held state and down cue")
	await _capture("question-down")
	_pointer(STAGE, true)
	_mouse(STAGE, MOUSE_BUTTON_LEFT, false)
	_check(_state() == 0 and not _popup.visible and _demo.page_index == 0, "Dragging out cancels help and dialogue advancement")
	_check(_sounds == ["hover", "down"], "Cancelled release is silent")

	_click(mark)
	_check(_popup.visible and _demo.page_index == 0, "A valid release opens the note exactly on this sentence")
	_check(_sounds == ["hover", "down", "hover", "down"], "Valid release has no extra sound")
	var body := _popup.get_node("Panel/Scroll/Body") as Label
	_check(body.text.contains("“目光”指视线"), "Popup presents the prewritten visual explanation")
	_check(_read_lines() == lines and speaker.get_global_rect() == speaker_box, "The three lines and the speaker do not move")
	await _capture("popup-open")
	_click(STAGE)
	_mouse(STAGE, MOUSE_BUTTON_WHEEL_DOWN, true)
	_mouse(STAGE, MOUSE_BUTTON_WHEEL_DOWN, false)
	_check(_popup.visible and _demo.page_index == 0, "Backdrop click and wheel stay in the popup")
	_escape()
	_check(not _popup.visible and current_scene == _demo and _demo.page_index == 0 and _badge.visible, "Escape restores the same sentence")
	await _capture("popup-closed")

	_click(AUTO)
	_click(mark)
	var left := _reading.time_left
	await create_timer(0.50).timeout
	_check(_demo.reading_mode == "自动" and _reading.paused and _demo.page_index == 0 and is_equal_approx(_reading.time_left, left), "Auto keeps its remaining wait while the help is open")
	var close_button := _popup.get_node("Panel/Close") as Button
	_check(close_button.is_visible_in_tree() and close_button.text == "关闭", "Popup displays a close button")
	_click(close_button.get_global_rect().get_center())
	_check(not _popup.visible and not _reading.paused and _demo.page_index == 0, "Close button resumes auto on the same sentence")
	await create_timer(0.12).timeout
	_check(_reading.time_left < left, "Auto countdown proceeds after closing")

	_click(FAST)
	_pointer(mark)
	_mouse(mark, MOUSE_BUTTON_LEFT, true)
	await create_timer(0.48).timeout
	_check(_demo.reading_mode == "快进" and _demo.page_index == 0 and _reading.paused, "Holding a note in fast mode holds its owning page")
	_mouse(mark, MOUSE_BUTTON_LEFT, false)
	await create_timer(0.49).timeout
	_check(_popup.visible and _demo.page_index == 0 and _reading.paused, "Fast mode waits while the annotation is open")
	_right_click(STAGE)
	_check(not _popup.visible and _demo.page_index == 0 and not _reading.paused, "Right click dismisses without advancing")
	await _reading.timeout
	await process_frame
	_check(_demo.page_index == 1 and not _badge.visible, "Fast resumes into the page without a note")
	_click(FAST)
	await _capture("no-annotation")
	_sounds.clear()
	_pointer(mark)
	_check(_sounds.is_empty() and not _badge.visible, "A page without a note has no badge hot zone or cue")
	_click(mark)
	_check(_demo.page_index == 2 and not _popup.visible and _sounds.is_empty(), "The hidden badge leaves a normal click on the stage")
	if not _failed:
		print("PASS annotation: three ink states, two cues, drag cancel, written note, blocked backdrop, button/Escape/right close, auto and fast resume, unannotated page")
	quit(1 if _failed else 0)


func _read_lines() -> Array:
	var blocks := []
	for index in range(1, 4):
		var line := _demo.get_node("Line%d" % index) as Label
		blocks.append([line.text, line.get_global_rect()])
	return blocks


func _state() -> int:
	var ink := _badge.get_node("Ink") as ColorRect
	return int(ink.material.get_shader_parameter("state"))


func _click(position: Vector2) -> void:
	_pointer(position)
	_mouse(position, MOUSE_BUTTON_LEFT, true)
	_mouse(position, MOUSE_BUTTON_LEFT, false)


func _right_click(position: Vector2) -> void:
	_pointer(position)
	_mouse(position, MOUSE_BUTTON_RIGHT, true)
	_mouse(position, MOUSE_BUTTON_RIGHT, false)


func _pointer(position: Vector2, held := false) -> void:
	var event := InputEventMouseMotion.new()
	event.position = position
	event.global_position = position
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if held else 0
	root.push_input(event, true)


func _mouse(position: Vector2, button: MouseButton, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = position
	event.global_position = position
	event.button_index = button
	event.pressed = pressed
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed and button == MOUSE_BUTTON_LEFT else 0
	root.push_input(event, true)


func _escape() -> void:
	for pressed: bool in [true, false]:
		var event := InputEventKey.new()
		event.keycode = KEY_ESCAPE
		event.physical_keycode = KEY_ESCAPE
		event.pressed = pressed
		root.push_input(event, true)


func _captures_enabled() -> bool:
	return OS.get_cmdline_user_args().has("--capture")


func _capture(suffix: String) -> void:
	if not _captures_enabled():
		return
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var frame := root.get_texture().get_image()
	DirAccess.make_dir_recursive_absolute(EVIDENCE)
	_check(frame.get_size() == Vector2i(1280, 960), "Render has design resolution")
	_check(frame.save_png(EVIDENCE.path_join(suffix + ".png")) == OK, "Capture " + suffix)


func _check(condition: bool, detail: String) -> void:
	if not condition:
		_failed = true
		printerr("FAIL annotation: ", detail)
