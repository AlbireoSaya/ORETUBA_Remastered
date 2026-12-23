extends Control

signal closed
signal hover_requested
signal down_requested
signal setting_changed(key: String, value: Variant)
signal departure_confirmed(action: String)

const UI = preload("res://system/system_ui.gd")
const TITLE_SCENE := "res://title.tscn"
const DIALOGUE_SCENE := "res://dialogue/dialogue.tscn"
const SmoothScroll = preload("res://system/smooth_scroll.gd")
const FX = preload("res://formal/ui/interface_audio.gd")
const MotionSheet = preload("res://system/motion_sheet.gd")
const AudioSheet = preload("res://formal/ui/audio_sheet.gd")
const PREVIEW_BACKGROUND := "res://system/sample/bg13a.jpg"
const PREVIEW_SPEAKER := "res://system/sample/asu01.png"
var _samples: Array[TextureRect] = []
var _prior_volumes: Dictionary = {}
var _motion_list: Button
var _sound_list: Button
var _reset_page: Button
const H = preload("res://formal/ui/h12.gd")
const Sheet = preload("res://system/sheet.gd")
const Bindings = preload("res://system/bindings.gd")
const TABS := ["画面", "文本", "阅读", "声音", "角色语音", "鼠标", "快捷键", "存档与进度", "辅助功能"]
const ENGLISH := ["Display", "Typography", "Playback", "Sound", "Voices", "Mouse", "Controls", "Progress", "Accessibility"]
const ICONS := ["full", "book", "auto", "music", "sound", "locate", "keyboard", "save", "help"]
const PAGE_NAMES := ["DisplayScroll", "TextScroll", "ReadingScroll", "AudioScroll", "VoiceScroll", "MouseScroll", "KeysScroll", "ProgressScroll", "AccessibilityScroll"]
const OPTIONS := {
	"window_mode":["窗口","全屏","无边框"], "font_family":["汇文正楷","宋体","黑体"], "dialogue_color":["信纸","月白","夜蓝"],
	"right_click":["隐藏对话框","快捷菜单","打开设置"], "middle_click":["隐藏对话框","快进","自动"],
	"auto_save":["关闭","每章","选择前","章节和选择前"], "quick_count":[1,3,6,12], "frame_cap":[30,60,120,0],
	"text_outline":[0,1,2], "cursor_style":["系统","羽毛"],
}
const DEFAULT_GROUPS := [
	{"window_mode":"窗口","brightness":1.0,"vsync":true,"frame_cap":60},
	{"text_size":32,"font_family":"汇文正楷","line_spacing":15,"text_speed":0.65,"dialogue_transparency":0.04,
	"dialogue_color":"信纸","text_outline":0,"read_tint":false,"show_name":true,"dialogue_notes":true},
	{"auto_delay":3.5,"auto_length":true,"auto_voice":true,"resume_auto_after_choice":false,"resume_skip_after_choice":false,"skip_speed":0.8,"skip_read_only":false,"skip_seen_movies":false},
	{"master_volume":1.0,"ui_volume":1.0,"voice_volume":1.0,"music_volume":1.0,"movie_volume":1.0,"se_volume":1.0,"mute_unfocused":false},
	{},
	{"cursor_style":"系统","wheel_sensitivity":0.6,"wheel_up_log":true,"wheel_down_advance":true,"right_click":"隐藏对话框","middle_click":"隐藏对话框","auto_focus":true,"edge_menu":true},
	{},
	{"auto_save":"章节和选择前","quick_count":6,"thumbnail":true,"remember_page":true,"ask_overwrite":true,"ask_load":true,
	"ask_quick":true,"ask_title":true,"ask_quit":true},
	{"reduce_flash":false,"reduce_motion":false,"high_contrast":false,"show_tips":true,"highlight_voice":true}
]
var hub
var _groups: Array
var _heading_extra: Label
var _domain: Button
var _device := "keyboard"
var _binding_buttons: Array[Button] = []
var _device_tabs: Array[Button] = []
var _window_size: Button
var _sample_bg: ColorRect
var _sample_name: Label
var _sample_tween: Tween


const CHARACTERS := [
	["asuka", "渡来明日香"], ["miyako", "山科京"], ["hiyoko", "玉泉日和子"], ["naru", "凤鸣"],
	["ai", "香田亚衣"], ["kobato", "羽田小鸠"], ["misaki", "林田美咲"], ["", "未遇见"],
]
const READING_SAMPLES := [
	"「鹰志君，你看那扇橱窗。玻璃里面的雪，好像是往上飘的。」",
	"你看，湖面上的光跟着风向那边去了。",
	"城墙外那段路亮了，比刚才好走一些。",
]


const INK := Color("#213f60")
const NOTE := Color("#577085")
const LINE := Color("#b5c3c7")
const RED := Color("#ad3746")
const VOICE_ACTION_SIZE := Vector2(85, 33)
const VOICE_ACTION_ORIGIN := Vector2(246, 128)
const VOICE_ACTION_GAP := 8.0

@onready var _audition: AudioStreamPlayer = $Audition
@onready var _reader: Timer = $ReadingPreview

var _values: Dictionary = {}
var _pages: Array[ScrollContainer] = []
var _tabs: Array[Button] = []
var _sync: Array[Callable] = []
var _active := -1
var _headline: Label
var _subtitle: Label
var _picture: TextureRect
var _quote: Label
var _test_read: Button
var _preview_index := 0
var _audition_kind := ""
var _audition_character := ""
var _departure: ColorRect
var _departure_title: Label
var _departure_note: Label
var _departure_accept: Button
var _departure_cancel: Button
var _focus_before_departure: Control
var _departure_action := ""
var _departure_committed := false


func _init() -> void:
	_groups = DEFAULT_GROUPS.duplicate(true)
	_groups[6]["bindings"] = Bindings.defaults()
	for record in CHARACTERS:
		if not record[0].is_empty():
			_groups[4][_character_key("volume", record[1])] = 1.0
			_groups[4][_character_key("muted", record[1])] = false
	for group: Dictionary in _groups:
		_values.merge(group.duplicate(true))


