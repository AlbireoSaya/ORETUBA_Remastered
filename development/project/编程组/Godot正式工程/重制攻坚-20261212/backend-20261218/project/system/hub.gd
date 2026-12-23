extends Node
## System pages use exactly the active player's entry points and committed progress domain.
const Store = preload("res://formal/player_storage.gd")
const Persist = preload("res://system/persist.gd")
const H = preload("res://formal/ui/h12.gd")
const Sheet = preload("res://system/sheet.gd")
const UI = preload("res://system/system_ui.gd")
const FX = preload("res://formal/ui/interface_audio.gd")
const Bindings = preload("res://system/bindings.gd")
const Help = preload("res://system/help.gd")
const Motion = preload("res://system/motion.gd")
var motion
var host
var ui
var _capture := PackedByteArray()
var _redirect := false
var _quick_approved := false
var _quick_override := ""
var _auto_scene := ""
var _auto_choice := ""
var _failed_auto := ""
var _auto_retry_ms := 0
var _pending := {}
var _mute_owner := false
var _suppressed := {}
var _was_focused := true
var _saved_counter := 0
var _choice_mode := ""
var _choice_pending := false
var _wheel_remainder := 0.0
var _wheel_time := 0
var _retry_domain := ""
var _retry_values := {}
var _retry_window := false
var _retry_prompt := false


func bind_player(interface) -> void:
	ui = interface
	host = ui.host
	motion = Motion.new()
	add_child(motion)
	motion.host = host
	ui.preferences.hub = self
	ui.storage.hub = self
	ui.capture.hub = self
	host._navigation._speech_log.hub = self
	host.state_changed.connect(_auto_state)
	host.progress_mode_changed.connect(_domain_changed)
	host._settings.persistence_failed.connect(_failed_settings)
	ui.preferences.setting_changed.connect(_on_setting)
	_style_advanced()
	_apply_display()
	_restore_page()


func wheel_scale() -> float:
	# 60% is the original single-notch response. Reading never jumps two lines.
	return 0.25 + 1.25 * float(ui.values.get("wheel_sensitivity",0.6))


func _wheel_ready(event: InputEventMouseButton) -> bool:
	var now := Time.get_ticks_msec()
	var direction := -1.0 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0
	if now-_wheel_time > 1400 or signf(_wheel_remainder)!=direction:
		_wheel_remainder = 0.0
	_wheel_time = now
	_wheel_remainder += direction * wheel_scale() * (event.factor if event.factor>0.0 else 1.0)
	if absf(_wheel_remainder)<0.9999:
		return false
	_wheel_remainder = fmod(_wheel_remainder,1.0)
	return true


func _clear_choice_mode() -> void:
	_choice_mode = ""
	_choice_pending = false


func track_transition(state: Dictionary,restored: bool) -> void:
	var kind: String = state.get("kind","")
	var prior: String = host._state.get("kind","")
	if restored or host._restoring or host._cinema_owns_input() or kind not in ["choice","action","line"]:
		_clear_choice_mode()
		return
	if prior == "line" or (prior == "action" and not _choice_pending and not ui.mode.is_empty()):
		_choice_mode = ui.mode
		_choice_pending = false
	if prior == "choice" and kind!="choice":
		_choice_pending = not _choice_mode.is_empty()
	if kind=="line" and not _choice_pending:
		_clear_choice_mode()


func resume_after_choice() -> void:
	if not _choice_pending:
		return
	if not host._playing or host._restoring or host._cinema_owns_input() or host._state.get("kind") not in ["action","choice","line"]:
		_clear_choice_mode()
		return
	if host._state.get("kind")!="line" or host._overlay != null or host._confirm.visible or host._story_ui_hidden:
		return
	var action := _choice_mode
	var enabled: bool = ui.values.resume_auto_after_choice if action=="自动" else ui.values.resume_skip_after_choice
	if not enabled or not ui.mode.is_empty() or (action=="快进" and not ui.reader.can_skip()):
		_clear_choice_mode()
		return
	if not host._chapter_line.is_empty() and action=="自动" and host._chapter_text.phase=="before_glyph":
		return
	_clear_choice_mode()
	ui.toggle_reading_mode(action)


