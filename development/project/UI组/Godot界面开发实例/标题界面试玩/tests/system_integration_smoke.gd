extends SceneTree

const TrialStore = preload("res://system/trial_store.gd")
const TITLE := "res://title.tscn"
const DIALOGUE := "res://dialogue/dialogue.tscn"
const STAGE := Vector2(640, 468)

var _failed := false


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 960)
	if OS.get_cmdline_user_args().has("--capture-system"):
		root.set_flag(Window.FLAG_NO_FOCUS, true)
	var args := OS.get_cmdline_user_args()
	var preview := TrialStore.preview_page()
	if not preview.is_empty():
		await _test_preview(preview)
	elif Array(args).any(func(arg: String) -> bool: return arg.begins_with("--system-test-id=")):
		if args.has("--system-store-only"):
			_test_store()
		else:
			await _test_live()
	else:
		_check(false, "An isolated --system-test-id is required for persistent storage tests")
	await create_timer(0.45).timeout
	if not _failed:
		print("PASS system integration: ", "persistent settings and slots" if preview.is_empty() else "isolated " + preview + " preview")
	quit(1 if _failed else 0)


func _test_store() -> void:
	var written := TrialStore.new()
	_check(written._directory.begins_with(TrialStore.DATA_DIR + "-tests/"), "Test data is isolated")
	if _failed:
		return
	var image := Image.create(640, 480, false, Image.FORMAT_RGB8)
	image.fill(Color.MIDNIGHT_BLUE)
	var page := {"speaker": "测试", "lines": ["第一句", "第二句"]}
	var record := TrialStore.create_record(0, page, [0], [0], image)
	for index in [0, 5, 6, 119]:
		record.page = index
		_check(written.save_slot(index, record) == OK, "Slot %d writes to disk" % (index + 1))
	record.page = 2
	_check(written.save_quick_slot(record) == OK, "Quick slot is independently written")
	record.page = 1
	_check(written.save_slot(0, record) == OK, "Explicit overwrite replaces the saved slot")
	_check(written.save_settings({"text_size": 32, "master_volume": 0.7}) == OK, "Settings write")
	_check(written.save_settings({"text_size": 24, "master_volume": 0.8}) == OK, "Settings overwrite")

	var fresh := TrialStore.new()
	var slots := fresh.slots()
	_check(slots.size() == 120 and slots[0].texture.get_size() == Vector2(640, 480), "Slot previews round-trip along with metadata")
	_check(int(fresh.slot(0).page) == 1 and int(fresh.slot(5).page) == 5 and int(fresh.slot(119).page) == 119, "Slot 1, 6 and 120 use distinct records")
	_check(int(fresh.quick_slot().page) == 2, "Quick save survives separate store instances")
	_check(int(fresh.settings().text_size) == 24 and is_equal_approx(fresh.settings().master_volume, 0.8), "Last settings survive reload")


func _test_live() -> void:
	change_scene_to_file(TITLE)
	await scene_changed
	var title := current_scene
	var controller: Control = title.get_node("SystemPanels")
	_click(title.get_node("Menu/Button2").get_global_rect().get_center())
	var storage: Control = controller.get_node_or_null("Storage")
	_check(storage != null and storage.visible, "Continue opens the storage UI")
	if storage == null:
		return
	_check(storage.get_node("Submit").disabled, "An empty load selection cannot be submitted")
	_click_control(storage, "Submit")
	_check(storage.visible, "Clicking a disabled page operation does not dismiss it")
	_escape()
	_check(not storage.visible and title.get_node("Menu").visible, "Escape returns to the title")
	_click(title.get_node("Menu/Button5").get_global_rect().get_center())
	var settings: Control = controller.get_node_or_null("Settings")
	_check(settings != null and settings.visible, "Title settings opens the settings UI")
	if settings == null:
		return
	_escape()

	_click(title.get_node("Menu/Button1").get_global_rect().get_center())
	await scene_changed
	var demo := current_scene
	controller = demo.get_node("SystemPanels")
	_check(demo.page_index == 0, "Start opens the first preview page")
	await _click_sidebar(410.0)
	storage = controller.get_node_or_null("Storage")
	_check(storage != null and storage.visible, "Dialogue sidebar opens Save")
	if storage == null:
		return
	_click_control(storage, "IndexPaper/Slot4")
	var feedback: Array[String] = []
	controller.feedback_played.connect(func(kind: String) -> void: feedback.append(kind))
	_click_control(storage, "Submit")
	_check(feedback == ["hover", "down"], "System submit plays hover and down, with no release sample")
	_check(not storage.visible and demo.page_index == 0, "Save success closes the overlay at the same page")
	_click(STAGE)
	await _click_sidebar(550.0)
	await _click_sidebar(410.0)
	_click_control(storage, "IndexPaper/Slot4")
	_click_control(storage, "Submit")
	_check(storage.get_node("Overwrite").visible, "A populated save slot requires confirmation")
	_escape()
	_check(storage.visible and not storage.get_node("Overwrite").visible, "Escape cancels the confirmation")
	_check(int(controller.store.slot(3).page) == 0, "Cancel leaves the prior save intact")
	_click_control(storage, "Submit")
	_click_control(storage, "Overwrite/Prompt/Replace")
	_check(not storage.visible and int(controller.store.slot(3).page) == 1, "Explicit overwrite writes the current dialogue")
	_click(STAGE)
	await _click_sidebar(480.0)
	_check(storage.visible and demo.page_index == 2, "Dialogue sidebar opens Load")
	_click_control(storage, "Submit")
	_check(not storage.visible and demo.page_index == 1, "Load restores the saved page")
	_click(STAGE)
	await _click_sidebar(620.0)
	_check(demo.page_index == 1, "Quick load restores the independent quick slot")

	await _click_sidebar(246.0)
	settings = controller.get_node_or_null("Settings")
	_check(settings != null and settings.visible, "Dialogue sidebar opens Settings")
	if settings == null:
		return
	var old_page: int = demo.page_index
	_click(STAGE)
	_check(demo.page_index == old_page, "The active Settings screen blocks dialogue advancement")
	_click_control(settings, "Nav1")
	var text_slider := settings.find_child("text_size", true, false).get_node("Slider") as HSlider
	text_slider.value = 32
	_click_control(settings, "Nav0")
	var brightness := settings.find_child("brightness", true, false).get_node("Slider") as HSlider
	brightness.value = 0.8
	_click_control(settings, "Nav4")
	_click_control(settings.find_child("wheel_down_advance", true, false), "Toggle")
	_escape()
	_check(not settings.visible and demo.page_index == old_page, "Settings returns to the original page")
	_check(demo.get_node("Line1").get_theme_font_size("font_size") == 32, "Text size updates dialogue")
	_check(is_equal_approx(demo.get_node("Background").modulate.r, 0.8), "Brightness updates background")
	_wheel_down(STAGE)
	_check(demo.page_index != old_page, "Configured wheel input advances the scene")

	_escape()
	await scene_changed
	title = current_scene
	_click(title.get_node("Menu/Button2").get_global_rect().get_center())
	_click_control(title.get_node("SystemPanels/Storage"), "Submit")
	await scene_changed
	_check(current_scene.page_index == 1, "Title Continue loads a real save across transition")
	_check(current_scene.get_node("Line1").get_theme_font_size("font_size") == 32, "Settings persist across scenes")


