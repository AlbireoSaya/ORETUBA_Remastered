extends Control
## The still is never drawn over a playing ED. Start the clock after the first submitted image.
signal confirmed
const H=preload("res://formal/ui/h12.gd")
const D=preload("res://formal/ui/ending/paper.gd")
const Library=preload("res://formal/ui/ending/library.gd")
const Look=preload("res://formal/ui/ending/photo.gdshader")
const WAVE='M.5 12 C12.4 -13.6 29.3 18.1 43.4 1.3 C31.8 27.8 14 -4 .5 12 Z'
const ANCHORS={"hiyoko":[.0585,.051,.057,false,true], "ai":[.0628,.06,.05,false,true],
	"kobato":[.0575,.04,.038,true,false],"misaki":[.0584,.045,.04,true,true]}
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
var _stars: Array[Control]=[]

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
	_stars.clear()
	set_process(false)
	D.box(self,Rect2(0,0,1280,960),Color("#101d30"),Color.TRANSPARENT)
	var texture:=Library.photo(key)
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
		_ink.set_shader_parameter("bad",key=="bad")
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
	var text:=str(END_LABELS.get(_key,"Fin"))
	var q:Array=ANCHORS.get(_key,[.0628 if text=="Fin" else .054,.063,.06,false,false])
	var em:=roundi(1280.0*float(q[0]))
	var face:=SystemFont.new()
	face.font_names=["Palatino Linotype","Book Antiqua","Georgia","Times New Roman","serif"]
	face.font_weight=700
	face.font_italic=true
	var tw:=ceilf(face.get_string_size(text,HORIZONTAL_ALIGNMENT_LEFT,-1,em).x)+.04*em
	var waves:=.723*em if text=="Fin" else 0.0
	var width:=tw+2.0*waves
	var x:=1280.0*float(q[1])
	var y:=960.0*float(q[2])
	if not q[3]:x=1280.0-x-width
	if not q[4]:y=960.0-y-em
	var title:=D.title(_stamp,text,Rect2(x+waves,y-.14*em,tw,1.56*em),em,Color.WHITE,"roman")
	title.clip_text=false
	title.text_overrun_behavior=TextServer.OVERRUN_NO_TRIMMING
	var signed_face:=FontVariation.new()
	signed_face.base_font=face
	signed_face.variation_embolden=.26
	title.add_theme_font_override("font",signed_face)
	title.add_theme_color_override("font_outline_color",Color.BLACK)
	title.add_theme_constant_override("outline_size",maxi(2,roundi(.048*em*1.5)))
	if text=="Fin":
		var path:='<path d="%s" fill="none" stroke="#000" stroke-width="3.96" stroke-linejoin="round"/><path d="%s" fill="#fff"/>'%[WAVE,WAVE]
		var wave:=H.svg(path,200,80,"-3 -3 50 20")
		for dx:float in [0.0,width-.533*em]:
			D.art(_stamp,wave,Rect2(x+dx-.036*em,y+.445*em,.606*em,.242*em),false)

func _grand() -> void:
	var shade:=GradientTexture2D.new()
	shade.fill=GradientTexture2D.FILL_RADIAL
	shade.fill_from=Vector2(.5,.45)
	shade.fill_to=Vector2(1.,.45)
	shade.width=512
	shade.height=384
	shade.gradient=Gradient.new()
	shade.gradient.colors=PackedColorArray([Color("#192e4780"),Color("#22385315")])
	H.pic(self,shade,Rect2(0,0,1280,960))
	D.gradient(self,Rect2(0,0,1280,960),Color("#0e1f3b12"),Color("#331e3309"))
	move_child(_stamp,-1)
	var stars:=H.svg('<path d="M0 -16 Q1 -1 12 0 Q1 1 0 16 Q-1 1 -12 0 Q-1 -1 0 -16" fill="#fff7cf"/>',64,80,"-13 -17 26 34")
	var halo:=GradientTexture2D.new()
	halo.fill=GradientTexture2D.FILL_RADIAL
	halo.fill_from=Vector2(.5,.5)
	halo.fill_to=Vector2(1.,.5)
	halo.gradient=Gradient.new()
	halo.gradient.colors=PackedColorArray([Color("#fff5d850"),Color("#fff5d800")])
	var arc:=H.svg('<path d="M10 100 Q320 -58 630 100" opacity=".7" stroke="#fffef7" stroke-width="2" stroke-dasharray="1 6" fill="none"/>',1280,224,"0 0 640 112")
	D.art(_stamp,arc,Rect2(320,260,640,112),false)
	for i in 7:
		var t:float=(i+1)/8.0
		var r:=20.0 if i==3 else 11.5
		var spot:=Vector2(330+620*t,360-316*t*(1-t))
		var container:=D.layer(_stamp,"Star%d"%i,Rect2(spot-Vector2.ONE*24.,Vector2.ONE*48.))
		H.pic(container,halo,Rect2(0,0,48,48))
		D.art(container,stars,Rect2(Vector2.ONE*(24.-r),Vector2.ONE*2.*r),false)
		_stars.append(container)
	var title:=D.title(_stamp,"All Clear",Rect2(100,369,1080,142),106,Color("#fffef7"),"roman")
	var face:=SystemFont.new()
	face.font_names=["Palatino Linotype","Georgia","Times New Roman"]
	face.font_italic=true
	title.add_theme_font_override("font",H.tracked(face,2))
	title.add_theme_constant_override("shadow_outline_size",9)
	title.add_theme_color_override("font_shadow_color",Color("#15253f88"))
	H.label(_stamp,"七 线 全 通",Rect2(205,493,880,48),29,Color("#fffef7"),"hui",HORIZONTAL_ALIGNMENT_CENTER,9)

func _process(_dt:float) -> void:
	if first_frame<0 or frozen: return
	_paint(float(Time.get_ticks_msec()-first_frame)/1000.0)

func _paint(t:float) -> void:
	if _key=="all":
		_stamp.modulate.a=smoothstep(.68,1.68,t)
		_stamp.position.y=5.*(1.-_stamp.modulate.a)
		for i in _stars.size():
			_stars[i].modulate.a=smoothstep(.12*i,.12*i+.46,t)
		frozen=t>=1.68
	else:
		_ink.set_shader_parameter("phase",1.5625*smoothstep(2.0,3.25,t))
		_stamp.modulate.a=smoothstep(3.25,4.0,t)
		frozen=t>=4.0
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

