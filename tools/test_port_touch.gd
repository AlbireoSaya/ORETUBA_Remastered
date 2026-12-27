extends SceneTree
## No physical input or media required. Test the production touch route with a
## real GUI button and input events in a letterboxed and an expanded viewport.
const Touch := preload("res://ports/touch.gd")
const Art := preload("res://fast/art.gd")
const Motion := preload("res://motion/asset_io.gd")
const Domain := preload("res://formal/progress_domain.gd")

class Probe extends Control:
	var clicks := 0
	var buttons: Array = []
	var escapes: Array = []
	var drags := 0
	var raw_touches := 0

	func _input(event: InputEvent) -> void:
		if event is InputEventMouseButton:
			buttons.append([event.button_index, event.pressed, event.position, event.is_canceled()])
		if event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
			drags += 1
		if event is InputEventKey and event.keycode == KEY_ESCAPE:
			escapes.append(event.pressed)
		if event is InputEventScreenTouch:
			raw_touches += 1

var _errors := 0
var _overlay: Node
var _probe := Probe.new()
const TARGET := Vector2(400.0, 530.0)


func _initialize() -> void:
	call_deferred("_run")


func _check(ok: bool, label: String) -> void:
	if not ok:
		printerr("FAIL ", label, " buttons=", _probe.buttons, " clicks=", _probe.clicks)
		_errors += 1


func _touch(index: int, down: bool, point := TARGET, cancel := false) -> void:
	var event := InputEventScreenTouch.new()
	event.index = index
	event.position = root.get_final_transform() * point
	event.pressed = down
	event.canceled = cancel
	Input.parse_input_event(event)


func _drag(point: Vector2) -> void:
	var event := InputEventScreenDrag.new()
	event.index = 0
	event.position = root.get_final_transform() * point
	Input.parse_input_event(event)


func _ios_cancel(index: int) -> void:
	# The Apple embedded display server in Godot 4.7.2 sends a release
	# at physical (-1, -1), even on viewports with shifted content.
	var event := InputEventScreenTouch.new()
	event.index = index
	event.position = Vector2(-1, -1)
	event.pressed = false
	Input.parse_input_event(event)


func _flush() -> void:
	Input.flush_buffered_events()
	await process_frame
	Input.flush_buffered_events()
	await process_frame


func _expect(button: int, label: String) -> void:
	var b := _probe.buttons
	_check(b.size() == 2 and b[0][0] == button and b[0][1] and b[1][0] == button and not b[1][1]
		and b[0][2].distance_to(TARGET) < 1, label)
	_probe.buttons.clear()


func _exercise() -> void:
	var prior := _probe.clicks
	_touch(0, true)
	_touch(0, false)
	await _flush()
	_expect(MOUSE_BUTTON_LEFT, "tap")
	_check(_probe.clicks == prior + 1, "one GUI activation")
	_touch(0, true)
	_touch(1, true, TARGET + Vector2(70, 80))
	_touch(0, false)
	_touch(1, false, TARGET + Vector2(70, 80))
	await _flush()
	_expect(MOUSE_BUTTON_RIGHT, "two fingers")
	_touch(0, true)
	await _flush()
	_overlay.set("_start_ms", Time.get_ticks_msec() - 550)
	_touch(0, false)
	await _flush()
	_expect(MOUSE_BUTTON_RIGHT, "hold")
	_check(_probe.clicks == prior + 1, "no extra left tap")
	_touch(0, true)
	_touch(0, false, TARGET, true)
	await _flush()
	_check(_probe.buttons.is_empty(), "cancel")
	_touch(0, true)
	_ios_cancel(0)
	await _flush()
	_check(_probe.buttons.is_empty(), "iOS cancelled tap")
	_probe.buttons.clear()
	_touch(0, true)
	_touch(1, true, TARGET + Vector2(70, 80))
	_ios_cancel(1)
	_touch(0, false)
	await _flush()
	_check(_probe.buttons.is_empty(), "iOS cancelled two fingers")
	_probe.buttons.clear()
	_touch(0, true)
	_drag(TARGET + Vector2(20, 0))
	await _flush()
	_ios_cancel(0)
	await _flush()
	_check(_probe.buttons.size() == 2 and _probe.buttons[1][3]
		and not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)
		and _probe.clicks == prior + 1, "iOS drag cancelled inside button")
	_probe.buttons.clear()
	_touch(0, true)
	_drag(TARGET + Vector2(152, 0))
	_touch(0, false, TARGET + Vector2(152, 0))
	await _flush()
	_expect(MOUSE_BUTTON_LEFT, "drag")
	_check(_probe.drags > 0 and not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT), "drag ends")
	_touch(0, true)
	_drag(TARGET + Vector2(105, 15))
	await _flush()
	_overlay.notification(MainLoop.NOTIFICATION_APPLICATION_PAUSED)
	await _flush()
	_check(paused and _probe.buttons.size() <= 2 and not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT), "background")
	_overlay.notification(MainLoop.NOTIFICATION_APPLICATION_RESUMED)
	await _flush()
	_check(not paused, "resume")
	_probe.buttons.clear()
	_overlay.notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST)
	await _flush()
	_check(_probe.escapes == [true, false], "Android back")
	_probe.escapes.clear()
	_check(_probe.raw_touches == 0, "no duplicate raw touches")


