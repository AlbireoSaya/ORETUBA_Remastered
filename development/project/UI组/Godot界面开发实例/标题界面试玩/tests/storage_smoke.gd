extends SceneTree

const STORAGE := preload("res://system/storage.tscn")
const PREVIEW := preload("res://system/assets/storage-preview/bg24.webp")
const STREET := preload("res://system/assets/storage-preview/bg14.webp")
const ALEXANDER := preload("res://system/assets/storage-preview/bg44.webp")
const SUBMIT := Vector2(1127, 885)
const RETURN := Vector2(113, 884)
const KEEP := Vector2(662, 543)
const REPLACE := Vector2(814, 543)
const EVIDENCE := "res://test_evidence/storage-pagination-r02"

var _page: Control
var _events: Array[String] = []
var _requests: Array[int] = []
var _changes: Array[Array] = []
var _preview_reads: Array[int] = []
var _closed := 0
var _failed := false


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.content_scale_size = Vector2i(1280, 960)
	root.size = Vector2i(1280, 960)
	_page = STORAGE.instantiate()
	root.add_child(_page)
	_page.hover_requested.connect(func() -> void: _events.append("hover"))
	_page.down_requested.connect(func() -> void: _events.append("down"))
	_page.slot_requested.connect(func(index: int) -> void: _requests.append(index))
	_page.mode_changed.connect(func(mode: String, index: int) -> void: _changes.append([mode, index]))
	_page.closed.connect(func() -> void: _closed += 1)
	await process_frame

	var entries: Array = []
	entries.resize(120)
	entries[2] = {"title": "鷹志 · 街角", "line": "已保存的对白。", "time": "2026.11.30 13:42", "texture": PREVIEW}
	entries[6] = {"title": "鷹志 · 序章", "line": "今天的天空，看起来和平时一样。", "time": "2026.11.30 13:45"}
	entries[7] = {"title": "共通线 · 柳木原", "line": "我们的故事，始于这个街口。", "time": "2026.11.30 13:47"}
	entries[10] = {"title": "明日香 · 餐馆街角", "line": "店门刚开，我朝店里望过去。", "time": "2026.11.30 14:01"}
	entries[119] = {"title": "第 120 槽", "line": "最后一个普通档位。"}

	_check(not _page.visible, "Scene starts hidden")
	_page.open_storage("load", entries, 0, true, _fetch_preview)
	var submit := _page.get_node("Submit") as Button
	var previous := _page.get_node("PreviousPage") as Button
	var next := _page.get_node("NextPage") as Button
	var heading := _page.get_node("Heading") as Label
	var frame := _page.get_node("Preview") as TextureRect
	var overlay := _page.get_node("Overwrite") as ColorRect
	_check(_page.visible and heading.text == "读档", "Load selects the actual heading")
	_check(frame.size == Vector2(640, 480), "Large preview uses 4:3")
	_check(_slot(0).button_pressed and not _slot(2).button_pressed, "The initial slot is selected")
	_check(submit.disabled and _page.get_node("PreviewPlaceholder").text == "空档位", "Empty load selection is explicit and disabled")
	_check(_preview_reads.is_empty(), "Empty rows and direct textures do not request PNG work")
	_check(previous.disabled and not next.disabled and _page_text() == "01 / 20", "First page disables Previous")
	_wheel(_point(_slot(0)), -1)
	_check(_page_text() == "01 / 20", "Wheel up at the first page does not wrap")
	_events.clear()
	_click(SUBMIT)
	_check(_events.is_empty() and _requests.is_empty(), "Disabled empty-load button is silent")

	var row := _point(_slot(2))
	_move(row)
	_move(row + Vector2(1, 0))
	_check(_events == ["hover"], "The slot only plays one hover sound")
	_check(_slot(2).get_draw_mode() == BaseButton.DRAW_HOVER and not _slot(2).button_pressed,
		"Hover does not change the selected slot")
	_press(row, true)
	_check(_events == ["hover", "down"], "Slot press uses the down sound")
	_check(_slot(2).get_theme_stylebox("normal") == _slot(2).held_skin, "Pressed slot uses the held art")
	_press(row, false)
	_check(_events == ["hover", "down"] and _requests.is_empty(), "Slot activates silently and selects only")
	_check(_slot(2).button_pressed and frame.texture == PREVIEW, "Direct preview works with existing callers")
	_check(_page.get_node("DetailLine").text == "已保存的对白。" and _page.get_node("DetailTime").text == "2026.11.30 13:42",
		"Selected preview shows its own text and time")
	_click(SUBMIT)
	_check(_requests == [2], "Nonempty load submits the zero-based index without confirmation")

	_wheel(row, 1)
	_check(_page_text() == "02 / 20" and _page.selected_slot() == 8, "Wheel over a slot goes to page 2 and keeps the selected row")
	_check(_preview_reads == [6, 7, 10], "A page requests only its three occupied thumbnails")
	_click(_point(_slot(1)))
	_check(_page.selected_slot() == 7 and frame.texture == STREET and _preview_reads == [6, 7, 10],
		"Selecting uses its existing thumbnail in the large preview")
	await _capture("load-page-02")
	_click(_point(_page.get_node("ModeSwitch")))
	_check(heading.text == "存档" and not submit.disabled and _changes == [["save", 7]],
		"The mode switch reports save and keeps the absolute index")
	_check(_page_text() == "02 / 20" and _slot(1).button_pressed and _preview_reads == [6, 7, 10],
		"Switching mode preserves page 2, selection and decoded preview")
	await _capture("save-page-02")
	_click(SUBMIT)
	_check(overlay.visible and _requests == [2], "Occupied save asks before writing")
	_wheel(KEEP, 1)
	_click(_point(next))
	_click(RETURN)
	_check(overlay.visible and _page_text() == "02 / 20" and _closed == 0, "Confirmation blocks buttons and wheel in the base page")
	_click(KEEP)
	_check(not overlay.visible and _page.visible and _requests == [2], "Cancel leaves the original save untouched")
	_click(SUBMIT)
	_page.cancel()
	_check(not overlay.visible and _page.visible, "Escape cancels confirmation first")
	_click(SUBMIT)
	_click(REPLACE)
	_check(not overlay.visible and _requests == [2, 7], "Confirm emits one overwrite for the absolute index")

	_click(_point(previous))
	_check(_page_text() == "01 / 20" and _page.selected_slot() == 1, "Previous button uses the adjacent page")
	_click(_point(next))
	_check(_page_text() == "02 / 20" and _page.selected_slot() == 7, "Next button keeps relative row selection")
	_click(_point(_slot(5)))
	_check(_page.get_node("PreviewPlaceholder").text == "空档位" and not submit.disabled, "Save clearly displays an empty usable slot")
	_move(SUBMIT)
	_press(SUBMIT, true)
	_wheel(SUBMIT, 1, MOUSE_BUTTON_MASK_LEFT)
	_check(_page_text() == "02 / 20", "Wheel during a held button cannot reassign a press to another slot")
	var outside := Vector2(955, 884)
	_move(outside, MOUSE_BUTTON_MASK_LEFT)
	_press(outside, false)
	_check(_requests == [2, 7], "Press and drag out cannot save")
	_click(SUBMIT)
	_check(_requests == [2, 7, 11] and not overlay.visible, "Saving an empty position sends one global request")

	_page.open_storage("load", entries, 119, false, _fetch_preview)
	_check(next.disabled and _page_text() == "20 / 20" and _slot(5).get_node("Number").text == "120",
		"Last page covers normal slot 120 and disables Next")
	_wheel(_point(_slot(5)), 1)
	_check(_page.selected_slot() == 119 and _page_text() == "20 / 20", "Last page does not wrap")
	_click(_point(_page.get_node("ModeSwitch")))
	_check(_changes.back() == ["save", 119] and _page.get_node("SaveReason").visible and submit.disabled,
		"Title save mode can inspect the last slot and explains unavailable saving")
	_click(SUBMIT)
	_check(_requests == [2, 7, 11] and not overlay.visible, "Title save cannot write")
	_click(_point(_page.get_node("ModeSwitch")))
	_check(_changes.back() == ["load", 119] and not _page.get_node("SaveReason").visible and not submit.disabled,
		"Reverse switching restores load eligibility at the same slot")
	_click(SUBMIT)
	_check(_requests == [2, 7, 11, 119], "Last page load sends index 119")
	_page.refresh_slots(entries)
	_check(_page.selected_slot() == 119 and _page_text() == "20 / 20", "Refreshing metadata preserves the selected absolute slot")
	_click(RETURN)
	_check(not _page.visible and _closed == 1 and _page.selected_slot() == 119,
		"Returning keeps the last selection available for the owner")
	_page.open_storage("load", entries, 2)
	_page.close()
	_check(not _page.visible and _closed == 1 and not frame.texture, "Owner close releases page images without a cancel signal")

	if not _failed:
		print("PASS storage: 20 x 6, wheel/buttons and end bounds, no wheel through confirmation, lazy previews, two-way mode switch, title save gate, overwrite and release audio")
	quit(1 if _failed else 0)


