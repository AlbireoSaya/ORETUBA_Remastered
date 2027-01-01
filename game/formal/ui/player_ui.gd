extends Node
## The formal Player owns transitions, confirmations, archives and source input.
const FX := preload("res://formal/ui/interface_audio.gd")
const Storage = preload("res://formal/player_storage.gd")
const ScriptTextFormat := preload("res://formal/script_text_format.gd")
const GalleryPath := "res://formal/ui/gallery.gd"
const Capture = preload("res://dialogue/screenshot_panel.gd")
const UI = preload("res://system/system_ui.gd")
const ProgressFavorites = preload("res://formal/ui/progress_favorites.gd")
const SECTION := "formal_ui"
# Keep the legacy timing scale on disk for rollback. All live values, controls and
# previews use actual seconds. Convert only at the configuration boundary.
const NOTE_TIME_OFFSET := 1.5
const NOTE_TIMERS := ["note_duration", "note_interval"]
const RESUME_PROGRESS_WAIT := "正在继续切换前的位置……"
const VOICE_BUS := "FormalVoice"
const UI_BUS := "FormalInterface"
const SPEAKERS := {
	"明日香": "渡来明日香", "日和子": "玉泉日和子", "京": "山科京", "鸣": "凤鸣",
	"小鸠": "羽田小鸠", "亚衣": "香田亚衣", "美咲": "林田美咲",
}

const H := preload("res://formal/ui/h12.gd")
const Sheet := preload("res://system/sheet.gd")
const Hub := preload("res://system/hub.gd")
const Notice := preload("res://formal/ui/h12_notice.gd")
var reader := preload("res://formal/ui/h12_reader.gd").new()
var system_hub: Hub
var host
var artwork
var preferences
var storage
var sidebar
var actions
var ink_glass: ColorRect
signal gallery_visibility_changed
var _album:Control
var gallery:Control:
	get:
		if _album==null:_create_album()
		return _album
var capture: Capture
var local_read_mode := ""
var mode: String:
	get:
		if host != null and host._chapter_line.get("auto_active", false):
			return "自动"
		return local_read_mode
var elapsed := 0.0
var values: Dictionary
var _default_preferences: Dictionary
var _loaded_settings_path := ""
var _progress_favorites := ProgressFavorites.new()
var favorites: Dictionary:
	get:
		return _progress_favorites.marks
var selected_slot := 0
var requesting_quick_storage := false
var _requesting_progress_resume := false
var pending_quick_load: Variant = null
var _pending_quick_key := ""
var quick_prior_focus: Control
var quick_sidebar_open := false
var quick_paused_state: Dictionary = {}
var quick_held: Dictionary = {}
var note: Label
var feedback: Notice
var feedback_timer: Timer
var pictures := preload("res://formal/ui/h12_new_picture.gd").new()

func queue_gallery_notice(flag:int) -> void:
	pictures.queue(host,flag)

func configure(player: Control) -> void:
	host = player
	system_hub = Hub.new()
	artwork = host.get_node("Title/Artwork")
	preferences = host.get_node("Settings/Preferences")
	storage = host.get_node("Slots/Storage")
	sidebar = host.get_node("Story/Sidebar")
	actions = host.get_node("Story/Dialogue/Actions")
	ink_glass = host.get_node("Story/Dialogue/InkGlass")
	host._speaker.visibility_changed.connect(_sync_nameplate)
	for bus in [VOICE_BUS,UI_BUS,"FormalMovie","FormalMusic","FormalEffect"]:
		if AudioServer.get_bus_index(bus) < 0:
			AudioServer.add_bus()
			AudioServer.set_bus_name(AudioServer.bus_count - 1, bus)
	FX.install(self,host)
	capture = Capture.new()
	capture.name = "Capture"
	host.add_child(capture)
	artwork.selected.connect(_title_action)
	# Product selection is a separate button, outside the numbered menu.
	artwork.get_node("Products").pressed.connect(func() -> void:
		if not host._title_data_initialized:
			host._pending_title_action = -1
			host._cancel_pending_title_product())
	host.get_node("Title/Card/Actions/Back").pressed.connect(title_menu)
	host.get_node("Title/Card/Actions/Load").hide()
	host.get_node("Title/Card/Actions/Settings").hide()
	capture.closed.connect(host._close_overlay)
	capture.saved.connect(host.screenshot_saved.emit)
	sidebar.action_requested.connect(_story_action)
	actions.action_requested.connect(_story_action)
	storage.closed.connect(host._close_overlay)
	storage.slot_requested.connect(_submit_slot)
	storage.bind_numbered_slots(_record, func() -> bool: return host._confirm.visible or host._storage_busy)
	storage.progress_resume_requested.connect(_resume_progress)
	host.ready_to_play.connect(_refresh_progress_resume)
	host.ready_to_play.connect(preferences.refresh_progress_mode)
	storage.mode_changed.connect(_switch_storage)
	note = Label.new()
	note.name = "Receipt"
	H.rect(note,405,14,408,62)
	note.horizontal_alignment=HORIZONTAL_ALIGNMENT_CENTER
	H.font(note,17,H.RED,"sans")
	note.mouse_filter = Control.MOUSE_FILTER_IGNORE
	note.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	storage.add_child(note)
	host._slot_note = note
	feedback = Notice.new()
	feedback.name = "StorageFeedback"
	feedback.z_index = 40
	host.add_child(feedback)
	feedback.hide()
	feedback_timer = Timer.new()
	feedback_timer.one_shot = true
	add_child(feedback_timer)
	feedback_timer.timeout.connect(feedback.retire)
	feedback.photograph_pressed.connect(pictures.preview.bind(self))
	if host.has_signal("quick_storage_finished"):
		host.connect("quick_storage_finished", _quick_finished)
	if not host.has_method("request_quick_storage"):
		for index in [6, 7]:
			sidebar._rows[index].modulate.a = 0.5
			sidebar._rows[index].tooltip_text = "快速档功能暂不可用"
	preferences.closed.connect(host._close_overlay)
	preferences.setting_changed.connect(_setting_changed)
	preferences.range_committed.connect(_commit_setting)
	preferences.departure_confirmed.connect(_departure)
	preferences.bind_progress_modes(host)
	_default_preferences = preferences.settings_snapshot().merged({"wheel_up_log": true, "wheel_down_advance": true}, true)
	reader.attach(self)
	_load_preferences(host.settings_path())
	host.state_changed.connect(_state_changed)
	if host.has_method("progress_mode_state") and host.has_signal("progress_mode_changed"):
		host.connect("progress_mode_changed", _progress_mode_changed)
		_progress_mode_changed(_read_progress_resume_state())
	else:
		_progress_mode_changed({"active":"personal"})
	add_child(system_hub)
	system_hub.bind_player(self)
	host.ready_to_play.connect(sync_continue)
	host._title.visibility_changed.connect(sync_continue)
	host._navigation.closed.connect(_resume_gallery_history)
	mount_progress_button(host._navigation._speech_log)
	artwork.get_node("Menu/Button2").disabled=true
	sync_continue.call_deferred()

