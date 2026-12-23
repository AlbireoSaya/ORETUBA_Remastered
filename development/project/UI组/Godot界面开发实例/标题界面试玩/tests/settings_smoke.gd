extends SceneTree

const SETTINGS = preload("res://system/settings.tscn")
const OUT := "res://test_evidence/system-voice-align-r02"

class InputProbe extends Node:
	var events := 0
	func _unhandled_input(event: InputEvent) -> void:
		if event is InputEventMouseButton:
			events += 1

var scene: Control
var _failed := false
var _closed := 0
var _sounds: Array[String] = []
var _changes: Array[String] = []
var _probe: InputProbe


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 960)
	if OS.get_cmdline_user_args().has("--capture"):
		root.set_flag(Window.FLAG_NO_FOCUS, true)
	change_scene_to_packed(SETTINGS)
	await scene_changed
	scene = current_scene
	scene.hover_requested.connect(func() -> void: _sounds.append("hover"))
	scene.down_requested.connect(func() -> void: _sounds.append("down"))
	scene.setting_changed.connect(func(key: String, _value: Variant) -> void: _changes.append(key))
	scene.closed.connect(func() -> void: _closed += 1)
	_probe = InputProbe.new()
	root.add_child(_probe)
	await process_frame

	_check(_find("DisplayScroll").visible, "Default page is Display")
	_check(_find("Street").texture.resource_path.ends_with("street_corner.png"), "Settings uses shared bicycle background")
	await _capture("display")
	_click(_center("Fullscreen"))
	_check(scene.settings_snapshot().window_mode == "全屏" and "window_mode" in _changes, "Window choice emits a real value")
	_click(_center("Windowed"))
	var brightness: Control = _find("brightness").get_node("Slider")
	_click(_fraction(brightness, 0.18))
	var brightness_value: float = scene.settings_snapshot().brightness
	_check(brightness_value < 0.9 and is_equal_approx(_find("PreviewImage").modulate.r, brightness_value), "Brightness is active immediately")
	var display := _scroll("DisplayScroll")
	await _wheel_check(display, brightness)
	var display_offset := display.scroll_vertical

	await _select_tab(1, "TextScroll")
	await _capture("text")
	var text_size: Control = _find("text_size").get_node("Slider")
	_click(_fraction(text_size, 0.89))
	var quote: Label = _find("PreviewQuote")
	_check(quote.get_theme_font_size("font_size") == scene.settings_snapshot().text_size and scene.settings_snapshot().text_size > 28, "Text size changes the preview")
	_check(quote.get_line_count() == quote.get_visible_line_count(), "The enlarged text preview remains fully readable")
	var pacing: Control = _find("auto_delay").get_node("Slider")
	_click(_fraction(pacing, 0.02))
	var initial_quote := quote.text
	_click(_center("StartReadingPreview"))
	var frame_time: float = scene.settings_snapshot().auto_delay
	await create_timer(frame_time + 0.25).timeout
	_check(quote.text != initial_quote, "An actual timer advances the text preview")
	await _wheel_check(_scroll("TextScroll"), text_size)

	await _select_tab(2, "AudioScroll")
	await _capture("audio")
	var master: Control = _find("master_volume").get_node("Slider")
	_click(_fraction(master, 0.61))
	var fx: Control = _find("ui_volume").get_node("Slider")
	_click(_fraction(fx, 0.69))
	_click(_center("PlayInterfaceSample"))
	var player := scene.get_node("Audition") as AudioStreamPlayer
	_check(player.playing and player.stream.resource_path == "res://assets/down.wav", "Interface test plays an actual sample")
	_check(is_equal_approx(player.volume_linear, scene.settings_snapshot().master_volume * scene.settings_snapshot().ui_volume), "Audio gain is applied")
	await _wheel_check(_scroll("AudioScroll"), master)

	await _select_tab(3, "VoiceScroll")
	for stem in ["asuka", "hiyoko", "miyako", "naru", "kobato", "ai", "misaki", "locked"]:
		_check_voice_actions(_find("Role_" + stem))
	await _capture("voice")
	var voice_scroll := _scroll("VoiceScroll")
	var first: Control = _find("Role_asuka")
	var character_slider := first.get_node("Volume") as HSlider
	_click(_fraction(character_slider, 0.49))
	var sample: Button = first.get_node("Audition")
	var audition_point := sample.get_global_rect().get_center()
	_move(audition_point)
	await _capture("voice-hover")
	_button(audition_point, true)
	_check_voice_actions(first)
	await _capture("voice-pressed")
	_check(not player.playing, "Holding the audition button does not start voice")
	_button(audition_point, false)
	var state: Dictionary = scene.settings_snapshot()
	_check(player.playing and player.stream.resource_path.ends_with("/samples/asuka.wav"), "Voice card plays the known character's original sample")
	_check(is_equal_approx(player.volume_linear, state.master_volume * state.voice_volume * state["character_volume/渡来明日香"]), "Character audition uses combined gain")
	var mute := first.get_node("Mute") as Button
	var mute_point := mute.get_global_rect().get_center()
	_move(mute_point)
	await _capture("voice-mute-hover")
	_button(mute_point, true)
	_check_voice_actions(first)
	await _capture("voice-mute-pressed")
	_button(mute_point, false)
	_check(scene.settings_snapshot()["character_muted/渡来明日香"] and sample.disabled and not player.playing, "Mute updates state and stops the matching playback")
	_check_voice_actions(first)
	_move(Vector2(85, 146))
	await _capture("voice-muted")
	_click(mute_point)

	var value_before := character_slider.value
	await _wheel_check(voice_scroll, character_slider)
	_check(voice_scroll.scroll_vertical > 0 and character_slider.value == value_before, "Wheel over the slider scrolls the list, not the volume")
	_wheel(_scroll_point(voice_scroll), MOUSE_BUTTON_WHEEL_DOWN, 50.0)
	await _settle()
	var voice_offset := voice_scroll.scroll_vertical
	_check(voice_offset > 100, "Voice contains more than a screen")
	var locked: Control = _find("Role_locked")
	var locked_play := locked.get_node("Audition") as Button
	var seen := _sounds.size()
	_click(locked_play.get_global_rect().get_center())
	_check(locked_play.disabled and _sounds.size() == seen and not player.playing, "Undiscovered audition stays disabled and silent")
	for stem in ["asuka", "hiyoko", "miyako", "naru", "kobato", "ai", "misaki"]:
		var authentic := _find("Role_" + stem).get_node("Audition") as Button
		_check(not authentic.disabled, "Audition exists for " + stem)
	await _capture("voice-scrolled")

	await _select_tab(4, "MouseScroll")
	await _capture("mouse")
	_click(_find("wheel_up_log").get_node("Toggle").get_global_rect().get_center())
	_click(_find("wheel_down_advance").get_node("Toggle").get_global_rect().get_center())
	_check(scene.settings_snapshot().wheel_up_log and scene.settings_snapshot().wheel_down_advance, "Mouse options emit both real wheel behaviors")
	await _wheel_check(_scroll("MouseScroll"), _find("wheel_up_log").get_node("Toggle"))

	await _select_tab(0, "DisplayScroll")
	_check(display.scroll_vertical == display_offset, "Display preserves its own scroll position")
	await _select_tab(3, "VoiceScroll")
	_check(voice_scroll.scroll_vertical == voice_offset, "Voice preserves its separate scroll position")
	var count_before := _changes.size()
	scene.apply_settings({"brightness": 0.4, "master_volume": 0.75, "character_volume/渡来明日香": 0.27})
	_check(_changes.size() == count_before and scene.settings_snapshot().brightness == 0.7
		and is_equal_approx(character_slider.value, 0.27), "Applying settings does not emit changes and clamps input")
	var ignored_before := _probe.events
	_wheel(Vector2(84, 149), MOUSE_BUTTON_WHEEL_DOWN)
	_check(_probe.events == ignored_before, "Wheel outside the pane is captured by the modal")

	var back := _center("Back")
	_move(back)
	_button(back, true)
	_move(Vector2(100, 800), MOUSE_BUTTON_MASK_LEFT)
	_move(back, MOUSE_BUTTON_MASK_LEFT)
	_button(back, false)
	_check(scene.visible and _closed == 0, "Dragging Return out and back cancels the original press")
	_click(back)
	_check(not scene.visible and _closed == 1 and not player.playing, "Return closes one time and stops preview")
	scene.open_settings("文本")
	await process_frame
	_escape()
	_check(not scene.visible and _closed == 2, "Escape also closes one time")
	await create_timer(0.40).timeout
	if not _failed:
		print("PASS settings: five tabs, genuine previews, mounted speaker WAVs, gains, mute, scrolling, independent offsets and modal closure")
		print("PASS Voice action alignment: eight pairs, 85×33, 8 px gap, common insets through held/selected/disabled, captions fit at 100%")
	quit(1 if _failed else 0)


