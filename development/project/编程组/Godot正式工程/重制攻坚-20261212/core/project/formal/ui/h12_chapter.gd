extends ColorRect
## A chapter boundary is supplied by the live navigation directory. No demonstration dates or story text.
const FX := preload("res://formal/ui/interface_audio.gd")
const H := preload("res://formal/ui/h12.gd")
var next_id := ""
var heading := ""
var pending:Dictionary = {}
var _card:=ColorRect.new()
var _passage:=preload("res://formal/ui/h12_notice.gd").new()
var _chapter_number:=""
var _chapter:Label
var _title:Label
var _hint:Label
var _owner
var _time := 0.
var _press := ""
var _automatic := false

func attach(player:Control) -> void:
	_owner=player
	name="ChapterTransition"
	mouse_filter=MOUSE_FILTER_STOP
	H.veil(self,true)
	z_index=83
	hide()
	player.add_child(self)
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	add_child(_card)
	H.rect(_card,249,301,782,358)
	_card.pivot_offset=_card.size*.5
	_card.rotation_degrees=-4.
	H.sheet(_card,2,Color("#fff9ea"),13,22,46)
	var cast := Panel.new()
	cast.show_behind_parent = true
	cast.mouse_filter = MOUSE_FILTER_IGNORE
	_card.add_child(cast)
	cast.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	var shade := H.box(Color.TRANSPARENT,Color.TRANSPARENT,0,0,24)
	shade.shadow_color = Color("#07112559")
	shade.shadow_offset = Vector2(0,16)
	cast.add_theme_stylebox_override("panel",shade)
	H.pic(_card,H.icon("quill",110),Rect2(47,37,55,55),H.RED)
	_chapter=H.label(_card,"Chapter",Rect2(135,73,512,51),30,H.RED,"roman",HORIZONTAL_ALIGNMENT_CENTER,4)
	_title=H.label(_card,"",Rect2(51,122,680,133),61,H.INK,"hui",HORIZONTAL_ALIGNMENT_CENTER)
	_title.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	_title.add_theme_constant_override("line_spacing",4)
	# The prototype date and English chapter titles were examples. Use a
	# decorative emblem in this stamp, without dating the actual chapter.
	var seal := Control.new()
	_card.add_child(seal)
	seal.mouse_filter = MOUSE_FILTER_IGNORE
	H.rect(seal,627,25,126,126)
	seal.pivot_offset=seal.size*.5
	seal.rotation_degrees=12
	var ink := Color("#b64047b0")
	seal.draw.connect(func() -> void:
		seal.draw_circle(Vector2(63,63),62,Color("#fff9efbd"))
		for radius in [59.,62.]:
			seal.draw_arc(Vector2(63,63),radius,0,TAU,96,ink,1.4,true)
		for y in [42,84]:
			seal.draw_line(Vector2(4,y),Vector2(122,y),ink,1.5,true)
		for y in [92.,101.,110.,119.]:
			var wave := PackedVector2Array()
			for i in 130:
				wave.append(Vector2(i-88,y-3.*sin(i*PI/30.)-.24*i))
			seal.draw_polyline(wave,Color("#b64647a8"),1.7,true))
	H.label(seal,"YANAGIHARA",Rect2(0,16,126,26),12,ink,"georgia",HORIZONTAL_ALIGNMENT_CENTER,1)
	H.pic(seal,H.icon("mail",64),Rect2(47,47,32,32),ink)
	H.label(seal,"POST OFFICE",Rect2(0,85,126,25),12,ink,"georgia",HORIZONTAL_ALIGNMENT_CENTER,1)
	H.label(_card,"Yanagihara",Rect2(50,254,682,50),30,H.RED,"roman",HORIZONTAL_ALIGNMENT_CENTER,4)
	_hint=H.label(self,"点击继续",Rect2(965,849,252,58),25,Color.WHITE,"hui",HORIZONTAL_ALIGNMENT_RIGHT,3)
	H.pic(self,H.icon("mail",48),Rect2(1057,865,28,28))
	add_child(_passage)
	_passage.hide()
	set_process(false)