func mount_progress_button(page:Control) -> void:
	var button:=Button.new()
	button.name="ReadingProgress"
	page.add_child(button)
	H.button(button,"flat",18)
	H.rect(button,884,29,153,42)
	button.icon=H.icon("swap",20)
	var refresh:=func()->void:
		button.text="全通关进度" if Storage.active_mode()=="cleared" else "我的进度"
		button.disabled=host._progress_modes.busy
	page.visibility_changed.connect(refresh)
	button.pressed.connect(_reading_progress.bind(page))
	refresh.call()

func _reading_progress(page:Control) -> void:
	if not page.is_visible_in_tree() or host._progress_modes.busy:return
	var old_mode:=Storage.active_mode()
	var target:="cleared" if old_mode=="personal" else "personal"
	var desc:="切换后回到标题。存档、已读记录和收藏分别保留。"
	if target=="cleared":desc+="\n全通关进度会显示未读剧情的标题。"
	Sheet.create(page,"切换阅读进度？",desc,"切换",func()->void:
		if Storage.active_mode()!=old_mode or not page.is_visible_in_tree():return
		var album:=_history_from_gallery
		_history_from_gallery=false
		host._close_overlay()
		var result:Dictionary=host.request_progress_mode(target)
		if not result.get("busy",false) and result.get("active")!=target:
			if album:
				_restore_gallery()
			elif host._playing and page==host._navigation._speech_log:
				host._open_navigation(false)
			elif host._playing:
				_take_capture()
			storage_feedback(str(result.get("message","进度暂时无法切换。"))))

var _history_from_gallery:=false
var _gallery_focus:Control

var _slot_scan: Thread
var _slot_poll: Callable
var _slot_epoch := 0
var _slot_domain := ""

func _exit_tree() -> void:
	_slot_epoch += 1
	if _slot_scan != null:
		_finish_slot_scan()

func sync_continue() -> void:
	if not is_instance_valid(artwork) or not host._title.is_visible_in_tree() or system_hub.host==null:
		return
	if not host._title_data_initialized: return
	_slot_epoch += 1
	var current_mode := Storage.active_mode()
	if _slot_domain != current_mode:
		var button := artwork.get_node("Menu/Button2") as Button
		button.disabled = true
		button.tooltip_text = ""
		if not _slot_domain.is_empty():
			artwork.set_loading(1,true)
		_slot_domain = current_mode
		artwork._refresh()
	if _slot_scan != null: return
	if not host._available:
		_set_continue(false)
		return
	# Check payloads on a private reader. A new mode/refresh invalidates the
	# result in flight. Actual Continue still re-ranks current saves on demand.
	var task: Callable = preload("res://system/hub.gd").has_continue.bind(current_mode)
	_slot_scan = Thread.new()
	if _slot_scan.start(task) != OK:
		_slot_scan = null
		_set_continue(task.call() and host._available)
		return
	_slot_poll = _poll_continue.bind(_slot_epoch, current_mode)
	get_tree().process_frame.connect(_slot_poll)

func _poll_continue(epoch: int, mode: String) -> void:
	if _slot_scan == null or _slot_scan.is_alive():
		return
	var enabled := _finish_slot_scan()
	if epoch != _slot_epoch or mode != Storage.active_mode():
		sync_continue()
		return
	_set_continue(enabled and host._available)

