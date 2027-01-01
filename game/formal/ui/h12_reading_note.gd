extends Control
## A single clock owns every folio. Replacing the note invalidates any held press.
signal detail_requested(note:String)
const H:=preload("res://formal/ui/h12.gd")
const K:=8./9.
var shown_at:=-1
var _prefs:Dictionary={}
var _body:=""
var _question:=Button.new()
var _pages:Array[RichTextLabel]=[]
var _folio:Label
var _elapsed:=0.
var _step:=5.5
var _duration:=9.5
var _pressed_note:=""
var _exposed:=true
var _current:=-1
var _manual:=false
var _ticket:=0
var _held_ticket:=-1
var _measure:=RichTextLabel.new()
# Calibrated for ~25% more glyph coverage than note03 at default sizes (tests/ink.gd).
# Keep these variations local so the full note and dialogue retain their original fonts.
var _body_face:=FontVariation.new()
var _folio_face:=FontVariation.new()
var _edge:=4
var _px:=20
var _line_height:=31.
var _width:=308.
var _fade:=true
var _glass_alpha := -1.0
var _page_style: Array = []
var _page_size := Vector2.ZERO
var _focus_window:Window

func _init() -> void:
	add_child(_question)
	add_child(_measure)

func attach(story:Control) -> void:
	name="ReadingNote"
	mouse_filter=MOUSE_FILTER_IGNORE
	focus_behavior_recursive=FOCUS_BEHAVIOR_DISABLED
	hide()
	story.add_child(self)
	_focus_window=get_window()
	if story.has_node("Choice"):story.move_child(self,story.get_node("Choice").get_index())
	set_process(false)
	_question.name="Bubble"
	_question.focus_mode=FOCUS_NONE
	_question.mouse_filter=MOUSE_FILTER_STOP
	_question.mouse_default_cursor_shape=CURSOR_POINTING_HAND
	_question.accessibility_name="查看完整注释"
	_question.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_question.button_down.connect(func() -> void:
		_held_ticket=_ticket
		_pressed_note=_body)
	_question.pressed.connect(_detail)
	_measure.hide()
	_body_face.base_font=H.sans()
	_body_face.variation_embolden=.625
	_folio_face.base_font=H.roman()
	_folio_face.variation_embolden=.575
	_folio=H.label(self,"",Rect2(),16,Color.WHITE,"roman",HORIZONTAL_ALIGNMENT_RIGHT)
	_folio.name="Folio"
	_folio.add_theme_font_override("font",_folio_face)
	_folio.add_theme_constant_override("outline_size",4)
	_folio.add_theme_color_override("font_outline_color",Color.BLACK)
	draw.connect(_tail)
	configure({})

func _tail() -> void:
	var tip:=Vector2(size.x-39.,size.y+17.)
	var points:=PackedVector2Array([tip-Vector2(20,18),tip-Vector2(9,8),tip,tip+Vector2(2,-18)])
	draw_colored_polygon(points,Color("#d6ebfa",_alpha()))

func _alpha()->float:
	return clampf(float(_prefs.get("note_opacity",.67)),0.,1.)

func configure(prefs:Dictionary) -> void:
	var active:=shown_at>=0
	var before:=_elapsed
	var should_repeat:=active and _manual
	_prefs=prefs.duplicate()
	_px=roundi(int(prefs.get("note_size",23))*K)
	_edge=int(prefs.get("note_outline",2))*2
	_fade=prefs.get("note_fade",true) and not prefs.get("reduce_motion",false)
	_width=(346.+maxf(0.,int(prefs.get("note_size",23))-23.)*16.)*K
	_line_height=ceilf(_px*1.5)
	if _glass_alpha != _alpha():
		_glass_alpha = _alpha()
		var glass:=H.box(Color("#d6ebfa",_glass_alpha),Color("#ecf9ffe0"),1,21,7)
		glass.corner_detail=12
		glass.shadow_color=Color("#14324a25")
		_question.begin_bulk_theme_override()
		for key in ["normal","hover","focus","pressed","hover_pressed","disabled"]:
			_question.add_theme_stylebox_override(key,glass)
		_question.end_bulk_theme_override()
		queue_redraw()
	if active:
		present(_body,should_repeat)
		_elapsed=before
		if shown_at>=0:_process(0.)

func _style(label:RichTextLabel) -> void:
	label.bbcode_enabled=false
	label.mouse_filter=MOUSE_FILTER_IGNORE
	label.scroll_active=false
	label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	label.add_theme_stylebox_override("normal",StyleBoxEmpty.new())
	label.add_theme_stylebox_override("focus",StyleBoxEmpty.new())
	label.add_theme_font_override("normal_font",_body_face)
	label.add_theme_font_size_override("normal_font_size",_px)
	label.add_theme_color_override("default_color",Color.WHITE)
	label.add_theme_constant_override("line_separation",maxi(0,roundi(_line_height-H.sans().get_height(_px))))
	label.add_theme_constant_override("outline_size",_edge)
	label.add_theme_color_override("font_outline_color",Color.BLACK)
	label.size=Vector2(_width,500.)