func _ready() -> void:
	$Street.hide()
	_build_frame()
	_build_display(_new_page(0))
	_build_text(_new_page(1))
	_build_reading(_new_page(2))
	_build_audio(_new_page(3))
	_build_voice(_new_page(4))
	_build_mouse(_new_page(5))
	_build_keys(_new_page(6))
	_build_progress(_new_page(7))
	_build_access(_new_page(8))
	_build_departure()
	_reader.timeout.connect(_next_read)
	_refresh()
	_activate(0)


func open_settings(initial_tab: String = "画面") -> void:
	_load_preview()
	show()
	_activate(maxi(TABS.find("声音" if initial_tab == "音量" else initial_tab), 0))
	_refresh()
	H.fade_in(self)


func settings_snapshot() -> Dictionary:
	return _values.duplicate(true)


func apply_settings(values: Dictionary) -> void:
	for key: String in _values.keys():
		if not values.has(key):
			continue
		var incoming: Variant = values[key]
		var existing: Variant = _values[key]
		if existing is bool and incoming is bool:
			_values[key] = incoming
		elif key == "bindings" and Bindings.valid(incoming):
			_values[key] = incoming.duplicate(true)
		elif OPTIONS.has(key):
			if incoming in OPTIONS[key]:
				_values[key] = incoming
		elif incoming is float or incoming is int:
			_apply_numeric(key, existing, float(incoming))
	if is_node_ready():
		_refresh()


func close() -> void:
	if is_node_ready():
		_stop_activity()
		_reset_departure()
	if _active >= 0:
		_pages[_active].stop_scroll()
	hide()


func cancel() -> void:
	if not visible or _departure_committed:
		return
	if _departure.visible:
		cancel_departure()
		return
	close()
	closed.emit()


func cancel_departure() -> void:
	var previous := _focus_before_departure
	_reset_departure()
	if is_instance_valid(previous) and previous.is_visible_in_tree():
		previous.grab_focus()


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree():
		return
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		cancel()
	elif event is InputEventMouseButton and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		if _departure.visible:
			get_viewport().set_input_as_handled()
			return
		var scroll := _pages[_active]
		var point: Vector2 = scroll.get_global_transform_with_canvas().affine_inverse() * event.position
		if not Rect2(Vector2.ZERO, scroll.size).has_point(point):
			get_viewport().set_input_as_handled()


func _build_frame() -> void:
	H.paper(self)
	var help := func() -> void:
		if hub != null:
			hub.help_page("prefs")
	H.heading(self, "系统设置", "Configuration", help, cancel)
	_domain = _button(self,"我的进度",Rect2(674,48,185,48),"tab")
	_domain.icon = H.icon("swap",19)
	_domain.alignment = HORIZONTAL_ALIGNMENT_LEFT
	H.font(_domain,19,H.MUTED)
	_domain.pressed.connect(_activate.bind(7))
	_headline = _label(self,"",Rect2(335,134,201,61),32)
	_subtitle = _label(self,"",Rect2(548,143,365,51),20,RED)
	_subtitle.add_theme_font_override("font",H.roman())
	_rule(self,Rect2(302,149,1,687),LINE)
	_rule(self,Rect2(333,194,877,1),LINE)
	for i in TABS.size():
		var b := _button(self,TABS[i],Rect2(49,154+i*63,227,57),"tab")
		b.name = "Nav%d" % i
		b.icon = H.icon(ICONS[i],22)
		UI.nav(b)
		b.set_meta("ui_tone","settings_tab")
		b.set_meta("ui_no_hover",true)
		b.add_theme_font_size_override("font_size",24)
		b.toggle_mode = true
		b.pressed.connect(_activate.bind(i))
		_tabs.append(b)
	_rule(self,Rect2(49,716,227,1),LINE)
	var title := _button(self,"回到标题画面",Rect2(49,764,227,40),"back")
	title.name = "ReturnToTitle"
	title.icon = H.icon("home")
	title.pressed.connect(_ask_departure.bind("title"))
	var quit_button := _button(self,"退出游戏",Rect2(49,805,227,40),"back")
	quit_button.name = "QuitGame"
	quit_button.icon = H.icon("exit")
	for action in [title,quit_button]:
		action.alignment = HORIZONTAL_ALIGNMENT_LEFT
		action.add_theme_constant_override("h_separation",15)
	H.font(quit_button,22,H.RED)
	quit_button.add_theme_color_override("icon_normal_color",H.RED)
	quit_button.pressed.connect(_ask_departure.bind("quit"))
	var reset := _button(self,"重置本页",Rect2(1024,143,181,43),"back")
	reset.name = "ResetPage"
	reset.icon = H.icon("loop",18)
	H.font(reset,18,H.INK,"sans")
	reset.alignment = HORIZONTAL_ALIGNMENT_LEFT
	_reset_page = reset
	_sound_list = _button(self,"界面音效",Rect2(1042,143,166,43),"back")
	_sound_list.name = "SoundEffects"
	_sound_list.alignment = HORIZONTAL_ALIGNMENT_LEFT
	_sound_list.icon = H.icon("music",18)
	H.font(_sound_list,18,H.INK,"sans")
	_sound_list.set_meta("ui_tone","paper")
	_sound_list.pressed.connect(func() -> void:
		_audition.stop()
		AudioSheet.open(self))
	_motion_list = _button(self,"动效与指针",Rect2(1080,143,142,43),"back")
	_motion_list.name = "MotionMenu"
	_motion_list.alignment = HORIZONTAL_ALIGNMENT_LEFT
	_motion_list.icon = H.icon("feather",18)
	H.font(_motion_list,18,H.INK,"sans")
	_motion_list.set_meta("ui_tone","paper")
	_motion_list.pressed.connect(MotionSheet.open.bind(self))
	reset.pressed.connect(_ask_reset.bind(false))
	var all := _button(self,"恢复默认",Rect2(845,875,182,48),"secondary")
	all.name = "ResetAll"
	all.icon = H.icon("loop")
	all.pressed.connect(_ask_reset.bind(true))
	var back := _button(self,"完成",Rect2(1042,875,169,48),"primary")
	back.name = "Back"
	back.icon = H.icon("check")
	back.pressed.connect(cancel)
	H.pic(self,H.icon("quill",24),Rect2(50,888,23,23),H.MUTED).name = "HintIcon"
	_heading_extra = _label(self,"阅读界面会随设置即时变化，更改会自动保存。",Rect2(82,874,695,50),19,NOTE)


