extends Control
## Source pixels, constrained panning, cursor-anchored wheel zoom and unlocked variants only.
signal returned
signal revoked
signal missing_changed(missing:bool)
signal selected(group:int,variant:int)
const Motion := preload("res://motion/bridge.gd")
const EventHooks := preload("res://motion/events/hooks.gd")
signal favorite_requested(key:String)
const H=preload("res://formal/ui/h12.gd")
const D=preload("res://formal/ui/ending/paper.gd")
const HD := preload("res://formal/hd_framing.gd")
var _review := false
var _frame_toggle: Button
var upgrade: Callable
var native_picture: Texture2D
var _master: Texture2D
var _use_master := true
var _quality: Button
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
var access:Callable
var locate:Callable
var motion_enabled:Callable
var _events:Variant
var _original:=false
var _capable:=false
var _state:=""
var _motion_state:Label
var _motion_toggle:Button
var _help_panel:Control
var _strip:Control
var _variants_open:=false
var _verify_clock:=0.
var _retired:=false
var _icons:={}
var _row:Dictionary={}
var _can_move:=false
const SKY:=Color("#aeebff")
const NIGHT:=Color("#0a2036e8")
const HAIRLINE:=Color("#d2edff55")
const STRIP_COUNT:=9

func start(items:Array,group:int,variant:int,resolve:Callable,favorite:Callable) -> void:
	_items=items
	_resolve=resolve
	_favorite=favorite
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter=MOUSE_FILTER_STOP
	H.Frame.fill(D.box(self,Rect2(0,0,1280,960),Color("#0d1826"),Color("#0d1826"),0,0))
	_port=D.layer(self,"Viewport")
	_port.clip_contents=true
	_port.mouse_filter=MOUSE_FILTER_STOP
	H.Frame.fill(_port)
	_center = size * .5
	_picture=D.art(_port,null,Rect2(0,0,1280,960),false)
	_picture.stretch_mode=TextureRect.STRETCH_SCALE
	_warning=D.title(self,"原图读取失败，请重试。",Rect2(60,440,1160,70),30,H.PAPER)
	_port.resized.connect(_position)
	_bar=D.layer(self,"Controls")
	get_window().size_changed.connect(_position)
	get_window().focus_exited.connect(_release_drag)
	_show(group,variant)
	if visible and _bar.visible:H.fade_in(_bar,.16)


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

func _release_drag() -> void:
	_drag=false
	_moved=false
	if is_instance_valid(_port):_port.mouse_default_cursor_shape=CURSOR_DRAG if _can_move else CURSOR_ARROW

func _detach() -> void:
	_event_revision+=1
	if is_instance_valid(_events):_events.gallery_stop(_picture)
	_events=null
	EventHooks.discard(_picture)

func retire() -> void:
	if _retired:return
	_retired=true
	set_process(false)
	_release_drag()
	_detach()
	_picture.texture=null
	native_picture=null
	_master=null
	hide()

func _reject() -> void:
	retire()
	revoked.emit()

func _enabled() -> bool:
	return motion_enabled.is_valid() and motion_enabled.call()==true

func _bind_motion() -> void:
	if not _capable or _original or not _enabled() or not visible or _picture.texture==null:return
	var check:=_event_valid.bind(_event_revision,_row.id,_row.image.sha256)
	if check.call(true)!=true:return
	_events=Motion.service(self,"events")
	if _events!=null:_events.gallery(_picture,_row,check)

func _show(group:int,variant:int) -> void:
	if _retired or _items.is_empty():return
	_release_drag()
	_detach()
	_picture.texture=null
	native_picture=null
	_master=null
	_group=wrapi(group,0,_items.size())
	var entry:Dictionary=_items[_group]
	var variants:Array=entry.variants
	_variant=wrapi(variant,0,variants.size())
	_row=variants[_variant]
	if not access.is_valid() or access.call(_row)!=true:
		_reject()
		return
	_original=false
	_capable=_row.id in entry.get("motion",[])
	_verify_clock=0.
	native_picture=_resolve.call(_row)
	# The animation owner requires the exact original texture and pixel
	# dimensions. Only static pictures may use an alternate raster.
	if native_picture!=null and not _capable and upgrade.is_valid():
		_master=upgrade.call(_row,native_picture)
	_picture.texture=_master if _use_master and _master!=null else native_picture
	_warning.visible=_picture.texture==null
	visible=not _warning.visible
	missing_changed.emit(_warning.visible)
	if _review and visible:_review_framing()
	_position()
	_bind_motion()
	selected.emit(_group,_variant)
	if _retired:return
	_redraw()
	if _warning.visible:_missing()

