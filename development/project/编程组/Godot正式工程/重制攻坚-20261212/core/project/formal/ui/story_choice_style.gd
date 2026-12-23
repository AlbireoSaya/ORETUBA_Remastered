extends RefCounted
const H := preload("res://formal/ui/h12.gd")

static func configure(b: Button, _width:float, recommended:bool) -> void:
	b.alignment = HORIZONTAL_ALIGNMENT_CENTER
	b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	b.text_overrun_behavior = TextServer.OVERRUN_NO_TRIMMING
	b.clip_text = true
	b.focus_mode = Control.FOCUS_NONE if b.disabled else Control.FOCUS_ALL
	b.accessibility_name = b.text
	b.mouse_default_cursor_shape = Control.CURSOR_ARROW if b.disabled else Control.CURSOR_POINTING_HAND
	var number := H.label(b,"%02d"%(b.get_index()+1),Rect2(5,0,48,70),18,H.RED,"roman",HORIZONTAL_ALIGNMENT_CENTER,1)
	number.name = "Number"
	var mark := H.pic(b,H.icon("right",40),Rect2(383,25,20,20),H.MUTED)
	mark.name = "Arrow"
	var tag := H.label(b,"◆ 推荐",Rect2(-2,-12,86,26),16,Color.WHITE,"hui",HORIZONTAL_ALIGNMENT_CENTER,1)
	tag.name = "Guide"
	tag.add_theme_stylebox_override("normal",H.box(Color("#275982"),Color.TRANSPARENT,0,0))
	tag.rotation_degrees = -5.0
	var read := H.pic(b,H.icon("check",28),Rect2(2,0,14,14),Color("#367a6c"))
	read.name = "Read"
	read.hide()
	b.draw.connect(_decorate.bind(b))
	for sig:Signal in [b.focus_entered,b.focus_exited,b.mouse_entered,b.mouse_exited,b.button_down,b.button_up]:
		sig.connect(b.queue_redraw)
	update_guide(b,recommended)

static func measure(b:Button,width:float,split:bool) -> float:
	var px := 27 if split else 32
	var area := width-(110 if split else 156)
	var f := H.hui() if split else H.tracked(H.hui(),1)
	if f.get_string_size(b.text,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x > area:
		px = 23 if split else 25
		f = H.hui()
	var flags := TextServer.BREAK_MANDATORY | TextServer.BREAK_WORD_BOUND | TextServer.BREAK_ADAPTIVE
	var h := f.get_multiline_string_size(b.text,HORIZONTAL_ALIGNMENT_CENTER,area,px,-1,flags).y
	while h > 99. and px>18:
		px -= 1
		h = f.get_multiline_string_size(b.text,HORIZONTAL_ALIGNMENT_CENTER,area,px,-1,flags).y
	b.add_theme_font_override("font",f)
	b.add_theme_font_size_override("font_size",px)
	b.custom_minimum_size.y = maxf(70. if split else (69. if b.get_parent().get_child_count()==3 else 72.),ceilf(h)+10.)
	return maxf(b.custom_minimum_size.y,b.get_combined_minimum_size().y)

static func update_guide(b:Button,recommended:bool,visited:bool=false,kind:String="") -> void:
	var guide := recommended and not b.disabled
	b.set_meta("h12_recommended",guide)
	b.set_meta("h12_visited",visited)
	b.accessibility_description = ("不可选" if b.disabled else ("攻略推荐" if guide else ""))+(" 已选择过" if visited else "")
	var split := b.get_parent().get_child_count() >= 4
	for k:String in ["normal","hover","pressed","hover_pressed","disabled","focus"]:
		var hot := k in ["hover","pressed","hover_pressed","focus"]
		var color := Color("#fff7de" if hot else "#fffaf0")
		if guide:
			color = Color("#e7f6ff" if hot else "#d6f0ff")
		if b.disabled:
			color = Color("#edeae3")
		var style := H.box(color,Color("#45739b" if guide else ("#b24449" if hot else "#aa5e59")),0,0,14)
		style.shadow_color = Color("#24111855" if hot else "#20133638")
		style.shadow_offset = Vector2(0,8)
		style.expand_margin_bottom = 4
		style.border_width_bottom = 4
		style.content_margin_left = 60 if split else 88
		style.content_margin_right = 50 if split else 68
		style.content_margin_bottom = 0
		if k == "focus":
			style = H.box(Color.TRANSPARENT,Color("#4684a8"),3,0)
			style.draw_center = false
			style.set_expand_margin_all(4)
		b.add_theme_stylebox_override(k,style)
		var ink := Color("#89949a") if b.disabled else (Color("#b1303e") if hot else Color("#153953"))
		b.add_theme_color_override("font_color" if k=="normal" else "font_"+k+"_color",ink)
	b.get_node("Guide").visible = guide
	b.get_node("Guide").text = "◆ 新 CG" if kind=="cg" else "◆ 推荐"
	b.get_node("Read").visible = visited
	b.queue_redraw()

static func _decorate(b:Button) -> void:
	var hot := not b.disabled and (b.is_hovered() or b.has_focus() or b.button_pressed)
	var thin := Color("#c4645a" if hot else "#7993a599")
	var right := b.size.x-6.
	var foot := b.size.y-5.
	var x := 53. if b.size.x<500. else 74.
	for y in [5.,foot]:
		b.draw_dashed_line(Vector2(6,y),Vector2(right,y),thin,1.,4.)
	for side in [6.,right]:
		b.draw_dashed_line(Vector2(side,5.),Vector2(side,foot),thin,1.,4.)
	b.draw_dashed_line(Vector2(x,foot*.22),Vector2(x,foot*.82),Color("#c3817f83"),1.,3.)
	var corner := b.size
	b.draw_colored_polygon(PackedVector2Array([corner,corner-Vector2(15,0),corner-Vector2(0,15)]),Color("#c47774"))
	var number := b.get_node("Number") as Label
	H.rect(number,4,0,x-4,b.size.y)
	H.font(number,18 if b.size.x<500 else 22,Color("#185886") if b.get_meta("h12_recommended") else Color("#a34346"),"roman")
	var arrow := b.get_node("Arrow") as TextureRect
	arrow.position = Vector2(b.size.x-(38 if b.size.x < 500 else 49),b.size.y*.5-12)
	arrow.texture = H.icon("mail" if hot else "right",40)
	arrow.self_modulate = H.RED if hot else H.MUTED
	b.get_node("Read").position = Vector2(10,b.size.y-27)
