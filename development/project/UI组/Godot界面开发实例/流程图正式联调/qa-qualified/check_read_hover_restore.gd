extends SceneTree
## Positive path through the formal r27 chart and Player. Uses an authentic small OTA slot.

const PLAYER := "res://formal/player.tscn"
const ARCHIVE := "user://formal-saves/slot-02.a.save"
const ARCHIVE_SHA := "be60958dd9d1cde1e0085fbbbcf6f9461b78507c6bcca85c52d80f58c391f1b2"

var _host: Node
var _nav: Control
var _next: Button
var _seen_lines: Array[Dictionary] = []
var _requested: Array[Dictionary] = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var private_root := OS.get_environment("FLOW_QA_PRIVATE_APPDATA").replace("\\", "/").trim_suffix("/") + "/"
	if private_root.length() < 10 or not ProjectSettings.globalize_path("user://").replace("\\", "/").to_lower().begins_with(private_root.to_lower()):
		_fail("Nonisolated player directory")
		return
	if FileAccess.get_sha256(ARCHIVE) != ARCHIVE_SHA:
		_fail("Missing or modified frozen OTA slot")
		return
	root.size = Vector2i(1280, 960)
	if change_scene_to_file(PLAYER) != OK:
		_fail("Could not load formal Player")
		return
	await scene_changed
	_host = current_scene
	var load_button := await _await_button("Title/Card/Actions/Load")
	if load_button == null:
		_fail("Title could not open Load")
		return
	await _click(_point(load_button))
	var slot := await _await_button("Slots/Card/Rows/Slot2")
	if slot == null:
		_fail("Slot 02 is unavailable")
		return
	await _click(_point(slot))
	var loaded: Dictionary = _host.current_state()
	if loaded.get("kind") != "line" or loaded.get("source") != "OTA" or loaded.get("reference", {}).get("step") != "line-11":
		_fail("Authentic old OTA slot did not restore to its known line", loaded.get("reference", {}))
		return
	print("RESTORED_OLD_SLOT ", loaded.reference)
	_next = _host.get_node("Story/Dialogue/Next")
	if not await _advance_from(loaded.reference):
		_fail("Old OTA slot did not allow advancing")
		return
	var later: Dictionary = _host.current_state()
	print("ADVANCED_OLD_SLOT ", later.reference)
	_nav = _host.get("_navigation")
	var flow := _host.get_node("Story/Toolbar/Flow") as Button
	await _click(_point(flow))
	var screen: Control = _nav.get("_flow_screen")
	if not _nav.visible or screen == null:
		_fail("Story Flow button did not open the skin")
		return
	var graph := screen.get_node("Graph") as Control
	var active_page: String = screen.active_page_id()
	var node_id := "OTA:" + str(loaded.reference.scene)
	var card: Dictionary = {}
	for item: Dictionary in _nav.project_view(active_page).get("placements", []):
		if item.get("node_id") == node_id:
			card = item
			break
	if not card.get("preview_read", false) or not card.get("can_jump", false):
		_fail("The restored chapter is not a read and restorable node", [active_page, node_id, card])
		return
	graph.focus_slot(card.slot_id)
	await process_frame
	var bounds: Rect2 = graph.slot_rect(card.slot_id)
	var point := graph.get_global_transform_with_canvas() * bounds.get_center()

	var live_stage: Object = _host.get("_presentation")
	await _move(Vector2(38, 62))
	var before := _stage_snapshot(live_stage)
	var before_lines: int = _nav.history_size()
	await _move(point)
	var preview := _nav.get_node("Preview") as Control
	var deadline := Time.get_ticks_msec() + 6000
	while not preview.visible and Time.get_ticks_msec() < deadline:
		await process_frame
	var mini: Node = preview.get("_stage")
	var frames: Array = preview.get("_frames")
	var message := preview.get_node("Dialogue/Message") as RichTextLabel
	if not preview.visible or mini == null or mini == live_stage or not mini.is_visible_in_tree() or frames.is_empty():
		_fail("Hover did not produce an independent restored preview scene", [preview.visible, mini, frames.size()])
		return
	if message.text.is_empty() or message.text != str(frames[0].text):
		_fail("Preview text is absent or differs from the actual read frame")
		return
	var textures := _textures(mini)
	if textures.is_empty():
		_fail("Preview did not attach an actual visible texture")
		return
	if _host.current_state().get("reference", {}) != later.reference or _stage_snapshot(live_stage) != before or _nav.history_size() != before_lines:
		_fail("Preview changed the active story, stage snapshot, or read log")
		return
	print("PREVIEW text_chars=", message.text.length(), " frames=", frames.size(), " textures=", textures, " main_unchanged=true")

	_nav.restore_requested.connect(func(bookmark: Dictionary, replay: bool) -> void:
		_requested.append({"reference": bookmark.runtime.reference.duplicate(), "replay_voice": replay})
	)
	await _click(point)
	var confirm := _nav.get_node("Confirm/Card/Accept") as Button
	if not _nav.has_confirmation() or not confirm.visible or preview.visible or not _requested.is_empty():
		_fail("Selecting the read card did not open a distinct confirmation")
		return
	await _click(_point(confirm))
	deadline = Time.get_ticks_msec() + 23000
	var restored := {}
	while Time.get_ticks_msec() < deadline:
		var state: Dictionary = _host.current_state()
		if state.get("kind") == "blocked":
			_fail("A source gate blocked chapter restore", state.get("reference", {}))
			return
		if not _nav.visible and _host.get("_overlay") == null and state.get("kind") == "line":
			restored = state
			break
		await process_frame
	if restored.is_empty() or _requested.size() != 1 or _requested[0].reference.get("scene") != loaded.reference.scene 			or restored.reference.scene != loaded.reference.scene or restored.reference == later.reference:
		_fail("Confirm did not close the overlay and restore a distinct line in the target chapter",
			[_requested, restored.get("reference", {}), _nav.visible])
		return
	print("CONFIRMED requested=", _requested[0], " restored=", restored.reference, " chart_closed=true")

	_host.state_changed.connect(func(state: Dictionary) -> void:
		var ref: Dictionary = state.get("reference", {})
		if state.get("kind") == "line" and ref != restored.reference and not _seen_lines.has(ref):
			_seen_lines.append(ref.duplicate())
	)
	if not await _advance_from(restored.reference):
		_fail("Reading did not advance after chapter restoration", restored.reference)
		return
	var next_reference: Dictionary = _host.current_state().reference
	if _seen_lines.size() != 1 or _nav.visible:
		_fail("A single reading action did not yield exactly one unique next line", _seen_lines)
		return
	if FileAccess.get_sha256(ARCHIVE) != ARCHIVE_SHA:
		_fail("The private seed slot was changed")
		return
	print("NEXT ", next_reference, " distinct_line_events=", _seen_lines.size())
	print("PASS read hover -> affirmative restore -> one line")
	quit()


