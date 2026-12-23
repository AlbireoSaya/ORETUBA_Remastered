extends SceneTree
## Run only via the A1 isolated launcher. Real controls + bounded local fixtures, no player profile.
const Store = preload("res://formal/player_storage.gd")
const Persist = preload("res://system/persist.gd")
const Hub = preload("res://system/hub.gd")
const Bindings = preload("res://system/bindings.gd")
const Sheet = preload("res://system/sheet.gd")
const Help = preload("res://system/help.gd")
const Capture = preload("res://dialogue/screenshot_panel.gd")
const Canvas = preload("res://formal/ui/h12_canvas.gd")
var checks := {}
var details := {}
var target: Vector2i
var out: String
var stage: Control
var events: Array[String] = []
var real := false
var slots
var prefs
var history
var capture
var original_slot := ""
var last_jump := ""
var real_voice := ""
var profile: String


func _initialize() -> void:
	out = OS.get_environment("A1_OUT")
	real = DisplayServer.get_name() != "headless"
	if out.is_empty() and not real:
		out = OS.get_environment("APPDATA")
	profile = OS.get_user_data_dir()
	if out.is_empty() or (not real and not profile.to_lower().replace("\\","/").contains("/system/light/")):
		printerr("Isolated probe root required: ",profile)
		quit(2)
		return
	var size := OS.get_environment("A1_SIZE").split("x")
	target = Vector2i(int(size[0]),int(size[1])) if size.size()==2 else Vector2i(1280,960)
	_run.call_deferred()


func mark(key: String,ok: bool) -> void:
	checks[key] = ok
	if not ok:
		print("NOT_OK ",key)


func _run() -> void:
	stage = Control.new()
	root.add_child(stage)
	current_scene = stage
	stage.size = Vector2(1280,960)
	root.content_scale_size = Vector2i(1280,960)
	root.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	root.size = target
	Canvas.install(stage)
	await settle()
	if real:
		mark("window_size",root.size == target)
		snapshot_info("launch")
	await test_prefs()
	await test_storage()
	await test_history()
	await test_screenshot()
	await test_help()
	await settle()
	var record := {"ok":not checks.is_empty() and not checks.values().has(false),"checks":checks,"size":[root.size.x,root.size.y],"display":DisplayServer.get_name(),"profile":profile,"details":details,"events":events}
	var file := FileAccess.open(out.path_join("result.json"),FileAccess.WRITE)
	if file == null:
		quit(3)
		return
	file.store_line(JSON.stringify(record,"  "))
	file.close()
	print("SYSTEM_PROBE ",record.ok," ",checks.size()," checks")
	quit(0 if record.ok else 1)


func snapshot_info(key: String) -> void:
	details[key] = [root.size.x,root.size.y]


func settle() -> void:
	for frame in 4:
		await process_frame


func picture(name: String) -> void:
	if real:
		await create_timer(0.3).timeout
		await RenderingServer.frame_post_draw
		var frame := root.get_texture().get_image()
		mark(name+"_png",frame != null and not frame.is_empty() and frame.save_png(out.path_join(name+".png"))==OK)


