extends SceneTree

const FlowScreen = preload("res://flowchart/flow_screen.gd")
const EVIDENCE := "res://test_evidence/flow-screen-r01"

class DeferredProjection extends RefCounted:
	var configured := false
	var generation := 0

	func page_catalog() -> Array:
		return [{"id": "prelude", "label": "前奏诗"}] if configured else []

	func project_view(_page: String) -> Dictionary:
		generation += 1
		return {"placements": []}

	func current_page_id() -> String:
		return ""

	func current_slot_id(_page: String) -> String:
		return ""

var _flow: Control
var _graph: Control
var _failed := false
var _closed := 0
var _audio: Array[String] = []
var _pages: Array[String] = []


func _initialize() -> void:
	_test.call_deferred()


func _test() -> void:
	root.size = Vector2i(1280, 960)
	if _captures_enabled():
		root.set_flag(Window.FLAG_NO_FOCUS, true)
	_flow = FlowScreen.new()
	root.add_child(_flow)
	_graph = _flow.get_node("Graph")
	_flow.closed.connect(func() -> void: _closed += 1)
	_flow.hover_requested.connect(func() -> void: _audio.append("hover"))
	_flow.down_requested.connect(func() -> void: _audio.append("down"))
	_flow.active_page_changed.connect(func(id: String) -> void: _pages.append(id))
	_check(not _flow.is_open(), "The frame waits for the caller to open it")
	_flow.open_flow()
	await process_frame
	_check(_flow.is_open() and _flow.active_page_id() == "prelude", "First open shows the demo's current route")
	_check(_flow.get_node("Routes").get_child_count() == 9, "All nine routes are selectable")
	_check(_button("Routes/Route_prelude").button_pressed, "The active route has persistent selection")
	var initial_camera := _camera()
	var current: Rect2 = _graph.slot_rect("prelude-037")
	var viewport := Rect2(Vector2.ZERO, _graph.size)
	_check(current.has_area() and viewport.encloses(current), "Initial excerpt includes the current chapter")
	for slot_id in ["prelude-032", "prelude-033", "prelude-034", "prelude-035", "prelude-036"]:
		var card: Rect2 = _graph.slot_rect(slot_id)
		_check(card.has_area() and viewport.encloses(card), "Initial excerpt includes the full card " + slot_id)
	await _capture("prelude")

	var common := _center("Routes/Route_common")
	_audio.clear()
	_pointer(common)
	_check(_audio == ["hover"], "Route hover emits once")
	await _capture("route-hover")
	_mouse(common, true)
	_check(_audio == ["hover", "down"] and _flow.active_page_id() == "prelude", "Route waits for release and emits down once")
	await _capture("route-pressed")
	_mouse(common, false)
	await process_frame
	_check(_audio == ["hover", "down"] and _flow.active_page_id() == "common", "Release selects once and stays silent")
	var common_start := _camera()
	_wheel(Vector2(510, 465), MOUSE_BUTTON_WHEEL_DOWN, false)
	await _settle()
	_check(_camera() != common_start, "Wheel moves the long common route")
	var zoom_before := float(_camera().get("zoom", 1.0))
	_wheel(Vector2(510, 465), MOUSE_BUTTON_WHEEL_UP, true)
	await _settle()
	var common_saved := _camera()
	_check(float(common_saved.get("zoom", 1.0)) > zoom_before, "Ctrl+wheel changes graph zoom")
	_check((_flow.get_node("ZoomValue") as Label).text == "%d%%" % roundi(float(common_saved.zoom) * 100.0),
		"Footer percentage follows the graph")

	var asuka := _center("Routes/Route_asuka")
	_pointer(asuka)
	_mouse(asuka, true)
	_pointer(Vector2(1009, 751), true)
	_pointer(asuka, true)
	_mouse(asuka, false)
	_check(_flow.active_page_id() == "common", "Dragging outside and returning cancels a route click")
	_click(asuka)
	await process_frame
	_check(_flow.active_page_id() == "asuka", "A personal route opens from its final portrait card")
	_check((_button("Routes/Route_asuka").get_child(0) as Panel).visible, "Portrait route shows the selected outline")
	var old_zoom := float(_camera().get("zoom", 1.0))
	_click(_center("ZoomOutButton"))
	await _settle()
	_check(float(_camera().get("zoom", 1.0)) < old_zoom, "Footer minus changes graph zoom")
	await _capture("asuka-selected")
	_click(common)
	await process_frame
	_check(_camera() == common_saved, "Returning to a page exactly restores zoom and origin")
	_flow.refresh_page()
	await process_frame
	_check(_camera() == common_saved, "Refreshing a projection preserves its camera")

	_click(_center("LocateCurrentButton"))
	await _settle()
	_check(_flow.active_page_id() == "prelude", "Locate returns to the current route")
	var located: Rect2 = _graph.slot_rect("prelude-037")
	_check(Rect2(Vector2.ZERO, _graph.size).encloses(located), "Locate places the current card in the graph")
	_click(common)
	_click(_center("ReturnButton"))
	_check(not _flow.is_open() and _closed == 1, "The footer return closes and sends one signal")
	_flow.open_flow()
	await process_frame
	_check(_flow.active_page_id() == "common" and _camera() == common_saved, "Reopening restores the last page and camera")
	_flow.close()
	_check(not _flow.is_open() and _closed == 1, "Parent close is quiet")
	_check(_pages == ["prelude", "common", "asuka", "common", "prelude", "common"], "Exactly one route event per change")
	_check(not initial_camera.is_empty(), "The graph exposed the initial camera")
	_test_provider_refresh()
	if not _failed:
		print("PASS flow screen: routes, three states, two feedback events, full initial fork, scrolling, zoom, camera memory, locate, close, and provider refresh")
	quit(1 if _failed else 0)


