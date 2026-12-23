extends Control

signal sound_requested(kind: String)
signal screenshot_saved(path: String)

const TITLE_SCENE := "res://title.tscn"
const LOG_PREVIEW := "res://dialogue/log_preview.json"
const AUTO_SECONDS := 3.5
const TrialStore = preload("res://system/trial_store.gd")
const SystemPanels = preload("res://system/system_panels.gd")
const PointerTarget = preload("res://dialogue/pointer_target.gd")
const HelpPopup = preload("res://system/help/help_popup.tscn")
const ScreenshotPanel = preload("res://dialogue/screenshot_panel.gd")
const PENDING_SAVE := "trial_pending_saved_record"
const FAST_SECONDS := 0.4

@onready var _background: Sprite2D = $Background
@onready var _glass: ShaderMaterial = $InkGlass.material
@onready var _speaker: Label = $Speaker
@onready var _annotation_badge: Control = $AnnotationBadge
@onready var _lines: Array[Label] = [$Line1, $Line2, $Line3]
@onready var _controls: Control = $Actions
@onready var _sidebar: Control = $Sidebar
@onready var _speech_log: Control = $SpeechLog
@onready var _notice: Label = $Notice
@onready var _hover: AudioStreamPlayer = $Hover
@onready var _down: AudioStreamPlayer = $Down
@onready var _voice: AudioStreamPlayer = $Voice
@onready var _reading: Timer = $ReadingTimer
@onready var _notice_timer: Timer = $NoticeTimer

var page_index := 0
var reading_mode := ""
var _pages: Array
var _favorites: Dictionary = {}
var _history: Array[int] = []
var _advance_armed := false
var _system := SystemPanels.new()
var _system_mode := ""
var _save_preview: Image
var _annotation_popup: Control
var _annotation_text := ""
var _annotation_held := false
var _screenshot := ScreenshotPanel.new()
var _screenshot_active := false
var _screenshot_request := 0
var _screenshot_reading_paused := false
var _screenshot_voice_paused := false


func _ready() -> void:
	_pages = JSON.parse_string(FileAccess.get_file_as_string("res://dialogue/demo_pages.json"))
	for controls in [_controls, _sidebar]:
		controls.connect("hover_requested", _play_feedback.bind(_hover, "hover"))
		controls.connect("down_requested", _play_feedback.bind(_down, "down"))
		controls.connect("action_requested", _on_action)
	_speech_log.connect("hover_requested", _play_feedback.bind(_hover, "hover"))
	_speech_log.connect("down_requested", _play_feedback.bind(_down, "down"))
	_speech_log.connect("closed", _dismiss_speech_log)
	_annotation_badge.hover_requested.connect(_play_feedback.bind(_hover, "hover"))
	_annotation_badge.down_requested.connect(_play_feedback.bind(_down, "down"))
	_annotation_badge.visual_state_changed.connect(_on_annotation_state)
	_annotation_badge.activated.connect(_open_annotation)
	_reading.timeout.connect(_advance)
	_notice_timer.timeout.connect(_notice.hide)
	get_window().focus_exited.connect(_cancel_advance)
	_system.name = "SystemPanels"
	add_child(_system)
	_notice.z_index = 20
	_system.closed.connect(_close_system)
	_system.slot_requested.connect(_system_slot_requested)
	_system.storage_mode_changed.connect(_switch_storage_mode)
	_system.setting_changed.connect(_apply_settings)
	_system.feedback_played.connect(sound_requested.emit)
	_annotation_popup = HelpPopup.instantiate()
	_annotation_popup.name = "AnnotationPopup"
	_annotation_popup.hide()
	add_child(_annotation_popup)
	_annotation_popup.hover_requested.connect(_play_feedback.bind(_hover, "hover"))
	_annotation_popup.down_requested.connect(_play_feedback.bind(_down, "down"))
	_annotation_popup.closed.connect(_dismiss_annotation)
	_screenshot.name = "ScreenshotPanel"
	add_child(_screenshot)
	_screenshot.hover_requested.connect(_play_feedback.bind(_hover, "hover"))
	_screenshot.down_requested.connect(_play_feedback.bind(_down, "down"))
	_screenshot.closed.connect(_dismiss_screenshot)
	_screenshot.saved.connect(screenshot_saved.emit)
	_apply_settings("", null)

	if get_tree().has_meta(PENDING_SAVE):
		var saved: Dictionary = get_tree().get_meta(PENDING_SAVE)
		get_tree().remove_meta(PENDING_SAVE)
		if not _restore_record(saved):
			_show_page(0)
			_show_notice("此档位无法读取")
	else:
		_show_page(0)

	var preview := TrialStore.preview_page()
	if not preview.is_empty() and not get_tree().has_meta("system_preview_opened"):
		get_tree().set_meta("system_preview_opened", true)
		_system.store.seed_preview(_pages)
		if preview in ["save", "load"]:
			_open_system.call_deferred(preview)
		else:
			_open_system.call_deferred("voice")
	elif OS.get_cmdline_user_args().has("--preview-log"):
		_open_speech_log.call_deferred(true)


