extends SceneTree
## A1 light.py / isolated release runner only. Exercise real Player wiring without injecting a route or writing a live profile.
const Store = preload("res://formal/player_storage.gd")
var checks := {}
var player
var ui
var hub
var p
var out := ""
var real := false
var exported: Array[String] = []
var info := {}
var later_step := ""


func _initialize() -> void:
	out = OS.get_environment("APPDATA")
	real = DisplayServer.get_name() != "headless"
	if real:
		out = OS.get_environment("A1_OUT")
	if out.is_empty() or (not real and not OS.get_user_data_dir().replace("\\","/").to_lower().contains("/system/light/")):
		quit(2)
		return
	run.call_deferred()


func mark(key: String,ok: bool) -> void:
	checks[key] = ok
	if not ok:
		print("NOT_OK ",key)


func settle(n := 3) -> void:
	for i in n:
		await process_frame


func key(code: Key) -> void:
	for pressed in [true,false]:
		var event := InputEventKey.new()
		event.keycode = code
		event.physical_keycode = code
		event.pressed = pressed
		root.push_input(event,true)


func run() -> void:
	player = load("res://formal/player.tscn").instantiate()
	root.add_child(player)
	current_scene = player
	await settle()
	if real:
		var req := OS.get_environment("A1_SIZE").split("x")
		var target := Vector2i(int(req[0]),int(req[1]))
		root.size = target
		await settle()
		mark("window_size",root.size==target)
	ui = player._ui
	hub = ui.system_hub
	p = ui.preferences
	mark("bind",p.hub==hub and ui.storage.hub==hub and ui.capture.hub==hub and player._navigation._speech_log.hub==hub)
	if not checks.bind or not p.has_node("Advanced"):
		quit(4)
		return
	var limit := Time.get_ticks_msec()+35000
	while not player._title_data_initialized and Time.get_ticks_msec()<limit:
		await process_frame
	mark("title_data",player._available)
	if not player._available:
		finish()
		return
	ui._title_action(5)
	await settle()
	# Drive a denied image destination without touching the system Pictures folder.
	var panel = ui.capture
	var frame := Image.create_empty(640,480,false,Image.FORMAT_RGB8)
	frame.fill(Color("#486e94"))
	var prior_overlay = player._overlay
	player._overlay = panel
	panel.present(frame)
	panel._pictures_directory = func() -> String: return ""
	panel._export()
	await settle()
	var retry = player.get_node_or_null("SystemSheet")
	mark("export_issue",retry != null and panel._frame==frame)
	if retry != null:
		panel._pictures_directory = func() -> String: return out
		retry.resolve()
		await settle()
		mark("retry_success",ui.feedback.visible and ui.feedback.text=="截图完成" and panel._frame==frame)
	panel.close()
	ui.feedback.hide()
	player._overlay = prior_overlay
	# The actual denied write is covered by window_probe_b2; exercise its recovery branch here.
	hub._sync_retry_domain()
	hub._retry_values["dialogue_notes"] = true
	hub._failed_settings(false)
	await settle()
	var settings_sheet = player.get_node_or_null("SystemSheet")
	mark("settings_issue",settings_sheet != null)
	if settings_sheet != null:
		settings_sheet.resolve()
		await settle()
		var confirmed := ConfigFile.new()
		mark("settings_retry",hub._retry_values.is_empty() and confirmed.load(player.settings_path())==OK and confirmed.get_value("formal_ui","dialogue_notes")==true)
	ui.feedback.hide()
	p._activate(3)
	await settle()
	var voice: Control = p._pages[3].find_child("ContinueVoice",true,false)
	for enabled: bool in [false,true]:
		var button: Button = voice.get_node("On" if enabled else "Off")
		button.pressed.emit()
		await settle()
		mark("voice_proxy_"+str(enabled),button.button_pressed and player._continue_voice==enabled and player._continue_voice_setting.button_pressed==enabled)
	p._activate(1)
	var opacity: HSlider = p._pages[1].find_child("dialogue_transparency",true,false).get_node("Slider")
	opacity.value = .67
	p._change("dialogue_notes",false)
	ui._load_preferences(player.settings_path())
	mark("stored_opacity_and_notes",not ui.values.dialogue_notes and is_equal_approx(ui.values.dialogue_transparency,.33) and is_equal_approx(opacity.value,.67))
	opacity.value = .96
	p._change("dialogue_notes",true)
	p._activate(0)
	p._change("resume_auto_after_choice",true)
	p._change("resume_skip_after_choice",true)
	p._change("wheel_sensitivity",0.2)
	p._change("quick_count",1)
	ui._load_preferences(player.settings_path())
	mark("reading_reload",ui.values.resume_auto_after_choice and ui.values.resume_skip_after_choice and is_equal_approx(hub.wheel_scale(),0.5))
	p._change("resume_auto_after_choice",false)
	p._change("resume_skip_after_choice",false)
	p._change("wheel_sensitivity",0.6)
	if real:
		var before := root.size
		p._change("window_mode","无边框")
		await settle()
		var cfg := ConfigFile.new()
		mark("borderless",root.borderless and root.mode==Window.MODE_WINDOWED and cfg.load(player.settings_path())==OK and cfg.get_value("display","borderless",false))
		root.borderless=false
		player._settings.reload_progress_domain()
		ui._load_preferences(player.settings_path())
		await settle()
		mark("borderless_reload",root.borderless and ui.values.window_mode=="无边框")
		p._change("window_mode","窗口")
		await settle()
		mark("windowed_again",not root.borderless and root.mode==Window.MODE_WINDOWED)
		root.size=before
		await settle()
	p.cancel()
	await settle()
	ui._title_action(0)
	limit = Time.get_ticks_msec()+45000
	var skip_at := Time.get_ticks_msec()+550
	while Time.get_ticks_msec()<limit:
		if Time.get_ticks_msec()>=skip_at and player._state.get("kind")=="action":
			var act: Dictionary = player._state.get("action",{})
			print("INPUT ",act.get("command")," ",act.get("args",{}).get("service"))
			for pressed in [true,false]:
				var edge := InputEventMouseButton.new()
				edge.button_index = MOUSE_BUTTON_RIGHT
				edge.pressed = pressed
				root.push_input(edge,true)
			skip_at = Time.get_ticks_msec()+3000
		if player._state.get("kind")=="line" and ui.can_save():
			break
		await process_frame
	await settle(5)
	mark("natural_line",player._state.get("kind")=="line" and ui.can_save())
	if not checks.natural_line:
		print("STATE ",player._state.get("kind")," ",player._state.get("action",{}).get("command"))
		finish()
		return
	var original: Dictionary = player._reference(player._state)
	print("REAL_REFERENCE ",JSON.stringify(original))
	mark("auto_save",Store.has_revision("auto-01") and Store.metadata("auto-01").get("source_reference",{}).get("step")==original.step)
	if real:
		await create_timer(0.55).timeout
		await live_capture()
	key(KEY_F5)
	await settle()
	mark("F5",player._overlay==player._slots and player._slot_mode=="save" and not ui.storage._primary.disabled)
	ui.storage._submit()
	await settle()
	var sheet = player.get_node_or_null("SystemSheet")
	mark("new_save_confirmation",sheet!=null)
	if sheet != null:
		sheet.resolve()
	await settle()
	var save := Store.read("slot-01")
	mark("real_bookmark",save.get("bookmark",{}).get("runtime",{}).get("reference",{}).get("step")==original.step)
	mark("real_history",save.has("history") and save.has("progress"))
	ui.storage._submit()
	await settle()
	sheet = player.get_node_or_null("SystemSheet")
	mark("overwrite_ask",sheet!=null)
	key(KEY_ESCAPE)
	await settle()
	mark("overwrite_cancel",Store.metadata("slot-01").get("sequence")==1 and player._overlay==player._slots)
	if real:
		mark("slot_thumbnail",Store.metadata("slot-01").get("texture") is Texture2D)
		await picture("slot")
	ui.storage._lock.pressed.emit()
	mark("real_lock",Store.metadata("slot-01").get("protected")==true and ui.storage._primary.disabled)
	ui.storage.cancel()
	if real:
		await settle(10)
	key(KEY_F7)
	var expect: PackedByteArray = hub._capture
	await settle()
	sheet = player.get_node_or_null("SystemSheet")
	mark("F7",sheet!=null)
	if sheet!=null:
		sheet.resolve()
	await settle()
	mark("real_quick",Store.read("quick").get("bookmark",{}).get("runtime",{}).get("reference",{}).get("step")==original.step)
	if real:
		var quick := Store.metadata("quick")
		mark("quick_thumbnail",quick.get("texture") is Texture2D)
		mark("quick_before_confirmation",not expect.is_empty() and quick.get("thumbnail")==expect)
	key(KEY_B)
	await settle()
	mark("favorite",ui.favorites.has(ui._favorite_key()))
	var next_limit := Time.get_ticks_msec()+14000
	var advancing := 0
	while Time.get_ticks_msec()<next_limit:
		if player._state.get("kind")=="line":
			if player._reference(player._state).get("step")!=original.step:
				break
			if advancing%10==0:
				key(KEY_ENTER)
		advancing+=1
		await process_frame
	mark("real_next_line",player._reference(player._state).get("step")!=original.step and player._state.get("kind")=="line")
	if checks.real_next_line:
		await prepare_fallback(original)
	key(KEY_L)
	await settle()
	var log_page = player._navigation._speech_log
	mark("L",player._overlay==player._navigation and log_page.visible and log_page.total>=1)
	if checks.L:
		await settle(6)
		var top = log_page._window[0].row
		var mark_button: Button = top.get_node("Favorite")
		mark("bookmarked",mark_button.tooltip_text=="取消收藏")
		mark_button.pressed.emit()
		mark("unmark_in_log",mark_button.tooltip_text=="收藏台词")
		mark_button.pressed.emit()
		mark("remark_in_log",mark_button.tooltip_text=="取消收藏")
		log_page._filter_favorites(true)
		await settle(5)
		mark("favorite_projected",log_page.total>=1)
		if log_page.total>=1:
			var first = log_page._window[0].row
			first.get_node("Jump").activated.emit()
			await settle()
			mark("jump_confirm",player._navigation.has_confirmation())
			player._navigation.cancel_confirmation()
			mark("jump_cancel",player._overlay==player._navigation and log_page.visible)
			first.get_node("Jump").activated.emit()
			player._navigation._confirm_jump()
			await settle()
			mark("jump_restored",player._overlay==null and player._reference(player._state).get("step")==original.step)
	if player._overlay!=null:
		player._close_overlay()
	key(KEY_F8)
	await settle()
	sheet = player.get_node_or_null("SystemSheet")
	mark("F8",sheet!=null)
	if sheet!=null:
		sheet.resolve()
	await settle()
	mark("quick_restore",player._overlay==null and player._reference(player._state).get("step")==later_step and ui.feedback.text.contains("读取"))
	mark("quick_disclosed",ui.feedback.visible and ui.feedback.text.contains("无法判断先后") and not ui.feedback.text.contains("最新记录"))
	ui.feedback.hide()
	key(KEY_F6)
	await settle()
	mark("F6",player._overlay==player._slots and player._slot_mode=="load" and not ui.storage._primary.disabled)
	ui.storage._submit()
	await settle()
	sheet = player.get_node_or_null("SystemSheet")
	if sheet!=null:
		sheet.resolve()
	await settle()
	mark("manual_disclosed",ui.feedback.visible and ui.feedback.text.contains("无法判断先后") and not ui.feedback.text.contains("最新记录"))
	ui.feedback.hide()
	mark("manual_restore",player._overlay==null and player._reference(player._state).get("step")==original.step)
	if player._overlay!=null:
		player._close_overlay()
	player._show_title()
	await settle()
	hub.load_latest()
	await settle()
	mark("continue_disclosed",ui.feedback.visible and ui.feedback.text.contains("无法判断先后") and not ui.feedback.text.contains("最新记录"))
	mark("continue",player._playing and player._overlay==null and player._reference(player._state).get("step")==later_step)
	finish()


