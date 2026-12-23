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
const PREVIEW_BACKGROUND = preload("res://assets/bg63.png")
const TABS := ["画面", "文本", "音量", "角色语音", "鼠标"]
const PAGE_NAMES := ["DisplayScroll", "TextScroll", "AudioScroll", "VoiceScroll", "MouseScroll"]
const CHARACTERS := [
	["asuka", "渡来明日香"], ["hiyoko", "玉泉日和子"], ["miyako", "山科京"], ["naru", "凤鸣"],
	["kobato", "羽田小鸠"], ["ai", "香田亚衣"], ["misaki", "林田美咲"], ["", "未遇见"],
]
const DEFAULTS := {
	"window_mode": "窗口", "brightness": 1.0, "text_size": 28, "auto_delay": 3.5,
	"master_volume": 1.0, "ui_volume": 1.0, "voice_volume": 1.0,
	"wheel_up_log": false, "wheel_down_advance": false,
}
const READING_SAMPLES := [
	"嗯。没关系，你笑吧。那种眼神我早就习惯了。\n倒是你，怎么忽然抬起头来了？我顺着你的目光看过去，\n这才发现，刚才还藏在云里的那颗星，已经露出来了。",
	"你看，湖面上的光跟着风向那边去了。\n桥上的行人已经停下来说话，远处还能听见钟声。\n我们就在这儿多站一会儿吧。",
	"城墙外那段路亮了，比刚才好走一些。\n我在桥边等你。等你来，我们再沿着湖走回去。\n要是走累了，就去塔下坐一会儿。",
]
const INK := Color("#24344b")
const NOTE := Color("#61594b")
const LINE := Color("#aa9b85")
const RED := Color("#a63b2c")
const VOICE_ACTION_SIZE := Vector2(85, 33)
const VOICE_ACTION_ORIGIN := Vector2(246, 128)
const VOICE_ACTION_GAP := 8.0

@onready var _audition: AudioStreamPlayer = $Audition
@onready var _reader: Timer = $ReadingPreview

var _values: Dictionary = DEFAULTS.duplicate()
var _pages: Array[ScrollContainer] = []
var _tabs: Array[Button] = []
var _sync: Array[Callable] = []
var _active := -1
var _headline: Label
var _subtitle: Label
var _title_mark: ColorRect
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
	for record in CHARACTERS:
		if not record[0].is_empty():
			_values[_character_key("volume", record[1])] = 1.0
			_values[_character_key("muted", record[1])] = false


func _ready() -> void:
	_build_frame()
	_build_display(_new_page(0))
	_build_text(_new_page(1))
	_build_audio(_new_page(2))
	_build_voice(_new_page(3))
	_build_mouse(_new_page(4))
	_build_departure()
	_reader.timeout.connect(_next_read)
	_refresh()
	_activate(0)


func open_settings(initial_tab: String = "画面") -> void:
	show()
	_activate(maxi(TABS.find(initial_tab), 0))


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
		elif key == "window_mode" and incoming in ["窗口", "全屏"]:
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
	var head_font := SystemFont.new()
	head_font.font_names = PackedStringArray(["Bahnschrift", "Segoe UI", "Arial"])
	head_font.font_weight = 700
	head_font.font_stretch = 75
	_headline = _label(self, "Config", Rect2(72, 41, 330, 102), 84)
	_headline.add_theme_font_override("font", head_font)
	_subtitle = _label(self, "", Rect2(348, 84, 285, 48), 25)
	_title_mark = _wash(self, Rect2(329, 96, 2, 24), RED)
	_rule(self, Rect2(72, 148, 1138, 1), INK)
	_rule(self, Rect2(72, 147, 66, 3), RED)
	_wash(self, Rect2(72, 175, 184, 665), Color(1.0, 0.99, 0.965, 0.69))
	_rule(self, Rect2(249, 175, 1, 665), LINE)
	for index in TABS.size():
		var button := _button(self, TABS[index], Rect2(76, 195 + index * 61, 166, 50), "tab")
		button.name = "Nav" + str(index)
		button.toggle_mode = true
		button.pressed.connect(_activate.bind(index))
		_tabs.append(button)
	_rule(self, Rect2(80, 695, 150, 1), LINE)
	var title := _button(self, "回到标题画面", Rect2(76, 714, 166, 48), "tab")
	title.name = "ReturnToTitle"
	title.pressed.connect(_ask_departure.bind("title"))
	var quit_button := _button(self, "退出游戏", Rect2(76, 775, 166, 48), "primary")
	quit_button.name = "QuitGame"
	quit_button.pressed.connect(_ask_departure.bind("quit"))
	_rule(self, Rect2(72, 870, 1138, 1), INK)
	var back := _button(self, "‹  返回", Rect2(72, 887, 154, 45), "secondary")
	back.name = "Back"
	back.pressed.connect(cancel)