func _test_preview(preview: String) -> void:
	change_scene_to_file(DIALOGUE)
	await scene_changed
	await process_frame
	var demo := current_scene
	var controller: Control = demo.get_node("SystemPanels")
	var desired := "Storage" if preview in ["save", "load"] else "Settings"
	var deadline := Time.get_ticks_msec() + 2000
	while not controller.is_open() and Time.get_ticks_msec() < deadline:
		await process_frame
	var panel: Control = controller.get_node_or_null(desired)
	_check(panel != null and panel.visible, "Standalone system preview opens the requested panel")
	var seed: Array = controller.store.slots()
	_check(controller.store._temporary and seed[0].title.begins_with("示例"), "Preview retains its own example saves")
	_check(seed[0].texture != null and seed[1].texture != null and
		seed[0].texture.get_image().get_data() != seed[1].texture.get_image().get_data(), "Preview records use distinct actual background thumbnails")
	if panel != null and OS.get_cmdline_user_args().has("--capture-system"):
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
		var out := "res://test_evidence/system-ui-play-r01"
		DirAccess.make_dir_recursive_absolute(out)
		_check(root.get_texture().get_image().save_png(out.path_join("preview-%s.png" % preview)) == OK, "Preview screenshot")
	_escape()
	_check(not controller.is_open() and demo.page_index == 0, "Leaving direct preview returns to dialogue")


func _click_sidebar(y: float) -> void:
	_move(Vector2(1268, y))
	var rows: Control = current_scene.get_node("Sidebar/Rows")
	var deadline := Time.get_ticks_msec() + 900
	while rows.position.x != 0.0 and Time.get_ticks_msec() < deadline:
		await process_frame
	_check(rows.is_visible_in_tree() and rows.position.x == 0.0, "The sidebar reaches its interactable position")
	_click(Vector2(1164, y))


func _click_control(parent: Node, relative_path: String) -> void:
	var target := parent.get_node(relative_path) as Control
	_click(target.get_global_rect().get_center())


func _click(point: Vector2) -> void:
	_move(point)
	_button(point, MOUSE_BUTTON_LEFT, true)
	_button(point, MOUSE_BUTTON_LEFT, false)


func _move(point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = point
	event.global_position = point
	root.push_input(event, true)


func _button(point: Vector2, index: MouseButton, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = index
	event.pressed = pressed
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed and index == MOUSE_BUTTON_LEFT else 0
	root.push_input(event, true)


func _wheel_down(point: Vector2) -> void:
	_button(point, MOUSE_BUTTON_WHEEL_DOWN, true)
	_button(point, MOUSE_BUTTON_WHEEL_DOWN, false)


func _escape() -> void:
	var event := InputEventKey.new()
	event.keycode = KEY_ESCAPE
	event.pressed = true
	root.push_input(event, true)


func _check(condition: bool, message: String) -> void:
	if not condition:
		_failed = true
		printerr("FAIL: " + message)