func _tap(point: Vector2) -> void:
	_touch(0, true, point)
	_touch(0, false, point)
	await _flush()
	await _flush()


func _popup() -> void:
	var selector := OptionButton.new()
	selector.position = Vector2(200, 100)
	selector.size = Vector2(200, 80)
	_probe.add_child(selector)
	for i in 3:
		selector.add_item("Speaker %d" % i)
	var menu := selector.get_popup()
	await _flush()
	await _tap(Vector2(300, 145))
	_check(menu.visible, "open popup")
	await create_timer(0.4).timeout
	var middle := Vector2(menu.position) + Vector2(menu.size) * 0.5
	await _tap(middle)
	_check(selector.selected == 1 and not menu.visible, "select second speaker")
	await _tap(Vector2(300, 145))
	_check(menu.visible, "reopen popup")
	await create_timer(0.4).timeout
	_touch(0, true, middle)
	_ios_cancel(0)
	await _flush()
	_check(menu.visible, "cancelled touch did not dismiss popup")
	var top := Vector2(menu.position) + Vector2(12, menu.size.y / 6.0)
	var bottom := Vector2(menu.position + menu.size) - Vector2(12, menu.size.y / 6.0)
	for apple in [false, true]:
		_touch(0, true, middle)
		_drag(top)
		await _flush()
		if apple:
			_ios_cancel(0)
		else:
			_touch(0, false, top, true)
		await _flush()
		_check(menu.visible and selector.selected == 1 and not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT),
			"cancelled popup drag keeps selection (Apple=%s)" % apple)
	await _tap(top)
	_check(selector.selected == 0 and not menu.visible, "first popup item near top left")
	await _tap(Vector2(300, 145))
	await _tap(bottom)
	_check(selector.selected == 2 and not menu.visible, "last popup item near bottom right")
	await _tap(Vector2(300, 145))
	_probe.buttons.clear()
	var prior := _probe.clicks
	await _tap(TARGET)
	_check(selector.selected == 2 and not menu.visible and _probe.clicks == prior and _probe.buttons.is_empty(),
		"outside tap dismisses popup without activating underlying button")
	await _tap(TARGET)
	_check(_probe.clicks == prior + 1, "next tap reaches underlying button")
	await _tap(Vector2(300, 145))
	_probe.buttons.clear()
	var edge := Vector2(menu.position) + Vector2(0, menu.size.y * 0.5)
	_touch(0, true, edge + Vector2(6, 0))
	_touch(0, false, edge - Vector2(3, 0))
	await _flush()
	_check(not menu.visible and selector.selected == 2 and _probe.buttons.is_empty(),
		"tap crossing the popup edge cannot click through")
	await _tap(Vector2(300, 145))
	_probe.buttons.clear()
	_touch(0, true, TARGET)
	_drag(TARGET + Vector2(20, 0))
	_touch(0, false, TARGET + Vector2(20, 0))
	await _flush()
	_check(not menu.visible and _probe.clicks == prior + 1 and _probe.buttons.is_empty(),
		"outside drag cannot click through")
	await _tap(Vector2(300, 145))
	_probe.buttons.clear()
	_touch(0, true, middle)
	await _flush()
	_overlay.set("_start_ms", Time.get_ticks_msec() - 550)
	_touch(0, false, middle)
	await _flush()
	_check(not menu.visible and selector.selected == 2 and _probe.buttons.is_empty(),
		"long press dismisses popup without changing the selection")
	selector.free()
	_probe.buttons.clear()
	_probe.raw_touches = 0


func _check_pause_save() -> void:
	var receipts := []
	var work := func() -> Dictionary:
		OS.delay_msec(20)
		return {"slot": true, "profile": true}
	var report := func(result: Dictionary, notify: bool) -> void:
		receipts.append([result.slot, result.profile, notify, Thread.is_main_thread()])
	_check(Domain.launch_autosave(work, report), "launch background save")
	_overlay.notification(MainLoop.NOTIFICATION_APPLICATION_PAUSED)
	_check(paused and Domain._pending_file == null and receipts == [[true, true, true, true]],
		"autosave complete on pause")
	_overlay.notification(MainLoop.NOTIFICATION_APPLICATION_PAUSED)
	_overlay.notification(MainLoop.NOTIFICATION_APPLICATION_RESUMED)
	Domain.finish_autosave()
	_check(not paused and receipts.size() == 1, "resume after repeated pause")


