extends SceneTree
## Check final controls after layout. A Label shrunk by clip_text can keep
## its original unwrapped width even after its minimum changes.
const Paper := preload("res://formal/ui/ending/paper.gd")
const Help := preload("res://system/help.gd")
const Sheet := preload("res://system/sheet.gd")
const Storage := preload("res://system/storage.tscn")
const Log := preload("res://dialogue/speech_log.tscn")
const DETAIL := "请检查文件能否读取，检查文件夹是否拥有读写权限。"
var _host := Control.new()
var _failures := 0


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
	_host.free()
	print("UI bounds ", "PASS" if not _failures else "FAIL", " help pages ", Help.PAGES.size())
	quit(1 if _failures else 0)


func _check(ok: bool, context: String) -> void:
	if not ok:
		_failures += 1
		printerr("Out of bounds or missing text in ", context)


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
