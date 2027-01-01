extends Control
## User preferences remain in the active domain. Window, age and playback
## controls with dedicated owners are read from those owners, never shadowed.
signal closed
signal hover_requested
signal down_requested
signal setting_changed(key: String,value: Variant)
signal range_committed(key: String, value: Variant)
signal departure_confirmed(action: String)
const UI = preload("res://system/system_ui.gd")
const H = preload("res://formal/ui/h12.gd")
const Sheet = preload("res://system/sheet.gd")
const Bindings = preload("res://system/bindings.gd")
const FX = preload("res://formal/ui/interface_audio.gd")
const AudioSheet = preload("res://formal/ui/audio_sheet.gd")
const MotionSheet = preload("res://system/motion_sheet.gd")
const MotionBridge = preload("res://motion/bridge.gd")
const TitleEndings = preload("res://motion/endings.gd")
const Trial = preload("res://system/reading_preview.gd")


const INK := Color("#143b5c")
const NOTE := Color("#486b85")
const RED := Color("#127bb4")
const ORDER := [0,10,1,9,2,3,4,5,6,7,8]
const TABS := ["画面","对白","阅读","声音","角色语音","鼠标","快捷键","存档与进度","辅助功能","注释气泡","重制版功能"]
const ENGLISH := ["Display","Dialogue","Playback","Sound","Voices","Mouse","Controls","Progress","Accessibility","Reading notes","Remastered"]
const ICONS := ["display","book","auto","music","person","mouse","keyboard","save","access","note","quill"]
const HINTS := ["按 T 全屏试读，查看画面亮度。","对白框高度固定，长句按实际行高分页。","移到画面左上角可以再次查看章名。","点播放图标试听音量，按 M 静音或恢复声音。","角色音量随语音总音量变化。","右键和中键可分别指定操作。","选中按键后重新指定，按 Esc 取消。","两种进度分别保留存档与阅读记录。","对话注释与气泡的显示方式同步。","遇到新注释，立即从新内容的第一页开始。","攻略模式与立绘、CG 动效可分别设置。"]
const CHARACTERS := [
	["asuka","渡来明日香"],["miyako","山科京"],["hiyoko","玉泉日和子"],["naru","凤鸣"],
	["ai","香田亚衣"],["kobato","羽田小鸠"],["misaki","林田美咲"],["bird","其他角色"]]
const STORY_DEFAULTS := {
	"credits_presentation":"subtitled_mp4","reference_effects":true,"reference_audio":true,
	"continue_voice":true,"skip_effects":false,"effect_modifier":1,
	"np_effects_enabled":0,"np_voice_enabled":0,"np_voice_wait_enabled":0,"np_ask_read_skip":0}
const EFFECT_FIELDS := {"reference_effects":"H9_0_6","skip_effects":"H9_0_0","effect_modifier":"app_EB8"}
const STORY_NOTES := {
	"credits_presentation":"仅日和子为日文版",
	"reference_effects":"手动阅读时控制演出，不会跳过整章",
	"reference_audio":"原音量未标定，下次新开生效",
	"effect_modifier":"开启跳过转场后，按住任一侧的修饰键"}
const NP_CHOICES := [0,1,2]
const NP_LABELS := ["原配置","开启","关闭"]
const OPTIONS := {
	"motion_quality":["auto","high","low","off"],
	"credits_presentation":["original","subtitled_mp4"],"effect_modifier":[1,0],
	"np_effects_enabled":NP_CHOICES,"np_voice_enabled":NP_CHOICES,
	"np_voice_wait_enabled":NP_CHOICES,"np_ask_read_skip":NP_CHOICES,
	"window_mode":["窗口","全屏","无边框"],"aspect":["保持原比例","适应屏幕"],"movie_fit":["原始比例","铺满屏幕"],
	"font_family":["汇文正楷","宋体","黑体"],"dialogue_color":["雾蓝","月白","夜蓝","信纸"],"toolbar_mode":["常驻","悬停","隐藏"],
	"right_click":["隐藏对话框","快捷菜单","打开设置"],"middle_click":["隐藏对话框","快进","自动"],
	"auto_save":["关闭","每章","选择前","章节和选择前"],"quick_count":[1,3,6,12],"frame_cap":[30,60,120,0],
	"text_outline":[0,1,2],"cursor_style":["系统","羽毛"],"chapter_duration":[0,4,7,10],
	"note_mode":["自动气泡","仅图标","关闭"],"note_outline":[0,1,2],"skip_read_only":[true,false]}
const LABELS := {
	"motion_quality":["自动","高质量","低负载","原画"],
	"credits_presentation":["原版职员表","角色影片"],"effect_modifier":["Ctrl","Shift"],
	"np_effects_enabled":NP_LABELS,"np_voice_enabled":NP_LABELS,
	"np_voice_wait_enabled":NP_LABELS,"np_ask_read_skip":NP_LABELS,
	"frame_cap":["30","60","120","不限"],"chapter_duration":["不显示","短 · 4 秒","标准 · 7 秒","长 · 10 秒"],
	"note_outline":["无","细","标准"],"text_outline":["无","细","粗"],"skip_read_only":["仅已读","全部文本"],
	"auto_save":["关闭","每章","选择前","章节和选择前"]}
const DEFAULT_GROUPS := [
	{"window_mode":"窗口","brightness":1.0,"vsync":true,"frame_cap":60,"aspect":"保持原比例","movie_fit":"原始比例",
	"motion_quality":"auto","motion_title":"auto"},
	{"text_size":34,"font_family":"黑体","line_spacing":12,"text_speed":0.65,"dialogue_transparency":0.41,
	"dialogue_color":"夜蓝","text_outline":2,"read_tint":true,"show_name":true,"toolbar_mode":"常驻"},
	{"auto_delay":3.5,"auto_length":true,"auto_voice":true,"resume_auto_after_choice":true,"resume_skip_after_choice":false,
	"skip_speed":0.8,"skip_read_only":true,"skip_seen_movies":false,"chapter_duration":7,"chapter_hover":true},
	{"master_volume":0.8,"ui_volume":0.8,"voice_volume":0.9,"music_volume":0.55,"movie_volume":0.7,"se_volume":0.7,
	"mute_unfocused":true,"operation_sound":true,"hover_sound":true,"duck_music":true},
	{},
	{"cursor_style":"系统","wheel_sensitivity":0.6,"wheel_up_log":true,"wheel_down_advance":true,"right_click":"快捷菜单",
	"middle_click":"隐藏对话框","auto_focus":true,"edge_menu":true,"auto_hide_pointer":true},
	{},
	{"auto_save":"章节和选择前","quick_count":6,"thumbnail":true,"remember_page":true,"ask_overwrite":true,"ask_load":true,
	"ask_quick":true,"ask_title":true,"ask_quit":true},
	{"reduce_flash":false,"reduce_motion":false,"high_contrast":false,"show_tips":true,"highlight_voice":true,
	"dialogue_notes":true,"show_read":true,"remember_position":true,"screen_shake":true},
	{"note_mode":"自动气泡","note_duration":9.5,"note_interval":5.5,"note_opacity":0.67,"note_size":23,
	"note_outline":2,"note_pages":true,"note_fade":true,"note_hover_pause":false},
	{"motion_art":true}]
const LIMITS := {"brightness":[70,120,1,"%"],"text_size":[24,40,1," px"],"line_spacing":[4,22,1," px"],
	"dialogue_transparency":[25,100,1,"%"],"auto_delay":[0.8,8,0.1," 秒"],
	"note_duration":[5.5,17.5,0.5," 秒"],"note_interval":[3.5,9.5,0.5," 秒"],"note_opacity":[25,100,1,"%"],"note_size":[18,28,1," px"]}