func _style_advanced() -> void:
	var card: Panel = host.get_node("Settings/Card")
	UI.paper_card(card)
	H.pic(card,H.icon("quill",60),Rect2(36,35,30,30),H.RED)
	card.get_node("Title").position.x = 81
	card.get_node("Rule").add_theme_stylebox_override("separator",H.box(H.RULE,H.RULE,0))
	H.veil(host.get_node("Settings/Shade"))
	card.get_node("Title").text = "剧情与窗口"
	card.get_node("ReferenceEffects").text = "画面演出效果"
	card.get_node("ReferenceEffectHeld").text = "允许按住修饰键快速交接演出"
	H.rect(card.get_node("Close"),610,22,168,49)
	H.rect(card.get_node("Help"),36,743,741,47)
	card.get_node("Help").text = "右键或 Esc 返回系统设置。"
	for child in card.get_children():
		if child is Label:
			H.font(child,32 if child.name=="Title" else 19,H.RED if child.name=="Title" else H.INK)
		elif child is OptionButton or child is MenuButton:
			UI.style_list(child,21)
		elif child is HSlider:
			UI.style_slider(child)
		elif child is Button:
			H.button(child,"red" if child.name=="Close" else "normal",21)
			if child is CheckButton:
				UI.toggle(child)


func _restore_page() -> void:
	if not ui.values.remember_page:
		return
	var cfg := ConfigFile.new()
	if cfg.load(host.settings_path()) != OK:
		return
	var saved: Variant = cfg.get_value("formal_ui","last_page",Vector2i(-1,-1))
	if saved is Vector2i and saved.x in [0,1,2] and saved.y >= 0 and saved.y < 120:
		ui.storage._slot_domain = Store.active_mode()
		ui.storage.bank = saved.x
		ui.selected_slot = saved.y


func remember_page(bank: int,index: int) -> void:
	if ui.values.remember_page and not host._progress_modes.busy:
		write_setting("last_page",Vector2i(bank,index))


func _domain_changed(state: Dictionary) -> void:
	if not state.get("busy",false):
		_apply_display()
		_auto_scene = ""
		_auto_choice = ""
		_failed_auto = ""
		_auto_retry_ms = 0
		_pending.clear()
		ui.selected_slot = 0
		ui.storage.bank = 0
		_restore_page()
		if not str(state.get("message","")).is_empty():
			ui.storage_feedback(state.message)


func _sync_retry_domain() -> void:
	var domain: String = host.settings_path()
	if domain != _retry_domain:
		_retry_values.clear()
		_retry_window = false
		_retry_domain = domain


func write_setting(key: String,value: Variant) -> void:
	_sync_retry_domain()
	if Persist.set_option(_retry_domain,"formal_ui",key,value):
		_retry_values.erase(key)
	else:
		_retry_values[key] = value
		_failed_settings(false)


func _failed_settings(window := true) -> void:
	_sync_retry_domain()
	_retry_window = _retry_window or window
	if not _retry_prompt:
		_retry_prompt = true
		_offer_retry.call_deferred(_retry_domain)


func _offer_retry(domain: String) -> void:
	_retry_prompt = false
	if domain != host.settings_path() or (_retry_values.is_empty() and not _retry_window):
		return
	if host._overlay != host._settings or host.has_node("SystemSheet") or host._confirm.visible:
		ui.storage_feedback("设置未写入磁盘，请检查空间和写入权限。")
		return
	ui.feedback.hide()
	FX.cue("issue")
	Sheet.issue(host,"设置未能保存","本次调整只在当前会话中生效。","请确认设置文件夹可以写入，然后重试。","settings","重新保存",_retry_settings.bind(domain))


