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
var _capturing := false
var _redirect := false
var _skip_holds := {}
var _quick_approved := false
var _quick_override := ""
var _auto_scene := ""
var _auto_choice := ""
var _failed_auto := ""
var _auto_retry_ms := 0
var _pending := {}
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
var _retry_default_volume := false
var _retry_prompt := false
var _stored_page := {}
var _pointer_time := 0
var _pointer_hidden := false
var _position_check := 0
var _last_position := Vector2i.ZERO
var _pending_position := Vector2i.ZERO
var _ducking := false
var _voice_check := 0
var _movie_playing := false
var _music_last := -1.0
var _default_aspect: int
const STATIC_TITLE_DELAY_MS := 750
var _title_quiet_since := -1
var _idle_redraw := false
const Output = preload("res://system/visual_options.gd")


func bind_player(interface) -> void:
	ui = interface
	host = ui.host
	_was_focused = host._settings.master_audio.focused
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
	host.get_node("Settings/Card/MasterVolume").value_changed.connect(_ensure_master_key)
	ui.preferences.setting_changed.connect(_on_setting)
	_default_aspect = get_window().content_scale_aspect
	if get_window().has_meta("h12_installing") or get_window().has_node("H12Canvas"):
		_default_aspect = Window.CONTENT_SCALE_ASPECT_EXPAND
		# H12Canvas attaches deferred and initializes the aspect once.
		_apply_display.call_deferred()
	get_window().size_changed.connect(_refresh_window_controls,CONNECT_DEFERRED)
	get_window().window_input.connect(_resume_draws)
	get_window().size_changed.connect(_resume_draws)
	_apply_display()
	_restore_position()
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


func open_storage_settings(mode: String, index: int) -> void:
	if host._overlay != host._slots or host._storage_busy:
		return
	var capture := _capture
	var bank: int = ui.storage.bank
	host._close_overlay()
	host._open_overlay(host._settings)
	if host._overlay == host._settings:
		_stored_page = {"mode":mode,"index":index,"bank":bank,"capture":capture,"domain":Store.active_mode(),"state":host._state}
		ui.preferences._activate(7)
		ui.preferences.get_node("Nav7").grab_focus()

func resume_storage_settings() -> void:
	var page := _stored_page
	_stored_page = {}
	if page.is_empty() or page.domain!=Store.active_mode() or host._overlay!=null or not is_same(page.state,host._state):
		return
	host._open_slots(page.mode)
	if host._overlay == host._slots:
		_capture = page.capture
		ui.storage._switch_bank(page.bank, page.index)
		ui.storage.focus_selected_row()

func _restore_position() -> void:
	if DisplayServer.get_name()=="headless":
		return
	var window := get_window()
	var cfg := ConfigFile.new()
	if not OS.has_feature("mobile") and window.mode==Window.MODE_WINDOWED and ui.values.get("remember_position",true) and cfg.load(host.settings_path())==OK:
		var saved: Variant = cfg.get_value("formal_ui","window_position") if cfg.has_section_key("formal_ui","window_position") else null
		if saved is Vector2i:
			for i in DisplayServer.get_screen_count():
				var area := DisplayServer.screen_get_usable_rect(i)
				if area.has_point(saved):
					window.position = saved.clamp(area.position,(area.end-window.size).max(area.position))
					break
	_last_position = window.position
	_pending_position = window.position

func _input(event: InputEvent) -> void:
	# Child input sees releases even if a new chapter/confirmation now owns
	# the parent. Direct player dispatch goes through consume() instead.
	if _release_skip(event):
		get_viewport().set_input_as_handled()
		return
	if event is InputEventMouse:
		_pointer_time = Time.get_ticks_msec()
		_show_pointer()

func _show_pointer() -> void:
	if _pointer_hidden:
		_pointer_hidden = false
		if Input.mouse_mode == Input.MOUSE_MODE_HIDDEN:
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE

func _exit_tree() -> void:
	# A frame callback from this player must never choose a slot after exit.
	_pending.clear()
	_resume_draws()
	_show_pointer()


