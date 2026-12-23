extends SceneTree
## Diagnose the actual chart opened through either title. Never writes progress.

const DEMO_TITLE := "res://title.tscn"
const FORMAL_PLAYER := "res://formal/player.tscn"
const PAGES := {
	"common": "共通线", "asuka": "渡来明日香线", "kyo": "山科京线",
	"hiyoko": "玉泉日和子线", "naru": "凤鸣线", "ai": "香田亚衣线",
	"kobato": "羽田小鸠线", "misaki": "林田美咲线", "prelude": "前奏诗",
}

class CrossFixture extends RefCounted:
	func page_catalog() -> Array[Dictionary]:
		return [{"id": "common", "label": "共通线"}, {"id": "asuka", "label": "渡来明日香线"}]

	func current_page_id() -> String:
		return "common"

	func current_slot_id(page_id: String) -> String:
		return "qa-source" if page_id == "common" else ""

	func project_view(page_id: String) -> Dictionary:
		var on_origin := page_id == "common"
		var slot := "qa-source" if on_origin else "qa-target"
		var placed := {"slot_id": slot, "node_id": slot, "title": "临时定位核对",
			"column": 0, "row": 0, "locked": false, "visited": true}
		var crossing := [{"from_slot": "qa-source", "to_page": "asuka", "to_node": "qa-target"}] if on_origin else []
		return {"placements": [placed], "links": [], "cross_links": crossing, "primary_column": 0}

var _formal := false
var _adapter_only := false
var _failures: Array[String] = []
var _page_owner: Node
var _screen: Control
var _graph: Control


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var expected := OS.get_environment("SYS_UI_REVIEW_APPDATA").simplify_path().replace("\\", "/").trim_suffix("/") + "/"
	var actual := ProjectSettings.globalize_path("user://").simplify_path().replace("\\", "/")
	if expected.length() <= 3 or not actual.to_lower().begins_with(expected.to_lower()):
		printerr("QA requires an isolated user directory: ", actual)
		quit(2)
		return
	_adapter_only = OS.get_cmdline_user_args().has("--qa-formal-adapter")
	_formal = _adapter_only or OS.get_cmdline_user_args().has("--qa-formal")
	print("QA footprint: ", actual)
	Engine.max_fps = 100
	if _adapter_only:
		if not await _open_formal_adapter():
			_finish()
			return
	else:
		change_scene_to_file(FORMAL_PLAYER if _formal else DEMO_TITLE)
		await scene_changed
		if not await _open_title():
			_finish()
			return
	await _audit_nine_pages()
	if await _switch_page("common"):
		await _audit_gestures()
	if _adapter_only:
		await _audit_adapter_receipt()
	elif _formal:
		await _audit_fresh_prelude_offers()
	else:
		await _audit_fixture_cross_and_locate()
	_finish()


func _open_formal_adapter() -> bool:
	root.size = Vector2i(1920, 1080)
	root.content_scale_size = Vector2i(1280, 720)
	var bundled := load("res://formal/navigation.gd") as Script
	if not bundled:
		_check(false, "Formal navigation resource is unavailable")
		return false
	_page_owner = bundled.new()
	root.add_child(_page_owner)
	var data := ProjectSettings.globalize_path("res://../formal_data").simplify_path()
	var flow := data.path_join("流程图")
	var directory := flow.path_join("chapter-directory-r01.json")
	var loaded: bool = _page_owner.configure(flow, data, Callable(), null, directory)
	if not loaded or not _page_owner.begin_epoch("qa-final-logical"):
		_check(false, "Actual mounted formal chapter directory does not validate")
		return false
	_page_owner.bind_entry_availability(func(offer: Dictionary) -> bool: return offer.get("kind") == "prelude")
	_page_owner.open_flow("common")
	await process_frame
	_screen = _page_owner.get("_flow_screen")
	_graph = _find_graph(_screen) if _screen else null
	_check(_graph != null, "Final adapter graph is attached")
	var transform := _screen.get_global_transform_with_canvas()
	_check(is_equal_approx(transform.get_scale().y, 0.75) and root.content_scale_size == Vector2i(1280, 720),
		"Formal flow screen fits the logical fullscreen board at scale 0.75")
	print("QA formal adapter client ", root.size, ", logical ", root.content_scale_size,
		", chart scale ", transform.get_scale())
	return _graph != null


