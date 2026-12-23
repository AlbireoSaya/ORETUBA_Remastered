extends Control
signal hover_requested
signal down_requested
signal action_requested(action:String)

const H := preload("res://formal/ui/h12.gd")
const ACTIONS := ["日志","流程图","设置","截图","存档","读档","快速存档","快速读档","标题","退出"]
const LABELS := ["台词日志","流程图","系统设置","截图","存档","读档","快速存档","快速读档","回到标题","退出游戏"]
const ICONS := ["log","map","settings","camera","save","load","save","load","home","exit"]
var _rows:Array[Button] = []
var _close_timer := Timer.new()
var _target_open := false
var _slide:Tween
var _sheet := ColorRect.new()
var _shade := TextureRect.new()
var edge_menu := true

func _ready() -> void:
	_close_timer.one_shot = true
	_close_timer.wait_time = .42
	_close_timer.timeout.connect(_auto_close)
	add_child(_close_timer)
	$Rows.add_child(_shade)
	_shade.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	var wash := GradientTexture2D.new()
	wash.gradient = Gradient.new()
	wash.gradient.colors = PackedColorArray([Color("#101f310a"),Color("#13213b80")])
	wash.fill_from = Vector2(.42,0)
	wash.fill_to = Vector2(1,0)
	_shade.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_shade.texture = wash
	_shade.mouse_filter = MOUSE_FILTER_STOP
	_shade.gui_input.connect(_dismiss)
	_sheet.name = "SideSheet"
	$Rows.add_child(_sheet)
	H.rect(_sheet,921,78,330,804)
	var shadow := Panel.new()
	shadow.mouse_filter = MOUSE_FILTER_IGNORE
	shadow.show_behind_parent = true
	_sheet.add_child(shadow)
	shadow.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	var shadow_style := H.box(Color.TRANSPARENT,Color.TRANSPARENT,0,0,30)
	shadow_style.shadow_color = Color("#152a3a59")
	shadow_style.shadow_offset = Vector2(0,10)
	shadow.add_theme_stylebox_override("panel",shadow_style)
	H.sheet(_sheet,2,Color("#fff9ec"),8,15,51)
	_sheet.mouse_filter = MOUSE_FILTER_STOP
	H.pic(_sheet,H.icon("quill",60),Rect2(35,46,30,30),H.RED)
	H.label(_sheet,"快捷菜单",Rect2(77,37,133,46),30,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT,2)
	var help := Button.new()
	help.name = "Help"
	_sheet.add_child(help)
	H.button(help,"flat",18)
	help.icon = H.icon("help",22)
	help.tooltip_text = "本页帮助"
	help.accessibility_name = help.tooltip_text
	H.rect(help,207,38,42,44)
	help.pressed.connect(func() -> void:
		_slide_to(false)
		action_requested.emit("帮助"))
	var close := Button.new()
	close.name = "Close"
	_sheet.add_child(close)
	H.button(close,"flat")
	close.icon = H.icon("close",23)
	close.tooltip_text = "收起菜单"
	close.accessibility_name = close.tooltip_text
	H.rect(close,251,38,44,44)
	close.pressed.connect(_slide_to.bind(false))
	H.label(_sheet,"PAR AVION",Rect2(35,605,260,46),14,H.RED,"georgia",HORIZONTAL_ALIGNMENT_CENTER,3)
	_sheet.draw.connect(func() -> void:
		_sheet.draw_line(Vector2(35,103),Vector2(295,103),H.RULE,1.)
		for x in [35,229]:
			_sheet.draw_line(Vector2(x,628),Vector2(x+66,628),Color("#b6696557"),1.))
	for i in ACTIONS.size():
		var row := Button.new()
		row.name = "Action%d"%i
		_sheet.add_child(row)
		H.button(row,"flat",24)
		row.text = LABELS[i]
		row.alignment = HORIZONTAL_ALIGNMENT_LEFT
		row.icon = H.icon(ICONS[i],23)
		row.add_theme_constant_override("h_separation",15)
		H.rect(row,35,103+i*62+(45 if i>=8 else 0),260,62)
		row.pressed.connect(_perform.bind(i))
		row.mouse_entered.connect(hover_requested.emit)
		row.button_down.connect(down_requested.emit)
		var rule := H.box(Color.TRANSPARENT,H.RULE,0,0)
		rule.content_margin_left = 9
		row.add_theme_stylebox_override("normal",rule)
		var hover := H.box(Color("#f4e9d5"),Color.TRANSPARENT,0,0)
		hover.content_margin_left = 9
		row.add_theme_stylebox_override("hover",hover)
		row.draw.connect(func() -> void:
			row.draw_dashed_line(Vector2(0,61.5),Vector2(260,61.5),H.RULE,1.,3.))
		if i==9:
			row.add_theme_color_override("font_color",H.RED)
			row.add_theme_color_override("icon_normal_color",H.RED)
		var key := H.label(row,"",Rect2(159,0,92,62),18,H.MUTED,"roman",HORIZONTAL_ALIGNMENT_RIGHT)
		key.name = "Shortcut"
		key.clip_text = true
		key.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		_rows.append(row)
	$Rows.hide()
	visibility_changed.connect(func() -> void:
		if not visible: _slide_to(false))

func _input(event:InputEvent) -> void:
	if not is_visible_in_tree() or not event is InputEventMouseMotion:
		return
	var pos := get_local_mouse_position()
	if not _target_open and edge_menu and pos.x>=1267 and pos.x<=1280 and pos.y>0 and pos.y<960:
		_slide_to(true)
	elif _target_open:
		if pos.x>=907:
			_close_timer.stop()
		elif _close_timer.is_stopped():
			_close_timer.start()

func _dismiss(event:InputEvent) -> void:
	if (event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_LEFT or event is InputEventScreenTouch) and not event.is_pressed():
		_shade.accept_event()
		_slide_to(false)

func _perform(i:int) -> void:
	_slide_to(false)
	action_requested.emit(ACTIONS[i])

func _slide_to(opened:bool) -> void:
	if _target_open == opened:
		return
	_target_open = opened
	_close_timer.stop()
	if _slide:
		_slide.kill()
	if not opened:
		$Rows.hide()
		return
	$Rows.show()
	if not H.reduced:
		_sheet.position.x = 964
		_slide = create_tween().set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
		_slide.tween_property(_sheet,"position:x",921.,.17)
		H.fade_in($Rows,.17)
	else:
		_sheet.position.x = 921
		$Rows.modulate.a = 1.

func _refresh_row(_i:int) -> void:
	if _target_open:
		_close_timer.stop()

func _auto_close() -> void:
	var active := get_viewport().gui_get_focus_owner()
	if active != null and is_ancestor_of(active):
		return
	if get_local_mouse_position().x<907:
		_slide_to(false)