func _finish_slot_scan() -> bool:
	# An earlier frame listener can destroy the title during this same
	# signal. Disconnect the owner before joining the reader on exit.
	get_tree().process_frame.disconnect(_slot_poll)
	_slot_poll = Callable()
	var enabled: bool = _slot_scan.wait_to_finish()
	_slot_scan = null
	return enabled

func _set_continue(enabled:bool) -> void:
	artwork.set_loading(1,false)
	var b:=artwork.get_node("Menu/Button2") as Button
	b.disabled=not enabled
	b.tooltip_text="" if enabled else "暂无可继续的进度"
	artwork._refresh()

func show_favorite_history() -> void:
	if not is_gallery(host._overlay) or host._confirm.visible or host._progress_modes.busy:
		return
	_gallery_focus=get_viewport().gui_get_focus_owner()
	_history_from_gallery=true
	gallery.hide()
	host._overlay=host._navigation
	host._navigation.open_log(false)
	FX.cue("paper")

func _resume_gallery_history() -> void:
	if not _history_from_gallery:return
	_history_from_gallery=false
	_restore_gallery.call_deferred()

func _restore_gallery() -> void:
	if host._playing or host._overlay!=null:return
	host._remember_focus()
	host._overlay=gallery
	gallery.show()
	if is_instance_valid(_gallery_focus) and _gallery_focus.is_visible_in_tree():
		_gallery_focus.grab_focus()
	_gallery_focus=null

func request_choice_jump(direction:int) -> void:
	if not host._choice_jumps_allowed() or not host._navigation.reached_choices.can_jump(direction):
		storage_feedback("此方向还没有已到达的选项。")
		return
	host._ask("回到上一选项？" if direction<0 else "前往下一选项？",actions.choice_jump_requested.emit.bind(direction))

func _title_action(index: int) -> void:
	if host._overlay != null or host._confirm.visible:
		return
	if index != 0 and not host._pending_title_product.is_empty():
		host._cancel_pending_title_product()
	if index in [1,3,4] and not host._title_data_initialized:
		host._pending_title_action = index
		return
	host._pending_title_action = -1
	match index:
		0: host._title_product_requested("main")
		1: system_hub.load_latest()
		2: host._open_slots("load")
		3: host._open_title_flow()
		4:
			if host._available:
				if gallery!=null:host._open_overlay(gallery)
				else:set_title_issue("鉴赏资料暂不可用")
		5: host._open_overlay(host._settings)
		6: host._ask("退出游戏？",_quit)
		7: system_hub.help_page("title")

func title_menu() -> void:
	sync_continue.call_deferred()
	host._cancel_pending_title_product()
	host.get_node("Title/Card").hide()
	artwork.show()
	if host._title.is_visible_in_tree():
		artwork.get_node("Menu/Button1").grab_focus()

func set_title_issue(message: String) -> void:
	host._title.set_status(message)
	var status: Label = artwork.get_node("Status")
	status.text = message
	status.visible = not message.is_empty()

func open_panel(panel: Control) -> void:
	if panel == host._settings:
		_sync_window_settings()
		preferences.in_story = host._playing
		preferences.open_settings()
		preferences.get_node("Nav0").grab_focus()
	elif panel == host._slots:
		storage.open_storage(host._slot_mode, [], selected_slot, can_save())
		storage._mode_switch.disabled = not (can_save() and can_load())
		storage.focus_selected_row()
		_refresh_progress_resume()
	elif is_gallery(panel):
		gallery.hide()
		gallery.open_gallery()

func refresh_storage() -> void:
	if host._overlay == host._slots:
		storage.refresh_slots([])
		_refresh_progress_resume()


func _progress_resume_at_title() -> bool:
	return host._overlay == host._slots and host._slot_mode == "load" and not host._playing \
		and host._title.is_visible_in_tree() and storage.is_visible_in_tree() \
		and host.has_method("resume_progress_mode") and host.has_method("progress_mode_state")


func _read_progress_resume_state() -> Dictionary:
	if not host.has_method("progress_mode_state"):
		return {}
	var state: Variant = host.call("progress_mode_state")
	return state if state is Dictionary else {}


func _can_resume_progress(state: Dictionary) -> bool:
	return _progress_resume_at_title() and host._title_data_initialized and host._available \
		and not host._storage_busy and not host._confirm.visible and pending_quick_load == null \
		and state.get("active") in ["personal", "cleared"] and state.get("available") == true \
		and state.get("busy") != true and state.get("can_resume") == true


func _refresh_progress_resume() -> void:
	_update_progress_resume(_read_progress_resume_state())


func _update_progress_resume(state: Dictionary) -> void:
	var pending := _requesting_progress_resume
	storage.set_progress_resume_state(_progress_resume_at_title(), not pending and _can_resume_progress(state), pending)


func _resume_progress() -> void:
	var state := _read_progress_resume_state()
	if _requesting_progress_resume or not _can_resume_progress(state):
		_update_progress_resume(state)
		return
	_requesting_progress_resume = true
	note.text = RESUME_PROGRESS_WAIT
	_update_progress_resume(state)
	var receipt: Dictionary = host.call("resume_progress_mode")
	_requesting_progress_resume = false
	if _progress_resume_at_title() and receipt.get("ok") != true and note.text == RESUME_PROGRESS_WAIT:
		note.text = str(receipt.get("message", "无法继续切换前的位置。"))
	_refresh_progress_resume()