func _process(delta:float) -> void:
	if _retired or not is_visible_in_tree() or _row.is_empty():return
	# Revocation applies equally to stills and animations. The active profile
	# and rating are in memory. Only the current file is checked at low rate.
	if not access.is_valid() or access.call(_row)!=true:
		_reject()
		return
	_verify_clock+=delta
	if _verify_clock>=.5:
		_verify_clock=0.
		var page:Variant=get_parent()
		if not is_instance_valid(page) or not page._resource_present(_row):
			_show(_group,_variant)
			return
	if _capable:_sync_motion()

func _motion_mode() -> String:
	if not _capable:return "still"
	if not _enabled():return "disabled"
	if _original:return "original"
	return _events.gallery_state(_picture) if is_instance_valid(_events) else "inactive"

func _sync_motion() -> void:
	var next:=_motion_mode()
	if _state==next:return
	_state=next
	var caption:String={"still":"原画","disabled":"原画 · 动效已关闭","original":"原画 · 本图已暂停","inactive":"原画 · 动态暂不可用","playing":"动态播放中","pending":"正在载入动态","paused":"动态已暂停"}.get(next,"原画")
	var entry:Dictionary=_items[_group]
	var total:int=entry.get("motion",[]).size()
	if total>0 and total<entry.variants.size():caption+="　·　本组 %d 张动态"%total
	if _previewable():
		caption=("宽屏取景" if _review else "完整原画")+"  ·  "+str(_row.label)
		if _review and (_row.image.size[1]>600 or _row.image.size[0]>800):
			caption+="  ·  镜头起点"
	if _master!=null:
		var pixels:=_picture.texture.get_size()
		caption+="  ·  %s %d × %d"%["高清" if _use_master else "原图",pixels.x,pixels.y]
	_motion_state.text=caption
	_motion_state.add_theme_color_override("font_color",SKY if next=="playing" else Color.WHITE)
	if not is_instance_valid(_motion_toggle):return
	var active:=next in ["playing","pending","paused"]
	_motion_toggle.disabled=next in ["still","disabled","paused","pending"]
	_motion_toggle.text="看原画" if active else ("已关闭" if next=="disabled" else "播放动态")
	if next=="still":_motion_toggle.text="仅原画"
	_motion_toggle.icon=H.icon("gallery" if active or _motion_toggle.disabled else "start",18)
	_motion_toggle.tooltip_text="仅切换本图的动态与原画  ·  M" if next!="disabled" else "在「重制版功能」开启动态立绘与 CG，并关闭「减少动态效果」"
	if next=="still":_motion_toggle.tooltip_text="当前差分仅提供原画"
	_motion_toggle.accessibility_name=_motion_toggle.text+"，"+caption

func _toggle_motion() -> void:
	if _retired or not _capable or not _enabled() or not is_instance_valid(_motion_toggle) or _motion_toggle.disabled:return
	if not access.is_valid() or access.call(_row)!=true:
		_reject()
		return
	_original=_motion_mode()=="playing"
	_detach()
	if not _original:_bind_motion()
	_sync_motion()

func _glyph(key:String,px:int,filled:=false) -> Texture2D:
	var id:="%s-%d-%d"%[key,px,int(filled)]
	if _icons.has(id):return _icons[id]
	if key not in MARKS:return H.icon(key,px)
	var path:='<path d="%s" fill="%s" stroke="white" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>'%[MARKS[key],"white" if filled else "none"]
	_icons[id]=H.svg(path,px,px,"0 0 24 24")
	return _icons[id]

func _tool(parent:Control,id:String,bounds:Rect2,text:String,hint:String,fn:Callable,glyph:="",tint:=Color.WHITE) -> Button:
	var btn:=D.control(parent,text,bounds,fn,"",17,tint,SKY)
	btn.name=id
	btn.tooltip_text=hint
	btn.accessibility_name=hint
	btn.add_theme_constant_override("h_separation",6)
	if glyph!="":
		btn.icon=_glyph(glyph,27 if id=="back" else 22)
		if text.is_empty():btn.icon_alignment=HORIZONTAL_ALIGNMENT_CENTER
	btn.add_theme_stylebox_override("hover",H.box(Color("#e6f6ff2c"),Color.TRANSPARENT,0,17))
	btn.add_theme_stylebox_override("pressed",H.box(Color("#cdf0ff46"),Color.TRANSPARENT,0,17))
	btn.add_theme_stylebox_override("focus",H.box(Color.TRANSPARENT,SKY,2,16))
	return btn