func _advance_from(reference: Dictionary) -> bool:
	if not _next.is_visible_in_tree() or _next.disabled:
		return false
	var event := InputEventKey.new()
	event.keycode = KEY_ENTER
	event.physical_keycode = KEY_ENTER
	event.pressed = true
	root.push_input(event, true)
	await process_frame
	var release := event.duplicate() as InputEventKey
	release.pressed = false
	root.push_input(release, true)
	var deadline := Time.get_ticks_msec() + 23000
	while Time.get_ticks_msec() < deadline:
		var current: Dictionary = _host.current_state()
		if current.get("kind") == "line" and current.get("reference", {}) != reference:
			return true
		if current.get("kind") in ["choice", "blocked", "end"]:
			return false
		await process_frame
	return false


func _stage_snapshot(presentation: Object) -> Array:
	var full: Dictionary = presentation.snapshot()
	return [full.get("stage", {}), full.get("ota_visual", {}), _textures(presentation)]


func _textures(parent: Node) -> Array[String]:
	var result: Array[String] = []
	var nodes: Array[Node] = [parent]
	var index := 0
	while index < nodes.size():
		var current := nodes[index]
		nodes.append_array(current.get_children())
		index += 1
		if (current is TextureRect or current is Sprite2D) and current.is_visible_in_tree() and current.texture 				and current.texture.get_width() >= 64 and current.texture.get_height() >= 64:
			result.append("%s:%dx%d" % [current.name, current.texture.get_width(), current.texture.get_height()])
	return result


func _await_button(path: NodePath) -> Button:
	var deadline := Time.get_ticks_msec() + 18000
	while Time.get_ticks_msec() < deadline:
		var button := _host.get_node_or_null(path) as Button
		if button != null and button.is_visible_in_tree() and not button.disabled:
			await process_frame
			await process_frame
			return button
		await process_frame
	return null


func _point(view: Control) -> Vector2:
	return view.get_global_transform_with_canvas() * (view.size * 0.5)


func _move(point: Vector2) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	root.push_input(motion, true)
	await process_frame


func _click(point: Vector2) -> void:
	await _move(point)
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


func _fail(message: String, detail: Variant = null) -> void:
	printerr("FAIL ", message, " ", detail)
	quit(1)
