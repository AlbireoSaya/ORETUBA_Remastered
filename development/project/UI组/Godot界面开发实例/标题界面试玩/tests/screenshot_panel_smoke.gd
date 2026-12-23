extends SceneTree

const DIALOGUE := "res://dialogue/dialogue.tscn"
const CHECK_RIGHT := Rect2i(1072, 77, 202, 571)

var _output := ""
var _pictures := ""
var _demo: Control
var _sidebar: Control
var _panel: Control
var _saved: Array[String] = []
var _sounds: Array[String] = []
var _failed := false


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--capture-test-dir="):
			_output = arg.trim_prefix("--capture-test-dir=")
	if not _output.is_absolute_path() or DisplayServer.get_name() == "headless":
		printerr("FAIL screenshot test requires a fresh absolute output directory and rendered viewport")
		quit(1)
		return
	if DirAccess.dir_exists_absolute(_output) or DirAccess.make_dir_recursive_absolute(_output) != OK:
		printerr("FAIL screenshot test requires its own new directory")
		quit(1)
		return
	_pictures = _output.path_join("Pictures")
	root.size = Vector2i(1280, 960)
	change_scene_to_file(DIALOGUE)
	await scene_changed
	_demo = current_scene
	_sidebar = _demo.get_node("Sidebar")
	_panel = _demo.get_node("ScreenshotPanel")
	var expected_folder := OS.get_system_dir(OS.SYSTEM_DIR_PICTURES)
	_check(expected_folder.is_absolute_path() and _panel._pictures_directory.call() == expected_folder,
		"Default resolver uses the actual Windows Pictures Known Folder")
	_panel._pictures_directory = func() -> String: return _pictures
	_demo.screenshot_saved.connect(func(path: String) -> void: _saved.append(path))
	_demo.sound_requested.connect(func(kind: String) -> void: _sounds.append(kind))

	await _draw()
	var before_menu := root.get_texture().get_image().get_region(CHECK_RIGHT).get_data()
	await _show_sidebar()
	await _draw()
	_check(before_menu != root.get_texture().get_image().get_region(CHECK_RIGHT).get_data(),
		"Rendered sidebar is present before capture")

	_click(Vector2(1190, 870))
	var timer := _demo.get_node("ReadingTimer") as Timer
	_check(_demo.reading_mode == "快进" and not timer.paused and not timer.is_stopped(), "Fast reading is running")
	_click(_point(_sidebar.get_node("Rows/Row3")))
	await _draw()
	_check(_panel.visible and not _sidebar.visible and timer.paused and _demo.page_index == 0,
		"The normal sidebar entry hides itself and pauses fast reading before the modal opens")
	_check(_saved.is_empty() and not DirAccess.dir_exists_absolute(_pictures), "Opening the panel creates no image file")
	if not _panel.visible or _panel._frame == null:
		quit(1)
		return
	_check(before_menu == _panel._frame.get_region(CHECK_RIGHT).get_data(), "Original frame contains no sidebar pixels")
	var original := _panel._frame.duplicate() as Image
	original.convert(Image.FORMAT_RGB8)
	var sample := _panel.get_node("Sheet/Sample") as TextureRect
	_check(original.get_size() == Vector2i(1280, 960) and sample.texture.get_size() == Vector2(1280, 960)
		and sample.size == Vector2(576, 432), "Preview scales the real full-size frame only at display time")
	await _evidence("01-collapsed")
	_click(Vector2(660, 750))
	_key(KEY_ENTER)
	await create_timer(0.52).timeout
	_check(timer.paused and _demo.page_index == 0, "Panel blocks manual advancement and freezes the running timer")

	var style := _panel.get_node("Sheet/Style") as Button
	var styles := _panel.get_node("Styles") as Control
	var export := _panel.get_node("Sheet/Export") as Button
	var before_click := _sounds.size()
	_click(_point(style))
	_check(styles.visible and style.text == "选择截图风格", "Style button opens the attached options with its fixed label")
	_check(_sounds.slice(before_click) == ["hover", "down"], "Panel buttons reuse hover and press feedback with no release cue")
	_check(styles.get_node("Options/Meme").disabled, "Undecided meme effect is disabled")
	_move(Vector2(289, 475))
	await _evidence("02-expanded")
	_click(_point(styles.get_node("Options/Meme")))
	_check(styles.visible and sample.texture != null, "Disabled effect leaves the unfiltered frame and the menu in place")
	_click(_point(export))
	_check(not styles.visible and _saved.is_empty(), "Clicking outside the options closes only that layer")
	_click(_point(style))
	_click(_point(styles.get_node("Options/NoEffect")))
	_check(not styles.visible and style.text == "选择截图风格" and _panel.visible, "Selecting no effect changes no capture")
	_click(_point(style))
	_click(Vector2(610, 600), MOUSE_BUTTON_RIGHT)
	_check(not styles.visible and _panel.visible, "Right click closes only the style layer")

	var preview := _panel.get_node("Sheet/Preview") as Button
	var enlarged := _panel.get_node("Enlarged") as Control
	var large_sample := enlarged.get_node("Image") as TextureRect
	_click(_point(preview))
	_check(enlarged.visible and not _panel.get_node("Sheet").visible and large_sample.texture == sample.texture,
		"Enlarged preview uses the same capture and hides the editor")
	_move(Vector2(130, 926))
	await _evidence("03-enlarged")
	_key(KEY_ESCAPE)
	_check(not enlarged.visible and _panel.visible and _panel.get_node("Sheet").visible, "Escape goes back one level from enlarged preview")
	_click(_point(preview))
	_click(_point(enlarged.get_node("Back")))
	_check(not enlarged.visible and _panel.visible, "The preview Back button returns to the editor")
	_check(not DirAccess.dir_exists_absolute(_pictures), "Style changes and preview still produced no image files")

	_click(_point(export))
	_click(_point(export))
	var actual_files := DirAccess.get_files_at(_pictures)
	_check(_saved.size() == 2 and _saved[0] != _saved[1] and actual_files.size() == 2,
		"Two explicit exports create distinct PNGs in the private Pictures directory")
	for path in _saved:
		var png := Image.load_from_file(path)
		if png != null:
			png.convert(Image.FORMAT_RGB8)
		_check(path.get_base_dir() == _pictures and png != null and png.get_size() == original.get_size()
			and png.get_data() == original.get_data(), "Exported PNG equals the original undisplayed frame")
	var status := _panel.get_node("Sheet/Status") as Label
	_check(status.text.begins_with("已保存"), "Successful PNG export has visible feedback")
	var blocked := _output.path_join("not-a-directory")
	var marker := FileAccess.open(blocked, FileAccess.WRITE)
	marker.store_string("blocked")
	marker.close()
	_panel._pictures_directory = func() -> String: return blocked
	_click(_point(export))
	_check(status.text.begins_with("截图保存失败") and _saved.size() == 2
		and FileAccess.get_file_as_string(blocked) == "blocked", "An unwritable destination reports failure and preserves existing data")
	_click(_point(_panel.get_node("Sheet/Close")))
	_check(not _panel.visible and _sidebar.visible and not timer.paused and _demo.page_index == 0
		and sample.texture == null, "Close restores reading and releases the captured frame without advancing")
	var deadline := Time.get_ticks_msec() + 1500
	while _demo.page_index == 0 and Time.get_ticks_msec() < deadline:
		await process_frame
	_check(_demo.page_index == 1, "The suspended fast timer resumes after closing")
	_click(Vector2(1190, 870))
	_click(Vector2(1094, 870))

	root.size = Vector2i(960, 720)
	await _draw()
	await _show_sidebar()
	_click(_point(_sidebar.get_node("Rows/Row3")))
	_key(KEY_ESCAPE)
	await _draw()
	_check(not _panel.visible and _sidebar.visible, "Esc cancels pending frame capture without a late modal")
	await _show_sidebar()
	_click(_point(_sidebar.get_node("Rows/Row3")))
	await _draw()
	_check(_panel.visible and _panel._frame != null and _panel._frame.get_size() == root.get_texture().get_image().get_size()
		and root.size == Vector2i(960, 720), "Scaled-window entry uses the real viewport capture dimensions")
	_check(_demo.reading_mode == "自动" and timer.paused, "The same modal freezes automatic reading")
	_panel._pictures_directory = func() -> String: return _pictures
	await _evidence("04-scaled-window")
	_click(_point(export))
	if _saved.size() == 3:
		var scaled_png := Image.load_from_file(_saved[-1])
		_check(scaled_png != null and scaled_png.get_size() == Vector2i(960, 720), "Scaled-window PNG keeps its original pixel dimensions")
	else:
		_check(false, "Scaled-window export produces its own PNG")
	var page_before: int = _demo.page_index
	_click(Vector2(613, 600), MOUSE_BUTTON_RIGHT)
	_check(not _panel.visible and _demo.page_index == page_before and not timer.paused,
		"Right click leaves the scaled modal and restores automatic reading on the current line")
	await create_timer(0.45).timeout
	if not _failed:
		print("PASS screenshot panel: rendered frame, layers, pause, isolation, PNG, save errors and resized entry")
	quit(1 if _failed else 0)