func _audit_adapter_receipt() -> void:
	if not await _switch_page("prelude"):
		return
	var placement := {}
	for item: Dictionary in _view("prelude").get("placements", []):
		if item.get("entry_id") == "prelude-native-row-0":
			placement = item
			break
	if placement.is_empty():
		_check(false, "Formal entry unavailable on logical screen")
		return
	_graph.focus_slot(placement.slot_id)
	await process_frame
	var click: Vector2 = _graph.get_global_transform_with_canvas() * _graph.slot_rect(placement.slot_id).get_center()
	await _click(click)
	_check(_has_confirmation(), "Logical fullscreen pointer reaches the chapter confirmation")
	var sent: Array[String] = []
	_page_owner.connect("entry_requested", func(entry: String) -> void: sent.append(entry))
	var accept: Control = _page_owner.get("_accept")
	var saved_camera: Dictionary = _graph.camera()
	await _click(_control_center(accept))
	await _click(_control_center(accept))
	_check(sent == ["prelude-native-row-0"], "An in-flight operation suppresses repeated confirmation")
	_page_owner.finish_restore(false)
	_check(_screen.visible and _graph.camera() == saved_camera and not _has_confirmation(),
		"Controlled failed receipt keeps the page and camera without a stale confirmation")
	await _click(click)
	await _click(_control_center(accept))
	_page_owner.finish_restore(true)
	_check(not _page_owner.visible and sent.size() == 2,
		"Controlled successful receipt closes the chart once")


func _open_title() -> bool:
	var host := current_scene
	var route := "Title/Card/Actions/Flow" if _formal else "Menu/Button3"
	var deadline := Time.get_ticks_msec() + 30000
	while Time.get_ticks_msec() < deadline:
		var found := host.get_node_or_null(route) as Control
		if found and found.is_visible_in_tree() and found.get("disabled") != true:
			await _click(_control_center(found))
			break
		await process_frame
	if _formal:
		_page_owner = host.get("_navigation")
		_screen = _page_owner.get("_flow_screen") if _page_owner else null
	else:
		_screen = host.get_node_or_null("SystemPanels/Flowchart") as Control
		_page_owner = _screen
	if _screen == null or not _screen.is_visible_in_tree():
		_check(false, "Cannot reach the chart from the actual title")
		return false
	_graph = _find_graph(_screen)
	if _graph == null:
		_check(false, "Visible graph control has no stable camera/slot_rect API")
		return false
	return true


func _audit_nine_pages() -> void:
	var prelude_entries: Array[String] = []
	var locked_counts := {}
	for page_id in PAGES:
		if not await _switch_page(page_id):
			continue
		var view: Dictionary = _view(page_id)
		var count := 0
		for slot: Dictionary in view.get("placements", []):
			if slot.get("locked", false):
				count += 1
				_check(String(slot.get("title", "")).is_empty(), page_id + " locked slot leaks a title")
				_check(not slot.get("can_jump", false) and not slot.get("preview_read", false), page_id + " locked slot acts as read")
			elif _formal and page_id == "prelude" and slot.has("entry_id"):
				prelude_entries.append(String(slot.entry_id))
				_check(not slot.get("preview_read", false), "Fresh Prelude entry never previews")
		locked_counts[page_id] = count
		_check(not view.get("placements", []).is_empty(), "Real visible projection for " + page_id)
	if _formal:
		_check(prelude_entries.size() == 6 and _unique(prelude_entries).size() == 6, "Fresh formal title exposes six distinct Prelude entries")
	print("QA pages locked counts ", locked_counts, ", formal Prelude entries ", prelude_entries)


