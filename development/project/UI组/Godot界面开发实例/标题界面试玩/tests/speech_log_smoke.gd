extends SceneTree

const DIALOGUE = preload("res://dialogue/dialogue.tscn")
const OUT := "res://test_evidence/dialogue-log-scroll-06"
const REPLAY_ATLAS := "res://dialogue/assets/dialogue_icons_r02.png"
const LOG_ROW := Vector2(1164, 106)
const AUTO := Vector2(1094, 870)
const REPLAY := Vector2(1094, 762)
const STAGE := Vector2(640, 468)

class WheelProbe extends Node:
	var count := 0

	func _unhandled_input(event: InputEvent) -> void:
		if event is InputEventMouseButton and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			count += 1

var _failed := false
var _sounds: Array[String] = []
var _demo: Node
var _wheel_probe: WheelProbe


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 960)
	if OS.get_cmdline_user_args().has("--capture"):
		root.set_flag(Window.FLAG_NO_FOCUS, true)
	change_scene_to_packed(DIALOGUE)
	await scene_changed
	await process_frame
	_demo = current_scene
	_wheel_probe = WheelProbe.new()
	root.add_child(_wheel_probe)
	_demo.sound_requested.connect(func(kind: String) -> void: _sounds.append(kind))
	if OS.get_cmdline_user_args().has("--preview-log"):
		await _preview()
	else:
		await _test_history()

	await create_timer(0.45).timeout
	if not _failed:
		print("PASS speech log: six complete recent records, 25/27px typesetting, continuous wheel scrolling, bounds, pause and return")
	quit(1 if _failed else 0)


func _test_history() -> void:
	var log: Control = _demo.get_node("SpeechLog")
	var rows: Control = log.get_node("Scroll/Rows")
	var view: Control = log.get_node("Scroll")
	_click(AUTO)
	_check(_demo.reading_mode == "自动", "Auto is on before opening the log")
	_click(REPLAY)
	_check(_demo.get_node("Voice").playing, "A real voice is playing before opening the log")
	await _open_from_sidebar()
	_check(log.visible and rows.get_child_count() == 1, "Normal log only shows one visited page")
	_check(log._entries[0].speaker == "鹰志" and not log.has_node("Preview"), "Normal history keeps only the visited text and no preview label")
	var reading := _demo.get_node("ReadingTimer") as Timer
	var time_left := reading.time_left
	_check(reading.paused and time_left > 0.0 and _demo.get_node("Voice").stream_paused, "Reading and voice pause in the log")
	_check(not _demo.get_node("Line1").visible and not _demo.get_node("Sidebar").visible, "The log takes over the reading canvas")
	_click(STAGE)
	_check(_demo.page_index == 0, "A click inside the log cannot advance the dialogue")
	_wheel(STAGE, MOUSE_BUTTON_WHEEL_UP)
	_check(rows.position.y == 0.0 and _wheel_probe.count == 0, "A single row is not moved, and its wheel event is captured")

	var close_button: Control = log.get_node("Close")
	var close_point := close_button.get_global_rect().get_center()
	_move(close_point)
	_button(close_point, true)
	_move(STAGE, MOUSE_BUTTON_MASK_LEFT)
	_button(STAGE, false)
	_check(log.visible, "Dragging out cancels close")
	_check(is_equal_approx(reading.time_left, time_left), "Paused reading keeps its remaining time")
	_click(close_point)
	_check(not log.visible and _demo.page_index == 0, "The close X returns to the same dialogue page")
	_check(_demo.get_node("Line1").visible and not reading.paused and not _demo.get_node("Voice").stream_paused, "Closing restores reading and resumes auto")
	_check(is_equal_approx(reading.time_left, time_left), "Returning resumes the original remaining time")
	_click(AUTO)
	for index in 9:
		_click(STAGE)
	await _open_from_sidebar()
	_check(log.visible and rows.get_child_count() == 10, "All ten visited records are in one list")
	var recent := _complete_rows(view, rows)
	_check(recent.size() == 6 and recent[0].name == "Entry4" and recent[-1].name == "Entry9", "Opening shows exactly six recent complete live records")
	await _check_scroll(log, view, rows)
	await _check_jump(_complete_rows(view, rows)[0])
	_escape()
	_check(not log.visible and _demo.get_node("Sidebar").visible, "Escape restores the sidebar")


