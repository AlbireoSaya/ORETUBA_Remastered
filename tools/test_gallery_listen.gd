extends SceneTree
## Exercise the gallery's real selection, filter and player lifecycle.
## Only synthetic rows and silence in the Dummy mixer are used.
const Listen := preload("res://gallery/listen.gd")


class Host:
	var _log_voice_gain := Callable()
	var available := true
	var _navigation:
		get: return self
	var _presentation:
		get: return self
	var _catalog:
		get: return self

	func _log_prelude_player(): return null
	func _ensure_full_presentation() -> bool: return available
	func restored_page_voice_payload(_path, _ref) -> Dictionary: return {}

	func audio(_path) -> AudioStreamWAV:
		var silent := PackedByteArray()
		silent.resize(480000)
		silent.fill(0)
		var clip := AudioStreamWAV.new()
		clip.data = silent
		clip.mix_rate = 48000
		return clip


var _host := Host.new()
var _marks := {}


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if AudioServer.get_driver_name() != "Dummy":
		quit(2)
		return
	var ok := true
	for mode in ["music", "voice"]:
		var panel := Control.new()
		root.add_child(panel)
		var listen := Listen.new()
		panel.add_child(listen)
		_open(panel, listen, mode, 24)
		ok = await _playback(listen) and ok
		listen.stop()
		listen._sheet.free()
		_open(panel, listen, mode, 96)
		ok = await _scroll(listen) and ok
		var view := listen._view
		listen._scroll.scroll_vertical = 2011
		await process_frame
		listen.stop()
		listen._sheet.free()
		_open(panel, listen, mode, 96, view)
		for frame in 3:
			await process_frame
		ok = ok and listen._scroll.scroll_vertical == 2011 and listen._index == 89
		listen.stop()
		panel.free()
	for frame in 12:
		await process_frame
	print("Gallery playback, removal, selection, reuse and keyboard paging ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _open(panel: Control, listen: Listen, mode: String, count: int, view := {}) -> void:
	var rows := []
	_marks.clear()
	_host.available = true
	for i in count:
		var id := str(i)
		_marks[id] = true
		var text := "word ".repeat(11 * (i % 7) + 1)
		if i == 6:
			text = "A".repeat(250)
		elif i == 11:
			text = "长".repeat(150)
		rows.append({"id": id, "text": text, "speaker": "reader",
			"code": "track", "path": "test", "sources": ["unit"]})
	view.only = true
	listen.open(panel, _host, mode, rows, func(key): return _marks.has(key), Callable(), view,
		func(row): return {"kind": "presentation", "path": row.path, "reference": {}})


func _playback(listen: Listen) -> bool:
	var player := listen._player
	listen._begin(8)
	await process_frame
	var original := player.stream
	if original == null or not player.playing or listen._view.page != 1:
		return false
	_marks.erase("2")
	listen.update_favorites()
	await process_frame
	if listen._index != 7 or listen._rows[7].id != "8" or listen._view.selection != 7 \
			or listen._view.page != 0 or player.stream != original or not player.playing:
		return false
	listen._choose(7)
	_marks.erase("19")
	listen.update_favorites()
	await process_frame
	if not player.stream_paused or player.stream != original or listen._index != 7:
		return false
	listen._choose(7)
	if player.stream_paused or player.stream != original or not player.playing:
		return false
	_marks.erase("8")
	listen.update_favorites()
	if player.playing or player.stream != null or listen._rows[listen._index].id != "9":
		return false
	listen._begin(1)
	_host.available = false
	listen._begin(2)
	if player.stream != null or listen.is_processing():
		return false
	_marks.clear()
	listen.update_favorites()
	return listen._rows.is_empty() and listen._index == -1 and listen._view.selection == 0


func _scroll(listen: Listen) -> bool:
	# A selection can arrive before the first scroll range is available.
	listen._begin(88)
	for frame in 3:
		await process_frame
	if not _focused(listen, 88):
		return false
	var scroll := listen._scroll
	scroll.scroll_vertical = 0
	await process_frame
	var window := listen._list
	var requested := []
	listen.favorite_requested.connect(func(key): requested.append(key))
	# A press must not survive rebinding the visible controls to new rows.
	var star := window.mounted[1].star
	var point := star.get_global_transform_with_canvas() * (star.size * .5)
	_mouse(InputEventMouseMotion.new(), point)
	_mouse(InputEventMouseButton.new(), point, true)
	await process_frame
	var armed := star.button_pressed
	scroll.scroll_vertical = int(scroll.get_v_scroll_bar().max_value)
	await process_frame
	_mouse(InputEventMouseButton.new(), point)
	if not armed or not requested.is_empty() or not window.mounted.has(95):
		return false
	window.mounted[95].star.pressed.emit()
	if requested != ["95"]:
		return false
	scroll.scroll_vertical = 0
	await process_frame
	window.mounted[0].play.grab_focus()
	# Follow focus beyond the initial viewport in both directions.
	for index in range(1, 24):
		_key(&"ui_down")
		await process_frame
		if not _focused(listen, index):
			return false
	for index in range(22, 11, -1):
		_key(&"ui_up")
		await process_frame
		if not _focused(listen, index):
			return false
	listen._begin(88)
	for frame in 3:
		await process_frame
	if not _focused(listen, 88):
		return false
	var button := window.mounted[88].play
	button.pressed.emit()
	if not listen._player.stream_paused or not is_instance_valid(button) or button != window.mounted[88].play:
		return false
	if listen._mode == "music":
		listen._play.pressed.emit()
		if listen._player.stream_paused or listen._index != 88 or listen._play.accessibility_name != "暂停":
			return false
	listen._step(1)
	for frame in 3:
		await process_frame
	return _focused(listen, 89) and listen._index == 89 and listen._player.playing


func _focused(listen: Listen, index: int) -> bool:
	var window := listen._list
	if DisplayServer.accessibility_screen_reader_active() <= 0 and window.mounted.size() > 15:
		return false
	if not window.mounted.has(index):
		return false
	var row := window.mounted[index]
	if listen._mode == "voice":
		var words := row._caption
		if words.size.x != 914 or words.get_visible_line_count() != words.get_line_count() \
				or (index in [6, 11] and words.get_line_count() < 2):
			return false
	var top := row.global_position.y - listen._scroll.global_position.y
	var label := row.play.accessibility_name
	var expected: String = "reader　" + listen._rows[index].text if listen._mode == "voice" else listen._track(index)
	return row.play.has_focus() and row.index == index and label == expected and top >= -1.0 \
		and top + row.size.y <= listen._scroll.size.y + 1.0


func _mouse(event: InputEventMouse, point: Vector2, down := false) -> void:
	event.position = point
	event.global_position = point
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
	if event is InputEventMouseButton:
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
	root.push_input(event, true)


func _key(action: StringName) -> void:
	for down in [true, false]:
		var event := InputEventAction.new()
		event.action = action
		event.pressed = down
		root.push_input(event, true)
