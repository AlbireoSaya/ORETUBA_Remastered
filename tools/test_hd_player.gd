extends SceneTree
## Real chapter and numbered save round trip. Requires a fresh, throwaway
## user-data directory on a graphical desktop at least 1920x1080.
const Frame := preload("res://formal/hd_frame.gd")
const Store := preload("res://formal/player_storage.gd")
const CHAPTER := "OT:s02_06c1.sob"
var player
var errors := 0
var checks := 0
var folder := ""
var diagnostics := preload("hd_test_log.gd").new()


func _initialize() -> void:
	OS.add_logger(diagnostics)
	_run.call_deferred()


func _check(ok: bool, context: String) -> bool:
	checks += 1
	if not ok:
		printerr("FAIL ",context)
		errors += 1
	return ok


func _run() -> void:
	var directory := OS.get_environment("WINGLESS_HD_TEST_PROFILE").replace("\\","/").simplify_path()
	if not directory.is_absolute_path() or directory.get_file().is_empty() or \
			OS.get_user_data_dir().replace("\\","/").simplify_path() != directory.path_join("Wingless/Candidate-20261212-RC02") or \
			DisplayServer.get_name() == "headless" or AudioServer.get_driver_name() != "Dummy":
		printerr("An isolated graphical test profile and Dummy audio are required")
		quit(91)
		return
	for existing in ["formal-save-mode", "formal-saves", "formal-saves-cleared", "settings.cfg", "content-rating.cfg"]:
		if DirAccess.dir_exists_absolute("user://" + existing) or FileAccess.file_exists("user://" + existing):
			printerr("Use a fresh profile")
			quit(92)
			return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--hd-shots="):
			folder = arg.trim_prefix("--hd-shots=")
	player = load("res://formal/player.tscn").instantiate()
	root.add_child(player)
	await player.ready_to_play
	await process_frame
	if not _check(player._available and player.request_age_mode(true), "player and all-ages setting"):
		await _finish()
		return
	if player.progress_mode_state().active != "cleared":
		player.request_progress_mode("cleared")
		while player.progress_mode_state().busy:
			await process_frame
	_check(player.progress_mode_state().active == "cleared" and player.all_ages_enabled(), "isolated all-ages profile")
	if errors == 0:
		await _menu()
	if errors == 0:
		await _story()
	await _finish()


func _finish() -> void:
	player.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
	player.queue_free()
	for tick in 10:
		await process_frame
	OS.remove_logger(diagnostics)
	_check(not diagnostics.failed, "runtime diagnostics")
	print("HD player checks=", checks, " failures=", errors)
	quit(int(errors != 0))


func _shot(label: String, expected := Frame.OUTPUT) -> void:
	for tick in 6:
		await process_frame
	await RenderingServer.frame_post_draw
	var actual := root.get_texture().get_image()
	if not _check(actual != null and actual.get_size() == expected, label + " raster"):
		return
	if not folder.is_empty():
		_check(actual.save_png(folder.path_join(label + ".png")) == OK, label + " file")
	print("Rendered ", label, " ", actual.get_size())


func _menu() -> void:
	# Let the progress-mode receipt finish its normal fade before checking
	# the plain title. It must not obscure the first interactive menu.
	if player._ui.feedback.visible:
		await create_timer(2.7).timeout
	_check(not player._ui.feedback.visible, "progress receipt retired")
	var art: Control = player.get_node("Title/Artwork")
	_check(art.is_visible_in_tree() and root.size == Frame.OUTPUT, "wide title")
	await _shot("title")
	art.get_node("Products").pressed.emit()
	await _shot("products")
	player.get_node("Title/Card/Actions/Back").pressed.emit()
	for index in [3,4,5,6]:
		var name: String = ["load","flow","gallery","settings"][index-3]
		art.get_node("Menu/Button%d" % index).pressed.emit()
		await _shot(name)
		if not _check(player._overlay != null and player._overlay.is_visible_in_tree(), name + " entry"):
			return
		if index == 4:
			var flow = player._overlay._flow_screen
			_check(flow._canvas.size.x > 1300, "expanded flowchart")
			_check_miniature()
			var before: Vector2 = flow._canvas.overview_viewport().get_center()
			flow._canvas.zoom_by(1.0)
			flow._canvas.zoom_by(-1.0)
			_check(before.distance_to(flow._canvas.overview_viewport().get_center()) < 2.0,"map zoom centre")
			print("Flowchart ",flow._canvas.size," graph ",flow._canvas._bounds, " zoom ",flow._canvas._zoom)
		if index == 5:
			await _gallery()
		if index == 6:
			var prefs = player._ui.preferences
			prefs._change("aspect", Frame.ORIGINAL)
			await _shot("settings-43", Frame.CLASSIC)
			_check(prefs.get_node("H12Paper").size == Frame.DESIGN, "classic paper")
			prefs._change("aspect", Frame.WIDE)
			_check(prefs.get_node("H12Paper").get_rect().is_equal_approx(Frame.BOUNDS), "wide paper")
		player._close_overlay()
		for tick in 3:
			await process_frame
		_check(art.is_visible_in_tree(), name + " return")


