extends Node
## Private runner only. The gameplay portion uses title/button input and live archive rows.
var folder:=OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var game
var data:={"ok":false,"checks":{},"frames":{}}
var _errors:Array[String]=[]
var deadline:int

func _enter_tree()->void:
	if not folder.contains("/r40native/release/") or OS.get_user_data_dir().replace("\\","/")!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(10)
		return
	process_mode=Node.PROCESS_MODE_ALWAYS
	get_tree().node_added.connect(func(n:Node)->void:
		if n.scene_file_path=="res://formal/player.tscn":game=n)
	deadline=Time.get_ticks_msec()+75000
	drive.call_deferred()

func _process(_dt:float)->void:
	if Time.get_ticks_msec()>deadline:
		check(false,"timeout")
		finish()

func report()->void:
	var file:=FileAccess.open(folder.path_join("result.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(data,"\t"))
	file.close()

func check(ok:bool,label:String)->void:
	data.checks[label]=ok
	if not ok:_errors.append(label)
	report()

func finish()->void:
	data.ok=_errors.is_empty()
	data.errors=_errors
	report()
	get_tree().quit(0)

func wait_s(t:float)->void:
	await get_tree().create_timer(t).timeout

func click(xy:Vector2,mouse:MouseButton=MOUSE_BUTTON_LEFT)->void:
	var w:=get_window()
	var place:=w.get_stretch_transform()*w.global_canvas_transform*xy
	var motion:=InputEventMouseMotion.new()
	motion.position=place
	motion.global_position=place
	w.push_input(motion)
	await get_tree().process_frame
	for down:bool in [true,false]:
		var e:=InputEventMouseButton.new()
		e.button_index=mouse
		e.pressed=down
		e.position=place
		e.global_position=place
		w.push_input(e)
		await get_tree().process_frame

func press(button:Control)->void:
	await click(button.get_global_rect().get_center())
	await wait_s(.3)

const Notes=preload("res://formal/ui/h12_notes.gd")
func snap(tag:String)->void:
	await RenderingServer.frame_post_draw
	var frame:=get_window().get_texture().get_image()
	data.frames[tag]=frame.save_png(folder.path_join(tag+".png"))
	report()

func drive()->void:
	while not is_instance_valid(game) or not game.is_node_ready() or not game._title_data_initialized:
		await get_tree().process_frame
	await wait_s(.6)
	var ui=game._ui
	var settings=ui.preferences
	await press(ui.artwork.get_node("Menu/Button6"))
	await wait_s(.4)
	await press(settings._tabs[9])
	check(settings.is_visible_in_tree() and settings._active==9,"note_settings")
	await wait_s(.7)
	check(ui.values.note_duration==9.5 and ui.values.note_interval==5.5,"default")
	await snap("settings")
	await wait_s(.4)
	var stage:=Control.new()
	add_child(stage)
	var single=preload("res://formal/ui/h12_reading_note.gd").new()
	var multi=preload("res://formal/ui/h12_reading_note.gd").new()
	single.attach(stage)
	multi.attach(stage)
	single.configure(ui.values)
	multi.configure(ui.values)
	await RenderingServer.frame_post_draw
	single.present(Notes.NOTES["OT/s03_15b.sob/line-271"])
	multi.present(Notes.NOTES[Notes.BOKU])
	check(single._duration==9.5 and multi._step==5.5 and multi._duration==11.0,"clocks")
	var start:=Time.get_ticks_msec()
	var flip:=-1.
	var end:=-1.
	while multi.visible and Time.get_ticks_msec()-start<18000:
		await get_tree().process_frame
		var now:=(Time.get_ticks_msec()-start)*.001
		if flip<0 and multi._current==1:flip=now
		if end<0 and not single.visible:end=now
	var last:=(Time.get_ticks_msec()-start)*.001
	data.seconds=[end,flip,last-flip]
	check(not multi.visible and absf(flip-5.5)<.12 and absf(last-flip-5.5)<.12 and absf(end-9.5)<.12,"actual_times")
	stage.queue_free()
	var path:String=game.settings_path()
	var cfg:=ConfigFile.new()
	check(path.begins_with("user://") or path.replace("\\","/").begins_with(folder),"isolated")
	if not data.checks.isolated:
		finish()
		return
	cfg.load(path)
	cfg.set_value("formal_ui","note_duration",11.0)
	cfg.set_value("formal_ui","note_interval",6.5)
	check(cfg.save(path)==OK,"legacy_written")
	ui._load_preferences(path)
	check(ui.values.note_duration==12.5 and ui.values.note_interval==8.0,"legacy")
	settings._apply_range("note_duration",10.5)
	settings._apply_range("note_interval",4.5)
	for i in 2:
		ui._load_preferences(path)
		check(ui.values.note_duration==10.5 and ui.values.note_interval==4.5,"roundtrip"+str(i))
	finish()
