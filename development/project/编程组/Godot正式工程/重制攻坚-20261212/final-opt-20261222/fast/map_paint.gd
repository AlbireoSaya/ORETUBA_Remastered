extends RefCounted
## UI-only shaders, shared programs and a single cached variation of the dialogue font.
const H := preload("res://formal/ui/h12.gd")
const UI := preload("res://flowchart/flow_ui.gd")
static var _wash: Shader
static var _halo: Shader
static var _still_wash: Shader
static var _still_halo: Shader
static var _strong: FontVariation
static var _blue: Texture2D
static var _gold: Texture2D

static func steady(book) -> bool:
	return H.reduced or (book.player_available() and book.host._ui.values.get("reduce_flash",false))

static func typeface(selected: bool) -> Font:
	if not selected:return H.hui()
	if _strong==null:
		_strong=FontVariation.new()
		_strong.base_font=H.hui()
		_strong.variation_embolden=.67
		_strong.spacing_glyph=1
	return _strong

static func layer(parent: Control, key: String, sh: Shader) -> ColorRect:
	var node:=ColorRect.new()
	node.name=key
	node.mouse_filter=Control.MOUSE_FILTER_IGNORE
	var mat:=ShaderMaterial.new()
	mat.shader=sh
	node.material=mat
	parent.add_child(node)
	return node

static func beacon(parent: Control,quiet:bool) -> ColorRect:
	if _halo==null:
		_halo=Shader.new()
		_halo.code="""@BEACON@"""
	var node:=layer(parent,"GuideGlow",_halo)
	tune(node,quiet)
	return node

static func tune(node:ColorRect,quiet:bool)->void:
	if quiet and _still_halo==null:
		_still_halo=Shader.new()
		_still_halo.code=_halo.code.replace("TIME","0.0")
	var mat:ShaderMaterial=node.material
	var wanted:=_still_halo if quiet else _halo
	if mat.shader!=wanted:mat.shader=wanted
	mat.set_shader_parameter("still",quiet)

static func cg_width(caption:String)->float:
	return 112. if caption=="分支 CG" else 94.

static func tag(b: Control,text: String, right: float, height: float, gold: bool) -> float:
	var wide:=cg_width(text) if gold else 118.
	var box:=Panel.new()
	box.name="NewCG" if gold else "Recommended"
	b.add_child(box)
	box.mouse_filter=Control.MOUSE_FILTER_IGNORE
	box.position=Vector2(right-wide,roundf((height-32.)*.5))
	box.size=Vector2(wide,32)
	var ink:=Color("#854004") if gold else Color("#094d8f")
	var edge:=Color("#dc8a1a") if gold else Color("#3684c7")
	box.add_theme_stylebox_override("panel",H.box(Color("#fff9e9ef") if gold else Color("#f6fdffef"),edge,1,16,1))
	if _blue==null:
		_blue=H.svg('<path fill="#0c5ebc" d="M1 9 6 3H18L23 9 12 22Z"/><path fill="#52cfff" d="M1 9 6 3 9 9 12 22ZM15 9 18 3 23 9Z"/><path fill="#e0ffff" d="M6 3H18L15 9H9Z"/><path fill="#2392ef" d="M9 9H15L12 22Z"/><path stroke="white" stroke-opacity=".83" d="M1 9H23M9 9 12 3 15 9"/>',44,44,"0 0 24 24")
		_gold=H.svg('<path fill="#f6990c" stroke="#d77a07" stroke-width=".6" d="M10 1Q11 11 20 12 11 13 10 23 9 13 0 12 9 11 10 1Z"/><path fill="#ffbc21" d="M19 0 20.4 4 24 5 20.4 6 19 10 17.6 6 14 5 17.6 4Z"/><path fill="#fff5cf" d="M10 7 11 11 15 12 11 13 10 17 9 13 5 12 9 11Z"/>',44,44,"0 0 24 24")
	H.pic(box,_gold if gold else _blue,Rect2(10,6,20,20))
	UI.caption(box,text,Rect2(31,0,wide-38,32),16,ink,"sans",HORIZONTAL_ALIGNMENT_CENTER)
	return right-wide-9.

