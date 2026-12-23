extends Control
signal hover_requested
signal down_requested
signal action_requested(action:String)
signal choice_jump_requested(direction:int)
signal hide_dialogue_requested

const H := preload("res://formal/ui/h12.gd")
const Feather := preload("res://dialogue/hud_feather.gd")
const ACTIONS := ["重听","收藏","自动","快进","日志","存档","读档","流程图","设置","隐藏","标题","注释"]
const STRIP := [4,2,3,5,6,7,8,9,10]
var _buttons:Array[Button] = []
var _choice_jumps:Array[Button] = []
var _choice_jump_layer:Control
var _hide_dialogue:Button
var _favorite := false
var _mode := ""
var _display:Label
var _chip:Label
var _mode_icon:TextureRect
var _chapter_feather:NinePatchRect
var _tools:NinePatchRect
var _menu:Button
var _return:Button
var _night := false
var _hint := ""
var _caption:Button
var _marker:Label
var _replay_active := false

func _ready() -> void:
	H.rect(self,0,0,1152,242)
	mouse_filter = MOUSE_FILTER_IGNORE
	for i in ACTIONS.size():
		var b := _action(self,ACTIONS[i])
		b.name = "Action%d"%i
		b.pressed.connect(_emit_action.bind(i))
		_buttons.append(b)
		if i in [0,1,11]:
			var j := [0,1,11].find(i)
			b.icon = H.icon(["sound","heart","info"][j],21)
			H.rect(b,1019+j*37,4,37,40)
			b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
		else:
			b.text = "历史" if i == 4 else ACTIONS[i]
	_hide_dialogue = _buttons[9]
	var x := 133.5
	for i in STRIP:
		var w := 85. if i == 7 else 60.
		_buttons[i].add_theme_font_override("font",H.tracked(H.hui(),2))
		H.rect(_buttons[i],x,184,w,39)
		x += w+40.
	_caption = _action(self,"角色语音设置")
	_caption.name = "SpeakerSettings"
	for style in ["normal","hover","focus","pressed","hover_pressed"]:
		_caption.add_theme_stylebox_override(style,H.box(Color.TRANSPARENT,H.RED,1 if style in ["hover","focus"] else 0,3))
	_caption.pressed.connect(action_requested.emit.bind("角色语音"))
	var seal := H.pic(self,H.icon("seal",132),Rect2(1049,57,66,66),Color("#bd555873"))
	seal.rotation_degrees = 15
	seal.pivot_offset = seal.size*.5
	_marker = H.label(self,"",Rect2(998,137,144,31),18,H.MUTED,"georgia",HORIZONTAL_ALIGNMENT_CENTER)
	_marker.name = "Pages"

func _action(parent:Control,action:String) -> Button:
	var b := Button.new()
	parent.add_child(b)
	H.button(b,"flat",23)
	for state in ["normal","hover","pressed","hover_pressed","disabled"]:
		var style := H.box(Color.TRANSPARENT,Color.TRANSPARENT,0,0)
		if state in ["pressed","hover_pressed"]:
			style.content_margin_top = 4
		b.add_theme_stylebox_override(state,style)
	b.tooltip_text = action
	b.accessibility_name = action
	b.mouse_entered.connect(hover_requested.emit)
	b.button_down.connect(down_requested.emit)
	return b

func _emit_action(index:int) -> void:
	if index==9:
		hide_dialogue_requested.emit()
	else:
		action_requested.emit(ACTIONS[index])

func mount_choice_jumps(host: Control) -> void:
	_choice_jump_layer = Control.new()
	_choice_jump_layer.name = "ChoiceJumps"
	_choice_jump_layer.mouse_filter = MOUSE_FILTER_IGNORE
	host.add_child(_choice_jump_layer)
	host.move_child(_choice_jump_layer,host.get_node("Sidebar").get_index())
	_choice_jump_layer.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_choice_jump_layer.hide()
	_chapter_feather = Feather.make(_choice_jump_layer,"ChapterFeather")
	_chapter_feather.hide()
	_display = H.label(_choice_jump_layer,"",Rect2(63,28,161,42),22,H.DEEP,"hui",HORIZONTAL_ALIGNMENT_CENTER,1)
	_display.name = "Chapter"
	_display.clip_text = true
	_display.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_chip = H.label(_choice_jump_layer,"",Rect2(38,89,121,41),17,Color.WHITE,"sans",HORIZONTAL_ALIGNMENT_LEFT,3)
	_chip.name = "Mode"
	var mode_bg := H.box(Color("#a53441d9"),Color.TRANSPARENT,0,0)
	mode_bg.content_margin_left = 45
	mode_bg.content_margin_right = 16
	_chip.add_theme_stylebox_override("normal",mode_bg)
	_mode_icon = H.pic(_chip,null,Rect2(16,12,17,17))
	_chip.hide()
	_tools = Feather.make(_choice_jump_layer,"ToolStrip",true)
	for k in 3:
		var b := _action(_choice_jump_layer,["上一个已达选项","下一个已达选项","快捷菜单"][k])
		b.name = ["PreviousChoice","NextChoice","QuickMenu"][k]
		b.icon = Feather.icon(["left","right","menu"][k])
		b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
		H.rect(b,1095+k*49,31,47,44)
		_nav_ink(b)
		if k<=1:
			b.pressed.connect(choice_jump_requested.emit.bind(-1 if k==0 else 1))
			_choice_jumps.append(b)
		else:
			_menu = b
			b.pressed.connect(action_requested.emit.bind("快捷菜单"))
	_return = _action(_choice_jump_layer,"退出回想")
	_return.name = "EndReplay"
	_return.text = "退出回想"
	_return.icon = Feather.icon("back")
	_return.add_theme_constant_override("h_separation",12)
	H.font(_return,21,H.DEEP)
	H.rect(_return,1061,31,130,44)
	_nav_ink(_return)
	_return.pressed.connect(action_requested.emit.bind("退出回想"))
	_return.hide()