func _gallery() -> void:
	var album = player._ui.gallery
	album._filter("background")
	var index: int = album._items.find_custom(func(group: Dictionary) -> bool:
		return not group.variants.is_empty() and group.variants[0].label == "BG43")
	if not _check(index >= 0, "gallery background"):
		print("Gallery sample ",album._items[0].variants[0].label)
		return
	album._select(index)
	var viewer = album._viewer
	if not _check(is_instance_valid(viewer) and viewer.visible, "gallery viewer"):
		return
	await _shot("original")
	_check(viewer._port.get_rect().is_equal_approx(Frame.BOUNDS), "viewer width")
	_check(viewer._picture.get_rect().is_equal_approx(Rect2(Frame.WING,0,1280,960)), "4:3 art in viewer")
	if not _check(is_instance_valid(viewer._frame_toggle), "framing comparison"):
		return
	if not _check(is_instance_valid(viewer._quality) and viewer._picture.texture.get_size() == Vector2(1920,1440)
			and viewer.native_picture.get_size() == Vector2(800,600), "higher resolution still"):
		return
	viewer._frame_toggle.pressed.emit()
	await _shot("framing")
	var framed: Rect2 = viewer._picture.get_rect()
	var quality := InputEventKey.new()
	quality.pressed = true
	quality.keycode = KEY_Q
	_check(viewer.handle_input(quality) and viewer._picture.texture == viewer.native_picture, "native raster")
	_check(viewer._picture.get_rect().is_equal_approx(framed), "native framing")
	viewer._quality.pressed.emit()
	_check(viewer._picture.texture == viewer._master, "HD button")
	_check(viewer._picture.get_rect().is_equal_approx(framed), "HD framing")
	viewer._hide_bar()
	await _shot("clean-gallery")
	viewer._hide_bar()
	viewer._help()
	await _shot("gallery-help")
	_check(viewer._close_popovers(), "close tips")
	_check(framed.position.distance_to(Vector2(0,-160)) < 0.001 and
			framed.size.distance_to(Vector2(Frame.BOUNDS.size.x,1280)) < 0.001,"match game crop")
	viewer._group_step(1)
	await process_frame
	_check(viewer._review and viewer._zoom>1.0, "retain comparison on next background")
	viewer._group_step(-1)
	await process_frame
	_check(viewer._picture.get_rect().is_equal_approx(framed),"same crop on return")
	var key := InputEventKey.new()
	key.pressed=true
	key.keycode=KEY_B
	_check(viewer.handle_input(key) and not viewer._review and viewer._zoom==1.0,"restore gallery original")
	viewer._zoom_step(1, Vector2(250,0))
	viewer._zoom_step(1, Vector2(250,0))
	_check(viewer._can_move and viewer._picture.size.x > Frame.BOUNDS.size.x, "zoom and pan")
	await _shot("zoom")
	viewer._fit()
	_check(viewer._pan.is_zero_approx() and not viewer._can_move, "original fit")
	viewer._back()
	await process_frame
	_check(not is_instance_valid(album._viewer), "close original")
	var id: String = album._items[index].variants[0].id
	_check(album._cache.has(id) and album._cache[id].get_size() == Vector2(800,600), "native card cache")


