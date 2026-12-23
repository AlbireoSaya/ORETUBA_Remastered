extends SceneTree
## Exercises the qualified title chart through actual Viewport events.

const PLAYER := "res://formal/player.tscn"
const STORAGE := preload("res://formal/player_storage.gd")
const PROGRESS := preload("res://formal/flow_product_progress.gd")
const AFTER := "OTA:11_1a"
const NP := "NP:np-v101-bgi1539:data01100.arc:a01_a0"

var _host: Node
var _navigation: Control
var _screen: Control
var _graph: Control
var _failures := 0
var _entry_launches := 0
var _restorations := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var private_root := OS.get_environment("FLOW_QA_PRIVATE_APPDATA").simplify_path().replace("\\", "/").trim_suffix("/") + "/"
	var actual := ProjectSettings.globalize_path("user://").simplify_path().replace("\\", "/")
	if private_root.length() < 10 or not actual.to_lower().begins_with(private_root.to_lower()):
		printerr("Refusing to use a nonisolated player directory ", actual)
		quit(2)
		return
	var disk: Dictionary = STORAGE.read_profile("profile").get("payload", {})
	if not _check(PROGRESS.has_return("asuka", disk.get("progress", {})), "Saved Asuka qualification is present"):
		_finish()
		return
	Engine.max_fps = 75
	root.size = Vector2i(1280, 960)
	change_scene_to_file(PLAYER)
	await scene_changed
	_host = current_scene
	var flow := await _await_title_flow()
	if not _check(flow != null, "Formal title chart is available"):
		_finish()
		return
	var session: Object = _host.get("_session")
	if not _check(PROGRESS.has_return("asuka", session.profile()), "Cold boot loaded Asuka's Good End"):
		_finish()
		return
	await _click(_center(flow))
	_navigation = _host.get("_navigation")
	_screen = _navigation.get("_flow_screen")
	if not _check(_screen != null and _screen.is_visible_in_tree(), "The actual title button opens the combined chart"):
		_finish()
		return
	_graph = _screen.get_node("Graph")
	_navigation.entry_requested.connect(func(_entry_id: String) -> void: _entry_launches += 1)
	_navigation.restore_requested.connect(func(_bookmark: Dictionary, _voice: bool) -> void: _restorations += 1)
	var before := _snapshot()

	await _switch_page("asuka")
	var asuka: Dictionary = _navigation.project_view("asuka")
	var a := _slot(asuka, AFTER)
	var b := _slot(asuka, NP)
	print("QUALIFIED ENTRY A ", a)
	print("QUALIFIED ENTRY B ", b)
	if _check(_enterable_unread(a) and _enterable_unread(b), "AfterStory and NP are distinct eligible but unread entries"):
		_check(a.row == b.row and a.column != b.column and a.entry_id != b.entry_id, "AfterStory and NP are peers on the same row")
		await _cancel_entry(a)
		await _cancel_entry(b)

	var cross := _find_cross()
	if _check(not cross.is_empty(), "The loaded history contains a real cross-page badge"):
		await _use_cross(cross)

	_check(_snapshot() == before, "Neither confirmation cancellation nor cross-page browsing changed story, profile, or read state")
	_check(not _host.get("_playing") and _entry_launches == 0 and _restorations == 0,
		"No gameplay entry or bookmark restore was submitted")
	_finish()


func _cancel_entry(slot: Dictionary) -> void:
	_graph.focus_slot(slot.slot_id)
	await process_frame
	var rect: Rect2 = _graph.slot_rect(slot.slot_id)
	if not _check(Rect2(Vector2.ZERO, _graph.size).has_point(rect.get_center()), "Can reach entry hitbox " + slot.node_id):
		return
	await _click(_center_on(_graph, rect.get_center()))
	_check(_navigation.has_confirmation() and _navigation.get("_pending_entry") == slot.entry_id,
		"Click asks the matching entry confirmation " + slot.node_id)
	var cancel := _navigation.get_node("Confirm/Card/Cancel") as Button
	if _check(cancel != null and cancel.is_visible_in_tree(), "Visible No button cancels the entry"):
		await _click(_center(cancel))
	_check(not _navigation.has_confirmation() and _navigation.get("_pending_entry").is_empty(),
		"Only the confirmation closes for " + slot.node_id)
	_check(_screen.active_page_id() == "asuka" and _enterable_unread(_slot(_navigation.project_view("asuka"), slot.node_id)),
		"The canceled entry is still eligible and unread")