func _fetch_preview(index: int) -> Texture2D:
	_preview_reads.append(index)
	if index == 7:
		return STREET
	if index == 10:
		return ALEXANDER
	return PREVIEW


func _slot(index: int) -> Button:
	return _page.get_node("IndexPaper/Slot%d" % (index + 1))


func _page_text() -> String:
	return _page.get_node("PageNumber").text


func _point(control: Control) -> Vector2:
	return control.get_global_transform_with_canvas() * (control.size * 0.5)


func _move(point: Vector2, mask := 0) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	motion.button_mask = mask
	root.push_input(motion, true)


func _press(point: Vector2, down: bool) -> void:
	var press := InputEventMouseButton.new()
	press.position = point
	press.global_position = point
	press.button_index = MOUSE_BUTTON_LEFT
	press.pressed = down
	press.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
	root.push_input(press, true)


func _click(point: Vector2) -> void:
	_move(point)
	_press(point, true)
	var before_release := _events.size()
	_press(point, false)
	_check(_events.size() == before_release, "Release remains silent")


func _wheel(point: Vector2, direction: int, mask := 0) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = MOUSE_BUTTON_WHEEL_DOWN if direction > 0 else MOUSE_BUTTON_WHEEL_UP
	event.button_mask = mask
	event.pressed = true
	root.push_input(event, true)


func _capture(name: String) -> void:
	if not OS.get_cmdline_user_args().has("--capture"):
		return
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	DirAccess.make_dir_recursive_absolute(EVIDENCE)
	var image := root.get_texture().get_image()
	_check(image.get_size() == Vector2i(1280, 960) and image.save_png(EVIDENCE.path_join(name + ".png")) == OK,
		"The 1280 x 960 screenshot was saved")


func _check(ok: bool, description: String) -> void:
	if not ok:
		printerr("FAIL: " + description)
		_failed = true