func _nav_ink(b:Button) -> void:
	b.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	for state in ["normal","hover","pressed","hover_pressed","disabled","focus"]:
		var ink := H.DEEP
		if state=="disabled":
			ink = Color("#8aa0b4")
		elif state in ["hover","focus"]:
			ink = H.RED
		elif state in ["pressed","hover_pressed"]:
			ink = Color("#802639")
		if state=="focus":
			b.add_theme_stylebox_override(state,StyleBoxEmpty.new())
		b.add_theme_color_override("icon_"+state+"_color",ink)
		b.add_theme_color_override("font_color" if state=="normal" else "font_"+state+"_color",ink)
	b.draw.connect(_nav_focus.bind(b))

func _nav_focus(b:Button) -> void:
	if b.has_focus() and not b.disabled:
		var center := Vector2(b.size.x*.5,b.size.y-6.)
		b.draw_colored_polygon(PackedVector2Array([center+Vector2(-4,0),center+Vector2(0,-2.5),center+Vector2(4,0),center+Vector2(0,2.5)]),H.RED)

func _chapter_layout(caption:String) -> void:
	# Bound the title before the opposite feather, including in recall.
	var face := _display.get_theme_font("font")
	var px := 22
	var width := ceilf(face.get_string_size(caption,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x)
	while width>445. and px>18:
		px -= 1
		width = ceilf(face.get_string_size(caption,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x)
	_display.add_theme_font_size_override("font_size",px)
	_display.text = caption
	_display.size.x = clampf(width+8.,161.,742.)
	_chapter_feather.size.x = (Feather.WIDTH+_display.size.x-161.)*Feather.SCALE

func set_context(title:String,replay:bool,annotation:String,voice:bool,fav:bool,kind:String) -> void:
	_replay_active = replay
	set_note(annotation)
	var caption := ("场景回想　／　" if replay else "")+title
	if _display.text!=caption:
		_chapter_layout(caption)
	_display.visible = not title.is_empty()
	_chapter_feather.visible = _display.visible
	_display.tooltip_text = title
	_buttons[0].disabled = not voice or kind!="line"
	_buttons[1].disabled = not fav or kind!="line"
	_buttons[2].disabled = kind!="line"
	_buttons[3].disabled = kind!="line"
	for jump in _choice_jumps:
		jump.visible = not replay
	_buttons[5].disabled = replay
	_return.visible = replay

func set_note(annotation:String) -> void:
	_hint = annotation
	_buttons[11].visible = not annotation.is_empty()
	for j in 2:
		_buttons[j].position.x = (1019 if _buttons[11].visible else 1056)+j*37
	_buttons[11].tooltip_text = "查看注释" if not annotation.is_empty() else ""

func set_choice_jump_enabled(previous: bool,next: bool,shown:bool,can_hide:bool=false) -> void:
	if not is_instance_valid(_choice_jump_layer):
		return
	_choice_jump_layer.visible = shown
	_hide_dialogue.disabled = not can_hide
	for k in _choice_jumps.size():
		_choice_jumps[k].visible = not _replay_active
		_choice_jumps[k].disabled = not (previous if k==0 else next)

func owns_choice_jump_focus(control:Control) -> bool:
	return is_instance_valid(_choice_jump_layer) and _choice_jump_layer.is_ancestor_of(control)

func nameplate(label:Label) -> void:
	_caption.visible = label.visible and not label.text.is_empty()
	_caption.position = label.position
	_caption.size = label.size
	_caption.pivot_offset = label.pivot_offset
	_caption.rotation = label.rotation

func set_selection(favorite:bool,mode:String) -> void:
	_favorite = favorite
	_mode = mode
	if is_instance_valid(_chip):
		_chip.text = mode+"中"
		_mode_icon.texture = H.icon("auto" if mode=="自动" else "skip",34)
		_chip.visible = not mode.is_empty()
		_chip.size.x = 121
	for i in _buttons.size():
		var active:bool = (i==1 and favorite) or _mode==ACTIONS[i]
		var ink := Color.WHITE if _night else Color("#375874" if i in [0,1,11] else "#325575")
		if active:
			ink = Color("#ffcbc6") if _night else (Color("#b44250") if i==1 else H.RED)
		var b := _buttons[i]
		for k in ["hover","focus","hover_pressed","pressed"]:
			var selected := (Color("#ffe8b8") if _night else Color("#b13e47")) if k!="focus" else ink
			b.add_theme_color_override("icon_"+k+"_color",selected)
			b.add_theme_color_override("font_"+k+"_color",selected)
		b.add_theme_color_override("icon_normal_color",ink)
		b.add_theme_color_override("font_color",ink)
		b.add_theme_color_override("font_disabled_color",Color(ink,.42))
		b.add_theme_color_override("icon_disabled_color",Color(ink,.42))
		var normal := H.box(Color.TRANSPARENT,ink,0,0)
		normal.border_width_bottom = 2 if active and i!=1 else 0
		b.add_theme_stylebox_override("normal",normal)
	_buttons[1].icon = H.icon("heart_filled" if favorite else "heart",21)
	_buttons[1].tooltip_text = "取消收藏" if favorite else "收藏本句"
	_buttons[1].accessibility_name = _buttons[1].tooltip_text
	_marker.add_theme_color_override("font_color",Color.WHITE if _night else H.MUTED)


