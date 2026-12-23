extends SceneTree
## Real title and viewport events. Capture runs use the same path as the normal menu.

const Title := preload("res://title.tscn")
const SOURCE := "res://../../../资源组/游戏资源库/美术/现行/背景/2026-11-27-1022/bg44__background-39a4c7cde00ba18e_1.png"
const CAPTURE_DIR := "res://test_evidence/gallery-r01"
var _title: Control
var _gallery: Control
var _album: Control
var _viewer: Control
var _artwork: TextureRect
var _fails: Array[String] = []


func _initialize() -> void:
	if "--capture" in OS.get_cmdline_user_args():
		root.set_flag(Window.FLAG_NO_FOCUS, true)
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 960)
	_title = Title.instantiate()
	root.add_child(_title)
	# Keep this test scoped to the gallery. The common first-visit sheets have
	# their own interaction and persistence tests.
	_title.get_node("SystemPanels").first_visit_help.clear()
	await process_frame
	await _click(_center(_title.get_node("Menu/Button4")))
	_gallery = _title.get_node_or_null("SystemPanels/Gallery")
	if _gallery == null or not _gallery.is_open():
		_fail_and_finish("Actual title gallery entry opens")
		return
	_album = _gallery.get_node("Album")
	_viewer = _gallery.get_node("Viewer")
	_artwork = _viewer.get_node("PhotoPort/Artwork")
	_check(_caption() == "1 / 2", "Gallery starts on page 1")
	_check(_album.get_node("Filters").get_child_count() == 9, "All nine filters appear")
	_check(_album.get_node("Filters/Filter_background").text == "背景/其他素材", "Background filter retains exact wording")
	var tile := _slot(2)
	var photo: TextureRect = tile.get_node("Thumbnail")
	_check(photo.texture != null and photo.texture.get_size() == Vector2(1600, 2400) \
		and photo.size == Vector2(272, 204) and photo.stretch_mode == TextureRect.STRETCH_KEEP_ASPECT_COVERED,
		"Restaurant tile scales its native source proportionally to the grid")
	await _click(_center(_slot(3)))
	_check(not _viewer.visible, "Locked example stays closed")
	await _wheel(_center(tile), true)
	_check(_caption() == "2 / 2", "Wheel over an image advances one page")
	await _wheel(_center(tile), true)
	_check(_caption() == "2 / 2", "Wheel clamps at final page")
	await _wheel(_center(tile), false)
	_check(_caption() == "1 / 2", "Reverse wheel returns to page 1")

	await _click(_center(tile))
	if not _viewer.visible or _artwork.texture == null:
		_fail_and_finish("Restaurant thumbnail opens its original")
		return
	_check(_album.visible, "Album remains below the lightbox")
	_check(_artwork.texture == photo.texture, "The lightbox reuses the exact original texture in the tile")
	_check(_artwork.texture.get_size() == Vector2(1600, 2400), "Artwork texture is full native 1600 by 2400")
	_check(_physical_size().is_equal_approx(Vector2(1600, 2400)), "Physical artwork dimensions match the source")
	_check(_artwork.position.is_equal_approx(Vector2(-160, -720)), "Initial viewport samples source x160 y720")
	_check(_viewer.get_child_count() == 2 and _viewer.get_node("PhotoPort").get_child_count() == 1,
		"Lightbox has no labels or toolbar")
	if "--capture" in OS.get_cmdline_user_args():
		await _capture_original()

	await _drag(Vector2(260, 60), Vector2(700, 860))
	_check(_artwork.position.is_equal_approx(Vector2.ZERO), "Mouse drag allows reaching left and top native edges")
	for attempt in 2:
		await _drag(Vector2(700, 885), Vector2(160, 80))
	_check(_artwork.position.is_equal_approx(Vector2(-320, -1440)), "Mouse drag allows reaching right and bottom native edges")
	await _wheel(Vector2(460, 390), true)
	_check(_caption() == "1 / 2", "Wheel stays modal while original is open")
	await _click(Vector2(600, 450), MOUSE_BUTTON_RIGHT)
	_check(not _viewer.visible and _gallery.is_open() and _caption() == "1 / 2" \
		and root.gui_get_focus_owner() == tile, "Right click preserves page and thumbnail focus")

	await _click(_center(_album.get_node("Filters/Filter_background")))
	await _wheel(_center(_slot(1)), true)
	_check(_caption() == "2 / 2", "Background filter also supports wheel")
	var previous_page_tile := _slot(1)
	await _click(_center(previous_page_tile))
	_check(_viewer.visible and _artwork.texture.get_size() == Vector2(1920, 1440), "Page 2 opens the correct source")
	await _click(Vector2(600, 450), MOUSE_BUTTON_RIGHT)
	_check(not _viewer.visible and _caption() == "2 / 2" and root.gui_get_focus_owner() == previous_page_tile \
		and _album.get_node("Filters/Filter_background").button_pressed, "Right click preserves non-default filter and page")

	await _click(_center(_album.get_node("Filters/Filter_asuka")))
	_check(_album.get_node("Empty").visible and _caption() == "–", "Character filter has honest empty demo state")
	await _click(_center(_album.get_node("Filters/Filter_all")))
	await _wheel(_center(_slot(1)), true)
	await _click(_center(_slot(1)))
	_check(_viewer.visible and _artwork.texture.get_size() == Vector2(1935, 731), "Wide sample loads full native data")
	_check(absf(_artwork.position.y - 114.5) <= 0.5, "Artwork smaller on one axis is centered in its native size")
	await _click(Vector2(600, 450), MOUSE_BUTTON_RIGHT)
	await _wheel(_center(_slot(1)), false)
	root.size = Vector2i(960, 720)
	await process_frame
	await process_frame
	await _click(_center(_slot(2)))
	_check(_viewer.visible and _physical_size().is_equal_approx(Vector2(1600, 2400)),
		"Artwork remains physically 1:1 as the UI stretch changes")
	await _click(Vector2(600, 450), MOUSE_BUTTON_RIGHT)
	await _click(Vector2(600, 450), MOUSE_BUTTON_RIGHT)
	_check(not _gallery.is_open() and _title.get_node("Menu").visible, "Second right click returns to title")
	_check(photo.texture == null and _artwork.texture == null, "Closing the gallery releases its original textures")
	await create_timer(0.55).timeout
	_finish()


