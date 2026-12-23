extends SceneTree

const TITLE := "res://title.tscn"
const DIALOGUE := "res://dialogue/dialogue.tscn"
const STANDALONE := "res://system/settings.tscn"
const CAPTURE_DIR := "res://test_evidence/settings-departure-r01"

var _failed := false
var _audio: Array[String] = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 960)
	var source := _argument("--settings-source=", "title")
	var departure := _argument("--settings-action=", "return")
	var settings := await _open_from(source)
	if settings == null:
		quit(1)
		return

	var from_title := current_scene.scene_file_path == TITLE
	var from_dialogue := current_scene.scene_file_path == DIALOGUE
	var original := current_scene
	var initial_page := int(original.get("page_index")) if from_dialogue else -1
	var panel := settings.get_node("Departure") as ColorRect
	var back := settings.get_node("Back") as Button
	var leave_title := settings.get_node("ReturnToTitle") as Button
	var leave_game := settings.get_node("QuitGame") as Button
	var cancel_button := panel.get_node("Prompt/Cancel") as Button
	var accept_button := panel.get_node("Prompt/Accept") as Button

	for index in 5:
		await _click(_point(settings.get_node("Nav%d" % index)))
		_check(leave_title.is_visible_in_tree() and leave_game.is_visible_in_tree() and back.is_visible_in_tree(),
			"Each settings page has both departure choices and the standard Back")
		_check(leave_title.get_global_rect().end.y < leave_game.get_global_rect().position.y
			and leave_game.get_global_rect().end.y < back.get_global_rect().position.y,
			"Both buttons sit in the lower left rail, above the original Back")
	await _capture("settings-actions")

	_audio.clear()
	var trigger := leave_title if departure == "return" else leave_game
	await _move(_point(trigger))
	_check(trigger.get_draw_mode() == BaseButton.DRAW_HOVER, "Departure control has a hover skin")
	_press(_point(trigger), true)
	_check(trigger.get_theme_stylebox("normal") == trigger.held_skin and not panel.visible,
		"Physical press draws the held skin without opening the modal")
	if source != "standalone":
		_check(_audio == ["hover", "down"], "Shared hover and physical-down audio both play")
	var before_release := _audio.size()
	_press(_point(trigger), false)
	await process_frame
	_check(panel.visible and _audio.size() == before_release, "Valid release opens a confirmation without an extra sound")
	_check(root.gui_get_focus_owner() == cancel_button, "Confirmation defaults to Cancel")
	var prompt := panel.get_node("Prompt/Title") as Label
	var note := panel.get_node("Prompt/Note") as Label
	_check(prompt.text == trigger.text + "？", "The confirmation identifies the action")
	_check(from_dialogue == not note.text.is_empty(), "Only a reading context displays the progress warning")
	await _capture("settings-confirmation")
	await _click(Vector2(970, 678))
	_check(panel.visible, "Clicking off the confirmation keeps it open")
	await _click(_point(cancel_button))
	_check(settings.visible and not panel.visible and current_scene == original,
		"Cancel dismisses only the confirmation")
	if from_dialogue:
		_check(original.page_index == initial_page and original.get_node("ReadingTimer").paused,
			"Cancel preserves the current sentence and keeps underlying reading paused")

	await _click(_point(trigger))
	_escape()
	await process_frame
	_check(settings.visible and not panel.visible, "Escape dismisses the confirmation without leaving Settings")
	await _click(_point(trigger))
	if _failed:
		quit(1)
		return
	if departure == "quit":
		print("ACCEPT quit from ", source, " (waiting for the actual game process to exit)")
		await _click(_point(accept_button))
		await create_timer(2.0).timeout
		printerr("FAIL: the confirmed game process did not exit")
		quit(1)
		return

	await _click(_point(accept_button))
	if from_title:
		await process_frame
		_check(current_scene == original and not settings.visible and original.get_node("Menu").visible,
			"Return from title settings closes the page and reveals the existing title menu")
	else:
		var deadline := Time.get_ticks_msec() + 2000
		while Time.get_ticks_msec() < deadline and (current_scene == null or current_scene.scene_file_path != TITLE):
			await process_frame
		_check(current_scene != null and current_scene.scene_file_path == TITLE and current_scene.get_node("Menu").visible,
			"A confirmed return reaches the normal title scene")
	if not _failed:
		print("PASS settings departure: return and cancellation from ", source)
	# Returning to the existing title keeps the system sound players alive.
	await create_timer(0.65).timeout
	quit(1 if _failed else 0)


func _open_from(source: String) -> Control:
	if source == "title":
		change_scene_to_file(TITLE)
		await scene_changed
		await process_frame
		var menu := current_scene.get_node("Menu")
		await _click(_point(menu.get_node("Button5")))
	elif source == "standalone":
		change_scene_to_file(STANDALONE)
		await scene_changed
		await process_frame
		current_scene.hover_requested.connect(func() -> void: _audio.append("hover"))
		current_scene.down_requested.connect(func() -> void: _audio.append("down"))
		return current_scene
	else:
		change_scene_to_file(DIALOGUE)
		await scene_changed
		await process_frame
		if source == "dialogue":
			await _click(Vector2(640, 450))
			_check(current_scene.page_index == 1, "An ordinary reading input reaches the next test sentence")
			await _move(Vector2(1270, 249))
			await create_timer(0.36).timeout
			await _click(Vector2(1170, 246))

	var hub := current_scene.get_node_or_null("SystemPanels")
	var settings := hub.get_node_or_null("Settings") as Control if hub else null
	if not _check(settings != null and settings.is_visible_in_tree(), "The requested entry actually opened Settings"):
		return null
	hub.feedback_played.connect(func(kind: String) -> void: _audio.append(kind))
	return settings


func _escape() -> void:
	var key := InputEventKey.new()
	key.keycode = KEY_ESCAPE
	key.physical_keycode = KEY_ESCAPE
	key.pressed = true
	root.push_input(key, true)
	key = key.duplicate()
	key.pressed = false
	root.push_input(key, true)


func _point(control: Control) -> Vector2:
	return control.get_global_transform_with_canvas() * (control.size / 2)


func _move(point: Vector2) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	root.push_input(motion, true)
	await process_frame


func _press(point: Vector2, down: bool) -> void:
	var mouse := InputEventMouseButton.new()
	mouse.button_index = MOUSE_BUTTON_LEFT
	mouse.position = point
	mouse.global_position = point
	mouse.pressed = down
	mouse.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
	root.push_input(mouse, true)


func _click(point: Vector2) -> void:
	await _move(point)
	_press(point, true)
	await process_frame
	_press(point, false)
	await process_frame


func _capture(label: String) -> void:
	if not OS.get_cmdline_user_args().has("--capture"):
		return
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	DirAccess.make_dir_recursive_absolute(CAPTURE_DIR)
	var destination := CAPTURE_DIR.path_join(label + ".png")
	var image := root.get_texture().get_image()
	_check(not FileAccess.file_exists(destination)
		and image.get_size() == Vector2i(1280, 960) and image.save_png(destination) == OK,
		"Captured " + label)


func _argument(prefix: String, fallback: String) -> String:
	for option in OS.get_cmdline_user_args():
		if option.begins_with(prefix):
			return option.trim_prefix(prefix)
	return fallback


func _check(condition: bool, description: String) -> bool:
	if not condition:
		printerr("FAIL " + description)
		_failed = true
	return condition
