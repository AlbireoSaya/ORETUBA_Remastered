extends Control
## Source pixels, constrained panning, cursor-anchored wheel zoom and unlocked variants only.
signal returned
signal missing_changed(missing:bool)
signal selected(group:int,variant:int)
const Motion := preload("res://motion/bridge.gd")
const EventHooks := preload("res://motion/events/hooks.gd")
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
var _event_revision:=0
var _zoom:=1.0
var _pan:=Vector2.ZERO
var _drag:=false
var _last:=Vector2.ZERO
var _initial:=Vector2.ZERO
var fullscreen_requested:Callable
var _less:Button
var _more:Button
var _screen:Button
var _heart:Button
var _moved:=false
var _screen_mode:=-1
const MARKS={
	"back": "M20 12H4m7-7-7 7 7 7",
	"less": "M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0ZM16 16l5 5M7.5 10.5h6",
	"more": "M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0ZM16 16l5 5M7.5 10.5h6m-3-3v6",
	"fill": "M8 3.75H3.75V8M16 3.75h4.25V8M3.75 16v4.25H8m8 0h4.25V16",
	"shrink": "M3 8.5h5.5V3m7 0v5.5H21M8.5 21v-5.5H3m18 0h-5.5V21",
	"fav": "M12 20.5C9.8 18.8 2.7 14.2 2.7 8.8a5.2 5.2 0 0 1 9.3-3.1 5.2 5.2 0 0 1 9.3 3.1c0 5.4-7.1 10-9.3 11.7Z",
	"clean": "M3 3l18 18M8.4 5.9a10.9 10.9 0 0 1 3.6-.6c4.9 0 8.5 4.2 10 6.7a19 19 0 0 1-3.2 3.8M15.5 18.1a10 10 0 0 1-3.5.6C7.2 18.7 3.6 14.5 2 12a17 17 0 0 1 3.2-3.8M9.5 9.5a3.5 3.5 0 0 0 5 5",
	"prev": "M14.75 5.5 8.25 12l6.5 6.5",
	"next": "m9.25 5.5 6.5 6.5-6.5 6.5"
}
var _center:Vector2

func start(items:Array,group:int,variant:int,resolve:Callable,favorite:Callable) -> void:
	_items=items
	_resolve=resolve
	_favorite=favorite
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter=MOUSE_FILTER_STOP
	D.box(self,Rect2(0,0,1280,960),Color("#0d1826"),Color("#0d1826"),0,0)
	_port=D.layer(self,"Viewport")
	_port.clip_contents=true
	_center=_port.size*.5
	_picture=D.art(_port,null,Rect2(0,0,1280,960),false)
	_picture.stretch_mode=TextureRect.STRETCH_SCALE
	_warning=D.title(_port,"原图读取失败，请重试。",Rect2(60,440,1160,70),30,H.PAPER)
	_bar=D.layer(self,"Controls")
	_show(group,variant)
	get_window().size_changed.connect(_position)


func _event_valid(check_access: bool, revision: int, key: String, digest: String) -> bool:
	if _event_revision!=revision or not is_visible_in_tree() or is_queued_for_deletion():
		return false
	var owner_page: Variant=get_parent()
	if not is_instance_valid(owner_page) or owner_page.is_queued_for_deletion() or owner_page.get("_viewer")!=self:
		return false
	if _picture==null or _picture.texture==null or _warning.visible or _group<0 or _group>=_items.size():
		return false
	var variants: Array=_items[_group].variants
	if _variant<0 or _variant>=variants.size():
		return false
	var current: Dictionary=variants[_variant]
	if current.get("id")!=key or current.get("image",{}).get("sha256")!=digest:
		return false
	if not check_access:
		return true
	return owner_page.has_method("_allowed_card") and owner_page.has_method("_resource_present") \
		and owner_page._allowed_card(current)==true and owner_page._resource_present(current)==true

func _show(group:int,variant:int) -> void:
	_event_revision+=1
	_group=wrapi(group,0,_items.size())
	var variants:Array=_items[_group].variants
	_variant=wrapi(variant,0,variants.size())
	EventHooks.discard(_picture)
	_picture.texture=_resolve.call(variants[_variant])
	_warning.visible=_picture.texture==null
	visible=not _warning.visible
	missing_changed.emit(_warning.visible)
	_position()
	if _picture.texture != null:
		var events: Variant = Motion.service(self,"events")
		if events != null:
			var current: Dictionary=variants[_variant]
			events.gallery(_picture,current,_event_valid.bind(_event_revision,current.id,current.image.sha256))
	selected.emit(_group,_variant)
	_redraw()
	if _warning.visible:_missing()