func _ask_reset(all: bool) -> void:
	var detail := "恢复各页偏好和按键。保留存档、收藏、进度及内容分级。" if all else "将「%s」恢复为默认设置。" % TABS[_active]
	Sheet.create(self, "恢复默认设置？", detail, "恢复默认", _reset.bind(all))


func _reset(all: bool) -> void:
	_stop_activity()
	for i in _groups.size():
		if all or _active == i:
			for k: String in _groups[i]:
				_change(k,_groups[i][k])
	if hub != null and (all or _active == 3):
		hub.host._continue_voice_setting.button_pressed = true
	if hub != null and (all or _active == 0):
		hub.host._settings._select_size(3)
	_refresh()


func _build_departure() -> void:
	_departure = _wash(self, Rect2(0, 0, 1280, 960), Color("#1d223879"))
	_departure.name = "Departure"
	H.veil(_departure)
	_departure.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_departure.mouse_filter = MOUSE_FILTER_STOP
	_departure.mouse_force_pass_scroll_events = false

	var prompt := Panel.new()
	prompt.name = "Prompt"
	prompt.position = Vector2(342,326)
	prompt.size = Vector2(596,308)
	prompt.mouse_filter = MOUSE_FILTER_IGNORE
	prompt.add_theme_stylebox_override("panel", UI.card_box())
	_departure.add_child(prompt)
	UI.paper_card(prompt)
	H.pic(prompt,H.icon("quill",60),Rect2(39,37,30,30),H.RED)
	_departure_title = _label(prompt,"",Rect2(81,20,295,62),34)
	_departure_title.name = "Title"
	H.label(prompt,"Confirmation",Rect2(358,27,141,57),18,H.RED,"roman")
	_departure_note = _label(prompt,"",Rect2(42,99,514,102),22)
	_departure_note.name = "Note"
	for y in [95,212]:
		_rule(prompt,Rect2(40,y,516,1),H.RULE)
	var close_button := _button(prompt,"",Rect2(507,26,49,49),"back")
	close_button.icon = H.icon("close",25)
	close_button.tooltip_text = "关闭"
	close_button.pressed.connect(cancel_departure)
	_departure_cancel = _button(prompt,"取消",Rect2(253,234,119,48),"secondary")
	_departure_cancel.name = "Cancel"
	_departure_cancel.pressed.connect(cancel_departure)
	_departure_accept = _button(prompt,"确定",Rect2(390,234,166,48),"primary")
	_departure_accept.name = "Accept"
	_departure_accept.icon = H.icon("check",20)
	_departure_accept.pressed.connect(_confirm_departure)
	for button: Button in [_departure_cancel, _departure_accept]:
		var other := _departure_accept if button == _departure_cancel else _departure_cancel
		var path := button.get_path_to(other)
		button.focus_next = path
		button.focus_previous = path
		button.focus_neighbor_left = path
		button.focus_neighbor_right = path
		button.focus_neighbor_top = NodePath(".")
		button.focus_neighbor_bottom = NodePath(".")
	_departure.hide()


func _ask_departure(action: String) -> void:
	if _departure.visible:
		return
	if not _values["ask_" + action]:
		departure_confirmed.emit(action)
		return
	_departure_action = action
	_departure_accept.text = "返回标题" if action == "title" else "退出游戏"
	_focus_before_departure = get_viewport().gui_get_focus_owner()
	var scene := get_tree().current_scene
	var from_dialogue := scene != null and scene.scene_file_path == DIALOGUE_SCENE
	_departure_title.text = "回到标题画面？" if action == "title" else "退出游戏？"
	_departure_note.text = "未保存的阅读进度将丢失。" if from_dialogue else ""
	_pages[_active].stop_scroll()
	_stop_activity()
	_departure.show()
	_departure_cancel.grab_focus()


func _confirm_departure() -> void:
	if not _departure.visible or _departure_committed:
		return
	_departure_committed = true
	_departure_cancel.disabled = true
	_departure_accept.disabled = true
	var tree := get_tree()
	if tree.current_scene == self:
		# Direct scene launches use the same confirmation without a panel host.
		if _departure_action == "title":
			tree.change_scene_to_file.call_deferred(TITLE_SCENE)
		else:
			tree.quit.call_deferred()
	else:
		departure_confirmed.emit(_departure_action)


func _reset_departure() -> void:
	_departure.hide()
	_departure_action = ""
	_departure_committed = false
	_departure_cancel.disabled = false
	_departure_accept.disabled = false
	_focus_before_departure = null


func _new_page(index: int) -> VBoxContainer:
	var scroll := SmoothScroll.new()
	scroll.name = PAGE_NAMES[index]
	scroll.position = Vector2(336, 201)
	scroll.size = Vector2(894, 636)
	scroll.follow_focus = true
	scroll.hide()
	add_child(scroll)
	_pages.append(scroll)
	var margin := MarginContainer.new()
	margin.size_flags_horizontal = SIZE_EXPAND_FILL
	margin.add_theme_constant_override("margin_right", 14)
	margin.add_theme_constant_override("margin_left", 2)
	margin.add_theme_constant_override("margin_top", 3)
	margin.add_theme_constant_override("margin_bottom", 10)
	scroll.add_child(margin)
	var stack := VBoxContainer.new()
	stack.name = "Content"
	stack.add_theme_constant_override("separation", 0)
	margin.add_child(stack)
	return stack


