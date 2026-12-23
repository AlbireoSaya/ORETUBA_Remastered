extends RefCounted
const H := preload("res://formal/ui/h12.gd")
const Book := preload("res://flowchart/flow_library.gd")

static func button(_owner: Control, parent: Control, key: String, caption: String, rect: Rect2, callback: Callable,
		icon := "", kind := "flat", pixels := 22, hint := "") -> Button:
	var b := Button.new()
	b.name = key
	if key in ["Guide"]:
		b.set_meta("ui_tone","guide")
	elif key.begins_with("Route_") or key.begins_with("Section_") or key.begins_with("Hero_") or key.begins_with("Entry_") \
			or key in ["PreviousChoice","NextChoice","QuickJump","QuickMore","GuideOff"]:
		b.set_meta("ui_tone","page")
	elif key in ["ReturnButton","Back","Cancel"]:
		b.set_meta("ui_tone","back")
	elif key in ["Close","Done"]:
		b.set_meta("ui_tone","close")
	parent.add_child(b)
	b.text = caption
	b.accessibility_name = hint if not hint.is_empty() else caption
	b.tooltip_text = hint
	b.clip_text = true
	b.focus_mode = Control.FOCUS_ALL
	b.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	H.button(b,kind,pixels)
	if not icon.is_empty():
		b.icon = H.icon(icon,mini(25,pixels))
		b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER if caption.is_empty() else HORIZONTAL_ALIGNMENT_LEFT
	b.position = rect.position
	b.size = rect.size
	if not icon.is_empty() and not caption.is_empty():
		center_label(b)
	b.pressed.connect(callback)
	return b

static func art(parent: Control, key: String, rect: Rect2, portrait := false) -> TextureRect:
	var image := H.pic(parent,Book.art(key,portrait),rect)
	image.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	image.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	return image

# A CanvasItem draws before its children. Keep ink above both stationery
# backgrounds (the page and the sheet) without stealing any mouse events.
static func _ink_layer(parent: Control) -> Control:
	var layer: Control = parent.get_node_or_null("Rulings")
	if layer == null:
		layer = Control.new()
		layer.name = "Rulings"
		layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
		parent.add_child(layer)
		layer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	return layer

static func rule(parent: Control, from: Vector2, to: Vector2, dashed := true) -> void:
	var layer := _ink_layer(parent) if not parent is Button else parent
	layer.draw.connect(func() -> void:
		if dashed:
			layer.draw_dashed_line(from,to,H.RULE,1.,5.)
		else:
			layer.draw_line(from,to,H.RULE,1.))
	layer.queue_redraw()

