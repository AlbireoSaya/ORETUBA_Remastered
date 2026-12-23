extends SceneTree
const FX := preload("res://formal/ui/interface_audio.gd")
const Sheet := preload("res://formal/ui/audio_sheet.gd")
var target := Vector2i(1280,960)
var checks := {}
var peaks := {}
var out: String
var stage: Control
var fx
var tap := AudioEffectCapture.new()
var ui: int
var master: int
var real: bool

func _initialize() -> void:
	real = DisplayServer.get_name() != "headless"
	out = OS.get_environment("A1_OUT") if real else OS.get_environment("APPDATA")
	if out.is_empty() or (not real and "/audio/light/" not in OS.get_user_data_dir().replace("\\","/").to_lower()):
		quit(2)
		return
	var size := OS.get_environment("A1_SIZE").split("x")
	if size.size() == 2:
		target = Vector2i(int(size[0]),int(size[1]))
	_run.call_deferred()

func check(label: String, yes: bool) -> void:
	checks[label] = yes
	if not yes:
		print("FAILED ",label)

func _run() -> void:
	root.content_scale_size = Vector2i(1280,960)
	root.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	root.size = target
	stage = Control.new()
	root.add_child(stage)
	current_scene = stage
	stage.size = Vector2(1280,960)
	var page := Control.new()
	stage.add_child(page)
	var back := Button.new()
	back.text = "返回正文"
	page.add_child(back)
	master = AudioServer.get_bus_index("Master")
	for bus in [FX.BUS, "FormalEffect", "FormalVoice", "FormalMovie", "FormalMusic"]:
		if AudioServer.get_bus_index(bus) < 0:
			AudioServer.add_bus()
			AudioServer.set_bus_name(AudioServer.bus_count-1, bus)
	ui = AudioServer.get_bus_index(FX.BUS)
	tap.buffer_length = 1.0
	AudioServer.add_bus_effect(master, tap)
	FX.install(stage, stage)
	FX.install(stage, stage)
	fx = FX._live
	await process_frame
	check("one_instance_lazy",stage.get_node("InterfaceAudio")==fx and fx._bank.is_empty())
	if real:
		check("window_size", root.size == target)
	back.pressed.emit()
	await process_frame
	check("existing_button_back",fx._bank.has("back"))
	var save := Button.new()
	page.add_child(save)
	save.pressed.connect(func(): FX.cue("save"))
	save.pressed.emit()
	await process_frame
	check("manual_save_replaces_generic",fx._bank.has("save") and not fx._bank.has("ok"))
	FX.cue("hover")
	check("hover_165ms_after_press",not fx._bank.has("hover"))
	await create_timer(0.19).timeout
	back.mouse_entered.emit()
	check("hover_first",fx._bank.has("hover"))
	await process_frame
	var hover_tick: int = fx._last_hover
	FX.cue("hover")
	check("hover_104ms",fx._last_hover == hover_tick)
	var button := Button.new()
	page.add_child(button)
	button.set_meta("ui_tone","page")
	button.pressed.emit()
	await process_frame
	check("dynamic_button_page",fx._bank.has("page"))
	button.remove_meta("ui_tone")
	for label: String in ["重听", "重听此句", "试听", "播放语音", "已静音", "全体静音", "静音", "隐藏"]:
		button.text = label
		button.pressed.emit()
		await process_frame
		check("silent_"+label, not fx._bank.has("ok"))
	button.text = "确定"
	button.pressed.emit()
	await process_frame
	check("generic_ok",fx._bank.has("ok"))
	var index := AudioServer.get_bus_index("FormalEffect")
	AudioServer.set_bus_mute(index,true)
	for gain: float in [1.0, 0.5, 0.0]:
		AudioServer.set_bus_volume_db(ui,linear_to_db(maxf(0.0001,gain)))
		AudioServer.set_bus_mute(ui,gain==0.0)
		FX.sync_mix()
		fx._stop()
		await create_timer(0.1).timeout
		tap.clear_buffer()
		FX.cue("ok")
		await create_timer(0.32).timeout
		peaks[str(gain)] = _peak()
	check("ui_not_story_bus",peaks["1.0"]>0.001 and AudioServer.is_bus_mute(index))
	check("ui_half_gain",absf(peaks["0.5"]-peaks["1.0"]*0.5)<0.002)
	check("ui_zero",peaks["0.0"]<0.00001)
	AudioServer.set_bus_volume_db(ui,0.0)
	AudioServer.set_bus_mute(ui,false)
	AudioServer.set_bus_volume_db(master,linear_to_db(0.5))
	FX.cue("finish")
	FX.cue("paper")
	FX.cue("stamp")
	check("fanfare_allows_paper_stamp",fx._bank.finish.playing)
	FX.cue("choice")
	check("choice_interrupts_fanfare",not fx._bank.finish.playing)
	FX.cue("all")
	print("master path ",fx._bank.all.bus, " send [", AudioServer.get_bus_send(ui), "] dB ",fx._bank.all.volume_db, " master gain ",db_to_linear(AudioServer.get_bus_volume_db(master)))
	check("master_once",fx._bank.all.bus==FX.BUS and AudioServer.get_bus_send(ui)==&"Master" and fx._bank.all.volume_db==0.0 and is_equal_approx(db_to_linear(AudioServer.get_bus_volume_db(master)),0.5))
	AudioServer.set_bus_mute(master,true)
	FX.sync_mix()
	check("master_stops_all",not fx._bank.all.playing and not FX.audition("finish"))
	AudioServer.set_bus_mute(master,false)
	await create_timer(0.1).timeout
	tap.clear_buffer()
	await create_timer(0.11).timeout
	peaks["after_unmute"] = _peak()
	check("unmute_no_tail",peaks.after_unmute==0)
	AudioServer.set_bus_volume_db(master,0.0)
	Sheet.open(page)
	await process_frame
	var sheet = stage.get_node("SystemSheet")
	var list = sheet.get_node("AudioList")
	check("modal",list._rows.size()==14 and stage.process_mode==Node.PROCESS_MODE_DISABLED)
	for key: String in FX.TONES:
		var b: Button = list._rows[key]
		b.pressed.emit()
		await process_frame
		var p: AudioStreamPlayer = fx._bank.get(key)
		check("preview_"+key, p!=null and fx._solo == key and p.playing and p.bus==FX.BUS and p.stream.get_length()>0.01 and p.stream.loop_mode==AudioStreamWAV.LOOP_DISABLED and fx._bank.values().filter(func(n):return n.playing).size()==1)
	if real:
		await create_timer(0.3).timeout
		await RenderingServer.frame_post_draw
		var frame := root.get_texture().get_image()
		check("modal_preview",frame!=null and frame.save_png(out.path_join("audio.png"))==OK)
	list._rows.all.pressed.emit()
	check("toggle_stop",fx._solo.is_empty() and not fx._bank.all.playing)
	list._rows.finish.pressed.emit()
	list._mix.pressed.emit()
	check("local_quiet",fx._quiet and fx._solo.is_empty() and not fx._bank.finish.playing and not AudioServer.is_bus_mute(master) and not AudioServer.is_bus_mute(ui))
	list._rows.ok.pressed.emit()
	check("eof_started",fx._solo=="ok" and fx._bank.ok.playing)
	var start := Time.get_ticks_msec()
	while (fx._bank.ok.playing or not fx._solo.is_empty()) and Time.get_ticks_msec() - start < 1400:
		await process_frame
	print("sample length ", fx._bank.ok.stream.get_length(), " completion_ms ",Time.get_ticks_msec()-start, " solo [", fx._solo, "]")
	check("eof_clear",not fx._quiet and fx._solo.is_empty() and not fx._bank.ok.playing)
	list._rows.all.pressed.emit()
	sheet.dismiss()
	await process_frame
	await process_frame
	check("dismiss_stops",fx._solo.is_empty() and not fx._bank.all.playing and stage.process_mode!=Node.PROCESS_MODE_DISABLED)
	AudioServer.remove_bus_effect(master,AudioServer.get_bus_effect_count(master)-1)
	stage.queue_free()
	await process_frame
	await process_frame
	check("released",not is_instance_valid(FX._live))
	var data := {"ok":not checks.values().has(false),"checks":checks,"size":[root.size.x, root.size.y],"peaks":peaks}
	var file := FileAccess.open(out.path_join("result.json"),FileAccess.WRITE)
	file.store_line(JSON.stringify(data,"  "))
	file.close()
	print("AUDIO ", data.ok, " ",checks.size(), " ",peaks)
	quit(0 if data.ok else 1)

func _peak() -> float:
	var peak := 0.0
	for pair in tap.get_buffer(tap.get_frames_available()):
		peak = maxf(peak,maxf(absf(pair.x),absf(pair.y)))
	return peak
