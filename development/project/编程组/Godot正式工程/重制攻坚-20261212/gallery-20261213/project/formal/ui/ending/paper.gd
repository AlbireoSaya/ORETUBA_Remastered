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
		if child is Control: child.hide()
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
	var label := H.label(parent,text,bounds,px,color,family,align)
	label.clip_text=true
	label.text_overrun_behavior=TextServer.OVERRUN_TRIM_ELLIPSIS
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

static func seal(parent: Control,key:String,bounds:Rect2) -> void:
	var path:="res://flowchart/art/chapter_stickers/"+key+".png"
	if not ResourceLoader.exists(path):
		path="res://flowchart/art/source_logos/"+key+".png"
	if ResourceLoader.exists(path):
		art(parent,_miniature(path),bounds,false).texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	else:
		var mark:=art(parent,H.icon("seal",64),bounds,false)
		mark.self_modulate=H.RED

static func start_focus(node:Control) -> void:
	if is_instance_valid(node) and node.is_visible_in_tree():
		node.grab_focus.call_deferred()

const Album=preload("res://gallery/album.gdshader")
const L=preload("res://formal/ui/ending/library.gd")
const SHORT={"asuka":"明日香","kyo":"京","hiyoko":"日和子","naru":"鸣","ai":"亚衣","kobato":"小鸠","misaki":"美咲"}
static var _decor:Dictionary={}

# Original stickers and portraits are several hundred pixels across. Cache
# mipmaps for small render sizes, retaining the original aspect and alpha.
static func _miniature(path:String) -> Texture2D:
	if not _decor.has(path):
		var tex:=load(path) as Texture2D
		var raw:=tex.get_image()
		if raw==null or raw.is_empty() or raw.has_mipmaps():return tex
		if raw.is_compressed() and raw.decompress()!=OK:return tex
		if raw.generate_mipmaps()!=OK:return tex
		_decor[path]=ImageTexture.create_from_image(raw)
	return _decor[path]

static func cover(key:String) -> Texture2D:
	if key=="ef10":return H.art("ef10.jpg")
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
	var path:="res://flowchart/art/routes/"+key+".png"
	if ResourceLoader.exists(path):
		var size:=Vector2.ONE*(diameter+6)
		surface(parent,_miniature(path),Rect2(center-size*.5,size),2).texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	else:
		H.pic(parent,H.icon("quill",48),Rect2(center-Vector2.ONE*16,Vector2.ONE*32),H.MUTED)

static func rule(parent:Control,x:float,y:float,width:float,dashed:=false,color:=H.RULE,vertical:=false) -> void:
	var node:=layer(parent,"Rule",Rect2(x,y,1 if vertical else width,width if vertical else 1))
	var end:=Vector2(0,width) if vertical else Vector2(width,0)
	node.draw.connect(func():
		if dashed:node.draw_dashed_line(Vector2.ZERO,end,color,1.,3.)
		else:node.draw_line(Vector2.ZERO,end,color,1.))

static func ruler(parent:Control,text:String,x:float,y:float,width:float) -> void:
	var space:=text.length()*23.0
	var length:=(width-space-28.)*.5
	rule(parent,x,y+14,length,false,Color("#b6696557"))
	rule(parent,x+width-length,y+14,length,false,Color("#b6696557"))
	H.label(parent,text,Rect2(x,y,width,28),20,H.RED,"hui",HORIZONTAL_ALIGNMENT_CENTER,3)

static func color_button(b:Button,normal:Color,hover:=H.RED) -> void:
	for state:String in ["normal","hover","pressed","hover_pressed","focus","disabled"]:
		var color:=hover if state in ["hover","pressed","hover_pressed"] else normal
		if state=="disabled":color.a*=.45
		b.add_theme_color_override("font"+("" if state=="normal" else "_"+state)+"_color",color)
		b.add_theme_color_override("icon_"+state+"_color",color)

static func control(parent:Control,text:String,bounds:Rect2,callback:Callable,glyph:="",px:=22,tint:=H.INK,hot:=H.RED,fill:=Color.TRANSPARENT) -> Button:
	var b:=action(parent,text,bounds,callback,"flat",glyph,px)
	for state:String in ["normal","hover","pressed","hover_pressed","disabled"]:
		b.add_theme_stylebox_override(state,H.box(fill if state in ["hover","pressed","hover_pressed"] else Color.TRANSPARENT,Color.TRANSPARENT,0,0))
	color_button(b,tint,hot)
	return b

static func tool(parent:Control,bounds:Rect2,callback:Callable,glyph:String,hint:String,tint:=H.INK,px:=24,hot:=H.RED) -> Button:
	var b:=control(parent,"",bounds,callback,glyph,px,tint,hot)
	b.tooltip_text=hint
	b.accessibility_name=hint
	b.icon=H.icon(glyph,px)
	return b

static func tab(parent:Control,caption:String,bounds:Rect2,fn:Callable,selected:bool) -> Button:
	var b:=control(parent,caption,bounds,fn,"",22,H.RED if selected else H.INK)
	b.set_meta("ui_tone","page")
	if selected:
		if not _decor.has("underline"):
			_decor.underline=H.svg('<path fill="#ad3746" d="M0 .75L92 0 100 1.5 17 3 2 2.52Z"/>',256,9,"0 0 100 3")
		var line:=H.pic(b,_decor.underline,Rect2(14,bounds.size.y-3,bounds.size.x-28,3))
		line.rotation_degrees=-1.
	return b