const GROUPS := [
	[["显示与尺寸","显示模式、画面比例和亮度","display",["显示模式","window_mode"],["窗口尺寸","size"],["画面比例","aspect"],["画面亮度","brightness"],["画面演出效果","reference_effects"],["明日香篇·演出效果","np_effects_enabled"]],
	["动效与播放","标题画面、帧率与影片播放","start",["动态效果","motion_quality"],["标题画面","motion_title"],
	["垂直同步","vsync"],["帧率上限","frame_cap"],["影片播放","movie_fit"],["影片字幕","subtitles"],["角色片尾","credits_presentation"]]],
	[["文字排版与速度","","book",["阅读字体","font_family"],["对话字号","text_size"],["行间距","line_spacing"],["文字描边","text_outline"],["文字速度","text_speed"]],
	["对话框与工具栏","","book",["对白背景色","dialogue_color"],["对白背景不透明度","dialogue_transparency"],["姓名显示","show_name"],["已读文字变色","read_tint"],["底部工具栏","toolbar_mode"]]],
	[["自动阅读与章名","自动推进的节奏和章名提示","auto",["自动阅读间隔","auto_delay"],["根据字数调节停顿","auto_length"],["等语音播完再推进","auto_voice"],["选择后继续自动","resume_auto_after_choice"],["章节标题时长","chapter_duration"],["悬停唤回章名","chapter_hover"],["明日香篇·已读页等待语音","np_voice_wait_enabled"]],
	["快进与跳过","快进遇到选项时自动停止。","skip",["快进范围","skip_read_only"],["快进速度","skip_speed"],["选择后继续快进","resume_skip_after_choice"],["跳过转场演出","skip_effects"],["转场加速键","effect_modifier"],["跳过已看影片","skip_seen_movies"],["明日香篇·已读章节跳过确认","np_ask_read_skip"]]],
	[["音量调节","设置整体音量和各声道的平衡","sound",["主音量","master_volume"],["背景音乐","music_volume"],["语音音量","voice_volume"],["音效音量","se_volume"],["参考音效","reference_audio"],["影片音量","movie_volume"],["系统语音","system_voice"]],
	["界面与播放","调节操作提示音和语音播放方式","music",["界面音量","ui_volume"],["操作音效","operation_sound"],["悬停提示音","hover_sound"],["语音不中断","continue_voice"],["明日香篇·角色语音","np_voice_enabled"],["对话时降低音乐","duck_music"],["窗口失焦时静音","mute_unfocused"]]],
	[],
	[["按键与滚轮","为按键、滚动方向指定操作","mouse",["右键操作","right_click"],["中键操作","middle_click"],["滚轮上翻打开日志","wheel_up_log"],["滚轮下翻推进台词","wheel_down_advance"],["滚轮灵敏度","wheel_sensitivity"]],
	["指针与焦点","设置指针样式与菜单唤出方式","feather",["右侧边缘唤出菜单","edge_menu"],["指针自动隐藏","auto_hide_pointer"],["选项自动聚焦","auto_focus"],["光标样式","cursor_style"],["动效与指针","motion"]]],
	[["阅读与语音","对白、语音和选项跳转","book",0,1,2,3,4,5,6,14,15],["存档与界面","存读档、菜单和全屏","save",7,8,9,10,11,12,13,16,17,18]],
	[["进度与保存方式","选择进度和自动保存时机","save",["阅读进度","domain"],["自动存档","auto_save"],["快速档数量","quick_count"],["保存画面缩略图","thumbnail"],["记住上次页码","remember_page"],["内容分级","rating"]],
	["操作确认","执行下列操作前先询问","check",["覆盖前确认","ask_overwrite"],["读取前确认","ask_load"],["快速存读前确认","ask_quick"],["回标题前确认","ask_title"],["退出前确认","ask_quit"],["切换进度不会合并原有存档。","progress_hint"]]],
	[["阅读与提示","调整辅助信息的显示","info",["对话注释","dialogue_notes"],["显示操作提示","show_tips"],["当前语音高亮","highlight_voice"],["显示已读标记","show_read"],["界面音声","ui_voice"]],
	["画面与动效","设置画面效果与窗口行为","feather",["高对比度","high_contrast"],["减少动态效果","reduce_motion"],["降低闪光","reduce_flash"],["画面震动","screen_shake"],["记住窗口位置","remember_position"]]],
	[["显示与翻页","气泡出现时机与停留时间","auto",["显示方式","note_mode"],["单页停留时间","note_duration"],["多页翻页间隔","note_interval"],["悬停暂停计时","note_hover_pause"],["淡入淡出","note_fade"]],
	["气泡外观","调整文字、底色和页码","note",["气泡不透明度","note_opacity"],["注释字号","note_size"],["黑色描边","note_outline"],["显示页码","note_pages"],["气泡使用白字黑边，标准描边宽度为 4。","hint"]]]]

var hub
var _groups: Array
var _heading_extra: Label
var _domain: Button
var _device := "keyboard"
var _binding_buttons := {}
var _device_tabs: Array[Button] = []
var _window_size: Button
var _prior_volumes := {}
var _search: LineEdit
var _found: Panel
var _targets := []
var _search_terms: Array[String] = []
var _pages: Array[Control] = []
var _tabs: Array[Button] = []
var _sync: Array[Callable] = []
var _range_updates: Dictionary[String, Array] = {}
var _drag_key := ""
var _drag_start: Variant
var _drag_meter: HSlider
var _active := -1
var _values := {}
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
var _preview: Control
var _notes: Control
@onready var _audition: AudioStreamPlayer = $Audition

func _init() -> void:
	_groups = DEFAULT_GROUPS.duplicate(true)
	_groups[6]["bindings"] = Bindings.defaults()
	for record in CHARACTERS:
		_groups[4][_character_key("volume",record[1])] = 0.9
		_groups[4][_character_key("muted",record[1])] = false
	for group: Dictionary in _groups:
		_values.merge(group.duplicate(true))

func _ready() -> void:
	get_window().close_requested.connect(finish_drag)
	get_window().focus_exited.connect(finish_drag)
	prepare_layout()
	_build_page(0)
	_build_departure()
	_activate(0)
	get_tree().process_frame.connect(_warm_pages, CONNECT_ONE_SHOT)

# Only the frame can be prepared off-tree. Pages measure the live theme's
# fonts and the departure prompt relies on the final button minimum sizes.
func prepare_layout() -> void:
	if not _tabs.is_empty():
		return
	if theme and not theme.default_font:
		theme.default_font = H.system_face(PackedStringArray(["Microsoft YaHei", "Microsoft YaHei UI", "Noto Sans CJK SC", "SimHei"]))
	$Street.hide()
	H.paper(self)
	_build_frame()

# Construct hidden controls one page per frame. Opening the panel early
# completes the same ordered list, including search targets, exactly once.
# A bound callback is skipped if an earlier frame listener frees the panel.
func _warm_pages() -> void:
	if not is_inside_tree() or _pages.size() >= TABS.size():
		return
	_build_page(_pages.size())
	if _pages.size() < TABS.size():
		get_tree().process_frame.connect(_warm_pages, CONNECT_ONE_SHOT)
	else:
		_refresh()

func _ensure_pages() -> void:
	while _pages.size() < TABS.size():
		_build_page(_pages.size())

func open_settings(initial_tab: String = "画面") -> void:
	_ensure_pages()
	show()
	_activate(maxi(TABS.find({"音量":"声音","文本":"对白"}.get(initial_tab,initial_tab)),0))
	_refresh()
	H.fade_in(self)

func settings_snapshot() -> Dictionary:
	return _values.duplicate(true)

func is_audio_setting(key: String) -> bool:
	return _groups[3].has(key) or _groups[4].has(key)

func apply_settings(values: Dictionary) -> void:
	for key: String in _values.keys():
		if not values.has(key):
			continue
		var incoming: Variant = values[key]
		var existing: Variant = _values[key]
		if key == "motion_title":
			# The profile can still be loading. Validate the ID here, never infer permission from it.
			_values[key] = incoming if incoming is String and incoming in TitleEndings.IDS else "auto"
		elif key == "motion_quality":
			_values[key] = incoming if incoming is String and incoming in OPTIONS.motion_quality else "auto"
		elif existing is bool:
			if incoming is bool:
				_values[key] = incoming
		elif key == "bindings":
			if Bindings.valid(incoming):
				_values[key] = incoming.duplicate(true)
		elif OPTIONS.has(key):
			if incoming in OPTIONS[key]:
				_values[key] = incoming
		elif (existing is float or existing is int) and (incoming is float or incoming is int) and is_finite(float(incoming)):
			var range_spec: Array = LIMITS.get(key,[0,100,1,"%"])
			var multiplier := 100.0 if range_spec[3] == "%" else 1.0
			# Clamp in stored units. A round trip through the opacity slider
			# made the default 0.41 differ from itself on the next reset.
			var lower: float = range_spec[0] / multiplier
			var upper: float = range_spec[1] / multiplier
			if key == "dialogue_transparency":
				_values[key] = clampf(float(incoming), 1.0 - upper, 1.0 - lower)
				continue
			var n := clampf(float(incoming), lower, upper)
			if existing is int:
				_values[key] = roundi(n)
			else:
				_values[key] = n
	# Upgrading a legacy domain must preserve a deliberately disabled reading aid.
	if values.get("note_mode") in OPTIONS.note_mode:
		_values.dialogue_notes = _values.note_mode != "关闭"
	elif values.has("dialogue_notes") and not _values.dialogue_notes:
		_values.note_mode = "关闭"
	if is_node_ready():
		_refresh()

func close() -> void:
	if is_node_ready():
		_stop_activity()
		_reset_departure()
		_end_search()
	hide()

func cancel() -> void:
	if not visible or _departure_committed:
		return
	if _departure.visible:
		cancel_departure()
		return
	if _search.has_focus() or _found.visible:
		_end_search()
		_tabs[_active].grab_focus()
		return
	close()
	closed.emit()
	if hub != null:
		hub.resume_storage_settings()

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
		return
	if _departure.visible:
		return
	if event is InputEventMouseButton and event.pressed and _found.visible:
		var point: Vector2 = get_global_transform_with_canvas().affine_inverse()*event.position
		if not _found.get_rect().has_point(point) and not _search.get_rect().has_point(point):
			_end_search()
	if not event is InputEventKey or not event.pressed or event.echo:
		return
	if event.ctrl_pressed and event.keycode == KEY_F:
		_search.grab_focus()
		_search.select_all()
	elif _search.has_focus():
		if event.keycode == KEY_DOWN and _found.visible:
			var first := _found.get_child(0) as Button
			if not first.disabled:
				first.grab_focus()
		else:
			return
	elif event.keycode == KEY_T and _active in [0,1,2]:
		_preview.trial(_active==2)
	elif event.keycode == KEY_M and _active == 3:
		_toggle_volume("master_volume")
	else:
		return
	get_viewport().set_input_as_handled()