func _preview() -> void:
	var log: Control = _demo.get_node("SpeechLog")
	var rows: Control = log.get_node("Scroll/Rows")
	var view: Control = log.get_node("Scroll")
	_check(log.visible and not log.has_node("Preview"), "Command line opens preview without a badge")
	var visible_rows := _complete_rows(view, rows)
	_check(rows.get_child_count() == 10 and visible_rows.size() == 6, "Ten preview records exist and six complete rows open")
	_check(visible_rows[0].name == "Entry4" and visible_rows[-1].name == "Entry9", "Preview opens on the most recent example records")
	_check(_overlap_count(view, rows) == 6, "An extra partial row is not visible on opening")
	var heading: Label = log.get_node("Title")
	_check(heading.text == "Log" and heading.get_theme_font_size("font_size") == 68, "Log uses the selected title and 68 px")
	var heading_font := heading.get_theme_font("font")
	_check(heading_font.resource_path == "res://dialogue/assets/OleoScript-Bold.ttf"
		and heading_font.get_font_name() == "Oleo Script", "Log uses the shipped Oleo Script Bold")
	_check(heading.get_global_rect().end.y <= view.get_global_rect().position.y, "The heading leaves a gap above the list")
	for row in visible_rows:
		var quote: Label = row.get_node("Line")
		_check(row.get_node("Speaker").get_theme_font_size("font_size") == 25 and quote.get_theme_font_size("font_size") == 27, "Names and quotes use 25/27px")
		_check(not quote.text.is_empty() and quote.get_minimum_size().y <= quote.size.y, "A complete wrapped quote fits its row")
		_check(row.get_global_rect().end.y <= view.get_global_rect().end.y, "The whole row stays inside the viewport")
		_check(row.get_child_count() == 3 and row.has_node("Jump"), "Each row has names, text and one jump icon")
	_check(rows.get_node("Entry8/Line").get_line_count() >= 2, "The visible long quote wraps")
	await _capture("normal")
	await _check_jump(visible_rows[0])
	await _check_scroll(log, view, rows)
	await _check_oversized_quote(log, view, rows)
	_escape()
	_check(not log.visible and _demo.page_index == 0, "Closing the preview returns to the first dialogue page")
	await _open_from_sidebar()
	_check(rows.get_child_count() == 1 and log._entries[0].speaker == "鹰志", "Normal history is isolated from preview state")
	_escape()


func _check_jump(row: Control) -> void:
	var jump: Control = row.get_node("Jump")
	var icon: TextureRect = jump.get_node("Icon")
	var center := jump.get_global_rect().get_center()
	var initial_count := _sounds.size()
	var read_page: int = _demo.page_index
	_check_atlas(icon, 0)
	_move(center)
	_move(center + Vector2(2, 0))
	_check_atlas(icon, 384)
	_check(_sounds.slice(initial_count) == ["hover"], "Row movement plays only one hover sound")
	await _capture("hover")
	_button(center, true)
	_check_atlas(icon, 768)
	_check(_sounds.slice(initial_count) == ["hover", "down"], "Holding plays down once")
	await _capture("pressed")
	_button(center, false)
	_check(_sounds.slice(initial_count) == ["hover", "down"], "Valid release adds no UI sound")
	_check_atlas(icon, 384)
	_check(_demo.page_index == read_page and not _demo.get_node("Voice").playing, "Jump feedback does not change the dialogue or start voice")
	_button(center, true)
	_move(STAGE, MOUSE_BUTTON_MASK_LEFT)
	_button(STAGE, false)
	_check_atlas(icon, 0)


func _check_scroll(log: Control, view: Control, rows: Control) -> void:
	var last_offset := -rows.position.y
	var original_read_page: int = _demo.page_index
	var gap := Vector2(194, 207)
	var text := Vector2(270, 207)
	var icon := Vector2(151, 214)
	_wheel(gap, MOUSE_BUTTON_WHEEL_UP)
	_check(is_equal_approx(-rows.position.y, last_offset) and is_equal_approx(log._target_offset, last_offset - 74.0), "A wheel tick starts a pixel tween rather than jumping")
	var up_samples := await _motion_samples(rows, last_offset, last_offset - 74.0)
	_check(up_samples.size() == 2, "Upward scrolling produced two distinct intermediate frame offsets")
	var reverse_start := -rows.position.y
	var reverse_distance := (last_offset - reverse_start) * 0.5
	var reverse_end := reverse_start + reverse_distance
	_wheel(text, MOUSE_BUTTON_WHEEL_DOWN, reverse_distance / 74.0)
	_check(is_equal_approx(-rows.position.y, reverse_start) and is_equal_approx(log._target_offset, reverse_end), "Reversal starts from the displayed offset and stops away from either boundary")
	var down_samples := await _motion_samples(rows, reverse_start, reverse_end)
	_check(down_samples.size() == 2, "Reversing produced two intermediate frame offsets")
	await _settle(log)
	_wheel(gap, MOUSE_BUTTON_WHEEL_DOWN, 50.0)
	await _settle(log)
	_wheel(text, MOUSE_BUTTON_WHEEL_UP)
	_wheel(icon, MOUSE_BUTTON_WHEEL_UP, 0.5)
	await _settle(log)
	_check(is_equal_approx(-rows.position.y, last_offset - 111.0), "Same-direction wheel input accumulates over text and icon")
	_check(_overlap_count(view, rows) > _complete_rows(view, rows).size(), "Continuous scrolling can stop part-way through a row")
	await _capture("between-records")
	_wheel(gap, MOUSE_BUTTON_WHEEL_UP, 50.0)
	await _settle(log)
	_check(is_zero_approx(rows.position.y) and _complete_rows(view, rows)[0].name == "Entry0", "Upper boundary reaches the first record")
	_wheel(gap, MOUSE_BUTTON_WHEEL_UP)
	_check(is_zero_approx(rows.position.y) and is_zero_approx(log._target_offset), "Further upward input clamps")
	await _capture("oldest")
	_wheel(gap, MOUSE_BUTTON_WHEEL_DOWN, 50.0)
	await _settle(log)
	_wheel(gap, MOUSE_BUTTON_WHEEL_DOWN)
	_check(is_equal_approx(-rows.position.y, last_offset) and is_equal_approx(log._target_offset, last_offset), "Lower boundary clamps to newest records")
	_wheel(gap, MOUSE_BUTTON_WHEEL_UP, 1.0, false)
	_wheel(Vector2(310, 124), MOUSE_BUTTON_WHEEL_UP)
	_check(log._target_offset == last_offset, "Wheel release and wheel on the title do not move the list")
	_check(_wheel_probe.count == 0 and _demo.page_index == original_read_page, "Wheel events inside the log do not reach underlying input")
	print("Scrolling offsets: end=", last_offset, " up=", up_samples, " reverse_from=", reverse_start, " down=", down_samples, " reverse_to=", reverse_end, " accumulated=", last_offset - 111.0)