static func rail(b:Button,selected:bool,shelf:=false) -> void:
	var w:=b.size.x
	var h:=b.size.y
	var strip:=5
	if shelf:b.set_meta("ui_tone","page")
	for state:String in ["normal","hover","pressed","hover_pressed","disabled"]:
		var bg:=Color("#f4e6d0") if state in ["hover","pressed","hover_pressed"] else Color.TRANSPARENT
		# One rectangle keeps the coloured spine flush with fractional-height rows.
		var style:=H.box(H.DEEP if selected else bg,Color.TRANSPARENT,0,0,3 if selected else 0)
		if selected:
			style.border_color=Color("#bb4653")
			style.border_width_left=strip
		b.add_theme_stylebox_override(state,style)
	if selected:
		var inset:=5 if shelf else 4
		var left:=strip+inset
		var edge:=Color("#ffffff60") if shelf else Color("#ffffff77")
		rule(b,left,inset,w-left-inset,true,edge)
		rule(b,left,h-inset,w-left-inset,true,edge)
		rule(b,left,inset,h-inset*2,true,edge,true)
		rule(b,w-inset,inset,h-inset*2,true,edge,true)
	elif shelf:rule(b,0,h-1,w,true,Color("#7696af70"))

static func gradient(parent:Control,bounds:Rect2,a:Color,b:Color) -> TextureRect:
	var g:=Gradient.new()
	g.colors=PackedColorArray([a,b])
	var tex:=GradientTexture2D.new()
	tex.gradient=g
	tex.width=1
	tex.height=128
	tex.fill_to=Vector2.DOWN
	return H.pic(parent,tex,bounds)

static func plate(parent:Control,key:String,origin:Vector2,small:=false) -> Control:
	var width:=475. if small else 784.
	var pad:=10. if small else 14.
	var picture_h:=(width-2.*pad)*.75
	var height:=pad*2.+picture_h+(71. if small else 69.)
	var item:=layer(parent,"Photo" if small else "SelectedEnding",Rect2(origin,Vector2(width,height)))
	item.pivot_offset=item.size*.5
	item.rotation_degrees=-3. if small else -1.2
	box(item,Rect2(Vector2.ZERO,item.size),Color.WHITE,Color("#86745225"),10,0)
	var source:=L.photo(key) if not key.is_empty() else null
	if source!=null:
		art(item,source,Rect2(pad,pad,width-pad*2.,picture_h),false)
	else:
		title(item,"通关个人线后，可在这里重看结局。" if key.is_empty() else "结尾画面暂不可用",Rect2(pad,pad,width-pad*2.,picture_h),27,H.MUTED)
	if not key.is_empty():
		var x:=pad+(7 if small else 15)
		var y:=pad+picture_h+(12 if small else 11)
		seal(item,"otr" if key=="ai" else "otv" if key=="misaki" else "ot",Rect2(x,y,88,58))
		H.label(item,L.NAMES[key],Rect2(x+(101 if small else 106),y,186 if small else 364,58),28 if small else 34,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT,2)
		H.label(item,"Good End",Rect2(width-x-168,y,168,58),21 if small else 26,H.RED,"roman",HORIZONTAL_ALIGNMENT_RIGHT,1)
	if not _decor.has("tape"):
		_decor.tape=H.svg('<path fill="#edddb9" d="M0 1.4 100 0 98 10.85 100 25.55 99 35 1 35 0 24.15 1 16.1Z"/>',450,80,"0 0 100 35")
	var tape:=H.pic(item,_decor.tape,Rect2(width*.38,-12,width*.24,35),Color("#ffffffcf"))
	tape.pivot_offset=tape.size*.5
	tape.rotation_degrees=3.7
	return item

static func pagination(parent:Control,page:int,total:int,go:Callable) -> void:
	var left:=tool(parent,Rect2(519,880,44,44),go.bind(-1) if page>0 else Callable(),"left","上一页")
	var right:=tool(parent,Rect2(687,880,44,44),go.bind(1) if page+1<total else Callable(),"right","下一页")
	for b in [left,right]:b.set_meta("ui_tone","page")
	title(parent,"%02d"%(page+1),Rect2(565,872,56,60),30,H.RED,"roman")
	title(parent,"/",Rect2(619,872,18,60),22,H.INK,"roman")
	title(parent,"%02d"%total,Rect2(634,872,54,60),20,H.MUTED,"roman")

static func slider(s:HSlider,cinema:=false) -> void:
	var rail:=H.box(Color("#ffffff66") if cinema else Color("#53798a44"),Color.TRANSPARENT,0,1)
	rail.content_margin_top=3
	rail.content_margin_bottom=3
	s.add_theme_stylebox_override("slider",rail)
	for state in ["grabber_area","grabber_area_highlight"]:
		var fill:=rail.duplicate() as StyleBoxFlat
		fill.bg_color=Color("#ffdeb3") if cinema else H.RED
		s.add_theme_stylebox_override(state,fill)
	var knob:=H.svg('<circle fill="#ffdeb3" cx="12" cy="12" r="8"/>' if cinema else '<path d="M12 1L23 12L12 23L1 12Z" fill="#fff7e5" stroke="#ac3943"/><path d="M12 4L20 12L12 20L4 12Z" fill="#ab3e4a"/>',24,24,"0 0 24 24")
	for state in ["grabber","grabber_highlight","grabber_disabled"]:s.add_theme_icon_override(state,knob)