func _build_frame() -> void:
	H.pic(self,H.sticker("bird"),Rect2(48,26,46,46))
	H.label(self,"系统设置",Rect2(104,10,186,78),40,INK,"hui",HORIZONTAL_ALIGNMENT_LEFT,4)
	H.label(self,"Configuration",Rect2(291,18,244,69),21,NOTE,"roman")
	_rule(self,Rect2(49,98,1182,1),H.RULE)
	_rule(self,Rect2(276,122,1,727),H.RULE)
	_rule(self,Rect2(303,872,928,1),H.RULE)
	_search = LineEdit.new()
	_search.name = "Find"
	add_child(_search)
	Sheet.style_editor(_search)
	_search.placeholder_text = "查找设置　　　　　 Ctrl F"
	_search.right_icon = H.svg('<path d="M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6" fill="none" stroke="#486b85" stroke-width="1.7"/>',18,18,"0 0 24 24")
	_search.add_theme_font_size_override("font_size",17)
	H.rect(_search,593,27,328,47)
	_search.text_changed.connect(_search_for)
	_search.text_submitted.connect(func(_query: String) -> void:
		if _found.visible:
			var first := _found.get_child(0) as Button
			if not first.disabled:
				first.pressed.emit())
	_found = Panel.new()
	add_child(_found)
	_found.z_index = 15
	_found.add_theme_stylebox_override("panel",H.box(Color("#f9fcff"),H.RULE,1,7,10))
	_found.hide()
	_domain = _button(self,"我的进度",Rect2(974,27,157,47),"back")
	_domain.icon = H.icon("swap",18)
	_domain.pressed.connect(_open_domain)
	var help := _button(self,"",Rect2(1135,27,45,47),"back")
	help.icon = H.icon("help",22)
	help.tooltip_text = "操作帮助"
	help.pressed.connect(func() -> void:
		if hub != null: hub.help_page("prefs"))
	var menu := _button(self,"",Rect2(1188,27,45,47),"back")
	menu.tooltip_text = "返回标题或退出游戏"
	menu.icon = H.icon("menu",23)
	menu.pressed.connect(_exit_menu)
	for i in TABS.size():
		var b := _button(self,TABS[i],Rect2(41,125+53.25*ORDER.find(i),221,50),"tab")
		b.name = "Nav%d" % i
		b.icon = _glyph(ICONS[i],21)
		UI.nav(b)
		H.font(b,23,INK)
		b.toggle_mode = true
		b.set_meta("ui_tone","page")
		b.pressed.connect(_activate.bind(i))
		_tabs.append(b)
	for i in 2:
		var exit_button := _button(self,"回到标题" if i==0 else "退出游戏",Rect2(41,722+46*i,221,44),"back")
		exit_button.name = "ReturnToTitle" if i==0 else "QuitGame"
		exit_button.icon = H.icon("home" if i==0 else "exit",20)
		exit_button.alignment = HORIZONTAL_ALIGNMENT_LEFT
		exit_button.pressed.connect(_ask_departure.bind("title" if i==0 else "quit"))
	var all := _button(self,"恢复默认",Rect2(948,893,139,46),"back")
	all.name = "ResetAll"
	all.icon = H.icon("loop",19)
	all.pressed.connect(_ask_reset.bind(true))
	var done := _button(self,"完成",Rect2(1099,890,132,51),"primary")
	done.icon = H.icon("check",21)
	done.name = "Back"
	done.pressed.connect(cancel)
	H.pic(self,H.icon("quill",23),Rect2(303,903,23,23),NOTE).name = "HintIcon"
	_heading_extra = H.label(self,"",Rect2(337,888,603,55),17,NOTE,"sans")

func _glyph(id: String,px: int) -> Texture2D:
	var path: String = {"person":"M15 8a4 4 0 11-8 0 4 4 0 118 0M3 20a8 7 0 0115-2M19 5q5 4 0 8M17 7q2 2 0 4","display":"M3 4h18v13H3z M8 21h8 M12 17v4","mouse":"M5 9a7 7 0 0114 0v6a7 7 0 01-14 0zM12 3v5","access":"M12 7a2.4 2.4 0 110-4.8A2.4 2.4 0 0112 7M3 8l9 2 9-2M12 10v4l-5 7M12 14l5 7","note":"M5 3h14a3 3 0 013 3v8a3 3 0 01-3 3h-3l-5 4v-4H5a3 3 0 01-3-3V6a3 3 0 013-3ZM7 8h10M7 12h6"}.get(id,"")
	return H.icon(id,px) if path.is_empty() else H.svg('<path d="'+path+'" stroke="white" fill="none" stroke-width="1.6" stroke-linecap="round"/>',px,px,"0 0 24 24")

func _open_domain() -> void:
	_activate(7)

func _exit_menu() -> void:
	var sheet = Sheet.create(self,"离开游戏","","",Callable(),314,"")
	sheet.cancel.text = "返回设置"
	for i in 2:
		var target := "title" if i==0 else "quit"
		sheet.button("回到标题" if i==0 else "退出游戏",Rect2(47+i*322,125,303,52),func() -> void:
			sheet.dismiss()
			_ask_departure(target))

const SEARCH_TERMS := {
	"攻略模式":"路线 角色 自动选择 仅提示 流程图 攻略目标 蓝钻 回收",
	"动态立绘与 CG":"动态立绘CG 动态 CG 立绘 事件图 动效 静态 原画 眨眼 口型 插画",
	"动态效果":"动效 动画 性能 画质 自动 高质量 低负载 原画 关闭 立绘 眨眼 嘴型 口型 事件插画 CG",
	"标题画面":"标题背景 标题图 动态标题 主菜单 首页 风中的阳伞 已解锁 换图",
	"角色片尾":"原版职员表 角色影片 日和子 日文版","画面演出效果":"参考手动演出模式 整章跳过",
	"参考音效":"参考试听 原音量未标定 下次新开生效","转场加速键":"快进修饰键 Ctrl Shift 按住 转场 演出 快速交接",
	"跳过转场演出":"允许按住修饰键快速交接演出","语音不中断":"继续播放语音",
	"操作音效":"按钮 点击 确认 返回 界面音效","悬停提示音":"悬停 移入 掠过 音效","背景音乐":"BGM 音量","快进范围":"跳过 未读 skip","章节标题时长":"章名 章节名","窗口尺寸":"分辨率 窗口大小 1440 1080","显示模式":"全屏 窗口化","阅读字体":"字型 黑体 宋体 楷体","对白背景色":"底色 颜色","底部工具栏":"底栏 菜单 按钮","对话注释":"气泡 便签","文字描边":"黑边","单页停留时间":"秒 时长","多页翻页间隔":"翻页 时间","悬停唤回章名":"章节名 章节提示","显示方式":"气泡 便签 图标","气泡不透明度":"透明度 背景","对白背景不透明度":"背景 透明度","右键操作":"菜单","白色描边":"描边 白边","动效与指针":"光标 动画","减少动态效果":"动画","阅读进度":"通关 存档","界面音量":"提示音 试听","语音音量":"配音 试听 音量","内容分级":"全年龄 R18"}
func _search_for(words: String) -> void:
	var query := words.strip_edges().to_lower()
	var count := 0
	if not query.is_empty():
		# Pages append their targets in order. Index each label once and
		# keep a live button only while the same target remains a hit.
		for id in _targets.size():
			var item: Array = _targets[id]
			var i: int = item[0]
			if id == _search_terms.size():
				var terms := "%s %s %s %s" % [TABS[i],ENGLISH[i],item[1],SEARCH_TERMS.get(item[1],"")]
				_search_terms.append(terms.to_lower())
			if not query in _search_terms[id]:
				continue
			var key := "Result%d" % id
			var jump := _found.get_node_or_null(key) as Button
			if jump == null:
				jump = _button(_found,TABS[i]+"　·　"+item[1],Rect2(7,7+44*count,355,41),"back")
				jump.name = key
				jump.alignment = HORIZONTAL_ALIGNMENT_LEFT
				jump.pressed.connect(_found_target.bind(jump,i,item[2]))
			if jump.get_index() != count:
				_found.move_child(jump, count)
			jump.position.y = 7 + 44 * count
			count += 1
			if count >= 13: break
	if count == 0 and not query.is_empty():
		var empty := _found.get_node_or_null("Empty") as Button
		if empty == null:
			empty = _button(_found,"未找到相符的设置",Rect2(7,7,355,41),"back")
			empty.name = "Empty"
			empty.disabled = true
			empty.focus_mode = FOCUS_NONE
			_found.move_child(empty, 0)
		count = 1
	while _found.get_child_count() > count:
		var child := _found.get_child(-1)
		_found.remove_child(child)
		child.queue_free()
	H.rect(_found,592,78,369,14+44*count)
	_found.visible = count>0

func _found_target(button: Button, index: int, target: Control) -> void:
	if not button.is_visible_in_tree() or button.get_parent() != _found or not can_process():
		return
	_end_search()
	_activate(index)
	if target != null and target.is_visible_in_tree():
		target.grab_focus()

