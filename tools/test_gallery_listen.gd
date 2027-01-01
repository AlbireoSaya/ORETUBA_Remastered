extends SceneTree
## Exercise the gallery's real selection, filter and player lifecycle.
## Only synthetic rows and silence in the Dummy mixer are used.
const Listen := preload("res://gallery/listen.gd")
const SeekSlider := preload("res://gallery/seek_slider.gd")


class Film:
	extends "res://formal/ui/ending/film.gd"
	var jumps := []
	var pauses := 0

	func _seek_movie(seconds: float) -> void:
		jumps.append(seconds)

	func _pause() -> void:
		pauses += 1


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
	# Standalone runs have no title scene to install the game's A mapping.
	var accept := InputEventJoypadButton.new()
	accept.button_index = JOY_BUTTON_A
	accept.device = -1
	if not InputMap.action_has_event(&"ui_accept", accept):
		InputMap.action_add_event(&"ui_accept", accept)
	var ok := await _transport()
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
		if not await _page_focus(listen):
			printerr("FAIL page and favorite focus ", mode)
			ok = false
		listen.stop()
		panel.free()
	for frame in 12:
		await process_frame
	print("Gallery playback, removal, selection, reuse and keyboard paging ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _transport() -> bool:
	var panel := Control.new()
	root.add_child(panel)
	var listen := Listen.new()
	panel.add_child(listen)
	_open(panel, listen, "music", 12)
	listen._begin(2)
	for frame in 3:
		await process_frame
	var ok := true
	for cause: String in ["next", "end", "list", "cancel", "focus", "pause", "suspend", "hide", "no button"]:
		if not _seek_drag(listen._seek, cause, listen):
			printerr("FAIL music ", cause)
			ok = false
	if not _seek_drag(listen._seek, "complete", listen) or listen._player.get_playback_position() < 5.0:
		printerr("FAIL next music drag")
		ok = false
	if not _paused_seek(listen):
		printerr("FAIL paused seek")
		ok = false
	listen.stop()
	panel.free()
	var film := Film.new()
	root.add_child(film)
	film.set_process(false)
	film._own_player = true
	film._seconds = 10.0
	film.size = Vector2(1280, 960)
	film._controls()
	film.scale = Vector2(0.85, 0.85)
	film.position = Vector2(34, 12)
	await process_frame
	for target in [film._bar, film._top, film]:
		var click := InputEventMouseButton.new()
		click.position = target.get_global_transform_with_canvas() * (target.size * 0.5)
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = true
		if film.handle_input(click) != (target == film):
			printerr("FAIL film click ", target.name)
			ok = false
	for cause: String in ["cancel", "focus", "pause", "suspend", "hide", "no button", "complete"]:
		if not _seek_drag(film._progress, cause, null):
			printerr("FAIL film ", cause)
			ok = false
	if film.pauses != 1 or film.jumps.size() != 1:
		printerr("FAIL extra movie action")
		ok = false
	film._progress.grab_focus()
	_key(&"ui_right")
	if film.jumps.size() != 2 or film.jumps[1] <= film.jumps[0]:
		printerr("FAIL keyboard seek")
		ok = false
	film.free()
	return ok


func _paused_seek(listen: Listen) -> bool:
	var player := listen._player
	listen._begin(2)
	listen._choose(2)
	if not player.stream_paused or not _seek_drag(listen._seek, "complete", listen):
		return false
	listen._seek.value = 4.2
	if not player.stream_paused or listen._time.text != "00:04":
		return false
	var stream := player.stream
	_marks.erase("0")
	listen.update_favorites()
	if player.stream != stream or not player.stream_paused or not is_equal_approx(listen._seek.value, 4.2) \
			or listen._time.text != "00:04" or not _seek_drag(listen._seek, "cancel", listen):
		return false
	listen._choose(listen._index)
	if not player.playing or absf(player.get_playback_position() - 4.2) > 0.5:
		return false
	listen._choose(listen._index)
	listen._seek.value = 7.0
	listen._step(1)
	if not player.playing or player.get_playback_position() > 1.0 or listen._time.text != "00:00":
		return false
	listen._choose(listen._index)
	listen._choose(listen._index)
	return player.playing and player.get_playback_position() < 1.0


func _seek_drag(slider: SeekSlider, cause: String, listen: Listen) -> bool:
	var requests := []
	var record := func(value: float): requests.append(value)
	slider.seek_requested.connect(record)
	var position := func(ratio: float):
		return slider.get_global_transform_with_canvas() * (slider.size * Vector2(ratio, 0.5))
	_mouse(InputEventMouseButton.new(), position.call(0.2), true)
	_mouse(InputEventMouseMotion.new(), position.call(0.4), true)
	var active: bool = slider.dragging and requests.is_empty()
	match cause:
		"next": listen._step(1)
		"end": listen._end()
		"list":
			_marks.erase("1")
			listen.update_favorites()
		"focus": root.focus_exited.emit()
		"pause":
			paused = true
			paused = false
		"suspend": slider.notification(Node.NOTIFICATION_APPLICATION_PAUSED)
		"hide":
			slider.get_parent().hide()
			slider.get_parent().show()
		"no button": _mouse(InputEventMouseMotion.new(), position.call(0.6))
	_mouse(InputEventMouseMotion.new(), position.call(0.7), true)
	var up := InputEventMouseButton.new()
	up.canceled = cause == "cancel"
	_mouse(up, position.call(0.7))
	slider.seek_requested.disconnect(record)
	return active and not slider.dragging and requests.size() == (1 if cause == "complete" else 0)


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


func _page_focus(listen: Listen) -> bool:
	listen._begin(88)
	listen._choose(88)
	# Do not move focus back to playback after a newer choice.
	var newer := listen._list.mounted[88].star
	var expected_top := listen._scroll.scroll_vertical
	newer.grab_focus()
	var stream := listen._player.stream
	var requests := []
	listen.favorite_requested.connect(func(id): requests.append(id))
	for frame in 3:
		await process_frame
	if not newer.has_focus() or listen._scroll.scroll_vertical != expected_top:
		return false
	for favorite in [false, true]:
		listen._scroll.scroll_vertical = 0
		await process_frame
		var initial := listen._list.mounted[1]
		var button := initial.star if favorite else initial.play
		button.grab_focus()
		# A held accept must not activate a recycled row on release.
		_accept(true)
		var armed := button.button_pressed
		listen.step_page(1)
		_accept(false)
		if not armed:
			printerr("FAIL gamepad press was not received")
			return false
		for delta in [1, 1, -1, -1]:
			listen.step_page(delta)
		await process_frame
		var row := listen._list.focused_row()
		if row == null or not (row.star if favorite else row.play).has_focus() \
				or row.index <= 1 or (listen._mode == "music" and row.index != 11):
			return false
		var y := row.global_position.y - listen._scroll.global_position.y
		if y < -1 or y + row.size.y > listen._scroll.size.y + 1:
			return false
		if not requests.is_empty() or not listen._player.stream_paused or listen._player.stream != stream:
			return false
	# Remove a focused favorite far from the paused selection.
	var target := listen._list.focused_row().index
	var next: String = listen._rows[target + 1].id
	_marks.erase(listen._rows[target].id)
	listen.update_favorites()
	for frame in 3:
		await process_frame
	var focused := listen._list.focused_row()
	if focused == null or not focused.star.has_focus() or listen._rows[focused.index].id != next \
			or listen._player.stream != stream or not listen._player.stream_paused:
		return false
	for direction in [-1, 1]:
		for step in 30:
			listen.step_page(direction)
		await process_frame
		focused = listen._list.focused_row()
		var edge := 0 if direction < 0 else listen._rows.size() - 1
		if focused == null or not focused.star.has_focus() or not listen._list.mounted.has(edge):
			return false
	var last := listen._rows.size() - 1
	listen._list.mounted[last].star.grab_focus()
	_marks.erase(listen._rows[last].id)
	listen.update_favorites()
	for frame in 3:
		await process_frame
	focused = listen._list.focused_row()
	if focused == null or not focused.star.has_focus() or focused.index != last - 1 \
			or listen._player.stream != stream or not listen._player.stream_paused:
		return false
	var fallback := Button.new()
	listen.get_parent().add_child(fallback)
	fallback.grab_focus()
	listen.step_page(-1)
	await process_frame
	if not fallback.has_focus():
		return false
	var visible := listen._list._edges.bsearch(listen._scroll.scroll_vertical)
	listen._list.mounted[visible].star.grab_focus()
	_marks.clear()
	listen.update_favorites(fallback)
	await process_frame
	var restored := fallback.has_focus()
	fallback.free()
	return restored and listen._rows.is_empty()


func _accept(down: bool) -> void:
	var event := InputEventJoypadButton.new()
	event.button_index = JOY_BUTTON_A
	event.pressed = down
	root.push_input(event, true)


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
