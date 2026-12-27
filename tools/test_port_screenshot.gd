extends SceneTree
## Exercise image export using a solid test pattern and an isolated user directory.
const CapturePanel := preload("res://dialogue/screenshot_panel.gd")
var _exports := PackedStringArray()
var _errors := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, label: String) -> void:
	if not ok:
		_errors += 1
		printerr("FAIL ", label)


func _preview_modes(panel: Control) -> void:
	var old := root.content_scale_aspect
	var layer := CanvasLayer.new()
	layer.name = "H12Canvas"
	root.add_child(layer)
	var frame := Image.create_empty(160, 90, false, Image.FORMAT_RGB8)
	frame.fill(Color("#1582a7"))
	frame.set_pixel(0, 0, Color.WHITE)
	frame.set_pixel(159, 89, Color.RED)
	panel.present(frame)
	for aspect in [Window.CONTENT_SCALE_ASPECT_KEEP, Window.CONTENT_SCALE_ASPECT_EXPAND,
			Window.CONTENT_SCALE_ASPECT_IGNORE]:
		root.content_scale_aspect = aspect
		panel._story_canvas = panel._story_has_margins()
		panel._refresh()
		var width := 160 if aspect == Window.CONTENT_SCALE_ASPECT_IGNORE else 120
		_check(panel._sample.texture.get_width() == width and panel._large_sample.texture.get_width() == width,
			"preview uses the visible story region in mode " + str(aspect))
		_check(panel._frame.get_width() == 160, "full image preserved")
	root.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
	layer.hide()
	_check(not panel._story_has_margins(), "expanded movie has no story margins")
	layer.free()
	root.content_scale_aspect = old
	panel.close()


func _run() -> void:
	var folder := OS.get_user_data_dir().path_join("export-" + Crypto.new().generate_random_bytes(8).hex_encode())
	var panel := CapturePanel.new()
	root.add_child(panel)
	_preview_modes(panel)
	panel._pictures_directory = func(): return folder
	panel.saved.connect(func(path): _exports.append(path))
	var frame := Image.create_empty(80, 60, false, Image.FORMAT_RGB8)
	frame.fill(Color("#1582a7"))
	panel.present(frame)
	panel._export_button.disabled = true
	panel._document_chosen(false, PackedStringArray(), 0, panel._attempt, frame, "")
	_check(_exports.is_empty() and not panel._export_button.disabled, "cancel document picker")
	var malicious := folder.path_join("not_selected.png")
	panel._document_chosen(true, PackedStringArray([malicious]), 0, panel._attempt, frame, "")
	_check(_exports.is_empty() and not FileAccess.file_exists(malicious), "reject non-provider path")
	if not OS.has_feature("android"):
		panel._export()
		panel._export()
		_check(_exports.size() == 2 and _exports[0] != _exports[1], "unique image names")
		for path in _exports:
			if path.get_base_dir() != folder:
				_check(false, "destination")
				continue
			var image := Image.load_from_file(path)
			_check(image != null and image.get_size() == frame.get_size() and image.get_data() == frame.get_data(), "pixel comparison")
			DirAccess.remove_absolute(path)
		if not _exports.is_empty():
			DirAccess.remove_absolute(folder)
	var ticket := panel._attempt
	var count := _exports.size()
	panel.close()
	panel._document_chosen(true, PackedStringArray(["content://unused"]), 0, ticket, frame, "")
	_check(_exports.size() == count and panel._frame == null, "ignore stale callback")
	panel.queue_free()
	for i in 6:
		await process_frame
	if not _errors:
		print("PASS screenshot round trip, no overwrites, cancellation and stale Android callbacks")
	quit(1 if _errors else 0)
