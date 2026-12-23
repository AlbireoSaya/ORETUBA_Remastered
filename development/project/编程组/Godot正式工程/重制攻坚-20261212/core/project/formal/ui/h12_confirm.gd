extends ColorRect
signal confirmed
signal canceled
const H := preload("res://formal/ui/h12.gd")
var _card := ColorRect.new()
var _ok := Button.new()
var _cancel := Button.new()
var _body:Label
var _caption:Label
var _english:Label
var _close := Button.new()
var _prior:Control
var dialog_text := ""

func _ready()->void:
	H.veil(self)
	z_index = 105
	mouse_filter = MOUSE_FILTER_STOP
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	add_child(_card)
	H.rect(_card,342,326,596,308)
	H.sheet(_card,2,H.PAPER,8,19,45)
	H.pic(_card,H.icon("quill",60),Rect2(40,39,30,30),H.RED)
	_caption = H.label(_card,"操作确认",Rect2(82,22,300,61),35,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT,2)
	_english = H.label(_card,"Confirmation",Rect2(256,27,150,58),19,H.RED,"roman",HORIZONTAL_ALIGNMENT_LEFT,1)
	_card.draw.connect(func() -> void:
		for y in [96.,202.]:
			_card.draw_line(Vector2(40,y),Vector2(556,y),H.RULE,1.))
	_body = H.label(_card,"",Rect2(40,102,516,94),25,H.INK,"hui")
	_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_body.add_theme_constant_override("line_spacing",6)
	for b:Button in [_ok,_cancel]:
		_card.add_child(b)
		H.rect(b,388 if b==_ok else 234,224,168 if b==_ok else 135,48)
		H.button(b,"red" if b==_ok else "normal")
		b.pressed.connect(_finish.bind(b==_ok))
	_ok.icon = H.icon("check",21)
	_card.add_child(_close)
	_close.name = "Close"
	H.rect(_close,510,29,44,44)
	H.button(_close,"flat",20)
	_close.icon = H.icon("close",26)
	_close.tooltip_text = "关闭"
	_close.accessibility_name = "关闭"
	_close.pressed.connect(_finish.bind(false))
	_close.focus_next = _close.get_path_to(_cancel)
	_close.focus_previous = _close.get_path_to(_ok)
	_ok.focus_next = _ok.get_path_to(_cancel)
	_cancel.focus_next = _cancel.get_path_to(_ok)
	_ok.focus_previous = _ok.focus_next
	_cancel.focus_previous = _cancel.focus_next

func get_ok_button() -> Button:
	return _ok

func get_cancel_button() -> Button:
	return _cancel

func popup_centered() -> void:
	var title := "操作确认"
	var content := dialog_text
	var action := "确定"
	if dialog_text.begins_with("返回标题？") or dialog_text=="退出游戏？":
		var leave := dialog_text=="退出游戏？"
		title = "退出游戏？" if leave else "返回标题画面？"
		content = "尚未保存的阅读进度将丢失。"
		action = "退出游戏" if leave else "返回标题"
	elif dialog_text=="覆盖这个存档？":
		title = "覆盖这个存档？"
		content = "此档原有的阅读位置将被替换。"
		action = "覆盖存档"
	_caption.text = title
	_english.position.x = 94.+_caption.get_combined_minimum_size().x
	_body.text = content
	_ok.text = action
	_prior = get_viewport().gui_get_focus_owner()
	move_to_front()
	show()
	_close.grab_focus()
	H.fade_in(_card)

func _input(event:InputEvent) -> void:
	if not is_visible_in_tree():
		return
	if event.is_action_pressed("ui_cancel") or (event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_RIGHT and not event.pressed):
		get_viewport().set_input_as_handled()
		_finish(false)
	elif event.is_action_pressed("ui_left") or event.is_action_pressed("ui_right") or event.is_action_pressed("ui_up") or event.is_action_pressed("ui_down"):
		get_viewport().set_input_as_handled()
		if _ok.has_focus(): _cancel.grab_focus()
		else: _ok.grab_focus()

func _finish(accepted:bool) -> void:
	if not visible:
		return
	hide()
	if is_instance_valid(_prior) and _prior.is_visible_in_tree():
		_prior.grab_focus()
	_prior = null
	if accepted:
		confirmed.emit()
	else:
		canceled.emit()
