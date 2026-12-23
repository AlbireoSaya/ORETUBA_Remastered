extends SceneTree

const TITLE := "res://title.tscn"
const DIALOGUE := "res://dialogue/dialogue.tscn"
const FLOW := "SystemPanels/Flowchart"
const SIDEBAR_FLOW := Vector2(1164, 176)
const STAGE := Vector2(640, 464)
const REPLAY := Vector2(1094, 762)
const AUTO := Vector2(1094, 870)
const FAST := Vector2(1190, 870)

var _failed := false


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 960)
	if OS.get_cmdline_user_args().has("--capture-flow"):
		root.set_flag(Window.FLAG_NO_FOCUS, true)

	change_scene_to_file(TITLE)
	await scene_changed
	var title := current_scene
	var title_menu: Control = title.get_node("Menu")
	var flow_button := _center(title_menu.get_node("Button3"))
	_click(flow_button)
	var chart: Control = title.get_node_or_null(FLOW)
	_check(chart != null and chart.is_open() and not title_menu.visible, "Title opens the actual flowchart")
	if chart == null:
		quit(1)
		return
	await _capture("from-title")
	_key(KEY_ESCAPE)
	_check(not chart.is_open() and title_menu.visible and current_scene == title, "Escape returns to the same title")
	_click(flow_button)
	_mouse(STAGE, MOUSE_BUTTON_RIGHT, true)
	_mouse(STAGE, MOUSE_BUTTON_RIGHT, false)
	_check(not chart.is_open() and title_menu.visible, "Right click returns to the title")
	_click(flow_button)
	_click(_center(chart.find_child("ReturnButton", true, false)))
	_check(not chart.is_open() and title_menu.visible, "The on-screen button returns to the title")

	_click(_center(title_menu.get_node("Button1")))
	var deadline := Time.get_ticks_msec() + 2500
	while (current_scene == null or current_scene.scene_file_path != DIALOGUE) and Time.get_ticks_msec() < deadline:
		await process_frame
	var demo := current_scene
	_check(demo != null and demo.scene_file_path == DIALOGUE, "Start returns to the normal dialogue route")
	if _failed:
		quit(1)
		return
	var sidebar: Control = demo.get_node("Sidebar")
	var timer: Timer = demo.get_node("ReadingTimer")
	var voice := demo.get_node("Voice") as AudioStreamPlayer
	var system := demo.get_node("SystemPanels")
	var audio_events: Array[String] = []
	demo.sound_requested.connect(func(kind: String) -> void: audio_events.append(kind))
	# Turn on wheel advancement so a wheel input also proves the modal consumes it.
	system.values.wheel_down_advance = true

	await _show_sidebar(sidebar)
	_click(AUTO)
	_click(REPLAY)
	_check(demo.reading_mode == "自动" and timer.time_left > 0.0 and voice.playing, "Auto and voice are active before opening")
	_click(SIDEBAR_FLOW)
	chart = demo.get_node_or_null(FLOW)
	_check(chart != null and chart.is_open() and not sidebar.visible, "Side menu opens the same chart")
	if chart == null:
		quit(1)
		return
	var start: int = demo.page_index
	var remaining := timer.time_left
	_check(timer.paused and voice.stream_paused and remaining > 0.0, "The chart pauses both reading and current voice")
	_click(Vector2(101, 60))
	_key(KEY_SPACE)
	_mouse(STAGE, MOUSE_BUTTON_WHEEL_DOWN, true)
	_check(demo.page_index == start, "Click, confirm and wheel input do not reach the dialogue")
	await _capture("from-dialogue")
	await create_timer(0.45).timeout
	_check(demo.page_index == start and is_equal_approx(timer.time_left, remaining), "Time is held while the chart is visible")
	_key(KEY_ESCAPE)
	_check(not chart.is_open() and sidebar.visible and not timer.paused and not voice.stream_paused, "Escape restores the original dialogue and voice")
	_check(demo.page_index == start and is_equal_approx(timer.time_left, remaining), "Escape keeps the current page and auto countdown")
	await create_timer(0.12).timeout
	_check(timer.time_left < remaining, "Auto countdown resumes from the preserved time")

	_click(AUTO)
	await _show_sidebar(sidebar)
	_click(FAST)
	_click(SIDEBAR_FLOW)
	start = demo.page_index
	remaining = timer.time_left
	_check(demo.reading_mode == "快进" and timer.paused and remaining > 0.0, "Fast reading enters the same pause")
	await create_timer(0.5).timeout
	_check(demo.page_index == start and is_equal_approx(timer.time_left, remaining), "Fast reading cannot skip ahead inside the chart")
	_mouse(STAGE, MOUSE_BUTTON_RIGHT, true)
	_mouse(STAGE, MOUSE_BUTTON_RIGHT, false)
	_check(not chart.is_open() and demo.page_index == start and not timer.paused, "Right click resumes fast mode at the same page")
	await create_timer(remaining + 0.08).timeout
	_check(demo.page_index != start, "Fast reading continues after leaving")
	_click(FAST)

	await _show_sidebar(sidebar)
	_click(SIDEBAR_FLOW)
	var return_point := _center(chart.find_child("ReturnButton", true, false))
	var before := audio_events.size()
	_move(return_point)
	_mouse(return_point, MOUSE_BUTTON_LEFT, true)
	_check(chart.is_open(), "Holding Return keeps the chart open")
	_check(audio_events.slice(before) == ["hover", "down"], "Return uses the same hover and press sounds as the dialogue")
	start = demo.page_index
	_mouse(return_point, MOUSE_BUTTON_LEFT, false)
	_check(not chart.is_open() and demo.page_index == start, "Return release closes without advancing text")
	_check(audio_events.slice(before) == ["hover", "down"], "Return release is silent")
	await create_timer(0.45).timeout

	system.values.ui_volume = 0.0
	await _show_sidebar(sidebar)
	_click(SIDEBAR_FLOW)
	before = audio_events.size()
	_click(return_point)
	_check(not chart.is_open(), "Muting sound does not disable Return")
	_check(audio_events.size() == before and not system.get_node("SystemHover").playing
		and not system.get_node("SystemDown").playing, "The chart follows the interface volume")
	if not _failed:
		print("PASS flowchart entry: title and sidebar, return button, Escape, right mouse, modal input, auto/fast pause and sound")
	quit(1 if _failed else 0)


