extends SceneTree
## Check final controls after layout. A Label shrunk by clip_text can keep
## its original unwrapped width even after its minimum changes.
const Paper := preload("res://formal/ui/ending/paper.gd")
const Help := preload("res://system/help.gd")
const Sheet := preload("res://system/sheet.gd")
const Storage := preload("res://system/storage.tscn")
const Grid := preload("res://formal/ui/storage.tscn")
const Thumbnails := preload("res://fast/thumbnails.gd")
const Log := preload("res://dialogue/speech_log.tscn")
const DETAIL := "请检查文件能否读取，检查文件夹是否拥有读写权限。"
var _host := Control.new()
var _failures := 0
var _previews: Array[WeakRef] = []


class SlotInterface:
	var values := {"remember_page": false}

	func can_load() -> bool:
		return true


class SlotHub:
	var ui := SlotInterface.new()
	var newest := "slot-120"
	var scans := 0

	func _pick(_banks: Array, _write: bool, _all_quick: bool) -> String:
		scans += 1
		return newest

	func quick_capacity() -> int:
		return 7

	func remember_page(_bank: int, _index: int) -> void:
		pass


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.add_child(_host)
	_host.size = Vector2(1280, 960)
	_host.set_meta("reduce_motion", true)
	_titles()
	await _help_pages()
	await _issue()
	await _slot()
	_thumbnails()
	await _paging()
	_host.free()
	print("UI bounds ", "PASS" if not _failures else "FAIL", " help pages ", Help.PAGES.size())
	quit(1 if _failures else 0)


func _check(ok: bool, context: String) -> void:
	if not ok:
		_failures += 1
		printerr("UI check failed in ", context)


func _titles() -> void:
	var box := Rect2(40, 70, 300, 90)
	for text: String in [DETAIL, "longword".repeat(12)]:
		var title := Paper.title(_host, text, box, 18)
		_check(title.get_rect() == box and title.text == text, "gallery title")
		title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		_check(title.size == box.size and title.get_line_count() > 1, "wrapped title")
		title.free()
	var log := Log.instantiate()
	_host.add_child(log)
	var entries: Array[Dictionary] = [{"speaker": DETAIL.repeat(3), "text": "sample"}]
	log.present(entries)
	var speaker := log.get_node("Scroll/Rows/Entry0/Speaker") as Label
	_check(speaker.get_rect().end.x <= 1003, "log speaker overlapping sound button")
	log.free()


func _help_pages() -> void:
	for page: String in Help.PAGES:
		Help.open(_host, page, {"bindings": Help.Bindings.defaults()})
		await process_frame
		var sheet := _host.get_node("SystemSheet") as Sheet
		var count := 0
		var bottom := 0.0
		for line in sheet.card.get_children():
			if line is Label and line.get_meta("help_row", false):
				_check(line.position.y >= bottom and line.get_minimum_size().y <= line.size.y,
					"%s instruction %d" % [page, count])
				bottom = line.get_rect().end.y
				count += 1
		_check(count == Help.PAGES[page].size() - 1 + int(page == "story"), page + " row count")
		_check(bottom <= sheet.card.size.y - 96, page + " footer")
		sheet.dismiss()
		await process_frame


func _check_wrapped(card: Control, text: String, width: int) -> void:
	for line in card.get_children():
		if line is Label and line.text == text:
			_check(line.size.x == width and line.get_line_count() > 1, "wrapped " + str(width))
			return
	_check(false, "missing label")


func _issue() -> void:
	var sheet := Sheet.issue(_host, "设置未能保存", DETAIL, DETAIL.repeat(2), "settings", "重试", Callable()) as Sheet
	await process_frame
	_check_wrapped(sheet.card, DETAIL, 490)
	_check_wrapped(sheet.card, DETAIL.repeat(2), 490)
	sheet.dismiss()
	await process_frame


func _slot() -> void:
	var storage := Storage.instantiate()
	_host.add_child(storage)
	var title := DETAIL.repeat(4)
	storage.open_storage("load", [{"title": title, "line": "sample"}])
	storage._expand_record()
	await process_frame
	var sheet := _host.get_node("SystemSheet") as Sheet
	_check_wrapped(sheet.card, title, 286)
	for line in sheet.card.get_children():
		if line is Label and line.text == title:
			_check(line.get_visible_line_count() <= 2 and line.tooltip_text == title, "slot title tooltip")
	sheet.dismiss()
	await process_frame
	storage.free()


