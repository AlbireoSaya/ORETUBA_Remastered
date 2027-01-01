extends RefCounted
const H = preload("res://formal/ui/h12.gd")


static func layer(parent: Control, id: String, bounds:=Rect2(0,0,1280,960), capture:=false) -> Control:
	var node:=Control.new()
	node.name=id
	node.mouse_filter=Control.MOUSE_FILTER_STOP if capture else Control.MOUSE_FILTER_IGNORE
	parent.add_child(node)
	node.position=bounds.position
	node.size=bounds.size
	return node

static func clear(parent: Control) -> void:
	for child in parent.get_children():
		if child.is_queued_for_deletion():continue
		if child is Control:child.hide()
		child.name="Retired"+str(child.get_instance_id())
		child.queue_free()

static func box(parent: Control, bounds: Rect2, color:=H.PAPER, edge:=H.RULE, shadow:=0, radius:=3) -> Panel:
	var frame := Panel.new()
	parent.add_child(frame)
	frame.mouse_filter=Control.MOUSE_FILTER_IGNORE
	frame.add_theme_stylebox_override("panel",H.box(color,edge,1,radius,shadow))
	frame.position=bounds.position
	frame.size=bounds.size
	return frame

static func title(parent: Control, text:String, bounds:Rect2, px:int, color:=H.INK, family:="hui", align:=HORIZONTAL_ALIGNMENT_CENTER) -> Label:
	# Enable clipping before the text can stretch the initial rectangle.
	var label := H.label(parent,"",bounds,px,color,family,align)
	label.clip_text=true
	label.text_overrun_behavior=TextServer.OVERRUN_TRIM_ELLIPSIS
	label.text=text
	return label

static func action(parent:Control, text:String, bounds:Rect2, fn:Callable, kind:="normal", glyph:="", px:=24) -> Button:
	var btn:=Button.new()
	parent.add_child(btn)
	btn.text=text
	btn.clip_text=true
	btn.disabled=not fn.is_valid()
	H.button(btn,kind,px)
	if not glyph.is_empty():
		btn.icon=H.icon(glyph,mini(px,24))
		if text.is_empty():btn.icon_alignment=HORIZONTAL_ALIGNMENT_CENTER
	btn.position=bounds.position
	btn.size=bounds.size
	if fn.is_valid():btn.pressed.connect(fn)
	else:btn.mouse_default_cursor_shape=Control.CURSOR_ARROW
	return btn

static func art(parent: Control, texture: Texture2D, bounds:Rect2, covered:=true) -> TextureRect:
	var img:=H.pic(parent,texture,bounds)
	img.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_COVERED if covered else TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	return img

static func seal(parent:Control,key:String,bounds:Rect2) -> void:
	art(parent,H.sticker(key if key in SHORT else "bird"),bounds,false)

const PENDING_FOCUS := &"_wingless_pending_focus"

static func start_focus(node:Control) -> void:
	if is_instance_valid(node) and node.is_visible_in_tree():
		var viewport := node.get_viewport()
		var current := viewport.gui_get_focus_owner()
		var request: WeakRef = weakref(node)
		viewport.set_meta(PENDING_FOCUS, request)
		_focus_when_ready.call_deferred(weakref(viewport), request, current.get_instance_id() if current else 0)

static func _focus_when_ready(owner:WeakRef,ref:WeakRef,previous:int) -> void:
	# The newest request wins, unless the player has already moved focus.
	var viewport := owner.get_ref() as Viewport
	if viewport == null or not viewport.has_meta(PENDING_FOCUS) or viewport.get_meta(PENDING_FOCUS) != ref:
		return
	viewport.remove_meta(PENDING_FOCUS)
	var current := viewport.gui_get_focus_owner()
	if current != null and current.get_instance_id() != previous:
		return
	var node:=ref.get_ref() as Control
	if is_instance_valid(node) and node.is_visible_in_tree() and not node.is_queued_for_deletion() \
			and node.get_viewport()==viewport and node.get_focus_mode_with_override()!=Control.FOCUS_NONE:
		node.grab_focus()

