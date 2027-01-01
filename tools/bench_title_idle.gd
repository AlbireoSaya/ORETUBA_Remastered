extends SceneTree
## Requires a real draw surface and an empty isolated profile. Run with the
## default static title, a finite frame cap, no external input and Dummy audio.
var _host
var _hub
var _art
var _draw_seen := false
var _failed := ""


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if DisplayServer.get_name() == "headless" or OS.low_processor_usage_mode or \
			change_scene_to_file(ProjectSettings.get_setting("application/run/main_scene")) != OK:
		printerr("A rendering window with default redraw settings is required")
		quit(2)
		return
	var until := Time.get_ticks_msec() + 120000
	while Time.get_ticks_msec() < until:
		await process_frame
		if current_scene and current_scene.name == "FormalPlayer" and current_scene._title_data_initialized:
			break
	_host = current_scene
	if not _host or _host.name != "FormalPlayer" or not _host._available or not _host._motion_bridge._title_id.is_empty():
		printerr("Expected an available static title")
		quit(2)
		return
	_hub = _host._ui.system_hub
	_art = _host.get_node("Title/Artwork")
	var cap := Engine.max_fps
	var sleep_usec := OS.low_processor_usage_mode_sleep_usec
	print("Window ",root.size,", frame cap ",cap)
	var ok: bool = await _exercise()
	_host.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
	_host.queue_free()
	for i in 12:
		await process_frame
	ok = ok and not OS.low_processor_usage_mode and Engine.max_fps == cap and OS.low_processor_usage_mode_sleep_usec == sleep_usec
	print("Static title ", "PASS" if ok else "FAIL near " + _failed)
	quit(0 if ok else 1)


func _idle() -> bool:
	var until := Time.get_ticks_msec() + 15000
	while Time.get_ticks_msec() < until:
		await process_frame
		if _hub._idle_redraw and OS.low_processor_usage_mode:
			return true
	return false


func _sample(name: String, frames: int, force_draws := false) -> int:
	var t := Time.get_ticks_usec()
	var d := Engine.get_frames_drawn()
	for i in frames:
		if force_draws:
			_hub._resume_draws()
		await process_frame
	var draws := Engine.get_frames_drawn() - d
	print(name, " ", JSON.stringify({"process_frames":frames,"draws":draws,
		"wall_ms":(Time.get_ticks_usec()-t)/1000.0}))
	return draws


func _active(name: String) -> bool:
	_failed = name
	await process_frame
	if OS.low_processor_usage_mode:
		return false
	await create_timer(1.1).timeout
	return not OS.low_processor_usage_mode and await _sample(name,8) == 8


func _key(code: Key) -> void:
	for pressed in [true,false]:
		var event := InputEventKey.new()
		event.keycode = code
		event.pressed = pressed
		Input.parse_input_event(event)
		await process_frame


func _exercise_flow() -> bool:
	_failed = "title flow"
	var button: Button = _art.get_node("Menu/Button4")
	button.grab_focus()
	var title: Control = _host._title
	var layer := title.visibility_layer
	button.pressed.emit()
	var nav = _host._navigation
	if _host._overlay != nav or not title.visible or title.visibility_layer != 0 or not await _idle():
		return false
	# Compare the actual rendered viewport with and without the covered title.
	var pixels := root.get_texture().get_image().get_data()
	title.visibility_layer = layer
	if await _sample("flow with title",8,true) != 8 or pixels != root.get_texture().get_image().get_data():
		return false
	title.visibility_layer = 0
	if await _sample("flow without title",8,true) != 8 or not await _idle() or await _sample("unchanged flow",60) > 1:
		return false
	_failed = "guide shortcut"
	await _key(KEY_G)
	var sheets = nav._flow_screen._sheets
	if OS.low_processor_usage_mode or not sheets.visible or sheets.mode != "Guide":
		return false
	if not await _idle() or await _sample("unchanged guide",60) > 1:
		return false
	await _key(KEY_ESCAPE)
	if sheets.visible or not await _idle() or nav._guide_worker != null:
		return false
	nav._preview.start(true, [], "", func(): return true)
	if not await _active("card preview"):
		return false
	nav._preview.stop()
	if not await _idle():
		return false
	# Exercise the real TIME shader without changing routes or game progress.
	var graph = nav._graph
	graph._marked.append(graph.centered_slot_id())
	graph._align_lights()
	if not await _active("guide beacon"):
		return false
	graph._marked.clear()
	graph._align_lights()
	if not await _idle():
		return false
	_failed = "return from flow"
	await _key(KEY_ESCAPE)
	return _host._overlay == null and button.has_focus() and title.visibility_layer == layer and await _idle()


func _exercise() -> bool:
	_failed = "static title"
	if not await _idle() or await _sample("sustained redraw",60,true) != 60:
		return false
	if not await _idle() or await _sample("unchanged title",60) > 1:
		return false
	_failed = "keyboard focus"
	await _key(KEY_END)
	if not _art.get_node("Menu/Button7").has_focus() or OS.low_processor_usage_mode:
		return false
	if not await _idle():
		return false
	_failed = "render waiter"
	RenderingServer.frame_post_draw.connect(func(): _draw_seen = true, CONNECT_ONE_SHOT)
	for i in 3:
		await process_frame
	if not _draw_seen or not await _idle():
		return false
	# Keep the TIME-driven loading shader visible after its initial fade.
	_art.set_loading(0,true)
	if not await _active("loading ring"):
		return false
	_art.set_loading(0,false)
	if not await _idle():
		return false
	# Exercise the gate without starting a painting or reading media.
	_host._motion_bridge._title_id = "test"
	var motion: bool = await _active("dynamic title guard")
	_host._motion_bridge._title_id = ""
	if not motion or not await _idle():
		return false
	_art.get_node("Products").pressed.emit()
	if not _host.get_node("Title/Card").visible or not await _active("product picker"):
		return false
	_host.get_node("Title/Card/Actions/Back").pressed.emit()
	if not await _idle():
		return false
	_host._ask("Test", Callable())
	if not _host._confirm.visible or not await _active("confirmation"):
		return false
	_host._confirm.get_cancel_button().pressed.emit()
	if not await _idle():
		return false
	_host._ui._title_action(5)
	if _host._overlay != _host._settings or not await _active("settings"):
		return false
	_host._close_overlay()
	if not await _idle() or not await _exercise_flow():
		return false
	_failed = "pause and resume"
	paused = true
	await process_frame
	var resumed := not OS.low_processor_usage_mode
	paused = false
	if not resumed or not await _idle():
		return false
	_failed = "uncapped rate"
	var prior_cap := Engine.max_fps
	Engine.max_fps = 0
	await process_frame
	var uncapped := not OS.low_processor_usage_mode
	Engine.max_fps = prior_cap
	if not uncapped or not await _idle():
		return false
	_failed = "preserve existing mode"
	_hub._resume_draws()
	OS.low_processor_usage_mode = true
	await create_timer(1.1).timeout
	_hub._resume_draws()
	var preserved := OS.low_processor_usage_mode
	OS.low_processor_usage_mode = false
	return preserved and await _idle() and await _sample("restored title",60) <= 1