static func option(b:Button,index:int,info:Dictionary,height:float,width:float,book) -> void:
	var blue:bool=info.blue
	var gold:bool=info.gold
	var selected:bool=info.selected
	var color:=Color("#1f669b") if selected else Color("#83aed2") if blue else Color("#dc9629") if gold else Color("#b9d3e6")
	var deep:=Color("#80460e") if gold and not blue else Color("#10365e")
	if selected:color=deep
	for key:String in ["normal","hover","pressed","hover_pressed","disabled"]:
		var over:=key not in ["normal","disabled"]
		b.add_theme_stylebox_override(key,H.box(Color("#eff8ff"),Color("#1488ce") if over else color,2 if selected or over else 1,7,2 if over else 0))
	var focus:=H.box(Color.TRANSPARENT,Color("#0972af"),2,7)
	b.add_theme_stylebox_override("focus",focus)
	if _wash==null:
		_wash=Shader.new()
		_wash.code="""@LIGHT@"""
	# Plain rows and reduced-effects settings use a TIME-free program. They
	# cannot request continuous redraw on an otherwise idle chart.
	var quiet:=not (gold or blue) or steady(book)
	if quiet and _still_wash==null:
		_still_wash=Shader.new()
		_still_wash.code=_wash.code.replace("TIME","0.0")
	var wash:=layer(b,"Light",_still_wash if quiet else _wash)
	wash.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT,Control.PRESET_MODE_MINSIZE,2)
	var mat:ShaderMaterial=wash.material
	for key:String in ["blue","gold","selected"]:
		mat.set_shader_parameter("amber" if key=="gold" else key,info[key])
	mat.set_shader_parameter("strong",H.contrast)
	mat.set_shader_parameter("extent",Vector2(790.,height))
	mat.set_shader_parameter("still",quiet)
	var medallion:=Panel.new()
	b.add_child(medallion)
	medallion.mouse_filter=Control.MOUSE_FILTER_IGNORE
	medallion.position=Vector2(19,roundf((height-36.)*.5))
	medallion.size=Vector2(36,36)
	medallion.add_theme_stylebox_override("panel",H.box(deep if selected else Color("#ffffffad"),Color.WHITE if selected else color,1,18))
	UI.caption(medallion,"%02d"%index,Rect2(0,0,36,36),17,Color.WHITE if selected else deep,"roman",HORIZONTAL_ALIGNMENT_CENTER)
	var ink:=deep if selected or blue or gold else H.MUTED if b.disabled else H.INK
	var label:=UI.wrapped(b,info.text,Rect2(73,0,width,height),23,ink)
	label.name="OptionText"
	label.add_theme_font_override("font",typeface(selected))
	if selected or blue or gold:
		label.add_theme_constant_override("outline_size",4 if selected else 2)
		label.add_theme_color_override("font_outline_color",Color.WHITE if selected else Color("#ffffffc9"))
	var labels:=Control.new()
	b.add_child(labels)
	labels.mouse_filter=Control.MOUSE_FILTER_IGNORE
	labels.set_anchors_and_offsets_preset(Control.PRESET_RIGHT_WIDE)
	labels.offset_left=-300
	labels.offset_right=0
	var x:=281.
	if gold:x=tag(labels,info.cg_caption,x,height,true)
	if blue:x=tag(labels,info.caption,x,height,false)
	if not info.detail.is_empty():
		var note:=UI.caption(labels,info.detail,Rect2(x-66,0,66,height),15,deep,"sans",HORIZONTAL_ALIGNMENT_CENTER)
		note.add_theme_constant_override("outline_size",3)
		note.add_theme_color_override("font_outline_color",Color.WHITE)
