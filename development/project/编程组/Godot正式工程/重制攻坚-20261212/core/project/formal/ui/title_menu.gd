extends Control

signal selected(index:int)
const FX := preload("res://formal/ui/interface_audio.gd")
const H := preload("res://formal/ui/h12.gd")
const LABELS := ["开始游戏","继续游戏","读取存档","流程图","鉴赏模式","系统设置"]
const EN := ["New Game","Continue","Load","Flowchart","Gallery","Config"]
const PHOTOS := ["asuka","naru","friends"]
const PHOTO_NAME := ["渡来明日香","凤鸣","明日香与鸣"]
const Y := [.03,.25,.30]
const BRAND := preload("res://assets/logo.png")
var _current := 0
var _photo: Button
var _print:TextureRect
var _hover := -1
var _focus := 0
var _movements := {}
var _focus_tween:Tween
var _zoom_value := 1.0
var _first := true
var _status_text := ""

func _ready() -> void:
	for action:String in ["ui_accept","ui_cancel"]:
		var pad := InputEventJoypadButton.new()
		pad.device = -1
		pad.button_index = JOY_BUTTON_A if action == "ui_accept" else JOY_BUTTON_B
		if not InputMap.action_has_event(action,pad):
			InputMap.action_add_event(action,pad)
	var bg := ColorRect.new()
	bg.name = "Stock"
	add_child(bg)
	move_child(bg,0)
	bg.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	H.sheet(bg,1,Color("#fffaf0"),17,23,50)
	_build_photo()
	_postmark()
	_stamp()
	H.label(self,"To you, under the same sky.",Rect2(660,862,538,64),25,H.INK,"roman",HORIZONTAL_ALIGNMENT_RIGHT,3)
	for k in LABELS.size():
		var b := Button.new()
		b.name = "Button%d" % (k+1)
		$Menu.add_child(b)
		H.rect(b,-54,k*75,432,75)
		_clear_button(b)
		b.tooltip_text = LABELS[k]
		b.accessibility_name = LABELS[k]
		var inner := Control.new()
		inner.name = "Ink"
		inner.mouse_filter = MOUSE_FILTER_IGNORE
		b.add_child(inner)
		H.rect(inner,54,0,366,75)
		H.label(inner,LABELS[k],Rect2(0,0,181,75),37,Color.WHITE,"hui",HORIZONTAL_ALIGNMENT_LEFT,4)
		H.label(inner,EN[k],Rect2(198,0,152,75),18,Color.WHITE,"roman",HORIZONTAL_ALIGNMENT_LEFT,1)
		H.pic(inner,H.icon("mail",60),Rect2(-48,22,30,30)).name = "Mail"
		b.draw.connect(func() -> void:
			b.draw_dashed_line(Vector2(54,74.5),Vector2(430,74.5),Color("#617f9e73"),1.,4.))
		b.pressed.connect(selected.emit.bind(k))
		b.mouse_entered.connect(_enter.bind(k))
		b.mouse_exited.connect(_leave.bind(k))
		b.focus_entered.connect(_select_focus.bind(k))
		b.button_down.connect(_refresh)
		b.button_up.connect(_refresh)
	H.font($Status,18,H.RED,"sans")
	for k in 3:
		var icon: String = ["book","help","exit"][k]
		var b := Button.new()
		b.name = ["Products","Help","Quit"][k]
		add_child(b)
		H.rect(b,45+54*k,30,46,41)
		H.button(b,"flat",18)
		b.icon = H.icon(icon,23)
		b.tooltip_text = ["选择篇目","本页帮助","退出游戏"][k]
		b.accessibility_name = b.tooltip_text
		if k==0:
			b.pressed.connect(get_parent().show_products)
		else:
			b.pressed.connect(selected.emit.bind(7 if k==1 else 6))
	_refresh()
	_first = false
	visibility_changed.connect(_refresh)

func _clear_button(button:Button) -> void:
	for state:String in ["normal","hover","focus","pressed","hover_pressed","disabled"]:
		button.add_theme_stylebox_override(state,StyleBoxEmpty.new())
	button.mouse_default_cursor_shape = CURSOR_POINTING_HAND