func _story() -> void:
	var result: Dictionary = await player.chapter_requested(CHAPTER)
	if not _check(result.ok and player._playing and player._state.kind == "line", "chapter entry"):
		return
	await _shot("chapter")
	var stage = player._presentation._stage
	var front: Dictionary = stage._background_data.duplicate(true)
	_check(stage._sprite_nodes.size() == 3, "two portraits plus an offstage slot")
	var previous := _actor_rects(stage)
	var prompt := str(player._state.get("step"))
	player._ui.sidebar._slide_to(true)
	await _shot("sidebar")
	_check(player._ui.sidebar.get_rect().is_equal_approx(Frame.BOUNDS), "sidebar")
	player._ui.sidebar._slide_to(false)
	await player._ui._take_capture()
	var panel = player._ui.capture
	if not _check(panel.visible and panel._frames.size() == 3 and not panel._story_canvas, "all screenshot modes"):
		return
	await _shot("screenshot")
	_check(panel._sample.size.is_equal_approx(Vector2(1184,666)), "16:9 preview card")
	_check(panel._mat.get_rect().is_equal_approx(panel._sample.get_rect().grow(6.0)) and
			panel._preview_button.get_rect().is_equal_approx(panel._mat.get_rect()), "photo click target")
	panel._open_enlarged()
	_check(panel._enlarged.get_rect().is_equal_approx(Frame.BOUNDS), "wide fullscreen preview")
	await _shot("expanded")
	_check(panel._large_sample.get_rect().is_equal_approx(Rect2(Vector2.ZERO,Frame.BOUNDS.size)),
			"edge to edge screenshot")
	var expanded := root.get_texture().get_image()
	var delta := 0
	for y in range(127,1080,47):
		for x in range(0,1920,53):
			var a := expanded.get_pixel(x,y)
			var b: Color = panel._frame.get_pixel(x,y)
			delta = maxi(delta, maxi(absi(a.r8-b.r8),maxi(absi(a.g8-b.g8),absi(a.b8-b.b8))))
	_check(delta == 0, "fullscreen preview pixel delta " + str(delta))
	panel._close_enlarged()
	panel._toggle_dialogue()
	_check(panel._frame.get_size() == Frame.OUTPUT and panel._mode == 2, "no dialogue screenshot")
	player._close_overlay()
	await _shot("dialogue")
	player._open_slots("save")
	if not _check(player._slots.visible, "open save menu"):
		return
	var key := Store.slot_key(3)
	var thumb := Image.new()
	_check(thumb.load_jpg_from_buffer(player._ui.system_hub._capture) == OK and
			thumb.get_size() == Vector2i(480,270), "16:9 save thumbnail")
	player._save_slot(key)
	await _shot("save")
	if not _check(player._read_slot(key).get("payload", {}).has("bookmark"), "numbered slot"):
		return
	player._close_overlay()
	player._ui.preferences._change("aspect", Frame.ORIGINAL)
	await _shot("dialogue-43", Frame.CLASSIC)
	player._open_slots("load")
	player._load_slot(key)
	await _shot("load-43", Frame.CLASSIC)
	_check(_same_line(prompt,front), "restore in 4:3")
	player._ui.preferences._change("aspect", Frame.WIDE)
	player._open_slots("load")
	player._load_slot(key)
	await _shot("restored")
	_check(_same_line(prompt,front), "restore in 16:9")
	var after := _actor_rects(stage)
	_check(after.keys().size() == previous.keys().size(), "restored actors")
	for slot in previous:
		_check(after.has(slot) and previous[slot].is_equal_approx(after[slot]), "restored slot " + str(slot))
	print("Restored ",CHAPTER," ",prompt," thumbnail ",thumb.get_size())
	for attempt in 5:
		if player._state.get("step") != prompt:
			break
		player._advance()
		for tick in 6:
			await process_frame
	_check(player._playing and player._state.kind == "line" and player._state.step != prompt, "advance after restore")
	await _shot("next")
	print("Advanced to ",player._state.get("step"))


func _same_line(prompt: String, front: Dictionary) -> bool:
	return player._playing and player._overlay == null and player._state.kind == "line" and \
			str(player._state.get("step")) == prompt and player._presentation._stage._background_data == front


func _actor_rects(stage) -> Dictionary:
	var rects := {}
	for key in stage._sprite_nodes:
		rects[key] = stage._sprite_nodes[key].get_rect()
	return rects

func _check_miniature() -> void:
	var preview := preload("res://formal/navigation_preview.gd").new()
	root.add_child(preview)
	preview.configure(preload("res://formal/data_paths.gd").root(), player._presentation)
	preview._prepare_stage()
	if _check(is_instance_valid(preview._stage), "chapter preview"):
		var stage = preview._stage
		_check(stage.size.is_equal_approx(Frame.BOUNDS.size), "wide preview camera")
		var visible := Rect2(stage.position,stage.size * stage.scale)
		_check(visible.get_center().distance_to(preview._scene.size*0.5) < 0.001 and
				is_equal_approx(visible.size.x,preview._scene.size.x), "preview placement")
	preview.free()