func _record(index: int) -> Dictionary:
	var view: Storage.DirectoryView = storage._scan if storage._scan != null else Storage.DirectoryView.new()
	var record := Storage.view_record(view, storage.key_at(index), "", false)
	# Check the current mode on every display, before touching the JPEG or
	# looking up dialogue in the manuscript.
	record = host.age_slot_metadata(record)
	if record.is_empty() or record.get("preview_hidden") == true:
		return record
	# The grid decodes all permitted thumbnails together after the page
	# has passed the same checks as its text.
	var product: String = record.get("product", "")
	record["title"] = host._product_labels.get(product, product)
	return ScriptTextFormat.slot_metadata(record)

func can_save() -> bool:
	return (host._playing and host._state.get("kind") in ["line", "choice"]
		and not host._save_button.disabled and not host._prelude_active()
		and not host._session.replay_projection_active() and host._session.np_r10_storage_allowed("save"))

func can_load() -> bool:
	return not host._playing or (not host._prelude_active() and host._session.np_r10_storage_allowed("load"))

func _switch_storage(next: String, index: int) -> void:
	if (next == "save" and not can_save()) or (next == "load" and not can_load()):
		open_panel(host._slots)
		return
	selected_slot = index
	host._slot_mode = next
	host._save_candidate = host._bookmark() if next == "save" else {}
	note.text = ""

func _submit_slot(index: int) -> void:
	if not index in range(host.SLOT_COUNT) or host._overlay != host._slots or storage.progress_resume_pending():
		return
	selected_slot = index
	var key:String = storage.key_at(index)
	if host._slot_mode == "save" and not can_save():
		return
	if storage._slot_domain!=Storage.active_mode() or index>=storage._slots.size():
		return
	system_hub.submit_slot(key,storage._slots[index])

func close_panel(panel: Control) -> void:
	if panel in [host._slots,host._settings] and not host._playing:sync_continue.call_deferred()
	if panel == host._settings:
		preferences.close()
	elif panel == host._slots:
		selected_slot = storage.selected_slot()
		storage.close()
	elif is_gallery(panel):
		gallery.close()
	elif panel == capture:
		capture.close()

func cancel_panel() -> void:
	if is_gallery(host._overlay):
		gallery.cancel()
	elif host._overlay == capture and capture.visible:
		capture.cancel()
	elif host._overlay == host._settings:
		preferences.cancel()
	elif host._overlay == host._slots:
		storage.cancel()
	else:
		host._close_overlay()

func _departure(action: String) -> void:
	host._close_overlay()
	if action == "quit":
		_quit()
	elif host._playing:
		if host._np_credits_active():
			host._request_np_driver_transfer("title", 0, {})
		elif host._prelude_active() and host._prelude_opening.chapter_picker_active() and host._state.get("kind") == "line":
			host._prelude_opening.request_chapter_return()
		else:
			host._show_title()
	else:
		title_menu()

func _quit() -> void:
	host._flush_profile()
	get_tree().quit()

func _sync_window_settings() -> void:
	preferences.apply_settings({
		"master_volume": host.get_node("Settings/Card/MasterVolume").value / 100.0,
		"window_mode": host._settings.mode_name(),
	})
	values = preferences.settings_snapshot()

func _setting_changed(key: String, value: Variant) -> void:
	if preferences.progress_mode_switching():
		preferences.apply_settings(values)
		return
	if preferences.dragging(key):
		if key == "master_volume":
			host._settings._apply_volume(float(value) * 100.0)
	else:
		_commit_setting(key, value)
	values = preferences.settings_snapshot()
	_apply_preferences(key)

func _commit_setting(key: String, value: Variant) -> void:
	if preferences.progress_mode_switching():
		return
	if key == "master_volume":
		host.get_node("Settings/Card/MasterVolume").value = float(value) * 100.0
	elif key == "window_mode":
		host._settings._select_mode({"窗口":0,"全屏":1,"无边框":2}[value])
	else:
		_write_setting(key, value)

func _write_setting(key:String,value:Variant) -> void:
	if key in NOTE_TIMERS:
		value = float(value) - NOTE_TIME_OFFSET
	system_hub.write_setting(key,value)

func _load_preferences(path: String) -> void:
	_loaded_settings_path = path
	var config := ConfigFile.new()
	var stored := {}
	if config.load(path) == OK:
		for key: String in _default_preferences:
			if config.has_section_key(SECTION, key):
				stored[key] = config.get_value(SECTION, key)
				if key in NOTE_TIMERS and (stored[key] is float or stored[key] is int):
					stored[key] = float(stored[key]) + NOTE_TIME_OFFSET
	if not config.has_section_key("audio","master_volume"):
		host.get_node("Settings/Card/MasterVolume").set_value_no_signal(80.)
		host._settings._apply_volume(80.)
	preferences.apply_settings(_default_preferences)
	preferences.apply_settings(stored)
	_sync_window_settings()
	_apply_preferences()