# Clear only a mode we enabled. An existing low-power policy belongs
# to the caller, including when this scene exits while still idle.
func _resume_draws(_event: InputEvent = null) -> void:
	_title_quiet_since = -1
	if _idle_redraw:
		_idle_redraw = false
		OS.low_processor_usage_mode = false


# The static title and its settled flow chart can skip unchanged frames.
# Keep ticking at the configured rate. Loading rings use shader TIME, and
# captures, transitions and title paintings require actual draw callbacks.
func _title_draws(now: int) -> void:
	if host._playing or not host._title_data_initialized or not host._available \
			or (host._overlay != null and (host._overlay != host._navigation or not host._navigation.can_idle_flow())) \
			or host._confirm.visible or host._progress_modes.busy \
			or not ui.artwork.is_visible_in_tree() or not host._motion_bridge._title_id.is_empty() \
			or host._quick_load_owner != 0 or ui.pending_quick_load != null \
			or host.has_node("SystemSheet") or get_window().has_meta(&"wingless_maker") \
			or Engine.has_meta(&"wingless_movie_recording") or not Engine.get_write_movie_path().is_empty() \
			or Engine.max_fps <= 0 or OS.low_processor_usage_mode_sleep_usec * Engine.max_fps > 1000000 \
			or RenderingServer.frame_post_draw.has_connections():
		_resume_draws()
		return
	for ring: Control in ui.artwork._rings:
		if ring.visible:
			_resume_draws()
			return
	if not get_tree().get_processed_tweens().is_empty():
		_resume_draws()
		return
	if _title_quiet_since < 0:
		_title_quiet_since = now
	elif now - _title_quiet_since >= STATIC_TITLE_DELAY_MS and not OS.low_processor_usage_mode:
		_idle_redraw = true
		OS.low_processor_usage_mode = true


func _process(_delta: float) -> void:
	Store.Domain.finish_autosave(false)
	if ui == null or ui.values.is_empty() or not is_instance_valid(host) or DisplayServer.get_name()=="headless":
		return
	var now := Time.get_ticks_msec()
	if not host._playing or _title_quiet_since >= 0:
		_title_draws(now)
	var gain_clock := now
	if Engine.has_meta(&"wingless_movie_recording"):
		gain_clock = floori(float(Engine.get_frames_drawn())*(1000.0/60.0))
		if _movie_playing != host._playing:
			_movie_playing = host._playing
			_voice_check = 0
	if gain_clock >= _voice_check:
		_voice_check = gain_clock+90
		var active: bool = ui.values.get("duck_music",false) and host._playing and host._overlay==null and host._chapter_voice_busy()
		var gain: float = float(ui.values.music_volume)*(0.45 if active else 1.0)
		var idx := AudioServer.get_bus_index("FormalMusic")
		if idx>=0 and (gain!=_music_last or active!=_ducking or (active and not is_equal_approx(AudioServer.get_bus_volume_db(idx),linear_to_db(maxf(gain,0.0001))))):
			ui._set_gain("FormalMusic",gain)
			_music_last = gain
			_ducking = active
	var can_hide: bool = ui.values.get("auto_hide_pointer",true) and _was_focused and host._playing and host._state.get("kind")=="line" and host._overlay==null and not host._confirm.visible and not host.has_node("SystemSheet") and Input.get_mouse_button_mask()==0
	if not can_hide:
		_show_pointer()
		_pointer_time = now
	elif now-_pointer_time>=2700 and Input.mouse_mode==Input.MOUSE_MODE_VISIBLE:
		_pointer_hidden = true
		Input.mouse_mode = Input.MOUSE_MODE_HIDDEN
	if not OS.has_feature("mobile") and now>=_position_check and ui.values.get("remember_position",true) and not host._progress_modes.busy:
		_position_check = now+450
		var window := get_window()
		if window.mode==Window.MODE_WINDOWED:
			if _pending_position!=window.position:
				_pending_position = window.position
			elif _pending_position!=_last_position:
				_last_position = _pending_position
				write_setting("window_position",_last_position)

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
		_stored_page.clear()
		_apply_display()
		_restore_position()
		_auto_scene = ""
		_auto_choice = ""
		_failed_auto = ""
		_auto_retry_ms = 0
		_pending.clear()
		ui.selected_slot = 0
		ui.storage.bank = 0
		ui.storage._last = [0,0,0]
		_restore_page()
		if not str(state.get("message","")).is_empty():
			ui.storage_feedback(state.message)