func _find_cross() -> Dictionary:
	for page: Dictionary in _navigation.page_catalog():
		var view: Dictionary = _navigation.project_view(page.id)
		for edge: Dictionary in view.get("cross_links", []):
			if edge.to_page != page.id:
				var result := edge.duplicate()
				result["source_page"] = page.id
				return result
	return {}


func _use_cross(edge: Dictionary) -> void:
	await _switch_page(edge.source_page)
	var source_slot: String = edge.from_slot
	_graph.focus_slot(source_slot)
	await process_frame
	var boxes: Dictionary = _graph.get("_slots")
	var markers: Array = _graph.get("_cross_links").get(source_slot, [])
	var index: int = markers.find({"to_page": edge.to_page, "to_node": edge.to_node})
	if not _check(boxes.has(source_slot) and index >= 0, "An actual badge maps to the projected transition"):
		return
	var local: Rect2 = _graph.call("_badge_rect", boxes[source_slot]["rect"], index)
	var camera: Dictionary = _graph.camera()
	var target: Vector2 = camera.origin + local.get_center() * float(camera.zoom)
	if not _check(Rect2(Vector2.ZERO, _graph.size).has_point(target), "Cross-page badge is in the graph viewport"):
		return
	print("CROSS CLICK ", edge.source_page, " -> ", edge.to_page, " ", edge.to_node, " at ", target)
	await _click(_center_on(_graph, target))
	_check(_screen.active_page_id() == edge.to_page and not _navigation.has_confirmation(),
		"The badge changed the chart page without a story prompt")
	var projected := _slot(_navigation.project_view(edge.to_page), edge.to_node)
	var target_rect: Rect2 = _graph.slot_rect(projected.get("slot_id", ""))
	_check(projected.get("preview_read", false) and Rect2(Vector2.ZERO, _graph.size).has_point(target_rect.get_center()),
		"The destination camera focuses the existing read node")


func _snapshot() -> Dictionary:
	var result := {"story": _host.current_state(), "profile": _host.get("_session").profile(),
		"read_lines": _navigation.history_size(), "pages": {}}
	for page: Dictionary in _navigation.page_catalog():
		var read := []
		var eligible := []
		var view: Dictionary = _navigation.project_view(page.id)
		for item: Dictionary in view.get("placements", []):
			if item.get("preview_read", false):
				read.append(item.node_id)
			if item.has("entry_id"):
				eligible.append(item.node_id)
		var ordered := [read, eligible, view.get("links", []), view.get("cross_links", [])]
		result.pages[page.id] = ordered
	return result


func _slot(projection: Dictionary, node_id: String) -> Dictionary:
	for item: Dictionary in projection.get("placements", []):
		if item.get("node_id", "") == node_id:
			return item
	return {}


func _enterable_unread(item: Dictionary) -> bool:
	return not item.get("locked", true) and item.has("entry_id") 		and not item.get("preview_read", true) and not item.get("can_jump", true)


func _switch_page(id: String) -> void:
	if _screen.active_page_id() == id:
		return
	var route := _screen.find_child("Route_" + id, true, false) as Button
	if _check(route != null and route.is_visible_in_tree() and not route.disabled, "Can click route " + id):
		await _click(_center(route))
	_check(_screen.active_page_id() == id, "The route tab opened " + id)


func _await_title_flow() -> Button:
	var deadline := Time.get_ticks_msec() + 30000
	while Time.get_ticks_msec() < deadline:
		var button := _host.get_node_or_null("Title/Card/Actions/Flow") as Button
		if button and button.is_visible_in_tree() and not button.disabled:
			# Container minimum sizes settle on the following layout frame.
			await process_frame
			await process_frame
			return button
		await process_frame
	return null


func _center_on(view: Control, local: Vector2) -> Vector2:
	return view.get_global_transform_with_canvas() * local


func _center(view: Control) -> Vector2:
	return _center_on(view, view.size * 0.5)


func _click(point: Vector2) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	root.push_input(motion, true)
	var press := InputEventMouseButton.new()
	press.button_index = MOUSE_BUTTON_LEFT
	press.position = point
	press.global_position = point
	press.pressed = true
	press.button_mask = MOUSE_BUTTON_MASK_LEFT
	root.push_input(press, true)
	await process_frame
	var release := press.duplicate() as InputEventMouseButton
	release.pressed = false
	release.button_mask = 0
	root.push_input(release, true)
	await process_frame


func _check(condition: bool, message: String) -> bool:
	if not condition:
		_failures += 1
		printerr("FAIL: ", message)
	return condition


func _finish() -> void:
	if _failures == 0:
		print("PASS qualified chart: parallel independent entries, separate cancellations, actual cross-page browse, unchanged progress/history")
	quit(1 if _failures else 0)