func prepare_fallback(original: Dictionary) -> void:
	var later: Dictionary = player._reference(player._state)
	later_step = later.step
	mark("unlock_for_second",Store.annotate("slot-01","protected",false,1,Store.active_mode()))
	for code: Key in [KEY_F5,KEY_F7]:
		var slot := "slot-01" if code==KEY_F5 else "quick"
		var first := Store.metadata(slot)
		key(code)
		await settle()
		if code==KEY_F5:
			ui.storage._submit()
			await settle()
		var sheet = player.get_node_or_null("SystemSheet")
		if sheet!=null:
			sheet.resolve()
		await settle()
		if code==KEY_F5:
			ui.storage.cancel()
			await settle()
		var newest := Store.metadata(slot)
		mark("second_real_"+slot,newest.sequence==2 and newest.source_reference.step==later.step)
		if newest.sequence!=2:
			continue
		var path: String = newest.path if code==KEY_F5 else first.path
		var file := FileAccess.open(path, FileAccess.WRITE)
		file.store_8(4)
		file.close()
		var good := Store.metadata(slot)
		var expected: String = original.step if code==KEY_F5 else later.step
		mark("real_summary_"+slot,good.source_reference.step==expected and not good.backup_recovered and good.damaged_peer)
		var a := FileAccess.get_sha256(first.path)
		var b := FileAccess.get_sha256(newest.path)
		mark("refuse_remove_"+slot,not Store.annotate(slot,"remove",true,good.sequence,Store.active_mode()))
		mark("refuse_write_"+slot,not Store.write(slot,{"sample":1}))
		mark("original_unmodified_"+slot,a==FileAccess.get_sha256(first.path) and b==FileAccess.get_sha256(newest.path))
	mark("quick_only_blocked",hub.next_quick().is_empty())
	mark("latest_good",hub.latest_slot()=="quick" and hub.latest_quick()=="quick")