func _end_search() -> void:
	_search.clear()
	_found.hide()

func _activate(index: int) -> void:
	if index >= _pages.size():
		_ensure_pages()
	if index != _active:
		_stop_activity()
	_active = index
	for i in TABS.size():
		_tabs[i].set_pressed_no_signal(i == index)
		if i < _pages.size():
			_pages[i].visible = i==index
	_heading_extra.text = HINTS[index]
	_refresh()

func _toolbar(page: Control,words: String,x: float,w: float,icon: String,action: Callable) -> Button:
	var b := _button(page,words,Rect2(x,116,w,44),"back")
	b.icon = H.icon(icon,17) if icon != "" else null
	b.pressed.connect(action)
	return b

func _build_page(index: int) -> void:
	var page := Control.new()
	page.name = ENGLISH[index].replace(" ","")
	page.mouse_filter = MOUSE_FILTER_IGNORE
	page.size = Vector2(1280,960)
	page.hide()
	add_child(page)
	if _departure != null:
		move_child(page,_departure.get_index())
	_pages.append(page)
	var t := H.label(page,TABS[index],Rect2(303,106,0,59),32,INK)
	H.label(page,ENGLISH[index],Rect2(318+t.get_combined_minimum_size().x,112,232,55),20,NOTE,"roman")
	_targets.append([index,"分类",_tabs[index]])
	if index==REMAKE_TAB:
		_build_remake(page)
		return
	_toolbar(page,"重置本页",1101,134,"loop",_ask_reset.bind(false)).name="ResetPage"
	match index:
		1,9:
			var preview = Trial.new()
			preview.mount(self,page,index==9)
			if index==1: _preview = preview
			else: _notes = preview
		2: _toolbar(page,"章名预览",940,151,"book",func() -> void: _preview.trial(true))
		3:
			_toolbar(page,"界面音效",762,146,"music",_tones).name = "SoundEffects"
			_toolbar(page,"语音音量试听",912,180,"sound",_audition_for.bind("voice_volume",""))
		4:
			for i in 2:
				_toolbar(page,"全体静音" if i==0 else "全部开启",786+151*i,147,"mute" if i==0 else "sound",_mute_all.bind(i==0))
			for i in CHARACTERS.size():
				_voice_card(page,i)
			return
		6:
			for i in 2:
				var tab := _button(page,"键盘" if i==0 else "手柄",Rect2(885+98*i,116,98,41),"check")
				tab.toggle_mode = true
				_device_tabs.append(tab)
				tab.pressed.connect(_select_device.bind(i))
		8: _toolbar(page,"动效与指针",915,179,"feather",MotionSheet.open.bind(self))
	for col in 2:
		_column(page,index,col)

func _column(page: Control,index: int,col: int) -> void:
	var entries: Array = GROUPS[index][col]
	var y := 519.0 if index==1 else 389.0 if index==9 else 184.0
	var height := (871.0 if index==1 else 846.0)-y
	var head := 37.0 if index==1 else 75.0 if index in [6,9] else 90.0
	var left := 303.0+475*col
	var board := Panel.new()
	board.mouse_filter = MOUSE_FILTER_IGNORE
	page.add_child(board)
	H.rect(board,left,y,453,height)
	if index == 1:
		board.add_theme_stylebox_override("panel",StyleBoxEmpty.new())
		_rule(board,Rect2(0,6,3,16),RED)
		H.label(board,entries[0],Rect2(13,0,390,27),17,INK,"sans")
	else:
		var surface := H.box(Color("#fcfeffed"),Color("#bad4e38a"),1,11,4)
		surface.shadow_color = Color("#30688d13")
		board.add_theme_stylebox_override("panel",surface)
		_wash(board,Rect2(2,2,449,head-2),Color("#e0f2ff9e"))
		H.pic(board,_glyph(entries[2],25),Rect2(24,head/2-13,25,25),INK)
		H.label(board,entries[0],Rect2(62,head/2-30,368,35),24,INK,"sans")
		H.label(board,entries[1],Rect2(62,head/2+4,368,27),15,NOTE,"sans")
	var stride := (height-head)/(entries.size()-3)
	for n in range(3,entries.size()):
		var row := Control.new()
		row.mouse_filter = MOUSE_FILTER_IGNORE
		board.add_child(row)
		H.rect(row,0,head+stride*(n-3),453,stride)
		if n > 3: _rule(row,Rect2(16,0,420,1),Color("#c8dfeb87"))
		if index == 6:
			_key_row(row,entries[n])
			continue
		var caption: String = entries[n][0]
		var key: String = entries[n][1]
		row.name = key
		var left_pad := 3 if index==1 else 21
		if key == "hint":
			H.label(row,caption,Rect2(left_pad,0,411,stride),16,NOTE,"sans")
			continue
		if key == "motion":
			var open := _toolbar(row,caption,left_pad,165,"feather",MotionSheet.open.bind(self))
			open.position.y = stride/2-22
			_targets.append([index,caption,open])
			continue
		if key == "progress_hint":
			_progress_status(row)
			continue
		if key in ["motion_quality","motion_title"]:
			H.label(row,caption,Rect2(left_pad,7,118,38),19,INK,"sans")
		elif key.begins_with("np_"):
			H.label(row,caption.get_slice("·",1),Rect2(left_pad,stride/2-24,0,27),18,INK,"sans")
			H.label(row,"明日香篇",Rect2(left_pad,stride/2+2,0,22),15,NOTE,"sans")
		elif STORY_NOTES.has(key):
			H.label(row,caption,Rect2(left_pad,stride/2-25,0,28),19,INK,"sans")
			H.label(row,STORY_NOTES[key],Rect2(left_pad,stride/2+3,0,23),15,NOTE,"sans")
		else:
			var caption_size := 17 if key in ["dialogue_transparency","chapter_duration","auto_delay","note_duration","note_interval"] else 19
			H.label(row,caption,Rect2(left_pad,0,0,stride),caption_size,INK,"sans")
		var focus := _row_control(row,index,caption,key)
		if focus != null:
			_targets.append([index,caption,focus])

func _progress_status(_parent: Control) -> void:
	pass

func _progress_control(_parent: Control,_key: String) -> Control:
	return null

func _row_control(row: Control,index: int,caption: String,key: String) -> Control:
	var y := row.size.y/2.0-19
	if OS.has_feature("mobile") and key in ["window_mode", "size", "remember_position"]:
		H.label(row,"全屏" if key == "window_mode" else "由系统管理",Rect2(180,0,249,row.size.y),17,NOTE,"sans",HORIZONTAL_ALIGNMENT_RIGHT)
		return null
	match key:
		"motion_quality":
			y = 7.0
			var quality_note := _motion_note(row)
			_sync.append(func() -> void: quality_note.text = _quality_note())
		"motion_title":
			return _title_control(row)
		"domain","rating":
			return _progress_control(row,key)
		"size":
			_window_size = _button(row,"",Rect2(225,y-1,207,40),"secondary")
			_window_size.icon = H.icon("down",16)
			_window_size.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			_window_size.pressed.connect(_choose_size)
			return _window_size
		"subtitles","system_voice","ui_voice":
			var hint := "影片内嵌，无法单独关闭" if key=="subtitles" else "未提供独立音源"
			H.label(row,hint,Rect2(171,0,259,row.size.y),16,NOTE,"sans",HORIZONTAL_ALIGNMENT_RIGHT)
			return null
		"chapter_duration":
			var select := _button(row,"",Rect2(224,y-1,207,40),"secondary")
			select.icon = H.icon("down",16)
			select.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			select.pressed.connect(_chapter_menu)
			_sync.append(func() -> void: select.text = LABELS.chapter_duration[OPTIONS.chapter_duration.find(_values.chapter_duration)])
			return select
	if OPTIONS.has(key):
		var options: Array = OPTIONS[key]
		var titles: Array = LABELS.get(key,options)
		var px := 15 if key in ["auto_save","right_click","note_mode"] else 17
		var limit := 435.0 if index!=1 else 448.0
		var width := 0.0
		var sizes := []
		for title in titles:
			var part := maxf(49 if options.size()==4 else 52,H.sans().get_string_size(str(title),HORIZONTAL_ALIGNMENT_LEFT,-1,px).x+15)
			sizes.append(part)
			width += part
		var x := limit-width
		var primary: Button
		for i in options.size():
			# Size each segment with the same font used for its width above.
			var b := _button(row,"",Rect2(x,y,sizes[i],38),"check")
			b.name = "Option%d"%i
			b.accessibility_name = caption+"　"+str(titles[i])
			b.toggle_mode = true
			H.font(b,px,INK,"sans")
			b.text = str(titles[i])
			b.pressed.connect(_change.bind(key,options[i]))
			_sync.append(func() -> void:
				b.set_pressed_no_signal(_current(key)==options[i])
				if STORY_DEFAULTS.has(key): b.disabled = not _story_available(key))
			x += sizes[i]
			if i==0: primary=b
		return primary
	if STORY_DEFAULTS.get(key) is bool or _values.get(key) is bool:
		var toggle := _button(row,"",Rect2(343 if index!=1 else 355,y-2,92,42),"back")
		toggle.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		for state in ["normal","hover","focus","pressed","hover_pressed"]:
			toggle.add_theme_color_override("icon_"+state+"_color",Color.WHITE)
		toggle.accessibility_name = caption
		toggle.pressed.connect(_toggle.bind(key))
		if key == "skip_effects": toggle.tooltip_text = "按住转场加速键时加快演出衔接"
		_sync.append(func() -> void:
			var enabled := _get_switch(key)
			toggle.text = "开" if enabled else "关"
			toggle.icon = UI.switch_icon(enabled)
			if STORY_DEFAULTS.has(key): toggle.disabled = not _story_available(key))
		return toggle
	var audio := index==3
	var right := 364.0 if audio else 444.0 if index==1 else 433.0
	var start := 104.0 if audio else 158.0 if index==1 else 180.0
	if key == "dialogue_transparency": start = 148
	if audio: _sound_tools(row,key,"",367,y)
	return _range_row(row,key,caption,start,right,y)