func _build_departure() -> void:
	_departure = _wash(self, Rect2(0, 0, 1280, 960), Color("#1d223879"))
	_departure.name = "Departure"
	_departure.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_departure.mouse_filter = MOUSE_FILTER_STOP
	_departure.mouse_force_pass_scroll_events = false

	var prompt := Panel.new()
	prompt.name = "Prompt"
	prompt.position = Vector2(360, 367)
	prompt.size = Vector2(560, 226)
	prompt.mouse_filter = MOUSE_FILTER_IGNORE
	prompt.add_theme_stylebox_override("panel", UI.card_box())
	_departure.add_child(prompt)
	_wash(prompt, Rect2(25, 28, 3, 35), RED)
	_departure_title = _label(prompt, "", Rect2(41, 24, 484, 48), 28)
	_departure_title.name = "Title"
	_departure_note = _label(prompt, "", Rect2(41, 83, 484, 36), 20, NOTE)
	_departure_note.name = "Note"

	_departure_cancel = _button(prompt, "取消", Rect2(226, 147, 132, 47), "tab")
	_departure_cancel.name = "Cancel"
	_departure_cancel.pressed.connect(cancel_departure)
	_departure_accept = _button(prompt, "确定", Rect2(374, 147, 146, 47), "primary")
	_departure_accept.name = "Accept"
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
	_departure_action = action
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
	scroll.position = Vector2(269, 171)
	scroll.size = Vector2(944, 684)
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
	stack.add_theme_constant_override("separation", 17)
	margin.add_child(stack)
	return stack


func _activate(index: int) -> void:
	if _active >= 0 and _active != index:
		_pages[_active].stop_scroll()
		_pages[_active].hide()
		_stop_activity()
	_active = index
	for i in _tabs.size():
		_tabs[i].set_pressed_no_signal(i == index)
	_headline.text = "Voice" if index == 3 else "Config"
	var title_width := _headline.get_theme_font("font").get_string_size(_headline.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 84).x
	_title_mark.position.x = 72.0 + title_width + 15.0
	_subtitle.position.x = _title_mark.position.x + 10.0
	_subtitle.text = TABS[index]
	_pages[index].show()


func _build_display(stack: VBoxContainer) -> void:
	var mode := _card(stack, "WindowMode", 104)
	_label(mode, "显示模式", Rect2(27, 21, 225, 57), 26)
	for index in 2:
		var choice: String = ["窗口", "全屏"][index]
		var toggle := _button(mode, choice, Rect2(347 + index * 228, 28, 200, 47), "check")
		toggle.name = "Windowed" if index == 0 else "Fullscreen"
		toggle.toggle_mode = true
		toggle.pressed.connect(func() -> void: _change("window_mode", choice))
		_sync.append(func() -> void: toggle.set_pressed_no_signal(_values.window_mode == choice))
	_slider_row(stack, "画面亮度", "brightness", Vector3(0.70, 1.20, 0.01), "percent")
	var preview := _card(stack, "DisplayPreview", 622)
	_label(preview, "画面预览", Rect2(27, 13, 270, 60), 25)
	_picture = TextureRect.new()
	_picture.name = "PreviewImage"
	_picture.texture = PREVIEW_BACKGROUND
	_picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_picture.mouse_filter = MOUSE_FILTER_IGNORE
	_picture.position = Vector2(111, 76)
	_picture.size = Vector2(696, 522)
	preview.add_child(_picture)