func _check_voice_actions(card: Control) -> void:
	var mute := card.get_node("Mute") as Button
	var audition := card.get_node("Audition") as Button
	var value := card.get_node("Value") as Label
	var font := value.get_theme_font("font")
	var value_end := value.position.x + font.get_string_size("100%", HORIZONTAL_ALIGNMENT_LEFT, -1, value.get_theme_font_size("font_size")).x
	_check(mute.size == Vector2(85, 33) and audition.size == mute.size and mute.position.y == audition.position.y,
		"Voice actions share size and vertical edges for " + str(card.name))
	_check(value_end <= mute.position.x and is_equal_approx(audition.position.x - mute.get_rect().end.x, 8.0)
		and audition.get_rect().end.x < card.size.x and audition.get_rect().end.y <= card.size.y - 23.0,
		"Volume at 100%, actions and card border stay separated for " + str(card.name))
	for button: Button in [mute, audition]:
		var font_size := button.get_theme_font_size("font_size")
		var longest_caption := "暂无试听" if button == audition else "已静音"
		var caption_width := button.get_theme_font("font").get_string_size(longest_caption, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
		_check(caption_width <= button.size.x - 8.0, "Longest Voice action caption fits in full")
		for state in ["normal", "hover", "pressed", "hover_pressed", "disabled"]:
			var face := button.get_theme_stylebox(state)
			_check(face.get_margin(SIDE_LEFT) == 4 and face.get_margin(SIDE_RIGHT) == 4
				and face.get_margin(SIDE_TOP) == 1 and face.get_margin(SIDE_BOTTOM) == 5,
				"Voice action keeps the same text baseline in " + state)


func _select_tab(index: int, expected: String) -> void:
	_click(_center("Nav" + str(index)))
	await process_frame
	var page := _scroll(expected)
	_check(page.visible, "Selected " + expected)
	var rect := page.get_global_rect()
	_check(rect.position.y >= 148.0 and rect.end.y <= 870.0 and rect.end.x <= 1280.0, "Scrolling region stays between header and footer")
	var content: Control = page.find_child("Content", true, false)
	for child in content.get_children():
		var item := child as Control
		_check(item.get_global_rect().end.x <= rect.end.x, "Page content width fits " + expected)
	var nav: Control = _find("Nav" + str(index))
	_check(nav.get_global_rect().end.x <= rect.position.x, "Fixed navigation and scrolling pane don't overlap")


func _wheel_check(page: ScrollContainer, control: Control) -> void:
	var bar := page.get_v_scroll_bar()
	var maximum := maxf(0.0, bar.max_value - bar.page)
	var offset := bar.value
	var count := _probe.events
	var point := control.get_global_rect().get_center()
	_wheel(point, MOUSE_BUTTON_WHEEL_DOWN)
	var advanced := 0.0
	await process_frame
	await process_frame
	advanced = bar.value
	await _settle()
	if maximum > 0.0:
		_check(bar.value > offset and bar.value <= maximum, "Page scroll advances within the viewport")
		print(page.name, " scroll ", offset, " -> ", advanced, " -> ", bar.value, " / ", maximum)
	else:
		_check(bar.value == 0.0, "A short page stops at its boundary")
		print(page.name, " scroll boundary for short content")
	_check(_probe.events == count, "Wheel is consumed above controls")


func _scroll_point(page: ScrollContainer) -> Vector2:
	var bounds := page.get_global_rect()
	return bounds.position + Vector2(14, 24)


func _settle() -> void:
	await create_timer(0.24).timeout


func _scroll(node_name: String) -> ScrollContainer:
	return _find(node_name) as ScrollContainer


func _find(node_name: String) -> Control:
	return scene.find_child(node_name, true, false) as Control


func _center(node_name: String) -> Vector2:
	return _find(node_name).get_global_rect().get_center()


func _fraction(control: Control, t: float) -> Vector2:
	var rect := control.get_global_rect()
	return rect.position + Vector2(rect.size.x * t, rect.size.y * 0.5)


func _capture(key: String) -> void:
	if not OS.get_cmdline_user_args().has("--capture"):
		return
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	DirAccess.make_dir_recursive_absolute(OUT)
	var frame := root.get_texture().get_image()
	_check(frame.save_png(OUT.path_join("settings-%s.png" % key)) == OK, "Capture " + key)


func _click(at: Vector2) -> void:
	_move(at)
	_button(at, true)
	_button(at, false)


func _button(at: Vector2, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = at
	event.global_position = at
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = pressed
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
	root.push_input(event, true)


func _move(at: Vector2, mask := 0) -> void:
	var event := InputEventMouseMotion.new()
	event.position = at
	event.global_position = at
	event.button_mask = mask
	root.push_input(event, true)


func _wheel(at: Vector2, button: MouseButton, factor := 1.0) -> void:
	for pressed: bool in [true, false]:
		var event := InputEventMouseButton.new()
		event.position = at
		event.global_position = at
		event.button_index = button
		event.pressed = pressed
		event.factor = factor
		root.push_input(event, true)


func _escape() -> void:
	var event := InputEventKey.new()
	event.keycode = KEY_ESCAPE
	event.pressed = true
	root.push_input(event, true)


func _check(condition: bool, issue: String) -> void:
	if not condition:
		_failed = true
		printerr("FAIL settings: ", issue)
