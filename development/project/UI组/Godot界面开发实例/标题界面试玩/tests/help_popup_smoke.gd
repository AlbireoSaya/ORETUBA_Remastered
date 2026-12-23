extends SceneTree

const Help = preload("res://system/help/help_popup.tscn")
const OPAQUE_BG = preload("res://system/assets/street_corner.png")
const CAPTION := "这是一段排版演示文字。较长的说明会自动折行，文字和纸张边缘之间会留出呼吸空间。\n\n说明较长时，可以滚动阅读下面的段落。"

var _popup: Control
var _under: Button
var _under_actions := 0
var _under_wheel := 0
var _events: Array[String] = []
var _fails := 0


func _initialize() -> void:
	if "--capture" in OS.get_cmdline_user_args():
		root.set_flag(Window.FLAG_NO_FOCUS, true)
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 960)
	var scene := Control.new()
	scene.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(scene)
	var backdrop := TextureRect.new()
	backdrop.texture = OPAQUE_BG
	backdrop.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	backdrop.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
	backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	scene.add_child(backdrop)
	_under = Button.new()
	_under.text = "页面按钮"
	_under.position = Vector2(36.0, 62.0)
	_under.size = Vector2(160.0, 52.0)
	scene.add_child(_under)
	_under.pressed.connect(func() -> void: _under_actions += 1)
	_under.gui_input.connect(func(event: InputEvent) -> void:
		if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_under_wheel += 1
	)
	_popup = Help.instantiate()
	scene.add_child(_popup)
	_popup.hover_requested.connect(func() -> void: _events.append("hover"))
	_popup.down_requested.connect(func() -> void: _events.append("down"))
	_popup.closed.connect(func() -> void: _events.append("closed"))
	await process_frame
	var args := OS.get_cmdline_user_args()
	if "--capture" in args:
		await _capture()
	else:
		var path := ""
		for arg: String in args:
			if arg.begins_with("--config="):
				path = arg.trim_prefix("--config=")
		_popup.set_seen_storage(path)
		if "--read-persistence" in args:
			_check(not _popup.offer_first_visit("save", "提示", CAPTION), "Second Godot process reads save acknowledgement")
			_check(not _popup.offer_first_visit("load", "提示", CAPTION), "Second Godot process reads load acknowledgement")
			_check(_popup.open_help("注释", CAPTION), "Persisted help does not suppress optional annotation")
			_popup.close()
		else:
			await _interact(path)
	print("HelpPopup smoke: failures=%d under_actions=%d under_wheel=%d events=%s" % [_fails, _under_actions, _under_wheel, _events])
	quit(0 if _fails == 0 else 1)