func _check_oversized_quote(log: Control, view: Control, rows: Control) -> void:
	var long_text := "等湖上的钟声响完，我们再顺着城墙外的路往回走。".repeat(60)
	var entries: Array[Dictionary] = [{"speaker": "示例", "text": long_text + "最后一句。"}]
	log.present(entries)
	var quote: Label = rows.get_node("Entry0/Line")
	await process_frame
	_check(quote.get_line_count() > 20 and quote.get_visible_line_count() == quote.get_line_count(), "A very long quote lays out every line")
	_check(-rows.position.y > 0.0 and is_equal_approx(-rows.position.y + view.size.y, rows.size.y), "The tail of an oversized quote is reachable")
	_wheel(Vector2(255, 275), MOUSE_BUTTON_WHEEL_UP, 100.0)
	await _settle(log)
	_check(is_zero_approx(rows.position.y), "A very long quote scrolls back to its beginning")


func _complete_rows(view: Control, rows: Control) -> Array[Control]:
	var found: Array[Control] = []
	var bounds := view.get_global_rect()
	for row: Control in rows.get_children():
		var box := row.get_global_rect()
		if box.position.y >= bounds.position.y and box.end.y <= bounds.end.y:
			found.append(row)
	return found


func _overlap_count(view: Control, rows: Control) -> int:
	var count := 0
	for row: Control in rows.get_children():
		if view.get_global_rect().intersects(row.get_global_rect()):
			count += 1
	return count


func _motion_samples(rows: Control, start: float, destination: float) -> Array[float]:
	var positions: Array[float] = []
	var deadline := Time.get_ticks_msec() + 500
	while positions.size() < 2 and Time.get_ticks_msec() < deadline:
		await process_frame
		var offset := -rows.position.y
		if offset <= minf(start, destination) or offset >= maxf(start, destination):
			continue
		if positions.is_empty() or not is_equal_approx(positions[-1], offset):
			positions.append(offset)
	return positions


func _settle(log: Control) -> void:
	var tween: Tween = log._scroll_tween
	if tween and tween.is_running():
		await tween.finished


func _check_atlas(icon: TextureRect, x: int) -> void:
	var tile := icon.texture as AtlasTexture
	_check(tile.atlas.resource_path == REPLAY_ATLAS and tile.region == Rect2(x, 0, 192, 192), "Log jump uses approved atlas tile %d" % x)


func _open_from_sidebar() -> void:
	_move(Vector2(1268, LOG_ROW.y))
	var rows: Control = _demo.get_node("Sidebar/Rows")
	var deadline := Time.get_ticks_msec() + 900
	while rows.position.x != 0.0 and Time.get_ticks_msec() < deadline:
		await process_frame
	_check(rows.is_visible_in_tree() and rows.position.x == 0.0, "Sidebar is reachable")
	_click(LOG_ROW)


func _escape() -> void:
	var event := InputEventKey.new()
	event.keycode = KEY_ESCAPE
	event.pressed = true
	root.push_input(event, true)


func _click(point: Vector2) -> void:
	_move(point)
	_button(point, true)
	_button(point, false)


func _move(point: Vector2, mask := 0) -> void:
	var event := InputEventMouseMotion.new()
	event.position = point
	event.global_position = point
	event.button_mask = mask
	root.push_input(event, true)


func _button(point: Vector2, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = pressed
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
	root.push_input(event, true)


func _wheel(point: Vector2, button: MouseButton, factor := 1.0, pressed := true) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = button
	event.pressed = pressed
	event.factor = factor
	root.push_input(event, true)


func _capture(state: String) -> void:
	if not OS.get_cmdline_user_args().has("--capture"):
		return
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	DirAccess.make_dir_recursive_absolute(OUT)
	var result := root.get_texture().get_image().save_png(OUT.path_join("log-%s.png" % state))
	_check(result == OK, "Capture %s" % state)


func _check(condition: bool, term: String) -> void:
	if not condition:
		_failed = true
		printerr("FAIL: " + term)