func _build_text(stack: VBoxContainer) -> void:
	_slider_row(stack, "对话字号", "text_size", Vector3(24, 32, 1), "pixels")
	_slider_row(stack, "自动阅读间隔", "auto_delay", Vector3(0.8, 8, 0.1), "seconds")
	var card := _card(stack, "TextPreview", 295)
	_label(card, "台词预览", Rect2(26, 18, 270, 58), 24)
	_test_read = _button(card, "开始试读", Rect2(699, 23, 182, 42), "secondary")
	_test_read.name = "StartReadingPreview"
	_test_read.toggle_mode = true
	_test_read.toggled.connect(_set_reading)
	_rule(card, Rect2(27, 85, 855, 1), LINE)
	_quote = _label(card, READING_SAMPLES[0], Rect2(29, 108, 842, 164), 28)
	_quote.name = "PreviewQuote"
	_quote.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_quote.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	_quote.add_theme_constant_override("line_spacing", 11)


func _build_audio(stack: VBoxContainer) -> void:
	_slider_row(stack, "主音量", "master_volume", Vector3(0, 1, 0.01), "percent")
	_slider_row(stack, "界面音量", "ui_volume", Vector3(0, 1, 0.01), "percent")
	_slider_row(stack, "语音音量", "voice_volume", Vector3(0, 1, 0.01), "percent")
	var card := _card(stack, "AudioPreview", 230)
	_label(card, "试音", Rect2(28, 16, 200, 48), 25)
	_rule(card, Rect2(28, 72, 855, 1), LINE)
	_label(card, "界面音效", Rect2(29, 91, 220, 46), 22)
	_label(card, "对话示例", Rect2(29, 155, 220, 46), 22)
	var fx := _button(card, "试听", Rect2(715, 89, 162, 43), "secondary")
	fx.name = "PlayInterfaceSample"
	fx.pressed.connect(_play_sample.bind("res://assets/down.wav", "ui", ""))
	var speech := _button(card, "试听", Rect2(715, 153, 162, 43), "secondary")
	speech.name = "PlayVoiceSample"
	speech.pressed.connect(_play_sample.bind("res://dialogue/assets/demo-voice-0.wav", "voice", ""))


func _build_voice(stack: VBoxContainer) -> void:
	for index in range(0, CHARACTERS.size(), 2):
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 18)
		stack.add_child(row)
		for entry in CHARACTERS.slice(index, index + 2):
			_voice_card(row, entry[0], entry[1])


func _voice_card(parent: Container, stem: String, character: String) -> void:
	var known := not stem.is_empty()
	var card := _card(parent, "Role_" + stem if known else "Role_locked", 184)
	var thumbnail := _wash(card, Rect2(22, 17, 105, 96), Color("#e6d7c0"))
	var portrait := TextureRect.new()
	portrait.texture = load("res://system/assets/portraits/%s.png" % (stem if known else "unknown"))
	portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	portrait.mouse_filter = MOUSE_FILTER_IGNORE
	portrait.size = thumbnail.size
	thumbnail.add_child(portrait)
	_label(card, character, Rect2(154, 36, 245, 53), 27, INK if known else NOTE)
	_rule(card, Rect2(22, 120, 395, 1), LINE)
	var meter := _slider(card, Rect2(23, 132, 154, 25), Vector3(0, 1, 0.01))
	meter.name = "Volume"
	meter.editable = known
	var value := _label(card, "—", Rect2(184, 126, 62, 36), 18)
	value.name = "Value"
	var mute := _voice_action(card, "静音", 0, "check")
	mute.name = "Mute"
	mute.toggle_mode = true
	var play := _voice_action(card, "试听", 1, "secondary")
	play.name = "Audition"
	if not known:
		mute.disabled = true
		play.disabled = true
		return
	var volume_key := _character_key("volume", character)
	var muted_key := _character_key("muted", character)
	var path := "res://system/assets/samples/%s.wav" % stem
	var has_sample := ResourceLoader.exists(path, "AudioStream")
	meter.value_changed.connect(func(level: float) -> void: _change(volume_key, level))
	mute.toggled.connect(func(on: bool) -> void: _change(muted_key, on))
	play.pressed.connect(_play_sample.bind(path, "voice", character))
	_sync.append(func() -> void:
		meter.set_value_no_signal(_values[volume_key])
		value.text = _formatted(_values[volume_key], "percent")
		mute.set_pressed_no_signal(_values[muted_key])
		mute.text = "已静音" if _values[muted_key] else "静音"
		play.disabled = not has_sample or _values[muted_key]
		play.text = "试听" if has_sample else "暂无试听")