func _thumbnails() -> void:
	var records: Array[Dictionary] = []
	for i in 6:
		var image := Image.create(32 + i * 8, 24, false, Image.FORMAT_RGB8)
		image.fill(Color.from_hsv(i / 6.0, 0.8, 0.9))
		records.append({"thumbnail": image.save_jpg_to_buffer()})
	records[1] = {}
	records[3]["preview_hidden"] = true
	var prior := ImageTexture.create_from_image(Image.create(12, 12, false, Image.FORMAT_RGB8))
	records[4]["texture"] = prior
	Thumbnails.attach(records)
	_check(not records[1].has("texture") and not records[3].has("texture")
		and records[4].texture == prior, "empty, hidden or already supplied preview")
	for i in [0, 2, 5]:
		var texture: Texture2D = records[i].get("texture")
		_check(texture != null and texture.get_width() == 32 + i * 8, "preview order")
		if texture != null and DisplayServer.get_name() != "headless":
			var expected := Image.new()
			_check(expected.load_jpg_from_buffer(records[i].thumbnail) == OK
				and expected.get_data() == texture.get_image().get_data(), "preview pixels")
	var broken: Array[Dictionary] = [
		{"thumbnail": PackedByteArray([255, 216, 255, 217])},
		{"thumbnail": records[0].thumbnail.slice(0, 64)},
		{"thumbnail": records[5].thumbnail.slice(0, -5)},
		{"thumbnail": PackedByteArray([255, 216, 255, 224, 255, 255, 0, 0, 0, 0, 255, 217])}
	]
	Thumbnails.attach(broken)
	_check(broken.all(func(record: Dictionary): return not record.has("texture")), "damaged previews")


func _record(index: int) -> Dictionary:
	var picture := ImageTexture.create_from_image(Image.create(8, 8, false, Image.FORMAT_RGB8))
	_previews.append(weakref(picture))
	return {"title": "slot" + str(index), "texture": picture}


func _paging() -> void:
	var grid := Grid.instantiate()
	var hub := SlotHub.new()
	grid.hub = hub
	_host.add_child(grid)
	grid.bind_numbered_slots(_record, Callable())
	grid.open_storage("load", [])
	for page in 19:
		grid._change_page(1)
	await process_frame
	var live := _previews.filter(func(ref: WeakRef): return ref.get_ref() != null)
	_check(live.size() == 6 and grid._slots[114].title == "slot114", "offscreen slot previews")
	grid._change_page(1)
	_check(_previews.size() == 120, "extra reads at last page")
	grid._change_page(-19)
	_check(grid._slots[0].title == "slot0", "revisited slot")
	_check(hub.scans == 1 and grid._newest == 119, "redundant bank scans on page turns")
	hub.newest = "slot-14"
	grid._jump_latest()
	_check(grid.selected_slot() == 13 and grid._rows[1].get_node("Latest").visible
		and hub.scans == 2, "latest changed while browsing")
	hub.newest = "slot-16"
	grid.refresh_slots([])
	_check(grid._newest == 15 and hub.scans == 3, "latest after explicit refresh")
	# A partial page may hide the cell that had keyboard focus.
	hub.newest = "quick"
	grid._quick_visible = 7
	grid._switch_bank(1)
	_check(grid._newest == 0 and hub.scans == 4, "latest after bank change")
	grid._choose_row(5)
	grid.focus_selected_row()
	for pressed in [true, false]:
		var event := InputEventKey.new()
		event.keycode = KEY_PAGEDOWN
		event.pressed = pressed
		root.push_input(event, true)
	await process_frame
	_check(grid.selected_slot() == 6 and root.gui_get_focus_owner() == grid._rows[0], "partial quick page")
	hub.newest = ""
	grid._jump_latest()
	_check(grid.selected_slot() == 6 and grid._latest.disabled, "latest removed while browsing")
	hub.newest = "slot-18"
	var count := _previews.size()
	grid._switch_bank(0, 17)
	_check(grid.selected_slot() == 17 and _previews.size() == count + 6, "direct bank and page selection")
	grid.close()
	await process_frame
	_check(_previews.all(func(ref: WeakRef): return ref.get_ref() == null), "retained previews after close")
	grid.free()