func _build_photo() -> void:
	_photo = Button.new()
	_photo.name = "Photo"
	add_child(_photo)
	_clear_button(_photo)
	_photo.focus_mode = FOCUS_CLICK
	H.rect(_photo,574,148,652,663)
	_photo.pivot_offset = _photo.size*.5
	_photo.rotation_degrees = 7.6
	_photo.add_theme_stylebox_override("normal",H.box(Color.WHITE,Color.TRANSPARENT,0,0,24))
	for state:String in ["hover","focus","pressed","hover_pressed"]:
		_photo.add_theme_stylebox_override(state,_photo.get_theme_stylebox("normal"))
	var crop := Control.new()
	# A rotated Control clips to its screen-aligned bounding box. Crop the texture
	# coordinates instead so the lower edge stays parallel to the caption.
	crop.mouse_filter = MOUSE_FILTER_IGNORE
	_photo.add_child(crop)
	H.rect(crop,19,19,614,555)
	_print = H.pic(crop,null,Rect2(0,0,614,555))
	H.label(_photo,"十二月的柳木原。",Rect2(10,582,632,53),30,H.INK,"hui",HORIZONTAL_ALIGNMENT_CENTER,2)
	_tape(Rect2(186,-23,226,61),-13)
	_tape(Rect2(507,621,161,61),12)
	_photo.pressed.connect(_change_photo.bind(1))
	_photo.mouse_entered.connect(_zoom.bind(1.025))
	_photo.mouse_exited.connect(_zoom.bind(1.))
	_change_photo(0)

func _zoom(amount:float) -> void:
	if H.reduced:
		return
	if _focus_tween!=null:
		_focus_tween.kill()
	_focus_tween = create_tween().set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
	_focus_tween.tween_method(_crop,_zoom_value,amount,.64)

func _crop(amount:float) -> void:
	_zoom_value = amount
	var photo := _print.texture as AtlasTexture
	if photo==null or photo.atlas==null:
		return
	var source := photo.atlas.get_size()
	var scale_factor := maxf(614./source.x,555./source.y)
	var visible_size := Vector2(614.,555.)/scale_factor
	var start := (source-visible_size)*Vector2(.5,Y[_current])
	photo.region = Rect2(start+(visible_size-visible_size/amount)*.5,visible_size/amount)
	_print.queue_redraw()

func _change_photo(dir:int) -> void:
	_current = posmod(_current+dir,3)
	var tex := H.art(PHOTOS[_current]+".png")
	if tex == null:
		return
	_photo.tooltip_text = PHOTO_NAME[_current]+"　·　点击换照片（← →）"
	_photo.accessibility_name = _photo.tooltip_text
	var region := AtlasTexture.new()
	region.atlas = tex
	region.filter_clip = true
	_print.texture = region
	_crop(_zoom_value)
	if dir != 0:
		FX.cue("page")
		H.fade_in(_print,.4)

func _tape(bounds:Rect2,angle:float) -> void:
	var tape := Polygon2D.new()
	var points := PackedVector2Array()
	for p:Vector2 in [Vector2.ZERO,Vector2(.99,0),Vector2(1,.13),Vector2(.98,.25),Vector2(1,.44),Vector2(.99,.66),Vector2(1,.96),Vector2(.01,1),Vector2(.02,.84),Vector2(0,.7),Vector2(.02,.4)]:
		points.push_back((p-Vector2(.5,.5))*bounds.size)
	tape.polygon = points
	tape.color = Color("#ecdbb8ce")
	tape.position = bounds.get_center()
	tape.rotation_degrees = angle
	_photo.add_child(tape)
	tape.draw.connect(func() -> void:
		for i in range(-27,28,4):
			tape.draw_line(Vector2(-bounds.size.x*.46,i),Vector2(bounds.size.x*.46,i-2),Color("#a08a5924"),.7,true))

func _postmark() -> void:
	var mark := Control.new()
	mark.name = "Postmark"
	add_child(mark)
	H.rect(mark,992,55,171,171)
	mark.mouse_filter = MOUSE_FILTER_IGNORE
	mark.pivot_offset = mark.size*.5
	mark.rotation_degrees = 14
	var ink := Color("#b44243")
	mark.draw.connect(func() -> void:
		mark.draw_circle(mark.pivot_offset,85,Color("#fffcf19a"))
		for r in [85.,81.]:
			mark.draw_arc(mark.pivot_offset,r,0,TAU,128,ink,1.6,true)
		for y in [60,111]:
			mark.draw_line(Vector2(4,y),Vector2(167,y),ink,1.6,true))
	H.label(mark,"YANAGIHARA",Rect2(0,27,171,30),15,ink,"georgia",HORIZONTAL_ALIGNMENT_CENTER,2)
	H.label(mark,"12 · 24",Rect2(0,60,171,51),31,ink,"georgia",HORIZONTAL_ALIGNMENT_CENTER,4)
	H.label(mark,"POST OFFICE",Rect2(0,115,171,29),15,ink,"georgia",HORIZONTAL_ALIGNMENT_CENTER,2)