func _voice_action(card: Control, caption: String, column: int, variant: String) -> Button:
	var row_position := VOICE_ACTION_ORIGIN + Vector2(column * (VOICE_ACTION_SIZE.x + VOICE_ACTION_GAP), 0)
	var button := _button(card, caption, Rect2(row_position, VOICE_ACTION_SIZE), variant)
	# Both captions sit on one baseline above the paper skin's bottom rules.
	var faces: Array[StyleBox] = [button.held_skin]
	for state in ["normal", "hover", "pressed", "hover_pressed", "disabled"]:
		faces.append(button.get_theme_stylebox(state))
	for face in faces:
		face.set_content_margin(SIDE_LEFT, 4)
		face.set_content_margin(SIDE_RIGHT, 4)
		face.set_content_margin(SIDE_TOP, 1)
		face.set_content_margin(SIDE_BOTTOM, 5)
	button.size = VOICE_ACTION_SIZE
	return button


func _build_mouse(stack: VBoxContainer) -> void:
	_toggle_row(stack, "滚轮上翻打开日志", "wheel_up_log")
	_toggle_row(stack, "滚轮下翻推进台词", "wheel_down_advance")


func _slider_row(stack: VBoxContainer, title: String, key: String, limits: Vector3, units: String) -> void:
	var card := _card(stack, key, 106)
	_label(card, title, Rect2(26, 20, 274, 63), 25)
	var meter := _slider(card, Rect2(330, 38, 432, 30), limits)
	meter.name = "Slider"
	var number := _label(card, "", Rect2(785, 28, 104, 50), 22)
	number.name = "Value"
	number.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	meter.value_changed.connect(func(level: float) -> void: _change(key, roundi(level) if key == "text_size" else level))
	_sync.append(func() -> void:
		meter.set_value_no_signal(_values[key])
		number.text = _formatted(_values[key], units))


func _toggle_row(stack: VBoxContainer, title: String, key: String) -> void:
	var card := _card(stack, key, 116)
	_label(card, title, Rect2(29, 23, 475, 65), 25)
	var toggle := _button(card, "", Rect2(688, 32, 186, 48), "check")
	toggle.name = "Toggle"
	toggle.toggle_mode = true
	toggle.toggled.connect(func(on: bool) -> void: _change(key, on))
	_sync.append(func() -> void:
		toggle.set_pressed_no_signal(_values[key])
		toggle.text = "开启" if _values[key] else "关闭")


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
			_values[key] = clampi(roundi(value), 24, 32)
		"auto_delay":
			_values[key] = clampf(value, 0.8, 8.0)
		_:
			_values[key] = clampf(value, 0.0, 1.0)


func _refresh() -> void:
	for update in _sync:
		update.call()
	_picture.modulate = Color(_values.brightness, _values.brightness, _values.brightness)
	_quote.add_theme_font_size_override("font_size", _values.text_size)
	if not _reader.is_stopped() and _reader.wait_time != _values.auto_delay:
		_reader.start(_values.auto_delay)
	_update_audition_gain()


func _character_key(kind: String, speaker: String) -> String:
	return "character_%s/%s" % [kind, speaker]


func _play_sample(path: String, kind: String, speaker: String) -> void:
	if not ResourceLoader.exists(path, "AudioStream"):
		return
	var stream := load(path) as AudioStream
	if stream == null:
		return
	_audition.stop()
	_audition_kind = kind
	_audition_character = speaker
	var gain := _update_audition_gain()
	if gain > 0.0:
		_audition.stream = stream
		_audition.play()


func _update_audition_gain() -> float:
	var gain: float = _values.master_volume
	if _audition_kind == "ui":
		gain *= _values.ui_volume
	else:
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
	_test_read.text = "停止试读" if on else "开始试读"
	if on:
		_reader.start(_values.auto_delay)
	else:
		_reader.stop()


func _next_read() -> void:
	if not _test_read.button_pressed:
		return
	_preview_index = (_preview_index + 1) % READING_SAMPLES.size()
	_quote.text = READING_SAMPLES[_preview_index]
	_reader.start(_values.auto_delay)


func _stop_activity() -> void:
	_set_reading(false)
	_audition.stop()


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
	board.add_theme_stylebox_override("panel", UI.card_box())
	parent.add_child(board)
	return board


func _label(parent: Control, caption: String, rect: Rect2, font_size: int, ink: Color = INK) -> Label:
	var label := Label.new()
	label.text = caption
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
