extends RefCounted
const H := preload("res://formal/ui/h12.gd")
const Pages := preload("res://dialogue/h12_pages.gd")
const SHADER := preload("res://r40/reading/choice.gdshader")
const FEATHER := '<path fill="white" d="M3 45c7-11 18-20 29-27C21 23 14 27 10 32c5-12 12-18 19-22l-2 6 6-8c7-3 13-3 22-6-2 9-5 15-12 22l-12 2 9 1c-6 5-13 7-23 8l6-4c-6 2-10 4-13 9l-4 6Z"/>'
static var _plume:Texture2D

static func configure(b:Button,_width:float,recommended:bool) -> void:
	b.alignment=HORIZONTAL_ALIGNMENT_CENTER
	b.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	b.text_overrun_behavior=TextServer.OVERRUN_NO_TRIMMING
	b.clip_text=true
	b.focus_mode=Control.FOCUS_NONE if b.disabled else Control.FOCUS_ALL
	b.accessibility_name=b.text
	b.mouse_default_cursor_shape=Control.CURSOR_ARROW if b.disabled else Control.CURSOR_POINTING_HAND
	for k in ["normal","hover","focus","disabled","pressed","hover_pressed"]:
		b.add_theme_stylebox_override(k,StyleBoxEmpty.new())
		b.add_theme_color_override("font_color" if k=="normal" else "font_"+k+"_color",Color.TRANSPARENT)
	var shade:=Panel.new()
	shade.name="Shade"
	shade.mouse_filter=Control.MOUSE_FILTER_IGNORE
	b.add_child(shade)
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var cast:=H.box(Color.TRANSPARENT,Color.TRANSPARENT,0,48,10)
	cast.shadow_color=Color("#10253b4d")
	cast.shadow_offset=Vector2(0,5)
	shade.add_theme_stylebox_override("panel",cast)
	var surface:=ColorRect.new()
	surface.name="Snow"
	surface.mouse_filter=Control.MOUSE_FILTER_IGNORE
	b.add_child(surface)
	surface.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var mat:=ShaderMaterial.new()
	mat.shader=SHADER
	mat.set_shader_parameter("twin",H.twin())
	mat.set_shader_parameter("paper",H.paper_texture())
	surface.material=mat
	if not _plume:_plume=H.svg(FEATHER,72,64,"0 0 58 47")
	H.pic(b,_plume,Rect2(0,0,32,28)).name="Feather"
	H.pic(b,H.icon("right",40),Rect2(0,0,19,19)).name="Arrow"



	var word:=H.label(b,b.text,Rect2(),22,H.INK,"sans",HORIZONTAL_ALIGNMENT_CENTER)
	word.name="Words"
	word.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	word.add_theme_constant_override("line_spacing",2)
	b.resized.connect(_decorate.bind(b))
	b.gui_input.connect(_badge_input.bind(b))
	b.mouse_entered.connect(_show_row.bind(b))
	b.mouse_exited.connect(_hide_hint.bind(b))
	b.visibility_changed.connect(_hide_hint.bind(b))
	b.button_down.connect(_hide_hint.bind(b))
	for sig:Signal in [b.focus_entered,b.focus_exited,b.mouse_entered,b.mouse_exited,b.button_down,b.button_up]:
		sig.connect(_decorate.bind(b))
	update_guide(b,recommended)

# A soft wrap in the presentation label must not modify the button's text,
# which is also used to submit the selected option and announce it to a reader.
static func _balance(caption:String,face:Font,px:int,area:float) -> String:
	if "\n" in caption:return caption
	var best:=-1
	var score:=INF
	for at in range(1,caption.length()):
		if caption[at] in Pages.NO_LINE_START or caption[at-1] in Pages.NO_LINE_END:continue
		if caption.unicode_at(at)<128 and caption.unicode_at(at-1)<128 and caption[at]!=" ":continue
		var a:=face.get_string_size(caption.left(at),HORIZONTAL_ALIGNMENT_LEFT,-1,px).x
		if a>area:break
		var b:=face.get_string_size(caption.substr(at),HORIZONTAL_ALIGNMENT_LEFT,-1,px).x
		if b<=area and absf(a-b)<score:
			score=absf(a-b)
			best=at
	return caption if best<1 else caption.insert(best,"\n")