func _glyph(key:String,px:int,filled:=false) -> Texture2D:
	var path:='<path d="%s" fill="%s" stroke="white" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>'%[MARKS[key],"white" if filled else "none"]
	return H.svg(path,px,px,"0 0 24 24")

func _key(x:float,key:String,hint:String,fn:Callable) -> Button:
	var back:=key=="back"
	var btn:=D.control(_bar,"",Rect2(x,27 if back else 882,43,43),fn,"",17,Color.WHITE,Color.WHITE)
	btn.name=key
	btn.tooltip_text=hint
	btn.accessibility_name=hint
	btn.icon=_glyph(key,28 if back else 23)
	btn.icon_alignment=HORIZONTAL_ALIGNMENT_CENTER
	btn.add_theme_stylebox_override("hover",H.box(Color("#e6f6ff26"),Color.TRANSPARENT,0,22))
	btn.add_theme_stylebox_override("pressed",H.box(Color("#cdf0ff42"),Color.TRANSPARENT,0,22))
	return btn

func _redraw() -> void:
	D.clear(_bar)
	var entry:Dictionary=_items[_group]
	_picture.accessibility_name=entry.title
	var wash:=GradientTexture2D.new()
	wash.fill=GradientTexture2D.FILL_RADIAL
	wash.fill_from=Vector2.ZERO
	wash.fill_to=Vector2.RIGHT
	wash.width=384
	wash.height=144
	wash.gradient=Gradient.new()
	wash.gradient.colors=PackedColorArray([Color("#0b1829ad"),Color("#13223900")])
	wash.gradient.add_point(.46,Color("#13223970"))
	H.pic(_bar,wash,Rect2(0,0,418,147))
	_key(28,"back","返回鉴赏",returned.emit)
	var caption:=D.title(_bar,entry.title,Rect2(84,25,1030,46),25,Color.WHITE,"hui",HORIZONTAL_ALIGNMENT_LEFT)
	caption.add_theme_color_override("font_shadow_color",Color("#0f1c2bb0"))
	caption.add_theme_constant_override("shadow_outline_size",3)
	var multi:bool=entry.variants.size()>1
	var width:=332. + (184. if multi else 0.)
	var x:=640.-width*.5
	D.box(_bar,Rect2(x,875,width,57),Color("#14283ed5"),Color("#eeffff50"),11,29)
	x+=11.
	if multi:
		_key(x,"prev","上一差分",_switch.bind(-1))
		D.title(_bar,"%02d / %02d"%[_variant+1,entry.variants.size()],Rect2(x+43,881,76,44),17,Color.WHITE,"sans")
		_key(x+119,"next","下一差分",_switch.bind(1))
		D.rule(_bar,x+173,893,21,false,Color("#dbedff4a"),true)
		x+=184.
	_less=_key(x,"less","缩小",_zoom_step.bind(-1))
	_percent=D.control(_bar,"",Rect2(x+45,883,63,41),_fit,"",17,Color.WHITE,Color.WHITE,Color("#e6f6ff26"))
	H.font(_percent,17,Color.WHITE,"sans")
	_percent.tooltip_text="恢复原始视野"
	_more=_key(x+111,"more","放大",_zoom_step.bind(1))
	D.rule(_bar,x+165,893,21,false,Color("#dbedff4a"),true)
	_heart=_key(x+176,"fav","收藏",_toggle)
	_screen=_key(x+222,"fill","全屏",_fullscreen)
	_key(x+268,"clean","隐藏工具栏",_hide_bar)
	_screen_mode=-1
	_sync_screen()
	_sync_heart()
	_update_scale()

func _fullscreen() -> void:
	if fullscreen_requested.is_valid():fullscreen_requested.call()
	_sync_screen()

func _sync_screen() -> void:
	if not is_instance_valid(_screen):return
	var mode:=get_window().mode
	if _screen_mode==mode:return
	_screen_mode=mode
	var full:=mode in [Window.MODE_FULLSCREEN,Window.MODE_EXCLUSIVE_FULLSCREEN]
	_screen.icon=_glyph("shrink" if full else "fill",23)
	_screen.tooltip_text="退出全屏" if full else "全屏"
	_screen.accessibility_name=_screen.tooltip_text