func live_capture() -> void:
	var capture = ui.capture
	capture._pictures_directory = func() -> String: return out
	player.screenshot_saved.connect(func(path: String) -> void: exported.append(path))
	var original_modulate: Color = player._story.modulate
	key(KEY_P)
	await settle(10)
	mark("P",capture.visible and player._overlay==capture and capture._frames.size()==3)
	if checks.P:
		var hashes := []
		for i in 3:
			capture._select_mode(i)
			mark("mode_%d" % i, capture._mode==i and capture._frame.get_size()==root.size)
			hashes.append(hash(capture._frame.get_data()))
		info.rendered = hashes
		mark("clean_differs",hashes[0]!=hashes[2])
		mark("render_restored",player._story.modulate==original_modulate and capture._original.is_empty())
		capture._select_mode(1)
		capture._select_style(1)
		await picture("preview")
		capture._export_button.pressed.emit()
		mark("png",exported.size()==1 and Image.load_from_file(exported[0]).get_size()==capture._frame.get_size())
		capture._open_enlarged()
		key(KEY_ESCAPE)
		await settle()
		mark("close_preview",capture.visible and not capture._enlarged.visible)
		key(KEY_ESCAPE)
		await settle()
		mark("close_capture",player._overlay==null and not ui.capturing and not capture.visible)


func picture(name: String) -> void:
	await create_timer(0.35).timeout
	await RenderingServer.frame_post_draw
	var frame := root.get_texture().get_image()
	mark(name+"_png",frame.save_png(out.path_join(name+".png"))==OK)


func finish() -> void:
	var record := {"ok":not checks.values().has(false),"checks":checks,"profile":OS.get_user_data_dir(),"display":DisplayServer.get_name(),"size":[root.size.x,root.size.y],"details":info}
	var file := FileAccess.open(out.path_join("result.json" if real else "real-story-r03.json"),FileAccess.WRITE)
	file.store_line(JSON.stringify(record,"  "))
	file.close()
	print("SYSTEM_REAL_STORY ",record.ok," ",checks.size()," checks")
	quit(0 if record.ok else 1)