func _run() -> void:
	var emulated := Input.is_emulating_mouse_from_touch()
	root.gui_embed_subwindows = true
	root.size = Vector2i(960, 540)
	root.content_scale_size = Vector2i(1280, 960)
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	_overlay = Touch.new()
	root.add_child(_overlay)
	_probe.process_mode = Node.PROCESS_MODE_ALWAYS
	root.add_child(_probe)
	_probe.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var button := Button.new()
	button.position = TARGET - Vector2(45, 24)
	button.size = Vector2(90, 48)
	button.pressed.connect(func(): _probe.clicks += 1)
	_probe.add_child(button)
	for aspect in [Window.CONTENT_SCALE_ASPECT_KEEP, Window.CONTENT_SCALE_ASPECT_EXPAND]:
		root.content_scale_aspect = aspect
		await _flush()
		root.global_canvas_transform = Transform2D(0, (root.get_visible_rect().size - Vector2(1280,960))*0.5)
		await _flush()
		await _exercise()
		await _popup()
	_check_pause_save()
	paused = true
	_overlay.notification(MainLoop.NOTIFICATION_APPLICATION_PAUSED)
	Motion.configure("low")
	var sample := Image.create_empty(4, 4, false, Image.FORMAT_RGBA8)
	Art._retain("sample", sample, true)
	Motion._store("sample", sample, sample.get_data_size())
	_check(Art._ram > 0 and Motion._used > 0, "cache fixtures")
	var catalog: RefCounted = load("res://formal/presentation_catalog.gd").new().publish_prepared()
	var shown := PlaceholderTexture2D.new()
	shown.size = Vector2(2048, 2048)
	catalog._pictures._remember("shown", shown)
	var old: WeakRef = weakref(catalog._pictures._remember("old", PlaceholderTexture2D.new()))
	catalog._pictures._composition_base = sample
	catalog._pictures._composition_base_bytes = sample.get_data_size()
	catalog._pictures._composition_base_key = "base"
	catalog._textures["filtered"] = PlaceholderTexture2D.new()
	catalog._texture_order.append("filtered")
	_check(old.get_ref() != null, "unreferenced texture held by cache")
	_overlay.notification(MainLoop.NOTIFICATION_OS_MEMORY_WARNING)
	_check(old.get_ref() == null and catalog._pictures._recent.is_empty() and catalog._pictures._order.is_empty()
		and catalog._pictures._composition_base == null and catalog._pictures._composition_base_key == ""
		and catalog._pictures._composition_base_bytes == 0 and catalog._textures.is_empty()
		and catalog._texture_order.is_empty(), "low memory discards cached pictures")
	_check(catalog._pictures._existing("shown") == shown, "stage retains live textures")
	_check(Art._ram == 0 and Motion._used == 0 and not sample.is_empty(), "low memory evicts inactive items")
	var warm: WeakRef = weakref(catalog._pictures._remember("warm", PlaceholderTexture2D.new()))
	_overlay._trim_after_pause(-1)
	_overlay._trim_after_pause(256 * 1048576)
	_check(warm.get_ref() != null, "ordinary app switches leave the warm cache intact")
	_overlay._trim_after_pause(256 * 1048576 - 1)
	_check(warm.get_ref() == null and catalog._pictures._existing("shown") == shown,
		"low memory on pause only trims inactive textures")
	var task := Art.DecodeTask.new()
	task.path = "pending"
	task.id = WorkerThreadPool.add_task(func(): OS.delay_msec(200))
	Art._running[task.path] = task
	_overlay.notification(MainLoop.NOTIFICATION_OS_MEMORY_WARNING)
	_check(Art._running.has(task.path) and _overlay.is_processing(), "memory warning did not join a busy worker")
	var deadline := Time.get_ticks_msec() + 5000
	while _overlay.is_processing() and Time.get_ticks_msec() < deadline:
		await process_frame
	_check(Art._running.is_empty() and not _overlay.is_processing(), "deferred release while paused")
	Motion.configure("static")
	_overlay.notification(MainLoop.NOTIFICATION_APPLICATION_RESUMED)
	_check(paused, "preserve existing pause")
	paused = false
	_overlay.free()
	_probe.free()
	_check(Input.is_emulating_mouse_from_touch() == emulated, "restore emulation")
	if _errors == 0:
		print("PASS tap, long press, two fingers, cancel, drag, focus, popup, pause, low memory and back, autosave")
	quit(1 if _errors else 0)
