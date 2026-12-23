extends Control

signal closed
signal saved(path: String)
signal hover_requested
signal down_requested

const UI = preload("res://system/system_ui.gd")
const SystemButton = preload("res://system/system_button.gd")
const INK := Color("#1c304a")
const RED := Color("#a64131")
const PAPER := Color("#f8f0e1")
const BUTTON := Color("#fbf3e3")
const LINE := Color("#b1a48e")
const MUTED := Color("#716455")
const DESTINATION := "保存至 Windows 默认图片文件夹"
const CLOSED_ARROW := [Vector2(0, 0), Vector2(5, 5), Vector2(10, 0)]
const OPEN_ARROW := [Vector2(0, 5), Vector2(5, 0), Vector2(10, 5)]

# Resolve the Windows Known Folder at export time. Tests replace the resolver
# with the temporary Pictures directory they own.
var _pictures_directory: Callable = func() -> String: return OS.get_system_dir(OS.SYSTEM_DIR_PICTURES)
var _frame: Image
var _sheet: Panel
var _enlarged: ColorRect
var _styles: Control
var _style_button: Button
var _style_arrow: Line2D
var _preview_button: Button
var _sample: TextureRect
var _large_sample: TextureRect
var _dimensions: Label
var _status: Label
var _bold := SystemFont.new()


func _ready() -> void:
	z_index = 30
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	focus_mode = FOCUS_CLICK
	mouse_filter = MOUSE_FILTER_STOP
	mouse_force_pass_scroll_events = false
	hide()


func present(frame: Image) -> void:
	if _sheet == null:
		_bold.font_names = PackedStringArray(["Microsoft YaHei", "Noto Sans CJK SC", "SimHei"])
		_bold.font_weight = 700
		_fill(self, Rect2(), Color("#1c304a1a")).set_anchors_and_offsets_preset(PRESET_FULL_RECT)
		_build_sheet()
		_build_styles()
		_build_enlarged()
	_frame = frame
	var texture := ImageTexture.create_from_image(frame)
	_sample.texture = texture
	_large_sample.texture = texture
	_dimensions.text = "%d × %d" % [frame.get_width(), frame.get_height()]
	_status.text = DESTINATION
	_status.add_theme_color_override("font_color", MUTED)
	_sheet.show()
	show()
	grab_focus()


func close() -> void:
	if not visible:
		return
	_styles.hide()
	_enlarged.hide()
	_sheet.focus_behavior_recursive = FOCUS_BEHAVIOR_INHERITED
	_style_arrow.points = PackedVector2Array(CLOSED_ARROW)
	_style_arrow.default_color = INK
	_sample.texture = null
	_large_sample.texture = null
	_frame = null
	hide()


func cancel() -> void:
	if _styles.visible:
		_hide_styles()
	elif _enlarged.visible:
		_close_enlarged()
	else:
		closed.emit()


func _build_sheet() -> void:
	var skin := _box(PAPER, Color("#a29483"), 7)
	skin.shadow_color = Color("#10172382")
	skin.shadow_size = 18
	skin.shadow_offset = Vector2(0, 7)
	_sheet = _surface(self, "Sheet", Rect2(302, 48, 676, 615), skin)
	var footer := _box(Color("#f1e6d4"), Color.TRANSPARENT, 0, 0)
	footer.corner_radius_bottom_left = 6
	footer.corner_radius_bottom_right = 6
	_surface(_sheet, "Footer", Rect2(1, 526, 674, 88), footer)
	_fill(_sheet, Rect2(1, 525, 674, 1), LINE)
	_fill(_sheet, Rect2(25, 56, 626, 1), LINE)
	_fill(_sheet, Rect2(25, 18, 4, 26), RED)
	_label(_sheet, "Heading", "截图", Rect2(41, 9, 130, 45), 29, INK, true)
	_dimensions = _label(_sheet, "Dimensions", "", Rect2(454, 13, 147, 37), 15, MUTED)
	_dimensions.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	var close_button := _button(_sheet, "Close", "×", Rect2(619, 14, 30, 30), 21, false, 2)
	close_button.tooltip_text = "关闭"
	close_button.pressed.connect(cancel)

	_surface(_sheet, "Frame", Rect2(42, 68, 592, 448), _box(Color("#e6dbcb"), LINE, 4))
	_fill(_sheet, Rect2(49, 75, 578, 434), INK)
	_sample = _picture(_sheet, "Sample", Rect2(50, 76, 576, 432))
	_style_button = _button(_sheet, "Style", "选择截图风格", Rect2(25, 537, 189, 42), 18)
	_style_button.alignment = HORIZONTAL_ALIGNMENT_LEFT
	_style_button.pressed.connect(_show_styles)
	_style_arrow = Line2D.new()
	_style_arrow.position = Vector2(160, 19)
	_style_arrow.width = 1.6
	_style_arrow.antialiased = true
	_style_arrow.default_color = INK
	_style_arrow.points = PackedVector2Array(CLOSED_ARROW)
	_style_button.add_child(_style_arrow)
	_preview_button = _button(_sheet, "Preview", "预览", Rect2(429, 537, 98, 42))
	_preview_button.pressed.connect(_open_enlarged)
	var export_button := _button(_sheet, "Export", "截图", Rect2(539, 537, 111, 42), 19, true)
	export_button.pressed.connect(_export)
	_status = _label(_sheet, "Status", DESTINATION, Rect2(25, 582, 625, 30), 14, MUTED)
	_status.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT


func _build_styles() -> void:
	_styles = Control.new()
	_styles.name = "Styles"
	_styles.mouse_filter = MOUSE_FILTER_STOP
	_styles.mouse_force_pass_scroll_events = false
	_styles.focus_mode = FOCUS_CLICK
	add_child(_styles)
	_styles.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_styles.gui_input.connect(_outside_styles)
	var skin := _box(PAPER, Color("#a29483"), 5)
	skin.shadow_color = Color("#10172370")
	skin.shadow_size = 7
	skin.shadow_offset = Vector2(0, 2)
	var options := _surface(_styles, "Options", Rect2(327, 501, 189, 82), skin)
	options.mouse_filter = MOUSE_FILTER_STOP
	var none := _button(options, "NoEffect", "无效果", Rect2(6, 6, 177, 34), 17)
	none.alignment = HORIZONTAL_ALIGNMENT_LEFT
	none.add_theme_font_override("font", _bold)
	var selected := _box(Color("#f6ddc9"), Color.TRANSPARENT, 4, 0, 28)
	none.normal_skin = selected
	none.selected_skin = selected
	none.held_skin = _box(Color("#eac2ac"), Color.TRANSPARENT, 4, 0, 28)
	none.add_theme_stylebox_override("normal", selected)
	none.add_theme_stylebox_override("hover", _box(Color("#f2d1b8"), Color.TRANSPARENT, 4, 0, 28))
	_surface(none, "SelectionDot", Rect2(11, 14, 6, 6), _box(RED, Color.TRANSPARENT, 3, 0))
	none.pressed.connect(_hide_styles)
	_styles.focus_next = _styles.get_path_to(none)
	_styles.focus_previous = _styles.focus_next
	_fill(options, Rect2(11, 43, 167, 1), Color("#dacbb6"))
	var meme := _button(options, "Meme", "梗图", Rect2(6, 47, 177, 30), 17)
	meme.alignment = HORIZONTAL_ALIGNMENT_LEFT
	meme.add_theme_stylebox_override("disabled", _box(PAPER, Color.TRANSPARENT, 4, 0, 28))
	meme.disabled = true
	meme.tooltip_text = "暂未提供"
	_styles.hide()


func _build_enlarged() -> void:
	_enlarged = _fill(self, Rect2(), Color("#131c2bf5"))
	_enlarged.name = "Enlarged"
	_enlarged.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_large_sample = _picture(_enlarged, "Image", Rect2(26, 18, 1228, 890))
	var back := _button(_enlarged, "Back", "‹ 返回", Rect2(1117, 919, 118, 33))
	back.pressed.connect(_close_enlarged)
	_enlarged.hide()


func _show_styles() -> void:
	_sheet.focus_behavior_recursive = FOCUS_BEHAVIOR_DISABLED
	_style_arrow.points = PackedVector2Array(OPEN_ARROW)
	_style_arrow.default_color = RED
	_styles.show()
	_styles.grab_focus()


func _hide_styles() -> void:
	_styles.hide()
	_sheet.focus_behavior_recursive = FOCUS_BEHAVIOR_INHERITED
	_style_arrow.points = PackedVector2Array(CLOSED_ARROW)
	_style_arrow.default_color = INK
	_style_button.grab_focus()