func _motion_note(row: Control) -> Label:
	var note := H.label(row,"",Rect2(21,47,411,25),15,NOTE,"sans")
	note.name = "Detail"
	return note

func _quality_note() -> String:
	if _values.reduce_motion:
		return "已开启「减少动态效果」，当前使用原画。"
	if not _values.motion_art and _values.motion_quality!="off":
		return "立绘和 CG 已关闭动效，可在「重制版功能」开启。"
	match _values.motion_quality:
		"high": return "优先呈现细致的表情和动作。"
		"low": return "简化人物与插画的动作，减轻设备负担。"
		"off": return "关闭新增动效，保留原有剧情演出。"
	return "按设备性能调整动效，选择「原画」可关闭。"

func _motion_domain() -> String:
	if _active != 0 or not is_visible_in_tree() or hub == null or not is_instance_valid(hub.host):
		return ""
	if hub.host._progress_modes.busy or not MotionBridge.title_ready(hub.host):
		return ""
	return hub.host.settings_path()

func _title_choices() -> Dictionary:
	var choices := {"auto":"风中的阳伞"}
	if not _motion_domain().is_empty():
		for scene: Dictionary in MotionBridge.title_choices(hub.host):
			var id: Variant = scene.get("id")
			var label: Variant = scene.get("label")
			if id is String and id in TitleEndings.IDS and label is String and not label.is_empty():
				choices[id] = label
	return choices

func _title_control(row: Control) -> Button:
	var pick := _button(row,"",Rect2(142,6,290,40),"secondary")
	pick.name = "TitleChoice"
	pick.icon = H.icon("down",16)
	pick.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	H.font(pick,18,INK,"sans")
	pick.pressed.connect(_title_menu.bind(pick))
	var note := _motion_note(row)
	var refresh := func() -> void:
		var choices := _title_choices()
		pick.disabled = _motion_domain().is_empty()
		pick.text = choices.get(_values.motion_title,choices.auto)
		pick.accessibility_name = "标题画面　"+pick.text
		if pick.disabled:
			note.text = "正在读取进度……"
			if hub != null and is_instance_valid(hub.host) and hub.host._title_data_initialized and not hub.host._progress_modes.busy:
				note.text = "目前无法更换标题画面。"
		elif _values.reduce_motion or _values.motion_quality == "off":
			note.text = "已保留选择，动效关闭时显示「风中的阳伞」。"
		elif choices.size() == 1:
			note.text = "完成本篇结局后，可在这里更换标题画面。"
		else:
			note.text = "当前进度已解锁 %d 幅新画面。"%(choices.size()-1)
	# The first layout precedes hub binding. Listen once after the host exists.
	# Refresh only this row, even if the player stays on Display during startup.
	_sync.append(func() -> void:
		if hub != null and is_instance_valid(hub.host) and not hub.host.ready_to_play.is_connected(refresh):
			hub.host.ready_to_play.connect(refresh)
			hub.host.progress_mode_changed.connect(refresh.unbind(1))
		refresh.call())
	return pick

func _title_menu(pick: Button) -> void:
	var domain := _motion_domain()
	if domain.is_empty() or _departure.visible or hub.host.has_node("SystemSheet"):
		return
	var choices := _title_choices()
	var selected: String = _values.motion_title if choices.has(_values.motion_title) else "auto"
	var rows := ceili(choices.size()/2.0)
	var height := 224.0+56.0*rows
	var sheet = Sheet.create(self,"标题画面","","",Callable(),height,"Title")
	sheet.prior = pick
	sheet.cancel.text = "返回"
	sheet.cancel.icon = H.icon("back",20)
	# Even a programmatic progress change must retire an old list.
	hub.host.progress_mode_changed.connect(Callable(sheet,"dismiss").unbind(1),CONNECT_ONE_SHOT)
	var detail := "完成本篇结局后可解锁更多画面。"
	if choices.size() == TitleEndings.IDS.size()+1:
		detail = "本篇标题画面已全部解锁。"
	if _values.reduce_motion or _values.motion_quality == "off":
		detail = "重新开启动效后，所选画面生效。"
	H.label(sheet.card,detail,Rect2(44,height-74,455,48),17,NOTE,"sans")
	var buttons: Array[Button] = []
	var current: Button
	for id: String in choices:
		var i := buttons.size()
		var bounds := Rect2(44+322*(i%2),112+56*floori(i/2.0),310 if choices.size()>1 else 632,46)
		var action := _select_title.bind(sheet,domain,id)
		var button: Button = sheet.button(choices[id],bounds,action,"red" if selected==id else "normal")
		button.name = "Title_"+id
		button.accessibility_name = ("已选　" if selected==id else "")+str(choices[id])
		if selected == id:
			current = button
			button.icon = H.icon("check",18)
		buttons.append(button)
	for i in buttons.size():
		var item := buttons[i]
		var below: Button = buttons[mini(i+2,buttons.size()-1)] if floori(i/2.0) < rows-1 else sheet.cancel
		item.focus_neighbor_bottom = item.get_path_to(below)
		item.focus_neighbor_top = item.get_path_to(buttons[i-2] if i>=2 else sheet.card.get_node("Close"))
		if i%2 == 1:
			item.focus_neighbor_left = item.get_path_to(buttons[i-1])
			buttons[i-1].focus_neighbor_right = buttons[i-1].get_path_to(item)
	current.grab_focus()

func _select_title(sheet,domain: String,id: String) -> void:
	if sheet.finished:
		return
	sheet.dismiss()
	if domain != _motion_domain():
		_refresh()
		return
	_change("motion_title",id)

func _chapter_menu() -> void:
	var panel = Sheet.create(self,"章节标题时长","","",Callable(),335,"")
	panel.cancel.text="取消"
	for i in 4:
		var value: int = OPTIONS.chapter_duration[i]
		panel.button(LABELS.chapter_duration[i],Rect2(47+315*(i%2),112+floori(i/2.0)*60,302,47),func() -> void:
			panel.dismiss()
			_change("chapter_duration",value),"red" if value == _values.chapter_duration else "normal")

# Story settings already have a domain, validation and persistence in Player.
# Keep them out of _values and formal_ui so opening or switching pages cannot
# create a second stored value. In particular NP's missing override is distinct.
func _story_available(key: String) -> bool:
	if hub == null or hub.host._progress_modes.busy:
		return false
	return not EFFECT_FIELDS.has(key) or hub.host._reference_effect_context.configured()

func _current(key: String) -> Variant:
	if not STORY_DEFAULTS.has(key):
		return _values[key]
	if hub == null:
		return STORY_DEFAULTS[key]
	var player = hub.host
	if key.begins_with("np_"):
		var override: Variant = player._np_settings.get(key.trim_prefix("np_"))
		return 0 if override == null else (1 if override else 2)
	if EFFECT_FIELDS.has(key):
		var cfg: Dictionary = player._reference_effect_context.configuration()
		if cfg.is_empty(): return null
		var word: int = cfg[EFFECT_FIELDS[key]]
		return word if key=="effect_modifier" else word!=0
	match key:
		"credits_presentation": return player._credits_mode
		"continue_voice": return player._continue_voice
		"reference_audio": return player._reference_audio_settings.get("mode")=="reference_approximate"
	return null

func _set_story(key: String, value: Variant) -> void:
	if not _story_available(key) or _current(key)==value:
		return
	var player = hub.host
	if key.begins_with("np_"):
		player._set_np_setting(value,key.trim_prefix("np_"))
	elif EFFECT_FIELDS.has(key):
		player._update_reference_effect_setting(EFFECT_FIELDS[key],int(value))
	else:
		match key:
			"credits_presentation": player._select_credits_mode(OPTIONS[key].find(value))
			"continue_voice": player._save_voice_setting(value)
			"reference_audio": player._toggle_reference_audio(value)

func _get_switch(key: String) -> bool:
	return _current(key)==true

func _toggle(key: String) -> void:
	_change(key,not _get_switch(key))

func _shown(key: String, value: float) -> float:
	if key=="dialogue_transparency": return (1.0-value)*100
	return value*100 if LIMITS.get(key,[0,100,1,"%"])[3]=="%" else value