func _sync_retry_domain() -> void:
	var domain: String = host.settings_path()
	if domain != _retry_domain:
		_retry_values.clear()
		_retry_window = false
		_retry_default_volume = false
		_retry_domain = domain


func prepare_domain_audio() -> void:
	# Both window adapters persist inherited geometry when a new domain lacks
	# a display section. Supply its default before they can serialize 100%.
	# Re-read on retry so an existing explicit volume always wins.
	_sync_retry_domain()
	_retry_default_volume = true
	write_settings({})

func _ensure_master_key(value: float) -> void:
	# Older display adapters compare a missing volume to the 100% default.
	# The slider handler runs first. Only fill the missing record, preserving
	# live window geometry and any other changes already written by the adapter.
	_sync_retry_domain()
	_retry_default_volume = false
	var percent := roundi(value)
	if percent!=100 and not _retry_values.has("audio"): return
	var cfg := ConfigFile.new()
	if cfg.load(_retry_domain) == OK and is_same(cfg.get_value("audio", "master_volume", -1), percent):
		if _retry_values.has("audio"):
			_retry_values.audio.erase("master_volume")
			if _retry_values.audio.is_empty(): _retry_values.erase("audio")
		return
	write_settings({"audio":{"master_volume":percent}})

func write_setting(key: String,value: Variant) -> void:
	write_settings({"formal_ui":{key:value}})

func write_settings(changes: Dictionary) -> bool:
	if changes.has("formal_ui") and host._overlay==host._settings and host.settings_path().is_empty() \
			and Store.active_mode()==Store.Domain.CLEARED and Store.Domain.directory_status(Store.Domain.CLEARED_ROOT)=="absent":
		if Store.Domain.begin_write(Store.Domain.CLEARED)==Store.Domain.CLEARED:
			var lease:=Store.Domain.acquire_write_lease(Store.Domain.CLEARED_ROOT)
			if not lease.is_empty():Store.Domain.release_write_lease(lease)
			Store.Domain.finish_write()
	_sync_retry_domain()
	for section: String in changes:
		if not _retry_values.has(section): _retry_values[section] = {}
		_retry_values[section].merge(changes[section],true)
	var cfg := ConfigFile.new()
	if not _retry_domain.is_empty() and cfg.load(_retry_domain) in [OK,ERR_FILE_NOT_FOUND]:
		if _retry_default_volume:
			if cfg.has_section_key("audio","master_volume"):
				_retry_default_volume = false
				if _retry_values.is_empty(): return true
			else:
				cfg.set_value("audio","master_volume",80)
		for section: String in _retry_values:
			for key: String in _retry_values[section]:
				cfg.set_value(section,key,_retry_values[section][key])
		if Persist.commit(cfg,_retry_domain):
			_retry_default_volume = false
			_retry_values.clear()
			return true
	_failed_settings(false)
	return false


func _failed_settings(window := true) -> void:
	_sync_retry_domain()
	_retry_window = _retry_window or window
	if not _retry_prompt:
		_retry_prompt = true
		_offer_retry.call_deferred(_retry_domain)


func _offer_retry(domain: String) -> void:
	_retry_prompt = false
	if domain != host.settings_path() or (_retry_values.is_empty() and not _retry_window and not _retry_default_volume):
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
		# A manual retry must also save a first display change when the
		# existing master volume already matches the slider.
		host._settings._save_settings(true)
	if _retry_default_volume or not _retry_values.is_empty(): write_settings({})
	if _retry_values.is_empty() and not _retry_window and not _retry_default_volume:
		ui._show_feedback("设置已保存",false,["设置已保存","当前偏好已更新","check"])


