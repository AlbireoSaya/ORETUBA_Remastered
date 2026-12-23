extends Control
## Source pixels, constrained panning, cursor-anchored wheel zoom and unlocked variants only.
signal returned
signal missing_changed(missing:bool)
signal selected(group:int,variant:int)
signal favorite_requested(key:String)
const H=preload("res://formal/ui/h12.gd")
const D=preload("res://formal/ui/ending/paper.gd")
var _port:Control
var _picture:TextureRect
const Sheet=preload("res://system/sheet.gd")
var _percent:Button
var _bar:Control
var _warning:Label
var _items:Array
var _resolve:Callable
var _favorite:Callable
var _group:=0
var _variant:=0
var _zoom:=1.0
var _pan:=Vector2.ZERO
var _drag:=false
var _last:=Vector2.ZERO
var _initial:=Vector2.ZERO
var _source:=false
var _center:Vector2

func start(items:Array,group:int,variant:int,resolve:Callable,favorite:Callable) -> void:
	_items=items
	_resolve=resolve
	_favorite=favorite
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter=MOUSE_FILTER_STOP
	D.box(self,Rect2(0,0,1280,960),Color("#101925"),Color.TRANSPARENT)
	_port=D.layer(self,"Viewport")
	_port.clip_contents=true
	_center=_port.size*.5
	_picture=D.art(_port,null,Rect2(0,0,1280,960),false)
	_picture.stretch_mode=TextureRect.STRETCH_SCALE
	_warning=D.title(_port,"原图读取失败，请重试。",Rect2(60,440,1160,70),30,H.PAPER)
	_bar=D.layer(self,"Controls")
	_show(group,variant)
	get_window().size_changed.connect(_position)

func _show(group:int,variant:int) -> void:
	_group=wrapi(group,0,_items.size())
	var variants:Array=_items[_group].variants
	_variant=wrapi(variant,0,variants.size())
	_picture.texture=_resolve.call(variants[_variant])
	_warning.visible=_picture.texture==null
	visible=not _warning.visible
	missing_changed.emit(_warning.visible)
	_zoom=1.0
	_source=false
	_pan=Vector2.ZERO
	_position()
	selected.emit(_group,_variant)
	_redraw()
	if _warning.visible:_missing()

func _redraw() -> void:
	D.clear(_bar)
	var entry:Dictionary=_items[_group]
	var row:Dictionary=entry.variants[_variant]
	_picture.accessibility_name=entry.title
	var white:=Color.WHITE
	var hot:=Color("#fbdaa7")
	D.gradient(_bar,Rect2(0,0,1280,130),Color("#081423cc"),Color("#08142300"))
	D.gradient(_bar,Rect2(0,840,1280,120),Color("#08142300"),Color("#081423d9"))
	var width:=minf(700.,H.hui().get_string_size(entry.title,HORIZONTAL_ALIGNMENT_LEFT,-1,30).x+8.)
	D.title(_bar,entry.title,Rect2(39,23,width,54),30,white,"hui",HORIZONTAL_ALIGNMENT_LEFT)
	D.title(_bar,"%02d　/　%02d"%[_group+1,_items.size()],Rect2(54+width,27,205,50),21,white,"georgia",HORIZONTAL_ALIGNMENT_LEFT)
	var kept:bool=_favorite.call(entry.id)
	D.tool(_bar,Rect2(1071,28,44,44),_toggle,"heart_filled" if kept else "heart","取消收藏" if kept else "收藏原图",H.RED if kept else white,26,hot)
	D.tool(_bar,Rect2(1134,28,44,44),_hide_bar,"hide","隐藏界面",white,26,hot)
	D.tool(_bar,Rect2(1197,28,44,44),returned.emit,"close","返回相册",white,26,hot)
	for delta:int in [-1,1]:
		var b:=D.tool(_bar,Rect2(36 if delta<0 else 1188,452,56,56),_step.bind(delta),"left" if delta<0 else "right","上一张" if delta<0 else "下一张",white,26,hot)
		b.add_theme_stylebox_override("normal",H.box(Color("#172b3c88"),Color.TRANSPARENT,0,28))
		b.add_theme_stylebox_override("hover",H.box(Color("#172b3cbb"),Color.TRANSPARENT,0,28))
	D.tool(_bar,Rect2(39,896,44,44),_zoom_step.bind(-1),"minus","缩小",white,26,hot)
	_percent=D.control(_bar,"",Rect2(95,896,71,44),_fit,"",21,white,hot)
	H.font(_percent,21,white,"georgia")
	_percent.tooltip_text="适应窗口"
	D.tool(_bar,Rect2(178,896,44,44),_zoom_step.bind(1),"plus","放大",white,26,hot)
	var original:=D.control(_bar,"原图",Rect2(242,896,71,44),_scale_toggle,"",20,white,hot)
	original.tooltip_text="%d × %d　·　按原始像素查看"%[int(row.image.size[0]),int(row.image.size[1])]
	_percent.text="%d%%"%roundi(_zoom*100.)
	var other:bool=entry.variants.size()>1
	D.tool(_bar,Rect2(984,896,44,44),_switch.bind(-1) if other else Callable(),"left","上一差分",white,26,hot)
	D.title(_bar,"差分",Rect2(1042,896,49,44),21,white,"sans")
	D.title(_bar,"%02d / %02d"%[_variant+1,entry.variants.size()],Rect2(1093,896,96,44),21,white,"georgia")
	D.tool(_bar,Rect2(1197,896,44,44),_switch.bind(1) if other else Callable(),"right","下一差分",white,26,hot)

