extends Control
## First-run UI uses the player's fonts even on systems without a CJK font.
const H := preload("res://formal/ui/h12.gd")
const LEFT := 192
const WIDTH := 896

signal choose_files
signal choose_folder
signal cancel_import

var _folder: Button
var _volumes: Button
var _cancel: Button
var _status: Label
var _count: Label
var _bar: ProgressBar
var _total := 0
var _complete := 0
var _next := ""
var _last := -1
var _native := OS.has_feature("mobile")
var _prior_power_mode := false


func _ready() -> void:
	_prior_power_mode = OS.low_processor_usage_mode
	OS.low_processor_usage_mode = true
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	theme = H.install_theme()
	H.label(self, "我们没有翅膀", Rect2(LEFT, 117, 500, 56), 31, H.DEEP, "hui", HORIZONTAL_ALIGNMENT_LEFT, 5)
	H.label(self, "重制版   /   beta 1", Rect2(LEFT, 169, 410, 39), 21, H.MUTED, "hui")
	H.label(self, "准备游戏数据", Rect2(LEFT, 266, WIDTH, 92), 63, H.INK)
	var description := "选择电脑上生成的 .wld 分卷，可一次选中多卷。"
	if not _native:
		description = "已有 beta1 完整版，可以直接选择游戏目录，或将目录拖入窗口。"
	elif OS.has_feature("ios"):
		description = "请用「文件」将 .wld 放入游戏的「导入分卷」文件夹。"
	H.label(self, description, Rect2(LEFT, 379, WIDTH, 54), 31 if _native else 27, H.DEEP)
	var detail := "逐卷预留 9 GB，全套预留 16 GB。请保持前台运行。" if _native else "也可以导入 .wld 数据分卷，支持多选和分卷续传。"
	H.label(self, detail, Rect2(LEFT, 431, WIDTH, 48), 28 if _native else 24, H.MUTED)
	_count = H.label(self, "", Rect2(LEFT, 521, WIDTH, 46), 28 if _native else 24, H.DEEP)
	_bar = ProgressBar.new()
	add_child(_bar)
	_bar.show_percentage = false
	_bar.mouse_filter = MOUSE_FILTER_IGNORE
	_bar.max_value = 1.0
	_bar.step = 0.0001
	_bar.add_theme_stylebox_override("background", H.box(Color("#d8ebf6"), Color.TRANSPARENT, 0, 6))
	_bar.add_theme_stylebox_override("fill", H.box(H.RED, Color.TRANSPARENT, 0, 6))
	H.rect(_bar, LEFT, 578, WIDTH, 12)
	_status = H.label(self, "", Rect2(LEFT, 603, WIDTH, 92), 28 if _native else 25, H.MUTED)
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_folder = _button("选择游戏目录", LEFT, true)
	_folder.visible = not _native
	_folder.pressed.connect(func(): choose_folder.emit())
	_volumes = _button("导入数据分卷", LEFT if _native else LEFT + 346, _native)
	_volumes.pressed.connect(func(): choose_files.emit())
	_cancel = _button("暂停导入", LEFT, false)
	_cancel.hide()
	_cancel.pressed.connect(func():
		_cancel.disabled = true
		cancel_import.emit())
	var note := "游戏中轻触确认，双指轻触或长按相当于鼠标右键。" if _native else "存档与设置将单独保存在当前用户目录。"
	H.label(self, note, Rect2(LEFT, 842, WIDTH, 46), 26 if _native else 22, H.MUTED)
	(_volumes if _native else _folder).grab_focus()


func _exit_tree() -> void:
	OS.low_processor_usage_mode = _prior_power_mode


