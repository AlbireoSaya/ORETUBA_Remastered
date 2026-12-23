extends RefCounted
## Common native H r12 drawing helpers. No dependency on a particular player or progress domain.
const V := preload("res://formal/ui/h12_vectors.gd")
const InkPaper := preload("res://formal/ui/h12_paper.gdshader")
const INK := Color("#213f60")
const RED := Color("#ad3746")
const PAPER := Color("#fffbf2")
const DEEP := Color("#193857")
const MUTED := Color("#577085")
const RULE := Color("#7a97aa66")
static var _faces := {}
static var _icons := {}
static var reduced := false
static var contrast := false

# The title and the player load the same resource. Install once, before either
# scene is ready, so engine-created tooltip windows and nested menus inherit it.
const GAME_THEME := preload("res://formal/ui/game_theme.tres")

static func _static_init() -> void:
	var tip := box(PAPER,Color("#be6970"),1,4,5)
	tip.border_width_left = 4
	tip.content_margin_left = 15
	tip.content_margin_right = 13
	tip.content_margin_top = 7
	tip.content_margin_bottom = 7
	GAME_THEME.set_stylebox("panel","TooltipPanel",tip)
	GAME_THEME.set_font("font","TooltipLabel",sans())
	GAME_THEME.set_font_size("font_size","TooltipLabel",18)
	GAME_THEME.set_color("font_color","TooltipLabel",INK)
	GAME_THEME.set_color("font_shadow_color","TooltipLabel",Color.TRANSPARENT)
	GAME_THEME.set_color("font_outline_color","TooltipLabel",Color.TRANSPARENT)

	var panel := box(PAPER,Color("#91a9b9"),1,4,6)
	panel.set_content_margin_all(9)
	var over := box(Color("#f8e7d9"),RED,0,2)
	over.border_width_left = 3
	var rule := StyleBoxLine.new()
	rule.color = RULE
	rule.thickness = 1
	GAME_THEME.set_stylebox("panel","PopupMenu",panel)
	GAME_THEME.set_stylebox("hover","PopupMenu",over)
	for style in ["separator","labeled_separator_left","labeled_separator_right"]:
		GAME_THEME.set_stylebox(style,"PopupMenu",rule)
	GAME_THEME.set_color("font_color","PopupMenu",INK)
	GAME_THEME.set_color("font_hover_color","PopupMenu",DEEP)
	GAME_THEME.set_color("font_accelerator_color","PopupMenu",MUTED)
	GAME_THEME.set_color("font_disabled_color","PopupMenu",Color(MUTED,.66))
	GAME_THEME.set_color("font_separator_color","PopupMenu",RED)
	GAME_THEME.set_font("font","PopupMenu",sans())
	GAME_THEME.set_font_size("font_size","PopupMenu",18)
	GAME_THEME.set_constant("v_separation","PopupMenu",12)
	GAME_THEME.set_constant("item_start_padding","PopupMenu",8)
	GAME_THEME.set_constant("item_end_padding","PopupMenu",8)
	# The engine's light ticks, radio marks and arrows disappear on cream paper.
	for name: String in ["submenu","submenu_mirrored","search"]:
		var key: String = {"submenu":"right","submenu_mirrored":"left","search":"find"}[name]
		GAME_THEME.set_icon(name,"PopupMenu",svg('<path d="%s" fill="none" stroke="#213f60" stroke-width="2" stroke-linecap="round"/>' % V.PATHS[key],18,18,"0 0 24 24"))
	for radio in [false,true]:
		var base := '<circle cx="12" cy="12" r="9"/>' if radio else '<rect x="3" y="3" width="18" height="18" rx="3"/>'
		var mark := '<circle cx="12" cy="12" r="5" fill="#ad3746"/>' if radio else '<path d="M6 12l4 4 8-9" fill="none" stroke="#ad3746" stroke-width="2.5"/>'
		for on in [false,true]:
			var name := ("radio_" if radio else "") + ("checked" if on else "unchecked")
			var art := '<g fill="none" stroke="#577085" stroke-width="1.6">%s</g>' % base + (mark if on else "")
			GAME_THEME.set_icon(name,"PopupMenu",svg(art,18,18,"0 0 24 24"))
			GAME_THEME.set_icon(name+"_disabled","PopupMenu",svg('<g opacity=".45">%s</g>' % art,18,18,"0 0 24 24"))
	_default_controls()