func test_prefs() -> void:
	prefs = load("res://formal/ui/preferences.tscn").instantiate()
	stage.add_child(prefs)
	prefs.open_settings()
	await settle()
	mark("settings_nine_pages",prefs._pages.size()==9 and prefs._tabs.size()==9)
	var defaults: Dictionary = prefs.settings_snapshot()
	prefs.apply_settings({"text_size":56,"line_spacing":44,"font_family":"黑体","brightness":2.0,"show_name":false})
	mark("max_font",prefs._values.text_size==40 and prefs._values.line_spacing==22 and prefs._values.brightness==1.2 and not prefs._sample_name.visible)
	prefs._activate(1)
	prefs._set_reading(true)
	await settle()
	mark("sample_running",not prefs._reader.is_stopped() and prefs._quote.get_theme_font_size("font_size")==31)
	await picture("preferences")
	prefs._activate(6)
	mark("sample_stopped",prefs._reader.is_stopped() and not prefs._audition.playing)
	var initial: Dictionary = prefs._values.bindings.duplicate(true)
	prefs._bind_input(2)
	await settle()
	var event := InputEventKey.new()
	event.keycode = KEY_S
	event.pressed = true
	root.push_input(event,true)
	await settle()
	var modal = stage.get_node_or_null("SystemSheet")
	if modal == null:
		for child in stage.get_children():
			if child.get_script() == Sheet and child.visible:
				modal = child
	mark("key_conflict_prompt",is_instance_valid(modal) and prefs._values.bindings == initial)
	if is_instance_valid(modal):
		modal.resolve()
	await settle()
	mark("key_conflict_swap",prefs._values.bindings.keyboard[2]==KEY_S and prefs._values.bindings.keyboard[4]==KEY_A)
	var swapped: Dictionary = prefs._values.bindings.duplicate(true)
	prefs._bind_input(4)
	await settle()
	event.keycode = KEY_ESCAPE
	root.push_input(event,true)
	await settle()
	mark("key_cancel",prefs._values.bindings==swapped and stage.can_process())
	mark("controller_swap",Bindings.swap(initial,"gamepad",0,JOY_BUTTON_X).gamepad[2]==JOY_BUTTON_A)
	prefs._reset(false)
	mark("reset_page",prefs._values.bindings==initial and prefs._values.text_size==40)
	prefs._reset(true)
	mark("reset_all",prefs.settings_snapshot()==defaults)
	prefs._activate(7)
	await settle()
	mark("progress_unavailable_disabled",prefs._progress_buttons.personal.disabled)
	prefs._ask_departure("quit")
	mark("departure_prompt",prefs._departure.visible)
	prefs.cancel()
	mark("departure_cancel",not prefs._departure.visible and prefs.visible)
	prefs.close()
	var path := "user://prefs-test.cfg"
	mark("first_write",Persist.set_option(path,"formal_ui","bindings",initial))
	mark("second_write",Persist.set_option(path,"formal_ui","bindings",swapped))
	var config := ConfigFile.new()
	mark("persisted",config.load(path)==OK and config.get_value("formal_ui","bindings")==swapped)
	mark("write_failure",not Persist.set_option("user://not_a_directory/denied.cfg","formal_ui","test",false))


func test_storage() -> void:
	slots = load("res://formal/ui/storage.tscn").instantiate()
	stage.add_child(slots)
	var key := Store.slot_key(1)
	var mode := Store.active_mode()
	var img: Image = preload("res://assets/bg63.png").get_image()
	if img.is_compressed():
		img.decompress()
	img.resize(240,180,Image.INTERPOLATE_BILINEAR)
	var summary := {"product":"test","line":"隔离测试 · 存档与预览","time":"2026-12-12 12:34:56","saved_msec":1,"thumbnail":img.save_jpg_to_buffer()}
	if Store.has_revision(key):
		mark("fresh_profile",false)
		return
	mark("save",Store.write(key,{"counter":1},summary,mode))
	mark("wrong_domain",not Store.write(key,{"counter":2},summary,"cleared"))
	mark("read",Store.read(key).get("counter")==1)
	mark("thumbnail",Store.metadata(key).get("texture") is Texture2D)
	mark("memo",Store.annotate(key,"memo","  备注　甲  ",1,mode) and Store.metadata(key).memo=="备注　甲")
	mark("favorite",Store.annotate(key,"starred",true,1,mode) and Store.metadata(key).starred)
	mark("lock",Store.annotate(key,"protected",true,1,mode))
	mark("protected_denied",not Store.write(key,{"counter":3},summary,mode) and not Store.annotate(key,"remove",true,1,mode))
	mark("preserved",Store.read(key).get("counter")==1 and Store.metadata(key).protected)
	slots.bind_numbered_slots(func(index: int) -> Dictionary:
		var record := Store.metadata(slots.key_at(index))
		if not record.is_empty():
			record["title"] = "隔离测试 · 档位 %d" % (index+1)
		return record,func() -> bool: return false)
	slots.open_storage("save",[],0,true)
	await settle()
	mark("locked_ui",slots._primary.disabled and slots._remove.disabled and slots._memo.text=="备注　甲")
	await picture("storage")
	slots._lock.pressed.emit()
	mark("unlock",not Store.metadata(key).protected and not slots._primary.disabled)
	slots._memo.pressed.emit()
	await settle()
	var modal = stage.get_node_or_null("SystemSheet")
	if modal != null:
		modal.input.text = "保留原文"
		modal.dismiss()
	mark("memo_cancel",modal != null and Store.metadata(key).memo=="备注　甲")
	await settle()
	slots._switch_bank(2)
	mark("auto_read_only",slots._primary.disabled and slots.key_at(0)=="auto-01")
	slots._switch_bank(1)
	mark("quick_key",slots.key_at(0)=="quick" and slots.key_at(1)=="quick-02")
	slots._switch_bank(0)
	slots._change_page(19)
	slots._choose_row(5)
	mark("last_slot",slots.selected_slot()==119 and slots._next_page.disabled)
	slots._change_page(-19)
	slots._choose_row(0)
	mark("overwrite",Store.write(key,{"counter":4},summary,mode) and Store.read(key).counter==4)
	mark("stale_revision",not Store.annotate(key,"remove",true,1,mode))
	mark("clear",Store.annotate(key,"remove",true,2,mode) and not Store.has_revision(key) and Store.read(key).is_empty() and Store.metadata(key).is_empty())
	mark("reuse",Store.write(key,{"counter":5},summary,mode) and Store.metadata(key).sequence==3 and Store.read(key).counter==5)
	var file := FileAccess.open(Store.metadata(key).path,FileAccess.WRITE)
	file.store_8(4)
	file.close()
	mark("corruption_no_resurrection",Store.read(key).is_empty() and Store.has_revision(key))
	slots.close()