const Album=preload("res://gallery/album.gdshader")
const L=preload("res://formal/ui/ending/library.gd")
const SHORT={"asuka":"明日香","kyo":"京","hiyoko":"日和子","naru":"鸣","ai":"亚衣","kobato":"小鸠","misaki":"美咲"}
static var _decor:Dictionary={}


static func cover(key:String) -> Texture2D:
	if key=="ef10":return H.twin()
	var file:="res://gallery/art/"+key+".jpg"
	if ResourceLoader.exists(file):return load(file) as Texture2D
	if OS.has_feature("editor") and FileAccess.file_exists(file):
		return ImageTexture.create_from_image(Image.load_from_file(file))
	return null

static func surface(parent:Control, source:Texture2D, bounds:Rect2, mode:int) -> TextureRect:
	if mode==1:
		if not _decor.has("white"):_decor.white=H.svg('<rect width="1" height="1" fill="white"/>',1,1,"0 0 1 1")
		source=_decor.white
	var node:=H.pic(parent,source,bounds)
	node.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	var mat:=ShaderMaterial.new()
	mat.shader=Album
	mat.set_shader_parameter("mode",mode)
	mat.set_shader_parameter("extent",bounds.size)
	if source!=null:mat.set_shader_parameter("image_size",source.get_size())
	node.material=mat
	return node

static func avatar(parent:Control,key:String,center:Vector2,diameter:int) -> void:
	var bounds:=Rect2(center-Vector2.ONE*diameter*.5,Vector2.ONE*diameter)
	seal(parent,key,bounds)

static func rule(parent:Control,x:float,y:float,width:float,dashed:=false,color:=H.RULE,vertical:=false) -> void:
	var node:=layer(parent,"Rule",Rect2(x,y,1 if vertical else width,width if vertical else 1))
	var end:=Vector2(0,width) if vertical else Vector2(width,0)
	node.draw.connect(func():
		if dashed:node.draw_dashed_line(Vector2.ZERO,end,color,1.,3.)
		else:node.draw_line(Vector2.ZERO,end,color,1.))


static func color_button(b:Button,normal:Color,hover:=H.RED) -> void:
	b.begin_bulk_theme_override()
	_apply_colors(b,normal,hover)
	b.end_bulk_theme_override()

static func _apply_colors(b:Button,normal:Color,hover:Color) -> void:
	for state:String in ["normal","hover","pressed","hover_pressed","focus","disabled"]:
		var color:=hover if state in ["hover","pressed","hover_pressed"] else normal
		if state=="disabled":color.a*=.45
		b.add_theme_color_override("font"+("" if state=="normal" else "_"+state)+"_color",color)
		b.add_theme_color_override("icon_"+state+"_color",color)

static func control(parent:Control,text:String,bounds:Rect2,callback:Callable,glyph:="",px:=22,tint:=H.INK,hot:=H.RED,fill:=Color.TRANSPARENT) -> Button:
	var b:=action(parent,text,bounds,callback,"flat",glyph,px)
	b.begin_bulk_theme_override()
	for state:String in ["normal","hover","pressed","hover_pressed","disabled"]:
		b.add_theme_stylebox_override(state,H.box(fill if state in ["hover","pressed","hover_pressed"] else Color.TRANSPARENT,Color.TRANSPARENT,0,0))
	_apply_colors(b,tint,hot)
	b.end_bulk_theme_override()
	return b

static func tool(parent:Control,bounds:Rect2,callback:Callable,glyph:String,hint:String,tint:=H.INK,px:=24,hot:=H.RED) -> Button:
	var b:=control(parent,"",bounds,callback,glyph,px,tint,hot)
	b.tooltip_text=hint
	b.accessibility_name=hint
	b.icon=H.icon(glyph,px)
	return b

