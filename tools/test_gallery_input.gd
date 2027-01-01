extends SceneTree
## Use a generated texture and observe playback commands without a decoder.
const Viewer := preload("res://gallery/viewer.gd")
const Photo := preload("res://formal/ui/ending/photo.gd")
const Paper := preload("res://formal/ui/ending/paper.gd")
const MODIFIERS := ["ctrl_pressed", "alt_pressed", "meta_pressed"]
var _errors := 0


class Listing:
	extends "res://gallery/gallery.gd"
	var changes := 0

	func _only_favorites() -> void:
		changes += 1

	func _step_page(_delta: int) -> void:
		changes += 1


class FilmProbe:
	extends "res://formal/ui/ending/film.gd"
	var commands := []

	func _mute() -> void:
		commands.append("mute")

	func _pause() -> void:
		commands.append("pause")

	func _skip() -> void:
		commands.append("skip")


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, detail: String) -> void:
	if not ok:
		printerr("FAIL ", detail)
		_errors += 1


func _key(code: Key, modifier := "") -> InputEventKey:
	var event := InputEventKey.new()
	event.pressed = true
	event.keycode = code
	if not modifier.is_empty():
		event.set(modifier, true)
	return event


func _run() -> void:
	var gallery := Listing.new()
	var film := FilmProbe.new()
	var photo := Photo.new()
	photo.frozen = true
	for modifier: String in MODIFIERS + [""]:
		gallery.handle_input(_key(KEY_F, modifier))
		gallery.handle_input(_key(KEY_PAGEUP, modifier))
		gallery._movie = film
		for code: Key in [KEY_SPACE, KEY_S, KEY_M]:
			gallery.handle_input(_key(code, modifier))
		gallery._movie = null
		gallery._photo = photo
		gallery.handle_input(_key(KEY_SPACE, modifier))
		gallery._photo = null
		if not modifier.is_empty():
			_check(gallery.changes == 0 and film.commands.is_empty() and not photo._released, modifier)
			gallery.changes = 0
			film.commands.clear()
			photo._released = false
	_check(gallery.changes == 2 and film.commands == ["pause", "skip", "mute"] and photo._released, "plain keys")
	film.free()
	photo.free()
	_check_viewer(gallery)
	gallery.free()
	await _check_focus()
	for i in 5:
		await process_frame
	print("Gallery input ", "PASS" if not _errors else "FAIL")
	quit(0 if not _errors else 1)


func _check_focus() -> void:
	var page := Control.new()
	root.add_child(page)
	page.modulate.a = 0
	var first := Button.new()
	var last := Button.new()
	var sheet := Button.new()
	page.add_child(first)
	page.add_child(last)
	page.add_child(sheet)
	Paper.start_focus(first)
	last.grab_focus()
	await process_frame
	_check(last.has_focus(), "deferred request stole manual focus")
	sheet.grab_focus()
	Paper.start_focus(last)
	Paper.start_focus(first)
	await process_frame
	_check(first.has_focus(), "newest request")
	Paper.start_focus(last)
	sheet.grab_focus()
	await process_frame
	_check(sheet.has_focus(), "sheet lost focus")
	sheet.grab_focus()
	Paper.start_focus(first)
	first.hide()
	await process_frame
	_check(sheet.has_focus(), "hidden target")
	sheet.grab_focus()
	Paper.start_focus(last)
	last.free()
	await process_frame
	_check(sheet.has_focus(), "retired target")
	page.free()
	var transient := SubViewport.new()
	root.add_child(transient)
	var button := Button.new()
	transient.add_child(button)
	Paper.start_focus(button)
	transient.free()
	await process_frame


func _check_viewer(gallery: Listing) -> void:
	var viewer := Viewer.new()
	root.add_child(viewer)
	gallery._viewer = viewer
	var texture := GradientTexture2D.new()
	texture.width = 640
	texture.height = 480
	var marks := []
	viewer.favorite_requested.connect(func(key: String): marks.append(key))
	viewer.access = func(_row): return true
	viewer.start([{"id": "test", "title": "Test", "variants": [{"id": "a"}, {"id": "b"}]}],
			0, 0, func(_row): return texture, func(_key): return false)
	for modifier: String in MODIFIERS:
		for code: Key in [KEY_F, KEY_EQUAL, KEY_RIGHT, KEY_F1]:
			gallery.handle_input(_key(code, modifier))
		_check(marks.is_empty() and viewer._help_panel == null and viewer._zoom == 1. and viewer._variant == 0,
				"modified viewer keys " + modifier)
		marks.clear()
		viewer._close_popovers()
		viewer._fit()
		viewer._show(0, 0)
	gallery.handle_input(_key(KEY_F1))
	_check(is_instance_valid(viewer._help_panel), "open help")
	gallery.handle_input(_key(KEY_F1))
	_check(viewer._help_panel == null, "close help")
	gallery.handle_input(_key(KEY_PLUS, "shift_pressed"))
	_check(viewer._zoom == 1.25, "shifted plus")
	viewer._fit()
	gallery.handle_input(_key(KEY_F))
	gallery.handle_input(_key(KEY_RIGHT))
	gallery.handle_input(_key(KEY_EQUAL))
	_check(marks == ["test"] and viewer._zoom == 1.25 and viewer._variant == 1, "plain viewer keys")
	for interruption: String in ["cancel", "focus", "pause", "suspend", "hide", "no button"]:
		viewer._bar.show()
		viewer._pan = Vector2.ZERO
		viewer._position()
		_click(viewer, true)
		_check(viewer._drag, "start drag")
		match interruption:
			"focus": root.focus_exited.emit()
			"pause":
				paused = true
				paused = false
			"suspend": viewer.notification(Node.NOTIFICATION_APPLICATION_PAUSED)
			"hide":
				viewer.hide()
				viewer.show()
			"no button": _move(viewer, false)
		_click(viewer, false, interruption == "cancel")
		_check(not viewer._drag and viewer._bar.visible and viewer._pan == Vector2.ZERO, interruption)
	viewer._bar.show()
	viewer._pan = Vector2.ZERO
	viewer._position()
	_click(viewer, true)
	_move(viewer, true)
	_click(viewer, false)
	_check(viewer._bar.visible and viewer._pan.is_equal_approx(Vector2(40, 10)), "pan")
	_click(viewer, true)
	_click(viewer, false)
	_check(not viewer._bar.visible, "single click")
	viewer.retire()
	gallery._viewer = null
	viewer.queue_free()


func _click(viewer: Viewer, pressed: bool, canceled := false) -> void:
	var event := InputEventMouseButton.new()
	event.position = viewer.get_global_transform_with_canvas() * Vector2(640, 480)
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = pressed
	event.canceled = canceled
	viewer.handle_input(event)


func _move(viewer: Viewer, held: bool) -> void:
	var event := InputEventMouseMotion.new()
	event.position = viewer.get_global_transform_with_canvas() * Vector2(680, 490)
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if held else 0
	viewer.handle_input(event)
