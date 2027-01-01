extends Label
## Keep the unmodified storage receipt in text. The visible hierarchy is a
## compact bottom receipt. New artwork alone needs its interactive card.
const H := preload("res://formal/ui/h12.gd")
signal photograph_pressed
var _busy:TextureRect
var _flight:TextureRect
var _photo:Button
var _anim:Tween
var _receipt:Label
var _dismiss:Button
var _icon:TextureRect
var _heading:Label
var _caption:Label

func _ready() -> void:
	add_theme_constant_override("outline_size",0)
	add_theme_constant_override("shadow_outline_size",0)
	add_theme_color_override("font_shadow_color",Color.TRANSPARENT)
	H.font(self,20,Color("#f8fcff"),"sans")
	add_theme_font_override("font",H.tracked(H.sans(),1))
	horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	mouse_filter = MOUSE_FILTER_IGNORE
	clip_text = true
	_receipt = H.label(self,"",Rect2(),20,Color.WHITE,"sans",HORIZONTAL_ALIGNMENT_CENTER)
	_receipt.add_theme_constant_override("outline_size",1)
	_receipt.add_theme_color_override("font_outline_color",Color("#f8fcff90"))
	_receipt.hide()
	_dismiss = Button.new()
	add_child(_dismiss)
	_dismiss.name = "DismissNotice"
	H.button(_dismiss,"flat",16)
	_dismiss.focus_mode = FOCUS_NONE
	_dismiss.accessibility_name = "关闭提示"
	_dismiss.pressed.connect(hide)
	for state in ["normal","hover","pressed","hover_pressed"]:
		_dismiss.add_theme_stylebox_override(state,H.box(Color("#d6efff") if state=="hover" else Color.TRANSPARENT,Color.TRANSPARENT,0,0))
	_dismiss.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	_dismiss.icon = H.icon("close",16)
	_dismiss.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_icon = H.pic(self,null,Rect2(29,21,44,44),Color("#335776"))
	_heading = H.label(self,"",Rect2(95,9,0,37),24,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT,1)
	_caption = H.label(self,"",Rect2(95,48,0,25),15,Color("#506780"),"sans")

func present(message:String,card:PackedStringArray,in_story:bool,mode:String,crowded:bool=false) -> void:
	if _anim: _anim.kill()
	if _busy: _busy.hide()
	if _photo: _photo.hide()
	text = message
	var rich := card.size()==3 and card[2]=="gallery"
	var compact := card.size()==3 and not rich
	_receipt.visible = compact
	for item:Control in [_icon,_heading,_caption,_dismiss]:
		item.visible = rich
	modulate.a = 1.
	if rich:
		autowrap_mode = TextServer.AUTOWRAP_OFF
		add_theme_color_override("font_color",Color.TRANSPARENT)
		var style := H.box(Color("#f5fbff"),H.RED,0,7,14)
		style.border_width_left = 6
		style.shadow_offset = Vector2(0,8)
		style.shadow_color = Color("#10273a39")
		add_theme_stylebox_override("normal",style)
		H.rect(_heading,95,9,0,37)
		H.rect(_caption,95,48,0,25)
		_heading.text = card[0]
		_caption.text = card[1]
		_icon.texture = H.icon(card[2],88)
		var w := maxf(278.,141.+maxf(_heading.get_combined_minimum_size().x,_caption.get_combined_minimum_size().x))
		H.rect(self,38 if in_story else 1223-w,(101 if mode.is_empty() else 143) if in_story else 135,w,86)
		H.rect(_dismiss,w-33,5,28,28)
	elif compact:
		# Keep .text unchanged for consumers of the exact save/recovery receipt.
		autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
		add_theme_color_override("font_color",Color.TRANSPARENT)
		var toast:=H.box(Color("#082745f2"),Color.TRANSPARENT,0,4,10)
		toast.shadow_color=Color("#13264136")
		toast.shadow_offset=Vector2(0,5)
		add_theme_stylebox_override("normal",toast)
		_receipt.text=card[0]
		var width:=clampf(ceilf(_receipt.get_combined_minimum_size().x)+63.,214.,1190.)
		size=Vector2(width,54.)
		position=Vector2((1280.-size.x)*.5,(628. if crowded else 856.)-size.y)
		H.rect(_receipt,0,0,size.x,size.y)
	else:
		add_theme_color_override("font_color",Color("#f8fcff"))
		var toast := H.box(Color("#082745f2"),Color.TRANSPARENT,0,4,10)
		toast.shadow_color = Color("#13264136")
		toast.shadow_offset = Vector2(0,5)
		toast.content_margin_left = 30
		toast.content_margin_right = 30
		toast.content_margin_top = 14
		toast.content_margin_bottom = 14
		add_theme_stylebox_override("normal",toast)
		var face := get_theme_font("font")
		var width := minf(1116.,ceilf(face.get_string_size(message,HORIZONTAL_ALIGNMENT_LEFT,-1,20).x)+64)
		autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		size = Vector2(width,0)
		# A clipped Label can report a minimum of one pixel plus its
		# margins. Measure the lines at the actual wrapping width.
		var lines := get_line_count()
		var height := toast.get_minimum_size().y + maxf(0.,lines-1)*get_theme_constant("line_spacing")
		for index in lines:
			height += get_line_height(index)
		size.y = maxf(56.,ceilf(height)+2.0)
		position = Vector2((1280.-size.x)*.5,(628. if crowded else 866.)-size.y)
	show()
	if H.reduced: return
	var target := position
	var t := .38 if rich else .21
	modulate.a = 0.
	position += Vector2(-15,6) if rich else Vector2(0,9)
	_anim = create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_anim.tween_property(self,"modulate:a",1.,t)
	_anim.tween_property(self,"position",target,t)

