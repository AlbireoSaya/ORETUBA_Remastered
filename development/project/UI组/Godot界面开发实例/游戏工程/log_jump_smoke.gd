extends RefCounted

const Story = preload("res://story.gd")

var _game: Control
var _viewport: Viewport
var _dialogue: Control
var _message: Label
var _history: Control
var _scroll: ScrollContainer
var _entries: Control
var _confirm: Control
var _failures := PackedStringArray()


func run(game: Control) -> void:
	_game = game
	_viewport = game.get_viewport()
	var profile := OS.get_environment("WINGLESS_SMOKE_PROFILE").replace("\\", "/").to_lower()
	var settings_path := ProjectSettings.globalize_path("user://settings.cfg").replace("\\", "/").to_lower()
	if profile.is_empty() or not settings_path.begins_with(profile + "/") or FileAccess.file_exists("user://settings.cfg"):
		push_error("VN_LOG_JUMP_FAIL requires a fresh isolated profile")
		game.get_tree().quit(1)
		return

	_dialogue = game.get_node("Dialogue")
	_message = game.get_node("Dialogue/Message")
	_history = game.get_node("LogOverlay")
	_scroll = _history.get_node("Card/Scroll")
	_entries = _scroll.get_node("Entries")
	_confirm = _history.get_node("Confirm")
	await _layout()
	_check(game.get_node("TitlePage").visible, "normal entry shows title")
	_click(game.get_node("TitlePage/Card/Start"))
	await _test_graph()
	await _test_history()

	await game.get_tree().create_timer(0.28).timeout
	for failure in _failures:
		push_error("VN_LOG_JUMP_FAIL " + failure)
	if _failures.is_empty():
		print("VN_LOG_JUMP_SMOKE_OK")
	game.get_tree().quit(int(not _failures.is_empty()))


func _test_graph() -> void:
	var flow: Control = _game.get_node("FlowOverlay")
	var canvas: Control = flow.get_node("Card/Viewport/Canvas")
	var confirm: Control = flow.get_node("Confirm")
	var alley: Button = canvas.get_node("Alley")
	var station: Button = canvas.get_node("Station")
	_check(_dialogue.visible and _message.text == Story.OPENING[0]["text"], "start enters opening")
	var opening := _message.text
	_key(KEY_F)
	await _layout()
	_check(flow.visible and alley.disabled and station.disabled, "unvisited branches are locked")
	_check(canvas.get_node("AlleyEnd").disabled and canvas.get_node("StationEnd").disabled, "unvisited endings are locked")
	await _test_preview(flow, canvas, opening)
	_click(alley)
	_check(flow.visible and not confirm.visible and _dialogue.visible and _message.text == opening, "pointer click on locked node does not open a confirm or jump")
	_key(KEY_F)

	for _line in Story.OPENING:
		_advance()
	_check(_game.get_node("Choice").visible, "natural opening reaches choice")
	var left_route: String = Story.ROUTE_ORDER[0]
	var left_lines: Array = Story.ROUTES[left_route]["lines"]
	_click(_game.get_node("Choice/First"))
	_check(_message.text == left_lines[0]["text"], "natural choice enters the left branch")
	_advance()
	_check(_message.text == left_lines[1]["text"], "moves away from branch entry before checking jump")
	_key(KEY_F)
	await _layout()
	_check(flow.visible and not alley.disabled and station.disabled, "actual branch entry only unlocks the visited branch")
	var graph_transform := canvas.get_global_transform()
	var current_branch_line := _message.text
	_click(alley)
	var prompt: Label = confirm.get_node("Card/Question")
	_check(confirm.visible and flow.visible and prompt.text == "是否跳转到对应剧情节点？", "reached node opens the exact question before jumping")
	_check(confirm.get_node("Card/Yes").text == "是" and confirm.get_node("Card/No").text == "否", "flow confirm offers Yes and No")
	_click(confirm.get_node("Card/No"))
	_check(not confirm.visible and flow.visible and canvas.get_global_transform() == graph_transform and _message.text == current_branch_line, "No preserves graph and reading")
	_click(alley)
	_check(confirm.visible, "reached node can reopen confirm")
	_mouse(MOUSE_BUTTON_RIGHT, confirm.get_global_rect().get_center())
	_check(not confirm.visible and flow.visible and _message.text == current_branch_line, "right button cancels without closing the graph")
	_click(alley)
	_check(confirm.visible and _message.text == current_branch_line, "jump has not occurred before Yes")
	_click(confirm.get_node("Card/Yes"))
	_check(not confirm.visible and not flow.visible and _dialogue.visible and _message.text == left_lines[0]["text"], "Yes returns to reached branch entry")
	for index in range(left_lines.size() - 1):
		_check(_message.text == left_lines[index]["text"], "normal continuation after reached-node jump")
		_advance()
	print("VN_VISITED_GRAPH checked lock, actual unlock, No, right cancel, Yes, and continuation")


