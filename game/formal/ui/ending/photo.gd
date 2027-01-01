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
	set_process(false)
	H.Frame.fill(D.box(self,Rect2(0,0,1280,960),Color("#101d30"),Color.TRANSPARENT))
	if key in Library.PEOPLE:
		preload("res://fast/last_frame.gd").acquire(self,key).unveil_photo()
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
	# The three scenery cards may open to the full width. Retain the
	# composition and signature on the seven illustrated character cards.
	if key in END_LABELS:
		H.Frame.fill(image)
	else:
		H.Frame.watch(image, _picture_frame.bind(image))
	_stamp=D.layer(self,"Signature")
	_stamp.modulate.a=0.0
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

func _picture_frame(image: TextureRect) -> void:
	preload("res://formal/hd_framing.gd").matte(image,H.Frame.is_wide(image))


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




func _process(_dt:float) -> void:
	if first_frame<0 or frozen: return
	_paint(float(Time.get_ticks_msec()-first_frame)/1000.0)

func _paint(t:float) -> void:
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