static func measure(b:Button,width:float,split:bool) -> float:
	var px:=20 if b.text.length()>16 else (22 if split else 25)
	var edge:float=(78. if split else 104.)*8./9.
	if split and b.get_meta("h12_recommended",false) and b.get_meta("r40_new_cg",false):
		edge=90.
	var area:=width-2.*edge
	var word:=b.get_node("Words") as Label
	var face:=H.sans() if px==20 else H.tracked(H.sans(),1)
	if b.get_meta("story_selected",false):
		var bold:=FontVariation.new()
		bold.base_font=face
		bold.variation_embolden=.57
		face=bold
	word.add_theme_font_override("font",face)
	word.add_theme_font_size_override("font_size",px)
	word.text=b.text
	word.size=Vector2(area,0)
	var flags:=TextServer.BREAK_MANDATORY | TextServer.BREAK_WORD_BOUND | TextServer.BREAK_ADAPTIVE
	var total:=face.get_string_size(b.text,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x
	if total>area and total<=area*2.:
		word.text=_balance(b.text,face,px,area)
	elif total>area:
		# Re-evaluate a multi-row choice at the narrowest balanced span.
		var lines:=word.get_line_count()
		var span:=clampf(ceilf(total/lines)+px*.5,px,area)
		while span<area and face.get_multiline_string_size(b.text,HORIZONTAL_ALIGNMENT_CENTER,span,px,-1,flags).y>face.get_multiline_string_size(b.text,HORIZONTAL_ALIGNMENT_CENTER,area,px,-1,flags).y:
			span+=px*.5
		word.size.x=minf(area,span)
	var h:=maxf((76. if split else 74.)*8./9.,ceilf(maxf(word.get_minimum_size().y,word.get_line_count()*px*1.4)+14.22))
	b.custom_minimum_size=Vector2(0,h)
	word.position=Vector2((width-word.size.x)*.5,0)
	word.size.y=h
	return h

# Two stickers on the original story buttons. No coloured panel, no
# input surface and no continuous shader for disabled or reduced effects.
const FACETS:="""<g stroke-linejoin="round" stroke-linecap="round">
<path d="M6 27 17 13H47L58 27 32 57Z" fill="#082852" stroke="#082852" stroke-opacity=".29" opacity=".36" stroke-width="7"/>
<path d="M6 24 17 10H47L58 24 32 54Z" fill="white" stroke="white" stroke-width="7"/>
<path d="M6 24 17 10H47L58 24 32 54Z" fill="#048fea" stroke="#004eaa" stroke-width="3"/>
<path d="M6 24 17 10 22 24Z" fill="#70e6ff"/>
<path d="M17 10H47L42 24H22Z" fill="#2ebcff"/>
<path d="M22 24 32 10 42 24Z" fill="#cdffff"/>
<path d="M42 24 47 10 58 24Z" fill="#1291dc"/>
<path d="M6 24H22L32 54Z" fill="#0069e0"/>
<path d="M22 24H42L32 54Z" fill="#13aaff"/>
<path d="M42 24H58L32 54Z" fill="#024bc0"/>
<path d="M6 24H58M17 10 22 24 32 10 42 24 47 10M22 24 32 54 42 24" fill="none" stroke="#c5faff" stroke-opacity=".91" stroke-width="1.8"/>
<path d="M18 6Q19 16 28 17 19 18 18 28 17 18 8 17 17 16 18 6Z" fill="white"/>
</g>"""
const PICTURE:="""<g stroke-linejoin="round" stroke-linecap="round">
<rect x="6" y="17" width="48" height="39" rx="6" fill="#56320f" stroke="#56320f" stroke-width="7" opacity=".28"/>
<rect x="6" y="14" width="48" height="39" rx="6" fill="white" stroke="white" stroke-width="7"/>
<rect x="6" y="14" width="48" height="39" rx="6" fill="#ffbf2a" stroke="#bf6407" stroke-width="2.8"/>
<rect x="10" y="18" width="40" height="31" rx="3" fill="#fff6cf"/>
<circle cx="20" cy="26" r="4.5" fill="#ffa621"/>
<path d="M10 42 21 33Q23 31 25 33L40 49H13Q10 49 10 46Z" fill="#e88906"/>
<path d="M22 49 35 31Q37 28 39 31L50 43V46Q50 49 47 49Z" fill="#fbb51e"/>
<path d="M48 3Q50 16 61 18 50 20 48 33 46 20 35 18 46 16 48 3Z" fill="white" stroke="white" stroke-width="5"/>
<path d="M48 3Q50 16 61 18 50 20 48 33 46 20 35 18 46 16 48 3Z" fill="#ffc21c" stroke="#d98000" stroke-width="2"/>
<path d="M48 11 50 17 55 18 50 19 48 25 46 19 41 18 46 17Z" fill="#fffde3"/>
</g>"""
static var _gem:Texture2D
static var _picture:Texture2D
static var _shine:ShaderMaterial

static func _sticker(shape:String)->Texture2D:
	# Rasterize once at high resolution. Mipmaps keep white contours
	# continuous at non-integer Windows scales and on the narrow columns.
	var bitmap:=Image.new()
	if bitmap.load_svg_from_string('<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160" viewBox="0 0 64 64">'+shape+'</svg>')!=OK:
		return H.icon("diamond" if shape==FACETS else "star",36)
	bitmap.fix_alpha_edges()
	bitmap.generate_mipmaps()
	return ImageTexture.create_from_image(bitmap)

static func _badge(b:Button,name:String,shown:bool,quiet:bool)->void:
	var icon:=b.get_node_or_null(name) as TextureRect
	if not shown:
		if icon!=null:
			icon.visible=false
			icon.material=null
		return
	if icon==null:
		if name=="Diamond" and _gem==null:_gem=_sticker(FACETS)
		if name=="CG" and _picture==null:_picture=_sticker(PICTURE)
		icon=H.pic(b,_gem if name=="Diamond" else _picture,Rect2(0,0,36,36))
		icon.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		icon.name=name
	if not quiet and _shine==null:
		var sh:=Shader.new()
		sh.code="""shader_type canvas_item;
render_mode unshaded;
void fragment(){
	float a=fract(TIME/4.7);
	float d=UV.x*.76+UV.y*.24-(a*1.58-.29);
	float l=exp(-d*d/.0084);
	float t=.5+.5*cos(TIME*2.45+UV.y*2.8);
	COLOR.rgb=mix(COLOR.rgb,vec3(1.),.46*l+.06*t);
}"""
		_shine=ShaderMaterial.new()
		_shine.shader=sh
	icon.visible=true
	icon.material=null if quiet else _shine

static func _hide_hint(b:Button)->void:
	var stack:=b.get_node_or_null("ChoiceHints") as Control
	if stack!=null:stack.hide()

static func _badge_input(event:InputEvent,b:Button)->void:
	if event is InputEventMouseButton or event is InputEventScreenTouch:
		_hide_hint(b)
	elif event is InputEventMouseMotion:
		if event.button_mask==0 and Rect2(Vector2.ZERO,b.size).has_point(event.position):_show_row(b)
		else:_hide_hint(b)

static func _show_row(b:Button)->void:
	if b.disabled or not b.is_visible_in_tree():return
	var notes:Dictionary=b.get_meta("badge_hints",{})
	if notes.is_empty():return
	var stack:=b.get_node_or_null("ChoiceHints") as Control
	if stack!=null and stack.visible:return
	if stack==null:
		stack=Control.new()
		stack.name="ChoiceHints"
		stack.mouse_filter=Control.MOUSE_FILTER_IGNORE
		b.add_child(stack)
		# One card always goes to the right. When both apply, flank
		# the button with the route on the left and the picture on the right.
		for part:String in ["Diamond","CG"]:
			if not notes.has(part):continue
			var left:=notes.size()==2 and part=="Diamond"
			var icon:=b.get_node(part) as TextureRect
			_card(stack,icon,notes[part],left,272.,76.)
	_place_hints(b,stack)
	stack.show()

static func _place_hints(b:Button,stack:Control)->void:
	var top:=b.get_global_rect().position.y
	for card:Panel in stack.get_children():
		var left:=stack.get_child_count()==2 and card.name=="DiamondInfo"
		var y:=clampf(roundf((b.size.y-card.size.y)*.5),8.-top,952.-top-card.size.y)
		card.position=Vector2(-card.size.x-14. if left else b.size.x+14.,y)
		var center:=clampf(b.size.y*.5-y,15.,card.size.y-15.)
		card.get_node("Pointer").position=Vector2(card.size.x if left else 0.,center)

static func _card(stack:Control,icon:TextureRect,note:Array,left:bool,w:float,h:float)->Panel:
	var card:=Panel.new()
	card.name=str(icon.name)+"Info"
	card.mouse_filter=Control.MOUSE_FILTER_IGNORE
	stack.add_child(card)
	card.size=Vector2(w,h)
	var arrow:=Polygon2D.new()
	arrow.name="Pointer"
	card.add_child(arrow)
	H.pic(card,icon.texture,Rect2(13,10,25,25)).name="Glyph"
	H.label(card,"",Rect2(44,6,107,31),19,H.INK,"sans").name="Title"
	H.label(card,"",Rect2(146,7,111,30),15,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_RIGHT).name="Context"
	H.label(card,"",Rect2(16,37,244,29),16,H.INK,"sans").name="Detail"
	var gold:=icon.name=="CG"
	var edge:=Color("#e4a336") if gold else Color("#4496d2")
	var ink:=Color("#884008") if gold else Color("#065995")
	var panel:=H.box(Color("#fffaf0fc") if gold else Color("#f1fafffc"),edge,1,9,5)
	panel.shadow_color=Color("#0b233d50")
	card.add_theme_stylebox_override("panel",panel)
	var pointer:Polygon2D=card.get_node("Pointer")
	pointer.color=edge
	pointer.polygon=PackedVector2Array([Vector2(0,-7),Vector2(8 if left else -8,0),Vector2(0,7)])
	var glyph:TextureRect=card.get_node("Glyph")
	glyph.texture=icon.texture
	glyph.texture_filter=icon.texture_filter
	card.get_node("Title").text=note[0]
	card.get_node("Title").add_theme_color_override("font_color",ink)
	card.get_node("Context").text=note[1]
	card.get_node("Context").add_theme_color_override("font_color",ink)
	card.get_node("Detail").text=note[2]
	card.set_meta("which",icon.name)
	return card

static func update_guide(b:Button,recommended:bool,visited:bool=false,kind:String="",reduce_flash:bool=false,current:bool=false,details:Dictionary={})->void:
	var guide:=recommended and not b.disabled
	var gold:=kind in ["cg","branch_cg"] and not b.disabled
	var cg_text:="分支 CG" if kind=="branch_cg" else "新 CG"
	b.set_meta("h12_recommended",guide)
	b.set_meta("h12_visited",visited)
	b.set_meta("r40_new_cg",gold)
	b.set_meta("story_selected",current and not b.disabled)
	var previous:=b.get_node_or_null("ChoiceHints")
	if previous!=null:
		b.remove_child(previous)
		previous.queue_free()
	var notes:={}
	if guide:
		var score:bool=details.get("route_hint",kind)=="story_score"
		var target:String=details.get("target","")
		notes["Diamond"]=["得分建议" if score else "流程必选","攻略推荐" if target.is_empty() else target,
			"选择此项有助于达成目标结局。" if score else "达成目标结局需要选择此项。"]
	if gold:
		var count:int=details.get("cg_count",0)
		var amount:=" %d 张"%count if count>0 else ""
		notes["CG"]=["回收CG",cg_text,("此分支有"+amount+"独有 CG。") if kind=="branch_cg" else ("此分支还有"+amount+"未收集的 CG。")]
	b.set_meta("badge_hints",notes)
	var prompts:=PackedStringArray()
	if guide and not str(details.get("target","")).is_empty():prompts.append("攻略推荐")
	for note:Array in notes.values():prompts.append("，".join(note))
	b.accessibility_description=("不可选" if b.disabled else " ".join(prompts))+(" 已选择过" if visited else "")
	# Button.text and accessibility_name already contain the whole option.
	# Avoid the engine's duplicate tooltip even when guidance is disabled.
	b.tooltip_text=""
	var quiet:=H.reduced or reduce_flash
	_badge(b,"Diamond",guide,quiet)
	_badge(b,"CG",gold,quiet)
	b.get_node("Arrow").visible=not (guide or gold)
	_decorate(b)
	if b.is_inside_tree() and b.is_hovered() and not notes.is_empty():_show_row(b)

static func _decorate(b:Button)->void:
	if not b.has_node("Words"):return
	var hot:=not b.disabled and (b.is_hovered() or b.has_focus() or b.button_pressed)
	var selected:bool=b.get_meta("story_selected",false)
	var snow:ColorRect=b.get_node("Snow")
	var wash:ShaderMaterial=snow.material
	wash.set_shader_parameter("extent",b.size.max(Vector2.ONE))
	wash.set_shader_parameter("hot",hot)
	wash.set_shader_parameter("blocked",b.disabled)
	snow.self_modulate=Color("#bad7ed") if selected else Color.WHITE
	var half:=b.size.y*.5
	var edge:float=(78. if b.size.x<500. else 104.)*4./9.+4.
	var right:=b.size.x-edge
	var ix:=Color.WHITE if hot else Color("#387da9")
	b.get_node("Feather").position=Vector2(edge-16,half-14)
	b.get_node("Arrow").position=Vector2(right-9,half-9)
	for key in ["Arrow","Feather"]:b.get_node(key).self_modulate=ix
	var word:Label=b.get_node("Words")
	var ink:=Color("#74869a") if b.disabled else Color("#10365e") if selected else Color.WHITE if hot else H.INK
	word.add_theme_color_override("font_color",ink)
	word.add_theme_constant_override("outline_size",3 if selected else 0)
	word.add_theme_color_override("font_outline_color",Color.WHITE)
	word.size.y=b.size.y
	var guide:bool=b.get_meta("h12_recommended",false)
	var gold:bool=b.get_meta("r40_new_cg",false)
	var pair:=guide and gold
	var span:=34. if b.size.x<500. else 36. if pair else 37.
	var mid:=b.size.x-14.-span*.5 if pair else right
	if guide:H.rect(b.get_node("Diamond"),roundf(mid-span*.5-(span+2. if pair else 0.)),roundf(half-span*.5),span,span)
	if gold:H.rect(b.get_node("CG"),roundf(mid-span*.5),roundf(half-span*.5),span,span)
	var stack:=b.get_node_or_null("ChoiceHints") as Control
	if stack!=null and stack.visible:_place_hints(b,stack)