func _sync_heart() -> void:
	var liked:bool=_favorite.call(_items[_group].id)
	_heart.icon=_glyph("fav",23,liked)
	_heart.tooltip_text="取消收藏" if liked else "收藏"
	_heart.accessibility_name=_heart.tooltip_text
	D.color_button(_heart,Color("#ffb4bf") if liked else Color.WHITE,Color("#ffb4bf"))

func _update_scale() -> void:
	_percent.text="%d%%"%roundi(_zoom*100.)
	_less.disabled=_zoom<=1.
	_more.disabled=_zoom>=4.

func _fit() -> void:
	_zoom_step(0)

func _zoom_step(direction:int,anchor:=Vector2.ZERO) -> void:
	var prior:=_zoom
	_zoom=clampf(_zoom+direction*.25,1.,4.) if direction else 1.
	_pan=anchor-(anchor-_pan)*(_zoom/prior)
	_position()
	_update_scale()

func _over_tools() -> bool:
	if not _bar.visible:return false
	for node:Control in _bar.get_children():
		if node.visible and (node is Button or node is Panel) and node.get_global_rect().has_point(get_global_mouse_position()):return true
	return false

func _missing() -> void:
	var retrying:=[false]
	var detail:="未能载入这张图片。"
	var count:int=_items[_group].variants.size()
	if count>1:detail="未能载入第 %d / %d 张差分。"%[_variant+1,count]
	var sheet=Sheet.issue(self,"鉴赏资料暂不可用",detail,"收藏记录未改变。可重试或返回鉴赏。","gallery","重新载入",func():
		retrying[0]=true
		_show(_group,_variant))
	sheet.tree_exiting.connect(func():
		if not retrying[0] and is_inside_tree() and not is_queued_for_deletion():returned.emit(),CONNECT_ONE_SHOT)


func _position() -> void:
	if _picture.texture==null:return
	var raster:=_picture.texture.get_size()
	_sync_screen()
	var scale_factor:=Vector2.ONE*minf(_port.size.x/raster.x,_port.size.y/raster.y)
	_picture.size=raster*scale_factor*_zoom
	var spare:=((_picture.size-_port.size)*.5).max(Vector2.ZERO)
	_pan=_pan.clamp(-spare,spare)
	_picture.position=((_port.size-_picture.size)*.5+_pan).round()

func _toggle() -> void:
	favorite_requested.emit(_items[_group].id)
	if not is_queued_for_deletion():_sync_heart()

func _hide_bar() -> void:
	_bar.visible=not _bar.visible

func _switch(delta:int) -> void:
	if _items[_group].variants.size()<2:return
	_show(_group,_variant+delta)
	if _bar.visible:D.start_focus(_bar.get_node("next" if delta>0 else "prev"))

func handle_input(event:InputEvent) -> bool:
	if event is InputEventMouseMotion and _drag:
		var cursor:=get_local_mouse_position()
		if not _moved and cursor.distance_to(_initial)<4.45:return true
		_moved=true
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
			if not event.pressed and _drag and not _moved and cursor.distance_to(_initial)<4.45:_hide_bar()
			_drag=event.pressed
			_moved=false
			_initial=cursor
			_last=cursor
			return true
		if event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
			_zoom_step(1 if event.button_index==MOUSE_BUTTON_WHEEL_UP else -1,cursor-_center)
			return true
	if event.is_pressed() and not event.is_echo():
		if event.is_action_pressed("ui_cancel"):returned.emit()
		elif event is InputEventKey and event.keycode in [KEY_H,KEY_SPACE]:_hide_bar()
		elif event is InputEventKey and event.keycode==KEY_0:_fit()
		elif event is InputEventKey and event.keycode in [KEY_PLUS,KEY_EQUAL,KEY_KP_ADD]:_zoom_step(1)
		elif event is InputEventKey and event.keycode in [KEY_MINUS,KEY_KP_SUBTRACT]:_zoom_step(-1)
		elif event is InputEventKey and event.is_action_pressed("ui_left"):_switch(-1)
		elif event is InputEventKey and event.is_action_pressed("ui_right"):_switch(1)
		elif event is InputEventJoypadButton and event.button_index in [JOY_BUTTON_LEFT_SHOULDER,JOY_BUTTON_RIGHT_SHOULDER]:
			_switch(-1 if event.button_index==JOY_BUTTON_LEFT_SHOULDER else 1)
		else:return false
		return true
	return false