static func tab(parent:Control,caption:String,bounds:Rect2,fn:Callable,selected:bool) -> Button:
	var b:=control(parent,caption,bounds,fn,"",23,Color("#005f98") if selected else H.INK,H.RED,Color("#cceaff66"))
	b.set_meta("ui_tone","page")
	b.add_theme_font_override("font",H.tracked(H.hui(),2))
	if selected:
		if not _decor.has("brush"):
			_decor.brush=H.svg('<defs><linearGradient id="w"><stop stop-color="#5db9ef" stop-opacity=".47"/><stop offset="1" stop-color="#ace3ff" stop-opacity=".18"/></linearGradient></defs><path fill="url(#w)" d="M2 26L9 25 3 18 24 15 45 20 87 12 80 17 99 16 95 36 99 40 94 51 100 64 92 67 99 81 75 81 59 90 10 87 0 92 5 73 0 66 3 52 0 42Z"/>',384,96,"0 0 100 100")
		var bg:=H.pic(b,_decor.brush,Rect2(0,4,b.size.x,b.size.y-4))
		bg.show_behind_parent=true
		box(b,Rect2(b.size.x*.36,b.size.y-3,b.size.x*.28,3),Color("#1487bf"),Color.TRANSPARENT,0,2)
	return b

static func rail(b:Button,selected:bool,shelf:=false) -> void:
	b.set_meta("ui_tone","page")
	b.begin_bulk_theme_override()
	for state:String in ["normal","hover","pressed","hover_pressed","disabled"]:
		var bg:=Color("#d9f2ff99") if state in ["hover","pressed","hover_pressed"] else Color.TRANSPARENT
		var style:=H.box(Color("#cceaff") if selected and shelf else bg,Color.TRANSPARENT,0,4)
		b.add_theme_stylebox_override(state,style)
	b.end_bulk_theme_override()
	if selected and not shelf:
		var paint:=gradient(b,Rect2(Vector2.ZERO,b.size),Color("#cceaff"),Color("#d9f2ff00"))
		paint.texture.width=240
		paint.texture.height=1
		paint.texture.fill_to=Vector2.RIGHT
		box(b,Rect2(0,0,4,b.size.y),Color("#1784b7"),Color.TRANSPARENT,0,1)
	if shelf:rule(b,0,b.size.y-1,b.size.x,false,Color("#7696af55"))

static func gradient(parent:Control,bounds:Rect2,a:Color,b:Color) -> TextureRect:
	var g:=Gradient.new()
	g.colors=PackedColorArray([a,b])
	var tex:=GradientTexture2D.new()
	tex.gradient=g
	tex.width=1
	tex.height=128
	tex.fill_to=Vector2.DOWN
	return H.pic(parent,tex,bounds)


static func pagination(parent:Control,page:int,total:int,go:Callable) -> void:
	var left:=tool(parent,Rect2(558,894,44,44),go.bind(-1) if page>0 else Callable(),"left","上一页")
	var right:=tool(parent,Rect2(675,894,44,44),go.bind(1) if page+1<total else Callable(),"right","下一页")
	left.name="PagePrev"
	right.name="PageNext"
	for b: Button in [left,right]:
		b.set_meta("ui_tone","page")
		if b.disabled:b.focus_mode=Control.FOCUS_NONE
	title(parent,"%02d"%(page+1),Rect2(602,886,33,60),18,H.RED,"roman")
	title(parent,"/",Rect2(635,886,15,60),17,H.INK,"roman")
	title(parent,"%02d"%total,Rect2(650,886,30,60),18,H.MUTED,"roman")

static func slider(s:HSlider,cinema:=false) -> void:
	var rail:=H.box(Color("#ffffff66") if cinema else Color("#53798a44"),Color.TRANSPARENT,0,1)
	rail.content_margin_top=3
	rail.content_margin_bottom=3
	s.add_theme_stylebox_override("slider",rail)
	for state in ["grabber_area","grabber_area_highlight"]:
		var fill:=rail.duplicate() as StyleBoxFlat
		fill.bg_color=Color("#cceaff") if cinema else H.RED
		s.add_theme_stylebox_override(state,fill)
	var knob:=H.svg('<circle fill="#cceaff" cx="12" cy="12" r="8"/>' if cinema else '<circle fill="#1479ae" cx="12" cy="12" r="8"/>',24,24,"0 0 24 24")
	for state in ["grabber","grabber_highlight","grabber_disabled"]:s.add_theme_icon_override(state,knob)