func _key(x:float,key:String,hint:String,fn:Callable,glyph:="") -> Button:
	return _tool(_bar,key,Rect2(x,883,43,43),"",hint,fn,key if glyph.is_empty() else glyph)

func _redraw() -> void:
	D.clear(_bar)
	_motion_toggle=null
	_frame_toggle=null
	_quality=null
	_help_panel=null
	_strip=null
	var entry:Dictionary=_items[_group]
	_picture.accessibility_name=entry.title
	var wash:=GradientTexture2D.new()
	wash.fill=GradientTexture2D.FILL_RADIAL
	wash.fill_from=Vector2.ZERO
	wash.fill_to=Vector2.RIGHT
	wash.width=384
	wash.height=144
	wash.gradient=Gradient.new()
	wash.gradient.colors=PackedColorArray([Color("#061627db"),Color("#13223900")])
	wash.gradient.add_point(.52,Color("#0a1d32a8"))
	var edge:=H.Frame.bounds(self).position.x
	H.pic(_bar,wash,Rect2(edge,0,600,171))
	_tool(_bar,"back",Rect2(edge+24,29,48,48),"","返回鉴赏  ·  Esc / 右键",returned.emit,"back")
	var caption:=D.title(_bar,entry.title,Rect2(edge+83,16,490,41),26,Color.WHITE,"hui",HORIZONTAL_ALIGNMENT_LEFT)
	_motion_state=D.title(_bar,"",Rect2(edge+84,54,508,33),16,Color.WHITE,"sans",HORIZONTAL_ALIGNMENT_LEFT)
	_motion_state.name="MotionState"
	for label:Label in [caption,_motion_state]:
		label.add_theme_color_override("font_shadow_color",Color("#08182de6"))
		label.add_theme_constant_override("shadow_outline_size",3)
	var count:int=entry.variants.size()
	var multi:=count>1
	var across:=_items.size()>1
	var mixed:bool=not entry.get("motion",[]).is_empty() and entry.motion.size()<count
	var width:=380.+(180. if across else 0.)+(192. if multi else 0.)+(135. if _capable or mixed else 0.)+(123. if mixed else 0.)
	if _previewable():width+=122.
	if _master!=null:width+=122.
	var x:=640.-width*.5
	var plate:=D.box(_bar,Rect2(x,875,width,59),Color("#071d33fa") if H.contrast else NIGHT,HAIRLINE,9,29)
	plate.name="Palette"
	x+=11.
	if across:
		_key(x,"GroupPrev","上一组  ·  PgUp",_group_step.bind(-1),"seek_prev")
		D.title(_bar,"%d / %d"%[_group+1,_items.size()],Rect2(x+42,882,86,44),16,Color.WHITE,"sans")
		_key(x+127,"GroupNext","下一组  ·  PgDn",_group_step.bind(1),"seek_next")
		D.rule(_bar,x+175,892,25,false,HAIRLINE,true)
		x+=180.
	if multi:
		_key(x,"prev","上一差分  ·  ←",_switch.bind(-1))
		_tool(_bar,"Variants",Rect2(x+41,883,98,43),"差分 %d/%d"%[_variant+1,count],"选择差分  ·  V",_show_variants,"",SKY)
		_key(x+139,"next","下一差分  ·  →",_switch.bind(1))
		D.rule(_bar,x+186,892,25,false,HAIRLINE,true)
		x+=192.
	if mixed:
		var hit:=_tool(_bar,"NextMotion",Rect2(x,883,112,43),"下一动态" if entry.motion.size()>1 else "看动态","跳到本组动态差分  ·  D",_next_motion,"auto",SKY)
		hit.disabled=_capable and entry.motion.size()==1
		D.rule(_bar,x+117,892,25,false,HAIRLINE,true)
		x+=123.
	if _capable or mixed:
		_motion_toggle=_tool(_bar,"MotionToggle",Rect2(x,883,124,43),"","",_toggle_motion)
		D.rule(_bar,x+129,892,25,false,HAIRLINE,true)
		x+=135.
	if _master!=null:
		_quality=_tool(_bar,"Quality",Rect2(x,883,112,43),"","对照原始像素和高清图  ·  Q",_toggle_quality,"",SKY)
		D.rule(_bar,x+117,892,25,false,HAIRLINE,true)
		x+=122.
	if _previewable():
		_frame_toggle=_tool(_bar,"Framing",Rect2(x,883,112,43),"","对照完整原画和宽屏取景  ·  B",_toggle_review,"",SKY)
		D.rule(_bar,x+117,892,25,false,HAIRLINE,true)
		x+=122.
	_less=_key(x,"less","缩小  ·  −",_zoom_step.bind(-1))
	_percent=_tool(_bar,"fit",Rect2(x+43,883,66,43),"","恢复完整画面  ·  0",_fit)
	_more=_key(x+109,"more","放大  ·  +",_zoom_step.bind(1))
	D.rule(_bar,x+159,892,25,false,HAIRLINE,true)
	_heart=_key(x+167,"fav","收藏  ·  F",_toggle)
	_screen=_key(x+213,"fill","全屏",_fullscreen)
	_key(x+259,"clean","隐藏或恢复工具栏  ·  H / 空格 / 单击画面",_hide_bar)
	_key(x+305,"help","操作说明  ·  F1",_help)
	_screen_mode=-1
	_state=""
	_sync_screen()
	_sync_heart()
	_update_scale()
	_sync_motion()
	if _variants_open and multi:_build_variants()