static func _default_controls() -> void:
	var idle := box(PAPER,Color("#91a9b9"),1,3,2)
	var over := box(Color("#fff0de"),RED,1,3,2)
	var down := box(DEEP,DEEP,1,3)
	var disabled := box(Color("#f5f1e9"),RULE,1,3)
	var focus := box(Color.TRANSPARENT,Color("#36729c"),2,3)
	focus.draw_center = false
	focus.set_expand_margin_all(2)
	for style in [idle,over,down,disabled]:
		style.content_margin_left = 16
		style.content_margin_right = 16
		style.content_margin_top = 1
		style.content_margin_bottom = 1
	for type in ["Button","OptionButton","MenuButton"]:
		GAME_THEME.set_stylebox("normal",type,idle)
		GAME_THEME.set_stylebox("hover",type,over)
		GAME_THEME.set_stylebox("pressed",type,down)
		GAME_THEME.set_stylebox("hover_pressed",type,down)
		GAME_THEME.set_stylebox("focus",type,focus)
		GAME_THEME.set_stylebox("disabled",type,disabled)
		GAME_THEME.set_color("font_color",type,INK)
		GAME_THEME.set_color("font_hover_color",type,RED)
		GAME_THEME.set_color("font_pressed_color",type,PAPER)
		GAME_THEME.set_color("font_hover_pressed_color",type,PAPER)
		GAME_THEME.set_color("font_focus_color",type,INK)
		GAME_THEME.set_color("font_disabled_color",type,MUTED)
	GAME_THEME.set_icon("arrow","OptionButton",icon("down",18))
	GAME_THEME.set_constant("modulate_arrow","OptionButton",1)
	GAME_THEME.set_constant("arrow_margin","OptionButton",8)
	GAME_THEME.set_color("font_color","Label",INK)
	GAME_THEME.set_stylebox("normal","LineEdit",idle)
	GAME_THEME.set_stylebox("read_only","LineEdit",disabled)
	GAME_THEME.set_stylebox("focus","LineEdit",focus)
	GAME_THEME.set_icon("clear","LineEdit",icon("close",20))
	GAME_THEME.set_color("font_color","LineEdit",INK)
	GAME_THEME.set_color("font_selected_color","LineEdit",PAPER)
	GAME_THEME.set_color("selection_color","LineEdit",INK)
	GAME_THEME.set_color("caret_color","LineEdit",RED)
	GAME_THEME.set_color("font_placeholder_color","LineEdit",MUTED)
	GAME_THEME.set_color("clear_button_color","LineEdit",MUTED)
	GAME_THEME.set_color("clear_button_color_pressed","LineEdit",RED)

static func hui() -> Font:
	if not _faces.has("hui"):
		var face := load("res://assets/huiwen.ttf") as Font
		var fallback := FontVariation.new()
		fallback.base_font = face
		fallback.fallbacks = [sans()]
		_faces.hui = fallback
	return _faces.hui

static func roman(italic:bool = true) -> Font:
	var key := "roman" if italic else "georgia"
	if not _faces.has(key):
		var face := SystemFont.new()
		face.font_names = PackedStringArray(["Georgia","Times New Roman","Liberation Serif"])
		face.font_italic = italic
		_faces[key] = face
	return _faces[key]

static func sans() -> Font:
	if not _faces.has("sans"):
		var face := SystemFont.new()
		face.font_names = PackedStringArray(["Microsoft YaHei","Microsoft YaHei UI","Noto Sans SC","Noto Sans CJK SC","DengXian","SimHei"])
		_faces.sans = face
	return _faces.sans

static func face_for(family: String) -> Font:
	match family:
		"sans","黑体": return sans()
		"roman","georgia": return roman(family == "roman")
		"宋体":
			if not _faces.has("song"):
				var face := SystemFont.new()
				face.font_names = PackedStringArray(["SimSun","NSimSun","Noto Serif CJK SC","Microsoft YaHei"])
				_faces.song = face
			return _faces.song
	return hui()