func _retry_settings(domain: String) -> void:
	if domain != host.settings_path() or domain != _retry_domain:
		ui.storage_feedback("阅读进度已切换，请重新确认设置。")
		return
	if _retry_window:
		_retry_window = false
		host._settings._save_settings()
	for key: String in _retry_values.keys():
		write_setting(key,_retry_values[key])
	if _retry_values.is_empty() and not _retry_window:
		ui._show_feedback("设置已保存",false,["设置已保存","当前偏好已更新","check"])


func _on_setting(key: String,_value: Variant) -> void:
	if key in ["vsync","frame_cap","mute_unfocused"]:
		_apply_display()


func _apply_display() -> void:
	Engine.max_fps = ui.values.frame_cap
	motion.apply_preferences(ui.values)
	if DisplayServer.get_name() != "headless":
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if ui.values.vsync else DisplayServer.VSYNC_DISABLED)
	_update_mute()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		_suppressed.clear()
		_was_focused = false
		_update_mute()
	elif what == NOTIFICATION_WM_WINDOW_FOCUS_IN:
		_was_focused = true
		_update_mute()


func _update_mute() -> void:
	if ui == null or ui.values.is_empty():
		return
	var mute: bool = ui.values.mute_unfocused and not _was_focused
	var bus := AudioServer.get_bus_index("Master")
	if mute and not AudioServer.is_bus_mute(bus):
		_mute_owner = true
		AudioServer.set_bus_mute(bus,true)
	elif not mute and _mute_owner:
		AudioServer.set_bus_mute(bus,float(ui.values.master_volume)<=0)
		_mute_owner = false
	if mute and is_instance_valid(ui.preferences):
		ui.preferences._audition.stop()
	FX.sync_mix()


func quick_capacity() -> int:
	return int(ui.values.quick_count)


static func _bank_key(bank: int,i: int) -> String:
	if bank == 0:
		return Store.slot_key(i+1)
	if bank == 2:
		return "auto-%02d" % (i+1)
	return Store.QUICK_KEY if i == 0 else "quick-%02d" % (i+1)


static func _stamp(record: Dictionary) -> int:
	if record.get("saved_msec") is int:
		return record.saved_msec
	if record.get("time") is String and record.time.length() >= 19:
		return Time.get_unix_time_from_datetime_string(record.time)*1000 - Time.get_time_zone_from_system().bias*60000
	return FileAccess.get_modified_time(record.path)*1000


func _pick(banks: Array,write: bool,all_quick := false) -> String:
	var selected := ""
	var best := 0
	var ranked: Array[Dictionary] = []
	for bank: int in banks:
		var count := 120 if bank == 0 else (12 if all_quick else quick_capacity()) if bank == 1 else 6
		for i in count:
			var key := _bank_key(bank,i)
			if not write:
				var cap := -1
				for header in Store.ranking_headers(key):
					cap = maxi(cap,_stamp(header))
				if cap>=0:
					ranked.append({"key":key,"cap":cap})
				continue
			var entry := Store.metadata(key,"",false)
			if entry.is_empty():
				if write and not Store.has_revision(key) and not Store.slot_marks(key).get("protected",false):
					return key
				continue
			if write and (entry.get("protected",false) or entry.get("damaged_peer",false)):
				continue
			var stamp := _stamp(entry)
			if selected.is_empty() or (stamp < best if write else stamp > best):
				best = stamp
				selected = key
	# Verify the top contenders only. A damaged newest generation may lose
	# its position to another slot once its readable backup is considered.
	ranked.sort_custom(func(a: Dictionary,b: Dictionary) -> bool: return a.cap>b.cap)
	for item in ranked:
		if not selected.is_empty() and item.cap<=best:
			break
		var actual := Store.metadata(item.key,"",false)
		if not actual.is_empty() and (selected.is_empty() or _stamp(actual)>best):
			selected = item.key
			best = _stamp(actual)
	return selected