func _refresh_window_controls() -> void:
	if is_instance_valid(ui.preferences) and ui.preferences.is_visible_in_tree():
		ui.preferences.refresh_window_size()

func _on_setting(key: String,_value: Variant) -> void:
	if key=="window_mode":
		_refresh_window_controls.call_deferred()
	if key in ["mute_unfocused", "master_volume"]:
		_update_mute()
	elif key in ["vsync","frame_cap","aspect","movie_fit","screen_shake"]:
		_apply_display()


func _apply_display() -> void:
	Engine.max_fps = 0 if Engine.has_meta(&"wingless_movie_recording") else ui.values.frame_cap
	motion.apply_preferences(ui.values)
	Output.shake = ui.values.get("screen_shake",true)
	Output.fill_video = ui.values.get("movie_fit","原始比例")=="铺满屏幕"
	if DisplayServer.get_name() != "headless":
		get_window().content_scale_aspect = Window.CONTENT_SCALE_ASPECT_IGNORE if ui.values.get("aspect")=="适应屏幕" else _default_aspect as Window.ContentScaleAspect
	if DisplayServer.get_name() != "headless":
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if ui.values.vsync and not Engine.has_meta(&"wingless_movie_recording") else DisplayServer.VSYNC_DISABLED)
	_update_mute()


func _notification(what: int) -> void:
	match what:
		NOTIFICATION_DISABLED, NOTIFICATION_PAUSED, NOTIFICATION_APPLICATION_PAUSED, \
				NOTIFICATION_APPLICATION_RESUMED, NOTIFICATION_WM_WINDOW_FOCUS_IN, NOTIFICATION_WM_WINDOW_FOCUS_OUT:
			_resume_draws()
	if what == NOTIFICATION_DISABLED or what == NOTIFICATION_PAUSED or what == NOTIFICATION_APPLICATION_PAUSED:
		# A modal or app pause can keep us from seeing the physical release.
		cancel_held_input()
	if what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		_skip_holds.clear()
		_suppressed.clear()
		_was_focused = false
		_update_mute()
	elif what == NOTIFICATION_WM_WINDOW_FOCUS_IN:
		_was_focused = true
		_update_mute()


func _update_mute() -> void:
	if ui == null or ui.values.is_empty():
		return
	var master = host._settings.master_audio
	master.mute_unfocused = ui.values.mute_unfocused
	var mute: bool = master.focus_changed(_was_focused)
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


const TitleProgress = preload("res://formal/title_opening_progress.gd")
const Ranking = preload("res://fast/ranking.gd")

func _pick(banks: Array,write: bool,all_quick := false) -> String:
	var view:=Store.DirectoryView.new()
	var roster:={}
	var keys:Variant=null if write else TitleProgress.ranking_keys("",roster)
	if keys==null:roster.clear()
	var pending:=PackedStringArray()
	for bank: int in banks:
		var count := 120 if bank == 0 else (12 if all_quick else quick_capacity()) if bank == 1 else 6
		for i in count:
			var key := _bank_key(bank,i)
			if keys != null and not keys.has(key.to_lower()):
				continue
			# A free cell always wins. Avoid decoding every preceding save
			# just to fill the next empty slot in a rotating bank.
			if write and not Store.view_exists(view, key) and not Store.slot_marks(key).get("protected", false):
				return key
			pending.append(key)
	if not write:
		return Ranking.new().latest(pending, roster)
	var selected := ""
	var best := 0
	for key in pending:
		var entry := Store.view_record(view, key, "", false)
		if entry.is_empty() or entry.get("protected", false) or entry.get("damaged_peer", false):
			continue
		var stamp := Ranking._stamp(entry)
		if selected.is_empty() or stamp < best:
			selected = key
			best = stamp
	return selected


static func has_continue(mode: String) -> bool:
	var view:=Store.DirectoryView.new()
	var keys: Variant = TitleProgress.ranking_keys(mode)
	for bank in 3:
		for index in [120,12,6][bank]:
			var key := _bank_key(bank,index)
			if keys != null and not keys.has(key.to_lower()):
				continue
			if not Store.view_record(view,key,mode,false).is_empty():
				return true
	return false