func retire() -> void:
	if _anim: _anim.kill()
	if H.reduced or not is_visible_in_tree():
		hide()
		return
	_anim = create_tween().set_parallel().set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	_anim.tween_property(self,"modulate:a",0.,.21)
	_anim.tween_property(self,"position:y",position.y+(-8 if _heading.visible else 9),.21)
	_anim.chain().tween_callback(hide)

func present_photo(tex:Texture2D,mode:String) -> void:
	present("新 CG 已收录",["新 CG 已收录","鉴赏模式","gallery"],true,mode)
	_icon.hide()
	size = Vector2(370,92)
	H.rect(_dismiss,337,5,28,28)
	H.rect(_heading,128,11,163,37)
	H.rect(_caption,128,49,161,25)
	if not _photo:
		_photo = Button.new()
		add_child(_photo)
		_photo.name = "ViewPicture"
		_photo.focus_mode = FOCUS_NONE
		_photo.accessibility_name = "查看新收录的 CG"
		_photo.mouse_default_cursor_shape = CURSOR_POINTING_HAND
		_photo.pressed.connect(photograph_pressed.emit)
		H.rect(_photo,8,0,324,92)
		for state in ["normal","hover","pressed","hover_pressed"]:
			_photo.add_theme_stylebox_override(state,H.box(Color("#107cb41c") if state=="hover" else Color.TRANSPARENT,Color.TRANSPARENT,0,0))
		H.pic(_photo,H.icon("right",40),Rect2(287,36,20,20),H.INK)
		var frame := Panel.new()
		_photo.add_child(frame)
		frame.name = "Frame"
		frame.mouse_filter = MOUSE_FILTER_IGNORE
		frame.add_theme_stylebox_override("panel",H.box(Color.WHITE,Color.TRANSPARENT,0,0,6))
		H.rect(frame,13,14,94,71)
		frame.rotation_degrees = 0
		var pic:=H.pic(frame,null,Rect2(3,3,88,65))
		pic.name="NewCG"
		pic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_photo.get_node("Frame/NewCG").texture = tex
	_photo.show()

func present_load(message:String,chapter:String="",slot:String="") -> void:
	if _anim: _anim.kill()
	if _photo: _photo.hide()
	for item:Control in [_icon,_heading,_caption,_dismiss,_receipt]: item.hide()
	text = message
	autowrap_mode = TextServer.AUTOWRAP_OFF
	add_theme_color_override("font_color",Color.TRANSPARENT)
	add_theme_stylebox_override("normal",StyleBoxEmpty.new())
	H.rect(self,0,0,1280,960)
	modulate.a = 1.
	if not _busy:
		_busy = H.pic(self,H.paper_texture(),Rect2(0,0,1280,960))
		H.paper(_busy,false)
		_busy.draw.connect(func() -> void:
			_busy.draw_line(Vector2(493,588),Vector2(787,588),H.RULE,2))
		_flight = H.pic(_busy,H.sticker("bird"),Rect2(603,337,74,56))
		H.label(_busy,"",Rect2(290,430,700,61),38,H.INK,"hui",HORIZONTAL_ALIGNMENT_CENTER,4).name="Operation"
		var subtitle := H.label(_busy,"",Rect2(160,511,960,42),22,H.MUTED,"hui",HORIZONTAL_ALIGNMENT_CENTER,3)
		subtitle.name = "Destination"
		subtitle.clip_text = true
		subtitle.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_busy.get_node("Operation").text = ("正在读取　"+slot if not slot.is_empty() else "正在读取快速存档") if chapter.is_empty() else "正在进入下一章"
	_busy.get_node("Destination").text = chapter
	_busy.show()
	show()
	_flight.position.x = 603.
	if H.reduced: return
	_flight.position.x = 560.
	_anim = create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_anim.tween_property(_flight,"position:x",646.,1.24)
	if chapter.is_empty():
		_anim.set_loops()
		_anim.tween_property(_flight,"position:x",560.,1.24)
	else:
		_anim.parallel().tween_property(self,"modulate:a",0.,.31).set_delay(.99)
		_anim.tween_callback(hide)

func end_transfer() -> void:
	if _anim: _anim.kill()
	hide()
