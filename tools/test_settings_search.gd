extends SceneTree
## Use the live preference controls. --bench-search times only filtering
## and updating results, allowing a frame for display between keystrokes.
const Preferences := preload("res://formal/ui/preferences.tscn")
const H := preload("res://formal/ui/h12.gd")
const QUERIES := ["s", "so", "sou", "soun", "sound", "soun", "so", "s", "声", "声音",
	"音", "音量", "音乐", "b", "bg", "BGM", " bgm ", "跳", "skip", "找不到的设置", ""]
var _panel = Preferences.instantiate()
var _errors := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	H.install_theme()
	var before := Time.get_ticks_usec()
	root.add_child(_panel)
	_panel.open_settings()
	var setup := Time.get_ticks_usec() - before
	for frame in 4:
		await process_frame
	if "--bench-search" in OS.get_cmdline_user_args():
		await _bench(setup)
	else:
		_check_segments()
		await _exercise()
	_panel.close()
	_panel.free()
	await process_frame
	print("Settings search ", "FAIL" if _errors else "PASS")
	quit(1 if _errors else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		printerr("Settings search failed ", what)
		_errors += 1


func _check_segments() -> void:
	# Shaping a caption with the default font before applying its final
	# size can expand a hit area into the segment on its right.
	var groups := 0
	for first: Button in _panel.find_children("Option0", "Button", true, false):
		var previous := first
		var row := first.get_parent()
		var index := 1
		while row.has_node("Option%d" % index):
			var next := row.get_node("Option%d" % index) as Button
			_check(previous.get_rect().end.x <= next.position.x + 0.01, "overlap " + previous.text)
			previous = next
			index += 1
		if index > 1:
			groups += 1
	_check(groups > 0, "no segmented choices")


func _type(words: String) -> void:
	_panel._search.text = words
	_panel._search.text_changed.emit(words)


func _key(code: Key, ctrl := false) -> void:
	for down in [true, false]:
		var event := InputEventKey.new()
		event.keycode = code
		event.ctrl_pressed = ctrl
		event.pressed = down
		root.push_input(event, true)


func _click_at(point: Vector2, down: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = MOUSE_BUTTON_LEFT
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
	event.pressed = down
	root.push_input(event, true)


func _exercise() -> void:
	var edit: LineEdit = _panel._search
	var results: Panel = _panel._found
	_key(KEY_F, true)
	_check(edit.has_focus(), "Ctrl+F")
	for words: String in QUERIES:
		_type(words)
		var expected := []
		var query := words.strip_edges().to_lower()
		for row: Array in _panel._targets:
			var page: int = row[0]
			var terms := "%s %s %s %s" % [_panel.TABS[page], _panel.ENGLISH[page], row[1], _panel.SEARCH_TERMS.get(row[1], "")]
			if not query.is_empty() and query in terms.to_lower():
				expected.append(_panel.TABS[page] + "　·　" + row[1])
		var found := []
		for result: Button in results.get_children():
			if not result.disabled:
				found.append(result.text)
		_check(expected.slice(0, 13) == found and results.visible == (not query.is_empty()), words)
		if expected.is_empty() and not query.is_empty():
			_check(results.get_child_count() == 1 and results.get_child(0).disabled, "no hits")
			_key(KEY_DOWN)
			_check(edit.has_focus(), "empty results took focus")
			_key(KEY_ENTER)
			_check(edit.text == words and results.visible, "empty results submitted")
	_type("BGM")
	var removed := results.get_child(0) as Button
	_type(" bGm ")
	_check(removed == results.get_child(0), "unchanged results rebuilt")
	_type("skip")
	# A signal queued before replacing the results must not select a stale page.
	if is_instance_valid(removed):
		removed.pressed.emit()
	_check(results.visible and edit.text == "skip", "retired result")
	_type("skip")
	var first := results.get_child(0) as Button
	edit.grab_focus()
	_key(KEY_DOWN)
	_check(first.has_focus(), "first active result")
	_key(KEY_ENTER)
	await process_frame
	_check(_panel._active == 2 and not results.visible and edit.text.is_empty(), "keyboard jump")
	_key(KEY_F, true)
	_type("BGM")
	edit.text_submitted.emit("BGM")
	_check(_panel._active == 3 and not results.visible and edit.text.is_empty(), "submit")
	_key(KEY_F, true)
	_type("语音")
	_key(KEY_ESCAPE)
	_check(_panel.visible and not results.visible and _panel._tabs[3].has_focus(), "cancel")
	_key(KEY_F, true)
	_type("BGM")
	await process_frame
	var hit := results.get_child(0) as Button
	var point := hit.get_global_transform_with_canvas() * (hit.size * 0.5)
	_click_at(point, true)
	_check(hit.has_focus(), "press did not reach the search result")
	_type("skip")
	_click_at(point, false)
	_check(_panel._active == 3 and edit.text == "skip", "release selected replacement")
	await process_frame
	_click_at(point, true)
	_click_at(point, false)
	_check(_panel._active == 2 and edit.text.is_empty(), "click on replacement")
	_key(KEY_F, true)
	_type("BGM")
	var pending := results.get_child(0) as Button
	_panel.close()
	pending.pressed.emit()
	_check(not _panel.visible and _panel._active == 2, "closed panel accepted input")
	_panel.open_settings()
	_type("BGM")
	_check(results.visible and (results.get_child(0) as Button).text.contains("背景音乐"), "reopen")


func _bench(setup: int) -> void:
	var report := []
	for _pass in 3:
		var ids := {}
		var total := 0
		var peak := 0
		for words: String in QUERIES:
			await process_frame
			var start := Time.get_ticks_usec()
			_type(words)
			var elapsed := Time.get_ticks_usec() - start
			total += elapsed
			peak = maxi(peak, elapsed)
			for result in _panel._found.get_children():
				ids[result.get_instance_id()] = true
		report.append([ids.size(), total, peak])
	print("SEARCH ", JSON.stringify({"setup_us": setup, "queries": QUERIES.size(), "runs": report}))