static func caption(parent: Control, text: String, rect: Rect2, pixels: int, color := H.INK, font := "hui",
		alignment := HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var label := H.label(parent,text,rect,pixels,color,font,alignment)
	label.clip_text = true
	label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	label.size = rect.size
	return label

static func wrapped(parent: Control, text: String, rect: Rect2, pixels: int, color := H.INK, font := "hui") -> Label:
	var label := caption(parent,text,rect,pixels,color,font)
	label.text_overrun_behavior = TextServer.OVERRUN_NO_TRIMMING
	label.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
	label.add_theme_constant_override("line_spacing",0)
	label.size = rect.size
	return label

static func row_style(b: Button, active: bool) -> void:
	b.add_theme_stylebox_override("normal",H.box(Color("#f6ebd6") if active and not str(b.name).begins_with("Entry_") else Color.TRANSPARENT,Color.TRANSPARENT,0,0))
	b.add_theme_stylebox_override("hover",H.box(Color("#e4edf0"),H.RULE,1,0))
	b.add_theme_stylebox_override("pressed",H.box(Color("#f6dfcb"),H.RED,1,0))
	b.add_theme_stylebox_override("hover_pressed",H.box(Color("#f6dfcb"),H.RED,1,0))
	b.add_theme_stylebox_override("focus",H.box(Color("#e4edf0"),Color("#36729c"),2,0))
	if str(b.name).begins_with("Entry_") and not b.has_node("ActiveStrip"):
		var strip := ColorRect.new()
		strip.name = "ActiveStrip"
		strip.visible = active
		b.add_child(strip)
		strip.mouse_filter = Control.MOUSE_FILTER_IGNORE
		strip.color = H.RED
		H.rect(strip,0,12,4,b.size.y-24)
	rule(b,Vector2(2,b.size.y-1),Vector2(b.size.x-2,b.size.y-1))

static var _rail_ink: GradientTexture2D

static func route_style(b: Button, active: bool) -> void:
	if not b.has_meta("selected"):
		if _rail_ink==null:
			_rail_ink = GradientTexture2D.new()
			_rail_ink.gradient = Gradient.new()
			_rail_ink.gradient.colors = PackedColorArray([Color("#235075"),Color("#28415c")])
			_rail_ink.fill_to = Vector2(1.,.176)
		b.draw.connect(func() -> void:
			if b.get_meta("selected",false):
				# Share the gradient's full vertical span, including at fractional scales.
				var row := Rect2(Vector2.ZERO,b.size)
				b.draw_texture_rect(_rail_ink,row,false)
				var strip := 5.
				b.draw_rect(Rect2(row.position,Vector2(strip,row.size.y)),Color("#c84e54"))
				var edges := [Vector2(4+strip,4),Vector2(b.size.x-4,4),b.size-Vector2(4,4),Vector2(4+strip,b.size.y-4)]
				for i in 4:
					b.draw_dashed_line(edges[i],edges[(i+1)%4],Color("#ffffff88"),1.,3.))
		b.add_theme_stylebox_override("normal",H.box(Color.TRANSPARENT,Color.TRANSPARENT,0,0))
		b.add_theme_stylebox_override("hover",H.box(Color("#f1e9d8"),Color.TRANSPARENT,0,0))
		b.add_theme_stylebox_override("pressed",H.box(Color("#f3ddc8"),H.RED,1,0))
	b.set_meta("selected",active)
	b.get_node("Caption").add_theme_color_override("font_color",Color.WHITE if active else H.INK)
	if not b.has_meta("rail_events"):
		b.set_meta("rail_events",true)
		b.mouse_entered.connect(_rail_text.bind(b,true))
		b.mouse_exited.connect(_rail_text.bind(b,false))
	_rail_text(b,b.is_hovered())
	b.queue_redraw()

static func _rail_text(b: Button, hover: bool) -> void:
	b.get_node("Caption").add_theme_color_override("font_color",Color.WHITE if b.get_meta("selected",false) else H.RED if hover else H.INK)

# r05 .avatar uses the original 136% image cropped from the right, with two
# concentric rings outside the portrait. Derive the crop from the actual texture.
static var _portrait_shader: Shader
static func route_portrait(parent: Control, route: String, rect: Rect2) -> TextureRect:
	var emblem := route in ["common","prelude"]
	var src := H.icon("quill" if route=="common" else "seal",100) if emblem else Book.art(route,true)
	var image := H.pic(parent,src,rect.grow(3))
	image.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	if _portrait_shader == null:
		_portrait_shader = Shader.new()
		_portrait_shader.code = """shader_type canvas_item;
render_mode unshaded;
uniform bool emblem = false;
uniform float diameter = 47.;
varying vec4 tint;
void vertex(){tint = COLOR;}
void fragment() {
	vec2 p = (UV-.5)*(diameter+6.);
	vec2 uv = p/diameter+.5;
	vec2 crop = vec2(1.-(1.27-uv.x)*TEXTURE_PIXEL_SIZE.x/(1.36*TEXTURE_PIXEL_SIZE.y), (uv.y+.14)/1.36);
	if (emblem) { crop = (uv-.5)/.77+.5; }
	vec4 face = texture(TEXTURE,clamp(crop,0.,1.));
	float d = length(p)-diameter*.5;
	float aa = max(fwidth(d)*.55,.22);
	vec3 c = emblem ? mix(vec3(1.,.98,.94),vec3(.678,.216,.275),face.a) : mix(vec3(.875,.922,.945),face.rgb,face.a);
	c = mix(c,vec3(1.),smoothstep(-aa,aa,d));
	c = mix(c,vec3(.62,.706,.76),smoothstep(2.-aa,2.+aa,d));
	COLOR = vec4(c,1.-smoothstep(3.-aa,3.+aa,d))*tint;
}"""
	var mat := ShaderMaterial.new()
	mat.shader = _portrait_shader
	mat.set_shader_parameter("diameter",rect.size.x)
	mat.set_shader_parameter("emblem",emblem)
	image.material = mat
	return image

static var _plane: Texture2D
static func plane() -> Texture2D:
	if _plane == null:
		_plane = H.svg('<path d="M2 10 22 3l-7 18-4-7-9-4Z M11 14 22 3 M11 14l-3 6 1-7" fill="none" stroke="white" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',21,21,"0 0 24 24")
	return _plane

static func ruler(parent: Control, title: String, rect: Rect2) -> void:
	var label := caption(parent,title,rect,20,H.RED,"hui",HORIZONTAL_ALIGNMENT_CENTER)
	label.add_theme_font_override("font",H.tracked(H.hui(),3))
	var gap := title.length()*11.5+14.
	var layer := _ink_layer(parent)
	layer.draw.connect(func() -> void:
		var center := rect.get_center()
		layer.draw_line(Vector2(rect.position.x,center.y),center-Vector2(gap,0),Color("#b6696557"),1.)
		layer.draw_line(center+Vector2(gap,0),Vector2(rect.end.x,center.y),Color("#b6696557"),1.))

static func veil_material() -> ShaderMaterial:
	var shader := Shader.new()
	shader.code = """shader_type canvas_item;
render_mode unshaded;
uniform sampler2D chart : hint_screen_texture, repeat_disable, filter_linear_mipmap;
void fragment(){
	vec3 behind = textureLod(chart,SCREEN_UV,2.2).rgb;
	COLOR = vec4(mix(behind,COLOR.rgb,COLOR.a),1.);
}"""
	var mat := ShaderMaterial.new()
	mat.shader = shader
	return mat

static func sheet_header(sheet: Panel, title: String, sub: String, inset := 40) -> Control:
	var frame := Control.new()
	frame.name = "Manuscript"
	sheet.add_child(frame)
	sheet.move_child(frame,0)
	frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	frame.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var paper := ColorRect.new()
	paper.name = "Stationery"
	frame.add_child(paper)
	paper.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	H.sheet(paper,2,H.PAPER,8.,19.,45.)
	rule(frame,Vector2(inset,96),Vector2(sheet.size.x-inset,96),false)
	H.pic(frame,H.icon("quill",76),Rect2(inset,39,30,30),H.RED)
	var heading := caption(frame,title,Rect2(inset+42,23,350,61),35)
	heading.add_theme_font_override("font",H.tracked(H.hui(),2))
	var tx := heading.get_theme_font("font").get_string_size(title,HORIZONTAL_ALIGNMENT_LEFT,-1,35).x+inset+54.
	var english := caption(frame,sub,Rect2(tx,32,sheet.size.x-tx-95,48),19,H.RED,"roman")
	english.add_theme_font_override("font",H.tracked(H.roman(),1))
	return frame

static func confirmation(root: Control, flow: bool) -> void:
	var card: Panel = root.get_node("Card")
	var veil: ColorRect = root.get_node("Scrim")
	var question: Label = card.get_node("Question")
	var yes: Button = card.get_node("Accept")
	var cancel: Button = card.get_node("Cancel")
	var frame: Control = card.get_node_or_null("Manuscript")
	if not flow:
		if not frame: return
		frame.hide()
		veil.material = null
		question.position = Vector2(22,19)
		question.remove_theme_font_override("font")
		question.add_theme_font_size_override("font_size",22)
		for b in [yes,cancel]:
			b.icon = null
			b.alignment = HORIZONTAL_ALIGNMENT_CENTER
			b.size = Vector2(150,43)
			b.remove_theme_font_override("font")
			b.add_theme_font_size_override("font_size",17)
			b.remove_theme_stylebox_override("hover_pressed")
			b.remove_theme_color_override("font_hover_pressed_color")
		return
	veil.color = Color("#0e243d80")
	veil.material = veil_material()
	card.size = Vector2(720,345)
	card.add_theme_stylebox_override("panel",H.box(H.PAPER,H.RULE,1,0,26))
	if frame == null:
		frame = sheet_header(card,"跳转章节","Flowchart")
		rule(frame,Vector2(40,237),Vector2(680,237),false)
	frame.show()
	H.font(question,25,H.INK)
	H.rect(question,44,103,632,126)
	for b in [yes,cancel]:
		H.button(b,"red" if b==yes else "normal",22)
		b.icon = H.icon("check" if b==yes else "back",21)
		b.icon_alignment = HORIZONTAL_ALIGNMENT_LEFT
		H.rect(b,526 if b==yes else 355,257,154,51)
		center_label(b)
	cancel.set_meta("ui_tone","back")

static func preview_position(anchor: Rect2, extent: Vector2, title_height: float) -> Vector2:
	var x := anchor.end.x+31. if anchor.end.x+extent.x+36.<1250. else anchor.position.x-extent.x-22.
	var y := clampf(anchor.position.y-65.,132.,minf(605.,939.-extent.y-title_height))
	return Vector2(clampf(x,22.,1252.-extent.x),y)

# Center the inline pair as one unit, keeping icon and caption distinct.
static func center_label(b: Button) -> void:
	if b.icon == null or b.text.is_empty(): return
	var font := b.get_theme_font("font")
	var px := b.get_theme_font_size("font_size")
	var width := font.get_string_size(b.text,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x
	var gap := b.get_theme_constant("h_separation")
	var pad := maxf(1.,floorf((b.size.x-width-b.icon.get_width()-gap)*.5)-1.)
	b.icon_alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	for style in ["normal","hover","pressed","hover_pressed","disabled"]:
		b.get_theme_stylebox(style).content_margin_left = pad
		b.get_theme_stylebox(style).content_margin_right = 1.