func _audit_gestures() -> void:
	var before: Dictionary = _graph.camera()
	var center := _graph.size * Vector2(0.52, 0.51)
	var point := _graph.get_global_transform_with_canvas() * center
	await _wheel(point, MOUSE_BUTTON_WHEEL_DOWN, false)
	var samples: Array[float] = [float(_graph.camera().origin.y)]
	var deadline := Time.get_ticks_msec() + 420
	while Time.get_ticks_msec() < deadline:
		await process_frame
		var position: Vector2 = _graph.camera().origin
		if not is_equal_approx(samples.back(),position.y):
			samples.append(position.y)
	var scrolled: Dictionary = _graph.camera()
	_check(scrolled.zoom == before.zoom and scrolled.origin.y < before.origin.y and samples.size() >= 4,
		"Ordinary wheel vertically animates through intermediate positions at constant zoom")
	for index in 2:
		await _wheel(point, MOUSE_BUTTON_WHEEL_DOWN, false)
	await create_timer(0.28).timeout
	var interior: Dictionary = _graph.camera()
	var anchor_before: Vector2 = (center - interior.origin) / interior.zoom
	await _wheel(point, MOUSE_BUTTON_WHEEL_UP, true)
	await create_timer(0.25).timeout
	var zoomed: Dictionary = _graph.camera()
	var anchor_after: Vector2 = (center - zoomed.origin) / zoomed.zoom
	_check(float(zoomed.zoom) > float(interior.zoom), "Ctrl wheel increases zoom")
	_check(anchor_before.distance_to(anchor_after) < 1.5, "Ctrl wheel retains the graph coordinate under the cursor")
	print("QA common ordinary samples ", samples.size(), ", anchored delta ", anchor_before.distance_to(anchor_after),
		", zoom ", [interior.zoom,zoomed.zoom])

	await _move(point)
	await _mouse(point, MOUSE_BUTTON_LEFT, true)
	var end := point + Vector2(30, -67)
	await _move(end, MOUSE_BUTTON_MASK_LEFT)
	await _mouse(end, MOUSE_BUTTON_LEFT, false)
	var dragged: Dictionary = _graph.camera()
	_check(dragged.origin.y < zoomed.origin.y and not _has_confirmation(), "Actual drag moves the canvas without initiating a jump")

	var common_camera: Dictionary = _graph.camera()
	if await _switch_page("asuka") and await _switch_page("common"):
		var restored: Dictionary = _graph.camera()
		_check(restored.origin.distance_to(common_camera.origin) < 1.5 and is_equal_approx(restored.zoom, common_camera.zoom),
			"Each page retains its own camera")

	for event in 3:
		await _wheel(point, MOUSE_BUTTON_WHEEL_DOWN, false, 8000.0)
		await create_timer(0.25).timeout
		var down: Dictionary = _graph.camera()
		if event == 1:
			_graph.set_meta("qa_bottom_origin", down.origin)
		if event == 2:
			var same: Vector2 = _graph.get_meta("qa_bottom_origin")
			_check(down.origin.distance_to(same) < 1.5, "Long graph clamps at its bottom boundary")
	for event in 2:
		await _wheel(point, MOUSE_BUTTON_WHEEL_UP, false, 8000.0)
		await create_timer(0.25).timeout
		var up: Dictionary = _graph.camera()
		if event == 0:
			_graph.set_meta("qa_top_origin", up.origin)
		if event == 1:
			var same: Vector2 = _graph.get_meta("qa_top_origin")
			_check(up.origin.distance_to(same) < 1.5 and up.origin.y > common_camera.origin.y, "Long graph clamps at its top boundary")


