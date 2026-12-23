extends SceneTree
## Real user input restores a pinned archived slot, then advances to its own return.
## Run only with qa-qualified's isolated APPDATA.

const PLAYER := "res://formal/player.tscn"
const STORAGE := preload("res://formal/player_storage.gd")
const PROGRESS := preload("res://formal/flow_product_progress.gd")
const ARCHIVED_SLOT := "user://formal-saves/slot-03.a.save"
const ARCHIVED_SHA := "c729c3ae850cf0fe68b4163aad245bdba635d4ac9101c8971f88115a3a60298e"

var _host: Node


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var private_root := OS.get_environment("FLOW_QA_PRIVATE_APPDATA").simplify_path().replace("\\", "/").trim_suffix("/") + "/"
	var actual := ProjectSettings.globalize_path("user://").simplify_path().replace("\\", "/")
	if private_root.length() < 10 or not actual.to_lower().begins_with(private_root.to_lower()):
		_fail("Refusing to use a nonisolated player directory", actual)
		return
	if FileAccess.get_sha256(ARCHIVED_SLOT) != ARCHIVED_SHA:
		_fail("The archived input is absent or does not match the pinned save", actual)
		return
	Engine.max_fps = 75
	root.size = Vector2i(1280, 960)
	if change_scene_to_file(PLAYER) != OK:
		_fail("Formal Player is missing")
		return
	await scene_changed
	_host = current_scene
	var click_deadline := Time.get_ticks_msec() + 30000
	var load_button := await _await_button("Title/Card/Actions/Load", click_deadline)
	if not load_button:
		_fail("Formal title never opened", _title_status())
		return
	var session: Object = _host.get("_session")
	if PROGRESS.has_return("asuka", session.profile()):
		_fail("This run must start before the Good End", session.profile().get(PROGRESS.BANK))
		return
	print("TITLE load rect=", load_button.get_global_rect(), " meta=", STORAGE.metadata("slot-03"), " user=", actual)
	await _click(_center(load_button))
	var panel: Control = _host.get_node("Slots")
	var rows: Control = _host.get_node("Slots/Card/Rows")
	print("LOAD_PANEL visible=", panel.visible, " overlay=", _host.get("_overlay"), " children=", rows.get_children())
	var slot := await _await_button("Slots/Card/Rows/Slot3", click_deadline)
	if not slot:
		var slot_state := _host.get_node_or_null("Slots/Card/Rows/Slot3") as Button
		_fail("Formal slot 03 unavailable", [slot_state, slot_state.disabled if slot_state else null, _title_status()])
		return
	await _click(_center(slot))

	var state: Dictionary = _host.current_state()
	var reference: Dictionary = state.get("reference", state)
	print("RESTORED ", state.get("kind"), " ", reference.get("source"), " ", reference.get("scene"), " ", reference.get("step"))
	if not _host.get("_playing") or reference.get("scene") != "s01_16a.sob":
		var slot_note: Label = _host.get("_slot_note")
		_fail("The authentic archived slot did not restore to the recorded chapter", slot_note.text)
		return

	var deadline := Time.get_ticks_msec() + 60000
	var previous_signature: Array = []
	var next_input := 0
	while Time.get_ticks_msec() < deadline:
		var now := Time.get_ticks_msec()
		state = _host.current_state()
		reference = state.get("reference", state)
		var action: Dictionary = state.get("action", {})
		var current := [state.get("kind"), reference.get("scene"), reference.get("step"), action.get("command")]
		if current != previous_signature:
			print("TAIL ", current)
			previous_signature = current
		if not _host.get("_playing"):
			var title := _host.get_node("Title") as Control
			if title.visible:
				var profile: Dictionary = session.profile()
				var disk: Dictionary = STORAGE.read_profile("profile").get("payload", {})
				var disk_qualified := PROGRESS.has_return("asuka", disk.get("progress", {}))
				var arrived := PROGRESS.has_return("asuka", profile)
				print("RETURN title=", title.visible, " asuka=", arrived, " disk=", disk_qualified,
					" read_lines=", _host.get("_navigation").history_size())
				if not arrived or not disk_qualified:
					_fail("Returned to title without both live and persisted Asuka qualification", profile.get(PROGRESS.BANK))
					return
				if FileAccess.get_sha256(ARCHIVED_SLOT) != ARCHIVED_SHA:
					_fail("The private copy of the input slot was revised unexpectedly")
					return
				print("PASS authentic qualification: archived slot, actual UI restore, actual end return, persisted Asuka Good End")
				quit()
				return
		elif state.get("kind") == "choice":
			_fail("The tail reached a choice absent from the recorded checkpoint", current)
			return
		elif now >= next_input:
			if state.get("kind") == "line":
				var next := _host.get_node("Story/Dialogue/Next") as Button
				if next.is_visible_in_tree() and not next.disabled:
					await _click(_center(next))
				else:
					await _enter()
			elif state.get("kind") in ["end", "title"]:
				var exit_story := _host.get_node("Story/Status/Return") as Button
				if exit_story.is_visible_in_tree() and not exit_story.disabled:
					await _click(_center(exit_story))
			elif _host.get("_presentation").movie_active():
				await _enter()
			next_input = now + 80
		await process_frame
	_fail("Authentic tail did not return within 60 s", previous_signature)


func _await_button(path: NodePath, deadline: int) -> Button:
	while Time.get_ticks_msec() < deadline:
		var button := _host.get_node_or_null(path) as Button
		if button and button.is_visible_in_tree() and not button.disabled:
			await process_frame
			await process_frame
			return button
		await process_frame
	return null


func _center(view: Control) -> Vector2:
	return view.get_global_transform_with_canvas() * (view.size * 0.5)


func _title_status() -> String:
	var label: Label = _host.get("_title_status")
	return label.text if label else ""


func _click(point: Vector2) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	root.push_input(motion, true)
	var press := InputEventMouseButton.new()
	press.button_index = MOUSE_BUTTON_LEFT
	press.position = point
	press.global_position = point
	press.pressed = true
	press.button_mask = MOUSE_BUTTON_MASK_LEFT
	root.push_input(press, true)
	await process_frame
	var release := press.duplicate() as InputEventMouseButton
	release.pressed = false
	release.button_mask = 0
	root.push_input(release, true)
	await process_frame


func _enter() -> void:
	var press := InputEventKey.new()
	press.keycode = KEY_ENTER
	press.physical_keycode = KEY_ENTER
	press.pressed = true
	root.push_input(press, true)
	await process_frame
	var release := press.duplicate() as InputEventKey
	release.pressed = false
	root.push_input(release, true)


func _fail(message: String, detail: Variant = null) -> void:
	printerr("FAIL: ", message, " ", detail)
	quit(1)
