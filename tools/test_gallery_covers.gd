extends SceneTree
## Keep the gallery interactive with transparent controls. Never play a film.
const Gallery := preload("res://gallery/gallery.gd")
const Library := preload("res://formal/ui/ending/library.gd")
const Paths := preload("res://formal/data_paths.gd")
var _errors := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(value: bool, message: String) -> void:
	if not value:
		_errors += 1
		printerr("FAIL film covers ", message)


func _start() -> Gallery:
	Library._cache.clear()
	Library._ages.clear()
	Library._visible.clear()
	var panel := Gallery.new()
	root.add_child(panel)
	panel.modulate.a = 0
	panel._tab = "movies"
	panel._domain = "cleared"
	panel.show()
	panel._refresh()
	return panel


func _count(panel: Gallery) -> int:
	var count := 0
	for key in Gallery.ORDER:
		var crop := panel._content.get_node_or_null("Movie_" + key + "/Crop")
		if crop != null and crop.get_child_count() == 1 and crop.get_child(0) is TextureRect:
			count += 1
	return count


func _check_scale(panel: Gallery) -> void:
	var saved := root.content_scale_size
	var pixels := root.size
	if pixels.x < 8 or pixels.y < 8:
		return
	root.content_scale_size = pixels
	panel._refresh()
	await _idle(panel)
	var button := panel._content.get_node("Movie_asuka") as Button
	var image := button.get_node("Crop").get_child(0) as TextureRect
	_check(image != null and image.texture.get_width() == 800, "compact card")
	button.grab_focus()
	root.content_scale_size = pixels / 3
	await _idle(panel)
	await process_frame
	image = button.get_node("Crop").get_child(0) as TextureRect
	_check(image != null and image.texture.get_width() == 1600, "upgrade on resize")
	_check(root.gui_get_focus_owner() == button and _count(panel) == Gallery.ORDER.size(), "resize focus")
	root.content_scale_size = saved


func _idle(panel: Gallery) -> void:
	var limit := Time.get_ticks_msec() + 10000
	while panel._cover_job != null and Time.get_ticks_msec() < limit:
		await process_frame
	_check(panel._cover_job == null and not process_frame.is_connected(panel._collect_covers), "job released")


func _wheel(panel: Gallery, down: bool) -> bool:
	var input := InputEventMouseButton.new()
	input.button_index = MOUSE_BUTTON_WHEEL_DOWN if down else MOUSE_BUTTON_WHEEL_UP
	input.pressed = true
	return panel.handle_input(input)


func _run() -> void:
	var saved := Paths._selected
	var panel := _start()
	var background := panel._cover_job != null
	_check(panel._content.has_node("Movie_asuka") and panel._content.has_node("Tab_movies"), "usable page")
	if background:
		_check(_count(panel) < Gallery.ORDER.size(), "first page was synchronous")
	_check(_wheel(panel, true) and panel._view().page == 1, "immediate wheel down")
	_check(_wheel(panel, false) and panel._view().page == 0, "immediate wheel up")
	await _idle(panel)
	_check(_count(panel) == Gallery.ORDER.size(), "most recent page")
	panel._refresh()
	_check(panel._cover_job == null and _count(panel) == Gallery.ORDER.size(), "no blank frame on refresh")
	await _check_scale(panel)
	_check(_wheel(panel, true), "leave page")
	await process_frame
	_check(_count(panel) == 0 and panel._content.has_node("Movie_op00"), "old page retired")
	panel.free()

	if background:
		var empty := DirAccess.create_temp("missing-covers")
		panel = _start()
		Paths._selected = empty.get_current_dir()
		await _idle(panel)
		_check(_count(panel) == 0, "changed data root")
		Paths._selected = saved
		panel._refresh()
		await _idle(panel)
		_check(_count(panel) == Gallery.ORDER.size(), "recovery after file restoration")
		panel.free()
		panel = _start()
		panel._domain = "personal"
		await _idle(panel)
		_check(_count(panel) == 0, "revoked permission")
		panel.free()

	panel = _start()
	panel.close()
	await _idle(panel)
	await process_frame
	_check(panel._content.get_child_count() == 0 and not panel.visible, "closed panel")
	_check(not root.size_changed.is_connected(panel._upgrade_covers), "closed panel resize listener")
	panel.free()
	panel = _start()
	panel.free()
	for frame in 4:
		await process_frame
	print("Gallery cover lifecycle background ", background, " errors ", _errors)
	quit(0 if _errors == 0 else 1)