func _activate(index: int) -> void:
	if _active >= 0 and _active != index:
		_pages[_active].stop_scroll()
		_pages[_active].hide()
		_stop_activity()
	_active = index
	_sound_list.visible = index == 3
	_motion_list.visible = index in [5,8]
	_reset_page.position.x = 742 if index in [3,5,8] else 1113
	_reset_page.size.x = 112
	_sound_list.position.x = 1105
	_sound_list.size.x = 114
	for i in _tabs.size():
		_tabs[i].set_pressed_no_signal(i == index)
	if _tabs.has(get_viewport().gui_get_focus_owner()):
		_tabs[index].grab_focus()
	_headline.text = TABS[index]
	_subtitle.position.x = 354.0 + _headline.get_theme_font("font").get_string_size(_headline.text,HORIZONTAL_ALIGNMENT_LEFT,-1,32).x
	_subtitle.text = ENGLISH[index]
	_pages[index].show()
	H.fade_in(_pages[index],0.17)


func _build_display(stack: VBoxContainer) -> void:
	_picture = _sample(stack, "DisplayPreview")
	_segment(stack,"显示模式","window_mode")
	var size_card := _card(stack,"WindowSize",64)
	_label(size_card,"窗口尺寸",Rect2(12,2,250,60),24)
	_window_size = _button(size_card,"选择尺寸",Rect2(626,11,239,41),"secondary")
	_window_size.icon = H.icon("down",18)
	_window_size.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_window_size.pressed.connect(_choose_size)
	_slider_row(stack,"画面亮度","brightness",Vector3(0.70,1.20,0.01),"percent")
	_toggle_row(stack,"垂直同步","vsync")
	_segment(stack,"帧率上限","frame_cap",["30","60","120","不限"])
	_label(_card(stack,"Aspect",60),"画面保持原比例，宽屏两侧填充背景。影片内嵌字幕始终显示。",Rect2(12,2,820,55),19,NOTE)


func _choose_size() -> void:
	if hub == null:
		return
	var window = hub.host._settings
	window._refresh_available_presets()
	var panel = Sheet.create(self,"窗口尺寸","","",Callable(),404,"Window size")
	panel.cancel.text = "返回"
	for i in window.PRESET_SIZES.size():
		var select := func() -> void:
			panel.dismiss()
			window._select_size(i)
			_refresh()
		var b: Button = panel.button(window._format_size(window.PRESET_SIZES[i]),Rect2(46+(i%3)*212,96+floori(i/3.0)*69,198,51),select)
		b.disabled = window._size_option.is_item_disabled(i)
	var custom := func() -> void:
		panel.dismiss()
		_custom_size()
	panel.button("自定义尺寸",Rect2(46,241,198,48),custom)


func _custom_size() -> void:
	var window = hub.host._settings
	var panel = Sheet.create(self,"自定义窗口","", "应用",Callable(),325,"Window size")
	var edit: LineEdit = panel.editor("%d x %d" % [window._windowed_size.x,window._windowed_size.y],19,"宽 x 高，最小 640 x 480")
	var note: Label = panel.label("输入宽度和高度，例如 1280 x 960。", Rect2(42,84,635,54),21)
	var validate := func(text: String) -> void:
		var pair := text.to_lower().replace("×","x").replace(" ","").split("x")
		panel.accept.disabled = pair.size() != 2 or not pair[0].is_valid_int() or not pair[1].is_valid_int() or pair[0].to_int()<640 or pair[1].to_int()<480 or pair[0].to_int()>16384 or pair[1].to_int()>16384
		note.text = "请输入有效尺寸，最小 640 x 480。" if panel.accept.disabled else "窗口将自动适应屏幕可用区域。"
	edit.text_changed.connect(validate)
	panel.on_accept = func() -> void:
		var pair := edit.text.to_lower().replace("×","x").replace(" ","").split("x")
		window._apply_mode(false, Vector2i(pair[0].to_int(),pair[1].to_int()))
		window._save_settings()
		_refresh()


func _load_preview() -> void:
	if _picture.texture != null:
		return
	for sample in _samples:
		for path in [PREVIEW_BACKGROUND,PREVIEW_SPEAKER]:
			var tex: Texture2D
			if ResourceLoader.exists(path):
				tex = load(path)
			elif OS.has_feature("editor") and FileAccess.file_exists(path):
				tex = ImageTexture.create_from_image(Image.load_from_file(path))
			if tex == null:
				continue
			if path == PREVIEW_BACKGROUND:
				sample.texture = tex
			else:
				var person: TextureRect = sample.get_node("Portrait")
				person.texture = tex
				var width := 323.0*tex.get_width()/tex.get_height()
				H.rect(person,(sample.size.x-width)*0.5,-4,width,323)


func _sample(stack: VBoxContainer, id: String) -> TextureRect:
	var card := _card(stack,id,236)
	var mat := Panel.new()
	card.add_child(mat)
	H.rect(mat,1,11,872,218)
	mat.mouse_filter = MOUSE_FILTER_IGNORE
	mat.add_theme_stylebox_override("panel",H.box(Color.WHITE,H.RULE,0,0,7))
	var picture := H.pic(mat,null,Rect2(5,5,862,208))
	picture.name = "PreviewImage"
	picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	picture.clip_contents = true
	H.pic(picture,null,Rect2()).name = "Portrait"
	_samples.append(picture)
	var paper := _wash(picture,Rect2(21,130,820,65),H.PAPER)
	paper.name = "Paper"
	H.sheet(paper,2,H.PAPER,5,12,0)
	var who := _label(picture,"渡来明日香",Rect2(38,109,139,32),21,RED)
	who.name = "Who"
	who.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	who.rotation_degrees = -3
	who.add_theme_stylebox_override("normal",H.box(Color("#fff3cf"),H.RULE,0))
	var quote := _label(picture,READING_SAMPLES[0],Rect2(42,139,778,54),25)
	quote.name = "PreviewQuote"
	quote.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if id == "DisplayPreview":
		var tag := _label(picture,"画面预览",Rect2(712,10,136,38),18,Color.WHITE)
		tag.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		tag.add_theme_stylebox_override("normal",H.box(Color("#18314edd"),H.RULE,0))
	return picture


