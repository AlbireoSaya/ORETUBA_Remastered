extends Control
signal hover_requested
signal down_requested
signal action_requested(action:String)

const H := preload("res://formal/ui/h12.gd")
const ACTIONS := ["日志","流程图","设置","截图","存档","读档","快速存档","快速读档","标题","退出"]
const LABELS := ["历史","流程图","设置","截图","存档","读档","快速存档","快速读档","标题","退出游戏"]
const ICONS := ["log","map","settings","camera","save","load","save","load","home","exit"]
var _rows:Array[Button] = []
@onready var _close_timer := Timer.new()
var _target_open := false
var _slide:Tween
@onready var _sheet := ColorRect.new()
@onready var _shade := TextureRect.new()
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
	H.rect(_sheet,1000,0,280,960)
	_sheet.color=Color("#091b32e5")
	_sheet.mouse_filter=MOUSE_FILTER_STOP
	var order:=[0,4,5,6,7,1,3,2,8,9]
	for i in range(-1,ACTIONS.size()):
		var b:=Button.new()
		_sheet.add_child(b)
		b.name="Close" if i==-1 else "Action%d"%i
		H.button(b,"flat",24)
		b.alignment=HORIZONTAL_ALIGNMENT_LEFT
		b.icon=H.icon("close" if i==-1 else ICONS[i],21)
		b.text="关闭菜单" if i==-1 else LABELS[i]
		b.add_theme_constant_override("h_separation",17)
		b.add_theme_font_override("font",H.tracked(H.hui(),1))
		var y:=49. if i==-1 else 143.+order.find(i)*76.44
		H.rect(b,33.,y,214.,71.)
		for state in ["normal","hover","focus","pressed","hover_pressed","disabled"]:
			var surface:=H.box(Color.TRANSPARENT if state in ["normal","disabled"] else Color("#76c7f335"),Color("#bedbf450"),0,4)
			if i==-1:surface.border_width_bottom=1
			surface.content_margin_left=14
			b.add_theme_stylebox_override(state,surface)
			b.add_theme_color_override("font_color" if state=="normal" else "font_"+state+"_color",Color.WHITE if state!="disabled" else Color("#ffffff70"))
			b.add_theme_color_override("icon_"+state+"_color",Color("#b8e3fe"))
		if i==-1:
			b.pressed.connect(_slide_to.bind(false))
			continue
		b.pressed.connect(_perform.bind(i))
		b.mouse_entered.connect(hover_requested.emit)
		b.button_down.connect(down_requested.emit)
		var key:=H.label(b,"",Rect2(151,0,60,71),13,Color("#bbd9f1"),"sans",HORIZONTAL_ALIGNMENT_RIGHT)
		key.name="Shortcut"
		key.clip_text=true
		key.text_overrun_behavior=TextServer.OVERRUN_TRIM_ELLIPSIS
		_rows.append(b)
	H.Frame.fill(self)
	resized.connect(_layout_edge)
	_layout_edge()
	$Rows.hide()
	visibility_changed.connect(func() -> void:
		if not visible: _slide_to(false))

func _layout_edge() -> void:
	if _slide:
		_slide.kill()
	_sheet.position.x = size.x - _sheet.size.x


func _input(event:InputEvent) -> void:
	if not is_visible_in_tree() or not event is InputEventMouseMotion:
		return
	var pos := get_local_mouse_position()
	if not _target_open and edge_menu and pos.x >= size.x - 6 and pos.x <= size.x and pos.y>0 and pos.y<960:
		_slide_to(true)
	elif _target_open:
		if pos.x >= size.x - _sheet.size.x:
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
		_sheet.position.x = size.x - _sheet.size.x + 60
		_slide = create_tween().set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
		_slide.tween_property(_sheet,"position:x",size.x - _sheet.size.x,.17)
		H.fade_in($Rows,.17)
	else:
		_sheet.position.x = size.x - _sheet.size.x
		$Rows.modulate.a = 1.

func _refresh_row(_i:int) -> void:
	if _target_open:
		_close_timer.stop()

func _auto_close() -> void:
	var active := get_viewport().gui_get_focus_owner()
	if active != null and is_ancestor_of(active):
		return
	if get_local_mouse_position().x < size.x - _sheet.size.x:
		_slide_to(false)

