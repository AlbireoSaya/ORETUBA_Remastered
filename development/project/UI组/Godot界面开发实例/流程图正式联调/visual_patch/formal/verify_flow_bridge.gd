extends SceneTree

const Navigation := preload("res://formal/navigation.gd")
const DataPaths := preload("res://formal/data_paths.gd")
const PICTURE_ID := "Prelude:p01_01a.sob"

var _panel: Navigation
var _messages: Array[String] = []
var _entries: Array[String] = []
var _enabled := true
var _closed_count := 0


func _initialize() -> void:
	_verify.call_deferred()


func _verify() -> void:
	root.size = Vector2i(1280, 960)
	root.content_scale_size = Vector2i(1280, 960)
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	var flow_dir := DataPaths.flow_dir()
	_panel = Navigation.new()
	root.add_child(_panel)
	_panel.closed.connect(func() -> void: _closed_count += 1)
	_panel.entry_requested.connect(func(id: String) -> void: _entries.append(id))
	if not _panel.configure(flow_dir, DataPaths.root(), Callable(), null, flow_dir.path_join("chapter-directory-r01.json")):
		_fail("Nine-page catalog")
		return
	_panel.bind_entry_availability(func(entry: Dictionary) -> bool: return _enabled and entry.get("kind") == "prelude")
	if not _panel.begin_epoch("flow-overlay-self-check"):
		_fail("Navigation epoch")
		return
	_panel.open_flow("prelude")
	await process_frame
	_check(_panel.visible and _panel._flow_screen.active_page_id() == "prelude", "Flow opened on native Prelude page")
	_check(_panel._flow_screen.get_node("Routes").get_child_count() == 9, "All nine route buttons are mounted")
	var prelude: Dictionary = _panel.project_view("prelude")
	var playable: Array = prelude.placements.filter(func(slot: Dictionary) -> bool: return not slot.locked)
	_check(playable.size() == 6 and playable.all(func(slot: Dictionary) -> bool: return not slot.has("choice_state")),
		"All six independently playable entries are visible without branch marks")
	_check(_panel._graph._slots.size() == playable.size() + prelude.frontier_slot_ids.size()
		and prelude.placements.size() > _panel._graph._slots.size(),
		"Chapter cards stop at the locked frontier of playable entries")
	var entry := _prelude_slot()
	if entry.is_empty():
		_fail("Native Prelude 1 entry")
		return
	_panel._graph.focus_slot(entry.slot_id)
	await process_frame
	var card := _global_card(entry.slot_id)
	await _move(card)
	_check(_panel._preview.visible, "Unread open node produces lock preview")
	_check(not _panel._preview.get_node("Scene").visible and _panel._preview.get_node("Locked").visible,
		"Unread preview presents only lock")
	_check(_panel._graph.get_global_rect().encloses(_panel._preview.get_global_rect()),
		"Preview stays inside the graph")
	await _click(card)
	_check(_panel.has_confirmation() and not _panel._preview.visible, "Node click opens confirmation and frees preview")
	var before: Dictionary = _panel._graph.camera()
	await _wheel(card)
	_check(_panel._graph.camera() == before, "Confirmation scrim prevents wheel passing through")
	await _click(_center(_panel._accept))
	_check(_entries == ["prelude-native-row-0"] and _panel._accept.disabled and _panel._cancel.disabled,
		"One real click requests the authentic Prelude entry and freezes confirmation")
	await _click(_center(_panel._accept))
	await _click(_center(_panel._flow_screen.get_node("ReturnButton")))
	_check(_entries.size() == 1 and _closed_count == 0 and _panel.visible, "Pending restore accepts neither duplicate requests nor click-through")
	_panel.finish_restore(false)
	_check(_panel.visible and not _panel.has_confirmation() and _panel._flow_notice.visible,
		"Failed restore remains on the chart with a status message")
	_check(_panel._graph.camera() == before, "Failed restore preserves camera")
	await _click(card)
	await _click(_center(_panel._cancel))
	_check(_panel.visible and not _panel.has_confirmation() and _entries.size() == 1,
		"Cancel keeps the chart open and issues no new entry")
	await _click(card)
	await _click(_center(_panel._accept))
	_panel.finish_restore(true)
	_check(not _panel.visible and _closed_count == 1 and _entries.size() == 2,
		"Successful restore closes once after the receipt")

	_enabled = false
	_panel.open_flow("prelude")
	await process_frame
	_check(_prelude_slot().is_empty(), "Reopened active page queries availability again")
	_check(_panel._graph._slots.is_empty() and _panel._graph.camera().origin == Vector2.ZERO,
		"An empty route leaves no locked cards or scroll offset")
	_panel.close()

	root.content_scale_size = Vector2i(1280, 720)
	root.size = Vector2i(1920, 1080)
	_enabled = true
	_panel.open_flow("prelude")
	await process_frame
	await process_frame
	var sheet: Rect2 = _panel._flow_screen.get_global_rect()
	_check(root.get_visible_rect().encloses(sheet), "1280 by 960 chart fits the fullscreen 1280 by 720 logical viewport")
	entry = _prelude_slot()
	await _click(_global_card(entry.slot_id))
	_check(_panel.has_confirmation(), "Fullscreen transformed card receives its logical click")
	await _click(_center(_panel._cancel))
	_check(not _panel.has_confirmation(), "Fullscreen centered dialog preserves pointer hit area")
	_panel.close()
	_panel.open_log()
	_check(_panel.get_node("Card/Log").is_visible_in_tree() and not _panel._flow_screen.is_visible_in_tree(),
		"Log still uses its original view")
	await create_timer(0.5).timeout
	_finish()


func _prelude_slot() -> Dictionary:
	for slot: Dictionary in _panel.project_view("prelude").get("placements", []):
		if slot.get("node_id") == PICTURE_ID:
			return slot
	return {}


func _global_card(id: String) -> Vector2:
	var graph := _panel._graph
	return graph.get_global_transform_with_canvas() * graph.slot_rect(id).get_center()


func _center(control: Control) -> Vector2:
	return control.get_global_transform_with_canvas() * (control.size * 0.5)


func _move(point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = point
	event.global_position = point
	root.push_input(event, true)
	await process_frame


func _click(point: Vector2) -> void:
	await _move(point)
	for pressed in [true, false]:
		var event := InputEventMouseButton.new()
		event.position = point
		event.global_position = point
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = pressed
		root.push_input(event, true)
		await process_frame


func _wheel(point: Vector2) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = MOUSE_BUTTON_WHEEL_DOWN
	event.pressed = true
	root.push_input(event, true)
	event = event.duplicate()
	event.pressed = false
	root.push_input(event, true)
	await create_timer(0.32).timeout


func _check(ok: bool, condition: String) -> void:
	if not ok:
		_messages.append(condition)
	print("FLOW-BRIDGE %s %s" % ["PASS" if ok else "FAIL", condition])


func _fail(condition: String) -> void:
	_check(false, condition)
	_finish()


func _finish() -> void:
	print("FLOW-BRIDGE ", {"requests": _entries, "closed_count": _closed_count, "failed": _messages})
	root.remove_child(_panel)
	_panel.free()
	_panel = null
	quit(0 if _messages.is_empty() else 1)
