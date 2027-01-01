extends Control
## Preview reads the same signed opening manuscript and note as the player.
## It owns no session, save cursor, gallery flags or story audio.
const H := preload("res://formal/ui/h12.gd")
const Bindings := preload("res://system/bindings.gd")
const Sheet := preload("res://system/sheet.gd")
const Pages := preload("res://dialogue/h12_pages.gd")
const Actions := preload("res://dialogue/dialogue_controls.gd")
const Format := preload("res://formal/script_text_format.gd")
const Note := preload("res://formal/ui/h12_reading_note.gd")
const Notes := preload("res://formal/ui/h12_notes.gd")
const REFS := [17,13,15,19,21,23,25,27]
var settings
var note_only := false
var sheet
var backdrop: TextureRect
var portrait: TextureRect
var stage: Control
var paper: ShaderMaterial
var controls
var _mode := ""
var _clock := 0.0
var _visited := {}
var _replay_button: Button
var speaker: Label
var paragraph: RichTextLabel
var pages
var bubble
var icon: Button
var hint: Label
var toggle: Button
var line_index := 0
var alternate := false
var short_note := false
var _typing: Tween

func mount(prefs: Control,page: Control,notes: bool) -> void:
	settings = prefs
	note_only = notes
	name = "NotePreview" if notes else "ReadingPreview"
	page.add_child(self)
	clip_contents = true
	H.rect(self,303,184 if notes else 171,928,187 if notes else 335)
	_build()

func _action(parent: Control,words: String,rect: Rect2,callable: Callable,art: String = "",kind := "normal") -> Button:
	var b := Button.new()
	parent.add_child(b)
	b.text = words
	H.button(b,kind,17)
	if not art.is_empty(): b.icon = H.icon(art,17)
	b.position = rect.position
	b.size = rect.size
	b.pressed.connect(callable)
	return b

func _build() -> void:
	backdrop = H.pic(self,null,Rect2(Vector2.ZERO,size))
	backdrop.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	portrait = H.pic(self,null,Rect2(Vector2.ZERO,size))
	portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	stage = Control.new()
	stage.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(stage)
	stage.size = Vector2(1280,960)
	if note_only:
		var veil := ColorRect.new()
		add_child(veil)
		veil.color = Color("#f6fbffba")
		veil.size = size
		veil.mouse_filter = MOUSE_FILTER_IGNORE
		move_child(veil,1)
		stage.position = Vector2(-316,-546)
		H.label(self,"气泡示例",Rect2(25,16,224,52),26)
		hint = H.label(self,"",Rect2(25,63,438,40),17,H.MUTED,"sans")
		toggle = _action(self,"",Rect2(25,114,186,38),_switch_note,"swap")
		_replay_button = _action(self,"重播气泡",Rect2(222,114,145,38),_replay,"start")
	else:
		if sheet==null:
			stage.scale = Vector2.ONE*size.x/1280.0
			stage.position.y = size.y-stage.scale.y*960
		var bar := Control.new()
		bar.mouse_filter = MOUSE_FILTER_IGNORE
		stage.add_child(bar)
		H.rect(bar,0,709.*8./9.,1280,371.*8./9.)
		var ink := ColorRect.new()
		bar.add_child(ink)
		ink.mouse_filter = MOUSE_FILTER_IGNORE
		ink.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
		paper = ShaderMaterial.new()
		paper.shader = preload("res://r40/reading/reader.gdshader")
		ink.material = paper
		speaker = H.label(bar,"",Rect2(131.*8./9.,66.*8./9.,0,38),28)
		speaker.add_theme_font_override("font",H.tracked(H.hui(),3))
		speaker.add_theme_constant_override("outline_size",2)
		paragraph = RichTextLabel.new()
		bar.add_child(paragraph)
		paragraph.position = Vector2(106.*8./9.,130.*8./9.)
		paragraph.mouse_filter = MOUSE_FILTER_IGNORE
		controls = Actions.new()
		bar.add_child(controls)
		controls.mount_choice_jumps(stage)
		controls.action_requested.connect(_tool)
		controls.hide_dialogue_requested.connect(_hide_text)
		controls._menu.tooltip_text = "返回设置"
		controls._menu.accessibility_name = "返回设置"
		pages = Pages.new()
		pages.attach(paragraph,controls._marker)
		var full := sheet!=null
		var swap := _action(stage if full else self,"更换场景",Rect2(1013 if full else 15,35 if full else 14,139,40),_scene,"swap","dark")
		swap.name = "SwapBackdrop"
		if not full:
			_action(self,"全屏试读",Rect2(164,14,148,40),trial,"start","dark")
		icon = controls._buttons[11]
	bubble = Note.new()
	bubble.attach(stage)
	bubble.detail_requested.connect(_detail)
	if note_only:
		icon = _action(stage,"",Rect2(1158,689,47,42),_replay,"info","dark")
		icon.tooltip_text = "查看注释"