func latest_slot() -> String:
	return _pick([0,1,2],false,true)


func _has_records(banks: Array) -> bool:
	for bank: int in banks:
		for i in (120 if bank == 0 else 12 if bank == 1 else 6):
			if Store.has_revision(_bank_key(bank,i)):
				return true
	return false


func unavailable_quick() -> Dictionary:
	if _has_records([1]):
		return {"status":"failed","message":"快速存档损坏或无法访问，请检查存档和标记文件。"}
	return {"status":"empty","message":"暂无快速存档。"}


func recovery_text(read: Dictionary, quick := false) -> String:
	if read.get("damaged_peer") == true:
		return "已读取可用记录。同槽另有损坏记录，无法判断先后。"
	if read.get("generation",{}).get("archived") == true:
		return "已从旧存档备份读取。"
	if read.get("backup_recovered") == true:
		return "快速档最新记录已损坏，已从备份读取。" if quick else "存档最新记录已损坏，已从备份读取。"
	return ""


func load_latest() -> void:
	var key := latest_slot()
	if key.is_empty():
		ui.storage_feedback("存档损坏或无法访问，请检查存档和标记文件。" if _has_records([0,1,2]) else "还没有可继续的存档。")
		return
	var metadata := Store.metadata(key,"",false)
	if key.begins_with("quick") and metadata.has("chapter_row"):
		_load_quick_key(key)
		return
	host._open_slots("load")
	if host._overlay == host._slots:
		var bank := 2 if key.begins_with("auto-") else 1 if key.begins_with("quick") else 0
		var index := maxi(0,key.get_slice("-",1).to_int()-1)
		ui.storage._switch_bank(bank)
		ui.storage._selected = clampi(index,0,ui.storage._limit()-1)
		ui.storage._render_page()
		ui.storage.focus_selected_row()
		host._select_slot(key,true)


func _load_quick_key(key: String) -> void:
	_quick_override = key
	_quick_approved = true
	ui._request_quick("load")
	_quick_approved = false
	_quick_override = ""


func next_quick() -> String:
	return _pick([1],true)


func latest_quick() -> String:
	if not _quick_override.is_empty():
		return _quick_override
	return _pick([1],false,true)


func capture_slot() -> void:
	# A confirmed quick save already captured the scene before its modal.
	# The last drawn frame here would still contain the prompt.
	if _quick_approved:
		return
	_capture = PackedByteArray()
	if not host._playing or not ui.values.thumbnail or DisplayServer.get_name() == "headless":
		return
	var frame := get_viewport().get_texture().get_image()
	if frame == null or frame.is_empty():
		return
	var target := Vector2i(480, clampi(roundi(480.0*frame.get_height()/frame.get_width()),1,640))
	frame.resize(target.x,target.y,Image.INTERPOLATE_BILINEAR)
	var jpeg := frame.save_jpg_to_buffer(0.82)
	if jpeg.size() < 120*1024:
		_capture = jpeg


func enrich(key: String,summary: Dictionary) -> void:
	if not Store.is_player_slot(key):
		return
	_saved_counter = maxi(_saved_counter+1,roundi(Time.get_unix_time_from_system()*1000.0))
	summary["saved_msec"] = _saved_counter
	summary["speaker"] = host._speaker.text.left(52) if host._speaker.visible else ""
	var ref: Dictionary = summary.get("source_reference",{})
	if not ref.is_empty():
		var chapter: String = host._navigation._history.chapter_title(host._node_id(ref))
		if not chapter.is_empty():
			summary["chapter_title"] = chapter.left(110)
	if key.begins_with("auto-"):
		capture_slot()
	if ui.values.thumbnail and not _capture.is_empty():
		summary["thumbnail"] = _capture


