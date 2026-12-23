extends SceneTree

const TITLE = preload("res://title.tscn")
const FIRST := Vector2(640, 624)
const SECOND := Vector2(640, 702)
const EXIT_ROW := Vector2(640, 858)
const EVIDENCE_DIR := "res://test_evidence/r03"

var _activations: Array[int] = []
var _failed := false


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 960)
	var title := TITLE.instantiate()
	root.add_child(title)
	if OS.get_cmdline_user_args().has("--exercise-exit"):
		await process_frame
		_motion(EXIT_ROW)
		_button(EXIT_ROW, true)
		_button(EXIT_ROW, false)
		if not title.click.playing:
			printerr("Exit click did not request audio")
			quit(1)
			return
		print("Exit click requested audio. Waiting for the scene to exit.")
		await create_timer(1.0).timeout
		printerr("Exit did not close the title")
		quit(1)
		return

	var expected := ["开始游戏", "继续游戏", "流程图", "鉴赏模式", "设置", "退出游戏"]
	var first: Control = title.menu.get_child(2)
	var second: Control = title.menu.get_child(3)
	for index in expected.size():
		var row: Control = title.menu.get_child(index)
		_check(row.caption == expected[index], "Menu order")
		var bounds := row.get_global_rect()
		_check(bounds == Rect2(512, 443 + 78 * index, 256, 50), "Row %d has the shared x=512..768 bounds" % (index + 1))
		for character in row.caption:
			_check(row.font.has_char(character.unicode_at(0)), "Bundled font covers " + character)
		row.activated.connect(_record_activation.bind(index))
	_check(title.background.position.x == -328.0, "BG63 starts on the reference crop")
	_check(title.click.stream.get_length() > 0.3, "Click stream loaded")

	await _capture("normal")
	await create_timer(0.2).timeout
	await process_frame
	_check(title.background.position.x < -328.1, "BG63 moves from right to left (x=%s)" % title.background.position.x)
	for row in title.menu.get_children():
		var bounds: Rect2 = row.get_global_rect()
		var y := bounds.get_center().y
		_motion(Vector2(bounds.position.x - 1.0, y))
		_check(_state(row) == 0.0, "One pixel left of the backing is clear")
		_motion(Vector2(bounds.position.x + 1.0, y))
		_check(_state(row) == 1.0, "One pixel inside the left edge can hover")
		_motion(Vector2(bounds.end.x - 1.0, y))
		_check(_state(row) == 1.0, "One pixel inside the right edge can hover")
		_motion(Vector2(bounds.end.x + 1.0, y))
		_check(_state(row) == 0.0, "One pixel right of the backing is clear")
	for gap in [Vector2(429, FIRST.y), Vector2(851, FIRST.y)]:
		_motion(gap)
		_button(gap, true)
		_button(gap, false)
	_check(_activations.is_empty() and not title.click.playing, "Old empty margins are no longer clickable")
	_motion(FIRST)
	_check(_state(first) == 1.0, "Pointer enters hover")
	await _capture("hover")
	_button(FIRST, true)
	await create_timer(0.07).timeout
	_check(_state(first) == 2.0 and _activations.is_empty(), "Hold stays pressed without activating")
	await _capture("pressed")
	_check(not title.click.playing, "Press is silent")
	_button(FIRST, false)
	_check(_activations == [2], "Same-row release activates once")
	_check(title.click.playing, "Valid click requests playback")
	var flow: Control = title.get_node_or_null("SystemPanels/Flowchart")
	_check(flow != null and flow.is_open(), "Title flow input now opens the graph")
	if flow != null:
		flow.cancel()
	_motion(FIRST)
	_check(_state(first) == 1.0, "Returning restores title hover feedback")
	_button(FIRST, false)
	_check(_activations == [2], "Extra release cannot activate")
	title.click.stop()

	_button(FIRST, true)
	_motion(Vector2(first.get_global_rect().end.x + 1.0, FIRST.y), MOUSE_BUTTON_MASK_LEFT)
	_check(_state(first) == 0.0, "Leaving the row cancels the pressed appearance")
	_motion(FIRST, MOUSE_BUTTON_MASK_LEFT)
	_check(_state(first) != 2.0, "Re-entry does not arm an already canceled press")
	_button(FIRST, false)
	_check(_activations == [2] and not title.click.playing, "Re-entry release is silent")

	_button(FIRST, true)
	_motion(SECOND, MOUSE_BUTTON_MASK_LEFT)
	_button(SECOND, false)
	_check(_activations == [2] and not title.click.playing, "Release over another row does not activate it")

	_motion(SECOND)
	_check(_state(second) == 1.0, "Target row can hover after drag")
	_button(SECOND, true)
	_check(_state(second) == 2.0, "Target row can press after drag")
	_button(SECOND, false)
	_check(_activations == [2, 3] and title.click.playing, "Fresh click activates the second row")
	var gallery := title.get_node_or_null("SystemPanels/Gallery") as Control
	_check(gallery != null and gallery.is_open() and not title.menu.visible, "Title Gallery opens the actual CG viewer")
	if gallery != null and gallery.is_open():
		var thumbnail: Control = gallery.get_node("Album/Images/Slot1")
		var center := thumbnail.get_global_rect().get_center()
		_motion(center)
		_button(center, true)
		_button(center, false)
		_check(gallery.get_node("Viewer").visible, "The first real sample opens in the viewer")
		_right_click(SECOND)
		_check(gallery.is_open() and not gallery.get_node("Viewer").visible and not title.menu.visible, "Right click returns from the sample to the thumbnails")
		_right_click(SECOND)
		_check(not gallery.is_open() and title.menu.visible, "Right click returns from Gallery to the original title")
	await create_timer(title.click.stream.get_length() + 0.05).timeout

	if not _failed:
		print("PASS: six centered 256px rows with x=512..768 hit bounds, pan, hover, hold, release, cancel, and audio request")
	quit(1 if _failed else 0)


func _right_click(point: Vector2) -> void:
	for pressed in [true, false]:
		var event := InputEventMouseButton.new()
		event.position = point
		event.global_position = point
		event.button_index = MOUSE_BUTTON_RIGHT
		event.pressed = pressed
		root.push_input(event, true)


func _state(row: Control) -> float:
	return row.get_node("Backing").material.get_shader_parameter("interaction")


func _check(condition: bool, description: String) -> void:
	if not condition:
		_failed = true
		printerr("FAIL: " + description)


func _record_activation(index: int) -> void:
	_activations.append(index)


func _motion(location: Vector2, mask := 0) -> void:
	var event := InputEventMouseMotion.new()
	event.position = location
	event.global_position = location
	event.button_mask = mask
	root.push_input(event, true)


func _button(location: Vector2, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = location
	event.global_position = location
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = pressed
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
	root.push_input(event, true)


func _capture(state: String) -> void:
	if not OS.get_cmdline_user_args().has("--capture"):
		return
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	DirAccess.make_dir_recursive_absolute(EVIDENCE_DIR)
	var result := image.save_png(EVIDENCE_DIR.path_join("title-%s.png" % state))
	_check(result == OK, "Screenshot available for " + state)