static func tracked(face:Font, amount:int) -> Font:
	var key := "%s/%d" % [face.get_instance_id(), amount]
	if not _faces.has(key):
		var spaced := FontVariation.new()
		spaced.base_font = face
		spaced.spacing_glyph = amount
		_faces[key] = spaced
	return _faces[key]

static func font(node:Control, px:int = 23, color:Color = INK, family:String = "hui") -> void:
	var rich := node is RichTextLabel
	node.add_theme_font_override("normal_font" if rich else "font", face_for(family))
	node.add_theme_font_size_override("normal_font_size" if rich else "font_size", px)
	node.add_theme_color_override("default_color" if rich else "font_color", color)

static func rect(node:Control,x:float,y:float,w:float,h:float) -> void:
	node.set_anchors_preset(Control.PRESET_TOP_LEFT)
	node.position = Vector2(x,y)
	node.size = Vector2(w,h)

static func box(bg:Color = PAPER, edge:Color = RULE, width:int = 1, radius:int = 3, shadow:int = 0) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.border_color = edge
	s.set_border_width_all(width)
	s.set_corner_radius_all(radius)
	s.set_content_margin_all(0)
	if shadow > 0:
		s.shadow_color = Color("#14243638")
		s.shadow_size = shadow
		s.shadow_offset = Vector2(0,shadow*.45)
	return s

static func button(b:Button, kind:String = "normal", px:int = 23) -> void:
	var flat := kind == "flat" or kind == "tab"
	var bg := Color.TRANSPARENT if flat else Color("#fffdf4d9")
	var fg := INK
	var edge := Color("#7290a5")
	if kind == "red":
		bg = Color("#b73f4a")
		edge = RED
		fg = Color.WHITE
	elif kind == "dark":
		bg = DEEP
		edge = DEEP
		fg = PAPER
	elif kind == "soft":
		bg = Color("#fff4e8")
		fg = RED
		edge = Color("#a5555790")
	font(b,px,fg)
	b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	for state:String in ["normal","hover","pressed","hover_pressed","disabled","focus"]:
		var surface := bg
		var ink := fg
		var line := edge
		match state:
			"disabled":
				ink.a = .43
				surface.a *= .58
			"hover","focus":
				surface = Color.TRANSPARENT if flat else Color("#cb525d" if kind == "red" else "#b73f4a")
				ink = RED if flat else Color.WHITE
				line = RED
			"pressed","hover_pressed":
				surface = DEEP if kind == "tab" else Color("#8d2a3a")
				ink = Color.WHITE
				line = DEEP if kind == "tab" else Color("#842936")
		var style := box(surface,line,0 if flat else 1,3)
		if not flat and kind!="soft" and state not in ["disabled","pressed","hover_pressed"]:
			style.shadow_size = 2
			style.shadow_offset = Vector2(0,2)
			style.shadow_color = Color("#7f2732") if state=="hover" or kind=="red" else Color("#728da54d")
		style.content_margin_left = 8
		style.content_margin_right = 8
		style.content_margin_top = 2
		style.content_margin_bottom = 2
		if state == "focus":
			style = box(Color.TRANSPARENT,Color("#36729c"),3,2)
			style.draw_center = false
			style.set_expand_margin_all(3)
			ink = RED if flat else fg
		b.add_theme_stylebox_override(state,style)
		var suffix := "" if state == "normal" else "_"+state
		b.add_theme_color_override("font"+suffix+"_color",ink)
		b.add_theme_color_override("icon_"+state+"_color",ink)
	b.add_theme_constant_override("h_separation",10)
	# The standard Button pins even a lone icon to the left. Recheck after
	# callers have assigned both icon and caption, including on recycled rows.
	if not b.minimum_size_changed.is_connected(_align_icon.bind(b)):
		b.minimum_size_changed.connect(_align_icon.bind(b))
	_align_icon(b)

