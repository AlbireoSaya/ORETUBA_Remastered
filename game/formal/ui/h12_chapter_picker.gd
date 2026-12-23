extends RefCounted
## Prelude's host-created chooser retains its 800x600 input coordinate
## space. No original source title graphics or buttons pass through here.
const H := preload("res://formal/ui/h12.gd")

static func mount(panel:Control) -> void:
	var layer := Control.new()
	panel.add_child(layer)
	layer.name = "PreludeChapterPaper"
	layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	H.rect(layer,0,0,1280,960)
	layer.scale = Vector2(.625,.625)
	H.paper(layer)
	H.heading(layer,"前奏诗","Prelude")
	H.label(layer,"章节选择",Rect2(890,21,335,102),26,H.RED,"hui",HORIZONTAL_ALIGNMENT_RIGHT,3)
	H.pic(layer,H.icon("book",50),Rect2(59,887,25,25),H.MUTED)
	H.label(layer,"六章均可独立阅读，点击章名从头开始。在本章存档后，可点右侧「继续」。",Rect2(99,869,1020,61),18,H.MUTED,"sans")
	H.fade_in(panel,.22)

static func row(b:Button,idx:int,resume:bool=false) -> void:
	var y := 99.+idx*63.
	# Counter the source-stage transform at the button so text is rasterized
	# at the 1280x960 UI scale instead of upsampling a 19px source glyph.
	b.scale = Vector2(.625,.625)
	H.button(b,"normal" if resume else "flat",25 if resume else 30)
	if resume:
		H.rect(b,642,y+7,166,62)
		b.icon = H.icon("start",24)
		b.accessibility_name = "继续阅读第%d章"%(idx+1)
	else:
		H.rect(b,51,y,899,82)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		for state in ["normal","hover","pressed","hover_pressed","disabled"]:
			var style := H.box(Color("#d7efff") if state!="normal" else Color("#ffffffa6"),H.RULE,0,0)
			style.content_margin_left = 114
			style.content_margin_right = 24
			b.add_theme_stylebox_override(state,style)
		var px := 30
		while px>21 and H.hui().get_string_size(b.text,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x>754:
			px -= 1
		b.add_theme_font_size_override("font_size",px)
		b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		if idx==6:
			H.pic(b,H.icon("quill",42),Rect2(27,24,34,34),H.RED)
		else:
			H.label(b,"%02d"%(idx+1),Rect2(8,0,74,82),25,H.RED,"roman",HORIZONTAL_ALIGNMENT_CENTER,1)
		b.draw.connect(func() -> void:
			b.draw_dashed_line(Vector2(0,81),Vector2(899,81),H.RULE,1.,4.)
			b.draw_line(Vector2(88,21),Vector2(88,61),H.RULE,1.))
