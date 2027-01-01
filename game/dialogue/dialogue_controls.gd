extends Control
signal hover_requested
signal down_requested
signal action_requested(action:String)
signal choice_jump_requested(direction:int)
signal hide_dialogue_requested
const H := preload("res://formal/ui/h12.gd")
const ACTIONS := ["重听","收藏","自动","快进","日志","存档","读档","流程图","设置","隐藏","标题","注释"]
const ICONS := ["sound","heart","auto","skip","log","save","load","map","settings","hide","home","info"]
const STRIP := [4,2,3,5,6,7,8,9,10]
const XS := [83.,188.,294.,710.,815.,921.,1051.,1156.,1262.]
const K := 8./9.
var _buttons:Array[Button] = []
var _choice_jumps:Array[Button] = []
var _choice_jump_layer:Control
var _hide_dialogue:Button
var _favorite := false
var _mode := ""
var _display:Label
var _chip:Label
var _mode_icon:TextureRect
var _menu:Button
var _return:Button
var _night := true
var _button_styles:Dictionary={}
var _marker_tone:=-1
var _hint := ""
var _caption:Button
var _marker:Label
var _replay_active := false
@onready var _chapter:=Control.new()
var _ordinal:Label
var _title_key:=""
var _timer:=0.
var _duration:=7.
var _chapter_hover:=true
var _toolbar_mode:="常驻"
var _strip_shown:=true
var _cue:Button
var _shadow:TextureRect
var _hover_alpha:=0.
var _new_scene:=""
var _read:Label

func _ready() -> void:
	H.rect(self,0,0,1280,371.*K)
	mouse_filter = MOUSE_FILTER_IGNORE
	for i in ACTIONS.size():
		var b := _action(self,ACTIONS[i])
		b.name = "Action%d"%i
		b.pressed.connect(_emit_action.bind(i))
		_buttons.append(b)
		b.icon=H.icon(ICONS[i],20 if i in [0,1,11] else 17)
		if i in [0,1,11]:
			b.icon_alignment=HORIZONTAL_ALIGNMENT_CENTER
			H.rect(b,1315.*K,65.*K,42.*K,40.*K)
		else:
			b.text="历史" if i==4 else ACTIONS[i]
			H.rect(b,XS[STRIP.find(i)]*K,317.*K,(120. if i==7 else 96.)*K,43.*K)
			if i!=4:b.draw.connect(_divider.bind(b))
	_hide_dialogue=_buttons[9]
	_caption=_action(self,"角色语音设置")
	_caption.name="SpeakerSettings"
	_caption.pressed.connect(action_requested.emit.bind("角色语音"))
	_caption.draw.connect(_name_decoration)
	_marker=H.label(self,"",Rect2(1166,192,96,24),16,Color.WHITE,"roman",HORIZONTAL_ALIGNMENT_CENTER)
	_marker.name="Pages"
	_shadowed(_marker,1)
	_cue=_action(self,"下一句")
	_cue.name="Advance"
	_cue.icon=H.icon("down",21)
	_cue.icon_alignment=HORIZONTAL_ALIGNMENT_CENTER
	H.rect(_cue,1344.*K,246.*K,45.*K,34.*K)
	_cue.pressed.connect(action_requested.emit.bind("下一句"))
	_read=H.label(self,"已读",Rect2(1171,244,87,24),15,Color("#bbe8fc"),"sans",HORIZONTAL_ALIGNMENT_CENTER)
	_shadowed(_read,1)
	_read.hide()
	set_note("")

func configure(values:Dictionary) -> void:
	_button_styles.clear()
	_marker_tone=-1
	_duration = float(values.get("chapter_duration",7))
	_chapter_hover=values.get("chapter_hover",true)
	_toolbar_mode=values.get("toolbar_mode","常驻")
	_update_strip()

func _shadowed(view:Control,edge:int) -> void:
	view.add_theme_color_override("font_outline_color",Color("#04182c91"))
	view.add_theme_constant_override("outline_size",edge)
	view.add_theme_color_override("font_shadow_color",Color("#030e26d9"))
	view.add_theme_constant_override("shadow_offset_x",0)
	view.add_theme_constant_override("shadow_offset_y",1)
	view.add_theme_constant_override("shadow_outline_size",3)

