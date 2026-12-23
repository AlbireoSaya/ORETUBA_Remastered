extends Control

const Story = preload("res://story.gd")
const Smoke = preload("res://smoke.gd")
const DialogueLog = preload("res://dialogue_log.gd")
const RouteMap = preload("res://route_map.gd")

const MEDIA := {
	"background": "res://assets/background.png",
	"asuka": "res://assets/asuka.png",
	"asuka_smile": "res://assets/asuka_alt.png",
	"voice_a": "res://assets/voice_a.ogg",
	"voice_b": "res://assets/voice_b.ogg",
}
const CHARS_PER_SECOND := 48.0
const SETTINGS_PATH := "user://settings.cfg"

enum Mode { TITLE, DIALOGUE, CHOICE, ENDING }

@onready var background: TextureRect = $Background
@onready var portrait: TextureRect = $Portrait
@onready var dialogue: Panel = $Dialogue
@onready var speaker: Label = $Dialogue/Speaker
@onready var message: Label = $Dialogue/Message
@onready var hint: Label = $Dialogue/Hint
@onready var replay: Button = $Dialogue/Replay
@onready var choice: Panel = $Choice
@onready var first_choice: Button = $Choice/First
@onready var second_choice: Button = $Choice/Second
@onready var ending: Panel = $Ending
@onready var ending_title: Label = $Ending/Title
@onready var restart: Button = $Ending/Restart
@onready var voice_player: AudioStreamPlayer = $Voice
@onready var log_overlay: DialogueLog = $LogOverlay
@onready var flow_overlay: RouteMap = $FlowOverlay
@onready var log_button: Button = $Tools/Log
@onready var flow_button: Button = $Tools/Flow
@onready var title_page: Control = $TitlePage
@onready var title_start: Button = $TitlePage/Card/Start
@onready var settings_overlay: Control = $SettingsOverlay
@onready var settings_voice: CheckButton = $SettingsOverlay/Card/VoiceContinue
@onready var reading_chrome: Array[Control] = [
	$Portrait, $TitleAccent, $Series, $Title, $Location, $Tools,
]

var _media: Dictionary = {}
var _mode := Mode.TITLE
var _lines: Array
var _line_index := 0
var _revealed := 0.0
var _route := ""
var _portrait_key := ""
var _portrait_transition: Tween
var _smoke: RefCounted
var _active_overlay: Control
var _focus_before_overlay: Control
var _right_press_overlay: Control
var _right_press_in_confirmation := false
var _continue_voice := true
var _line_voice: AudioStream


func _ready() -> void:
	for key: String in MEDIA:
		var path: String = MEDIA[key]
		if ResourceLoader.exists(path):
			_media[key] = ResourceLoader.load(path)
		else:
			push_error("缺少样片素材 %s" % path)

	background.texture = _media.get("background") as Texture2D
	first_choice.text = "1    " + Story.ROUTES[Story.ROUTE_ORDER[0]]["choice"]
	second_choice.text = "2    " + Story.ROUTES[Story.ROUTE_ORDER[1]]["choice"]
	first_choice.pressed.connect(_choose_route.bind(Story.ROUTE_ORDER[0]))
	second_choice.pressed.connect(_choose_route.bind(Story.ROUTE_ORDER[1]))
	replay.pressed.connect(_replay_voice)
	restart.pressed.connect(_start_story)
	log_button.pressed.connect(_open_overlay.bind(log_overlay))
	flow_button.pressed.connect(_open_overlay.bind(flow_overlay))
	log_overlay.close_button.pressed.connect(_close_overlay)
	log_overlay.rollback_requested.connect(_return_to_logged_line)
	flow_overlay.close_button.pressed.connect(_close_overlay)
	flow_overlay.stage_selected.connect(_jump_to_stage)
	title_start.pressed.connect(_start_story)
	$TitlePage/Card/Settings.pressed.connect(_open_overlay.bind(settings_overlay))
	$Tools/Settings.pressed.connect(_open_overlay.bind(settings_overlay))
	$SettingsOverlay/Card/Close.pressed.connect(_close_overlay)
	_load_settings()
	settings_voice.toggled.connect(_set_continue_voice)
	_show_mode(Mode.TITLE)
	title_start.grab_focus()

	var flags := OS.get_cmdline_user_args()
	if flags.has("--smoke-left"):
		_smoke = Smoke.new()
		_smoke.run(self, Story.ROUTE_ORDER[0])
	elif flags.has("--smoke-right"):
		_smoke = Smoke.new()
		_smoke.run(self, Story.ROUTE_ORDER[1])


