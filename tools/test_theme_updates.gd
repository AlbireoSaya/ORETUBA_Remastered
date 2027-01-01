extends SceneTree
## Run with --script on the Linux player PCK. Optional --compare-theme
## reports the old notification count for a comparison run.
const H = preload("res://formal/ui/h12.gd")
const UI = preload("res://system/system_ui.gd")
const Paper := preload("res://formal/ui/ending/paper.gd")
const STATES := ["normal", "disabled", "hover", "pressed", "hover_pressed", "focus"]

var _changes := 0
var _errors := 0
var _before := false
var _counts := {}


func _initialize() -> void:
	_before = "--compare-theme" in OS.get_cmdline_user_args()
	call_deferred("_run")


func _check(ok: bool, message: String) -> void:
	if not ok:
		printerr("FAIL ", message)
		_errors += 1


func _watch(control: Control, action: Callable, label: String) -> void:
	_changes = 0
	var count := func() -> void: _changes += 1
	control.theme_changed.connect(count)
	action.call()
	_counts[label] = _changes
	_check(_changes == 1 or _before, label + " expected one theme notification")
	var snapshot := _changes
	control.add_theme_constant_override("qa_after_batch", 3)
	_check(_changes == snapshot + 1, label + " left overrides muted")
	control.theme_changed.disconnect(count)


func _run() -> void:
	var canvas := Control.new()
	root.add_child(canvas)
	canvas.size = Vector2(780, 530)
	for i in 7:
		var kind: String = ["normal", "red", "dark", "soft", "flat", "tab", "cancel"][i]
		var button := Button.new()
		canvas.add_child(button)
		button.text = kind
		_watch(button, H.button.bind(button, kind, 21), "button/" + kind)
		H.rect(button, 30, 24 + i * 60, 215, 48)
		_check(button.get_theme_font_size("font_size") == 21, "button font")
		for state in STATES:
			_check(button.has_theme_stylebox_override(state), "button style " + state)
			_check(button.has_theme_color_override("icon_" + state + "_color"), "button icon " + state)
		if i == 0:
			button.grab_focus()
		elif i == 1:
			button.disabled = true
		elif i == 2:
			button.toggle_mode = true
			button.button_pressed = true
	var tab := UI.make_button("Tab", "tab")
	canvas.add_child(tab)
	H.rect(tab, 276, 24, 202, 48)
	_watch(tab, UI.ink_tab.bind(tab), "tab")
	_check(tab.normal_skin == tab.get_theme_stylebox("normal"), "tab normal")
	tab._show_held()
	_check(tab.held_skin == tab.get_theme_stylebox("pressed"), "tab press")
	tab._show_rest()
	_check(tab.selected_skin == tab.get_theme_stylebox("pressed"), "tab release")
	var slider := UI.make_slider()
	canvas.add_child(slider)
	H.rect(slider, 276, 115, 310, 45)
	slider.value = 43
	_watch(slider, UI.style_slider.bind(slider), "slider")
	_check(slider.get_theme_icon("grabber") == slider.rest_thumb, "slider normal")
	var gallery := Paper.control(canvas, "Gallery", Rect2(276, 280, 225, 48), func(): pass, "heart")
	var movie := Paper.tab(canvas, "影片", Rect2(276, 346, 155, 46), func(): pass, true)
	var music := Paper.tab(canvas, "音乐", Rect2(445, 346, 155, 46), func(): pass, false)
	var blank := Paper.action(canvas, "", Rect2(276, 408, 62, 48), func(): pass, "flat", "heart")
	var locked := Paper.action(canvas, "未解锁", Rect2(364, 408, 210, 48), Callable(), "flat", "heart")
	_watch(gallery, Paper.color_button.bind(gallery, H.DEEP, H.RED), "gallery/colors")
	_watch(gallery, Paper.rail.bind(gallery, true, true), "gallery/rail")
	for state: String in STATES:
		var expected: Color = H.RED if state in ["hover", "pressed", "hover_pressed"] else H.DEEP
		if state == "disabled":
			expected.a *= .45
		var suffix := "" if state == "normal" else "_" + state
		_check(gallery.get_theme_color("font" + suffix + "_color").is_equal_approx(expected), "gallery text " + state)
		_check(gallery.get_theme_color("icon_" + state + "_color").is_equal_approx(expected), "gallery icon " + state)
	for text in [Label.new(), RichTextLabel.new()]:
		canvas.add_child(text)
		var rich := text is RichTextLabel
		var role := "normal_font" if rich else "font"
		text.text = role
		H.rect(text, 285, 224 if rich else 180, 260, 40)
		_watch(text, H.font.bind(text, 22, H.RED, "sans"), role)
		_check(text.get_theme_font(role) == H.sans(), role)
		_check(text.get_theme_font_size(role + "_size") == 22, role + " size")
	for frame in 4:
		await process_frame
	_check(movie.text == "影片" and music.text == "音乐" and movie.size == Vector2(155, 46)
			and music.size == movie.size and movie.get_theme_font("font") == H.tracked(H.hui(), 2),
			"gallery labels and final font")
	_check(locked.disabled and locked.text == "未解锁" and gallery.text == "Gallery"
			and locked.icon_alignment == HORIZONTAL_ALIGNMENT_LEFT and gallery.icon_alignment == HORIZONTAL_ALIGNMENT_LEFT
			and blank.icon_alignment == HORIZONTAL_ALIGNMENT_CENTER, "gallery captions and icons")
	if DisplayServer.get_name() != "headless":
		await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		var colors := {}
		for y in range(0, image.get_height(), 4):
			for x in range(0, image.get_width(), 4):
				colors[image.get_pixel(x, y)] = true
		_check(colors.size() > 20, "visible controls")
		var digest := HashingContext.new()
		digest.start(HashingContext.HASH_SHA256)
		digest.update(image.get_data())
		print("Rendered controls ", image.get_size(), " ", digest.finish().hex_encode())
	print("Theme notifications ", JSON.stringify(_counts))
	canvas.free()
	print("Theme controls ", "PASS" if not _errors else "FAIL")
	quit(0 if not _errors else 1)