func latest_slot() -> String:
	return _pick([0,1,2],false,true)


func _has_records(banks: Array) -> bool:
	var view:=Store.DirectoryView.new()
	for bank: int in banks:
		for i in (120 if bank == 0 else 12 if bank == 1 else 6):
			if Store.view_exists(view,_bank_key(bank,i)):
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
		ui.storage._switch_bank(bank, index)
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


static func thumbnail_region(extent: Vector2i, framed: bool) -> Rect2i:
	# H12Canvas centers the story and draws only the margins outside it.
	# An expanded movie or a stretched window uses the full frame.
	if not framed:
		return Rect2i(Vector2i.ZERO,extent)
	var h := minf(extent.y,extent.x*.75)
	var inner := Vector2i(roundi(h*4./3.),roundi(h))
	return Rect2i((extent-inner)/2,inner)

func _can_draw_slot() -> bool:
	return is_inside_tree() and RenderingServer.render_loop_enabled \
			and DisplayServer.window_can_draw(get_window().get_window_id())


func capture_slot() -> void:
	# A confirmed quick save already captured the scene before its modal.
	# The last drawn frame here would still contain the prompt.
	if _quick_approved:
		return
	_capture = PackedByteArray()
	if not host._playing or not ui.values.thumbnail or not _can_draw_slot():
		return
	# Render once without swapping buffers when a receipt or quick menu
	# covers the story. Preserve the live UI's focus, timer and animation.
	var transient: Dictionary = {}
	for item: CanvasItem in [ui.feedback,ui.sidebar]:
		if item.is_visible_in_tree():
			transient[item] = item.modulate
			item.modulate.a = 0
	if not transient.is_empty():
		_capturing = true
		RenderingServer.force_draw(false)
		_capturing = false
	var frame := get_viewport().get_texture().get_image()
	for item: CanvasItem in transient:
		item.modulate = transient[item]
	if frame == null or frame.is_empty():
		return
	var canvas := get_window().get_node_or_null("H12Canvas") as CanvasLayer
	var framed := canvas!=null and canvas.visible and get_window().content_scale_aspect!=Window.CONTENT_SCALE_ASPECT_IGNORE
	var region := thumbnail_region(frame.get_size(),framed)
	var target := Vector2i(480, clampi(roundi(480.0*region.size.y/region.size.x),1,640))
	var scaled:=preload("res://fast/scale.gd").sample(frame,region,target)
	if scaled!=null:
		frame=scaled
	else:
		if region.size!=frame.get_size():frame=frame.get_region(region)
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
	if ui.values.thumbnail and not _capture.is_empty():
		summary["thumbnail"] = _capture


func _auto_state(state: Dictionary) -> void:
	if state.get("kind") in ["line","choice","title"]:Store.Domain.finish_autosave()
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


func _owns_autosave(ticket: Dictionary) -> bool:
	return not ticket.is_empty() and is_same(ticket, _pending) and is_inside_tree() and not is_queued_for_deletion() \
			and is_instance_valid(host) and not host.is_queued_for_deletion() \
			and is_instance_valid(ui) and not ui.is_queued_for_deletion()


func _autosave(ticket: Dictionary) -> void:
	# A minimized window or a suspended renderer may never submit a frame.
	# Save progress without a thumbnail instead of waiting for an old image.
	var wait_for_draw := _can_draw_slot()
	if wait_for_draw:
		await RenderingServer.frame_post_draw
		if not _owns_autosave(ticket):
			return
		# Never request a clean redraw from inside another draw.
		if _capturing or ui.feedback.is_visible_in_tree() or ui.sidebar.is_visible_in_tree():
			await get_tree().process_frame
	else:
		await get_tree().process_frame
	if not _owns_autosave(ticket) or not is_same(ticket.state,host._state) or ticket.mode != Store.active_mode():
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
	var label:={"scene":ticket.scene,"choice":ticket.choice}
	var complete:=_autosave_result.bind(label,event_id,again,key)
	if wait_for_draw:
		capture_slot()
	else:
		_capture = PackedByteArray()
	var result:Dictionary=host._write_slot(key,host._bookmark(),{},complete)
	host._storage_busy = false
	if result.status!="posting":complete.call(result)


