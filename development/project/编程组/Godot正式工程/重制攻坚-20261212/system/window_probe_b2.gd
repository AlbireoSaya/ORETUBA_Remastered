extends SceneTree
## Run only via the B2 isolated launcher. Real controls + bounded local fixtures, no player profile.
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
	await test_revisions()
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
	mark("default_notes",prefs._values.dialogue_notes and prefs._values.line_spacing==15 and is_equal_approx(prefs._values.dialogue_transparency,.04))
	for idx in prefs._pages.size():
		prefs._activate(idx)
		await settle()
		await picture("settings-%d" % idx)
		var page: ScrollContainer = prefs._pages[idx]
		for node in page.find_children("*","BaseButton",true,false):
			if node.is_visible_in_tree() and node.get_parent() is Panel:
				mark("in_bounds_%d_%s_%s" % [idx,node.get_parent().name,node.name],node.position.x+node.size.x<=node.get_parent().size.x+1)
		for slider in page.find_children("*","HSlider",true,false):
			mark("slider_%s" % slider.get_parent().name,slider.get_theme_icon("grabber").get_size()==Vector2(26,26))
	prefs._activate(0)
	var sample: TextureRect = prefs._picture
	mark("r12_samples",sample.texture!=null and sample.get_node("Portrait").texture!=null)
	mark("settings_nine_pages",prefs._pages.size()==9 and prefs._tabs.size()==9)
	for all in [false,true]:
		prefs._tabs[0].grab_focus()
		prefs._ask_reset(all)
		await settle()
		var prompt = stage.get_node("SystemSheet")
		await focus_cycle(prompt,"reset_all" if all else "reset_page")
		mark("reset_blocked_"+str(all), prefs._active==0 and prefs._tabs[1].get_focus_mode_with_override()==Control.FOCUS_NONE)
		prompt.dismiss()
		await settle()
		mark("reset_restored_"+str(all),prefs._tabs[0].has_focus() and prefs._tabs[0].get_focus_mode_with_override()==Control.FOCUS_ALL)
	var defaults: Dictionary = prefs.settings_snapshot()
	var opacity: HSlider = prefs._pages[1].find_child("dialogue_transparency",true,false).get_node("Slider")
	mark("default_opacity",is_equal_approx(opacity.value,.96))
	opacity.value = .40
	mark("stored_as_transparency",is_equal_approx(prefs._values.dialogue_transparency,.60))
	prefs.apply_settings(defaults)
	prefs.apply_settings({"text_size":56,"line_spacing":44,"font_family":"黑体","brightness":2.0,"show_name":false})
	mark("max_font",prefs._values.text_size==40 and prefs._values.line_spacing==22 and prefs._values.brightness==1.2 and not prefs._sample_name.visible)
	prefs._activate(1)
	prefs._set_reading(true)
	await settle()
	mark("sample_running",not prefs._reader.is_stopped() and prefs._quote.get_theme_font_size("font_size")==31)
	await picture("preferences")
	mark("preview_max_fits",prefs._quote.position.y+prefs._quote.size.y<=prefs._quote.get_parent().size.y)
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
		await picture("conflict")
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
	slots._remove.grab_focus()
	slots._remove.pressed.emit()
	await settle()
	var deletion = stage.get_node("SystemSheet")
	await focus_cycle(deletion,"delete")
	push_key(KEY_ESCAPE)
	await settle()
	mark("delete_cancel",slots._remove.has_focus() and Store.read(key).get("counter")==1)
	slots._memo.grab_focus()
	slots._memo.pressed.emit()
	await settle()
	var modal = stage.get_node_or_null("SystemSheet")
	if modal != null:
		mark("memo_focus",modal.input.has_focus())
		modal.input.text = "保留原文"
		modal.input.caret_column = 4
		push_key(KEY_LEFT)
		await settle()
		mark("memo_edit",modal.input.has_focus() and modal.input.caret_column==3)
		await focus_cycle(modal,"memo")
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
	var names := ["明日香","京","日和子","鳴","亜衣","小鳩","美咲","鹰志","","未署名"]
	var stems := ["asuka","kyo","hiyoko","naru","ai","kobato","misaki"]
	var quote := "[color]僕(boku)僕と僕(boku)　[color]　".repeat(24)+"★结束"
	history.open_history(names.size(),func(i:int) -> Dictionary:
		var line := quote if i==0 else "从什么时候起，僕(boku)才注意到呢？" if i==7 else "窗外飘着雪。"
		return {"id":"layout-%d" % i,"speaker":names[i],"text":line},func(id:String) -> bool: return id=="layout-6")
	await settle()
	await settle()
	for i in names.size():
		var item: Dictionary = history._window[i]
		var line: RichTextLabel = item.row.get_node("Line")
		mark("line_exact_%d" % i,line.text==item.entry.text and line.get_parsed_text()==item.entry.text and not line.bbcode_enabled)
		mark("line_fit_%d" % i,line.get_content_height()<=line.size.y and line.position.y+line.size.y<=item.row.size.y)
		mark("speaker_%d" % i,item.row.has_node("Avatar") and item.row.get_node("Avatar").texture.resource_path.ends_with("/"+stems[i]+".png") if i<7 else item.row.has_node("Quill" if i==8 else "Pen"))
		mark("voice_%d" % i,item.row.has_node("Voice")== (i==6))
	await picture("avatars")
	history._set_offset(0)
	await picture("long-text")
	history.search.text = "鸣"
	history._start_filter()
	await settle()
	mark("search_display_name",history.total==1 and history._entries[0].speaker=="鳴")
	history.dismiss()