func _auto_state(state: Dictionary) -> void:
	_pending.clear()
	if state.get("kind") == "title":
		_clear_choice_mode()
		_auto_scene = ""
		_auto_choice = ""
		_failed_auto = ""
		_auto_retry_ms = 0
		return
	if state.get("kind") not in ["line","choice"] or host._restoring or host._gallery_recall.active() or host._storage_busy:
		return
	var ref: Dictionary = host._reference(state)
	if not ref.has("scene") or host._prelude_active():
		return
	var setting: String = ui.values.auto_save
	var chapter_name: String = host._navigation._history.chapter_title(host._node_id(ref))
	var scene := JSON.stringify([Store.active_mode(),ref.get("source"),ref.scene if chapter_name.is_empty() else chapter_name])
	var at_choice := JSON.stringify([scene,ref.get("visit_id"),ref.get("step")])
	var chapter: bool = setting in ["每章","章节和选择前"] and _auto_scene != scene
	var choice: bool = setting in ["选择前","章节和选择前"] and state.kind=="choice" and _auto_choice != at_choice
	if chapter or choice:
		_pending = {"state":host._state,"scene":scene,"choice":at_choice if choice else "","mode":Store.active_mode()}
		_autosave(_pending)


func _autosave(ticket: Dictionary) -> void:
	if DisplayServer.get_name() != "headless":
		await RenderingServer.frame_post_draw
	else:
		await get_tree().process_frame
	if ticket.is_empty() or not is_same(ticket,_pending) or not is_same(ticket.state,host._state) or ticket.mode != Store.active_mode():
		return
	if not ui.can_save() or not host._slot_access_allowed("save") or host._restoring or host._prelude_restore_pending:
		return
	_pending = {}
	var event_id: String = ticket.scene if ticket.choice.is_empty() else ticket.choice
	var again := event_id == _failed_auto
	if again and Time.get_ticks_msec() < _auto_retry_ms:
		return
	var key := _pick([2],true)
	if key.is_empty():
		_failed_auto = event_id
		_auto_retry_ms = Time.get_ticks_msec() + 3000
		if not again:
			ui.storage_feedback("自动档已全部保护或无法写入。")
		return
	host._storage_busy = true
	var result: Dictionary = host._write_slot(key,host._bookmark())
	host._storage_busy = false
	# Only a committed slot consumes a chapter or choice. The profile may fail separately.
	if result.status == "saved" or result.get("slot_written", false) == true:
		_auto_scene = ticket.scene
		if not ticket.choice.is_empty():
			_auto_choice = ticket.choice
		_failed_auto = ""
		_auto_retry_ms = 0
	else:
		_failed_auto = event_id
		# No timer or stale checkpoint. Retry on the next eligible state and slow persistent failures.
		_auto_retry_ms = Time.get_ticks_msec() + 3000 if again else 0
		if again:
			return
	if result.status != "saved":
		ui.storage_feedback("自动存档失败。"+str(result.message))
	elif ui.values.show_tips and host._overlay == null:
		ui.storage_feedback("已自动存档。")


func switch_from_storage() -> void:
	var target := "personal" if Store.active_mode()=="cleared" else "cleared"
	var detail := "阅读记录、收藏与存档分别保留。切换后回到标题。"
	if target=="cleared":
		detail += "\n全通关进度会显示未读剧情的标题。"
	Sheet.create(host,"切换阅读进度？",detail,"切换",func() -> void:
		host._close_overlay()
		var state: Dictionary = host.request_progress_mode(target)
		if not state.get("busy",false) and state.get("active") != target:
			host._open_slots(host._slot_mode)
			ui.storage_feedback(str(state.get("message","无法切换进度。"))))