func _button(caption: String, x: int, primary: bool) -> Button:
	var button := Button.new()
	button.text = caption
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	add_child(button)
	H.font(button, 34 if _native else 29, Color.WHITE if primary else H.DEEP)
	button.add_theme_color_override("font_focus_color", Color.WHITE if primary else H.DEEP)
	button.add_theme_color_override("font_hover_pressed_color", Color.WHITE if primary else H.DEEP)
	for state: String in ["normal", "hover", "pressed", "disabled"]:
		var tone := H.RED if primary else Color.WHITE
		if state == "hover":
			tone = H.DEEP if primary else Color("#e1f4ff")
		elif state == "pressed":
			tone = H.INK if primary else Color("#c6e7fd")
		elif state == "disabled":
			tone = Color("#cddce8")
		button.add_theme_stylebox_override(state, H.box(tone, H.RED, int(not primary), 12))
		if state != "normal":
			button.add_theme_color_override("font_" + state + "_color", Color.WHITE if primary else H.DEEP)
	var focus := H.box(Color.TRANSPARENT, H.DEEP, 2, 14)
	focus.set_expand_margin_all(4)
	button.add_theme_stylebox_override("focus", focus)
	H.rect(button, x, 715, 358 if _native else 318, 104 if _native else 82)
	return button


func message(text: String, failed := false) -> void:
	_status.text = text
	_status.add_theme_color_override("font_color", Color("#a23742") if failed else H.MUTED)


func refresh(info: Dictionary) -> void:
	_total = info.total
	_complete = info.completed
	_next = info.next_file
	_bar.value = float(_complete) / maxi(1, _total)
	_count.text = "已导入  %d / %d  卷" % [_complete, _total]
	_volumes.disabled = _total == 0
	_volumes.text = "使用已导入数据" if info.ready else "导入数据分卷"
	message("已导入完整数据，可以直接启动。" if info.ready else "请选择  " + _next)


func set_busy(busy: bool) -> void:
	_folder.visible = not busy and not _native
	_volumes.visible = not busy
	_cancel.visible = busy
	_cancel.disabled = false
	_last = -1
	if busy:
		_cancel.grab_focus()
		message("正在校验并导入  " + _next)
	else:
		_volumes.grab_focus()


func report(done: int, total: int, verifying := false) -> void:
	if total <= 0 or _last == done:
		return
	_last = done
	var part := clampf(float(done) / total, 0.0, 1.0)
	if verifying:
		message("正在检查全部分卷，请保持游戏在前台。")
		_bar.value = part
		_count.text = "完整性校验      %d%%" % int(100 * part)
		return
	_bar.value = (_complete + part) / maxi(1, _total)
	_count.text = "第 %d / %d 卷      %d%%" % [_complete + 1, _total, int(100 * part)]


func _draw() -> void:
	draw_rect(Rect2(0, 0, 1280, 960), Color("#f5fbff"))
	for i in 2:
		var center := Vector2(1120, -240) if i == 0 else Vector2(-550, 1570)
		for j in 8:
			draw_circle(center, (724.0 if i == 0 else 960.0) - j*31, Color("#64bfe813"))
	draw_line(Vector2(LEFT, 228), Vector2(LEFT + WIDTH, 228), H.RULE, 1.5)
	draw_line(Vector2(LEFT, 228), Vector2(LEFT+92, 228), H.RED, 3.0)
	# A small paper glider and its flight path, kept clear of the buttons.
	var curve := Curve2D.new()
	curve.add_point(Vector2(601, 205), Vector2.ZERO, Vector2(137, -153))
	curve.add_point(Vector2(954, 151), Vector2(-119, 89))
	var length := curve.get_baked_length()
	for i in range(0, floori(length) - 7, 17):
		draw_line(curve.sample_baked(i), curve.sample_baked(i + 8), Color("#61a8d2"), 1.8, true)
	var tip := Vector2(1108, 68)
	draw_colored_polygon(PackedVector2Array([tip, Vector2(943, 120), Vector2(992, 136)]), Color("#ffffff"))
	draw_colored_polygon(PackedVector2Array([tip, Vector2(992, 136), Vector2(1007, 184)]), Color("#4796c4"))
	draw_colored_polygon(PackedVector2Array([tip, Vector2(1008, 143), Vector2(1007, 184)]), Color("#236699"))
	draw_colored_polygon(PackedVector2Array([tip, Vector2(1008, 143), Vector2(1073, 165)]), H.PAPER)