func _scene() -> void:
	alternate = not alternate
	refresh()

func _text() -> String:
	var note: String = Notes.NOTES[Notes.BOKU]
	if note_only and short_note:
		note = note.get_slice("。",0)+"。"
	return note

func _switch_note() -> void:
	short_note = not short_note
	refresh()

func _replay() -> void:
	if icon.visible:
		bubble.present(_text(),true)

func _detail(_note: String) -> void:
	if sheet!=null:
		_replay()
		return
	var prompt = Sheet.create(settings,"注释",_text(),"",Callable(),370,"")
	prompt.cancel.text = "返回"

func _advance(direction: int) -> void:
	_clock = 0.
	if not stage.visible:
		_hide_text()
		return
	if direction>0 and paragraph.visible_characters>=0:
		if _typing: _typing.kill()
		paragraph.visible_characters = -1
		return
	if direction>0 and pages.turn_readable():
		_type()
		return
	if direction>0: _visited[line_index]=true
	if direction<0 and pages.cursor()>0:
		pages.begin(pages.body,pages.cursor()-1)
		_type()
		return
	line_index = posmod(line_index+direction,REFS.size())
	if line_index==0: _mode=""
	refresh()
	_type()

func _type() -> void:
	if _typing: _typing.kill()
	var speed: float = settings._values.text_speed
	if speed>=1 or settings._values.reduce_motion or paragraph.text.is_empty() or _mode=="快进": return
	paragraph.visible_characters = 0
	_typing = create_tween()
	_typing.tween_property(paragraph,"visible_characters",paragraph.text.length(),paragraph.text.length()*lerpf(.08,.009,speed))
	_typing.tween_callback(func() -> void: paragraph.visible_characters = -1)

func refresh() -> void:
	var prefs: Dictionary = settings._values
	var reference := {"source":"OT","scene":"s01_01a.sob","step":"line-%d"%REFS[line_index]}
	var allowed: bool = settings.hub != null and not settings.hub.host.age_reference_locked(reference)
	if note_only or alternate:
		backdrop.texture = H.twin()
		portrait.hide()
	elif ResourceLoader.exists("res://system/sample/bg13a.jpg"):
		backdrop.texture = load("res://system/sample/bg13a.jpg")
		if ResourceLoader.exists("res://system/sample/asu01.png"):
			portrait.texture = load("res://system/sample/asu01.png")
			portrait.show()
			H.rect(portrait,0,-22,size.x,size.y*1.48)
	var light := float(prefs.brightness)
	backdrop.modulate = Color(light,light,light)
	portrait.modulate = backdrop.modulate
	var body: Dictionary = Format.current_line(reference) if allowed else {}
	var has_note: bool = not body.is_empty() and line_index == 0 and prefs.dialogue_notes
	icon.visible = has_note
	bubble.configure(prefs)
	bubble.present(_text() if has_note else "")
	if note_only:
		_replay_button.disabled = not has_note
		toggle.text = "切换至多页示例" if short_note else "切换至单页示例"
		hint.text = "注释已关闭" if not has_note else "点击右侧图标查看注释" if prefs.note_mode=="仅图标" else ("单页 · 停留 %s 秒" % prefs.note_duration if short_note else "多页 · 每 %s 秒翻页" % prefs.note_interval)
		return
	if _typing: _typing.kill()
	var tint := Color({"夜蓝":"#071022","雾蓝":"#113b56","月白":"#ecf7ff","信纸":"#fff8e3"}[prefs.dialogue_color])
	tint.a = maxf(0.79 if prefs.high_contrast else 0,1.0-prefs.dialogue_transparency)
	paper.set_shader_parameter("stock",tint)
	var night: bool = prefs.dialogue_color in ["夜蓝","雾蓝"]
	speaker.text = str(body.get("speaker",""))
	speaker.size = Vector2(0,38)
	speaker.visible = prefs.show_name and not speaker.text.is_empty()
	speaker.add_theme_color_override("font_color",Color("#daf2ff") if night else H.INK)
	speaker.add_theme_color_override("font_outline_color",Color("#06142d96" if night else "#ffffff9c"))
	controls._night = night
	controls.configure(prefs)
	controls.nameplate(speaker)
	controls.set_context(str(Format.chapter("OT:s01_01a.sob").get("title","")) if allowed else "",false,_text() if has_note else "",false,false,"line")
	controls.set_selection(false,_mode)
	controls.set_choice_jump_enabled(false,false,true,true)
	controls._read.visible = _visited.has(line_index) and prefs.show_read
	# No playing session, voice or reached choice belongs to this trial.
	for i in [0,1,4,5,6,7,10]:
		controls._buttons[i].disabled = true
		controls._buttons[i].tooltip_text = "试读中不可用"
	pages.style(prefs,_visited.has(line_index))
	var words := "当前无法试读这段内容。"
	if not body.is_empty():
		words = Format.visible_text("OT",body.text,body.speaker,"OT:s01_01a.sob",reference.step)
	pages.begin(words)