func _start_story() -> void:
	if _active_overlay != null:
		return
	_stop_voice()
	log_overlay.clear()
	_route = ""
	_lines = Story.OPENING
	_line_index = 0
	_show_line()


func _process(delta: float) -> void:
	_revealed += delta * CHARS_PER_SECOND
	if int(_revealed) >= message.get_total_character_count():
		_reveal_all()
	else:
		message.visible_characters = int(_revealed)


func _input(event: InputEvent) -> void:
	if _active_overlay == flow_overlay and flow_overlay.handle_pointer(event):
		get_viewport().set_input_as_handled()
		return

	var mouse := event as InputEventMouseButton
	if mouse != null:
		_handle_pointer_button(mouse)
		return

	var key := event as InputEventKey
	if key == null or not key.pressed:
		return
	if _active_overlay != null:
		if _confirmation_open():
			_handle_confirmation_key(key)
			return
		if _active_overlay == log_overlay and _log_accepts_key(key.keycode):
			return
		if _active_overlay == settings_overlay and _settings_accepts_key(key.keycode):
			return
		get_viewport().set_input_as_handled()
		_handle_overlay_key(key)
		return
	if _mode == Mode.TITLE:
		return

	match key.keycode:
		KEY_SPACE:
			get_viewport().set_input_as_handled()
			if not key.echo:
				_advance()
		KEY_R:
			if _mode == Mode.DIALOGUE and not key.echo and replay.visible:
				get_viewport().set_input_as_handled()
				_replay_voice()
		KEY_1, KEY_KP_1:
			if _mode == Mode.CHOICE and not key.echo:
				get_viewport().set_input_as_handled()
				_choose_route(Story.ROUTE_ORDER[0])
		KEY_2, KEY_KP_2:
			if _mode == Mode.CHOICE and not key.echo:
				get_viewport().set_input_as_handled()
				_choose_route(Story.ROUTE_ORDER[1])
		KEY_L:
			get_viewport().set_input_as_handled()
			if not key.echo:
				_open_overlay(log_overlay)
		KEY_F:
			get_viewport().set_input_as_handled()
			if not key.echo:
				_open_overlay(flow_overlay)


func _settings_accepts_key(code: Key) -> bool:
	if code in [KEY_TAB, KEY_SPACE, KEY_ENTER, KEY_KP_ENTER]:
		return true
	var focus := get_viewport().gui_get_focus_owner()
	return focus is OptionButton and code in [KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_HOME, KEY_END]


func _log_accepts_key(code: Key) -> bool:
	return code == KEY_TAB or (
		log_overlay.has_jump_focus() and code in [KEY_SPACE, KEY_ENTER, KEY_KP_ENTER]
	)


func _gui_input(event: InputEvent) -> void:
	var click := event as InputEventMouseButton
	if click != null and click.button_index == MOUSE_BUTTON_LEFT and click.pressed:
		accept_event()
		_advance()


func _handle_pointer_button(event: InputEventMouseButton) -> void:
	match event.button_index:
		MOUSE_BUTTON_RIGHT:
			get_viewport().set_input_as_handled()
			if event.pressed:
				_right_press_overlay = _active_overlay
				_right_press_in_confirmation = _confirmation_open()
			else:
				if _active_overlay != null and _active_overlay == _right_press_overlay:
					var confirming := _confirmation_open()
					if _right_press_in_confirmation and confirming:
						_cancel_confirmation()
					elif not _right_press_in_confirmation and not confirming:
						_close_overlay()
				_right_press_overlay = null
				_right_press_in_confirmation = false
		MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN:
			get_viewport().set_input_as_handled()
			if event.pressed:
				_handle_wheel(event)


func _handle_wheel(wheel: InputEventMouseButton) -> void:
	if _confirmation_open():
		return
	var up := wheel.button_index == MOUSE_BUTTON_WHEEL_UP
	if _active_overlay == log_overlay:
		if not up and log_overlay.at_latest():
			_close_overlay()
		else:
			var steps := wheel.factor if wheel.factor > 0.0 else 1.0
			log_overlay.scroll_by(-steps if up else steps)
	elif _active_overlay == null and _mode != Mode.TITLE:
		if up:
			_open_overlay(log_overlay)
		else:
			_advance()