func test_screenshot() -> void:
	capture = Capture.new()
	stage.add_child(capture)
	var frame := Image.create_empty(640,480,false,Image.FORMAT_RGB8)
	frame.fill(Color("#486e94"))
	if prefs._picture.texture:
		var background: Image = prefs._picture.texture.get_image()
		if background.is_compressed():
			background.decompress()
		background.resize(640,480,Image.INTERPOLATE_BILINEAR)
		frame = background
	capture.present(frame)
	await picture("screenshot")
	capture._select_style(1)
	mark("postcard",capture._frame.get_width()>640 and frame.get_width()==640)
	capture._open_enlarged()
	await picture("postcard")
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
		if page=="flow":
			await picture("flow-help")
			mark("all_flow_tips",content.card.has_node("Instruction5"))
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

func push_key(code: Key) -> void:
	for pressed in [true,false]:
		var event := InputEventKey.new()
		event.keycode = code
		event.physical_keycode = code
		event.pressed = pressed
		root.push_input(event,true)


func focus_cycle(panel,kind: String) -> void:
	for code: Key in [KEY_UP,KEY_DOWN,KEY_LEFT,KEY_RIGHT,KEY_TAB]:
		panel.cancel.grab_focus()
		push_key(code)
		await process_frame
		var focus := root.gui_get_focus_owner()
		mark(kind+"_"+OS.get_keycode_string(code),focus!=null and panel.is_ancestor_of(focus))
	for code: JoyButton in [JOY_BUTTON_DPAD_UP,JOY_BUTTON_DPAD_DOWN,JOY_BUTTON_DPAD_LEFT,JOY_BUTTON_DPAD_RIGHT]:
		panel.cancel.grab_focus()
		for pressed in [true,false]:
			var event := InputEventJoypadButton.new()
			event.button_index = code
			event.pressed = pressed
			root.push_input(event,true)
		await process_frame
		var focus := root.gui_get_focus_owner()
		mark(kind+"_pad_"+str(code),focus!=null and panel.is_ancestor_of(focus))
	var at: Control = prefs._tabs[1] if prefs.visible else slots._rows[2]
	for pressed in [true,false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.position = at.get_global_transform_with_canvas() * (at.size/2)
		event.pressed = pressed
		root.push_input(event,true)
	await process_frame
	mark(kind+"_mouse",panel.visible and (prefs._active==0 if prefs.visible else slots.selected_slot()==0))


func break_last_byte(path: String) -> void:
	var f := FileAccess.open(path, FileAccess.READ_WRITE)
	f.seek_end(-1)
	var value := f.get_8()
	f.seek_end(-1)
	f.store_8(value^1)
	f.close()


func test_revisions() -> void:
	var hub = Hub.new()
	stage.add_child(hub)
	hub.ui = {"values":{"quick_count":3,"wheel_sensitivity":0.6}}
	var domain := Store.active_mode()
	for key: String in ["slot-02","quick","auto-01","slot-03"]:
		mark("seed_"+key,Store.write(key,{"n":1},{"saved_msec":101,"line":"不可复现"}))
		var original: String = Store.metadata(key).path
		var digest := FileAccess.get_sha256(original)
		mark("legacy_"+key,Store.metadata(key).sequence==1 and Store.read_slot(key,{}).payload.n==1)
		if key=="slot-03":
			var archive := Store.save_root().path_join("before-row-history-v4").path_join(key)
			DirAccess.make_dir_recursive_absolute(archive)
			var dest := archive.path_join(original.get_file())
			mark("archived_move",DirAccess.rename_absolute(original,dest)==OK)
			original = dest
			var complete := FileAccess.open(archive.path_join("complete"),FileAccess.WRITE)
			complete.close()
			mark("archived_read",Store.read(key).n==1 and Store.metadata(key).backup_recovered)
		var two := key=="auto-01"
		if two:
			mark("second_"+key,Store.write(key,{"n":2},{"saved_msec":102}))
		mark("delete_"+key,Store.annotate(key,"remove",true,2 if two else 1,domain) and not Store.has_revision(key))
		var path := Store.save_root().path_join(key+".marks.cfg")
		var file := FileAccess.open(path,FileAccess.WRITE)
		file.store_string("[slot]\\n")
		file.close()
		mark("invalid_"+key,Store.slot_marks(key).get("invalid",false) and Store.has_revision(key))
		mark("hidden_"+key,Store.metadata(key).is_empty() and Store.read(key).is_empty() and Store.read_slot(key,{}).is_empty() and Store.ranking_headers(key).is_empty())
		mark("not_recent_"+key,hub.latest_slot().is_empty() and hub.latest_quick().is_empty())
		mark("blocked_"+key,not Store.write(key,{"n":3},{}) and not Store.annotate(key,"protected",false,1,domain) and FileAccess.get_sha256(original)==digest)
	mark("rotation_skip_invalid",hub.next_quick()=="quick-02" and hub._pick([2],true)=="auto-02")
	slots.open_storage("load",[],1,false)
	await settle()
	mark("damaged_ui",slots._primary.disabled and slots._remove.disabled and slots._lock.disabled and slots._memo.disabled and slots._detail_title.text=="存档无法读取")
	slots.close()
	for key: String in ["slot-04","quick-02","auto-02"]:
		var rival: String = {"slot-04":"slot-05","quick-02":"quick-03","auto-02":"auto-03"}[key]
		mark("pair1_"+key,Store.write(key,{"n":1},{"saved_msec":10,"line":"rev1"}))
		mark("pair2_"+key,Store.write(key,{"n":2},{"saved_msec":20,"line":"rev2"}))
		mark("rival_"+key,Store.write(rival,{"n":1},{"saved_msec":15,"line":"revR"}))
		mark("rank_before_"+key,hub.latest_slot()==key)
		var bad: String = Store.metadata(key).path
		break_last_byte(bad)
		var good := Store.metadata(key)
		var actual := Store.read_slot(key,{})
		mark("fallback_"+key,good.get("line")=="rev1" and good.get("sequence")==1 and good.get("backup_recovered")==true and Store.read(key).get("n")==1)
		mark("same_generation_"+key,actual.get("backup_recovered")==true and actual.generation.sequence==good.sequence and actual.generation.path==good.path and actual.generation.hash==good.hash)
		mark("rank_after_"+key,hub.latest_slot()==rival)
		if key=="quick-02":
			mark("quick_rank_after",hub.latest_quick()==rival)
		if key=="slot-04":
			slots.open_storage("load",[],3,false)
			await settle()
			mark("backup_label",slots._detail_time.text.contains("备份") and slots._detail_line.text=="rev1")
			slots.close()
		break_last_byte(Store.metadata(rival).path)
		mark("single_bad_"+key,Store.metadata(rival).is_empty() and Store.read(rival).is_empty() and Store.has_revision(rival) and hub.latest_slot()==key)
		if key=="quick-02":
			mark("quick_rank_backup",hub.latest_quick()==key)
		mark("backup_lock_"+key,Store.annotate(key,"protected",true,1,domain) and not Store.write(key,{"n":4}) and not Store.annotate(key,"remove",true,1,domain))
		if key=="quick-02":
			mark("quick_all_blocked",hub.next_quick().is_empty())
		if key=="auto-02":
			mark("auto_skip_damaged_and_lock",hub._pick([2],true)=="auto-04")
		mark("unlock_backup_"+key,Store.annotate(key,"protected",false,1,domain))
		break_last_byte(good.path)
		mark("both_bad_"+key,Store.metadata(key).is_empty() and Store.read_slot(key,{}).is_empty() and hub.latest_slot().is_empty() and not Store.write(key,{"n":5}))
	var wheel := InputEventMouseButton.new()
	wheel.button_index = MOUSE_BUTTON_WHEEL_DOWN
	wheel.pressed = true
	mark("wheel_default",hub._wheel_ready(wheel))
	hub.ui.values.wheel_sensitivity = 0.2
	mark("wheel_soft",not hub._wheel_ready(wheel) and hub._wheel_ready(wheel))
	hub.ui.values.wheel_sensitivity = 1.0
	mark("wheel_fast",hub._wheel_ready(wheel) and is_equal_approx(hub.wheel_scale(),1.5))
	hub.queue_free()