func _help() -> void:
	if is_instance_valid(_help_panel):
		_close_popovers()
		return
	_close_popovers()
	var extra:=32 if _previewable() else 0
	if _master!=null:extra+=32
	_help_panel=D.box(_bar,Rect2(381,595-extra,518,264+extra),NIGHT,HAIRLINE,6,15)
	_help_panel.name="Tips"
	D.title(_help_panel,"看图操作",Rect2(27,9,280,47),23,SKY,"hui",HORIZONTAL_ALIGNMENT_LEFT)
	_tool(_help_panel,"CloseHelp",Rect2(457,8,43,43),"","关闭说明",_close_popovers,"close")
	var tips:=[
		["PgUp / PgDn","上一组 / 下一组"],
		["← →   ·   V","切换差分 · 展开差分选择"],
		["D   ·   M","跳到动态差分 · 动态与原画"],
		["滚轮 / 拖动   ·   0","缩放与平移 · 复位"],
		["单击 / 空格   ·   F","隐藏或恢复工具栏 · 收藏"],
		["右键 / Esc","返回鉴赏"]
	]
	if _previewable():tips.insert(3,["B","对照完整原画与宽屏取景"])
	if _master!=null:tips.insert(3,["Q","对照原始像素与高清图"])
	for i in tips.size():
		D.title(_help_panel,tips[i][0],Rect2(29,54+32*i,178,32),17,SKY,"sans",HORIZONTAL_ALIGNMENT_LEFT)
		D.title(_help_panel,tips[i][1],Rect2(213,54+32*i,291,32),17,Color.WHITE,"sans",HORIZONTAL_ALIGNMENT_LEFT)
	H.fade_in(_help_panel,.12)

func _close_popovers() -> bool:
	var closed:=false
	for panel:Control in [_help_panel,_strip]:
		if is_instance_valid(panel):
			panel.hide()
			panel.name="Retired"+str(panel.get_instance_id())
			panel.queue_free()
			closed=true
	_help_panel=null
	_strip=null
	_variants_open=false
	return closed

func _show_variants() -> void:
	var was_open:=_variants_open
	_close_popovers()
	if was_open or _items[_group].variants.size()<2:return
	_variants_open=true
	_build_variants()
	H.fade_in(_strip,.12)

func _build_variants() -> void:
	var item:Dictionary=_items[_group]
	var count:int=item.variants.size()
	var shown:=mini(count,STRIP_COUNT)
	var first:=clampi(_variant-4,0,count-shown)
	var width:=shown*62.+28.
	_strip=D.box(_bar,Rect2(640.-width*.5,810,width,53),NIGHT,HAIRLINE,5,24)
	_strip.name="Differences"
	for i in shown:
		var n:=first+i
		var live:bool=item.variants[n].id in item.get("motion",[])
		var hint:="第 %d 张差分 · %s"%[n+1,"动态" if live else "原画"]
		var btn:=_tool(_strip,"Variant%d"%n,Rect2(14+62*i,6,58,41),"%02d"%(n+1),hint,_pick_variant.bind(n),"auto" if live else "",SKY if live else Color.WHITE)
		btn.add_theme_constant_override("h_separation",2)
		if n==_variant:btn.add_theme_stylebox_override("normal",H.box(Color("#1581b6"),Color("#aeeaff"),1,15))