func _autosave_result(result:Dictionary,ticket:Dictionary,event_id:String,again:bool,key:String)->void:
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
		ui.autosave_complete(key)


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


func _quick_from_grid(mode: String) -> void:
	var saving := mode == "save"
	if not host._title_data_initialized or host._np_credits_active() or (saving and not ui.can_save()) or (not saving and not ui.can_load()):
		ui.storage_feedback("当前无法快速存档。" if saving else "当前无法快速读档。")
		return
	var key := next_quick() if saving else latest_quick()
	if key.is_empty():
		ui.storage_feedback("快速档均受保护或无法写入。" if saving else unavailable_quick().message)
		return
	var origin := Store.active_mode()
	var first := Store.metadata(key,"",false)
	var run := func() -> void:
		if origin!=Store.active_mode() or host._overlay!=host._slots or host._storage_busy:
			return
		var current := Store.metadata(key,"",false)
		if current.get("sequence")!=first.get("sequence") or current.get("hash")!=first.get("hash") or (saving and key!=next_quick()):
			ui.storage_feedback("档位已变动，请重新选择。")
			ui.refresh_storage()
			return
		host._close_overlay()
		# Use the pre-overlay thumbnail and the original quick-load custodian.
		_quick_approved = true
		_quick_override = "" if saving else key
		ui._request_quick(mode)
		_quick_approved = false
		_quick_override = ""
	if ui.values.ask_quick:
		Sheet.create(host,"快速存档？" if saving else "读取快速存档？","当前阅读位置将保存到未保护的快速档。" if saving else "未保存的阅读进度将丢失。","保存" if saving else "读取",run)
	else:
		run.call()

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


func submit_slot(key: String, displayed: Dictionary) -> void:
	if host._overlay != host._slots or host._storage_busy or host._confirm.visible:
		return
	var saving: bool = host._slot_mode=="save"
	var mode := Store.active_mode()
	if ui.storage._slot_domain!=mode or key!=ui.storage.key_at(ui.storage.selected_slot()): return
	var expected := Store.slot_expectation(key,displayed,mode)
	var record := Store.metadata(key,mode,false)
	if expected != Store.slot_expectation(key,record,mode):
		ui.refresh_storage()
		ui.note.text = "档位已变动，请重新选择。"
		return
	var occupied := not record.is_empty()
	if saving and (key.begins_with("auto-") or record.get("damaged_peer",false) or record.get("protected",false) or not ui.can_save() or (key.begins_with("quick-") and key.get_slice("-",1).to_int()>quick_capacity())):
		return
	if not occupied and Store.has_revision(key):
		ui.note.text = "存档损坏或无法访问，未改动原文件。"
		return
	if not saving and not occupied:
		return
	var run := func() -> void:
		if mode != Store.active_mode() or host._overlay != host._slots or host._storage_busy:
			return
		if not Store.matches_slot(key,expected,mode):
			ui.refresh_storage()
			ui.note.text = "档位已变动，请重新选择。"
			return
		if saving:
			host._save_slot(key,expected)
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
	if ui.is_gallery(host._overlay):
		return "gallery"
	if host._overlay == host._navigation:
		return "log" if host._navigation._speech_log.visible else "flow"
	return "choice" if host._state.get("kind") == "choice" else "story" if host._playing else "title"