func _switch_page(page_id: String) -> bool:
	var button := _find_page_button(_screen, page_id, PAGES[page_id])
	if button == null:
		_check(false, "Missing clickable page " + page_id)
		return false
	await _click(_control_center(button))
	await process_frame
	if _screen.has_method("active_page_id"):
		var seen: String = _screen.active_page_id()
		_check(seen == page_id, "Real click selects " + page_id)
		return seen == page_id
	var active: Variant = _page_owner.get("_page_id")
	if active != null and not String(active).is_empty():
		_check(active == page_id, "Real click selects " + page_id)
		return active == page_id
	var candidate: Variant = _screen.get("_page_id")
	if candidate != null:
		_check(candidate == page_id, "Real click selects " + page_id)
		return candidate == page_id
	return true


func _view(id: String) -> Dictionary:
	if _page_owner.has_method("project_view"):
		return _page_owner.project_view(id)
	var model: Object = _screen.get("_provider")
	if model and model.has_method("project_view"):
		return model.project_view(id)
	return {}


func _find_graph(node: Node) -> Control:
	if node is Control and node.is_visible_in_tree() and node.has_method("camera") and node.has_method("slot_rect"):
		return node
	for child in node.get_children():
		var found := _find_graph(child)
		if found:
			return found
	return null


func _find_page_button(node: Node, id: String, label: String) -> Control:
	if node is BaseButton and node.is_visible_in_tree():
		if str(node.name) in [id, "Route_" + id, "Page_" + id, "Page" + id] or node.get_meta("page_id", "") == id:
			return node
		if node is Button and node.text == label:
			return node
	for child in node.get_children():
		var found := _find_page_button(child, id, label)
		if found:
			return found
	return null


func _unique(values: Array[String]) -> Dictionary:
	var unique := {}
	for value in values:
		unique[value] = true
	return unique


func _has_confirmation() -> bool:
	return _page_owner.has_method("has_confirmation") and _page_owner.has_confirmation()


func _control_center(node: Control) -> Vector2:
	return node.get_global_transform_with_canvas() * (node.size * 0.5)


func _click(point: Vector2) -> void:
	await _move(point)
	await _mouse(point, MOUSE_BUTTON_LEFT, true)
	await _mouse(point, MOUSE_BUTTON_LEFT, false)


func _move(point: Vector2, mask := 0) -> void:
	var event := InputEventMouseMotion.new()
	var input_at := root.get_final_transform() * point if _adapter_only else point
	event.position = input_at
	event.global_position = input_at
	event.button_mask = mask
	root.push_input(event, not _adapter_only)
	await process_frame


func _mouse(point: Vector2, button: MouseButton, down: bool, ctrl := false, factor := 1.0) -> void:
	var event := InputEventMouseButton.new()
	var input_at := root.get_final_transform() * point if _adapter_only else point
	event.position = input_at
	event.global_position = input_at
	event.button_index = button
	event.pressed = down
	event.ctrl_pressed = ctrl
	event.factor = factor
	if button == MOUSE_BUTTON_LEFT and down:
		event.button_mask = MOUSE_BUTTON_MASK_LEFT
	root.push_input(event, not _adapter_only)
	await process_frame


func _wheel(point: Vector2, direction: MouseButton, ctrl: bool, factor := 1.0) -> void:
	await _move(point)
	await _mouse(point, direction, true, ctrl, factor)
	await _mouse(point, direction, false, ctrl, factor)


func _check(condition: bool, message: String) -> void:
	if not condition:
		_failures.append(message)
		printerr("FAIL " + message)


func _finish() -> void:
	print("QA failure count ", _failures.size())
	quit(0 if _failures.is_empty() else 1)