func _test_preview(flow: Control, canvas: Control, opening: String) -> void:
	var preview: Control = flow.get_node("Preview")
	var preview_message: Label = preview.get_node("Dialogue/Message")
	var voice: AudioStreamPlayer = _game.get_node("Voice")
	var line_progress := _message.visible_characters
	var count := _entries.get_child_count()

	_hover(canvas.get_node("Common"))
	var first := await _await_preview_text(preview, preview_message, Story.OPENING[0]["text"], 2000)
	var second := await _await_preview_text(preview, preview_message, Story.OPENING[1]["text"], 4300)
	_check(first and second, "hover on reached node plays a changing story preview")
	_check(_message.text == opening and _message.visible_characters == line_progress and _entries.get_child_count() == count and not voice.playing, "preview leaves reading, history, and main voice untouched")

	var station: Button = canvas.get_node("Station")
	_hover(station)
	await _layout()
	_check(preview.visible and preview.get_node("Locked").visible and station.disabled, "locked node hover shows its lock")
	_check(not preview.is_processing() and not preview.get_node("Scene").visible and not preview.get_node("Dialogue").visible and not preview.get_node("Choice").visible and not preview.get_node("Ending").visible, "locked preview shows only the lock")
	_check(preview_message.text.is_empty() and preview.get_node("Dialogue/Speaker").text.is_empty() and preview.get_node("Scene/Portrait").texture == null and preview.get_node("Ending/Title").text.is_empty() and not voice.playing, "switching to lock clears the playing preview")
	_check(canvas.get_node("StationEnd/Title").text == "结局未揭晓", "unreached ending name stays hidden")
	_hover(flow.get_node("Card/Close"))
	await _layout()
	_check(not preview.visible, "leaving a locked node hides its preview")
	_hover(canvas.get_node("Common"))
	var restarted := await _await_preview_text(preview, preview_message, Story.OPENING[0]["text"], 2000)
	_check(restarted, "reentering an unlocked node starts its excerpt")
	_hover(flow.get_node("Card/Close"))
	await _layout()
	_check(not preview.visible and not preview.is_processing() and flow.visible and _message.text == opening, "leaving a playing node hides and stops the preview")
	print("VN_GRAPH_PREVIEW checked timeline, locked-only icon, and pointer leave")


func _await_preview_text(preview: Control, message: Label, expected: String, timeout_ms: int) -> bool:
	var deadline := Time.get_ticks_msec() + timeout_ms
	while Time.get_ticks_msec() < deadline:
		if preview.visible and message.text == expected:
			return true
		await _game.get_tree().create_timer(0.06).timeout
	return false


func _hover(control: Control) -> void:
	_pointer_motion(control.get_global_rect().get_center())


