extends SceneTree
## Requires a real window, an isolated profile and a static title. Compare
## both previews with the live viewport. No screenshot is written to disk.
var _host
var _failed := ""


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if DisplayServer.get_name() == "headless" or not OS.get_user_data_dir().contains("WinglessBench-") \
			or change_scene_to_file(ProjectSettings.get_setting("application/run/main_scene")) != OK:
		printerr("A rendering window and a WinglessBench- test profile are required")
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
	var ok: bool = await _exercise()
	_host.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
	_host.free()
	for i in 8:
		await process_frame
	print("Story capture ", "PASS" if ok else "FAIL near " + _failed)
	quit(0 if ok else 1)


func _exercise() -> bool:
	_failed = "reference pixels"
	var story: Control = _host._story
	var ui = _host._ui
	var panel = ui.capture
	_host._title.hide()
	story.show()
	var marker := ColorRect.new()
	marker.size = Vector2(480,360)
	marker.color = Color("#ef5060")
	story.add_child(marker)
	var tint := Color(.85,.95,.75,.8)
	story.modulate.a = 0
	for i in 3:
		await process_frame
	var clean := root.get_texture().get_image().get_data()
	story.modulate = tint
	await process_frame
	var full := root.get_texture().get_image().get_data()
	if full.is_empty() or full == clean:
		return false
	# Cancel before either readback, while masked and at the preview. Restart
	# in the very same tick, before any previously scheduled draw can run.
	for step in [0,1,2,1,0]:
		_failed = "cancel at frame %d" % step
		ui._take_capture()
		for i in step:
			await process_frame
		ui.cancel_panel()
		if _host._overlay != null or panel.visible or story.modulate != tint:
			return false
		_failed = "restart at frame %d" % step
		ui._take_capture()
		await process_frame
		if panel.visible or story.modulate.a != 0:
			return false
		await process_frame
		if not panel.visible or not panel.get_node("Sheet/Close").has_focus() or story.modulate != tint:
			return false
		if panel._frame.get_data() != full or panel._toggle.disabled:
			return false
		panel._toggle.pressed.emit()
		if panel._frame.get_data() != clean:
			return false
		panel._toggle.pressed.emit()
		if panel._frame.get_data() != full:
			return false
		ui.cancel_panel()
		await process_frame
		if panel._frame != null or panel.visible or _host._overlay != null or story.modulate != tint:
			return false
	# Exit while masked. The next draw must have no callback into the player.
	_failed = "exit while masked"
	ui._take_capture()
	await process_frame
	return story.modulate.a == 0 and not panel.visible
