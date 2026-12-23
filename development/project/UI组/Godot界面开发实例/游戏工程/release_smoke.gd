extends RefCounted

const Story = preload("res://story.gd")

var _failures := PackedStringArray()
var _viewport: Viewport
var _message: Label


func run(game: Control) -> void:
	var tree := game.get_tree()
	_viewport = game.get_viewport()
	_message = game.get_node("Dialogue/Message")
	var dialogue: Control = game.get_node("Dialogue")
	var title: Control = game.get_node("TitlePage")
	var settings: Control = game.get_node("SettingsOverlay")
	var toggle: CheckButton = settings.get_node("Card/VoiceContinue")
	var title_settings: Button = title.get_node("Card/Settings")
	var reading_settings: Button = game.get_node("Tools/Settings")
	var log_overlay: Control = game.get_node("LogOverlay")
	var flow: Control = game.get_node("FlowOverlay")
	var voice: AudioStreamPlayer = game.get_node("Voice")
	var replay: Button = game.get_node("Dialogue/Replay")
	var left_choice: Button = game.get_node("Choice/First")
	var restart: Button = game.get_node("Ending/Restart")

	var profile := OS.get_environment("WINGLESS_SMOKE_PROFILE").replace("\\", "/").to_lower()
	var settings_path := ProjectSettings.globalize_path("user://settings.cfg").replace("\\", "/").to_lower()
	if profile.is_empty() or not settings_path.begins_with(profile + "/") or FileAccess.file_exists("user://settings.cfg"):
		push_error("VN_RELEASE_SMOKE_FAIL requires a fresh isolated profile")
		tree.quit(1)
		return

	await tree.process_frame
	_check(title.visible and not dialogue.visible and not voice.playing, "normal launch is on title")
	_click(title_settings)
	_check(settings.visible and toggle.button_pressed, "title opens settings with carryover on")
	_right(settings, true)
	_check(title.visible and not dialogue.visible, "right-click from settings returns to title")
	_click(title.get_node("Card/Start"))
	_check(dialogue.visible and not title.visible and _message.text == Story.OPENING[0]["text"], "start enters the story")
	var first_line := _message.text
	var first_progress := _message.visible_characters
	_key(KEY_L)
	_check(log_overlay.visible, "log opens")
	_right(log_overlay, true)
	_check(dialogue.visible and _message.text == first_line and _message.visible_characters == first_progress, "log right-click restores the reading position")
	_key(KEY_F)
	_check(flow.visible, "flow opens")
	_right(flow, true)
	_check(dialogue.visible and _message.text == first_line and _message.visible_characters == first_progress, "flow right-click restores the reading position")
	_right(_message, false)
	_check(dialogue.visible and not title.visible and _message.text == first_line and _message.visible_characters == first_progress, "bare right-click does not advance or return to title")
	_click(reading_settings)
	_check(settings.visible, "settings opens while reading")
	_right(settings, true)
	_check(dialogue.visible and not title.visible and _message.text == first_line and _message.visible_characters == first_progress, "settings right-click restores reading")
	print("VN_RELEASE_PAGES_OK title settings reading log flow")

	_advance()
	var clip_a := voice.stream
	_check(_is_clip(voice, "voice_a.ogg"), "voice A starts on its line")
	await tree.create_timer(0.23).timeout
	var pos_a := voice.get_playback_position()
	_check(pos_a > 0.05, "voice A playback is advancing")
	_advance()
	_check(_message.text == Story.OPENING[2]["text"] and voice.playing and voice.stream == clip_a, "silent line carries voice A")
	_check(not replay.visible, "silent line has no replay button")
	_key(KEY_R)
	_check(voice.get_playback_position() >= pos_a - 0.02, "R on silent line does not restart voice A")

	for _i in range(2, Story.OPENING.size()):
		_advance()
	_check(left_choice.is_visible_in_tree() and voice.playing and voice.stream == clip_a, "choice retains voice A")
	_click(left_choice)
	_check(voice.playing and voice.stream == clip_a, "silent branch entry retains voice A")
	_advance()
	var clip_b := voice.stream
	_check(_is_clip(voice, "voice_b.ogg") and clip_b != clip_a, "voice B immediately replaces A")
	if clip_b != null:
		_advance()
		_check(voice.playing and voice.stream == clip_b, "voice B also carries into silence")
		await tree.create_timer(clip_b.get_length() + 0.18).timeout
		_check(not voice.playing, "carried voice B ends by itself")
	print("VN_RELEASE_VOICE_OK A=%.3f replacement=B natural-end" % pos_a)

	_click(reading_settings)
	_check(settings.visible, "reading settings can disable voice carryover")
	_click(toggle)
	_check(not toggle.button_pressed, "voice carryover can be turned off")
	var saved := ConfigFile.new()
	var loaded := saved.load("user://settings.cfg")
	_check(loaded == OK and saved.get_value("audio", "continue_voice", true) == false, "off preference saved to isolated profile")
	_right(settings, true)

	var left: String = Story.ROUTE_ORDER[0]
	for _i in range(2, Story.ROUTES[left]["lines"].size()):
		_advance()
	_check(restart.is_visible_in_tree(), "route reaches restart control")
	_click(restart)
	_advance()
	_check(_is_clip(voice, "voice_a.ogg"), "off setting still plays a voiced line")
	_advance()
	_check(not voice.playing and voice.stream == null, "off setting stops immediately on a silent line")
	print("VN_RELEASE_SETTING_OK isolated-save off-stops")

	await tree.create_timer(0.28).timeout
	for failure in _failures:
		push_error("VN_RELEASE_SMOKE_FAIL " + failure)
	if _failures.is_empty():
		print("VN_RELEASE_SMOKE_OK")
	tree.quit(int(not _failures.is_empty()))


func _is_clip(voice: AudioStreamPlayer, filename: String) -> bool:
	return voice.playing and voice.stream != null and voice.stream.resource_path.ends_with("/" + filename)


func _check(result: bool, label: String) -> void:
	if not result:
		_failures.append(label)


func _advance() -> void:
	if _message.visible_characters != -1:
		_key(KEY_SPACE)
	_key(KEY_SPACE)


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
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	_viewport.push_input(motion, true)
	_button(MOUSE_BUTTON_LEFT, point, true)
	_button(MOUSE_BUTTON_LEFT, point, false)


func _right(control: Control, closes: bool) -> void:
	var point := control.get_global_rect().get_center()
	_button(MOUSE_BUTTON_RIGHT, point, true)
	_check(control.is_visible_in_tree(), "right press leaves the current page visible")
	_button(MOUSE_BUTTON_RIGHT, point, false)
	_check(control.is_visible_in_tree() != closes, "right release closes overlay only")


func _button(button: MouseButton, point: Vector2, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = button
	event.position = point
	event.global_position = point
	event.pressed = pressed
	_viewport.push_input(event, true)