func _stamp() -> void:
	var stamp := ColorRect.new()
	stamp.name = "WingStamp"
	stamp.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(stamp)
	H.rect(stamp,52,69,528,272)
	stamp.pivot_offset = stamp.size*.5
	stamp.rotation_degrees = -5.5
	var shader := ShaderMaterial.new()
	shader.shader = preload("res://formal/ui/h12_stamp.gdshader")
	stamp.material = shader
	var shadow := Panel.new()
	shadow.mouse_filter = MOUSE_FILTER_IGNORE
	shadow.add_theme_stylebox_override("panel",H.box(Color("#63513e4c"),Color.TRANSPARENT,0,1,8))
	shadow.show_behind_parent = true
	stamp.add_child(shadow)
	H.rect(shadow,4,8,520,263)
	var ink := Color("#365b7a")
	H.pic(stamp,H.svg(H.V.CITY,960,448,"0 0 496 224"),Rect2(24,24,480,224))
	var logo := H.pic(stamp,BRAND,Rect2(31,57,466,165))
	logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	H.pic(stamp,H.icon("quill",48),Rect2(34,31,24,24),Color("#b94047"))
	H.label(stamp,"PAR AVION",Rect2(67,29,135,28),14,ink,"georgia",HORIZONTAL_ALIGNMENT_LEFT,3)
	H.label(stamp,"│ 航空便",Rect2(191,29,132,28),14,ink,"hui",HORIZONTAL_ALIGNMENT_LEFT,3)
	H.label(stamp,"✧",Rect2(424,21,19,33),14,ink,"sans")
	H.label(stamp,"80",Rect2(447,21,55,43),37,ink,"roman")
	H.label(stamp,"柳木原",Rect2(164,218,67,30),14,ink,"hui",HORIZONTAL_ALIGNMENT_LEFT,4)
	H.label(stamp,"YANAGIHARA",Rect2(233,218,148,30),12,ink,"georgia",HORIZONTAL_ALIGNMENT_LEFT,3)
	stamp.draw.connect(func() -> void:
		for x in [90.,375.]:
			stamp.draw_line(Vector2(x,233),Vector2(x+59,233),Color(ink,.65))
		for y in [248.,257.,266.,275.]:
			var wave := PackedVector2Array()
			for i in 130:
				wave.append(Vector2(406+i,y-3.*sin(i*PI/30.)-.07*i))
			stamp.draw_polyline(wave,Color("#b64647a8"),1.8,true))

func _enter(k:int) -> void:
	_hover = k
	_refresh()

func _leave(k:int) -> void:
	if _hover == k:
		_hover = -1
	_refresh()

func _select_focus(k:int) -> void:
	_focus = k
	_hover = -1
	_refresh()

func _refresh() -> void:
	if not is_inside_tree():
		return
	for b:Button in $Menu.get_children():
		var ink:Control = b.get_node("Ink")
		var active:bool = not b.disabled and b.get_index() == (_hover if _hover >= 0 else _focus)
		var tint := Color("#b83245") if active else H.INK
		var pos := Vector2(66 if active else 54,2 if b.button_pressed else 0)
		if b.disabled:
			tint.a = .36
		var mail := ink.get_node("Mail") as TextureRect
		mail.visible = active
		if _movements.has(b):
			_movements[b].kill()
		if H.reduced or _first:
			ink.modulate = tint
			ink.position = pos
		else:
			var tween := create_tween().set_parallel().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
			tween.tween_property(ink,"position",pos,.19)
			tween.tween_property(ink,"modulate",tint,.17)
			_movements[b] = tween

func _unhandled_input(event:InputEvent) -> void:
	if not is_visible_in_tree() or get_parent().startup_notice_active():
		return
	var focused := get_viewport().gui_get_focus_owner()
	if focused != null and not is_ancestor_of(focused):
		return
	if event.is_action_pressed("ui_right") or event.is_action_pressed("ui_left"):
		_change_photo(1 if event.is_action_pressed("ui_right") else -1)
		get_viewport().set_input_as_handled()

func has_pressed_button() -> bool:
	for b:Button in $Menu.get_children():
		if b.button_pressed:
			return true
	return _photo.button_pressed or $Quit.button_pressed or $Help.button_pressed or $Products.button_pressed