func _show_sidebar() -> void:
	_move(_sidebar.get_global_transform_with_canvas() * Vector2(_sidebar.size.x - 12, 316))
	var rows := _sidebar.get_node("Rows") as Control
	var deadline := Time.get_ticks_msec() + 900
	while rows.position.x != 0.0 and Time.get_ticks_msec() < deadline:
		await process_frame
	_check(rows.is_visible_in_tree() and rows.position.x == 0.0, "Sidebar settles at its ordinary mouse entry")


func _draw() -> void:
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	await process_frame


func _evidence(name: String) -> void:
	await _draw()
	var image := root.get_texture().get_image()
	_check(image.save_png(_output.path_join(name + ".png")) == OK, "Rendered evidence " + name)


func _point(control: Control) -> Vector2:
	return control.get_global_transform_with_canvas() * (control.size * 0.5)


func _move(point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = point
	event.global_position = point
	root.push_input(event, true)


func _click(point: Vector2, button_index := MOUSE_BUTTON_LEFT) -> void:
	_move(point)
	for pressed in [true, false]:
		var event := InputEventMouseButton.new()
		event.position = point
		event.global_position = point
		event.button_index = button_index
		event.pressed = pressed
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed and button_index == MOUSE_BUTTON_LEFT else 0
		root.push_input(event, true)


func _key(code: Key) -> void:
	for pressed in [true, false]:
		var event := InputEventKey.new()
		event.keycode = code
		event.physical_keycode = code
		event.pressed = pressed
		root.push_input(event, true)


func _check(condition: bool, message: String) -> void:
	if condition:
		print("PASS ", message)
	else:
		_failed = true
		printerr("FAIL ", message)