# Show each step immediately. A finished drag is one edit, including when
# the slider loses the pointer before Godot sends drag_ended.
func bind_range_drag(meter: HSlider, key: String) -> void:
	meter.drag_started.connect(_start_drag.bind(key, meter))
	meter.drag_ended.connect(func(_changed: bool):
		if meter == _drag_meter: finish_drag())
	meter.visibility_changed.connect(func():
		if meter == _drag_meter and not meter.is_visible_in_tree(): finish_drag())
	meter.gui_input.connect(_range_input.bind(meter))

func _range_input(event: InputEvent, meter: HSlider) -> void:
	# Mouse capture may outlast a focus change or a closed modal. Do not
	# let an old motion become a new, immediately persisted edit.
	if event is InputEventMouseMotion:
		if meter == _drag_meter and (event.button_mask & MOUSE_BUTTON_MASK_LEFT) != 0:
			return
	elif not (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and event.is_canceled()):
		return
	if meter == _drag_meter:
		finish_drag()
	meter.accept_event()

func _start_drag(key: String, meter: HSlider) -> void:
	finish_drag()
	_drag_key = key
	_drag_meter = meter
	_drag_start = _values[key]

func dragging(key: String) -> bool:
	return key == _drag_key

func finish_drag() -> void:
	if _drag_key.is_empty():
		return
	var key := _drag_key
	_drag_key = ""
	if is_instance_valid(_drag_meter) and _drag_meter is UI.SystemSlider \
			and _drag_meter.get_theme_icon("grabber") == _drag_meter.held_thumb:
		_drag_meter._show_rest()
	_drag_meter = null
	if _values[key] != _drag_start:
		range_committed.emit(key, _values[key])

func _notification(what: int) -> void:
	if _drag_key.is_empty():
		return
	match what:
		NOTIFICATION_WM_WINDOW_FOCUS_OUT, NOTIFICATION_WM_CLOSE_REQUEST, NOTIFICATION_APPLICATION_PAUSED, NOTIFICATION_PAUSED, NOTIFICATION_EXIT_TREE:
			finish_drag()
		NOTIFICATION_VISIBILITY_CHANGED:
			if not is_visible_in_tree():
				finish_drag()

func _apply_range(key: String, number: float) -> void:
	var spec: Array = LIMITS.get(key,[0,100,1,"%"])
	number = clampf(snappedf(number,spec[2]),spec[0],spec[1])
	if key == "dialogue_transparency":
		_change(key,(100.0-number)/100.0)
	elif spec[3]=="%":
		_change(key,number/100.0)
	elif _values[key] is int:
		_change(key,roundi(number))
	else:
		_change(key,number)

# Page opens and profile loads still refresh everything. A live slider only
# needs its numeric display and the sound controls that depend on its value.
func _watch_range(keys: Array, update: Callable) -> void:
	_sync.append(update)
	for key: String in keys:
		if not _range_updates.has(key):
			_range_updates[key] = []
		_range_updates[key].append(update)

func _range_row(parent: Control,key: String,caption: String,left: float,right: float,y: float) -> Control:
	var spec: Array = LIMITS.get(key,[0,100,1,"%"])
	var meter := _slider(parent,Rect2(left,y+3,right-left-76,32),Vector3(spec[0],spec[1],spec[2]))
	meter.name = "Slider"
	meter.accessibility_name = caption
	meter.gui_input.connect(func(event: InputEvent) -> void:
		if event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_LEFT and event.double_click \
				and event.pressed and not event.is_canceled():
			for options: Dictionary in _groups:
				if options.has(key):
					_change(key,options[key])
					meter.accept_event()
					break)
	var value := _button(parent,"",Rect2(right-68,y+1,68,36),"secondary")
	value.name = "Value"
	value.accessibility_name = "精确调整"+caption
	H.font(value,15,INK,"sans")
	value.pressed.connect(_exact.bind(key,caption))
	bind_range_drag(meter, key)
	meter.value_changed.connect(func(n: float) -> void: _apply_range(key,n))
	_watch_range([key], func() -> void:
		var n := snappedf(_shown(key,_values[key]),spec[2])
		meter.set_value_no_signal(n)
		value.text = str(n).trim_suffix(".0")+spec[3])
	return meter

func _exact(key: String,caption: String) -> void:
	var spec: Array = LIMITS.get(key,[0,100,1,"%"])
	var panel = Sheet.create(self,"精确调整　"+caption,"","应用",Callable(),350,"")
	var current := snappedf(_shown(key,_values[key]),spec[2])
	var edit: LineEdit = panel.editor(str(current).trim_suffix(".0"),10,"输入数值")
	H.rect(edit,162,146,394,52)
	edit.alignment = HORIZONTAL_ALIGNMENT_CENTER
	edit.select_all()
	var note: Label = panel.label("范围 %s～%s%s　　步长 %s" % [spec[0],spec[1],spec[3],spec[2]],Rect2(165,199,460,40),18)
	var check := func(s: String) -> void:
		var v := s.strip_edges().to_float()
		panel.accept.disabled = not s.strip_edges().is_valid_float() or not is_finite(v) or v<spec[0] or v>spec[1] or not is_equal_approx(snappedf(v,spec[2]),v)
		note.add_theme_color_override("font_color",Color("#ac4245") if panel.accept.disabled else NOTE)
	edit.text_changed.connect(check)
	for direction in [-1,1]:
		panel.button("−" if direction < 0 else "＋",Rect2(85 if direction<0 else 579,146,54,52),func() -> void:
			var next := clampf(snappedf(edit.text.to_float()+direction*spec[2],spec[2]),spec[0],spec[1])
			edit.text = str(next).trim_suffix(".0")
			check.call(edit.text))
	panel.on_accept = func() -> void: _apply_range(key,edit.text.to_float())

func _key_row(row: Control,index: int) -> void:
	var title: String = Bindings.TITLES[index]
	var y := row.size.y/2.0-19
	var b := _button(row,title,Rect2(9,y-1,434,40),"back")
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	H.font(b,19,INK,"sans")
	b.pressed.connect(_bind_input.bind(index))
	var code := H.label(b,"",Rect2(315,2,105,36),16,INK,"sans",HORIZONTAL_ALIGNMENT_CENTER)
	code.clip_text = true
	code.add_theme_stylebox_override("normal",H.box(Color("#ffffffcc"),H.RULE,1,4))
	b.name = "Bind%d" % index
	_binding_buttons[index] = code
	_targets.append([6,title,b])

func _select_device(i: int) -> void:
	_device = "keyboard" if i==0 else "gamepad"
	_refresh()

func _voice_card(page: Control,i: int) -> void:
	var character: String = CHARACTERS[i][1]
	var stem: String = CHARACTERS[i][0]
	var key := _character_key("volume",character)
	var card := Panel.new()
	card.name = "Role_"+stem
	card.mouse_filter = MOUSE_FILTER_IGNORE
	page.add_child(card)
	H.rect(card,303+475*floori(i/4.0),184+170*(i%4),453,152)
	var surface := H.box(Color("#fcfeffed"),Color("#aed0e08a"),1,10,3)
	surface.shadow_color = Color("#30688d13")
	card.add_theme_stylebox_override("panel",surface)
	var icon := H.pic(card,H.sticker("kyo" if stem=="miyako" else stem),Rect2(15,21,103,111))
	icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	if stem=="bird": H.rect(icon,49,52,38,44)
	H.label(card,character,Rect2(130,31,224,44),25,INK)
	_sound_tools(card,key,character,363,32)
	var slider := _range_row(card,key,character,125,431,80)
	_targets.append([4,character,slider])

func _mute_all(muted: bool) -> void:
	for pair in CHARACTERS:
		_change(_character_key("muted",pair[1]),muted)

func _tones() -> void:
	_audition.stop()
	AudioSheet.open(self)

func _sound_tools(parent: Control,key: String,speaker: String,x: float,y: float) -> void:
	var mute := _button(parent,"",Rect2(x,y,34,39),"back")
	mute.name = "Mute"
	mute.set_meta("ui_tone","silent")
	var muted_key := _character_key("muted",speaker)
	if speaker.is_empty():
		mute.pressed.connect(_toggle_volume.bind(key))
	else:
		mute.pressed.connect(_toggle.bind(muted_key))
	var play := _button(parent,"",Rect2(x+36,y,35,39),"back")
	play.name = "Audition"
	play.set_meta("ui_tone","silent")
	play.icon = H.icon("start",16)
	play.tooltip_text = "用提示音试听此声道" if speaker=="其他角色" or (speaker.is_empty() and key not in ["voice_volume","ui_volume"]) else "试听"
	play.pressed.connect(_audition_for.bind(key,speaker))
	var dependencies := [key]
	if key != "master_volume": dependencies.append("master_volume")
	if not speaker.is_empty(): dependencies.append_array(["voice_volume", muted_key])
	_watch_range(dependencies, func() -> void:
		var quiet: bool = _values[key] <= 0.0 if speaker.is_empty() else _values[muted_key]
		mute.tooltip_text = "恢复音量" if quiet else "静音"
		mute.icon = H.icon("mute" if quiet else "sound",17)
		mute.accessibility_name = mute.tooltip_text
		play.disabled = quiet or _values.master_volume <= 0 or _values[key] <= 0 or (not speaker.is_empty() and _values.voice_volume<=0))