func _audit_fresh_prelude_offers() -> void:
	if not await _switch_page("prelude"):
		return
	var view: Dictionary = _view("prelude")
	var accepts := 0
	var before: Dictionary = current_scene.current_state()
	for item: Dictionary in view.get("placements", []):
		if not String(item.get("entry_id", "")).begins_with("prelude"):
			continue
		_graph.focus_slot(item.slot_id)
		await process_frame
		var hit: Vector2 = _graph.get_global_transform_with_canvas() * _graph.slot_rect(item.slot_id).get_center()
		await _move(hit)
		var preview: Control = _page_owner.get("_preview")
		if is_instance_valid(preview):
			var lock: Control = preview.get("_locked")
			_check(preview.visible and is_instance_valid(lock) and lock.visible and preview.get("_stage") == null,
				"Fresh Prelude hover is a lock-only visual for " + String(item.entry_id))
		var camera: Dictionary = _graph.camera()
		await _click(hit)
		_check(_has_confirmation(), "Actual click opens confirmation for " + String(item.entry_id))
		if _has_confirmation():
			accepts += 1
			await _key(KEY_ESCAPE)
			_check(not _has_confirmation() and _screen.visible and _graph.camera() == camera
				and current_scene.current_state().get("reference") == before.get("reference"),
				"Escape cancels and keeps the same camera and player state")
	_check(accepts == 6, "All six fresh Prelude entries were reached through clicked confirmations")
	print("QA fresh Prelude confirmation count ", accepts)


func _audit_fixture_cross_and_locate() -> void:
	var provider: Object = _screen.get("_provider")
	if not provider:
		_check(false, "Cannot read the fixture projection for cross and locate")
		return
	var crossed := false
	for page_id in PAGES:
		var projection := _view(page_id)
		var links: Array = projection.get("cross_links", [])
		if links.is_empty() or not await _switch_page(page_id):
			continue
		var edge: Dictionary = links[0]
		_graph.focus_slot(edge.from_slot)
		await process_frame
		var rectangle: Rect2 = _graph.slot_rect(edge.from_slot)
		var scale: float = _graph.camera().zoom
		var point: Vector2 = _graph.get_global_transform_with_canvas() * (rectangle.end - Vector2(21.5, 18) * scale)
		await _click(point)
		var active: String = _screen.active_page_id()
		_check(active == edge.to_page, "Fixture cross arrow switches to its projected page")
		crossed = active == edge.to_page
		print("QA demonstrated cross ", page_id, " -> ", active, " target ", edge.to_node)
		break
	if not crossed:
		print("QA the shipped demo has no traversed cross edge to click; checking a separate two-page UI fixture")
	var locate := _screen.find_child("LocateCurrentButton", true, false) as Control
	var current_page: String = provider.current_page_id()
	var current_slot: String = provider.current_slot_id(current_page)
	if locate and not current_slot.is_empty():
		var other := "asuka" if current_page != "asuka" else "common"
		await _switch_page(other)
		await _click(_control_center(locate))
		var rect: Rect2 = _graph.slot_rect(current_slot)
		_check(_screen.active_page_id() == current_page and Rect2(Vector2.ZERO,_graph.size).intersects(rect),
			"Locate returns to the current page and brings the card into view")
	else:
		_check(false, "Cannot reach the demo Locate Current button")
	if not crossed:
		await _audit_controlled_cross()


func _audit_controlled_cross() -> void:
	_screen.set_flow_data(CrossFixture.new())
	_screen.open_flow("common")
	await process_frame
	var rectangle: Rect2 = _graph.slot_rect("qa-source")
	var scale: float = _graph.camera().zoom
	var point: Vector2 = _graph.get_global_transform_with_canvas() * (rectangle.end - Vector2(21.5, 18) * scale)
	await _click(point)
	_check(_screen.active_page_id() == "asuka" and Rect2(Vector2.ZERO, _graph.size).intersects(_graph.slot_rect("qa-target")),
		"Controlled cross arrow hits the separate route and positions its target")
	print("QA controlled cross destination ", _screen.active_page_id())


func _key(code: Key) -> void:
	for down: bool in [true, false]:
		var event := InputEventKey.new()
		event.keycode = code
		event.physical_keycode = code
		event.pressed = down
		root.push_input(event, true)
		await process_frame