func _apply_preferences(changed := "") -> void:
	if changed.is_empty() or preferences.is_audio_setting(changed):
		_set_gain(UI_BUS,values.ui_volume)
		_set_gain("FormalMovie",values.get("movie_volume",1.))
		_set_gain("FormalMusic",values.get("music_volume",1.))
		_set_gain("FormalEffect",values.get("se_volume",1.))
		_voice_gain()
		FX.sync_mix()
		if not changed.is_empty():
			return
	var brightness: float = values.brightness
	var tint := Color(brightness, brightness, brightness)
	host._presentation.modulate = tint
	host._story.modulate = tint
	host._title.modulate = tint
	reader.apply()

func _set_gain(bus: String, gain: float) -> void:
	var index := AudioServer.get_bus_index(bus)
	AudioServer.set_bus_mute(index, gain <= 0)
	AudioServer.set_bus_volume_db(index, linear_to_db(maxf(0.0001, gain)))

func _voice_gain() -> void:
	var speaker: String = SPEAKERS.get(host._raw_speaker, host._raw_speaker)
	if not values.has("character_volume/"+speaker):speaker="其他角色"
	var gain: float = values.voice_volume * float(values.get("character_volume/" + speaker, 1.0))
	_set_gain(VOICE_BUS, 0.0 if values.get("character_muted/" + speaker, false) else gain)

func _progress_mode_changed(state: Dictionary) -> void:
	var path: String = host.settings_path()
	var busy: bool = state.get("busy") == true
	if not busy and path != _loaded_settings_path:
		_load_preferences(path)
	if _progress_favorites.apply_mode(state, path):
		sync_continue.call_deferred()
		actions.set_selection(favorites.has(_favorite_key()), mode)
	_update_progress_resume(state)

func _favorite_key() -> String:
	var ref: Dictionary = host._reference(host._state)
	return JSON.stringify([host._current_product, ref.get("source"), ref.get("scene"), ref.get("step")])

func _state_changed(state: Dictionary) -> void:
	if state.get("kind") not in ["line", "action", "age_intermission"] or host._cinema_owns_input():
		local_read_mode = ""
	elif not host._chapter_line.is_empty() and (local_read_mode == "自动" or host._chapter_line.get("auto_active", false)):
		local_read_mode = ""
	elapsed = 0.0
	actions.set_selection(favorites.has(_favorite_key()), mode)
	_sync_nameplate()
	actions.visible = state.get("kind") in ["line","choice"]
	reader.state_changed(state)
	host._sync_choice_jump_controls()
	pictures.changed(self,state)
	_sync_sidebar()
	_voice_gain()

func _sync_nameplate() -> void:
	if actions!=null and actions._caption!=null:
		reader.plate()

func _story_action(action: String) -> void:
	if pending_quick_load != null:
		return
	if not host._playing or host._overlay != null or host._confirm.visible or not host._toolbar.visible:
		return
	match action:
		"下一句":host._advance()
		"上一选项","下一选项":request_choice_jump(-1 if action=="上一选项" else 1)
		"标题": host._request_title()
		"退出": host._ask("退出游戏？",_quit)
		"帮助": system_hub.help_page()
		"退出回想":
			if host._gallery_recall.active(): host._finish_gallery_recall()
			elif host._replay_projection_active(): host._request_title()
		"快捷菜单": open_sidebar()
		"注释":
			if not actions._hint.is_empty():
				reader.reading_note.present(actions._hint,true)
		"角色语音":
			host._open_overlay(host._settings)
			if host._overlay==host._settings: preferences.open_settings("角色语音")
		"日志": host._open_navigation(false)
		"流程图": host._open_navigation(true)
		"设置": host._open_overlay(host._settings)
		"存档", "读档":
			var save := action == "存档"
			if (save and host._save_button.disabled) or (not save and not can_load()):
				storage_feedback("当前位置无法%s。" % action)
			else:
				host._open_slots("save" if save else "load")
		"快速存档", "快速读档":
			_request_quick("save" if action == "快速存档" else "load")
		"截图": _take_capture()
		"重听":
			if not host._replay.disabled:
				host._replay.pressed.emit()
		"收藏":
			if host._state.get("kind")!="line" or host._replay_projection_active():
				return
			if not _progress_favorites.toggle(_favorite_key()):
				favorite_failure(_favorite_key(),_sync_favorite)
			else:
				storage_feedback("已加入收藏" if favorites.has(_favorite_key()) else "已取消收藏")
		"自动", "快进":
			toggle_reading_mode(action)
			return
	actions.set_selection(favorites.has(_favorite_key()), mode)

func _show_note(body:String,heading:bool) -> void:
	feedback.hide()
	reader.reading_note.expose(false)
	var h := H.hui().get_multiline_string_size(body,HORIZONTAL_ALIGNMENT_LEFT,634,25,-1,TextServer.BREAK_WORD_BOUND|TextServer.BREAK_ADAPTIVE|TextServer.BREAK_MANDATORY).y
	var height := clampf(284.+h*1.35,388.,846.)
	var sheet = Sheet.create(host,"注释",body,"",Callable(),height,"Reading notes")
	H.veil(sheet)
	if heading:
		H.label(sheet.card,"僕",Rect2(42,113,42,40),26,H.INK)
		H.label(sheet.card,"boku",Rect2(92,113,300,40),25,H.INK,"roman")
	var text:Label = sheet.card.get_node("Body")
	H.font(text,25,H.INK)
	text.add_theme_constant_override("line_spacing",10)
	text.vertical_alignment = VERTICAL_ALIGNMENT_TOP if heading else VERTICAL_ALIGNMENT_CENTER
	H.rect(text,42,157 if heading else 100,636,height-(253 if heading else 196))
	sheet.cancel.text = "继续阅读"
	sheet.cancel.icon = H.icon("back",21)
	sheet.cancel.set_meta("ui_tone","back")
	sheet.card.get_node("Close").grab_focus()
	FX.cue("paper")