func _interact(path: String) -> void:
	_check(not _popup.offer_first_visit("save", "提示", "  \n\t "), "Empty copy cannot open help")
	if not path.is_empty():
		_check(not FileAccess.file_exists(path), "Empty copy did not create a preferences file")
	_under.grab_focus()
	var long_body := ("%s\n\n" % CAPTION).repeat(14)
	_check(_popup.offer_first_visit("save", "温馨提示", long_body), "First eligible visit opens")
	_check(root.gui_get_focus_owner() == _under, "Opening prompt does not take keyboard focus")
	_check(not _popup.open_help("另一条注释", "不应该盖住已打开的浮窗"), "Repeat open cannot replace current prompt")
	var close: Button = _popup.get_node("Panel/Close")
	_check(close.text == "知道了", "First-visit confirmation copy")
	var away := _under.get_global_rect().get_center()
	_click(away)
	_mouse(away, MOUSE_BUTTON_WHEEL_DOWN, true)
	_key(KEY_ENTER, false)
	_check(_popup.visible and _under_actions == 0 and _under_wheel == 0, "Backdrop blocks underlying clicks, wheel and key release")
	InputMap.add_action("help_host_probe")
	var custom := InputEventAction.new()
	custom.action = "help_host_probe"
	custom.pressed = true
	root.push_input(custom, true)
	_check(root.is_input_handled(), "A custom translated action cannot reach the host")
	InputMap.erase_action("help_host_probe")
	var scroll: ScrollContainer = _popup.get_node("Panel/Scroll")
	var point := scroll.get_global_rect().get_center()
	var bar := scroll.get_v_scroll_bar()
	await process_frame
	await process_frame
	_check(bar.max_value > bar.page and is_zero_approx(bar.value), "Long content wraps and opens at top")
	_mouse(point, MOUSE_BUTTON_WHEEL_DOWN, true)
	await create_timer(0.05).timeout
	_check(bar.value > 0.0 and bar.value < 74.0, "Wheel scrolls through intermediate frame")
	await create_timer(0.21).timeout
	_check(is_equal_approx(bar.value, 74.0), "Full wheel movement settled at one detent")
	_key(KEY_END, true)
	await create_timer(0.21).timeout
	_check(is_equal_approx(bar.value, bar.max_value - bar.page), "Keyboard can read to content bottom")

	_key(KEY_ESCAPE, true)
	_key(KEY_ESCAPE, false)
	_check(not _popup.visible and _events == ["closed"], "Escape dismisses once without replaying host commands")
	_check(_popup.offer_first_visit("save", "", CAPTION), "Cancelled first tip is offered again")
	_check(_popup.get_node("Panel/Title").text == "温馨提示" and is_zero_approx(bar.value), "Default title works and reopened scroll resets")
	_mouse(away, MOUSE_BUTTON_RIGHT, true)
	_mouse(away, MOUSE_BUTTON_RIGHT, false)
	_check(not _popup.visible, "Right click dismisses")
	if not path.is_empty():
		_check(not FileAccess.file_exists(path), "Cancel does not save read status")
	_check(_popup.offer_first_visit("save", "", CAPTION), "Tip can be offered after both cancellation mechanisms")
	var button_point := close.get_global_rect().get_center()
	_move(away)
	_move(button_point)
	var event_start := _events.size()
	_mouse(button_point, MOUSE_BUTTON_LEFT, true)
	_check(_popup.visible and _events.slice(event_start) == ["down"], "Physical press sounds and waits for release")
	_mouse(button_point, MOUSE_BUTTON_LEFT, false)
	_check(not _popup.visible and _events.slice(event_start) == ["down", "closed"], "Release confirms without a second sound")
	_check(not _popup.offer_first_visit("save", "", CAPTION), "Confirmed page cannot reoffer in session")
	_check(_popup.offer_first_visit("load", "", CAPTION), "Each page has its own read state")
	_key(KEY_ENTER, true)
	_key(KEY_ENTER, false)
	_check(not _popup.visible and _under_actions == 0, "Keyboard acknowledgement does not activate underlying focus")
	for index in range(2):
		_check(_popup.open_help("注释", "第%d次打开" % (index + 1)), "Ordinary help remains repeatable")
		_check(close.text == "关闭", "Annotation close action")
		_popup.close(true)
	if not path.is_empty():
		var config := ConfigFile.new()
		_check(config.load(path) == OK and config.get_value("seen", "save", false) == true and config.get_value("seen", "load", false) == true,
			"Both pages are persisted atomically in the dedicated file")


func _capture() -> void:
	var out := ProjectSettings.globalize_path("res://../温馨提示底图/第01版")
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with("--output="):
			out = arg.trim_prefix("--output=")
	DirAccess.make_dir_recursive_absolute(out)
	_under.hide()
	_popup.set_seen_storage("")
	_popup.offer_first_visit("preview", "温馨提示", CAPTION)
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var screenshot := root.get_texture().get_image()
	_check(screenshot.get_size() == Vector2i(1280, 960), "Composed screenshot size")
	_check(screenshot.save_png(out.path_join("温馨提示_实机排版.png")) == OK, "Composed screenshot")
	var stage := SubViewport.new()
	stage.size = Vector2i(1280, 960)
	stage.transparent_bg = true
	stage.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(stage)
	var blank: Control = Help.instantiate()
	stage.add_child(blank)
	blank.open_help("版面样张", CAPTION)
	blank.get_node("Shade").hide()
	var panel: Panel = blank.get_node("Panel")
	for child_name in ["Title", "HeaderRule", "Scroll", "Close"]:
		panel.get_node(child_name).hide()
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var empty := stage.get_texture().get_image().get_region(Rect2i(panel.get_global_rect()))
	_check(empty.get_size() == Vector2i(640, 416), "Blank template rendered at runtime bounds")
	_check(empty.get_pixel(0, 0).a < 0.05 and empty.get_pixel(320, 208).a > 0.95, "Blank artwork has transparent corners and opaque paper")
	_check(empty.save_png(out.path_join("温馨提示_空白底图.png")) == OK, "Blank artwork render")


func _move(position: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = position
	event.global_position = position
	root.push_input(event, true)


func _click(position: Vector2) -> void:
	_move(position)
	_mouse(position, MOUSE_BUTTON_LEFT, true)
	_mouse(position, MOUSE_BUTTON_LEFT, false)


func _mouse(position: Vector2, index: int, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = position
	event.global_position = position
	event.button_index = index
	event.pressed = pressed
	event.factor = 1.0
	root.push_input(event, true)


func _key(keycode: Key, pressed: bool) -> void:
	var event := InputEventKey.new()
	event.keycode = keycode
	event.pressed = pressed
	root.push_input(event, true)


func _check(condition: bool, context: String) -> void:
	if not condition:
		printerr("FAIL: ", context)
		_fails += 1