func consume(event: InputEvent) -> bool:
	if _release_skip(event):
		return true
	if host == null or _redirect or host._confirm.visible or ui.pending_quick_load != null or host._progress_modes.busy:
		return false
	if host._cinema_owns_input() or not host._opening_handoff.is_empty() or host._completion.visible:
		return false
	if (event is InputEventKey or event is InputEventJoypadButton) and not Bindings.shortcut_event(event):
		return false
	if event is InputEventKey and event.keycode == KEY_F1 and event.pressed and not event.echo and not event.is_canceled():
		if host._overlay != host._navigation or not host._navigation.has_confirmation():
			help_page()
		return true
	var focus := get_viewport().gui_get_focus_owner()
	if host._overlay == host._slots and not host._storage_busy and not ui.storage.progress_resume_pending() and (event is InputEventKey or event is InputEventJoypadButton):
		var device_name := "keyboard" if event is InputEventKey else "gamepad"
		var value: int = event.keycode if event is InputEventKey else event.button_index
		var command: int = ui.values.bindings[device_name].find(value)
		if command in [10,11]:
			if event.is_pressed() and not event.is_echo() and not event.is_canceled():
				_quick_from_grid("save" if command==10 else "load")
			return true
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
	if index == 17 and event.is_pressed() and not event.is_echo() and not event.is_canceled():
		host._settings._select_mode(0 if host._settings._is_fullscreen() else 1)
		return true
	if not host._playing or host._state.get("kind") not in ["line","choice"] or not host._chapter_skip_menu.is_empty():
		return false
	if index==0 and host._state.kind=="choice" and ui.reader.pending_choice():
		# The reader owns the complete gesture until its last prompt page.
		# Forward releases as well so no event can select the revealed choice.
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
		if event.is_pressed() and not event.is_echo() and not event.is_canceled():
			_forward_skip(event)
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
		14,15: ui.request_choice_jump(-1 if index == 14 else 1)
		18: ui.open_sidebar()
		_:
			var action: String = {2:"自动",4:"快进",5:"重听",6:"日志",7:"截图",8:"存档",9:"读档",
				10:"快速存档",11:"快速读档",12:"流程图",13:"设置",16:"收藏"}.get(index,"")
			if not action.is_empty():
				ui._story_action(action)
	return true


static func _skip_source(event: InputEvent) -> Vector3i:
	if event is InputEventKey:
		return Vector3i(event.device,event.keycode,event.location)
	return Vector3i(event.device,-1-event.button_index,0)

func _forward_skip(source: InputEvent) -> void:
	var id := _skip_source(source)
	if _skip_holds.has(id): return
	var key := InputEventKey.new()
	key.keycode = KEY_CTRL
	key.physical_keycode = KEY_CTRL
	# Give remapped keyboard and controller presses distinct identities. Both
	# can be held alongside actual left/right Ctrl without canceling each other.
	key.device = 65536 + 2*source.device + int(source is InputEventJoypadButton)
	if source is InputEventKey: key.location = source.location
	key.pressed = true
	_skip_holds[id] = key
	_redirect = true
	host._input(key)
	_redirect = false

func cancel_held_input() -> void:
	_suppressed.clear()
	for source: Vector3i in _skip_holds.keys():
		_retire_skip(source, false)


func release_joypad(device: int) -> void:
	# Disconnects may arrive without a matching button-up. Negative button
	# IDs distinguish controllers from remapped keys on the same device.
	for id: Vector3i in _skip_holds.keys():
		if id.x == device and id.y < 0:
			_retire_skip(id, false)


func _release_skip(event: InputEvent) -> bool:
	if _redirect or _skip_holds.is_empty() or (event.is_pressed() and not event.is_canceled()):
		return false
	if not (event is InputEventKey or event is InputEventJoypadButton): return false
	var id := _skip_source(event)
	if not _skip_holds.has(id): return false
	_retire_skip(id,true)
	return true

func _retire_skip(id: Vector3i, dispatch: bool) -> void:
	var key: InputEventKey = _skip_holds[id].duplicate()
	_skip_holds.erase(id)
	key.pressed = false
	if dispatch:
		_redirect = true
		host._input(key)
		_redirect = false
	# Early-returning owners may have consumed Ctrl before modifier cleanup.
	# Only retire this synthetic device, never a physical modifier.
	var side := Vector2i(key.device,key.location)
	host._held_gestures.erase(host._physical_gesture(key))
	host._force_skip_keys.erase(side)
	host._np_fast_input.erase(side)
	host._chapter_modifier_keys.erase("%d:%d"%[key.device,key.location])
	host._observe_reference_input(key)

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