func cue(previous:String,following:String) -> void:
	next_id=""
	heading=""
	if not _owner._playing or _owner._gallery_recall.active() or previous.is_empty() or previous==following:
		return
	var hist=_owner._navigation._history
	var old:String=hist.chapter_title(previous)
	var title:String=hist.chapter_title(following)
	if old.is_empty() or title.is_empty() or old==title:
		return
	# Preserve the dedicated first opening handoff and mandatory introductory sequence.
	if _owner._opening_only or following=="OT:s01_01a.sob":
		return
	next_id=following
	heading=title
	_chapter_number = H.chapter_number(_owner._navigation,following)
	_chapter.text = "Chapter" if _chapter_number.is_empty() else "Chapter　"+_chapter_number

func hold(state:Dictionary,restored:bool) -> bool:
	if next_id.is_empty() or visible:
		return false
	var matches:bool = _owner._node_id(_owner._reference(state))==next_id
	next_id=""
	if restored or not matches or _owner._overlay!=null or _owner._restoring or _owner._cinema_owns_input() or _owner._opening_only:
		return false
	if state.get("kind") not in ["action","line","choice"] or _owner._ui.mode=="快进" or not _owner._force_skip_keys.is_empty():
		return false
	pending=state
	_title.text=heading
	var px:=78
	var face:=H.tracked(H.hui(),13 if heading.length()<=7 else 3)
	while px>30 and face.get_multiline_string_size(heading,HORIZONTAL_ALIGNMENT_CENTER,674,px,-1,TextServer.BREAK_WORD_BOUND|TextServer.BREAK_ADAPTIVE|TextServer.BREAK_MANDATORY).y>129:
		px-=2
	H.font(_title,px,H.INK)
	_title.add_theme_font_override("font",face)
	_title.size=Vector2(680,133)
	_automatic=_owner._ui.mode=="自动"
	_hint.text="自动继续" if _automatic else "点击继续"
	_owner._story.hide()
	_owner._reading_click=""
	_press=""
	_time=0.
	show()
	FX.cue("page")
	H.fade_in(_card,.46)
	# Keep live chapter confirmation and its automatic timer active throughout.
	if not H.reduced:
		_passage.present_load("正在进入下一章",heading if _chapter_number.is_empty() else _chapter_number+"　／　"+heading)
	set_process(_automatic)
	return true

func _process(delta:float) -> void:
	_time+=delta
	if _time>=float(_owner._ui.values.get("auto_delay",3.5)):
		release()

func consume(event:InputEvent) -> bool:
	if not visible:
		return false
	var click:bool = event is InputEventMouseButton and event.button_index in [MOUSE_BUTTON_LEFT,MOUSE_BUTTON_RIGHT]
	var key:bool = event.is_action("ui_accept") or event.is_action("ui_cancel") or (event is InputEventKey and event.keycode in [KEY_Z,KEY_SPACE,KEY_CTRL])
	if click or key or event is InputEventScreenTouch:
		var gesture:String=_owner._physical_gesture(event)
		if not event.is_pressed():
			_owner._held_gestures.erase(gesture)
			_owner._cinema_gestures.erase(gesture)
			if event is InputEventKey:
				_owner._observe_reference_input(event)
		if event.is_pressed():
			if not event.is_echo() and not event.is_canceled(): _press=gesture
		elif not gesture.is_empty() and _press==gesture and not event.is_canceled():
			release()
	return true

func release() -> void:
	if not visible:return
	var state:=pending
	retire()
	_owner._story.show()
	if _owner._playing and not state.is_empty():_owner._present(state)

func retire() -> void:
	_passage.end_transfer()
	hide()
	set_process(false)
	next_id=""
	pending={}
	_press=""
	heading=""
