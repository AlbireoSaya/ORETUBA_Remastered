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
	H.pic(b,H.icon("check",24),Rect2(0,0,12,12)).name="Read"
	H.label(b,"推荐",Rect2(),14,H.RED,"sans",HORIZONTAL_ALIGNMENT_CENTER).name="Guide"
	H.pic(b,H.icon("diamond",24),Rect2(0,0,12,12)).name="Diamond"
	H.label(b,"新 CG",Rect2(),14,H.RED,"sans",HORIZONTAL_ALIGNMENT_CENTER).name="CG"
	var word:=H.label(b,b.text,Rect2(),22,H.INK,"sans",HORIZONTAL_ALIGNMENT_CENTER)
	word.name="Words"
	word.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	word.add_theme_constant_override("line_spacing",2)
	b.resized.connect(_decorate.bind(b))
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
	var area:=width-2.*edge
	var word:=b.get_node("Words") as Label
	var face:=H.sans() if px==20 else H.tracked(H.sans(),1)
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

static func update_guide(b:Button,recommended:bool,visited:bool=false,kind:String="") -> void:
	var guide:=recommended and not b.disabled
	var gold:=kind=="cg" and not b.disabled
	b.set_meta("h12_recommended",guide)
	b.set_meta("h12_visited",visited)
	b.set_meta("r40_new_cg",gold)
	b.accessibility_description=("不可选" if b.disabled else ("攻略推荐" if guide else ""))+(" 新 CG" if gold else "")+(" 已选择过" if visited else "")
	b.get_node("Guide").visible=guide
	b.get_node("Diamond").visible=guide
	b.get_node("CG").visible=gold
	b.get_node("Arrow").visible=not (guide or gold)
	b.get_node("Read").visible=visited
	_decorate(b)

static func _decorate(b:Button) -> void:
	if not b.has_node("Words"):return
	var hot:=not b.disabled and (b.is_hovered() or b.has_focus() or b.button_pressed)
	var wash:ShaderMaterial=b.get_node("Snow").material
	wash.set_shader_parameter("extent",b.size.max(Vector2.ONE))
	wash.set_shader_parameter("recommended",b.get_meta("h12_recommended",false))
	wash.set_shader_parameter("hot",hot)
	wash.set_shader_parameter("blocked",b.disabled)
	var half:=b.size.y*.5
	var edge:float=(78. if b.size.x<500. else 104.)*4./9.+4.
	var right:=b.size.x-edge
	var ix:=Color.WHITE if hot else Color("#387da9")
	b.get_node("Feather").position=Vector2(edge-16,half-14)
	b.get_node("Arrow").position=Vector2(right-9,half-9)
	b.get_node("Read").position=Vector2(edge+12,half+6)
	for key in ["Read","Arrow","Feather"]:b.get_node(key).self_modulate=ix
	b.get_node("Words").add_theme_color_override("font_color",Color("#74869a") if b.disabled else (Color.WHITE if hot else H.INK))
	b.get_node("Words").size.y=b.size.y
	var blue:=Color.WHITE if hot else Color("#005e99")
	var offset:=11. if b.get_node("Guide").visible and b.get_node("CG").visible else 0.
	H.rect(b.get_node("Guide"),right-9,half-offset-11,32,22)
	H.rect(b.get_node("CG"),right-26,half+offset-11,52,22)
	b.get_node("Diamond").position=Vector2(right-23,half-offset-6)
	b.get_node("Diamond").self_modulate=blue
	b.get_node("Guide").add_theme_color_override("font_color",blue)
	b.get_node("CG").add_theme_color_override("font_color",Color.WHITE if hot else Color("#9d5707"))