func _divider(b:Button) -> void:
	b.draw_line(Vector2(-4,12),Vector2(-4,26),Color("#ddf6ff50" if _night else "#19496864"))

func _name_decoration() -> void:
	var half:=_caption.size.y*.5
	var line:=Color("#a8e0ff" if _night else "#286796")
	_caption.draw_line(Vector2(-16,half-12),Vector2(-16,half+12),line,3.,true)
	var x:=_caption.size.x+14.
	for n in 180:
		_caption.draw_line(Vector2(x+n,half),Vector2(x+n+1,half),Color(line,(1.-n/180.)*.68))

func _action(parent:Control,action:String) -> Button:
	var b:=Button.new()
	parent.add_child(b)
	H.button(b,"flat",20)
	b.add_theme_font_override("font",H.tracked(H.hui(),1))
	b.add_theme_constant_override("h_separation",7)
	b.add_theme_constant_override("outline_size",2)
	b.add_theme_color_override("font_outline_color",Color("#06152fa3"))
	for state in ["normal","hover","pressed","hover_pressed","disabled","focus"]:
		var style:=H.box(Color.TRANSPARENT,Color("#bce8ff94"),1 if state=="focus" else 0,3)
		if state in ["pressed","hover_pressed"]:style.content_margin_top=3
		b.add_theme_stylebox_override(state,style)
	b.tooltip_text=action
	b.accessibility_name=action
	b.mouse_entered.connect(hover_requested.emit)
	b.button_down.connect(down_requested.emit)
	return b

func _emit_action(index:int) -> void:
	if index==9:hide_dialogue_requested.emit()
	else:action_requested.emit(ACTIONS[index])

func mount_choice_jumps(host:Control) -> void:
	_choice_jump_layer=Control.new()
	_choice_jump_layer.name="ChoiceJumps"
	_choice_jump_layer.mouse_filter=MOUSE_FILTER_IGNORE
	host.add_child(_choice_jump_layer)
	if host.has_node("Sidebar"):
		host.move_child(_choice_jump_layer,host.get_node("Sidebar").get_index())
	_choice_jump_layer.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_choice_jump_layer.hide()
	_choice_jump_layer.add_child(_chapter)
	_chapter.name="ChapterCaption"
	_chapter.mouse_filter=MOUSE_FILTER_IGNORE
	H.rect(_chapter,39,32,868,67)
	var plume:=H.svg(H.V.CHAPTER_FEATHER,120,174,"0 0 60 87")
	H.pic(_chapter,plume,Rect2(1,2,44,64),Color("#00132fb3"))
	H.pic(_chapter,plume,Rect2(0,0,44,64),Color("#e7f7ff"))
	_ordinal=H.label(_chapter,"",Rect2(53,0,0,21),18,Color("#e3f6ff"),"hui",HORIZONTAL_ALIGNMENT_LEFT,3)
	_shadowed(_ordinal,1)
	_ordinal.draw.connect(func() -> void:
		var x:=_ordinal.size.x+8.
		for n in 82: _ordinal.draw_line(Vector2(x+n,11),Vector2(x+n+1,11),Color(1.,1.,1.,.86*(1.-n/82.))))
	_display=H.label(_chapter,"",Rect2(52,23,783,40),28,Color.WHITE,"hui",HORIZONTAL_ALIGNMENT_LEFT,3)
	_display.name="Chapter"
	_shadowed(_display,2)
	_display.clip_text=true
	_display.text_overrun_behavior=TextServer.OVERRUN_TRIM_ELLIPSIS
	_chip=H.label(_choice_jump_layer,"",Rect2(91,109,176,41),18,Color.WHITE,"sans",HORIZONTAL_ALIGNMENT_LEFT,1)
	_chip.name="Mode"
	_shadowed(_chip,2)
	_mode_icon=H.pic(_chip,null,Rect2(-25,12,17,17))
	_chip.hide()
	for k in 2:
		var b:=_action(_choice_jump_layer,"回到上一个已达选项" if k==0 else "前往下一个已达选项")
		b.name="PreviousChoice" if k==0 else "NextChoice"
		b.text="上一选项" if k==0 else "下一选项"
		b.icon=H.icon("seek_prev" if k==0 else "seek_next",18)
		b.icon_alignment=HORIZONTAL_ALIGNMENT_LEFT if k==0 else HORIZONTAL_ALIGNMENT_RIGHT
		H.rect(b,(399. if k==0 else 555.)*K,1026.*K,145.*K,43.*K)
		b.pressed.connect(_request_jump.bind(-1 if k==0 else 1))
		b.draw.connect(_divider.bind(b))
		_choice_jumps.append(b)
	# Jump buttons share the menu layer but belong to the dialogue toolbar.
	# Action holds may keep the menu visible without refreshing jump permissions.
	visibility_changed.connect(_sync_jump_visibility)
	_sync_jump_visibility()
	_menu=_action(_choice_jump_layer,"快捷菜单")
	_menu.name="QuickMenu"
	_menu.icon=H.icon("menu",35)
	_menu.icon_alignment=HORIZONTAL_ALIGNMENT_CENTER
	H.rect(_menu,1334.*K,29.*K,72.*K,66.*K)
	_menu.pressed.connect(action_requested.emit.bind("快捷菜单"))
	_shadow=H.pic(_menu,_menu.icon,Rect2(15,14,35,35),Color("#021d3899"))
	_shadow.show_behind_parent=true
	_return=_action(_choice_jump_layer,"返回场景回想")
	_return.name="EndReplay"
	_return.icon=H.icon("back",31)
	_return.icon_alignment=HORIZONTAL_ALIGNMENT_CENTER
	H.rect(_return,1334.*K,29.*K,72.*K,66.*K)
	_return.pressed.connect(action_requested.emit.bind("退出回想"))
	_return.hide()
	H.Frame.watch(_choice_jump_layer, _layout_chapter)
	set_selection(_favorite,_mode)