func _sync_favorite() -> void:
	actions.set_selection(favorites.has(_favorite_key()),mode)

func favorite_failure(key:String,refresh:Callable) -> void:
	feedback.hide()
	FX.cue("issue")
	var was:bool = favorites.has(key)
	var domain:String = host.settings_path()
	var sheet = Sheet.create(host,"收藏未能保存","", "重试收藏",func() -> void:
		if domain!=host.settings_path() or was!=favorites.has(key):
			storage_feedback("阅读进度或收藏状态已改变，请重新选择。")
		elif _progress_favorites.toggle(key):
			if refresh.is_valid(): refresh.call()
			_sync_favorite()
			if was: storage_feedback("已取消收藏")
			else: _show_feedback("已加入收藏",false,["已加入收藏","请在台词日志中查看","heart"])
		else:
			favorite_failure(key,refresh),376,"Notice")
	_notice_detail(sheet,"heart","本句的收藏状态未更改。","请稍后再试一次。")

func _notice_detail(sheet,key:String,detail:String,hint:String) -> void:
	sheet.cancel.text = "返回"
	sheet.cancel.icon = H.icon("back",20)
	sheet.accept.icon = H.icon("loop" if key=="heart" else "right",20)
	H.rect(sheet.cancel,357,294,134,48)
	H.rect(sheet.accept,510,294,168,48)
	var icon := Panel.new()
	sheet.card.add_child(icon)
	H.rect(icon,43,128,102,102)
	icon.rotation_degrees = -5
	icon.add_theme_stylebox_override("panel",H.box(Color("#eff4f3"),H.RULE,1,0,4))
	H.pic(icon,H.icon(key,84),Rect2(30,30,42,42),H.INK)
	var mark := H.label(sheet.card,"!",Rect2(118,199,36,36),24,Color.WHITE,"sans",HORIZONTAL_ALIGNMENT_CENTER)
	mark.add_theme_stylebox_override("normal",H.box(H.RED,Color.TRANSPARENT,0,18))
	H.label(sheet.card,detail,Rect2(181,130,468,52),25,H.INK)
	H.label(sheet.card,hint,Rect2(181,187,468,35),17,H.MUTED,"sans")

func toggle_reading_mode(action: String) -> void:
	if action=="快进" and not reader.can_skip():
		storage_feedback("当前台词尚未读过。")
		return
	if pending_quick_load != null:
		return
	if host._state.get("kind") != "line" or host._overlay != null or host._confirm.visible:
		return
	if not host._chapter_line.is_empty() and action == "快进" and not host._chapter_line.get("skip_allowed", false):
		return
	if not host._chapter_line.is_empty() and (action == "自动" or host._chapter_line.get("auto_active", false)):
		if not host._chapter_line.get("auto_allowed", false) or host._chapter_text.phase == "before_glyph":
			return
		host._chapter_line["auto_active"] = host._session.toggle_ot_chapter_auto()
		host._chapter_text.waited = 0.0
		local_read_mode = "快进" if action == "快进" else ""
	else:
		local_read_mode = "" if mode == action else action
	elapsed = 0.0
	actions.set_selection(favorites.has(_favorite_key()), mode)

func stop_fast_reading() -> bool:
	if local_read_mode != "快进":
		return false
	local_read_mode = ""
	elapsed = 0.0
	actions.set_selection(favorites.has(_favorite_key()), mode)
	return true

func _request_quick(mode_name: String) -> void:
	if system_hub.confirm_quick(mode_name):
		return
	var caption := "快速存档" if mode_name == "save" else "快速读档"
	if not host.has_method("request_quick_storage"):
		storage_feedback(caption + "暂不可用。")
		return
	if pending_quick_load != null:
		return
	if requesting_quick_storage:
		storage_feedback("正在处理存读档，请稍候。")
		return
	var origin := get_viewport().gui_get_focus_owner()
	requesting_quick_storage = true
	var result: Variant = host.call("request_quick_storage", mode_name)
	requesting_quick_storage = false
	if not result is Dictionary:
		storage_feedback("未收到%s的结果。" % caption)
		return
	var status: String = str(result.get("status", ""))
	if status == "accepted" and mode_name == "load":
		var id: Variant = result.get("request_id")
		if (id is int or id is String or id is StringName) and not str(id).is_empty() and host.has_signal("quick_storage_finished"):
			pending_quick_load = id
			_pending_quick_key = result.get("key","")
			quick_prior_focus = origin
			quick_sidebar_open = sidebar._target_open
			quick_held.merge(host._held_gestures)
			host._force_skip_keys.clear()
			host._chapter_modifier_keys.clear()
			host._reading_click = ""
			host._right_click_context = -1
			host._set_story_paused(true)
			feedback.focus_mode = Control.FOCUS_ALL
			_show_feedback("正在恢复快速档……", true)
			if _story_has_input() and get_viewport().gui_get_focus_owner() == origin:
				feedback.grab_focus()
		else:
			storage_feedback("快速读档请求已受理，恢复结果尚未确认。")
		return
	_report_quick(mode_name, status, str(result.get("message", "")), get_viewport().gui_get_focus_owner() == origin, result.get("key",""))