func _toggle_volume(key: String) -> void:
	if _values[key] > 0:
		_prior_volumes[key] = _values[key]
		_change(key,0.0)
	else:
		_change(key,_prior_volumes.get(key,_groups[3][key]))

func _audition_for(key: String,speaker: String) -> void:
	if key == "ui_volume":
		_audition.stop()
		if not FX.audition("ok") and hub != null: hub.ui.storage_feedback("请先开启操作音效和界面音量。")
		return
	FX.stop_audition()
	var kind: String = {"master_volume":"Master","music_volume":"Music","movie_volume":"Movie","se_volume":"Effect"}.get(key,"Voice")
	var stream: AudioStream
	if kind=="Voice" and speaker!="其他角色":
		var actor := "asuka"
		for pair in CHARACTERS:
			if pair[1] == speaker: actor = pair[0]
		var path := "res://system/assets/samples/%s.wav" % actor
		if ResourceLoader.exists(path,"AudioStream"): stream = load(path)
	else:
		stream = FX.sample({"Master":"gain","Music":"finish","Movie":"gain","Effect":"stamp"}.get(kind,"ok"))
	var stop := _audition.playing and _audition_kind==kind and _audition_character==speaker
	_audition.stop()
	if stop or stream==null:
		if stream == null and hub != null: hub.ui.storage_feedback("试听音源暂不可用。")
		return
	_audition_kind = kind
	_audition_character = speaker
	_audition.bus = "Formal"+kind if kind in ["Music","Movie","Effect"] and AudioServer.get_bus_index("Formal"+kind)>=0 else "Master"
	_audition.stream = stream
	if _update_audition_gain()>0:
		_audition.play()

func _update_audition_gain() -> float:
	var gain := 1.0
	if _audition_kind == "Voice":
		gain = float(_values.voice_volume)
		if not _audition_character.is_empty():
			gain *= 0.0 if _values[_character_key("muted",_audition_character)] else float(_values[_character_key("volume",_audition_character)])
	_audition.volume_linear = gain
	return gain

func _change(key: String,value: Variant, refresh := true) -> void:
	if key == "motion_quality" and (not value is String or value not in OPTIONS.motion_quality):
		return
	if key == "motion_title" and (not value is String or not _title_choices().has(value)):
		_refresh()
		return
	if STORY_DEFAULTS.has(key):
		_set_story(key,value)
		_refresh()
		return
	var previous: Variant = _values[key]
	_values[key] = value
	var mirror := ""
	var alternate: Variant
	if key=="note_mode":
		mirror = "dialogue_notes"
		alternate = value!="关闭"
	elif key=="dialogue_notes" and bool(value) != (_values.note_mode!="关闭"):
		mirror = "note_mode"
		alternate = "自动气泡" if value else "关闭"
	if not mirror.is_empty() and _values[mirror]!=alternate:
		_values[mirror] = alternate
		setting_changed.emit(mirror,alternate)
	if refresh:
		if _range_updates.has(key):
			for update: Callable in _range_updates[key]:
				update.call()
			_refresh_preview()
		else:
			_refresh()
	if previous != value:
		setting_changed.emit(key,value)

func refresh_window_size() -> void:
	if hub == null or not is_instance_valid(_window_size): return
	var window = hub.host._settings
	_window_size.text = window._format_size(window._windowed_size)
	_window_size.disabled = window._is_fullscreen()

func _refresh() -> void:
	if hub != null and hub.motion != null:
		hub.motion.apply_preferences(_values)
	for update in _sync:
		update.call()
	for i in _binding_buttons:
		_binding_buttons[i].text = Bindings.describe(_device,_values.bindings[_device][i])
	for i in _device_tabs.size():
		_device_tabs[i].set_pressed_no_signal((_device=="keyboard")== (i==0))
	refresh_window_size()
	get_node("HintIcon").visible = _values.show_tips
	_heading_extra.visible = _values.show_tips
	set_meta("reduce_motion",_values.reduce_motion)
	if _active==REMAKE_TAB and is_visible_in_tree():_refresh_remake()
	_refresh_preview()

func _refresh_preview() -> void:
	if _active==1: _preview.refresh()
	elif _active==9: _notes.refresh()
	if _audition.playing and _update_audition_gain()<=0: _audition.stop()

func _stop_activity() -> void:
	finish_drag()
	_audition.stop()
	FX.stop_audition()
	if _preview!=null: _preview.stop()
	if _notes!=null: _notes.stop()

func _ask_reset(all: bool) -> void:
	var detail := "恢复各页偏好和按键。保留存档、收藏、进度及内容分级。" if all else "将「%s」恢复为默认设置。" % TABS[_active]
	Sheet.create(self, "恢复默认设置？", detail, "恢复默认", _reset.bind(all))


func _reset(all: bool) -> void:
	_stop_activity()
	for i in _groups.size():
		if all or _active == i:
			for k: String in _groups[i]:
				if _values[k] != _groups[i][k]:
					_change(k, _groups[i][k], false)
	if hub != null:
		for i in GROUPS.size():
			if not all and _active != i: continue
			for column: Array in GROUPS[i]:
				for row: Variant in column.slice(3):
					if row is Array and STORY_DEFAULTS.has(row[1]):
						_set_story(row[1],STORY_DEFAULTS[row[1]])
	if hub != null and (all or _active == 0):
		hub.host._settings._select_size(4)
	_refresh()


func _build_departure() -> void:
	_departure = _wash(self, Rect2(0, 0, 1280, 960), Color("#17395e7a"))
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
	_departure_title.text = "回到标题画面？" if action == "title" else "退出游戏？"
	_departure_note.text = "未保存的阅读进度将丢失。" if hub!=null and hub.host._playing else ""
	_stop_activity()
	_departure.show()
	_departure_cancel.grab_focus()


func _confirm_departure() -> void:
	if not _departure.visible or _departure_committed:
		return
	_departure_committed = true
	_departure_cancel.disabled = true
	_departure_accept.disabled = true
	departure_confirmed.emit(_departure_action)


func _reset_departure() -> void:
	_departure.hide()
	_departure_action = ""
	_departure_committed = false
	_departure_cancel.disabled = false
	_departure_accept.disabled = false
	_focus_before_departure = null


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


func _bind_input(index: int) -> void:
	var device_name := "键盘" if _device == "keyboard" else "手柄"
	var panel = Sheet.create(self,"更改按键","请按下用于「%s」的%s按键。\nBackspace 清除绑定，Esc 取消。" % [Bindings.TITLES[index],device_name],"",Callable(),308,"Key binding")
	panel.cancel.text = "取消"
	panel.on_event = func(event: InputEvent) -> bool:
		if not (event is InputEventKey or event is InputEventJoypadButton):
			return false
		if not event.is_pressed() or event.is_echo() or event.is_canceled() or not Bindings.shortcut_event(event):
			return true
		var code := -1
		if event is InputEventKey and event.keycode == KEY_BACKSPACE:
			code = -1
		elif _device == "keyboard" and event is InputEventKey:
			if not Bindings.assignable(_device, event.keycode):
				return true
			code = event.keycode
		elif _device == "gamepad" and event is InputEventJoypadButton:
			if not Bindings.assignable(_device, event.button_index):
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


func _character_key(kind: String, speaker: String) -> String:
	return "character_%s/%s" % [kind, speaker]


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
	var item := UI.make_button(caption, variant, parent)
	item.position = rect.position
	item.size = rect.size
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

# This tab shares the current progress and the original guide. It neither
# stages a second set of choices nor owns an extra profile or audio player.
const REMAKE_TAB:=10
const REMAKE_ROUTES:=["asuka","kyo","hiyoko","naru","ai","kobato","misaki"]
const REMAKE_NAMES:={"asuka":"渡来明日香","kyo":"山科京","hiyoko":"玉泉日和子","naru":"凤鸣","ai":"香田亚衣","kobato":"羽田小鸠","misaki":"林田美咲"}
var _guide_entry:Button
var _guide_state_label:Label
var _guide_explain:Label
var _art_switch:Button
var _art_state:Label
var _art_link:Button
var _wheel:Control
var _postcard:Control
var _remake_face:TextureRect
var _mini_faces:={}
var _remake_hero:="@"

func _remake_card(page:Control,id:String,y:float)->Panel:
	var box:=Panel.new()
	page.add_child(box)
	box.name=id
	box.mouse_filter=MOUSE_FILTER_IGNORE
	H.rect(box,303,y,928,317)
	var paper:=H.box(Color("#fcfefff1"),Color("#abcfe8"),1,12,5)
	paper.shadow_color=Color("#22547818")
	box.add_theme_stylebox_override("panel",paper)
	_rule(box,Rect2(320,35,1,247),Color("#c5deee"))
	return box

func _remake_head(panel:Panel,title:String,sub:String,glyph:String)->void:
	H.pic(panel,H.icon(glyph,27),Rect2(355,42,27,27),H.RED)
	var caption:=H.label(panel,title,Rect2(394,26,0,58),30,INK,"hui",HORIZONTAL_ALIGNMENT_LEFT,2)
	H.label(panel,sub,Rect2(410+caption.get_combined_minimum_size().x,31,195,52),18,NOTE,"roman")
	_rule(panel,Rect2(355,92,533,1),Color("#c2dcea"))

