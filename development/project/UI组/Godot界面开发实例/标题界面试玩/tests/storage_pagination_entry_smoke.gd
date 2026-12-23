extends SceneTree

const TrialStore = preload("res://system/trial_store.gd")
const TITLE := "res://title.tscn"
const DIALOGUE := "res://dialogue/dialogue.tscn"
const STAGE := Vector2(640, 468)
const PATH := "SystemPanels/Storage"
const TEST_IDS: Array[int] = [0, 5, 6, 119]

var _failed := false
var _demo: Node


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 960)
	if OS.get_cmdline_user_args().has("--capture-storage"):
		root.set_flag(Window.FLAG_NO_FOCUS, true)
	var store := TrialStore.new()
	_check(store._directory.begins_with(TrialStore.DATA_DIR + "-tests/"), "Test uses an isolated user-data directory")
	if _failed:
		quit(1)
		return

	if OS.get_cmdline_user_args().has("--verify-storage-restart"):
		await _verify_restart(store)
	else:
		await _test_entries(store)
		if not _failed:
			_test_dense_cache()

	await create_timer(0.45).timeout
	if not _failed:
		print("PASS paginated storage: 120 slots, persisted slot and quick readback, actual title and sidebar, cache, first-visit guard")
	quit(1 if _failed else 0)


func _test_entries(store: RefCounted) -> void:
	_check(not FileAccess.file_exists(store._directory.path_join("slot-1.json")), "Use a fresh isolated directory for the legacy fixture")
	if _failed:
		return
	var legacy_path: String = _create_legacy_slot(store._directory)
	var original := FileAccess.get_file_as_string(legacy_path)
	_check(store.slot(0).page == 2 and store.slot_preview(0).get_size() == Vector2(384, 288), "A one-line v1 save with a 384px preview still reads")
	change_scene_to_file(TITLE)
	await scene_changed
	var title := current_scene
	var panel := title.get_node("SystemPanels")
	_click_on(title, "Menu/Button2")
	var page: Control = title.get_node_or_null(PATH)
	_check(page != null and page.visible and page.selected_slot() == 0, "Title Continue opens selected legacy save")
	if _failed:
		return
	_click_on(page, "ModeSwitch")
	_check(page.get_node("Submit").disabled and page.selected_slot() == 0, "Title can view Save but cannot overwrite progress")
	_click_on(page, "ModeSwitch")
	await _test_first_visit(title, panel, page)
	if _failed:
		return
	_click_on(page, "Submit")
	await scene_changed
	_demo = current_scene
	_check(_demo.scene_file_path == DIALOGUE and _demo.page_index == 2, "Title restores the legacy save")

	page = await _open_from_sidebar(410.0)
	_click_on(page, "Submit")
	_check(page.get_node("Overwrite").visible, "Save asks before replacing slot 1")
	_escape()
	_check(page.visible and not page.get_node("Overwrite").visible and FileAccess.get_file_as_string(legacy_path) == original, "Cancel preserves exact old save bytes")
	_click_on(page, "Submit")
	_click_on(page, "Overwrite/Prompt/Replace")
	_check(not page.visible and store.slot(0).page == 2 and FileAccess.get_file_as_string(legacy_path) != original, "Confirmed replacement writes the first slot")
	page = await _open_from_sidebar(410.0)
	_click_on(page, "IndexPaper/Slot6")
	_click_on(page, "Submit")
	_check(not page.visible and store.slot(5).page == 2, "The sixth row saves to absolute slot 6")

	_click(STAGE)
	_check(_demo.page_index == 0, "The next dialogue page is available")
	await _sidebar_click(550.0)
	_check(store.quick_slot().page == 0, "Quick save uses its own file")
	page = await _open_from_sidebar(480.0)
	_check(page.selected_slot() == 5, "Opening Load retains the previous choice")
	_click_on(page, "ModeSwitch")
	_click_on(page, "NextPage")
	_click_on(page, "IndexPaper/Slot1")
	_check(page.selected_slot() == 6 and _demo._system_mode == "save", "Load to Save applies the absolute slot on page two")
	_click_on(page, "Submit")
	_check(not page.visible and store.slot(6).page == 0 and not store.slot(6).preview_png.is_empty(), "The switched save commits its current page and preview to slot 7")

	_click(STAGE)
	_check(_demo.page_index == 1, "The third distinct dialogue state is available")
	page = await _open_from_sidebar(410.0)
	for page_step in 18:
		_click_on(page, "NextPage")
	_click_on(page, "IndexPaper/Slot6")
	_check(page.selected_slot() == 119, "The last row of page twenty selects 120")
	_click_on(page, "Submit")
	_check(not page.visible and store.slot(119).page == 1, "Slot 120 writes the last position without aliasing")
	_check(store.save_slot(120, {}) == ERR_INVALID_PARAMETER and store.slot(-1).is_empty(), "Indices outside the catalog are rejected")

	_click(STAGE)
	_check(_demo.page_index == 2, "Move before loading the last slot")
	page = await _open_from_sidebar(410.0)
	_check(page.selected_slot() == 119, "Reopen retains page 20 and its selection")
	_click_on(page, "ModeSwitch")
	_check(page.selected_slot() == 119 and _demo._system_mode == "load", "Save to Load retains page 20 and uses Load behavior")
	_click_on(page, "IndexPaper/Slot5")
	_check(page.get_node("Submit").disabled, "Empty slot 119 cannot load")
	_click_on(page, "Submit")
	_check(page.visible and _demo.page_index == 2, "Disabled load leaves the dialogue intact")
	_click_on(page, "IndexPaper/Slot6")
	await _capture("load-page-20")
	_click_on(page, "Submit")
	_check(not page.visible and _demo.page_index == 1, "Load returns to the saved dialogue from slot 120")
	await _sidebar_click(620.0)
	_check(_demo.page_index == 0 and store.slot(119).page == 1, "Quick load uses its own state")
	_escape()
	await scene_changed
	title = current_scene
	_click_on(title, "Menu/Button2")
	page = title.get_node(PATH)
	_check(page.visible and page.selected_slot() == 119, "The title retains page 20 after the dialogue")
	_click_on(page, "Submit")
	await scene_changed
	_check(current_scene.scene_file_path == DIALOGUE and current_scene.page_index == 1, "Title Continue resolves slot 120")