func read_log(index: int) -> Dictionary:
	return {"id":"unique-%d" % index,"text":"第 %d 句" % index+("　蓝色的天空" if index==14 else ""),"speaker":"乙" if index%2==1 else "甲","can_jump":index!=23}


func test_history() -> void:
	history = load("res://formal/ui/speech_log.tscn").instantiate()
	stage.add_child(history)
	history.jump_requested.connect(func(id: String) -> void: last_jump=id)
	history.voice_requested.connect(func(id: String,_s: String) -> void: real_voice=id)
	history.open_history(86,read_log,func(id: String) -> bool: return id=="unique-14")
	await settle()
	mark("bounded_history",history.first==54 and history._window.size()==32)
	history.search.text = "蓝色"
	history._start_filter()
	await settle()
	mark("search",history.total==1 and history._entries[0].id=="unique-14")
	var row = history._window[0].row
	row.get_node("Jump").activated.emit()
	row.get_node("Voice").activated.emit()
	mark("original_ids",last_jump=="unique-14" and real_voice=="unique-14")
	history.search.text = ""
	for idx in history.people.item_count:
		if history.people.get_item_text(idx)=="乙":
			history.people.select(idx)
			history.people.item_selected.emit(idx)
			break
	await settle()
	mark("speaker_filter",history.total==43 and history._entries[0].speaker=="乙")
	await picture("history")
	history._filter_favorites(true)
	await settle()
	mark("empty_filter",history.total==0 and not history._empty.text.is_empty())
	history.dismiss()


func test_screenshot() -> void:
	capture = Capture.new()
	stage.add_child(capture)
	var frame := Image.create_empty(640,480,false,Image.FORMAT_RGB8)
	frame.fill(Color("#486e94"))
	capture.present(frame)
	capture._select_style(1)
	mark("postcard",capture._frame.get_width()>640 and frame.get_width()==640)
	capture._open_enlarged()
	capture.cancel()
	mark("preview_cancel",capture._sheet.visible and not capture._enlarged.visible)
	capture._pictures_directory = func() -> String: return ""
	capture._export()
	mark("export_failure",capture._status.text.contains("失败"))
	capture._pictures_directory = func() -> String: return out
	capture.saved.connect(func(path: String) -> void: events.append(path))
	capture._export()
	mark("actual_png",events.size()==1 and Image.load_from_file(events[0]).get_size()==capture._frame.get_size())
	capture.close()


func test_help() -> void:
	prefs.open_settings()
	prefs._tabs[0].grab_focus()
	if real:
		await create_timer(0.35).timeout
	Help.open(stage,"prefs",prefs._values)
	await settle()
	var modal = stage.get_node_or_null("SystemSheet")
	mark("help_blocks",modal != null and modal.can_process() and not stage.can_process())
	if modal != null:
		mark("help_bounds",fits_help(modal))
		await picture("help")
		modal.dismiss()
	await settle()
	mark("help_restores",stage.can_process() and prefs._tabs[0].has_focus())
	for page in Help.PAGES:
		Help.open(stage,page,prefs._values)
		await process_frame
		var content = stage.get_node("SystemSheet")
		mark("fits_"+page,fits_help(content))
		content.dismiss()
	prefs.close()

func fits_help(panel) -> bool:
	var count := 0
	for line in panel.card.get_children():
		if line.has_meta("help_row"):
			count += 1
			if line.size.x>579 or line.size.y>107 or line.position.y+line.size.y>panel.cancel.position.y:
				return false
	return count>=2