func _outside_styles(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and not event.pressed:
		_hide_styles()


func _open_enlarged() -> void:
	_sheet.hide()
	_enlarged.show()
	grab_focus()


func _close_enlarged() -> void:
	_enlarged.hide()
	_sheet.show()
	_preview_button.grab_focus()


func _export() -> void:
	var directory: String = _pictures_directory.call()
	if directory.is_empty() or not directory.is_absolute_path():
		_export_failed()
		return
	if DirAccess.make_dir_recursive_absolute(directory) != OK or not DirAccess.dir_exists_absolute(directory):
		_export_failed()
		return
	var bytes := _frame.save_png_to_buffer()
	if bytes.is_empty():
		_export_failed()
		return

	var date := Time.get_datetime_string_from_system().replace(":", "")
	var crypto := Crypto.new()
	var path := directory.path_join("我们没有翅膀-%s-%s.png" % [date, crypto.generate_random_bytes(8).hex_encode()])
	while FileAccess.file_exists(path) or DirAccess.dir_exists_absolute(path):
		path = directory.path_join("我们没有翅膀-%s-%s.png" % [date, crypto.generate_random_bytes(8).hex_encode()])
	if not _write_png(path, bytes):
		_export_failed()
		return
	_status.text = "已保存至 Windows 默认图片文件夹"
	_status.add_theme_color_override("font_color", INK)
	saved.emit(path)


func _write_png(path: String, bytes: PackedByteArray) -> bool:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return false
	var written := file.store_buffer(bytes)
	file.flush()
	written = written and file.get_error() == OK
	file.close()
	if not written:
		# Remove only the incomplete file opened by this export.
		DirAccess.remove_absolute(path)
	return written


func _export_failed() -> void:
	_status.text = "截图保存失败，请检查图片文件夹能否写入"
	_status.add_theme_color_override("font_color", RED)


func _surface(parent: Control, node_name: String, bounds: Rect2, skin: StyleBoxFlat) -> Panel:
	var panel := Panel.new()
	panel.name = node_name
	panel.add_theme_stylebox_override("panel", skin)
	_place(parent, panel, bounds)
	return panel


func _fill(parent: Control, bounds: Rect2, paint: Color) -> ColorRect:
	var child := ColorRect.new()
	child.color = paint
	_place(parent, child, bounds)
	return child


func _picture(parent: Control, node_name: String, bounds: Rect2) -> TextureRect:
	var image := TextureRect.new()
	image.name = node_name
	image.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	image.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	image.texture_filter = TEXTURE_FILTER_LINEAR
	_place(parent, image, bounds)
	return image


func _label(parent: Control, node_name: String, caption: String, bounds: Rect2,
		pixels: int, paint: Color, bold := false) -> Label:
	var label := Label.new()
	label.name = node_name
	label.text = caption
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.add_theme_color_override("font_color", paint)
	label.add_theme_font_size_override("font_size", pixels)
	if bold:
		label.add_theme_font_override("font", _bold)
	_place(parent, label, bounds)
	return label


func _button(parent: Control, node_name: String, caption: String, bounds: Rect2,
		pixels := 19, primary := false, padding := 15) -> Button:
	var button := SystemButton.new()
	button.name = node_name
	button.text = caption
	button.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	button.add_theme_font_size_override("font_size", pixels)
	var paint := BUTTON
	var border := Color("#a29483")
	var font := INK
	var hover := Color("#f4e2d1")
	var held := Color("#e9c7ae")
	if primary:
		paint = INK
		border = Color("#17273c")
		font = Color("#fff8e9")
		hover = Color("#304966")
		held = Color("#141f31")
		button.add_theme_font_override("font", _bold)
	for state in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color"]:
		button.add_theme_color_override(state, font)
	button.add_theme_color_override("font_disabled_color", Color("#8f8171"))
	button.normal_skin = _box(paint, border, 5, 1, padding)
	button.selected_skin = button.normal_skin
	button.held_skin = _box(held, border, 5, 1, padding)
	button.add_theme_stylebox_override("normal", button.normal_skin)
	button.add_theme_stylebox_override("hover", _box(hover, border, 5, 1, padding))
	button.add_theme_stylebox_override("pressed", button.selected_skin)
	button.add_theme_stylebox_override("focus", _box(Color.TRANSPARENT, RED, 5, 1, padding))
	UI.wire_feedback(button, hover_requested.emit, down_requested.emit)
	_place(parent, button, bounds, MOUSE_FILTER_STOP)
	return button


func _box(fill: Color, border: Color, corner: int, width := 1, padding := 15) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = fill
	box.border_color = border
	box.set_border_width_all(width)
	box.set_corner_radius_all(corner)
	box.content_margin_left = padding
	box.content_margin_right = padding
	return box


func _place(parent: Control, child: Control, bounds: Rect2, filter := MOUSE_FILTER_IGNORE) -> void:
	child.mouse_filter = filter
	child.position = bounds.position
	child.size = bounds.size
	parent.add_child(child)