func _confirmation_open() -> bool:
	if _active_overlay == log_overlay:
		return log_overlay.confirm_open()
	return _active_overlay == flow_overlay and flow_overlay.confirm_open()


func _handle_confirmation_key(key: InputEventKey) -> void:
	if key.keycode in [KEY_TAB, KEY_SPACE, KEY_ENTER, KEY_KP_ENTER]:
		return
	get_viewport().set_input_as_handled()
	if key.keycode == KEY_ESCAPE and not key.echo:
		_cancel_confirmation()


func _cancel_confirmation() -> void:
	_right_press_overlay = null
	_right_press_in_confirmation = false
	if _active_overlay == log_overlay:
		log_overlay.cancel_confirmation()
	elif _active_overlay == flow_overlay:
		flow_overlay.cancel_confirmation()


func _handle_overlay_key(key: InputEventKey) -> void:
	match key.keycode:
		KEY_ESCAPE, KEY_ENTER, KEY_KP_ENTER:
			if not key.echo:
				_close_overlay()
		KEY_L:
			if not key.echo and _active_overlay == log_overlay:
				_close_overlay()
		KEY_F:
			if not key.echo and _active_overlay == flow_overlay:
				_close_overlay()
		_:
			if _active_overlay == log_overlay:
				_handle_log_navigation(key.keycode)


func _handle_log_navigation(keycode: Key) -> void:
	match keycode:
		KEY_UP:
			log_overlay.scroll_by(-1.0)
		KEY_DOWN:
			log_overlay.scroll_by(1.0)
		KEY_PAGEUP:
			log_overlay.scroll_by(-5.0)
		KEY_PAGEDOWN:
			log_overlay.scroll_by(5.0)
		KEY_HOME:
			log_overlay.jump(false)
		KEY_END:
			log_overlay.jump(true)


func _open_overlay(overlay: Control) -> void:
	if _active_overlay != null:
		return
	_focus_before_overlay = get_viewport().gui_get_focus_owner()
	_active_overlay = overlay
	set_process(false)
	if overlay == log_overlay:
		log_overlay.open_at_latest()
	elif overlay == flow_overlay:
		flow_overlay.open()
	else:
		settings_overlay.show()
		settings_voice.grab_focus()


func _close_overlay() -> void:
	if _active_overlay == null:
		return
	if _active_overlay == flow_overlay:
		flow_overlay.close_transients()
	_active_overlay.hide()
	_active_overlay = null
	_right_press_overlay = null
	_right_press_in_confirmation = false
	if is_instance_valid(_focus_before_overlay) and _focus_before_overlay.is_visible_in_tree():
		_focus_before_overlay.grab_focus()
	_focus_before_overlay = null
	set_process(_mode == Mode.DIALOGUE and message.visible_characters != -1)


func _advance() -> void:
	if _mode != Mode.DIALOGUE or _active_overlay != null:
		return
	if message.visible_characters != -1:
		_reveal_all()
		return

	_line_index += 1
	if _line_index < _lines.size():
		_show_line()
	elif _route.is_empty():
		_show_choice()
	else:
		_show_ending()


func _show_line(record: bool = true) -> void:
	_show_mode(Mode.DIALOGUE)
	var line: Dictionary = _lines[_line_index]
	if _route.is_empty():
		flow_overlay.mark_current("Common")
	else:
		flow_overlay.mark_current("Alley" if _route == Story.ROUTE_ORDER[0] else "Station")
	speaker.text = line.get("speaker", "")
	if speaker.text.is_empty():
		message.position.y = 31.0
	else:
		message.position.y = 50.0
	message.text = line["text"]
	if record:
		_set_portrait(line.get("portrait", _portrait_key))
		log_overlay.append_line(speaker.text, message.text, _route, _line_index, _portrait_key)
	message.visible_characters = 0
	_revealed = 0.0
	hint.text = "点击、空格或向下滚动显示全文"
	set_process(true)

	_set_line_voice(_media.get(line.get("voice", "")) as AudioStream)


func _return_to_logged_line(route: String, index: int, portrait_key: String) -> void:
	if _active_overlay != log_overlay:
		return
	var lines: Array
	if route.is_empty():
		lines = Story.OPENING
	elif Story.ROUTES.has(route):
		lines = Story.ROUTES[route]["lines"]
	else:
		return
	if index < 0 or index >= lines.size():
		return

	_close_overlay()
	_stop_voice()
	_route = route
	_lines = lines
	_line_index = index
	_set_portrait(portrait_key)
	_show_line(false)
	_reveal_all()