func _show_sidebar(sidebar: Control) -> void:
	_move(Vector2(1268, SIDEBAR_FLOW.y))
	var rows: Control = sidebar.get_node("Rows")
	var deadline := Time.get_ticks_msec() + 900
	while rows.position.x != 0.0 and Time.get_ticks_msec() < deadline:
		await process_frame
	_check(rows.is_visible_in_tree() and rows.position.x == 0.0, "The dialogue sidebar finishes opening")


func _capture(screen: String) -> void:
	if not OS.get_cmdline_user_args().has("--capture-flow"):
		return
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var output := "res://test_evidence/flowchart-entry-r01"
	DirAccess.make_dir_recursive_absolute(output)
	_check(root.get_texture().get_image().save_png(output.path_join(screen + ".png")) == OK, "Capture " + screen)


func _center(control: Control) -> Vector2:
	if control == null:
		_check(false, "Input target is missing")
		return Vector2.ZERO
	return control.get_global_rect().get_center()


func _click(point: Vector2) -> void:
	_move(point)
	_mouse(point, MOUSE_BUTTON_LEFT, true)
	_mouse(point, MOUSE_BUTTON_LEFT, false)


func _move(point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = point
	event.global_position = point
	root.push_input(event, true)


func _mouse(point: Vector2, button: MouseButton, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = button
	event.pressed = pressed
	if pressed:
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if button == MOUSE_BUTTON_LEFT else 0
	root.push_input(event, true)


func _key(keycode: Key) -> void:
	var event := InputEventKey.new()
	event.keycode = keycode
	event.pressed = true
	root.push_input(event, true)


func _check(condition: bool, description: String) -> void:
	if not condition:
		_failed = true
		printerr("FAIL: " + description)