func _test_first_visit(title: Node, system: Control, page: Control) -> void:
	await process_frame
	_check(not system.has_node("FirstVisitHelp"), "An unconfigured page does not open or acknowledge a hint")
	_escape()
	system.first_visit_help["load"] = {"title": "仅测试", "body": "分页集成的临时测试文本。"}
	system.help_seen_storage = ""
	_click_on(title, "Menu/Button2")
	await process_frame
	var help := system.get_node_or_null("FirstVisitHelp") as Control
	_check(help != null and help.visible and page.visible, "Configured text opens over a real title entry")
	if help == null:
		return
	_click_on(page, "Back")
	_check(help.visible and page.visible, "Underlying Back is blocked while the hint is visible")
	_escape()
	_check(not help.visible and page.visible, "First Escape closes the hint only")
	_escape()
	_click_on(title, "Menu/Button2")
	await process_frame
	_check(help.visible, "Escape did not record acknowledgement")
	_click_on(help, "Panel/Close")
	_check(not help.visible and page.visible, "Acknowledgement returns to the storage page")
	_escape()
	_click_on(title, "Menu/Button2")
	await process_frame
	_check(not help.visible and page.visible, "Acknowledged hint stays closed on revisit")


func _verify_restart(store: RefCounted) -> void:
	var expected := [2, 2, 0, 1]
	var summaries: Array = store.slots(false)
	_check(summaries.size() == 120 and store._preview_cache.is_empty(), "Restart lists metadata without decoding thumbnails")
	for offset in TEST_IDS.size():
		var index := TEST_IDS[offset]
		_check(store.slot(index).get("page") == expected[offset], "Restart restores slot %d" % (index + 1))
		_check(store.slot_preview(index) != null, "Restart decodes preview %d on demand" % (index + 1))
	_check(store.quick_slot().get("page") == 0, "Quick record survives process restart")
	var file := FileAccess.open(store._directory.path_join("slot-120.json"), FileAccess.READ)
	_check(file != null and file.get_line().length() < 512 and file.get_length() > 1024, "Written metadata is separated from the large record body")
	change_scene_to_file(TITLE)
	await scene_changed
	_click_on(current_scene, "Menu/Button2")
	var page: Control = current_scene.get_node(PATH)
	for step in 19:
		_click_on(page, "NextPage")
	_click_on(page, "IndexPaper/Slot6")
	_click_on(page, "Submit")
	await scene_changed
	_check(current_scene.page_index == 1, "A new process loads slot 120 through the title")


