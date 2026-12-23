extends Node
## Only the private, disposable release host may launch this probe.
var folder := OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var player
var result := {"ok":false,"tests":{},"screens":[]}
var deadline := 0

func _enter_tree() -> void:
	if not folder.contains("/r40native/release/") or OS.get_user_data_dir().replace("\\","/")!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(10)
		return
	process_mode = Node.PROCESS_MODE_ALWAYS
	deadline = Time.get_ticks_msec()+95000
	get_tree().node_added.connect(func(n: Node) -> void:
		if n.scene_file_path == "res://formal/player.tscn": player=n)
	drive.call_deferred()

func _process(_delta: float) -> void:
	if deadline>0 and Time.get_ticks_msec()>deadline:
		check("timeout",false)
		finish()

func check(id: String, ok: bool) -> void:
	result.tests[id] = ok
	report()

func report() -> void:
	var file := FileAccess.open(folder.path_join("result.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(result,"\t"))
	file.close()

func finish() -> void:
	result.ok = not false in result.tests.values()
	report()
	get_tree().quit(0)

func wait_s(seconds: float) -> void:
	await get_tree().create_timer(seconds).timeout

func snap(label: String) -> void:
	await wait_s(.25)
	await RenderingServer.frame_post_draw
	var image := get_window().get_texture().get_image()
	if image==null or image.save_jpg(folder.path_join(label+".jpg"),.95)!=OK:
		check("frame_"+label,false)
		return
	result.screens.append(label)

func click(pos: Vector2,button:=MOUSE_BUTTON_LEFT) -> void:
	var w:=get_window()
	var xy:=w.get_stretch_transform()*w.global_canvas_transform*pos
	var motion:=InputEventMouseMotion.new()
	motion.position=xy
	motion.global_position=xy
	w.push_input(motion)
	await get_tree().process_frame
	for down: bool in [true,false]:
		var event:=InputEventMouseButton.new()
		event.position=xy
		event.global_position=xy
		event.button_index=button
		event.pressed=down
		w.push_input(event)
		await get_tree().process_frame

func press(b: Control) -> void:
	await click(b.get_global_rect().get_center())

func drive() -> void:
	while not is_instance_valid(player) or not player.is_node_ready() or not player._title_data_initialized:
		await get_tree().process_frame
	await wait_s(.5)
	var ui = player._ui
	var prefs = ui.preferences
	var grid = ui.storage
	var fx = load("res://formal/ui/interface_audio.gd")
	var store = load("res://formal/player_storage.gd")
	check("ready",player._available and player._all_ages)
	if not result.tests.ready:
		finish()
		return
	if OS.get_environment("BACKEND_CASE")=="options_restart":
		check("restart_domain",store.active_mode()=="cleared")
		check("restart_preferences",ui.values.quick_count==1 and ui.values.text_size==39 and is_equal_approx(ui.values.master_volume,1.0))
		check("restart_manual",store.metadata("slot-120").get("starred")==true and str(store.metadata("slot-120").get("memo","")).length()==48)
		check("restart_quick",ui.system_hub.latest_quick()=="quick-12" and ui.system_hub.quick_capacity()==1)
		player._open_slots("load")
		grid._switch_bank(1)
		grid._jump_latest()
		check("restart_selected",grid._selected==11 and not grid._primary.disabled)
		await snap("reopened_grid")
		grid._submit()
		if player.has_node("SystemSheet"): player.get_node("SystemSheet").resolve()
		await wait_s(1.5)
		check("restart_load",player._overlay==null and player._playing and player._state.get("kind")=="line" and not player._storage_busy)
		await snap("reopened_line")
		finish()
		return
	await press(ui.artwork.get_node("Menu/Button6"))
	await wait_s(.35)
	check("settings_entry",prefs.is_visible_in_tree())
	if not prefs.is_visible_in_tree():
		await snap("blocked")
		finish()
		return
	var initial: int=fx._live._last_hover
	var m:=InputEventMouseMotion.new()
	m.position=get_window().get_stretch_transform()*get_window().global_canvas_transform*prefs._tabs[2].get_global_rect().get_center()
	m.global_position=m.position
	get_window().push_input(m)
	await get_tree().process_frame
	await get_tree().process_frame
	check("hover_from_motion",fx._live._last_hover>initial)
	for i in prefs.ORDER:
		await press(prefs._tabs[i])
		check("page_"+str(i),prefs._pages[i].is_visible_in_tree())
		await snap("page"+str(i))
	check("official_text",prefs._preview.pages.body.length()>40)
	prefs._activate(2)
	if not prefs._get_switch("skip_effects"): prefs._toggle("skip_effects")
	check("effect_on",player._reference_effect_context.configuration().H9_0_0==1)
	prefs._reset(false)
	var playback := ConfigFile.new()
	check("effect_page_reset",not prefs._get_switch("skip_effects") and player._reference_effect_context.configuration().H9_0_0==0 and playback.load(player.settings_path())==OK and playback.get_value("ot_reference_effects","H9_0_0",-1)==0)
	prefs._activate(3)
	prefs._change("master_volume",1.0)
	check("master_100",playback.load(player.settings_path())==OK and playback.get_value("audio","master_volume",-1)==100)
	var continuing: bool=prefs._get_switch("continue_voice")
	prefs._toggle("continue_voice")
	check("continue_voice_saved",playback.load(player.settings_path())==OK and playback.get_value("reading","continue_voice",continuing)!=continuing)
	prefs._toggle("continue_voice")
	check("footer_clear",prefs.get_node("Advanced").get_rect().end.y<872 and prefs.get_node("QuitGame").get_rect().end.y<=prefs.get_node("Advanced").position.y)
	prefs._activate(1)
	prefs._preview.trial()
	await snap("full")
	check("trial",player.has_node("SystemSheet"))
	var trial=player.get_node("SystemSheet").card.get_node("Trial")
	check("same_dialogue_actions",trial.controls.get_script()==ui.actions.get_script() and trial.controls._buttons[5].disabled)
	trial._tool("自动")
	check("trial_auto",trial._mode=="自动")
	trial._tool("快进")
	check("trial_skip",trial._mode=="快进")
	trial._hide_text()
	check("trial_hidden",not trial.stage.visible)
	trial._advance(1)
	check("trial_restored",trial.stage.visible)
	player.get_node("SystemSheet").dismiss()
	prefs._exact("text_size","对话字号")
	var sheet=player.get_node("SystemSheet")
	sheet.input.text="39"
	sheet.input.text_changed.emit("39")
	sheet.resolve()
	check("exact",ui.values.text_size==39)
	prefs._activate(6)
	for d in 2:
		prefs._select_device(d)
		prefs._bind_input(0)
		sheet=player.get_node("SystemSheet")
		var e: InputEvent
		if d==0:
			e=InputEventKey.new()
			e.keycode=KEY_SPACE
		else:
			e=InputEventJoypadButton.new()
			e.button_index=JOY_BUTTON_Y
		e.pressed=true
		sheet.on_event.call(e)
		var conflict=player.get_node("SystemSheet")
		var old: Array=ui.values.bindings[prefs._device].duplicate()
		conflict.resolve()
		var updated: Array=ui.values.bindings[prefs._device]
		check("swap"+str(d),updated[0]==old[1] and updated[1]==old[0])
	prefs._reset(false)
	prefs._activate(3)
	prefs._tones()
	await snap("audition")
	var list=player.get_node("SystemSheet/AudioList")
	var count:=0
	for key in fx.TONES:
		list._listen(key)
		if fx._live._solo==key and fx._live._bank[key].playing and fx._live._bank[key].stream==fx.sample(key):
			count+=1
		await wait_s(.04)
	check("same_14_streams",count==14)
	list._toggle()
	check("muted",not fx.audition("ok"))
	list._toggle()
	player.get_node("SystemSheet").dismiss()
	await get_tree().process_frame
	prefs._change("hover_sound",false)
	check("hover_suppression",not fx.audition("hover"))
	prefs._change("hover_sound",true)
	prefs._change("operation_sound",false)
	check("operation_suppression",not fx.audition("ok"))
	prefs._change("operation_sound",true)
	for count_limit in [1,3,6,12]:
		prefs._change("quick_count",count_limit)
		check("capacity_"+str(count_limit),ui.system_hub.quick_capacity()==count_limit)
	prefs._search_for("分辨率")
	check("search_size",prefs._found.visible and prefs._found.get_child_count()==1)
	prefs._found.get_child(0).pressed.emit()
	check("search_focus",prefs._active==0 and prefs._window_size.has_focus())
	prefs._activate(7)
	prefs._choose_progress_mode("personal")
	if player.has_node("SystemSheet"):
		player.get_node("SystemSheet").dismiss()
	check("domain_cancel",store.active_mode()=="cleared")
	prefs._ask_reset(false)
	if player.has_node("SystemSheet"):
		player.get_node("SystemSheet").dismiss()
	check("reset_cancel",ui.values.quick_count==12)
	var cfg := ConfigFile.new()
	check("persisted",cfg.load(player.settings_path())==OK and cfg.get_value("formal_ui","text_size",0)==39 and cfg.get_value("formal_ui","quick_count",0)==12)
	prefs.cancel()
	await wait_s(.25)
	await press(ui.artwork.get_node("Menu/Button1"))
	var limit := Time.get_ticks_msec()+35000
	while player._state.get("kind")!="line" and Time.get_ticks_msec()<limit:
		if player._presentation.movie_active():
			await wait_s(.55)
			if player._presentation.movie_active():await click(Vector2(640,421),MOUSE_BUTTON_RIGHT)
		elif player._h12_chapter.visible: await click(Vector2(640,421))
		await wait_s(.24)
	await wait_s(.8)
	check("line",player._state.get("kind")=="line")
	if not result.tests.line:
		await snap("no_line")
		finish()
		return
	ui.autosave_complete("auto-01")
	await wait_s(.27)
	check("receipt_visible",ui.feedback.is_visible_in_tree())
	player._open_slots("save")
	await wait_s(.3)
	check("grid",grid.is_visible_in_tree() and grid._rows.size()==6 and grid._rows[2].position.y==grid._rows[0].position.y and grid._rows[3].position.x==grid._rows[0].position.x)
	if not result.tests.grid:
		await snap("no_grid")
		finish()
		return
	grid._switch_bank(0)
	grid._change_page(19)
	grid._choose_row(4)
	var before: bool=ui.values.ask_overwrite
	prefs._change("ask_overwrite",false)
	var race_key: String=grid.key_at(grid._selected)
	for occupied in [false,true]:
		var prior: Dictionary=grid._slots[grid._selected].duplicate()
		var winner: Dictionary=player._write_slot(race_key,player._save_candidate)
		var sequence:int=store.metadata(race_key).get("sequence",-1)
		grid._submit()
		check("stale_present" if occupied else "stale_empty",occupied!=prior.is_empty() and winner.status=="saved" and sequence>=1 and store.metadata(race_key).get("sequence")==sequence and not player.has_node("SystemSheet") and player._slot_note.text.contains("已变动") and grid._slots[grid._selected].get("sequence")==sequence)
		if player.has_node("SystemSheet"): player.get_node("SystemSheet").dismiss()
	prefs._change("ask_overwrite",before)
	grid._choose_row(5)
	check("original_slot_120",grid.key_at(grid._selected)=="slot-120")
	await press(grid._primary)
	sheet=player.get_node_or_null("SystemSheet")
	if sheet: sheet.resolve()
	await snap("manual")
	var header: Dictionary = store.metadata("slot-120")
	check("manual_saved",not header.is_empty() and header.has("texture"))
	if header.has("texture"):
		var picture: Image = header.texture.get_image()
		check("thumbnail_canvas",picture.get_size()==Vector2i(480,360))
		check("thumbnail_file",picture.save_png(folder.path_join("thumbnail.png"))==OK)
	if header.is_empty():
		finish()
		return
	grid._mark("memo")
	sheet=player.get_node("SystemSheet")
	sheet.input.text="完整的四十八字备注".repeat(6).left(48)
	var memo: String=sheet.input.text
	sheet.resolve()
	grid._mark("starred")
	grid._mark("protected")
	check("marks_and_lock",grid._primary.disabled and grid._remove.disabled and store.metadata("slot-120").get("memo")==memo)
	await snap("protected")
	grid._expand_record()
	await snap("detail")
	player.get_node("SystemSheet").dismiss()
	check("restored_focus",grid._rows[5].has_focus())
	grid._mark("protected")
	grid._submit()
	player.get_node("SystemSheet").resolve()
	header=store.metadata("slot-120")
	check("kept_marks",header.get("memo")==memo and header.get("starred")==true)
	grid._switch_bank(1)
	grid._change_page(1)
	grid._choose_row(5)
	grid._submit()
	player.get_node("SystemSheet").resolve()
	check("quick12_saved",store.has_revision("quick-12"))
	grid._progress_settings()
	check("storage_settings",prefs.is_visible_in_tree() and prefs._active==7)
	prefs._change("quick_count",1)
	prefs.cancel()
	await wait_s(.25)
	check("q12_preserved",grid.is_visible_in_tree() and grid.bank==1 and grid._selected==11 and grid._primary.disabled and ui.system_hub.latest_quick()=="quick-12")
	grid._switch_bank(2)
	check("autos_readonly",grid._primary.disabled and grid._star.disabled and grid._memo.disabled and grid._remove.disabled and grid._lock.disabled)
	grid._switch_bank(1)
	grid._set_mode("load")
	await snap("quick_read")
	check("quick12_readable",not grid._primary.disabled)
	grid._submit()
	sheet=player.get_node_or_null("SystemSheet")
	if sheet:sheet.resolve()
	await wait_s(1.3)
	check("quick12_loaded",player._overlay==null and player._playing and not player._storage_busy and player._state.get("kind")=="line")
	await snap("restored")
	if result.tests.quick12_loaded: await test_skip()
	finish()

func test_skip() -> void:
	var ui=player._ui
	var prefs=ui.preferences
	var old: Dictionary=ui.values.bindings.duplicate(true)
	var seen: bool=ui.values.skip_read_only
	prefs._change("bindings",load("res://system/bindings.gd").swap(old,"keyboard",3,KEY_K))
	prefs._change("skip_read_only",false)
	var k:=InputEventKey.new()
	k.keycode=KEY_K
	k.pressed=true
	var rb:=InputEventJoypadButton.new()
	rb.button_index=JOY_BUTTON_RIGHT_SHOULDER
	rb.pressed=true
	get_window().push_input(k)
	get_window().push_input(rb)
	check("fast_both",player._force_skip_keys.size()==2 and ui.system_hub._skip_holds.size()==2)
	var crossed: Array=[false]
	var release_on_action:=func(state: Dictionary)->void:
		if crossed[0] or state.get("kind")!="action":return
		crossed[0]=true
		var up_k: InputEventKey=k.duplicate()
		up_k.pressed=false
		get_window().push_input(up_k)
		check("fast_k_released",player._force_skip_keys.size()==1 and ui.system_hub._skip_holds.size()==1)
		var up_rb: InputEventJoypadButton=rb.duplicate()
		up_rb.pressed=false
		get_window().push_input(up_rb)
		check("fast_rb_released",player._force_skip_keys.is_empty() and ui.system_hub._skip_holds.is_empty())
	player.state_changed.connect(release_on_action)
	var limit:=Time.get_ticks_msec()+9500
	while Time.get_ticks_msec()<limit and not crossed[0]:
		await get_tree().process_frame
	player.state_changed.disconnect(release_on_action)
	if not crossed[0]:
		k.pressed=false
		rb.pressed=false
		get_window().push_input(k)
		get_window().push_input(rb)
	check("fast_real_action",crossed[0])
	prefs._change("bindings",old)
	prefs._change("skip_read_only",seen)
	await wait_s(.3)
	check("fast_cleared",player._force_skip_keys.is_empty() and ui.system_hub._skip_holds.is_empty())