func _layout_pages() -> void:
	_style(_measure)
	_measure.text=_body
	var count:=_measure.get_line_count()
	var ranges:Array[Vector2i]=[]
	# Keep an identical outline and anchor on all pages. Two measured lines per page.
	var start:=0
	for i in range(2,count,2):
		var cut:=_measure.get_line_range(i).x
		if cut>start and cut<_body.length():
			ranges.append(Vector2i(start,cut))
			start=cut
	ranges.append(Vector2i(start,_body.length()))
	var height:=0.
	for i in maxi(ranges.size(),_pages.size()):
		if i>=_pages.size():
			var part:=RichTextLabel.new()
			add_child(part)
			part.name="Text%d"%i
			_pages.append(part)
		var label:=_pages[i]
		label.visible=false
		if i>=ranges.size():
			label.text=""
			continue
		_style(label)
		label.position=Vector2(24,17)*K
		var span:=ranges[i]
		label.text=_body.substr(span.x,span.y-span.x)
		label.size.y=ceilf(maxf(_line_height*mini(2,count),label.get_content_height()))
		height=maxf(height,label.size.y)
	var n:=ranges.size()
	_folio.visible=n>1 and _prefs.get("note_pages",true)
	if _folio.visible:
		for i in n:
			var label:=_pages[i]
			if label.get_line_count()>=2 and label.get_line_width(label.get_line_count()-1)>_width-58.:
				height+=22.
				break
	_page_size=Vector2(_width+48.*K,height+37.*K)
	_folio.set_meta("total",n)
	_current=-1

func present(note:String,force:bool=false) -> void:
	_ticket+=1
	_pressed_note=""
	_manual=force
	if note.is_empty() or not _prefs.get("dialogue_notes",true) or _prefs.get("note_mode","")=="关闭" or (not force and _prefs.get("note_mode","")=="仅图标"):
		retire()
		return
	# Replaying the same note resets the timer and input ticket, but only
	# text, font metrics and the space for the folio affect the page breaks.
	var style := [_px, _edge, _width, _prefs.get("note_pages", true)]
	if _body != note or _page_style != style:
		_body = note
		_page_style = style
		_layout_pages()
	size = _page_size
	position=Vector2(1280.-60.*K-size.x,960.-324.*K-size.y)
	H.rect(_folio,size.x-86.,size.y-40.,65.,22.)
	queue_redraw()
	var n := int(_folio.get_meta("total"))
	_step=maxf(.25,float(_prefs.get("note_interval",5.5)))
	_duration=n*_step if n>1 else maxf(.25,float(_prefs.get("note_duration",9.5)))
	_elapsed=0.
	shown_at=floori(float(Engine.get_process_frames()) * 1000.0 / 60.0) if Engine.has_meta(&"wingless_movie_recording") else Time.get_ticks_msec()
	set_process(true)
	_process(0.)

func _detail() -> void:
	if _held_ticket==_ticket and shown_at>=0 and _pressed_note==_body:
		detail_requested.emit(_body)
	_pressed_note=""

func hits_question(point:Vector2)->bool:
	if not _question.is_visible_in_tree():return false
	return Rect2(Vector2.ZERO,size).has_point(_question.get_global_transform_with_canvas().affine_inverse()*point)

func expose(allowed:bool) -> void:
	_exposed=allowed
	visible=allowed and shown_at>=0

func retire() -> void:
	_ticket+=1
	shown_at=-1
	_pressed_note=""
	_body=""
	hide()
	set_process(false)

func _process(delta:float) -> void:
	if not _exposed or shown_at<0:return
	visible=true
	if Engine.has_meta(&"wingless_movie_recording") or (not (_prefs.get("note_hover_pause",false) and _question.is_hovered()) and (DisplayServer.get_name()=="headless" or _focus_window==null or _focus_window.has_focus())):
		_elapsed+=minf(delta,.15)
	if _elapsed>=_duration:
		retire()
		return
	var n:=int(_folio.get_meta("total"))
	var index:=mini(n-1,floori(_elapsed/_step))
	if index!=_current:
		if _current>=0:_pages[_current].hide()
		_current=index
		_pages[_current].show()
		_folio.text="%d / %d"%[_current+1,n]
	modulate.a=minf(smoothstep(0.,.38,_elapsed),smoothstep(0.,.48,_duration-_elapsed)) if _fade else 1.