func _input(event: InputEvent) -> void:
	if _screenshot_active:
		var right_click: bool = event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT
		if event.is_action_pressed("ui_cancel") or right_click:
			get_viewport().set_input_as_handled()
			if not right_click or event.pressed:
				if _screenshot.visible:
					_screenshot.cancel()
				else:
					_dismiss_screenshot()
		elif not _screenshot.visible:
			get_viewport().set_input_as_handled()
		return
	if _annotation_visible():
		return
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
		_cancel_advance()


func _unhandled_input(event: InputEvent) -> void:
	if _screenshot_active or _annotation_visible():
		return

	if event.is_action_pressed("ui_cancel"):
		if not _system_mode.is_empty():
			if _system.is_open():
				_system.cancel()
			else:
				_close_system()
		elif _speech_log.visible:
			_speech_log.dismiss()
		else:
			get_tree().change_scene_to_file.call_deferred(TITLE_SCENE)
		get_viewport().set_input_as_handled()
		return

	if _speech_log.visible or not _system_mode.is_empty():
		return

	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP and _system.value("wheel_up_log", false):
			_open_speech_log()
			get_viewport().set_input_as_handled()
			return
		if event.button_index == MOUSE_BUTTON_WHEEL_DOWN and _system.value("wheel_down_advance", false):
			_advance()
			get_viewport().set_input_as_handled()
			return

	if event.is_action_pressed("ui_accept", false, true):
		_advance()
		get_viewport().set_input_as_handled()
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if event.pressed:
			_advance_armed = true
		elif _advance_armed:
			_cancel_advance()
			_advance()
		get_viewport().set_input_as_handled()


func _cancel_advance() -> void:
	_advance_armed = false


func _show_page(index: int) -> void:
	_voice.stop()
	page_index = index
	var page: Dictionary = _pages[page_index]
	_history.append(page_index)
	_speaker.text = "【%s】" % page.speaker
	var note: Variant = page.get("annotation")
	_annotation_text = str(note).strip_edges() if note is String else ""
	var text_width := _speaker.get_theme_font("font").get_string_size(
		_speaker.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 24).x
	_glass.set_shader_parameter("name_right", 42.0 + ceilf(text_width + 18.0))
	for line_index in _lines.size():
		_lines[line_index].text = page.lines[line_index]
	_refresh_annotation_badge()
	_refresh_controls()


func _refresh_controls() -> void:
	_controls.set_selection(_favorites.has(page_index), reading_mode)


func _refresh_annotation_badge() -> void:
	_annotation_badge.visible = (
		not _annotation_text.is_empty() and _speaker.visible
		and _system_mode.is_empty() and not _speech_log.visible and not _annotation_visible()
	)


func _annotation_visible() -> bool:
	return is_instance_valid(_annotation_popup) and _annotation_popup.visible


func _on_annotation_state(state: int) -> void:
	if state == PointerTarget.State.DOWN:
		_annotation_held = true
		_reading.paused = true
	elif _annotation_held:
		_annotation_held = false
		if not _annotation_visible() and _system_mode.is_empty() and _speaker.visible and not _speech_log.visible:
			_reading.paused = false


func _open_annotation() -> void:
	if not _annotation_badge.visible or not _annotation_popup.open_help("注释", _annotation_text):
		return
	_cancel_advance()
	_reading.paused = true
	_voice.stream_paused = true
	_controls.hide()
	_sidebar.hide()
	_refresh_annotation_badge()


