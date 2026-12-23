extends RefCounted

const Story = preload("res://story.gd")
const MechanismSmoke = preload("res://mechanism_smoke.gd")
const ReleaseSmoke = preload("res://release_smoke.gd")
const GraphWindowSmoke = preload("res://graph_window_smoke.gd")
const LogJumpSmoke = preload("res://log_jump_smoke.gd")

var _failures := PackedStringArray()


func run(game: Control, route: String) -> void:
	if OS.get_cmdline_user_args().has("--release-log-jump"):
		var log_jump := LogJumpSmoke.new()
		await log_jump.run(game)
		return

	if OS.get_cmdline_user_args().has("--release-graph-window"):
		var graph_window := GraphWindowSmoke.new()
		await graph_window.run(game)
		return

	if OS.get_cmdline_user_args().has("--release-new"):
		var release := ReleaseSmoke.new()
		await release.run(game)
		return

	await game.get_tree().process_frame
	var start: Button = game.get_node("TitlePage/Card/Start")
	_click(game.get_viewport(), start.get_global_rect().get_center())

	if OS.get_cmdline_user_args().has("--mechanism"):
		var mechanisms := MechanismSmoke.new()
		await mechanisms.run(game)
		return

	var tree := game.get_tree()
	var viewport := game.get_viewport()
	var backdrop: TextureRect = game.get_node("Background")
	var portrait: TextureRect = game.get_node("Portrait")
	var dialogue: Panel = game.get_node("Dialogue")
	var message: Label = game.get_node("Dialogue/Message")
	var replay: Button = game.get_node("Dialogue/Replay")
	var player: AudioStreamPlayer = game.get_node("Voice")
	var choice: Panel = game.get_node("Choice")
	var ending: Panel = game.get_node("Ending")
	var ending_title: Label = game.get_node("Ending/Title")
	var restart: Button = game.get_node("Ending/Restart")
	await tree.process_frame

	_check(backdrop.texture != null, "background texture")
	_check(portrait.texture != null, "opening portrait")
	var cjk_font := message.get_theme_font("font")
	_check(cjk_font.has_char("柳".unicode_at(0)), "Chinese font")
	var initial_text := message.text
	_key(viewport, KEY_SPACE)
	_check(message.text == initial_text and message.visible_characters == -1, "space reveals")
	_key(viewport, KEY_SPACE, true)
	_check(message.text == initial_text, "held space does not advance")
	await tree.create_timer(0.45).timeout

	_click(viewport, message.get_global_rect().get_center())
	_check(message.text == Story.OPENING[1]["text"], "click advances")
	_check(replay.visible and player.playing, "voice A starts on dialogue entry")
	if player.stream != null:
		var voice_text := message.text
		var duration := player.stream.get_length()
		await tree.create_timer(0.36).timeout
		var first_position := player.get_playback_position()
		print("VOICE_START voice_a length=%.3f position=%.3f" % [duration, first_position])
		_click(viewport, replay.get_global_rect().get_center())
		await tree.create_timer(0.12).timeout
		_check(message.text == voice_text and player.playing, "replay button retains line")
		_check(
			player.get_playback_position() < first_position,
			"voice A replay returns to the start"
		)
		await tree.create_timer(duration + 0.16).timeout

	var opening_textures: Dictionary = {}
	for _line in Story.OPENING:
		if not dialogue.visible:
			break
		if portrait.texture != null:
			var path := portrait.texture.resource_path
			if not opening_textures.has(path):
				opening_textures[path] = true
				if opening_textures.size() == 2:
					await tree.create_timer(0.36).timeout
		_advance_line(viewport, message)

	_check(opening_textures.size() == 2, "both portrait expressions")
	_check(choice.visible and not dialogue.visible, "opening reaches choice")
	_key(viewport, KEY_SPACE)
	_check(choice.visible, "space does not pick a choice")
	await tree.create_timer(0.50).timeout

	var option_name := "First" if route == Story.ROUTE_ORDER[0] else "Second"
	var option: Button = choice.get_node(option_name)
	_click(viewport, option.get_global_rect().get_center())
	var route_lines: Array = Story.ROUTES[route]["lines"]
	_check(dialogue.visible and not choice.visible, "choice button opens route")
	var saw_second_voice := false
	for line: Dictionary in route_lines:
		_check(dialogue.visible and message.text == line["text"], "route dialogue: " + line["text"])
		if line.has("voice") and player.stream != null:
			saw_second_voice = true
			_check(player.playing and replay.visible, "voice B starts on dialogue entry")
			await tree.create_timer(0.30).timeout
			var duration := player.stream.get_length()
			var position := player.get_playback_position()
			_check(position > 0.0, "voice B playback advances")
			print("VOICE_START voice_b length=%.3f position=%.3f" % [duration, position])
			await tree.create_timer(duration + 0.16).timeout
		_advance_line(viewport, message)

	_check(saw_second_voice == (route == Story.ROUTE_ORDER[0]), "voice branch mapping")
	_check(ending.visible and not dialogue.visible, "route reaches ending")
	_check(ending_title.text == Story.ROUTES[route]["ending"], "route-specific ending")
	await tree.create_timer(0.70).timeout

	_click(viewport, restart.get_global_rect().get_center())
	_check(dialogue.visible and not ending.visible and not choice.visible, "restart restores reading")
	_check(message.text == initial_text, "restart restores the opening line")
	await tree.create_timer(0.36).timeout

	if _failures.is_empty():
		print("VN_SMOKE_OK route=%s ending=%s" % [route, ending_title.text])
		tree.quit()
	else:
		for failure in _failures:
			push_error("VN_SMOKE_FAIL " + failure)
		tree.quit(1)


func _check(condition: bool, description: String) -> void:
	if not condition:
		_failures.append(description)


func _advance_line(viewport: Viewport, message: Label) -> void:
	if message.visible_characters != -1:
		_key(viewport, KEY_SPACE)
	_check(message.get_line_count() <= 2, "dialogue fits the card")
	_key(viewport, KEY_SPACE)


func _key(viewport: Viewport, keycode: Key, echo := false) -> void:
	var event := InputEventKey.new()
	event.keycode = keycode
	event.echo = echo
	event.pressed = true
	viewport.push_input(event, true)
	event = event.duplicate()
	event.pressed = false
	event.echo = false
	viewport.push_input(event, true)


func _click(viewport: Viewport, point: Vector2) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	viewport.push_input(motion, true)

	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.position = point
	event.global_position = point
	event.pressed = true
	viewport.push_input(event, true)
	event = event.duplicate()
	event.pressed = false
	viewport.push_input(event, true)