func _test_provider_refresh() -> void:
	var provider := DeferredProjection.new()
	var deferred := FlowScreen.new()
	deferred.set_flow_data(provider)
	root.add_child(deferred)
	deferred.open_flow()
	_check(not deferred.is_open(), "A provider without its catalogue does not open a blank modal")
	provider.configured = true
	deferred.set_flow_data(provider)
	deferred.open_flow()
	_check(deferred.is_open() and provider.generation == 1, "Configuring the same provider initializes its catalogue")
	deferred.close()
	deferred.open_flow()
	_check(provider.generation == 2, "Reopening fetches a fresh projection even on the same page")
	deferred.free()


func _camera() -> Dictionary:
	return _graph.camera().duplicate()


func _button(path: String) -> Button:
	return _flow.get_node(path) as Button


func _center(path: String) -> Vector2:
	return _button(path).get_global_rect().get_center()


func _pointer(location: Vector2, held := false) -> void:
	var event := InputEventMouseMotion.new()
	event.position = location
	event.global_position = location
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if held else 0
	root.push_input(event, true)


func _mouse(location: Vector2, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = location
	event.global_position = location
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = pressed
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
	root.push_input(event, true)


func _click(location: Vector2) -> void:
	_pointer(location)
	_mouse(location, true)
	_mouse(location, false)


func _wheel(location: Vector2, direction: MouseButton, control: bool) -> void:
	_pointer(location)
	for pressed: bool in [true, false]:
		var event := InputEventMouseButton.new()
		event.position = location
		event.global_position = location
		event.button_index = direction
		event.ctrl_pressed = control
		event.pressed = pressed
		event.factor = 1.0
		root.push_input(event, true)


func _settle() -> void:
	await create_timer(0.24).timeout


func _captures_enabled() -> bool:
	return OS.get_cmdline_user_args().has("--capture")


func _capture(suffix: String) -> void:
	if not _captures_enabled():
		return
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var frame := root.get_texture().get_image()
	DirAccess.make_dir_recursive_absolute(EVIDENCE)
	_check(frame.get_size() == Vector2i(1280, 960), "The captured image has the design size")
	_check(frame.save_png(EVIDENCE.path_join("%s.png" % suffix)) == OK, "Capture " + suffix)


func _check(condition: bool, detail: String) -> void:
	if not condition:
		_failed = true
		printerr("FAIL flow screen: ", detail)
