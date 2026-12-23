extends Control
## The still is never drawn over a playing ED. Start the clock after the first submitted image.
signal confirmed
const H=preload("res://formal/ui/h12.gd")
const D=preload("res://formal/ui/ending/paper.gd")
const Library=preload("res://formal/ui/ending/library.gd")
const Look=preload("res://formal/ui/ending/photo.gdshader")


const END_LABELS={"normal":"Normal End","bad":"Bad End","after":"After Story"}
var frozen := false
var first_frame := -1
var _stamp:Control
var _ink:ShaderMaterial
var _key: String
var _still := false
var _serial := 0
var _error := false
var _released := false
var _birds: Array[Control]=[]

func present(key:String, still:bool) -> void:
	_serial+=1
	_key=key
	_still=still
	_released=false
	frozen=false
	_error=false
	first_frame=-1
	name="EndingPhoto"
	set_meta("ui_no_hover",true)
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter=MOUSE_FILTER_STOP
	D.clear(self)
	_birds.clear()
	set_process(false)
	D.box(self,Rect2(0,0,1280,960),Color("#101d30"),Color.TRANSPARENT)
	var texture:=H.paper_texture() if key=="all" else Library.photo(key)
	if texture==null:
		_error=true
		D.title(self,"结尾画面暂不可用",Rect2(100,360,1080,76),37,H.PAPER)
		var retry:=D.action(self,"重试",Rect2(430,500,194,58),present.bind(key,still),"normal","loop")
		D.action(self,"继续",Rect2(656,500,194,58),_accept,"red","next")
		D.start_focus(retry)
		return
	var image:=D.art(self,texture,Rect2(0,0,1280,960))
	image.name="Original"
	_stamp=D.layer(self,"Signature")
	_stamp.modulate.a=0.0
	if key=="all":
		_grand()
	else:
		_ink=ShaderMaterial.new()
		_ink.shader=Look
		_ink.set_shader_parameter("stock",H.paper_texture())
		image.material=_ink
		_signature()
	_paint(4.0 if still else 0.0)
	if still: return
	var serial:=_serial
	if DisplayServer.get_name()=="headless":
		await get_tree().process_frame
	else:
		await RenderingServer.frame_post_draw
	if serial!=_serial or not is_visible_in_tree() or frozen or _released: return
	first_frame=Time.get_ticks_msec()
	set_process(true)

func _signature() -> void:
	var text:=str(END_LABELS.get(_key,"~ Fin ~"))
	var face:=SystemFont.new()
	face.font_names=["Georgia","Times New Roman","serif"]
	face.font_weight=700
	face.font_italic=true
	var title:=D.title(_stamp,text,Rect2(165,801,1034,115),80,Color.WHITE,"roman",HORIZONTAL_ALIGNMENT_RIGHT)
	title.clip_text=false
	title.text_overrun_behavior=TextServer.OVERRUN_NO_TRIMMING
	title.add_theme_font_override("font",face)
	title.add_theme_color_override("font_outline_color",Color.BLACK)
	title.add_theme_constant_override("outline_size",4)

func _grand() -> void:
	var city:=H.twin()
	if city!=null:
		var paint:=H.pic(self,city,Rect2(0,258,1280,1280.*city.get_height()/city.get_width()))
		var mix_paper:=CanvasItemMaterial.new()
		mix_paper.blend_mode=CanvasItemMaterial.BLEND_MODE_MUL
		paint.material=mix_paper
	move_child(_stamp,-1)
	var ink:=Color("#114b73")
	var bird:=H.svg('<path d="M0 7Q16 5 30 20Q44 5 60 7Q40 11 30 30Q23 13 0 7" fill="white"/>',180,108,"0 0 60 36")
	var x:=488.
	for i in 7:
		var width:float=[26,36,29,45,23,31,28][i]*8./9.
		var y:float=228.+[40,18,29,-4,4,-22,-50][i]*8./9.
		var mark:=H.pic(_stamp,bird,Rect2(x,y-width*.3,width,width*.6),ink)
		mark.name="Bird%d"%i
		_birds.append(mark)
		x+=width+19.56
	var title:=D.title(_stamp,"All Clear",Rect2(100,252,1080,129),98,ink,"roman")
	var face:=SystemFont.new()
	face.font_names=["Georgia","Times New Roman"]
	face.font_italic=true
	title.add_theme_font_override("font",H.tracked(face,4))
	H.label(_stamp,"七 线 全 通",Rect2(205,386,870,57),32,ink,"hui",HORIZONTAL_ALIGNMENT_CENTER,3)

func _process(_dt:float) -> void:
	if first_frame<0 or frozen: return
	_paint(float(Time.get_ticks_msec()-first_frame)/1000.0)

func _paint(t:float) -> void:
	if _key=="all":
		_stamp.modulate.a=smoothstep(.68,1.68,t)
		_stamp.position.y=5.*(1.-_stamp.modulate.a)
		for i in _birds.size():
			_birds[i].modulate.a=smoothstep(.12*i,.12*i+.46,t)
		frozen=t>=1.68
	else:
		_ink.set_shader_parameter("phase",smoothstep(0.,1.8,t))
		_stamp.modulate.a=smoothstep(.75,2.15,t)
		frozen=t>=2.15
	if frozen:set_process(false)

func handle_input(event:InputEvent) -> bool:
	if _error:return false
	if event.is_echo() or not event.is_pressed() or event.is_canceled():return true
	var pointer:bool=event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_LEFT
	if pointer or event.is_action_pressed("ui_accept") or event.is_action_pressed("ui_cancel") \
			or (event is InputEventKey and event.keycode==KEY_SPACE):
		if frozen:_accept()
		else:_paint(4.0)
	return true

func _accept() -> void:
	if _released:return
	_released=true
	set_process(false)
	confirmed.emit()
