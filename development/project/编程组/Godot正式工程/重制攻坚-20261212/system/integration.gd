extends SceneTree
## A1 light.py only. Exercise real Player wiring without injecting a route or writing a live profile.
const Store = preload("res://formal/player_storage.gd")
var checks := {}
var player
var ui
var hub
var p
var out := ""


func _initialize() -> void:
	out = OS.get_environment("APPDATA")
	if not OS.get_user_data_dir().replace("\\","/").to_lower().contains("/system/light/"):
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
	ui = player._ui
	hub = ui.system_hub
	p = ui.preferences
	mark("bind",p.hub==hub and ui.storage.hub==hub and ui.capture.hub==hub and player._navigation._speech_log.hub==hub)
	if not checks.bind or not p.has_node("Advanced"):
		quit(4)
		return
	ui._title_action(5)
	await settle()
	mark("settings",player._overlay==player._settings and p.visible and p._active==0)
	p.get_node("Advanced").pressed.emit()
	mark("advanced",player.get_node("Settings/Card").visible and not p.visible)
	mark("credits",player._credits_picker.get_item_text(1).contains("日和子"))
	mark("close_position",player.get_node("Settings/Card/Close").position.y<80)
	player.get_node("Settings/Card/Close").pressed.emit()
	mark("advanced_return",p.visible and not player.get_node("Settings/Card").visible)
	p._activate(1)
	p._change("line_spacing",18)
	p._change("text_size",40)
	p._change("dialogue_color","夜蓝")
	p._change("music_volume",0.45)
	p._change("high_contrast",true)
	p._change("auto_delay",4.5)
	mark("published",ui.values.text_size==40 and ui.values.dialogue_color=="夜蓝" and ui.values.high_contrast and ui.values.line_spacing==18)
	mark("music_mix",is_equal_approx(db_to_linear(AudioServer.get_bus_volume_db(AudioServer.get_bus_index("FormalMusic"))),0.45))
	var cfg := ConfigFile.new()
	mark("persisted",cfg.load(player.settings_path())==OK and cfg.get_value("formal_ui","text_size")==40 and cfg.get_value("formal_ui","high_contrast"))
	p._activate(6)
	p._bind_input(2)
	await settle()
	key(KEY_S)
	await settle()
	var sheet = player.get_node_or_null("SystemSheet")
	mark("conflict",is_instance_valid(sheet) and sheet.accept.visible)
	if sheet != null:
		sheet.resolve()
	await settle()
	ui._load_preferences(player.settings_path())
	mark("reloaded",ui.values.bindings.keyboard[2]==KEY_S and ui.values.bindings.keyboard[4]==KEY_A and ui.values.text_size==40)
	p._device_tabs[1].pressed.emit()
	p._bind_input(0)
	await settle()
	var gamepad := InputEventJoypadButton.new()
	gamepad.button_index = JOY_BUTTON_X
	gamepad.pressed = true
	root.push_input(gamepad,true)
	await settle()
	sheet = player.get_node_or_null("SystemSheet")
	mark("controller_conflict",sheet!=null and sheet.accept.visible)
	if sheet!=null:
		sheet.resolve()
	await settle()
	ui._load_preferences(player.settings_path())
	mark("controller_persisted",ui.values.bindings.gamepad[0]==JOY_BUTTON_X and ui.values.bindings.gamepad[2]==JOY_BUTTON_A)
	p._activate(0)
	p._custom_size()
	await settle()
	sheet = player.get_node_or_null("SystemSheet")
	if sheet!=null:
		sheet.input.text = "72x1"
		sheet.input.text_changed.emit(sheet.input.text)
		mark("custom_invalid",sheet.accept.disabled)
		sheet.input.text = "1600 × 900"
		sheet.input.text_changed.emit(sheet.input.text)
		mark("custom_valid",not sheet.accept.disabled)
		sheet.resolve()
		mark("custom_persisted",cfg.load(player.settings_path())==OK and cfg.get_value("display","windowed_size",Vector2i.ZERO)==Vector2i(1600,900))
	p._change("reduce_motion",true)
	ui._load_preferences(player.settings_path())
	mark("reduce_motion_persisted",ui.values.reduce_motion and p._pages[0].get_meta("reduce_motion",false))
	for bus: String in ["Music","Movie","Effect"]:
		p._play_sample("res://assets/down.wav",bus,"")
		mark("audition_"+bus,p._audition.bus=="Formal"+bus and p._audition.stream!=null)
	for character in p.CHARACTERS:
		if character[0].is_empty():
			continue
		var path: String = "res://system/assets/samples/%s.wav" % character[0]
		p._play_sample(path,"Voice",character[1])
		mark("sample_"+character[0],p._audition.stream!=null and p._audition.stream.resource_path==path)
	p._stop_activity()
	key(KEY_F1)
	await settle()
	sheet = player.get_node_or_null("SystemSheet")
	mark("F1",sheet != null and not player.can_process())
	key(KEY_ESCAPE)
	await settle()
	mark("F1_cancel",player.can_process() and p.visible)
	key(KEY_ESCAPE)
	await settle()
	mark("return_title",player._overlay==null)
	var timeout := Time.get_ticks_msec()+20000
	while not player._title_data_initialized and Time.get_ticks_msec()<timeout:
		await process_frame
	mark("player_available",player._available)
	if player._available:
		ui._title_action(2)
		await settle()
		mark("title_read_only",player._overlay==player._slots and ui.storage._mode_switch.disabled and ui.storage._primary.disabled)
		ui.storage._change_page(8)
		ui.storage._choose_row(1)
		ui.storage.cancel()
		await settle()
		mark("slot_cancel",player._overlay==null and not ui.storage.visible)
		ui._title_action(2)
		mark("slot_reopen",ui.storage.selected_slot()==49)
		ui.storage.cancel()
		hub.load_latest()
		mark("empty_continue",ui.feedback.visible and player._overlay==null)
		for i in 6:
			var q: String = hub.next_quick()
			mark("quick_write_%d" % i, Store.write(q,{"counter":i},{"saved_msec":i+1,"time":"2026-12-12 10:00:0%d" % i,"product":"main"}))
		mark("latest",hub.latest_slot()=="quick-06" and hub.latest_quick()=="quick-06")
		mark("rotation",hub.next_quick()=="quick")
		Store.annotate("quick","protected",true,1,Store.active_mode())
		mark("skip_protected",hub.next_quick()=="quick-02")
		p._change("quick_count",1)
		mark("reduced_rotation",hub.next_quick().is_empty() and hub.latest_quick()=="quick-06")
		ui._title_action(2)
		ui.storage._switch_bank(1)
		mark("old_quick_still_visible",ui.storage._limit()==6 and ui.storage._rows[5].visible)
		ui.storage._choose_row(1)
		mark("quick_record",ui.storage._detail.visible and ui.storage.key_at(1)=="quick-02")
		ui.storage._submit()
		await settle()
		sheet = player.get_node_or_null("SystemSheet")
		mark("load_confirm",sheet != null and sheet.accept.visible)
		key(KEY_ESCAPE)
		await settle()
		mark("load_cancel",player._overlay==player._slots and ui.storage.selected_slot()==1)
		ui.storage._submit()
		await settle()
		sheet = player.get_node_or_null("SystemSheet")
		if sheet != null:
			sheet.resolve()
		mark("bad_payload",player._overlay==player._slots and not ui.note.text.is_empty() and Store.read("quick-02").get("counter")==1)
		ui.storage.cancel()
		await settle()
		ui._title_action(5)
		p._activate(7)
		p._choose_progress_mode("cleared")
		await settle()
		sheet = player.get_node_or_null("SystemSheet")
		mark("switch_prompt",sheet!=null and Store.active_mode()=="personal")
		if sheet!=null:
			sheet.dismiss()
		mark("switch_cancel",Store.active_mode()=="personal" and not p.progress_mode_switching())
		p.cancel()
		await settle()
		ui._title_action(5)
		p._activate(7)
		p._choose_progress_mode("cleared")
		await settle()
		sheet = player.get_node_or_null("SystemSheet")
		if sheet!=null:
			sheet.resolve()
		var deadline := Time.get_ticks_msec()+34000
		while player._progress_modes.busy and Time.get_ticks_msec()<deadline:
			await process_frame
		await settle()
		mark("domain_commit",Store.active_mode()=="cleared" and not p.progress_mode_switching())
		mark("domain_isolation",Store.metadata("quick").is_empty() and not ui.values.high_contrast and ui.values.quick_count==6)
	var record := {"ok":not checks.values().has(false),"checks":checks,"profile":OS.get_user_data_dir(),"display":DisplayServer.get_name()}
	var file := FileAccess.open(out.path_join("integration.json"),FileAccess.WRITE)
	file.store_line(JSON.stringify(record,"  "))
	file.close()
	print("SYSTEM_INTEGRATION ",record.ok," ",checks.size()," checks")
	quit(0 if record.ok else 1)