func confirm_quick(mode: String) -> bool:
	if _quick_approved or not ui.values.ask_quick or host._confirm.visible or ui.pending_quick_load != null:
		return false
	var save := mode=="save"
	if save:
		capture_slot()
	var action := func() -> void:
		_quick_approved = true
		ui._request_quick(mode)
		_quick_approved = false
	Sheet.create(host,"快速存档？" if save else "读取快速存档？","当前阅读位置将保存到未保护的快速档。" if save else "未保存的阅读进度将丢失。","保存" if save else "读取",action)
	return true


func submit_slot(key: String) -> void:
	if host._overlay != host._slots or host._storage_busy or host._confirm.visible:
		return
	var saving: bool = host._slot_mode=="save"
	var record := Store.metadata(key,"",false)
	var occupied := not record.is_empty()
	if saving and (key.begins_with("auto-") or record.get("damaged_peer",false) or record.get("protected",false) or not ui.can_save() or (key.begins_with("quick-") and key.get_slice("-",1).to_int()>quick_capacity())):
		return
	if not occupied and Store.has_revision(key):
		ui.note.text = "存档损坏或无法访问，未改动原文件。"
		return
	if not saving and not occupied:
		return
	var mode := Store.active_mode()
	var run := func() -> void:
		if mode != Store.active_mode() or host._overlay != host._slots or host._storage_busy:
			return
		var now := Store.metadata(key,"",false)
		if now.get("hash") != record.get("hash") or now.get("sequence") != record.get("sequence"):
			ui.refresh_storage()
			ui.note.text = "档位已变动，请重新选择。"
			return
		if saving:
			host._save_slot(key)
		elif record.has("chapter_row") and key.begins_with("quick"):
			if not host._title_data_initialized:
				ui.note.text = "正在载入剧情，请稍后再试。"
				return
			host._close_overlay()
			_load_quick_key(key)
		else:
			host._select_slot(key,occupied)
	var number: String = ui.storage._number(ui.storage.selected_slot())
	if saving and (not occupied or ui.values.ask_overwrite):
		Sheet.create(host,"覆盖已有存档？" if occupied else "保存到这个档位？","档位 "+number+(" 中的记录将被替换。" if occupied else " 将记录当前阅读位置。"),"覆盖" if occupied else "保存",run)
	elif not saving and ui.values.ask_load and not host._np_credits_active():
		Sheet.create(host,"读取档位 %s？" % number,"将恢复到所选的阅读位置。未保存的进度将丢失。","读取",run)
	else:
		run.call()


func help_page(page: String = "") -> void:
	if host == null or host._confirm.visible or host._progress_modes.busy:
		return
	Help.open(host,page if not page.is_empty() else current_page(),ui.values)


func current_page() -> String:
	if host._overlay == host._settings:
		return "prefs"
	if host._overlay == host._slots:
		return "save"
	if host._overlay == ui.capture:
		return "capture"
	if host._overlay == ui.gallery:
		return "gallery"
	if host._overlay == host._navigation:
		return "log" if host._navigation._speech_log.visible else "flow"
	return "choice" if host._state.get("kind") == "choice" else "story" if host._playing else "title"