func _pick_variant(n:int) -> void:
	_show(_group,n)
	if _bar.visible and is_instance_valid(_strip):D.start_focus(_strip.get_node("Variant%d"%n))

func _fullscreen() -> void:
	if fullscreen_requested.is_valid():fullscreen_requested.call()
	_sync_screen()

func _sync_screen() -> void:
	if not is_instance_valid(_screen):return
	if OS.has_feature("mobile"):
		_screen.hide()
		return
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
	_heart.tooltip_text=("取消收藏" if liked else "收藏")+"  ·  F"
	_heart.accessibility_name=_heart.tooltip_text
	D.color_button(_heart,Color("#ffb4bf") if liked else Color.WHITE,Color("#ffb4bf"))

func _previewable() -> bool:
	return H.Frame.is_wide(self) and HD.preview(_row).has_area()

func _review_framing() -> void:
	_zoom=1.0
	_pan=Vector2.ZERO
	if not _review or not _previewable():return
	var source:=HD.preview(_row)
	var factor:=_port.size/HD.GATE.size
	var extent:=source.size*factor
	var raster:=_picture.texture.get_size()
	_zoom=extent.x/(raster.x*minf(_port.size.x/raster.x,_port.size.y/raster.y))
	_pan=(source.position-HD.GATE.position)*factor-(_port.size-extent)*.5

func _toggle_review() -> void:
	if _retired or _picture.texture==null or not _previewable():return
	if not access.is_valid() or access.call(_row)!=true:
		_reject()
		return
	_release_drag()
	_close_popovers()
	_review=not _review
	_review_framing()
	_position()
	_update_scale()

func _toggle_quality() -> void:
	if _retired or _master==null or native_picture==null:return
	if not access.is_valid() or access.call(_row)!=true:
		_reject()
		return
	_release_drag()
	_close_popovers()
	_use_master=not _use_master
	_picture.texture=_master if _use_master else native_picture
	_position()
	_update_scale()

func _update_scale() -> void:
	if is_instance_valid(_quality):
		_quality.text="原始像素" if _use_master else "高清图"
		_state=""
		_sync_motion()
	if is_instance_valid(_frame_toggle):
		_frame_toggle.text="完整原画" if _review else "宽屏取景"
		_state=""
		_sync_motion()
	_percent.text="%d%%"%roundi(_zoom*100.)
	_percent.accessibility_name="缩放 %s，点击复位"%_percent.text
	_less.disabled=_zoom<=1.
	_more.disabled=_zoom>=4.

func _fit() -> void:
	_review=false
	_zoom_step(0)

func _zoom_step(direction:int,anchor:=Vector2.ZERO) -> void:
	var prior:=_zoom
	_zoom=clampf(_zoom+direction*.25,1.,4.) if direction else 1.
	_pan=Vector2.ZERO if direction==0 else anchor-(anchor-_pan)*(_zoom/prior)
	_position()
	_update_scale()

func _over_tools(cursor:Vector2) -> bool:
	if not _bar.visible:return false
	for node:Control in _bar.get_children():
		if not node.is_queued_for_deletion() and node.visible and (node is Button or node is Panel) and node.get_rect().has_point(cursor):return true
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
	if _retired or _picture.texture==null:return
	var raster:=_picture.texture.get_size()
	_sync_screen()
	var scale_factor:=Vector2.ONE*minf(_port.size.x/raster.x,_port.size.y/raster.y)
	_picture.size=raster*scale_factor*_zoom
	var spare:=((_picture.size-_port.size)*.5).max(Vector2.ZERO)
	_can_move=spare.length_squared()>.1
	if not _drag:_port.mouse_default_cursor_shape=CURSOR_DRAG if _can_move else CURSOR_ARROW
	_pan=_pan.clamp(-spare,spare)
	var point:=(_port.size-_picture.size)*.5+_pan
	_picture.position=point if H.Frame.is_wide(self) else point.round()

