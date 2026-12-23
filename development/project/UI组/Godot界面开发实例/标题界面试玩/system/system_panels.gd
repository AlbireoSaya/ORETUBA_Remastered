extends Control

signal closed
signal slot_requested(index: int)
signal storage_mode_changed(mode: String, index: int)
signal setting_changed(key: String, value: Variant)
signal feedback_played(kind: String)

const TrialStore = preload("res://system/trial_store.gd")
const STORAGE_SCENE := "res://system/storage.tscn"
const STORAGE_NODE := "Storage"
const STORAGE_FOCUS := "trial_storage_focus_slot"
const SETTINGS_SCENE := "res://system/settings.tscn"
const TITLE_SCENE := "res://title.tscn"
const FLOW_SCRIPT := "res://flowchart/flow_screen.gd"
const FLOW_NODE := "Flowchart"
const GALLERY_SCRIPT := "res://gallery/gallery.gd"
const GALLERY_NODE := "Gallery"
const HELP_SCENE := "res://system/help/help_popup.tscn"
const FIRST_VISIT_HELP := {}
const HOVER = preload("res://assets/hover_soft.wav")
const DOWN = preload("res://assets/down.wav")

const DEFAULTS := {
	"window_mode": "窗口",
	"brightness": 1.0,
	"text_size": 28,
	"auto_delay": 3.5,
	"master_volume": 1.0,
	"ui_volume": 1.0,
	"voice_volume": 1.0,
	"wheel_up_log": false,
	"wheel_down_advance": false,
}

var store := TrialStore.new()
var values: Dictionary = DEFAULTS.duplicate(true)
var first_visit_help: Dictionary = FIRST_VISIT_HELP.duplicate(true)
var help_seen_storage: Variant = null
var _screen: Control
var _storage_mode := ""
var _storage_can_save := true
var _help: Control
var _help_page := ""
var _hover: AudioStreamPlayer
var _down: AudioStreamPlayer


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	store.bind_preview_session(get_tree())
	var saved := store.settings()
	for key: String in saved:
		values[key] = _checked_value(key, saved[key])
	_hover = _make_player("SystemHover", HOVER)
	_down = _make_player("SystemDown", DOWN)
	if values.window_mode == "全屏":
		_apply_window_mode()


func _input(event: InputEvent) -> void:
	if is_instance_valid(_help) and _help.visible:
		_help.handle_modal_input(event)
		return
	if not is_open() or _screen.name not in [FLOW_NODE, GALLERY_NODE]:
		return
	var right_pressed: bool = event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT and event.pressed
	if event.is_action_pressed("ui_cancel") or right_pressed:
		get_viewport().set_input_as_handled()
		cancel()


func is_open() -> bool:
	return is_instance_valid(_screen) and _screen.visible


func open_flow() -> bool:
	var page := _attach_script_page(FLOW_SCRIPT, FLOW_NODE)
	if page == null:
		return false
	page.open_flow()
	if not page.is_open():
		return false
	_screen = page
	_queue_first_visit_help("flowchart")
	return true


func open_gallery() -> bool:
	var page := _attach_script_page(GALLERY_SCRIPT, GALLERY_NODE)
	if page == null:
		return false
	page.open_gallery()
	if not page.is_open():
		return false
	_screen = page
	_queue_first_visit_help("gallery")
	return true


func open_storage(mode: String, can_save := true) -> bool:
	var page := _attach(STORAGE_SCENE, STORAGE_NODE)
	if page == null:
		return false
	if not page.slot_requested.is_connected(_forward_slot):
		page.slot_requested.connect(_forward_slot)
		page.mode_changed.connect(_change_storage_mode)

	store.reset_slot_previews()
	var entries := store.slots(false)
	var selected := int(get_tree().get_meta(STORAGE_FOCUS, -1))
	if selected < 0 or selected >= TrialStore.SLOT_COUNT:
		selected = 0
		if mode == "load":
			for index in entries.size():
				if not entries[index].is_empty():
					selected = index
					break

	_storage_mode = mode
	_storage_can_save = can_save
	page.open_storage(mode, entries, selected, can_save, store.slot_preview)
	_queue_first_visit_help(mode)
	return true


func open_settings(initial_tab := "画面") -> bool:
	var page := _attach(SETTINGS_SCENE, "Settings")
	if page == null:
		return false
	if not page.setting_changed.is_connected(_change_setting):
		page.setting_changed.connect(_change_setting)
		page.departure_confirmed.connect(_complete_settings_departure.bind(page), CONNECT_DEFERRED)
	page.apply_settings(values)
	page.open_settings(initial_tab)
	_queue_first_visit_help("settings")
	return true


func _complete_settings_departure(action: String, page: Control) -> void:
	if page != _screen or not is_open():
		return
	var tree := get_tree()
	var scene := tree.current_scene
	if action == "title" and scene != null and scene.scene_file_path == TITLE_SCENE:
		close()
		closed.emit()
		return

	# Finish the two cues started by pointing and pressing.
	for player: AudioStreamPlayer in [_hover, _down]:
		if player.playing:
			await player.finished
	if page != _screen or not is_open():
		return
	if action == "quit":
		tree.quit()
	elif action == "title" and tree.change_scene_to_file(TITLE_SCENE) != OK:
		page.cancel_departure()
		push_error("Could not restore the trial title scene")


func cancel() -> void:
	if is_instance_valid(_help) and _help.visible:
		_help.close()
		return
	if is_open():
		_screen.cancel()


func close() -> void:
	_close_help()
	_remember_storage_focus()
	if is_open():
		_screen.close()
	_screen = null