static func _align_icon(b:Button) -> void:
	if b.icon_alignment==HORIZONTAL_ALIGNMENT_RIGHT or b.icon==null:
		return
	if b.text.is_empty() and b.alignment==HORIZONTAL_ALIGNMENT_CENTER:
		if b.icon_alignment!=HORIZONTAL_ALIGNMENT_CENTER:
			b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
			b.set_meta("h12_icon_centered",true)
	elif b.has_meta("h12_icon_centered"):
		b.remove_meta("h12_icon_centered")
		b.icon_alignment = HORIZONTAL_ALIGNMENT_LEFT

static func svg(data:String, w:int, h:int, view:String) -> Texture2D:
	var im := Image.new()
	var code := '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="%s" preserveAspectRatio="none">%s</svg>' % [w,h,view,data]
	if im.load_svg_from_string(code) != OK:
		push_error("无法解析界面矢量图形")
		return null
	return ImageTexture.create_from_image(im)

static func icon(key:String,px:int = 24) -> Texture2D:
	var id := "%s%d" % [key,px]
	if not _icons.has(id):
		var path: String = V.PATHS.get("heart" if key=="heart_filled" else key,V.PATHS.info)
		var data := '<path fill="none" stroke="#fff" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" d="%s"/>' % path
		if key == "heart_filled":
			data = data.replace('fill="none"','fill="white"')
		var view := "0 0 24 24"
		if key in ["quill","seal"]:
			data = '<path d="%s" fill="white"/>' % V.QUILL if key=="quill" else '<g fill="none" stroke="white">'+V.SEAL+'</g>'
			view = "0 0 100 100"
		_icons[id] = svg(data,px,px,view)
	return _icons[id]

static func art(file: String) -> Texture2D:
	var path := "res://formal/ui/h12_art/"+file
	if ResourceLoader.exists(path):
		return ResourceLoader.load(path,"Texture2D") as Texture2D
	# A source checkout may be exercised headlessly before the first editor import.
	if OS.has_feature("editor") and FileAccess.file_exists(path):
		var image := Image.load_from_file(path)
		if image != null and not image.is_empty():
			return ImageTexture.create_from_image(image)
	return null

static func sheet(node:ColorRect, variant:int, base:Color, border:float, band:float, ruled:float, rules:bool = false) -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.shader = InkPaper
	mat.set_shader_parameter("variant",variant)
	mat.set_shader_parameter("stock",base)
	mat.set_shader_parameter("border",border)
	mat.set_shader_parameter("band",band)
	mat.set_shader_parameter("ruled",ruled)
	mat.set_shader_parameter("rules",rules)
	if variant == 0:
		mat.set_shader_parameter("city",art("bg14.jpg"))
	if variant == 1:
		mat.set_shader_parameter("red", Color("#c35d60"))
		mat.set_shader_parameter("blue",Color("#537d98"))
	if variant == 2 and ruled == 49:
		mat.set_shader_parameter("red",Color("#d87878"))
		mat.set_shader_parameter("blue",Color("#6c92aa"))
		mat.set_shader_parameter("ivory",Color("#fff7e7"))
		mat.set_shader_parameter("ruling",Color("#adc7d670"))
	elif variant == 2 and ruled == 51:
		mat.set_shader_parameter("red",Color("#cb7375"))
		mat.set_shader_parameter("blue",Color("#62869a"))
		mat.set_shader_parameter("ivory",Color.WHITE)
		mat.set_shader_parameter("ruling",Color("#4882a912"))
	elif variant == 2 and ruled == 46:
		mat.set_shader_parameter("red",Color("#bc5a5d"))
		mat.set_shader_parameter("blue",Color("#537c96"))
		mat.set_shader_parameter("ivory",Color.WHITE)
		mat.set_shader_parameter("ruling",Color("#56839a20"))
	elif variant==2:
		mat.set_shader_parameter("ruling",Color("#a5bec226"))
	elif variant==1:
		mat.set_shader_parameter("ruling",Color("#6c94b51d"))
	node.material = mat
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	mat.set_shader_parameter("extent",node.size)
	node.resized.connect(func() -> void: mat.set_shader_parameter("extent",node.size))
	return mat

