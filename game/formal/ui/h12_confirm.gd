extends ColorRect
## Shared confirmation. Navigation keeps the veil until the restore completes.
signal confirmed
signal canceled

const H := preload("res://formal/ui/h12.gd")
const FX := preload("res://formal/ui/interface_audio.gd")
const CARD_SIZE := Vector2(626, 266)
@onready var _card := ColorRect.new()
@onready var _ok := Button.new()
@onready var _cancel := Button.new()
var _body: Label
var _caption: Label
var _english: Label
@onready var _close := Button.new()
var _prior: Control
var _hold_on_accept := false
var dialog_text := ""


func _ready() -> void:
	H.veil(self)
	z_index = 105
	mouse_filter = MOUSE_FILTER_STOP
	mouse_force_pass_scroll_events = false
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_card.name = "Card"
	add_child(_card)
	_card.size = CARD_SIZE
	resized.connect(_center_card)
	_center_card()
	H.sheet(_card, 2, H.PAPER, 0, 0, 0)
	H.pic(_card, H.icon("quill", 60), Rect2(38, 35, 32, 32), H.RED).name = "Quill"
	_caption = H.label(_card, "", Rect2(82, 22, 0, 61), 35, H.INK, "hui", HORIZONTAL_ALIGNMENT_LEFT, 2)
	_caption.name = "Heading"
	_english = H.label(_card, "", Rect2(256, 27, 0, 58), 19, H.RED, "roman", HORIZONTAL_ALIGNMENT_LEFT, 1)
	_english.name = "English"
	_card.draw.connect(func() -> void:
		for y in [86., 168.]:
			_card.draw_line(Vector2(40, y), Vector2(586, y), H.RULE, 1.))
	_body = H.label(_card, "", Rect2(40, 89, 546, 76), 19, H.INK, "sans")
	_body.name = "Question"
	_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_body.add_theme_constant_override("line_spacing", 6)
	for b: Button in [_ok, _cancel]:
		b.name = "Accept" if b == _ok else "Cancel"
		_card.add_child(b)
		H.button(b, "dark" if b == _ok else "cancel",20)
		b.icon = H.icon("check" if b == _ok else "back", 21)
		b.pressed.connect(_finish.bind(b == _ok))
	_cancel.text = "取消"
	_close.name = "Close"
	_card.add_child(_close)
	H.rect(_close, 545, 33, 40, 40)
	H.button(_close, "flat", 20)
	_close.icon = H.icon("close", 26)
	_close.tooltip_text = "关闭"
	_close.accessibility_name = "关闭"
	_close.pressed.connect(_finish.bind(false))
	_close.focus_next = _close.get_path_to(_cancel)
	_close.focus_previous = _close.get_path_to(_ok)
	_ok.focus_next = _ok.get_path_to(_cancel)
	_cancel.focus_next = _cancel.get_path_to(_ok)
	_ok.focus_previous = _ok.focus_next
	_cancel.focus_previous = _cancel.focus_next


func _center_card() -> void:
	var ratio := minf(1., minf(size.x / CARD_SIZE.x, size.y / CARD_SIZE.y))
	_card.scale = Vector2.ONE * ratio
	_card.position = ((size - CARD_SIZE * ratio) * .5).round()


func get_ok_button() -> Button:
	return _ok


func get_cancel_button() -> Button:
	return _cancel


func popup_centered() -> void:
	if dialog_text.begins_with("返回标题？"):
		_present("返回标题画面？", "尚未保存的阅读进度将丢失。", "返回标题")
	elif dialog_text in ["回到上一选项？","前往下一选项？"]:
		_present(dialog_text,"将移动到已经到达的选择支。","跳转")
	elif dialog_text == "退出游戏？":
		_present(dialog_text, "尚未保存的阅读进度将丢失。", "退出")
	elif dialog_text == "覆盖这个存档？":
		_present(dialog_text, "此档原有的阅读位置将被替换。", "覆盖存档")
	elif dialog_text.begins_with("读取此存档？"):
		_present("读取此存档？", "当前剧情会结束，未保存的进度可能丢失。", "读取存档")
	elif dialog_text == "返回章节选择？":
		_present(dialog_text, "将离开当前章节，未保存的进度可能丢失。", "返回选章")
	else:
		_present("操作确认", dialog_text, "确定")


func show_log_jump() -> void:
	_present("跳转到对应位置？", "返回该句并继续阅读。\n未保存的进度可能丢失。", "跳转", true)


func _present(title: String, content: String, action: String, hold := false) -> void:
	_hold_on_accept = hold
	_caption.text = title
	# Measure both faces, including the platform serif fallback, before placing the subtitle.
	var room := _close.position.x - _english.get_combined_minimum_size().x - 12. - 94.
	var px := 31
	while px > 26 and _caption.get_theme_font("font").get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, px).x > room:
		px -= 1
	_caption.add_theme_font_size_override("font_size", px)
	_caption.size.x = _caption.get_combined_minimum_size().x
	_english.position.x = 94. + _caption.size.x
	_body.text = content
	_ok.text = action
	var width := 135. if action.length() <= 2 else 168.
	H.rect(_ok, 586. - width, 189, width, 42)
	H.rect(_cancel, 464. - width, 189, 105, 42)
	for button: Button in [_ok, _cancel]:
		preload("res://flowchart/flow_ui.gd").center_label(button)
		button.accessibility_name = button.text
	accessibility_name = title + " " + content
	set_pending(false)
	_prior = get_viewport().gui_get_focus_owner()
	move_to_front()
	show()
	_cancel.grab_focus()
	H.fade_in(_card)


func set_pending(pending: bool) -> void:
	for b: Button in [_ok, _cancel, _close]:
		b.disabled = pending


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree():
		return
	var right: bool = event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT
	if right or event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		if not _cancel.disabled and not event.is_canceled() and (not right or not event.is_pressed()):
			FX.cue("close")
			_finish(false)
	elif event.is_action_pressed("ui_left") or event.is_action_pressed("ui_right") or event.is_action_pressed("ui_up") or event.is_action_pressed("ui_down"):
		get_viewport().set_input_as_handled()
		if not _cancel.disabled:
			if _ok.has_focus():
				_cancel.grab_focus()
			else:
				_ok.grab_focus()


func dismiss() -> void:
	hide()
	if is_instance_valid(_prior) and _prior.is_visible_in_tree():
		_prior.grab_focus()
	_prior = null


func _finish(accepted: bool) -> void:
	if not visible or _cancel.disabled:
		return
	if not accepted or not _hold_on_accept:
		dismiss()
	if accepted:
		confirmed.emit()
	else:
		canceled.emit()