func _set_line_voice(stream: AudioStream) -> void:
	_line_voice = stream
	replay.visible = stream != null
	if stream != null:
		voice_player.stop()
		voice_player.stream = stream
		voice_player.play()
	elif not _continue_voice:
		_stop_voice()


func _stop_voice() -> void:
	voice_player.stop()
	voice_player.stream = null


func _load_settings() -> void:
	var settings := ConfigFile.new()
	if settings.load(SETTINGS_PATH) == OK:
		var saved: Variant = settings.get_value("audio", "continue_voice", true)
		if typeof(saved) == TYPE_BOOL:
			_continue_voice = saved
	settings_voice.set_pressed_no_signal(_continue_voice)


func _set_continue_voice(enabled: bool) -> void:
	_continue_voice = enabled
	if not enabled and _line_voice == null:
		_stop_voice()

	var settings := ConfigFile.new()
	settings.load(SETTINGS_PATH)
	settings.set_value("audio", "continue_voice", enabled)
	if settings.save(SETTINGS_PATH) != OK:
		push_warning("无法保存语音设置。")


func _reveal_all() -> void:
	message.visible_characters = -1
	hint.text = "点击、空格或向下滚动继续  ▸"
	set_process(false)


func _set_portrait(key: String) -> void:
	if _portrait_key == key:
		return
	if _portrait_transition != null and _portrait_transition.is_valid():
		_portrait_transition.kill()

	var first_appearance := _portrait_key.is_empty()
	_portrait_key = key
	portrait.texture = _media.get(key) as Texture2D
	if not first_appearance:
		portrait.modulate.a = 1.0
		return

	portrait.modulate.a = 0.0
	_portrait_transition = create_tween()
	_portrait_transition.tween_property(portrait, "modulate:a", 1.0, 0.22)


func _replay_voice() -> void:
	if _active_overlay == null and _mode == Mode.DIALOGUE and _line_voice != null:
		voice_player.play()


func _show_choice() -> void:
	_set_line_voice(null)
	_show_mode(Mode.CHOICE)
	flow_overlay.mark_current("Fork")
	first_choice.grab_focus()


func _choose_route(route: String) -> void:
	if _mode != Mode.CHOICE or _active_overlay != null:
		return

	_begin_route(route)


func _begin_route(route: String) -> void:
	_route = route
	_lines = Story.ROUTES[route]["lines"]
	_line_index = 0
	_show_line()


func _jump_to_stage(stage: String) -> void:
	if _active_overlay != flow_overlay or not flow_overlay.can_jump_to(stage):
		return
	_close_overlay()
	_stop_voice()
	match stage:
		"Common":
			_route = ""
			_lines = Story.OPENING
			_line_index = 0
			_show_line()
		"Fork":
			_route = ""
			_lines = Story.OPENING
			_line_index = _lines.size()
			_set_portrait("asuka")
			_show_choice()
		"Alley", "Station":
			_set_portrait("asuka")
			_begin_route(Story.ROUTE_ORDER[0] if stage == "Alley" else Story.ROUTE_ORDER[1])
		"AlleyEnd", "StationEnd":
			_route = Story.ROUTE_ORDER[0] if stage == "AlleyEnd" else Story.ROUTE_ORDER[1]
			_lines = Story.ROUTES[_route]["lines"]
			_line_index = _lines.size()
			_set_portrait("asuka_smile")
			_show_ending()


func _show_ending() -> void:
	_set_line_voice(null)
	ending_title.text = Story.ROUTES[_route]["ending"]
	_show_mode(Mode.ENDING)
	flow_overlay.mark_current("AlleyEnd" if _route == Story.ROUTE_ORDER[0] else "StationEnd")
	restart.grab_focus()


func _show_mode(mode: Mode) -> void:
	_mode = mode
	title_page.visible = mode == Mode.TITLE
	for control in reading_chrome:
		control.visible = mode != Mode.TITLE
	dialogue.visible = mode == Mode.DIALOGUE
	choice.visible = mode == Mode.CHOICE
	ending.visible = mode == Mode.ENDING
	if mode != Mode.DIALOGUE:
		set_process(false)