func _test_dense_cache() -> void:
	var store := TrialStore.new()
	store._temporary = true
	var data := TrialStore.create_record(0, {"speaker": "测试", "lines": ["测试"]}, [], [], _sample_image(Vector2i(640, 480)))
	for index in 120:
		store.save_slot(index, data)
	var rows: Array = store.slots(false)
	_check(rows.size() == 120 and store._preview_cache.is_empty(), "A fully populated catalog decodes no previews while listing")
	for index in 18:
		_check(store.slot_preview(index) != null, "Preview %d decodes when requested" % index)
	_check(store._preview_cache.size() == TrialStore.PREVIEW_CACHE_LIMIT and not store._preview_cache.has(0), "Preview cache evicts old pages")
	store.save_slot(17, data)
	_check(not store._preview_cache.has(17), "An overwritten thumbnail is invalidated")


func _create_legacy_slot(directory: String) -> String:
	DirAccess.make_dir_recursive_absolute(directory)
	var path := directory.path_join("slot-1.json")
	var record := TrialStore.create_record(2, {"speaker": "渡来明日香", "lines": ["原试玩存档"]}, [0, 1, 2], [], null)
	record.preview_png = Marshalls.raw_to_base64(_sample_image(Vector2i(384, 288)).save_png_to_buffer())
	var stream := FileAccess.open(path, FileAccess.WRITE)
	stream.store_string(JSON.stringify(record))
	stream.close()
	return path


func _sample_image(dimensions: Vector2i) -> Image:
	var image := Image.create(dimensions.x, dimensions.y, false, Image.FORMAT_RGB8)
	image.fill(Color.SKY_BLUE)
	return image


func _open_from_sidebar(y: float) -> Control:
	await _sidebar_click(y)
	var system := _demo.get_node("SystemPanels")
	var end := Time.get_ticks_msec() + 1000
	while not system.is_open() and Time.get_ticks_msec() < end:
		await process_frame
	_check(system.is_open(), "Sidebar opens the storage panel")
	return _demo.get_node(PATH)


func _sidebar_click(y: float) -> void:
	_move(Vector2(1268, y))
	var rows: Control = _demo.get_node("Sidebar/Rows")
	var deadline := Time.get_ticks_msec() + 900
	while rows.position.x != 0.0 and Time.get_ticks_msec() < deadline:
		await process_frame
	_check(rows.is_visible_in_tree() and rows.position.x == 0.0, "Sidebar finishes opening")
	_click(Vector2(1164, y))


func _click_on(parent: Node, relative_path: String) -> void:
	var button := parent.get_node_or_null(relative_path) as Control
	if button == null:
		button = parent.find_child(relative_path, true, false) as Control
	_check(button != null, "Control exists: " + relative_path)
	if button:
		_click(button.get_global_rect().get_center())


func _click(point: Vector2) -> void:
	_move(point)
	for pressed in [true, false]:
		var event := InputEventMouseButton.new()
		event.position = point
		event.global_position = point
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = pressed
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
		root.push_input(event, true)


func _move(point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = point
	event.global_position = point
	root.push_input(event, true)


func _escape() -> void:
	var event := InputEventKey.new()
	event.keycode = KEY_ESCAPE
	event.pressed = true
	root.push_input(event, true)


func _capture(name: String) -> void:
	if not OS.get_cmdline_user_args().has("--capture-storage"):
		return
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var out := "res://test_evidence/storage-pagination-entry-r01"
	DirAccess.make_dir_recursive_absolute(out)
	_check(root.get_texture().get_image().save_png(out.path_join(name + ".png")) == OK, "Capture " + name)


func _check(condition: bool, description: String) -> void:
	if not condition:
		_failed = true
		printerr("FAIL: " + description)