static func paper(parent:Control,rules:bool = true) -> Control:
	# Preferences and Storage keep a local default face/size, which Godot
	# resolves ahead of the ancestor's explicit TooltipLabel font settings.
	if parent.theme and parent.theme != GAME_THEME:
		parent.theme.set_font("font","TooltipLabel",GAME_THEME.get_font("font","TooltipLabel"))
		parent.theme.set_font_size("font_size","TooltipLabel",GAME_THEME.get_font_size("font_size","TooltipLabel"))
	var bg := ColorRect.new()
	bg.name = "H12Paper"
	parent.add_child(bg)
	parent.move_child(bg,0)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	sheet(bg,0,PAPER,13,19,44,rules)
	return bg

static func label(parent:Control,caption:String,bounds:Rect2,px:int,color:Color=INK,family:String="hui",align:int=HORIZONTAL_ALIGNMENT_LEFT,spacing:int=0) -> Label:
	var out := Label.new()
	parent.add_child(out)
	out.mouse_filter = Control.MOUSE_FILTER_IGNORE
	out.text = caption
	out.horizontal_alignment = align as HorizontalAlignment
	out.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	font(out,px,color,family)
	if spacing != 0:
		out.add_theme_font_override("font", tracked(face_for(family),spacing))
	out.position = bounds.position
	out.size = bounds.size
	return out

static func pic(parent:Control,tex:Texture2D,bounds:Rect2,color:Color=Color.WHITE) -> TextureRect:
	var out := TextureRect.new()
	parent.add_child(out)
	out.mouse_filter = Control.MOUSE_FILTER_IGNORE
	out.texture = tex
	out.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	out.position = bounds.position
	out.size = bounds.size
	out.self_modulate = color
	return out

static func heading(parent:Control, cn:String,en:String,on_help:Callable=Callable(),on_back:Callable=Callable()) -> Control:
	var row := Control.new()
	row.name = "H12Heading"
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(row)
	rect(row,49,14,1182,115)
	pic(row,icon("quill",86),Rect2(0,36,43,43),RED)
	var title := label(row,cn,Rect2(56,0,0,115),50,INK,"hui",HORIZONTAL_ALIGNMENT_LEFT,4)
	label(row,en,Rect2(71+title.get_combined_minimum_size().x,6,0,115),21,RED,"roman",HORIZONTAL_ALIGNMENT_LEFT,1)
	for callback:Callable in [on_help,on_back]:
		if not callback.is_valid():
			continue
		var back := callback == on_back
		var b := Button.new()
		row.add_child(b)
		b.name = "Back" if back else "Help"
		b.text = "返回" if back else ""
		b.tooltip_text = "返回" if back else "本页帮助"
		b.accessibility_name = b.tooltip_text
		button(b,"flat",26)
		b.icon = icon("back" if back else "help",26)
		rect(b,1073 if back else (998 if on_back.is_valid() else 1138),33,109 if back else 44,49)
		b.pressed.connect(callback)
	if on_back.is_valid():
		row.draw.connect(func() -> void: row.draw_line(Vector2(1060,39),Vector2(1060,76),RULE,1.0))
	return row

static func fade_in(node:Control,seconds:float = .22) -> void:
	if reduced or seconds <= 0 or not node.is_inside_tree():
		node.modulate.a = 1.0
		return
	node.modulate.a = 0.0
	node.create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT).tween_property(node,"modulate:a",1.,seconds)

# A card can appear on several pages. Use its own chapter page and only
# the real number published there, never the index in a filtered list.
static func chapter_number(nav,node:String) -> String:
	var directory = nav._history._chapter_directory
	var atlas = nav._route_atlas
	if directory==null or atlas==null:
		return ""
	var page:String = directory.chapters.get(node,{}).get("page","")
	for place:Dictionary in atlas._views.get(page,{}).get("placements",[]):
		if place.node_id==node and place.has("number") and int(place.number)>0:
			return "%02d"%int(place.number)
	return ""

static func veil(node:ColorRect,chapter:bool=false) -> void:
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://formal/ui/h12_veil.gdshader")
	mat.set_shader_parameter("chapter",chapter)
	node.material = mat