func _fit() -> void:
	_source=false
	_zoom=1.
	_pan=Vector2.ZERO
	_position()
	_percent.text="100%"

func _zoom_step(direction:int) -> void:
	var prior:=_zoom
	_zoom=clampf(_zoom+direction*.25,.25 if _source else 1.,8.)
	_pan*=_zoom/prior
	_position()
	_percent.text="%d%%"%roundi(_zoom*100.)

func _over_tools() -> bool:
	if not _bar.visible:return false
	for node:Control in _bar.get_children():
		if node is Button and node.get_global_rect().has_point(get_global_mouse_position()):return true
	return false

func _missing() -> void:
	var retrying:=[false]
	var sheet=Sheet.create(self,"鉴赏资料暂不可用","","重新载入",func():
		retrying[0]=true
		_show(_group,_variant),376.,"Notice")
	sheet.tree_exiting.connect(func():
		if not retrying[0] and is_inside_tree() and not is_queued_for_deletion():returned.emit(),CONNECT_ONE_SHOT)
	sheet.cancel.text="返回"
	sheet.cancel.icon=H.icon("back",20)
	sheet.accept.icon=H.icon("loop",20)
	var tile:=D.box(sheet.card,Rect2(41,127,108,108),Color("#eef2ee"),H.RULE,3,0)
	tile.rotation_degrees=-5.
	H.pic(tile,H.icon("gallery",44),Rect2(32,32,44,44),H.MUTED)
	var badge:=D.box(sheet.card,Rect2(129,201,38,38),H.RED,H.PAPER,0,20)
	D.title(badge,"!",Rect2(0,0,38,38),23,Color.WHITE,"georgia")
	D.title(sheet.card,"没能打开这组图片。",Rect2(181,129,488,54),26,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT)
	D.title(sheet.card,"收藏记录未改变。可以重试，或返回相册选择其他图片。",Rect2(181,183,510,65),17,H.INK,"sans",HORIZONTAL_ALIGNMENT_LEFT)

func _scale_toggle() -> void:
	if _warning.visible:
		_show(_group,_variant)
		return
	# Toggle back to fit only when already at exact native scale.
	_source=not (_source and is_equal_approx(_zoom,1.0))
	_zoom=1.0
	_pan=Vector2.ZERO
	_position()
	_redraw()

func _position() -> void:
	if _picture.texture==null:return
	var raster:=_picture.texture.get_size()
	var transform:=_port.get_screen_transform().get_scale()
	var scale_factor:=Vector2.ONE/transform if _source else Vector2.ONE*minf(_port.size.x/raster.x,_port.size.y/raster.y)
	_picture.size=raster*scale_factor*_zoom
	var spare:=((_picture.size-_port.size)*.5).max(Vector2.ZERO)
	_pan=_pan.clamp(-spare,spare)
	_picture.position=((_port.size-_picture.size)*.5+_pan).round()

func _toggle() -> void:
	favorite_requested.emit(_items[_group].id)
	if not is_queued_for_deletion():_redraw()

func _hide_bar() -> void:
	_bar.visible=not _bar.visible

func _step(delta:int) -> void:_show(_group+delta,0)
func _switch(delta:int) -> void:_show(_group,_variant+delta)

func handle_input(event:InputEvent) -> bool:
	if event is InputEventMouseMotion and _drag:
		var cursor:=get_local_mouse_position()
		_pan+=cursor-_last
		_last=cursor
		_position()
		return true
	if event is InputEventMouseButton:
		if event.button_index==MOUSE_BUTTON_RIGHT and event.pressed:
			returned.emit()
			return true
		if _over_tools() and not _drag:return false
		var cursor:=get_local_mouse_position()
		if event.button_index==MOUSE_BUTTON_LEFT:
			if not event.pressed and _drag and cursor.distance_to(_initial)<4.0:_hide_bar()
			_drag=event.pressed
			_initial=cursor
			_last=cursor
			return true
		if event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
			var prior:=_zoom
			_zoom=clampf(_zoom*(1.2 if event.button_index==MOUSE_BUTTON_WHEEL_UP else 1.0/1.2),.25 if _source else 1.0,8.0)
			_pan=(cursor-_center)-((cursor-_center)-_pan)*(_zoom/prior)
			_position()
			_percent.text="%d%%"%roundi(_zoom*100.)
			return true
	if event.is_pressed() and not event.is_echo():
		if event.is_action_pressed("ui_cancel"):returned.emit()
		elif event is InputEventKey and event.keycode in [KEY_H,KEY_SPACE]:_hide_bar()
		elif event is InputEventKey and event.keycode==KEY_0:_fit()
		elif event is InputEventKey and event.keycode==KEY_1:_scale_toggle()
		elif event.is_action_pressed("ui_left"):_step(-1)
		elif event.is_action_pressed("ui_right"):_step(1)
		elif event.is_action_pressed("ui_up"):_switch(-1)
		elif event.is_action_pressed("ui_down"):_switch(1)
		else:return false
		return true
	return false