func _build_text(stack: VBoxContainer) -> void:
	var scene := _sample(stack,"TextPreview")
	_sample_bg = scene.get_node("Paper")
	_sample_name = scene.get_node("Who")
	_quote = scene.get_node("PreviewQuote")
	_test_read = _button(scene,"开始试读",Rect2(690,10,158,39),"secondary")
	H.button(_test_read,"dark",18)
	_test_read.normal_skin = _test_read.get_theme_stylebox("normal")
	_test_read.selected_skin = _test_read.get_theme_stylebox("pressed")
	_test_read.name = "StartReadingPreview"
	_test_read.icon = H.icon("start",18)
	_test_read.toggle_mode = true
	_test_read.toggled.connect(_set_reading)
	_segment(stack,"阅读字体","font_family")
	_slider_row(stack,"对话字号","text_size",Vector3(24,40,1),"pixels")
	_slider_row(stack,"行间距","line_spacing",Vector3(4,22,1),"pixels")
	_slider_row(stack,"文字速度","text_speed",Vector3(0,1,0.01),"percent")
	_slider_row(stack,"对话框不透明度","dialogue_transparency",Vector3(0,1,0.01),"percent")
	_segment(stack,"对话框颜色","dialogue_color")
	_segment(stack,"文字描边","text_outline",["无","细","粗"])
	_toggle_row(stack,"已读文字变色","read_tint")
	_toggle_row(stack,"姓名显示","show_name")
	_toggle_row(stack,"正文注释","dialogue_notes")


func _build_reading(stack: VBoxContainer) -> void:
	_slider_row(stack,"自动阅读间隔","auto_delay",Vector3(0.8,8,0.1),"seconds")
	_toggle_row(stack,"根据字数调节停顿","auto_length")
	_toggle_row(stack,"等语音播完再推进","auto_voice")
	_toggle_row(stack,"快进仅限已读","skip_read_only")
	_slider_row(stack,"快进速度","skip_speed",Vector3(0,1,0.01),"percent")
	_toggle_row(stack,"选择后继续自动","resume_auto_after_choice")
	_toggle_row(stack,"选择后继续快进","resume_skip_after_choice")
	_toggle_row(stack,"跳过已看影片","skip_seen_movies")
	_label(_card(stack,"EngineOptions",78),"在「剧情与窗口」里还可以调整原作演出、语音续播和片尾模式。",Rect2(12,3,820,68),20,NOTE)


func _build_audio(stack: VBoxContainer) -> void:
	for pair: Array in [["主音量","master_volume","Master","gain"],["背景音乐","music_volume","Music","finish"],["语音音量","voice_volume","Voice","asuka"],["音效音量","se_volume","Effect","stamp"],["界面音量","ui_volume","UI","ok"],["影片音量","movie_volume","Movie","all"]]:
		var key: String = pair[1]
		var bus: String = pair[2]
		_slider_row(stack,pair[0],key,Vector3(0,1,0.01),"percent")
		var row: Panel = stack.get_child(-1)
		H.rect(row.get_node("Slider"),282,16,362,32)
		H.rect(row.get_node("Value"),658,7,90,50)
		var mute := _button(row,"",Rect2(759,9,44,46),"back")
		mute.name = "Mute"
		mute.set_meta("ui_tone","silent")
		mute.pressed.connect(func() -> void:
			if _values[key] > 0:
				_prior_volumes[key] = _values[key]
				_change(key,0.0)
			else:
				_change(key,_prior_volumes.get(key,1.0)))
		var play := _button(row,"",Rect2(815,9,45,46),"back")
		play.name = "Play"+bus+"Sample"
		play.set_meta("ui_tone","silent")
		play.icon = H.icon("start",22)
		play.tooltip_text = "试听角色语音" if bus=="Voice" else "试听界面音效" if bus=="UI" else "用提示音试听这个声道"
		play.accessibility_name = play.tooltip_text
		if bus == "UI":
			play.pressed.connect(func() -> void:
				_audition.stop()
				FX.audition("ok"))
		else:
			var sample := "res://system/assets/samples/asuka.wav" if bus == "Voice" else "res://assets/h12_audio/%s.wav" % pair[3]
			play.pressed.connect(_play_sample.bind(sample,bus,""))
		_sync.append(func() -> void:
			var quiet: bool = _values[key] <= 0.0
			mute.icon = H.icon("mute" if quiet else "sound",22)
			mute.tooltip_text = "恢复音量" if quiet else "静音"
			mute.accessibility_name = mute.tooltip_text
			play.disabled = quiet or _values.master_volume <= 0.0)
	# The advanced panel owns this legacy setting. Share the same CheckButton
	# and save callback rather than persisting a second preference.
	var voice := _card(stack,"ContinueVoice",64)
	_label(voice,"语音不中断",Rect2(12,2,298,60),24)
	for enabled: bool in [false,true]:
		var b := _button(voice,"开启" if enabled else "关闭",Rect2(747 if enabled else 626,12,121,40),"check")
		b.name = "On" if enabled else "Off"
		b.toggle_mode = true
		b.pressed.connect(func() -> void:
			if hub != null:
				hub.host._continue_voice_setting.button_pressed = enabled
			_refresh())
		_sync.append(func() -> void:
			b.disabled = hub == null
			b.set_pressed_no_signal(hub != null and hub.host._continue_voice_setting.button_pressed == enabled))
	_toggle_row(stack,"窗口失焦时静音","mute_unfocused")


func _build_voice(stack: VBoxContainer) -> void:
	var header := _card(stack,"AllVoices",62)
	_label(header,"随语音总音量变化",Rect2(12,4,330,51),21,NOTE)
	for muted: bool in [true,false]:
		var action := _button(header,"全体静音" if muted else "全部开启",Rect2(445 if muted else 724,8,145,41),"secondary")
		action.icon = H.icon("mute" if muted else "sound",19)
		H.font(action,19,INK)
		action.pressed.connect(func() -> void:
			for entry in CHARACTERS:
				if not entry[0].is_empty():
					_change(_character_key("muted", entry[1]),muted))
	for entry in CHARACTERS:
		if not entry[0].is_empty():
			_voice_card(stack,entry[0],entry[1])