func _layout_chapter() -> void:
	# Move only the corner controls. The choice buttons below still share
	# the authored dialogue toolbar and its keyboard navigation order.
	var box := H.Frame.bounds(_choice_jump_layer)
	_chapter.position.x = box.position.x + 39.0
	_chip.position.x = box.position.x + 91.0
	_menu.position.x = box.end.x - 106.0 * K
	_return.position.x = _menu.position.x

func _request_jump(direction:int) -> void:
	action_requested.emit("上一选项" if direction<0 else "下一选项")

func _update_strip() -> void:
	var active:=_toolbar_mode=="常驻" or (_toolbar_mode=="悬停" and get_local_mouse_position().y>265.)
	if active==_strip_shown:return
	_strip_shown=active
	for i in STRIP:_buttons[i].visible=active
	_sync_jump_visibility()

func _sync_jump_visibility() -> void:
	var shown:=_strip_shown and is_visible_in_tree()
	for b in _choice_jumps:b.visible=shown

func _process(delta:float) -> void:
	if not is_instance_valid(_choice_jump_layer):return
	if _toolbar_mode=="悬停":_update_strip()
	if not _choice_jump_layer.is_visible_in_tree():return
	_timer+=delta
	var pt:=_choice_jump_layer.get_local_mouse_position()
	var hover:=_chapter_hover and Rect2(_chapter.position.x-39.0,0,480,115).has_point(pt)
	_hover_alpha=move_toward(_hover_alpha,1. if hover else 0.,delta*4.)
	var base:=minf(smoothstep(0.,.5,_timer),smoothstep(0.,.6,_duration-_timer))
	if H.reduced:base=1. if hover or _timer<_duration else 0.
	_chapter.modulate.a=maxf(_hover_alpha,base)
	_chapter.visible=_chapter.modulate.a>0. and not _title_key.is_empty()