func _dismiss_annotation() -> void:
	_reading.paused = false
	_voice.stream_paused = false
	_controls.show()
	_sidebar.show()
	_refresh_annotation_badge()


func _advance() -> void:
	if _screenshot_active or _annotation_visible():
		return
	_show_page((page_index + 1) % _pages.size())
	_schedule_reading()


func _schedule_reading() -> void:
	_reading.stop()
	if not reading_mode.is_empty() and _system_mode.is_empty() and not _speech_log.visible and not _annotation_visible():
		_reading.start(_system.value("auto_delay", AUTO_SECONDS) if reading_mode == "自动" else FAST_SECONDS)


func _play_feedback(player: AudioStreamPlayer, kind: String) -> void:
	var gain := _system.audio_scale("ui_volume")
	if gain > 0:
		player.volume_linear = gain
		player.play()
		sound_requested.emit(kind)


func _on_action(action: String) -> void:
	match action:
		"重听":
			var voice_path := "res://dialogue/assets/demo-voice-%d.wav" % page_index
			if not ResourceLoader.exists(voice_path, "AudioStream"):
				return
			var speaker: String = _pages[page_index].speaker
			var gain := _system.voice_scale(speaker)
			if gain <= 0.0:
				return
			var sample := load(voice_path) as AudioStream
			if sample == null:
				return
			_voice.stream = sample
			_voice.volume_linear = gain
			_voice.play()
			if reading_mode == "自动":
				_reading.start(maxf(_system.value("auto_delay", AUTO_SECONDS), sample.get_length()))
		"收藏":
			if _favorites.has(page_index):
				_favorites.erase(page_index)
			else:
				_favorites[page_index] = true
			_refresh_controls()
		"自动", "快进":
			reading_mode = "" if reading_mode == action else action
			_refresh_controls()
			_schedule_reading()
		"日志":
			_open_speech_log()
		"流程图":
			_open_system("flow")
		"设置":
			_open_system("settings")
		"截图":
			_open_screenshot()
		"存档":
			_open_system("save")
		"读档":
			_open_system("load")
		"快速存档":
			_save_quick()
		"快速读档":
			if _restore_record(_system.store.quick_slot()):
				_show_notice("已读取快速档")
			else:
				_show_notice("没有可读取的快速档")


func _open_speech_log(preview := false) -> void:
	if _annotation_visible():
		return
	var entries: Array[Dictionary] = []
	var visited: Array = range(_pages.size()) if preview else _history
	for index in visited:
		var page: Dictionary = _pages[index]
		entries.append({
			"speaker": page.speaker,
			"text": "".join(page.lines),
		})
	if preview:
		var extra: Array = JSON.parse_string(FileAccess.get_file_as_string(LOG_PREVIEW))
		for entry: Dictionary in extra:
			entries.append(entry)

	_voice.stream_paused = true
	_reading.paused = true
	_sidebar.hide()
	_set_dialogue_visibility(false)
	_speech_log.present(entries)


func _dismiss_speech_log() -> void:
	_voice.stream_paused = false
	_reading.paused = false
	_set_dialogue_visibility(true)
	_sidebar.show()


func _set_dialogue_visibility(active: bool) -> void:
	$InkGlass.visible = active
	_speaker.visible = active
	_controls.visible = active
	_refresh_annotation_badge()
	for line in _lines:
		line.visible = active


func _open_system(mode: String) -> void:
	if not _system_mode.is_empty() or _speech_log.visible or _annotation_visible():
		return
	_system_mode = mode
	_cancel_advance()
	_reading.paused = true
	_voice.stream_paused = true
	_sidebar.hide()
	_controls.hide()
	_refresh_annotation_badge()
	_notice.hide()

	var opened: bool
	if mode in ["save", "load"]:
		_save_preview = await _capture_preview()
		if _system_mode != mode:
			_save_preview = null
			return
		opened = _system.open_storage(mode)
	elif mode == "flow":
		opened = _system.open_flow()
	else:
		opened = _system.open_settings("角色语音" if mode == "voice" else "画面")
	if not opened:
		_close_system()
		_show_notice("暂时无法打开界面")