func _build_remake(page:Control)->void:
	var g:=_remake_card(page,"RouteGuide",182)
	_remake_head(g,"攻略模式","Route Guide","map")
	_wheel=Control.new()
	g.add_child(_wheel)
	H.rect(_wheel,12,11,296,296)
	_wheel.mouse_filter=MOUSE_FILTER_IGNORE
	_guide_state_label=H.label(g,"",Rect2(355,112,541,38),22,INK,"sans")
	_guide_explain=H.label(g,"",Rect2(355,153,541,68),18,NOTE,"sans")
	_guide_explain.add_theme_constant_override("line_spacing",6)
	_guide_entry=_button(g,"打开攻略模式",Rect2(355,235,225,54),"primary")
	_guide_entry.name="OpenGuide"
	_guide_entry.icon=H.icon("map",21)
	_guide_entry.pressed.connect(_open_remake_guide)
	_targets.append([REMAKE_TAB,"攻略模式",_guide_entry])
	var a:=_remake_card(page,"Artwork",523)
	_remake_head(a,"动态立绘与 CG","Character Art","gallery")
	_postcard=Control.new()
	a.add_child(_postcard)
	H.rect(_postcard,12,11,296,296)
	_postcard.mouse_filter=MOUSE_FILTER_IGNORE
	_art_state=H.label(a,"",Rect2(355,112,531,38),22,INK,"sans")
	var note:=H.label(a,"开启后，支持动效的立绘和事件 CG 会呈现细微动作。\n关闭后使用原画，保留原有镜头、转场和配音。",Rect2(355,153,546,68),18,NOTE,"sans")
	note.add_theme_constant_override("line_spacing",6)
	_art_switch=_button(a,"",Rect2(350,233,142,55),"back")
	_art_switch.name="ArtSwitch"
	_art_switch.icon_alignment=HORIZONTAL_ALIGNMENT_RIGHT
	_art_switch.toggle_mode=true
	for state in ["normal","hover","focus","pressed","hover_pressed","disabled"]:
		_art_switch.add_theme_color_override("icon_"+state+"_color",Color.WHITE)
	_art_switch.pressed.connect(_flip_art)
	_art_link=_button(a,"动效质量",Rect2(702,233,188,55),"back")
	_art_link.name="ArtSettings"
	_art_link.icon=H.icon("right",18)
	_art_link.icon_alignment=HORIZONTAL_ALIGNMENT_RIGHT
	_art_link.pressed.connect(_art_options)
	_targets.append([REMAKE_TAB,"动态立绘与 CG",_art_switch])

func _compose_remake()->void:
	# Reuse the seven menu stickers and the default title texture. Build this
	# small illustration once on first visit, not during the Navel preflight.
	_wheel.draw.connect(func()->void:
		var center:=Vector2(148,148)
		_wheel.draw_circle(center,110,Color("#e7f5ff"))
		for radius:float in [70.,74.,104.,109.]:
			_wheel.draw_arc(center,radius,0,TAU,128,Color("#a5cee6"),1.,true)
		_wheel.draw_circle(center,69,Color("#ffffffea")))
	_remake_face=H.pic(_wheel,H.sticker("bird"),Rect2(109,119,78,58),H.RED)
	for i in REMAKE_ROUTES.size():
		var key:String=REMAKE_ROUTES[i]
		var phi:=TAU*i/float(REMAKE_ROUTES.size())
		var pt:=Vector2(148,148)+Vector2(sin(phi),-cos(phi))*108.
		var chip:=H.pic(_wheel,H.sticker(key),Rect2(pt-Vector2(36,36),Vector2(72,72)))
		chip.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		_mini_faces[key]=chip
	for j in 2:
		var frame:=Panel.new()
		_postcard.add_child(frame)
		frame.mouse_filter=MOUSE_FILTER_IGNORE
		H.rect(frame,26,52,244,188)
		frame.pivot_offset=frame.size*.5
		frame.rotation_degrees=7. if j==0 else -5.
		frame.position.y+=-9 if j==0 else 8
		frame.position.x+=5 if j==0 else -4
		var mat:=H.box(Color.WHITE,Color("#a6cbe3"),1,4,6)
		mat.shadow_color=Color("#09365728")
		frame.add_theme_stylebox_override("panel",mat)
		var canvas:=H.pic(frame,H.twin() if j==0 else H.texture_file("res://r40/parasol/background.png"),Rect2(8,8,228,171))
		canvas.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR
	var seal:=H.pic(_postcard,H.icon("quill",64),Rect2(206,181,64,64),Color("#237eae"))
	seal.rotation_degrees=8.

func _refresh_remake()->void:
	if _guide_entry==null or hub==null or not is_instance_valid(hub.host):return
	if _remake_face==null:_compose_remake()
	var player=hub.host
	var nav=player._navigation
	var hero:String=nav.flow_guide_hero()
	if _remake_hero!=hero:
		_remake_hero=hero
		var active:=REMAKE_NAMES.has(hero)
		_remake_face.texture=H.sticker(hero if active else "bird")
		_remake_face.self_modulate=Color.WHITE if active else H.RED
		if active:H.rect(_remake_face,93,93,110,110)
		else:H.rect(_remake_face,109,119,78,58)
		_remake_face.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		for key in _mini_faces:
			_mini_faces[key].self_modulate.a=1. if not active or key==hero else .58
	var auto_plan:bool=nav._route_atlas!=null and not nav._route_atlas.itinerary.is_empty()
	_guide_state_label.text="当前目标　"+REMAKE_NAMES[hero]+("  ·  自动选择" if auto_plan else "  ·  仅提示") if REMAKE_NAMES.has(hero) else "自由探索　·　尚未选择攻略目标"
	var unavailable:=_guide_block()
	_guide_entry.disabled=not unavailable.is_empty()
	_guide_entry.tooltip_text=unavailable
	_guide_explain.text="选择攻略目标后，剧情和流程图会提示路线与 CG。\n"+(unavailable if not unavailable.is_empty() else ("自动选择会定位到个人线起点，由你选章进入。" if nav.guide_unlocked() else "通关共通线第 166 章后解锁自动选择。"))
	var on:bool=_values.motion_art and _values.motion_quality!="off" and not _values.reduce_motion
	_art_switch.disabled=_values.reduce_motion
	_art_switch.set_pressed_no_signal(on)
	_art_switch.text="开启" if on else "关闭"
	_art_switch.icon=UI.switch_icon(on)
	_art_switch.accessibility_name="动态立绘与 CG　"+_art_switch.text
	_art_switch.tooltip_text=""
	_art_link.text="动效质量"
	if _values.reduce_motion:
		_art_state.text="已启用「减少动态效果」，当前使用原画"
		_art_switch.tooltip_text="请先在辅助功能中关闭「减少动态效果」。"
		_art_link.text="辅助功能"
	elif on:
		_art_state.text="动效已开启　·　"+str(LABELS.motion_quality[OPTIONS.motion_quality.find(_values.motion_quality)])
	elif _values.motion_quality=="off":
		_art_state.text="当前使用原画　·　开启时切换至自动画质"
	else:
		_art_state.text="当前使用原画　·　保留动效质量设置"

func _guide_block()->String:
	var host=hub.host
	if not host._title_data_initialized or not host._available or host._progress_modes.busy:
		return "进度载入后即可打开攻略模式。"
	if not host._navigation.uses_chapter_directory() or not host._navigation.flow_guide_available():
		return "当前进度的攻略资料暂不可用。"
	if host._playing and (host._state.get("kind")=="action" or host._replay_projection_active() or host._gallery_recall.active() or host._ota_opening_blocks_story_ui() or (host._prelude_active() and host._state.get("kind")!="line")):
		return "请在标题或正常阅读时打开攻略模式。"
	return ""

func _art_options()->void:
	var target:=8 if _values.reduce_motion else 0
	_activate(target)
	_tabs[target].grab_focus()

func _flip_art()->void:
	if _values.reduce_motion or hub.host._progress_modes.busy:
		_refresh_remake()
		return
	if _values.motion_quality=="off":
		_change("motion_art",true)
		_change("motion_quality","auto")
	else:
		_change("motion_art",not _values.motion_art)

func _open_remake_guide()->void:
	var host=hub.host
	if host._overlay!=host._settings or not _guide_block().is_empty():return
	var storage:Dictionary=hub._stored_page
	hub._stored_page={}
	host._close_overlay()
	if host._playing:host._open_navigation(true)
	else:host._open_title_flow()
	var flow=host._navigation._flow_screen
	if host._overlay!=host._navigation or flow==null or not flow.is_open() or flow._guide_button.disabled:
		_resume_remake(storage)
		_guide_explain.text="目前无法打开攻略模式，请返回标题后重试。"
		return
	flow._sheets.guide("",_resume_remake.bind(storage))

func _resume_remake(storage:Dictionary)->void:
	var host=hub.host
	if host._overlay==host._navigation:host._close_overlay()
	if host._overlay!=null:return
	host._open_overlay(host._settings)
	if host._overlay==host._settings:
		hub._stored_page=storage
		_activate(REMAKE_TAB)
		_guide_entry.grab_focus()