func trial(show_chapter := false) -> void:
	var overlay = Sheet.create(settings,"","","",Callable(),960.0)
	var full = get_script().new()
	full.name = "Trial"
	full.sheet = overlay
	full.settings = settings
	full.alternate = alternate
	full.line_index = line_index
	overlay.card.add_child(full)
	H.rect(full,0,0,1280,960)
	full._build()
	full.refresh()
	if not show_chapter: full._type()
	overlay.on_event = full._event
	overlay.tree_exiting.connect(full.stop)

func _tool(action: String) -> void:
	match action:
		"注释": _replay()
		"下一句": _advance(1)
		"隐藏": _hide_text()
		"自动","快进":
			_mode = "" if _mode==action else action
			_clock = 0
			controls.set_selection(false,_mode)
			if _mode=="快进" and paragraph.visible_characters>=0:
				_advance(1)
		"角色语音":
			if sheet!=null: _close()
			settings._activate(4)
			settings._tabs[4].grab_focus()
		"快捷菜单","设置":
			if sheet!=null: _close()
			else: settings._tabs[1].grab_focus()

func _hide_text() -> void:
	stage.visible = not stage.visible
	bubble.expose(stage.visible)
	if _typing and _typing.is_valid():
		if stage.visible: _typing.play()
		else: _typing.pause()

func _process(delta: float) -> void:
	if _mode.is_empty() or not is_visible_in_tree() or not stage.visible or paragraph.visible_characters>=0 or not get_window().has_focus():
		return
	var prefs: Dictionary = settings._values
	_clock += minf(.15,delta)
	var delay: float = maxf(.1,.7-prefs.skip_speed*.6) if _mode=="快进" else prefs.auto_delay+(paragraph.text.length()*.02 if prefs.auto_length else 0.)
	if _clock>=delay: _advance(1)

func _input(event: InputEvent) -> void:
	if sheet==null or not is_visible_in_tree(): return
	if event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_RIGHT and settings._values.right_click=="隐藏对话框":
		get_viewport().set_input_as_handled()
		if event.pressed: _hide_text()

func _event(event: InputEvent) -> bool:
	if not event.is_pressed() or event.is_echo() or event.is_canceled(): return false
	if event is InputEventMouseButton:
		if event.button_index==MOUSE_BUTTON_MIDDLE:
			_tool("隐藏" if settings._values.middle_click=="隐藏对话框" else settings._values.middle_click)
		elif event.button_index==MOUSE_BUTTON_WHEEL_DOWN and settings._values.wheel_down_advance: _advance(1)
		else: return false
		return true
	if (event is InputEventKey or event is InputEventJoypadButton) and not Bindings.shortcut_event(event):
		return false
	if event.is_action_pressed("ui_accept") and get_viewport().gui_get_focus_owner()==null:
		_advance(1)
		return true
	if event is InputEventKey or event is InputEventJoypadButton:
		var keyboard := event is InputEventKey
		var code: int = event.keycode if keyboard else event.button_index
		var bindings: Array = settings._values.bindings["keyboard" if keyboard else "gamepad"]
		var index := bindings.find(code)
		match index:
			0:
				if event.is_action_pressed("ui_accept"): return false
				_advance(1)
			1: _hide_text()
			2: _tool("自动")
			4: _tool("快进")
			13,18: _close()
			14: _advance(-1)
			15: _advance(1)
			_:
				if keyboard and code==KEY_N: _replay()
				else: return false
		return true
	return false

func _gui_input(event: InputEvent) -> void:
	if not note_only and event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_LEFT and event.pressed:
		accept_event()
		if sheet==null and stage.visible: trial()
		else: _advance(1)

func _close() -> void:
	stop()
	sheet.dismiss()

func stop() -> void:
	if _typing: _typing.kill()
	_mode = ""
	_clock = 0
	if stage!=null:
		stage.show()
		if is_instance_valid(bubble): bubble.expose(true)
	if is_instance_valid(bubble): bubble.retire()