func _close_system() -> void:
	_system.close()
	_system_mode = ""
	_save_preview = null
	_voice.stream_paused = false
	_reading.paused = false
	_controls.show()
	_sidebar.show()
	_refresh_annotation_badge()


func _switch_storage_mode(mode: String, _index: int) -> void:
	_system_mode = mode


func _system_slot_requested(index: int) -> void:
	if _system_mode == "save":
		var error := _system.store.save_slot(index, _current_record(_save_preview))
		if error != OK:
			_show_notice("保存失败（%s）" % error_string(error))
			return
		_close_system()
		_show_notice("已保存至 %02d 档" % (index + 1))
	elif _system_mode == "load":
		if not _restore_record(_system.store.slot(index)):
			_show_notice("无法读取此档位")
			return
		_close_system()
		_show_notice("已读取 %02d 档" % (index + 1))


func _save_quick() -> void:
	# A quick capture skips the open menu and uses the current stage art.
	var error := _system.store.save_quick_slot(_current_record(_background_preview()))
	_show_notice("快速档已保存" if error == OK else "保存失败（%s）" % error_string(error))


func _current_record(image: Image) -> Dictionary:
	return TrialStore.create_record(page_index, _pages[page_index], _history, _favorites.keys(), image)


func _restore_record(saved: Dictionary) -> bool:
	if saved.is_empty():
		return false
	var index := int(saved.get("page", -1))
	if index < 0 or index >= _pages.size():
		return false
	var history := _valid_page_indices(saved.get("history", []))
	if not history.is_empty() and history[-1] == index:
		history.pop_back()
	_history = history
	_favorites.clear()
	for favorite in _valid_page_indices(saved.get("favorites", [])):
		_favorites[favorite] = true
	reading_mode = ""
	_reading.stop()
	_show_page(index)
	return true


func _valid_page_indices(data: Variant) -> Array[int]:
	var valid: Array[int] = []
	if data is Array:
		for number in data:
			if (number is float or number is int) and number >= 0 and number < _pages.size():
				valid.append(int(number))
	return valid


func _background_preview() -> Image:
	var image := _background.texture.get_image()
	return image.get_region(Rect2i(int(-_background.position.x), 0, 1280, 960))


func _capture_preview() -> Image:
	if DisplayServer.get_name() == "headless":
		return _background_preview()
	await RenderingServer.frame_post_draw
	return get_viewport().get_texture().get_image()


func _apply_settings(_key: String, _value: Variant) -> void:
	var brightness: float = _system.value("brightness", 1.0)
	_background.modulate = Color(brightness, brightness, brightness)
	var text_size: int = _system.value("text_size", 28)
	for line in _lines:
		line.add_theme_font_size_override("font_size", text_size)
	var ui_gain := _system.audio_scale("ui_volume")
	for player in [_hover, _down]:
		if ui_gain <= 0.0:
			player.stop()
		player.volume_linear = maxf(0.00001, ui_gain)
	var character: String = _pages[page_index].speaker
	_voice.volume_linear = maxf(0.00001, _system.voice_scale(character))


func _show_notice(message: String) -> void:
	_notice.text = message
	_notice.show()
	_notice_timer.start()


func _open_screenshot() -> void:
	if _screenshot_active or not _system_mode.is_empty() or _speech_log.visible or _annotation_visible():
		return
	if DisplayServer.get_name() == "headless":
		_show_notice("截图需要图形输出")
		return
	_screenshot_active = true
	_screenshot_request += 1
	var request := _screenshot_request
	_cancel_advance()
	_screenshot_reading_paused = _reading.paused
	_screenshot_voice_paused = _voice.stream_paused
	_reading.paused = true
	_voice.stream_paused = true
	_sidebar.hide()
	_notice.hide()
	await RenderingServer.frame_post_draw
	if not _screenshot_active or request != _screenshot_request:
		return
	var frame := get_viewport().get_texture().get_image()
	if frame == null or frame.is_empty():
		_dismiss_screenshot()
		_show_notice("无法读取当前画面")
		return
	_screenshot.present(frame)


func _dismiss_screenshot() -> void:
	_screenshot.close()
	_screenshot_active = false
	_reading.paused = _screenshot_reading_paused
	_voice.stream_paused = _screenshot_voice_paused
	_sidebar.show()