func _test_history() -> void:
	var voice: AudioStreamPlayer = _game.get_node("Voice")
	var speaker: Label = _game.get_node("Dialogue/Speaker")
	var portrait: TextureRect = _game.get_node("Portrait")
	var replay: Button = _game.get_node("Dialogue/Replay")
	var prior_line := _message.text

	_key(KEY_L)
	await _layout()
	var count := _entries.get_child_count()
	var bar := _scroll.get_v_scroll_bar()
	var latest := bar.value
	_check(_history.visible and count >= Story.OPENING.size(), "history opens with played entries")
	_wheel_up(_scroll.get_global_rect().get_center())
	await _layout()
	var before_cancel := bar.value
	_check(before_cancel < latest, "cancel is checked away from latest scroll position")
	var visible_jump: Button
	for entry in _entries.get_children():
		var button: Button = entry.get_node("Row/Jump")
		if _scroll.get_global_rect().grow(-4).has_point(button.get_global_rect().get_center()):
			visible_jump = button
			break
	_check(visible_jump != null, "a log jump button is visible while scrolled")
	if visible_jump == null:
		return
	_open_confirmation(visible_jump)
	_click(_confirm.get_node("Card/No"))
	await _layout()
	_check(not _confirm.visible and _history.visible and is_equal_approx(bar.value, before_cancel), "No restores exact log position")
	_check(_message.text == prior_line and _entries.get_child_count() == count, "No leaves reading and history untouched")

	_key(KEY_HOME)
	await _layout()
	if not _open_entry(1):
		return
	_click(_confirm.get_node("Card/Yes"))
	_check(not _confirm.visible and not _history.visible and _dialogue.visible, "Yes exits to dialogue")
	_check(_message.text == Story.OPENING[1]["text"] and _message.visible_characters == -1 and speaker.text == Story.OPENING[1]["speaker"], "voiced entry restores its own speaker and full line")
	_check(portrait.texture != null and portrait.texture.resource_path.ends_with("/asuka.png"), "voiced entry restores its recorded portrait")
	_check(_entries.get_child_count() == count, "voiced confirmation preserves history without another entry")
	_check(voice.playing and voice.stream != null and voice.stream.resource_path.ends_with("/voice_a.ogg") and voice.get_playback_position() < 0.15, "voice A restarts from its beginning")
	await _game.get_tree().create_timer(0.24).timeout
	var position := voice.get_playback_position()
	_check(position > 0.04, "rewound voice A advances from zero")

	_key(KEY_L)
	await _layout()
	_key(KEY_HOME)
	await _layout()
	if not _open_entry(3):
		return
	_click(_confirm.get_node("Card/Yes"))
	_check(not _confirm.visible and not _history.visible and _dialogue.visible, "silent confirmation returns to dialogue")
	_check(_message.text == Story.OPENING[3]["text"] and _message.visible_characters == -1 and speaker.text == Story.OPENING[3]["speaker"], "silent entry restores its own speaker and full line")
	_check(portrait.texture != null and portrait.texture.resource_path.ends_with("/asuka_alt.png"), "silent entry restores its recorded portrait")
	_check(not voice.playing and voice.stream == null and not replay.visible, "silent jump stops mismatched audio")
	_check(_entries.get_child_count() == count, "silent confirmation preserves history without another entry")
	_advance()
	_check(_message.text == Story.OPENING[4]["text"] and _entries.get_child_count() == count + 1, "advance after silent jump displays and records the next line")
	_key(KEY_F)
	await _layout()
	var reached: Button = _game.get_node("FlowOverlay/Card/Viewport/Canvas/Alley")
	_check(not reached.disabled and reached.get_node("Status").text == "已走过", "rewinding history retains actual exploration")
	_key(KEY_F)
	print("VN_HISTORY_JUMP checked No, restart A at %.3f, silent restore, and next line" % position)


func _open_entry(index: int) -> bool:
	if index >= _entries.get_child_count():
		_check(false, "entry to restore exists")
		return false
	var button: Button = _entries.get_child(index).get_node("Row/Jump")
	var inside := _scroll.get_global_rect().has_point(button.get_global_rect().get_center())
	_check(inside, "entry to restore is visible")
	if not inside:
		return false
	_open_confirmation(button)
	return _confirm.visible


func _open_confirmation(button: Button) -> void:
	_click(button)
	var prompt: Label = _confirm.get_node("Card/Prompt")
	_check(
		_confirm.visible
		and prompt.text == "是否跳转到对应位置？"
		and _confirm.get_node("Card/Yes").text == "是"
		and _confirm.get_node("Card/No").text == "否",
		"confirmation has exact question and yes/no buttons"
	)


func _advance() -> void:
	if _message.visible_characters != -1:
		_key(KEY_SPACE)
	_key(KEY_SPACE)


func _layout() -> void:
	await _game.get_tree().process_frame
	await _game.get_tree().process_frame


func _check(value: bool, description: String) -> void:
	if not value:
		_failures.append(description)


func _key(code: Key) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.pressed = true
	_viewport.push_input(event, true)
	event = event.duplicate()
	event.pressed = false
	_viewport.push_input(event, true)


func _click(control: Control) -> void:
	var point := control.get_global_rect().get_center()
	_pointer_motion(point)
	_mouse(MOUSE_BUTTON_LEFT, point)


func _pointer_motion(point: Vector2) -> void:
	var move := InputEventMouseMotion.new()
	move.position = point
	move.global_position = point
	_viewport.push_input(move, true)


func _wheel_up(point: Vector2) -> void:
	_mouse(MOUSE_BUTTON_WHEEL_UP, point)


func _mouse(button: MouseButton, point: Vector2) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = button
	event.position = point
	event.global_position = point
	event.pressed = true
	_viewport.push_input(event, true)
	event = event.duplicate()
	event.pressed = false
	_viewport.push_input(event, true)