func _toggle() -> void:
	favorite_requested.emit(_items[_group].id)
	if not is_queued_for_deletion():_sync_heart()

func _hide_bar() -> void:
	_close_popovers()
	_bar.visible=not _bar.visible
	if _bar.visible:H.fade_in(_bar,.14)

func _switch(delta:int) -> void:
	if _items[_group].variants.size()<2:return
	_show(_group,_variant+delta)
	if not _retired and visible and _bar.visible:D.start_focus(_bar.get_node("next" if delta>0 else "prev"))

func _next_motion() -> void:
	var entry:Dictionary=_items[_group]
	if entry.get("motion",[]).is_empty():return
	for i in range(1,entry.variants.size()):
		var n:=wrapi(_variant+i,0,entry.variants.size())
		if entry.variants[n].id in entry.motion:
			_show(_group,n)
			return

func _group_step(delta:int) -> void:
	if _items.size()<2:return
	var target:=wrapi(_group+delta,0,_items.size())
	var variant:int=locate.call(_items[target]) if locate.is_valid() else 0
	_variants_open=false
	_zoom=1.
	_pan=Vector2.ZERO
	_show(target,variant)
	if not _retired and visible and _bar.visible:D.start_focus(_bar.get_node("GroupNext" if delta>0 else "GroupPrev"))

func _back() -> void:
	if not _close_popovers():returned.emit()

func handle_input(event:InputEvent) -> bool:
	if _retired or not visible:return false
	if event is InputEventMouseMotion and _drag:
		# The event belongs to this viewport, even when the OS pointer has
		# already moved on. Apply the same canvas transform as Button picking.
		var cursor:Vector2=get_global_transform_with_canvas().affine_inverse()*event.position
		if not _moved and cursor.distance_to(_initial)<4.45:return true
		_moved=true
		if _can_move:_port.mouse_default_cursor_shape=CURSOR_MOVE
		_pan+=cursor-_last
		_last=cursor
		_position()
		return true
	if event is InputEventMouseButton:
		if event.button_index==MOUSE_BUTTON_RIGHT and event.pressed:
			_back()
			return true
		var cursor:Vector2=get_global_transform_with_canvas().affine_inverse()*event.position
		if _over_tools(cursor) and not _drag:return false
		if event.button_index==MOUSE_BUTTON_LEFT:
			if not event.pressed:
				if not _drag:return false
				if not _moved and cursor.distance_to(_initial)<4.45 and not _close_popovers():_hide_bar()
				_release_drag()
				return true
			_drag=true
			_moved=false
			_initial=cursor
			_last=cursor
			return true
		if event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
			_zoom_step(1 if event.button_index==MOUSE_BUTTON_WHEEL_UP else -1,cursor-_center)
			return true
		if event.pressed and event.button_index in [MOUSE_BUTTON_XBUTTON1,MOUSE_BUTTON_XBUTTON2]:
			_group_step(-1 if event.button_index==MOUSE_BUTTON_XBUTTON1 else 1)
			return true
	if event.is_pressed() and not event.is_echo():
		if event.is_action_pressed("ui_cancel"):_back()
		elif event is InputEventKey:
			match event.keycode:
				KEY_H,KEY_SPACE:_hide_bar()
				KEY_0,KEY_KP_0:_fit()
				KEY_Q:
					if _master==null:return false
					_toggle_quality()
				KEY_B:
					if not _previewable():return false
					_toggle_review()
				KEY_PLUS,KEY_EQUAL,KEY_KP_ADD:_zoom_step(1)
				KEY_MINUS,KEY_KP_SUBTRACT:_zoom_step(-1)
				KEY_PAGEUP:_group_step(-1)
				KEY_PAGEDOWN:_group_step(1)
				KEY_LEFT:_switch(-1)
				KEY_RIGHT:_switch(1)
				KEY_F:_toggle()
				KEY_M:_toggle_motion()
				KEY_D:_next_motion()
				KEY_V:
					if not _bar.visible:_hide_bar()
					_show_variants()
				KEY_F1:
					if not _bar.visible:_hide_bar()
					_help()
				_:return false
		elif event is InputEventJoypadButton and event.button_index in [JOY_BUTTON_LEFT_SHOULDER,JOY_BUTTON_RIGHT_SHOULDER]:
			_switch(-1 if event.button_index==JOY_BUTTON_LEFT_SHOULDER else 1)
		else:return false
		return true
	return false