func _story_has_input() -> bool:
	var window := get_window()
	var exclusive := window.get_last_exclusive_window()
	return host._playing and host._overlay == null and not host._confirm.visible and (exclusive == null or exclusive == window)

func _quick_finished(request_id: Variant, mode_name: String, status: String, detail: String) -> void:
	if pending_quick_load == null or mode_name != "load" or request_id != pending_quick_load:
		return
	if status not in ["loaded", "failed", "canceled", "cancelled"]:
		return
	var owned := get_viewport().gui_get_focus_owner() == feedback
	pending_quick_load = null
	feedback.focus_mode = Control.FOCUS_NONE
	if _story_has_input():
		host._set_story_paused(false)
		if owned and status != "loaded":
			sidebar._slide_to(quick_sidebar_open)
			if is_instance_valid(quick_prior_focus) and quick_prior_focus.is_visible_in_tree():
				quick_prior_focus.grab_focus()
			else:
				host._focus_base()
	elif host._playing:
		# The confirmation can outlive the storage request. Resume this exact
		# story only when its last modal actually closes.
		quick_paused_state = host._state
		host._set_story_paused(true)
	quick_prior_focus = null
	_report_quick(mode_name, status, detail, owned, _pending_quick_key)
	_pending_quick_key=""

func _report_quick(mode_name: String, status: String, detail: String, owned_focus: bool, key:String="") -> void:
	var caption := "快速存档" if mode_name == "save" else "快速读档"
	if status in ["failed","denied","empty"]:
		FX.cue("issue")
	if status == "saved" and mode_name == "save":
		FX.cue("save")
		_show_feedback(detail if not detail.is_empty() else "快速档已保存。",false,["快速存档完成"+_slot_suffix(key),"","save"])
	elif status == "loaded" and mode_name == "load":
		local_read_mode = ""
		elapsed = 0.0
		actions.set_selection(favorites.has(_favorite_key()), mode)
		if _story_has_input():
			if owned_focus or get_viewport().gui_get_focus_owner() == host._dialogue:
				sidebar._slide_to(false)
			if owned_focus:
				host._focus_base()
		if detail in ["","已读取快速存档。","快速档已读取。","快速读档已完成。","快速存档已读取。"]:
			_show_feedback(detail if not detail.is_empty() else "快速档已读取。",false,["已读取快速存档"+_slot_suffix(key),"","load"])
		else:
			storage_feedback(detail)
	elif status == "empty" and mode_name == "load":
		var empty := detail if not detail.is_empty() else "没有可读取的快速档。"
		if _story_has_input() and host._slot_access_allowed("load") and not host._prelude_active():
			feedback.text = empty
			feedback.hide()
			feedback_timer.stop()
			var sheet = Sheet.create(host,"暂无快速存档","","查看存档",host._open_slots.bind("load"),376,"Notice")
			_notice_detail(sheet,"load","当前进度下还没有快速存档。","可以从手动档或自动档继续阅读。")
		else:
			storage_feedback(empty)
	elif status == "denied":
		storage_feedback(detail if not detail.is_empty() else "当前位置无法%s。" % caption)
	elif status == "busy":
		storage_feedback(detail if not detail.is_empty() else "正在处理存读档，请稍候。")
	elif status in ["canceled", "cancelled"]:
		storage_feedback(detail if not detail.is_empty() else "已取消%s。" % caption)
	elif status == "failed":
		storage_feedback(detail if not detail.is_empty() else "%s失败。" % caption)
	else:
		storage_feedback("无法确认%s的结果。" % caption)

static func _slot_suffix(key:String) -> String:
	if key==Storage.QUICK_KEY:return "　Q01"
	var n:=key.get_slice("-",1).to_int()
	if key.begins_with("quick-") and n>=2 and n<=12:return "　Q%02d"%n
	if key.begins_with("auto-") and n>=1 and n<=6:return "　A%02d"%n
	return ""

func autosave_complete(key:String) -> void:
	if Engine.has_meta(&"wingless_movie_recording"):
		return
	if pending_quick_load==null:
		_show_feedback("已自动存档。",false,["自动存档完成"+_slot_suffix(key),"","save"])

func storage_feedback(message: String) -> void:
	if pending_quick_load == null:
		_show_feedback(message, false)

func _show_feedback(message:String,persistent:bool,card:PackedStringArray=[]) -> void:
	if Engine.has_meta(&"wingless_movie_recording") and (message in ["已切换到全通进度。","已切换到个人进度。","已自动存档。"] or (card.size()==3 and card[2] in ["save","load"] and not persistent)):
		return
	if host._overlay==host._slots and message=="存档已保存。" and note.text==message:
		# The slot sheet already owns a visible receipt above its summary.
		feedback_timer.stop()
		feedback.hide()
		return
	if message=="已自动存档。" and card.is_empty():
		card = PackedStringArray(["自动存档完成","","save"])
	var story:bool = host._playing and host._overlay==null
	var rows:int = host._message.get_line_count()
	var crowded:bool = story and host._dialogue.visible and (rows>=3 or (rows>=2 and host._message.get_theme_font_size("normal_font_size")>34))
	if persistent:
		feedback.present_load(message,"",_slot_suffix(_pending_quick_key).trim_prefix("　"))
		feedback_timer.stop()
	else:
		feedback.present(message,card,story,mode,crowded)
		feedback_timer.start(2.3 if not card.is_empty() else (2.05 if message.length()<=12 else 3.0))

