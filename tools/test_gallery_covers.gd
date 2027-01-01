extends SceneTree
## Keep the gallery interactive with transparent controls. Never play a film.
const Gallery := preload("res://gallery/gallery.gd")
const Library := preload("res://formal/ui/ending/library.gd")
const Paths := preload("res://formal/data_paths.gd")
var _errors := 0


class GalleryProbe:
	extends "res://gallery/gallery.gd"
	var attempts := 0

	func _play_movie(_key: String, _with_photo: bool) -> void:
		attempts += 1


func _initialize() -> void:
	_run.call_deferred()


func _check(value: bool, message: String) -> void:
	if not value:
		_errors += 1
		printerr("FAIL film covers ", message)


func _start(page := 0) -> GalleryProbe:
	Library._cache.clear()
	Library._ages.clear()
	Library._visible.clear()
	var panel := GalleryProbe.new()
	root.add_child(panel)
	panel.modulate.a = 0
	panel._tab = "movies"
	panel._domain = "cleared"
	panel._view().page = page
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
	while not panel._cover_jobs.is_empty() and Time.get_ticks_msec() < limit:
		await process_frame
	_check(panel._cover_job == null and panel._cover_jobs.is_empty() \
			and not process_frame.is_connected(panel._collect_covers), "job released")


func _wheel(panel: Gallery, down: bool) -> bool:
	var input := InputEventMouseButton.new()
	input.button_index = MOUSE_BUTTON_WHEEL_DOWN if down else MOUSE_BUTTON_WHEEL_UP
	input.pressed = true
	return panel.handle_input(input)


func _page(panel: Gallery, code: Key, target: String) -> void:
	var input := InputEventKey.new()
	input.pressed = true
	input.keycode = code
	_check(panel.handle_input(input), "page key")
	await process_frame
	await process_frame
	var selected := root.gui_get_focus_owner()
	_check(selected != null and selected == panel._content.get_node_or_null(target), "page focus " + target)


func _pad(button: JoyButton) -> void:
	for pressed in [true, false]:
		var event := InputEventJoypadButton.new()
		event.button_index = button
		event.pressed = pressed
		root.push_input(event, true)
		await process_frame
	await process_frame


func _check_pages() -> void:
	# Standalone tests run without TitleMenu._ready() installing A.
	var accept := InputEventJoypadButton.new()
	accept.button_index = JOY_BUTTON_A
	accept.device = -1
	if not InputMap.action_has_event(&"ui_accept", accept):
		InputMap.action_add_event(&"ui_accept", accept)
	var panel := _start()
	panel._content.get_node("Movie_kobato").grab_focus()
	await _page(panel, KEY_PAGEDOWN, "Movie_np")
	var next := panel._content.get_node_or_null("PageNext") as Button
	_check(next != null and next.disabled and next.focus_mode == Control.FOCUS_NONE, "disabled page arrow")
	panel._content.get_node("Movie_op2").grab_focus()
	await _page(panel, KEY_PAGEUP, "Movie_misaki")
	_check(_wheel(panel, true) and _wheel(panel, false), "paired wheel")
	await process_frame
	await process_frame
	_check(panel._content.get_node("Movie_misaki").has_focus(), "focus during rapid wheel")
	panel._content.get_node("Movie_asuka").grab_focus()
	await _pad(JOY_BUTTON_DPAD_RIGHT)
	_check(panel._content.get_node("Movie_kyo").has_focus(), "directional navigation")
	panel._content.get_node("PageNext").grab_focus()
	await _pad(JOY_BUTTON_A)
	_check(panel._view().page == 1 and panel._content.get_node("PagePrev").has_focus(), "gamepad next")
	await _pad(JOY_BUTTON_A)
	_check(panel._view().page == 0 and panel._content.get_node("PageNext").has_focus(), "gamepad previous")
	panel._domain = "personal"
	panel._progress = {Library.Progress.BANK: {"asuka": true}}
	panel._refresh()
	var locked := panel._content.get_node("Movie_kyo") as Button
	_check(locked.disabled and locked.focus_mode == Control.FOCUS_NONE, "locked movie")
	panel._content.get_node("Movie_asuka").grab_focus()
	await _page(panel, KEY_PAGEDOWN, "PagePrev")
	await _page(panel, KEY_PAGEUP, "PageNext")
	Library.mark(panel._progress, Library.SEEN, "op2")
	panel._content.get_node("Movie_asuka").grab_focus()
	await _page(panel, KEY_PAGEDOWN, "Movie_op2")
	_check(panel.attempts == 0, "paging started playback")
	panel.free()


func _openers(panel: Gallery) -> Array[int]:
	var files := {"op00": "bg41", "op03": "bg41", "op2": "bg13b", "np": "bg13b", "ota": "bg47"}
	var ids: Array[int] = []
	for key: String in Library.FEATURES:
		var crop := panel._content.get_node_or_null("Movie_" + key + "/Crop")
		var image := crop.get_child(0) as TextureRect if crop != null and crop.get_child_count() == 1 else null
		if image == null or image.texture == null:
			_check(false, "missing opening art " + key)
			continue
		var expected := Gallery.H.twin() if key == "op1" else load("res://gallery/art/" + files[key] + ".jpg") as Texture2D
		_check(image.texture == expected, "opening art " + key)
		ids.append(image.texture.get_instance_id())
	return ids


func _check_openings() -> void:
	# Two owners can share a threaded request. Retiring one must not
	# consume the other owner's result or leave an unclaimed resource.
	var first := _start(1)
	var second := _start(1)
	first.free()
	await _idle(second)
	var ids := _openers(second)
	_check(ids.size() == Library.FEATURES.size(), "all opening cards")
	second._refresh()
	_check(second._cover_job == null and _openers(second) == ids, "warm opening page")
	_check(_wheel(second, false), "leave openings")
	await _idle(second)
	for frame in 3:
		await process_frame
	var retained := 0
	for id in ids:
		retained += int(is_instance_id_valid(id))
	_check(retained == 1, "only shared paper background retained")
	var ending_ids: Array[int] = []
	for key: String in Gallery.ORDER:
		var crop := second._content.get_node("Movie_" + key + "/Crop")
		var card := crop.get_child(0) as TextureRect
		ending_ids.append(card.texture.get_instance_id())
	_check(_wheel(second, true), "return to openings")
	await _idle(second)
	for frame in 3:
		await process_frame
	retained = 0
	for id in ending_ids:
		retained += int(is_instance_id_valid(id))
	_check(retained <= 2, "released ending page")
	second.close()
	_check(second._film_art.is_empty(), "no references after closing")
	second.free()
	for frame in 2:
		await process_frame
	var closing := _start(1)
	closing.close()
	await _idle(closing)
	_check(closing._film_art.is_empty(), "no late upload after closing")
	closing.free()


func _run() -> void:
	var saved := Paths._selected
	await _check_openings()
	await _check_pages()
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