func value(key: String, fallback: Variant) -> Variant:
	return values.get(key, fallback)


func audio_scale(channel: String) -> float:
	return float(values.master_volume) * float(values.get(channel, 1.0))


func voice_scale(character: String) -> float:
	if values.get("character_muted/" + character, false):
		return 0.0
	return audio_scale("voice_volume") * float(values.get("character_volume/" + character, 1.0))


func _attach(path: String, node_name: String) -> Control:
	if has_node(node_name):
		_screen = get_node(node_name)
		return _screen
	if not ResourceLoader.exists(path, "PackedScene"):
		push_error("Unable to load system page: " + path)
		return null
	var packed := load(path) as PackedScene
	if packed == null:
		return null
	var page := packed.instantiate() as Control
	_register_page(page, node_name)
	_screen = page
	return page


func _attach_script_page(path: String, node_name: String) -> Control:
	var page := get_node_or_null(node_name) as Control
	if page:
		return page
	if not ResourceLoader.exists(path, "GDScript"):
		return null
	var page_script := load(path) as GDScript
	if not page_script or not page_script.can_instantiate():
		return null
	page = page_script.new()
	_register_page(page, node_name)
	return page


func _register_page(page: Control, node_name: String) -> void:
	page.name = node_name
	page.hide()
	add_child(page)
	page.closed.connect(_page_closed)
	page.hover_requested.connect(_play_feedback.bind(_hover, "hover"))
	page.down_requested.connect(_play_feedback.bind(_down, "down"))


func _page_closed() -> void:
	_close_help()
	_remember_storage_focus()
	_screen = null
	closed.emit()


func _forward_slot(index: int) -> void:
	if index < 0 or index >= TrialStore.SLOT_COUNT or (_storage_mode == "save" and not _storage_can_save):
		return
	get_tree().set_meta(STORAGE_FOCUS, index)
	slot_requested.emit(index)


func _change_storage_mode(mode: String, index: int) -> void:
	_storage_mode = mode
	get_tree().set_meta(STORAGE_FOCUS, index)
	storage_mode_changed.emit(mode, index)
	_queue_first_visit_help(mode)


func _remember_storage_focus() -> void:
	if is_instance_valid(_screen) and _screen.name == STORAGE_NODE:
		get_tree().set_meta(STORAGE_FOCUS, _screen.selected_slot())


func _queue_first_visit_help(page_id: String) -> void:
	_help_page = page_id
	var entry: Variant = first_visit_help.get(page_id)
	if entry is Dictionary and not str(entry.get("body", "")).strip_edges().is_empty():
		_offer_first_visit_help.call_deferred(page_id, _screen)


func _offer_first_visit_help(page_id: String, expected_screen: Control) -> void:
	if not is_open() or expected_screen != _screen or _help_page != page_id:
		return
	if not is_instance_valid(_help):
		if not ResourceLoader.exists(HELP_SCENE, "PackedScene"):
			return
		var scene := load(HELP_SCENE) as PackedScene
		if not scene:
			return
		_help = scene.instantiate()
		_help.name = "FirstVisitHelp"
		_help.z_index = 2
		add_child(_help)
		_help.hover_requested.connect(_play_feedback.bind(_hover, "hover"))
		_help.down_requested.connect(_play_feedback.bind(_down, "down"))
		if help_seen_storage is String:
			_help.set_seen_storage(help_seen_storage)
		elif not TrialStore.preview_page().is_empty():
			_help.set_seen_storage("")
	var entry: Variant = first_visit_help.get(page_id)
	if entry is Dictionary:
		_help.offer_first_visit(page_id, str(entry.get("title", "")), str(entry.get("body", "")))


func _close_help() -> void:
	_help_page = ""
	if is_instance_valid(_help) and _help.visible:
		_help.close()


func _change_setting(key: String, updated: Variant) -> void:
	values[key] = _checked_value(key, updated)
	if key == "window_mode":
		_apply_window_mode()
	if audio_scale("ui_volume") == 0.0:
		_hover.stop()
		_down.stop()
	var error := store.save_settings(values)
	if error != OK:
		push_warning("Could not save trial settings: %s" % error_string(error))
	setting_changed.emit(key, values[key])


func _apply_window_mode() -> void:
	if DisplayServer.get_name() == "headless":
		return
	var fullscreen: bool = values.window_mode == "全屏"
	get_window().mode = Window.MODE_FULLSCREEN if fullscreen else Window.MODE_WINDOWED


func _checked_value(key: String, candidate: Variant) -> Variant:
	if key == "window_mode":
		return "全屏" if candidate == "全屏" else "窗口"
	if key.begins_with("character_muted/") or key.begins_with("wheel_"):
		return candidate is bool and candidate
	if candidate is float or candidate is int:
		if key == "brightness":
			return clampf(candidate, 0.7, 1.2)
		if key == "text_size":
			return clampi(int(candidate), 24, 32)
		if key == "auto_delay":
			return clampf(candidate, 0.8, 8.0)
		if key.ends_with("_volume") or key.begins_with("character_volume/"):
			return clampf(candidate, 0.0, 1.0)
	return DEFAULTS.get(key, candidate)


func _make_player(player_name: String, audio: AudioStream) -> AudioStreamPlayer:
	var player := AudioStreamPlayer.new()
	player.name = player_name
	player.stream = audio
	add_child(player)
	return player


func _play_feedback(player: AudioStreamPlayer, kind: String) -> void:
	var gain := audio_scale("ui_volume")
	if gain > 0.0:
		player.volume_linear = gain
		player.play()
		feedback_played.emit(kind)

