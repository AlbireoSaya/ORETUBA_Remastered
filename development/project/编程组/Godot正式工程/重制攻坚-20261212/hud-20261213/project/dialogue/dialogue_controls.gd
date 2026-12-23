extends Control
signal hover_requested
signal down_requested
signal action_requested(action:String)
signal choice_jump_requested(direction:int)
signal hide_dialogue_requested

const H := preload("res://formal/ui/h12.gd")
const ACTIONS := ["重听","收藏","自动","快进","日志","存档","读档","流程图","设置","隐藏","标题","注释"]
const HUD_BLUE := Color("#132943c9")
const HUD_GOLD := Color("#ffe7ad")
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
var _tools:Control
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
	# Keep the r12 face, spacing and number/title string. The warm outline
	# rounds the existing strokes without changing advances or fallback fonts.
	_display = H.label(_choice_jump_layer,"",Rect2(38,31,0,44),16,Color("#fffefa"),"sans",HORIZONTAL_ALIGNMENT_LEFT,3)
	_display.name = "Chapter"
	_display.add_theme_constant_override("outline_size",1)
	_display.add_theme_color_override("font_outline_color",Color("#fffcf6a6"))
	var chapter := H.box(HUD_BLUE,Color("#fff1d779"),1,13,4)
	chapter.corner_detail = 12
	chapter.content_margin_left = 35
	chapter.content_margin_right = 21
	_display.add_theme_stylebox_override("normal",chapter)
	_display.clip_text = true
	_display.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	var diamond := Control.new()
	diamond.name = "Diamond"
	diamond.mouse_filter = MOUSE_FILTER_IGNORE
	_display.add_child(diamond)
	H.rect(diamond,15,17,10,10)
	diamond.draw.connect(_diamond.bind(diamond,Vector2(5,5),4.5))
	_chip = H.label(_choice_jump_layer,"",Rect2(38,89,121,41),17,Color.WHITE,"sans",HORIZONTAL_ALIGNMENT_LEFT,3)
	_chip.name = "Mode"
	var mode_bg := H.box(Color("#a53441d9"),Color.TRANSPARENT,0,0)
	mode_bg.content_margin_left = 45
	mode_bg.content_margin_right = 16
	_chip.add_theme_stylebox_override("normal",mode_bg)
	_mode_icon = H.pic(_chip,null,Rect2(16,12,17,17))
	_chip.hide()
	_tools = Control.new()
	_tools.name = "ToolStrip"
	_tools.mouse_filter = MOUSE_FILTER_IGNORE
	_tools.draw.connect(_draw_links)
	_choice_jump_layer.add_child(_tools)
	H.rect(_tools,1067,31,173,44)
	for k in 3:
		var b := _action(_choice_jump_layer,["上一个已达选项","下一个已达选项","快捷菜单"][k])
		b.name = ["PreviousChoice","NextChoice","QuickMenu"][k]
		b.icon = H.icon(["left","right","menu"][k],26)
		b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
		H.rect(b,1067+k*63,31,47,44)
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
	_return.icon = H.icon("back",20)
	_return.add_theme_constant_override("h_separation",12)
	H.font(_return,20,Color("#fffdf4"),"sans")
	H.rect(_return,1047,31,130,44)
	_nav_ink(_return)
	_return.pressed.connect(action_requested.emit.bind("退出回想"))
	_return.hide()

func _diamond(surface:Control,center:Vector2,radius:float) -> void:
	var x := Vector2(radius,0)
	var y := Vector2(0,radius)
	var points := PackedVector2Array([center-y,center+x,center+y,center-x,center-y])
	surface.draw_colored_polygon(points.slice(0,4),HUD_GOLD)
	surface.draw_polyline(points,HUD_GOLD,.75,true)

func _draw_links() -> void:
	# Draw only in the clear space between the rims. The links ignore input.
	var starts := [130.] if _replay_active else [47.,110.]
	for x:float in starts:
		_tools.draw_line(Vector2(x,22),Vector2(x+16.,22),Color("#e9dfcded"),1.4,true)

func _nav_ink(b:Button) -> void:
	# Keep the original 47 x 44 targets. A 1.5 px vertical extension makes
	# a 47 px circle, with the same cap radius on the wider replay button.
	for state in ["normal","hover","pressed","hover_pressed","disabled","focus"]:
		var ink := Color("#fffdf4")
		var rim := Color("#fff1d7b8")
		var fill := HUD_BLUE
		if state=="disabled":
			ink = Color("#d2e1ec88")
			rim = Color("#e8edf298")
		elif state=="focus":
			fill = Color.TRANSPARENT
			rim = HUD_GOLD
			ink = HUD_GOLD
		elif state=="hover":
			fill = Color("#a83d4cef")
			rim = HUD_GOLD
		elif state in ["pressed","hover_pressed"]:
			fill = Color("#802b3bf5")
			ink = HUD_GOLD
			rim = HUD_GOLD
		var surface := H.box(fill,rim,2 if state=="focus" else 1,24,0 if state=="focus" else 3)
		surface.corner_detail = 16
		surface.expand_margin_top = 1.5
		surface.expand_margin_bottom = 1.5
		if state=="focus":
			surface.draw_center = false
		elif state in ["pressed","hover_pressed"]:
			surface.content_margin_top = 4.
		b.add_theme_stylebox_override(state,surface)
		b.add_theme_color_override("icon_"+state+"_color",ink)
		b.add_theme_color_override("font_color" if state=="normal" else "font_"+state+"_color",ink)

func set_context(title:String,replay:bool,annotation:String,voice:bool,fav:bool,kind:String) -> void:
	if _replay_active!=replay:
		_tools.queue_redraw()
	_replay_active = replay
	set_note(annotation)
	_display.text = ("场景回想　／　" if replay else "")+title
	_display.size.x = minf(960.,61.+ceilf(_display.get_theme_font("font").get_string_size(_display.text,HORIZONTAL_ALIGNMENT_LEFT,-1,16).x))
	_display.visible = not title.is_empty()
	_display.tooltip_text = title
	_buttons[0].disabled = not voice or kind!="line"
	_buttons[1].disabled = not fav or kind!="line"
	_buttons[2].disabled = kind!="line"
	_buttons[3].disabled = kind!="line"
	for jump in _choice_jumps:
		jump.visible = not replay
	H.rect(_tools,1047 if replay else 1067,31,193 if replay else 173,44)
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