func _capture_original() -> void:
	await RenderingServer.frame_post_draw
	var frame := root.get_texture().get_image()
	_check(frame.get_size() == Vector2i(1280, 960), "Full window screenshot has native 1280 × 960 dimensions")
	if frame.get_size() != Vector2i(1280, 960):
		return
	_check(frame.save_png(CAPTURE_DIR.path_join("viewer-bg44.png")) == OK, "Saved true Godot lightbox screenshot")
	var source := Image.load_from_file(ProjectSettings.globalize_path(SOURCE))
	source.convert(Image.FORMAT_RGB8)
	frame.convert(Image.FORMAT_RGB8)
	var expected := source.get_region(Rect2i(160, 720, 1280, 960))
	_check(frame.get_data() == expected.get_data(), "Every screenshot pixel equals the central native BG44 crop")


func _caption() -> String:
	return _album.get_node("PageCount").text


func _slot(index: int) -> Button:
	return _album.get_node("Images/Slot%d" % index)


func _center(control: Control) -> Vector2:
	return control.get_global_transform_with_canvas() * (control.size * 0.5)


func _physical_size() -> Vector2:
	var transform := _artwork.get_screen_transform()
	return _artwork.size * Vector2(transform.x.length(), transform.y.length())


func _motion(point: Vector2, held := false) -> void:
	var event := InputEventMouseMotion.new()
	event.position = point
	event.global_position = point
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if held else 0
	root.push_input(event, true)
	await process_frame


func _button(point: Vector2, index: int, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = point
	event.global_position = point
	event.button_index = index
	event.pressed = pressed
	root.push_input(event, true)
	await process_frame


func _wheel(point: Vector2, down: bool) -> void:
	var index := MOUSE_BUTTON_WHEEL_DOWN if down else MOUSE_BUTTON_WHEEL_UP
	await _button(point, index, true)
	await _button(point, index, false)


func _click(point: Vector2, index: int = MOUSE_BUTTON_LEFT) -> void:
	await _motion(point)
	await _button(point, index, true)
	await _button(point, index, false)


func _drag(first: Vector2, last: Vector2) -> void:
	await _motion(first)
	await _button(first, MOUSE_BUTTON_LEFT, true)
	await _motion(last, true)
	await _button(last, MOUSE_BUTTON_LEFT, false)


func _check(ok: bool, label: String) -> void:
	print("GALLERY %s %s" % ["PASS" if ok else "FAIL", label])
	if not ok:
		_fails.append(label)


func _fail_and_finish(label: String) -> void:
	_check(false, label)
	_finish()


func _finish() -> void:
	print("GALLERY ", {"failures": _fails})
	quit(0 if _fails.is_empty() else 1)