func _voice_card(parent: Container, stem: String, character: String) -> void:
	var card := _card(parent,"Role_"+stem,77)
	if card.is_visible_in_tree():
		UI.avatar(card,character,Rect2(8,12,52,52))
	else:
		card.visibility_changed.connect(func() -> void:
			if card.is_visible_in_tree() and not card.has_node("Avatar"):
				UI.avatar(card,character,Rect2(8,12,52,52)))
	_label(card,character,Rect2(71,6,210,64),23)
	var meter := _slider(card,Rect2(318,21,281,35),Vector3(0,1,0.01))
	meter.name = "Volume"
	var value := _label(card,"",Rect2(620,12,83,52),18)
	value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	value.add_theme_font_override("font",H.sans())
	var mute := _button(card,"",Rect2(717,15,46,47),"back")
	mute.name = "Mute"
	mute.set_meta("ui_tone","silent")
	mute.toggle_mode = true
	UI.ink_tab(mute)
	var play := _button(card,"试听",Rect2(776,17,96,42),"secondary")
	play.name = "Audition"
	play.icon = H.icon("start",19)
	play.set_meta("ui_tone","silent")
	var volume_key := _character_key("volume", character)
	var muted_key := _character_key("muted", character)
	var sample := "res://system/assets/samples/%s.wav" % stem
	var has_sample := ResourceLoader.exists(sample,"AudioStream")
	meter.value_changed.connect(func(level: float) -> void: _change(volume_key, level))
	mute.toggled.connect(func(on: bool) -> void: _change(muted_key, on))
	play.pressed.connect(_play_sample.bind(sample,"Voice",character))
	_sync.append(func() -> void:
		meter.set_value_no_signal(_values[volume_key])
		value.text = _formatted(_values[volume_key],"percent")
		mute.set_pressed_no_signal(_values[muted_key])
		mute.icon = H.icon("mute" if _values[muted_key] else "sound",22)
		mute.tooltip_text = "取消静音" if _values[muted_key] else "静音"
		mute.accessibility_name = mute.tooltip_text
		play.disabled = not has_sample or _values[muted_key]
		play.text = "试听" if has_sample else "暂无语音")


func _build_mouse(stack: VBoxContainer) -> void:
	_segment(stack,"光标样式","cursor_style")
	_segment(stack,"右键操作","right_click")
	_segment(stack,"中键操作","middle_click")
	_toggle_row(stack,"滚轮上翻打开日志","wheel_up_log")
	_toggle_row(stack,"滚轮下翻推进台词","wheel_down_advance")
	_slider_row(stack,"滚轮灵敏度","wheel_sensitivity",Vector3(0,1,0.01),"percent")
	_toggle_row(stack,"右侧边缘唤出菜单","edge_menu")
	_toggle_row(stack,"选项自动聚焦","auto_focus")


func _build_progress(stack: VBoxContainer) -> void:
	_segment(stack,"自动存档","auto_save")
	_segment(stack,"快速档数量","quick_count")
	_toggle_row(stack,"保存画面缩略图","thumbnail")
	_toggle_row(stack,"记住上次页码","remember_page")
	_toggle_row(stack,"覆盖前确认","ask_overwrite")
	_toggle_row(stack,"读取前确认","ask_load")
	_toggle_row(stack,"快速存读前确认","ask_quick")
	_toggle_row(stack,"回标题前确认","ask_title")
	_toggle_row(stack,"退出前确认","ask_quit")


func _build_access(stack: VBoxContainer) -> void:
	_toggle_row(stack,"显示操作提示","show_tips")
	_toggle_row(stack,"当前语音高亮","highlight_voice")
	_toggle_row(stack,"减少动态效果","reduce_motion")
	_toggle_row(stack,"降低闪光","reduce_flash")
	_toggle_row(stack,"高对比度","high_contrast")


func _build_keys(stack: VBoxContainer) -> void:
	var row := _card(stack,"Devices",60)
	for i in 2:
		var tab := _button(row,["键盘","手柄"][i],Rect2(6+i*120,6,117,47),"tab")
		tab.toggle_mode = true
		_device_tabs.append(tab)
		tab.pressed.connect(func() -> void:
			_device = ["keyboard","gamepad"][i]
			_refresh())
	_label(row,"点选按键更改，Backspace 清除，Esc 取消。",Rect2(350,4,510,54),18,NOTE)
	for i in Bindings.TITLES.size():
		if i % 2 == 0:
			row = _card(stack,"KeyRow%d" % i,55)
		var x := 8+(i%2)*426
		_label(row,Bindings.TITLES[i],Rect2(x,2,197,51),22)
		var b := _button(row,"",Rect2(x+271,10,129,35),"secondary")
		H.font(b,17,INK,"sans")
		b.name = "Bind%d" % i
		b.clip_text = true
		b.pressed.connect(_bind_input.bind(i))
		_binding_buttons.append(b)