func _take_capture() -> void:
	if DisplayServer.get_name() == "headless" or host._overlay != null:
		return
	host._remember_focus()
	host._overlay = capture
	host._set_story_paused(true)
	sidebar.hide()
	feedback.hide()
	feedback_timer.stop()
	capture.present_story(host)

func sidebar_owns_focus() -> bool:
	if sidebar == null or not sidebar.is_visible_in_tree():
		return false
	var focus := get_viewport().gui_get_focus_owner()
	return focus != null and sidebar.is_ancestor_of(focus)

func open_sidebar() -> void:
	if sidebar._target_open:
		close_sidebar()
		return
	if host._gallery_recall.active():
		host._finish_gallery_recall()
		return
	if host._replay_projection_active():
		host._request_title()
		return
	_sync_sidebar()
	if not sidebar.is_visible_in_tree():
		return
	FX.cue("paper")
	sidebar._slide_to(true)
	sidebar.get_node("Rows/SideSheet/Close").grab_focus()

func close_sidebar() -> void:
	if sidebar._target_open:
		FX.cue("back")
	sidebar._slide_to(false)
	host._focus_base()

func _input(event: InputEvent) -> void:
	if get_window().has_meta(&"wingless_maker"):
		if get_window().get_meta(&"wingless_maker").take(event):return
	if host!=null and host._title.is_visible_in_tree() and artwork.visible and host._overlay==null and not host._confirm.visible and not host.has_node("SystemSheet") and host._pending_title_action<0 and host._pending_title_product.is_empty() and event.is_action_pressed("ui_cancel") and not event.is_echo():
		get_viewport().set_input_as_handled()
		_title_action(6)
		return
	if host == null or (pending_quick_load == null and quick_held.is_empty()):
		return
	var gesture: String = host._physical_gesture(event)
	if pending_quick_load == null:
		if not quick_held.has(gesture):
			return
		if event.is_pressed() and not event.is_echo() and not event.is_canceled():
			quick_held.erase(gesture)
			return
	if event.is_pressed() and not event.is_canceled():
		if not gesture.is_empty():
			quick_held[gesture] = true
	else:
		quick_held.erase(gesture)
		host._held_gestures.erase(gesture)
		host._reference_audio_context.observe(event)
		host._reference_effect_context.observe(event)
	if pending_quick_load != null and event.is_action_pressed("ui_cancel") and not event.is_echo():
		if host.has_method("cancel_quick_storage"):
			host.call("cancel_quick_storage", pending_quick_load)
		elif "_quick_load_owner" in host and host._quick_load_owner == pending_quick_load:
			# The Player owning this request handles the cancel edge in its _input.
			return
	get_viewport().set_input_as_handled()

func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		quick_held.clear()
		FX.sync_mix()

func _sync_sidebar() -> void:
	sidebar.visible = host._playing and not host._gallery_recall.active() and not host._replay_projection_active() and not host._story_ui_hidden and host._toolbar.visible and host._overlay == null and not host._confirm.visible

func tick(delta: float) -> void:
	system_hub.resume_after_choice()
	if not quick_paused_state.is_empty():
		if not host._playing or not is_same(host._state, quick_paused_state):
			quick_paused_state = {}
		elif _story_has_input():
			quick_paused_state = {}
			host._set_story_paused(false)
	_sync_sidebar()
	if sidebar_owns_focus() and not sidebar._close_timer.is_stopped():
		sidebar._close_timer.stop()
	if sidebar._target_open or mode.is_empty() or host._story_ui_hidden or host._overlay != null or host._confirm.visible or host._state.get("kind") != "line":
		return
	# OT owns automatic acceptance through its glyph phase, source delay and voice wait.
	if not host._chapter_line.is_empty() and mode == "自动":
		return
	if not host._chapter_line.is_empty() and mode == "快进" and not host._chapter_line.get("skip_allowed", false):
		local_read_mode = ""
		actions.set_selection(favorites.has(_favorite_key()), mode)
		return
	elapsed += delta
	var interval:float = reader.delay() if mode=="自动" else reader.skip_interval()
	if elapsed >= interval:
		elapsed = 0.0
		if mode == "快进" or (host._message.visible_characters < 0 and not reader.wait_for_voice()):
			host._advance("fast" if mode == "快进" else "auto")



func is_gallery(panel:Control)->bool:
	return _album!=null and panel==_album


func _create_album()->void:
	if host==null or not is_inside_tree() or not capture.is_inside_tree():return
	var album_class:=preload("res://fast/shelf.gd").obtain(GalleryPath)
	if album_class==null:return
	_album=album_class.new()
	_album.name="Gallery"
	host.add_child(_album)
	host.move_child(_album,capture.get_index())
	_album.closed.connect(host._close_overlay)
	host._bind_gallery(_album)
	_album.visibility_changed.connect(gallery_visibility_changed.emit)