func consume(event: InputEvent) -> bool:
	if host == null or _redirect or host._confirm.visible or ui.pending_quick_load != null or host._progress_modes.busy:
		return false
	if host._cinema_owns_input() or not host._opening_handoff.is_empty() or host._completion.visible:
		return false
	if event is InputEventKey and event.keycode == KEY_F1 and event.pressed and not event.echo:
		if host._overlay != host._navigation or not host._navigation.has_confirmation():
			help_page()
		return true
	var focus := get_viewport().gui_get_focus_owner()
	if host._overlay != null or focus is LineEdit or focus is TextEdit or host._storage_busy:
		return false
	if event is InputEventMouseButton:
		return _mouse(event)
	if not (event is InputEventKey or event is InputEventJoypadButton):
		return false
	var keyboard := event is InputEventKey
	var code: int = event.keycode if keyboard else event.button_index
	var device := "keyboard" if keyboard else "gamepad"
	var bindings: Array = ui.values.bindings[device]
	var index := bindings.find(code)
	if index == 17 and event.is_pressed() and not event.is_echo():
		host._settings._select_mode(0 if host._settings._is_fullscreen() else 1)
		return true
	if not host._playing or host._state.get("kind") not in ["line","choice"] or not host._chapter_skip_menu.is_empty():
		return false
	if keyboard and (event.alt_pressed or event.meta_pressed or (event.ctrl_pressed and code != KEY_CTRL)):
		return false
	if keyboard and host._state.has("np_r10_sha256") and code in [KEY_F7,KEY_F8]:
		return false
	if focus is BaseButton and event.is_action("ui_accept"):
		return false
	if host._state.kind == "choice" and event is InputEventJoypadButton and code in [JOY_BUTTON_A,JOY_BUTTON_B,JOY_BUTTON_DPAD_DOWN,JOY_BUTTON_DPAD_UP,JOY_BUTTON_DPAD_LEFT,JOY_BUTTON_DPAD_RIGHT]:
		return false
	if index < 0:
		# Suppress a removed legacy shortcut; other source-specific commands keep their original path.
		return keyboard and Bindings.KEYS.has(code)
	if keyboard and index == 15 and code == KEY_PAGEDOWN and not host._chapter_line.is_empty() and host._message.visible_characters >= 0:
		# PageDown first reveals an in-progress source line.
		return false
	if keyboard and index in [0,2,3] and code == Bindings.KEYS[index] and not host._story_ui_hidden:
		return false
	if index == 3:
		_redirect_key(KEY_CTRL,event)
		return true
	if event.is_echo() or not event.is_pressed() or event.is_canceled():
		return true
	if host._story_ui_hidden:
		if index in [0,1]:
			host._restore_story_dialogue()
		return true
	if index == 0:
		if host._state.kind == "choice":
			return false
		_redirect_key(KEY_ENTER,event)
		_redirect_key(KEY_ENTER,event,true)
		return true
	if not host._toolbar.visible:
		return false
	match index:
		1: host._hide_story_dialogue()
		14,15: host._jump_reached_choice(-1 if index == 14 else 1)
		18: ui.open_sidebar()
		_:
			var action: String = {2:"自动",4:"快进",5:"重听",6:"日志",7:"截图",8:"存档",9:"读档",
				10:"快速存档",11:"快速读档",12:"流程图",13:"设置",16:"收藏"}.get(index,"")
			if not action.is_empty():
				ui._story_action(action)
	return true


func _redirect_key(code: Key,source: InputEvent,release := false) -> void:
	var forwarded := InputEventKey.new()
	forwarded.keycode = code
	forwarded.physical_keycode = code
	forwarded.device = source.device
	forwarded.pressed = not release and source.is_pressed() and not source.is_canceled()
	_redirect = true
	host._input(forwarded)
	_redirect = false


func _mouse(event: InputEventMouseButton) -> bool:
	if not host._playing or not host._toolbar.visible or host._state.get("kind") != "line" or host._story_ui_hidden:
		return false
	if event.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN] and event.pressed:
		return not _wheel_ready(event)
	if event.button_index not in [MOUSE_BUTTON_RIGHT, MOUSE_BUTTON_MIDDLE]:
		return false
	var right := event.button_index == MOUSE_BUTTON_RIGHT
	var action: String = ui.values.right_click if right else ui.values.middle_click
	if right and (action == "隐藏对话框" or ui.mode == "快进" or not host._force_skip_keys.is_empty()):
		return false
	if event.pressed:
		_suppressed[event.button_index] = true
	elif _suppressed.erase(event.button_index) and not event.is_canceled():
		match action:
			"隐藏对话框": host._hide_story_dialogue()
			"快捷菜单": ui.open_sidebar()
			"打开设置": ui._story_action("设置")
			_: ui._story_action(action)
	return true