func _bind_input(index: int) -> void:
	var device_name := "键盘" if _device == "keyboard" else "手柄"
	var panel = Sheet.create(self,"更改按键","请按下用于「%s」的%s按键。\nBackspace 清除绑定，Esc 取消。" % [Bindings.TITLES[index],device_name],"",Callable(),308,"Key binding")
	panel.cancel.text = "取消"
	panel.on_event = func(event: InputEvent) -> bool:
		if not (event is InputEventKey or event is InputEventJoypadButton):
			return false
		if not event.is_pressed() or event.is_echo() or event.is_canceled():
			return true
		var code := -1
		if event is InputEventKey and event.keycode == KEY_BACKSPACE:
			code = -1
		elif _device == "keyboard" and event is InputEventKey:
			if event.keycode in [KEY_F1,KEY_ESCAPE,KEY_ALT,KEY_META,KEY_NONE] or event.alt_pressed or event.meta_pressed:
				return true
			code = event.keycode
		elif _device == "gamepad" and event is InputEventJoypadButton:
			if event.button_index >= Bindings.PAD_NAMES.size() or event.button_index == JOY_BUTTON_B:
				return true
			code = event.button_index
		else:
			return true
		panel.dismiss()
		var updated := Bindings.swap(_values.bindings,_device,index,code)
		var other: int = _values.bindings[_device].find(code) if code >= 0 else -1
		if other != -1 and other != index:
			var clash = Sheet.create(self,"按键已被使用","","交换按键",_change.bind("bindings",updated),403,"Key binding")
			H.pic(clash.card,H.icon("swap",32),Rect2(344,147,32,32),RED)
			for j in 2:
				var index_j: int = [other,index][j]
				var left := 57+332*j
				H.label(clash.card,Bindings.TITLES[index_j],Rect2(left,117,275,41),22,INK,"hui",HORIZONTAL_ALIGNMENT_CENTER)
				var binding := Bindings.describe(_device,_values.bindings[_device][index_j])
				var keycap := H.label(clash.card,binding,Rect2(left+49,166,177,42),19,INK,"sans",HORIZONTAL_ALIGNMENT_CENTER)
				keycap.add_theme_stylebox_override("normal",H.box(Color.WHITE,H.RULE,1,3,2))
			H.label(clash.card,"交换这两个操作的按键吗？",Rect2(47,234,626,48),19,INK,"sans",HORIZONTAL_ALIGNMENT_CENTER)
			clash.cancel.position.x = 180
			clash.button("重新录入",Rect2(357,329,162,48),func() -> void:
				clash.dismiss()
				_bind_input(index)).icon = H.icon("keyboard",20)
		else:
			_change("bindings",updated)
		return true


func _slider_row(stack: VBoxContainer, title: String, key: String, limits: Vector3, units: String) -> void:
	var card := _card(stack,key,64)
	_label(card,title,Rect2(12,2,298,60),24)
	var meter := _slider(card,Rect2(403,16,362,32),limits)
	meter.name = "Slider"
	var number := _label(card,"",Rect2(769,7,99,50),19)
	number.name = "Value"
	number.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	number.add_theme_font_override("font",H.sans())
	# Keep the established transparency value in saves. r12 labels the slider as opacity.
	var inverse := key == "dialogue_transparency"
	meter.value_changed.connect(func(level: float) -> void:
		if inverse:
			_change(key,snappedf(1.0-level,0.01))
		else:
			_change(key,roundi(level) if units=="pixels" else level))
	_sync.append(func() -> void:
		var value: float = 1.0-_values[key] if inverse else _values[key]
		meter.set_value_no_signal(value)
		number.text = _formatted(value,units))


func _toggle_row(stack: VBoxContainer, title: String, key: String) -> void:
	_segment(stack,title,key,["关闭","开启"])


func _segment(stack: VBoxContainer, title: String, key: String, labels: Array = []) -> void:
	var card := _card(stack,key,64)
	_label(card,title,Rect2(12,2,299,60),24)
	var options: Array = OPTIONS.get(key,[false,true])
	var width := 121.0 if options.size()==2 else 100.0
	for i in options.size():
		var title_text := str(labels[i] if not labels.is_empty() else options[i])
		width = maxf(width,H.hui().get_string_size(title_text,HORIZONTAL_ALIGNMENT_LEFT,-1,20).x+28.0)
	var left := 868 - options.size()*width
	for i in options.size():
		var choice: Variant = options[i]
		var button := _button(card,str(labels[i] if not labels.is_empty() else choice),Rect2(left+i*width,12,width,40),"check")
		button.name = "Option%d" % i
		button.toggle_mode = true
		button.add_theme_font_size_override("font_size",18 if options.size() == 4 else 20)
		button.pressed.connect(_change.bind(key,choice))
		_sync.append(func() -> void: button.set_pressed_no_signal(_values[key] == choice))


func _change(key: String, value: Variant) -> void:
	var previous: Variant = _values[key]
	_values[key] = value
	_refresh()
	if previous != value:
		setting_changed.emit(key, value)


func _apply_numeric(key: String, existing: Variant, value: float) -> void:
	if not is_finite(value) or (existing is not float and existing is not int):
		return
	match key:
		"brightness":
			_values[key] = clampf(value, 0.70, 1.20)
		"text_size":
			_values[key] = clampi(roundi(value), 24, 40)
		"line_spacing":
			_values[key] = clampi(roundi(value), 4, 22)
		"auto_delay":
			_values[key] = clampf(value, 0.8, 8.0)
		_:
			_values[key] = clampf(value, 0.0, 1.0)


func _refresh() -> void:
	if hub != null and hub.motion != null:
		hub.motion.apply_preferences(_values)
	for update in _sync:
		update.call()
	var bg: Color = {"信纸":H.PAPER,"月白":Color("#f5fbff"),"夜蓝":H.DEEP}[_values.dialogue_color]
	var px := roundi(_values.text_size*0.78)
	var face := H.face_for(_values.font_family)
	var gap := roundi(_values.line_spacing*0.72)
	for picture in _samples:
		picture.modulate = Color(_values.brightness,_values.brightness,_values.brightness)
		var quote: Label = picture.get_node("PreviewQuote")
		var who: Label = picture.get_node("Who")
		var paper: ColorRect = picture.get_node("Paper")
		quote.add_theme_font_size_override("font_size",px)
		quote.add_theme_font_override("font",face)
		quote.add_theme_constant_override("line_spacing",gap)
		quote.add_theme_constant_override("outline_size",_values.text_outline*2)
		quote.add_theme_color_override("font_color",Color.WHITE if _values.dialogue_color=="夜蓝" else H.INK)
		quote.add_theme_color_override("font_outline_color",H.INK if _values.dialogue_color=="夜蓝" else Color.WHITE)
		var h := maxf(65.0,ceilf(quote.get_combined_minimum_size().y)+22.0)
		H.rect(paper,21,195-h,820,h)
		H.rect(quote,42,207-h,778,h-20)
		paper.material.set_shader_parameter("stock",Color(bg,1.0 if _values.high_contrast else 1.0-_values.dialogue_transparency))
		who.position.y = paper.position.y-21
		who.visible = _values.show_name
	get_node("HintIcon").visible = _values.show_tips
	_heading_extra.visible = _values.show_tips
	for i in _binding_buttons.size():
		_binding_buttons[i].text = Bindings.describe(_device,_values.bindings[_device][i])
	for i in _device_tabs.size():
		_device_tabs[i].set_pressed_no_signal(_device == ["keyboard","gamepad"][i])
	_window_size.disabled = hub == null or _values.window_mode == "全屏"
	if hub != null:
		_window_size.text = hub.host._settings._format_size(hub.host._settings._windowed_size)
	for page in _pages:
		page.set_meta("reduce_motion",_values.reduce_motion)
		page.set_meta("wheel_scale",0.25+1.25*float(_values.wheel_sensitivity))
	if not _reader.is_stopped() and _test_read.button_pressed:
		_reveal_sample()
	var audition_key: String = {"Movie":"movie_volume","Music":"music_volume","Effect":"se_volume","Voice":"voice_volume","Master":"master_volume"}.get(_audition_kind,"master_volume")
	if _values.master_volume <= 0 or _values[audition_key] <= 0 or _update_audition_gain() <= 0:
		_audition.stop()