func set_context(title:String,replay:bool,annotation:String,voice:bool,fav:bool,kind:String) -> void:
	_replay_active=replay
	set_note(annotation)
	var identity:=JSON.stringify([_new_scene,title,replay])
	if _title_key!=identity:
		_timer=0.
		_title_key=identity
		_chapter.modulate.a=0.
		var parts:=title.split("　／　",true,1)
		_ordinal.text="场景回想" if replay else ("第 "+parts[0]+" 章" if parts.size()==2 else "章节")
		_ordinal.size.x=0.
		_display.text=parts[-1]
		_display.tooltip_text=title
	_buttons[0].disabled=not voice or kind!="line"
	_buttons[1].disabled=not fav or kind!="line"
	_buttons[2].disabled=kind!="line"
	_buttons[3].disabled=kind!="line"
	_buttons[5].disabled=replay
	_return.visible=replay
	_menu.visible=not replay
	_cue.visible=kind=="line"
	for i in [1,4,5,6,7]:
		_buttons[i].tooltip_text="回想中不可用" if replay else ("取消收藏" if i==1 and _favorite else ACTIONS[i])
	for k in _choice_jumps.size():
		_choice_jumps[k].tooltip_text="回想中不可用" if replay else ("回到上一个已达选项" if k==0 else "前往下一个已达选项")

func set_note(annotation:String) -> void:
	_hint=annotation
	_buttons[11].visible=not annotation.is_empty()
	for j in 2:
		_buttons[j].position.x=((1223. if _buttons[11].visible else 1269.)+j*46.)*K

func set_choice_jump_enabled(previous:bool,next:bool,shown:bool,can_hide:bool=false) -> void:
	if not is_instance_valid(_choice_jump_layer):return
	_choice_jump_layer.visible=shown
	_hide_dialogue.disabled=not can_hide
	for k in _choice_jumps.size():
		_choice_jumps[k].disabled=_replay_active or not (previous if k==0 else next)

func owns_choice_jump_focus(control:Control) -> bool:
	return is_instance_valid(_choice_jump_layer) and _choice_jump_layer.is_ancestor_of(control)

func nameplate(label:Label) -> void:
	_caption.visible=label.visible and not label.text.is_empty()
	_caption.position=label.position
	_caption.size=label.size
	_caption.queue_redraw()

func set_selection(favorite:bool,mode:String) -> void:
	_favorite=favorite
	_mode=mode
	if is_instance_valid(_chip):
		_chip.text="自动阅读" if mode=="自动" else "快进中"
		_mode_icon.texture=H.icon("auto" if mode=="自动" else "skip",34)
		_chip.visible=not mode.is_empty()
	var all:Array[Button]=_buttons.duplicate()
	all.append_array(_choice_jumps)
	all.append(_cue)
	if _menu:all.append_array([_menu,_return])
	for b in all:
		var active:bool=(b==_buttons[1] and favorite) or (not mode.is_empty() and b.text==mode)
		var dark:=_night or b==_menu or b==_return
		# State changes include every source action and automatic wait.
		# The visual properties depend only on these three bits. A fresh
		# button, a palette change or a configuration refresh reapplies all.
		var style:=int(active)+2*int(dark)+4*int(b.text.is_empty())
		var id:=b.get_instance_id()
		if _button_styles.get(id,-1)==style:continue
		_button_styles[id]=style
		b.begin_bulk_theme_override()
		var ink:=Color.WHITE if dark else H.INK
		var accent:=Color("#adeaff") if dark else H.RED
		if active:ink=accent
		for k in ["hover","focus","hover_pressed","pressed"]:
			b.add_theme_color_override("icon_"+k+"_color",ink)
			b.add_theme_color_override("font_"+k+"_color",accent)
		b.add_theme_color_override("icon_normal_color",accent if not b.text.is_empty() else ink)
		b.add_theme_color_override("font_color",ink)
		b.add_theme_color_override("font_disabled_color",Color(ink,.46))
		b.add_theme_color_override("icon_disabled_color",Color(ink,.46))
		b.add_theme_color_override("font_outline_color",Color("#06152fa3" if dark else "#f8fcffa3"))
		var normal:=H.box(Color.TRANSPARENT,ink,0,0)
		normal.border_width_bottom=2 if active and b!=_buttons[1] else 0
		b.add_theme_stylebox_override("normal",normal)
		b.end_bulk_theme_override()
	_buttons[1].icon=H.icon("heart_filled" if favorite else "heart",20)
	_buttons[1].tooltip_text="取消收藏" if favorite else "收藏本句"
	_buttons[1].accessibility_name=_buttons[1].tooltip_text
	if _marker_tone!=int(_night):
		_marker_tone=int(_night)
		_marker.add_theme_color_override("font_color",Color.WHITE if _night else H.MUTED)
