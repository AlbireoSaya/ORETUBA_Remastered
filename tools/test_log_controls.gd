extends SceneTree
## Drive actual controls with viewport events. No profile or audio is used.
const SpeechLog := preload("res://formal/ui/speech_log.tscn")


class FakeHub:
	var _history_from_gallery := false
	var favorites := {}
	var mode := ""
	var fail_write := false
	var retry: Callable
	var selected := false
	var changes := 0
	var ui:
		get: return self
	var actions:
		get: return self
	var _progress_favorites:
		get: return self

	func wheel_scale() -> float: return 1.0
	func _favorite_key() -> String: return "same"
	func _show_feedback(_text, _flag, _card) -> void: pass
	func storage_feedback(_text) -> void: pass
	func set_selection(active, _mode) -> void: selected = active
	func favorite_failure(_key, update) -> void: retry = update

	func toggle(key: String) -> bool:
		if fail_write:
			return false
		changes += 1
		if favorites.has(key):
			favorites.erase(key)
		else:
			favorites[key] = true
		return true


var _hub := FakeHub.new()
var _log := SpeechLog.instantiate()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.add_child(_log)
	_log.hub = _hub
	_log.open_history(36, func(i: int) -> Dictionary:
		return {"id": str(i), "text": "sample", "favorite_key": "same" if i in [5, 7] else "key" + str(i)})
	for frame in 10:
		await process_frame
	var ok := await _click_clipped() and await _refresh() and await _retry()
	_log.free()
	print("Favorite click, focus, duplicate visits, retry and filtering ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _star(index: int) -> Button:
	return _log._window[index].row.get_node("Favorite")


func _mouse(event: InputEventMouse, point: Vector2, down := false) -> void:
	event.position = point
	event.global_position = point
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
	if event is InputEventMouseButton:
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
	root.push_input(event, true)


func _click_clipped() -> bool:
	var row: Control = _log._window[5].row
	var star := _star(5)
	_log._set_offset(row.position.y + 40.0)
	await process_frame
	var offset: float = _log._target_offset
	var point := star.get_global_transform_with_canvas() * (star.size / 2.0)
	_mouse(InputEventMouseMotion.new(), point)
	_mouse(InputEventMouseButton.new(), point, true)
	await process_frame
	var stable: bool = star.has_focus() and star.button_pressed and _log._target_offset == offset
	point.y += 1.0
	_mouse(InputEventMouseMotion.new(), point, true)
	_mouse(InputEventMouseButton.new(), point)
	await process_frame
	return stable and _hub.changes == 1 and _hub.selected and star.tooltip_text == "取消收藏" \
		and _star(7).accessibility_name == star.tooltip_text and _star(8).tooltip_text == "收藏台词"


func _refresh() -> bool:
	# Keyboard focus should still reveal the complete row.
	_star(7).grab_focus()
	_star(5).grab_focus()
	await process_frame
	if _log._target_offset != _log._window[5].row.position.y:
		return false
	# Rebuild before a deferred focus event from the old window arrives.
	_star(7).grab_focus()
	_log._filter_favorites(false)
	var end: float = _log._target_offset
	for frame in 10:
		await process_frame
	return _log._target_offset == end and _star(5).tooltip_text == "取消收藏"


func _retry() -> bool:
	_hub.fail_write = true
	_star(7).pressed.emit()
	if not _hub.retry.is_valid() or not _hub.selected or _star(5).tooltip_text != "取消收藏":
		return false
	_log._filter_favorites(true)
	for frame in 3:
		await process_frame
	if _log._matched != PackedInt32Array([5, 7]):
		return false
	_hub.fail_write = false
	if not _hub.toggle("same"):
		return false
	_hub.retry.call()
	for frame in 3:
		await process_frame
	return _hub.changes == 2 and not _hub.selected and _log.total == 0 and _log._window.is_empty()