func _character_key(kind: String, speaker: String) -> String:
	return "character_%s/%s" % [kind, speaker]


func _play_sample(path: String, kind: String, speaker: String) -> void:
	if not ResourceLoader.exists(path, "AudioStream"):
		return
	var stream := load(path) as AudioStream
	if stream == null:
		return
	FX.stop_audition()
	var was_playing := _audition.playing
	_audition.stop()
	if was_playing and _audition_kind == kind and _audition_character == speaker and _audition.stream == stream:
		_audition.stream = null
		return
	_audition.bus = "Formal"+kind if kind in ["Music","Movie","Effect"] and AudioServer.get_bus_index("Formal"+kind) >= 0 else "Master"
	_audition_kind = kind
	_audition_character = speaker
	var gain := _update_audition_gain()
	if gain > 0.0:
		_audition.stream = stream
		_audition.play()


func _update_audition_gain() -> float:
	var gain := 1.0
	if _audition_kind == "UI":
		gain *= _values.ui_volume
	elif _audition_kind=="Voice":
		gain *= _values.voice_volume
		if not _audition_character.is_empty():
			var muted: bool = _values[_character_key("muted", _audition_character)]
			gain *= 0.0 if muted else float(_values[_character_key("volume", _audition_character)])
	_audition.volume_linear = maxf(gain, 0.00001)
	if gain <= 0.0:
		_audition.stop()
	return gain


func _set_reading(on: bool) -> void:
	_test_read.set_pressed_no_signal(on)
	_test_read.icon = H.icon("pause" if on else "start",18)
	_test_read.text = "停止试读" if on else "开始试读"
	if on:
		_reveal_sample()
	else:
		_reader.stop()
		if _sample_tween:
			_sample_tween.kill()
		_quote.visible_ratio = 1.0


func _reveal_sample() -> void:
	if _sample_tween:
		_sample_tween.kill()
	_quote.visible_ratio = 0
	var seconds := _quote.text.length() * lerpf(0.12,0.012,float(_values.text_speed))
	_sample_tween = create_tween()
	_sample_tween.tween_property(_quote,"visible_ratio",1.0,seconds)
	_reader.start(seconds + _values.auto_delay)


func _next_read() -> void:
	if not _test_read.button_pressed:
		return
	_preview_index = (_preview_index + 1) % READING_SAMPLES.size()
	_quote.text = READING_SAMPLES[_preview_index]
	_refresh()
	_reveal_sample()


func _stop_activity() -> void:
	_set_reading(false)
	_audition.stop()
	FX.stop_audition()


func _formatted(number: float, units: String) -> String:
	match units:
		"pixels":
			return "%d px" % roundi(number)
		"seconds":
			return "%.1f 秒" % number
		_:
			return "%d%%" % roundi(number * 100.0)


func _card(parent: Container, card_name: String, height: float) -> Panel:
	var board := Panel.new()
	board.name = card_name
	board.custom_minimum_size = Vector2(0, height)
	board.size_flags_horizontal = SIZE_EXPAND_FILL
	board.mouse_filter = MOUSE_FILTER_IGNORE
	var skin := H.box(Color.TRANSPARENT,H.RULE,0,0)
	UI.rule(board,Vector2(0,height-1),Vector2(873,height-1))
	board.add_theme_stylebox_override("panel",skin)
	parent.add_child(board)
	return board


func _label(parent: Control, caption: String, rect: Rect2, font_size: int, ink: Color = INK) -> Label:
	var label := Label.new()
	label.text = caption
	label.add_theme_font_override("font",H.hui())
	label.mouse_filter = MOUSE_FILTER_IGNORE
	label.position = rect.position
	label.size = rect.size
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", ink)
	parent.add_child(label)
	return label


func _button(parent: Control, caption: String, rect: Rect2, variant: String) -> Button:
	var item := UI.make_button(caption, variant)
	item.position = rect.position
	item.size = rect.size
	parent.add_child(item)
	UI.wire_feedback(item, hover_requested.emit, down_requested.emit)
	return item


func _slider(parent: Control, rect: Rect2, limits: Vector3) -> HSlider:
	var meter := UI.make_slider()
	meter.min_value = limits.x
	meter.max_value = limits.y
	meter.step = limits.z
	meter.scrollable = false
	meter.position = rect.position
	meter.size = rect.size
	parent.add_child(meter)
	UI.wire_feedback(meter, hover_requested.emit, down_requested.emit)
	return meter


func _wash(parent: Control, rect: Rect2, tint: Color) -> ColorRect:
	var area := ColorRect.new()
	area.position = rect.position
	area.size = rect.size
	area.color = tint
	area.mouse_filter = MOUSE_FILTER_IGNORE
	parent.add_child(area)
	return area


func _rule(parent: Control, rect: Rect2, tint: Color) -> void:
	_wash(parent, rect, tint)
