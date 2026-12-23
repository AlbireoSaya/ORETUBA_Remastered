extends SceneTree
## A1 light.py / isolated release runner only. Exercise real Player wiring without injecting a route or writing a live profile.
const H = preload("res://formal/ui/h12.gd")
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
	var motion = hub.motion
	# Title has not mounted an OT scene. Mirror the exact named pulse and vary its source alpha.
	var ot := ColorRect.new()
	ot.name = "OriginalFlash"
	ot.color = Color(1,1,1,0.72)
	player._presentation._stage.add_child(ot)
	var np: ColorRect = player._presentation._np_r10._flash
	var film: VideoStreamPlayer = player._presentation._movie._video
	var prior := ot.color
	var menu: Button = p.get_node("MotionMenu")
	mark("defaults",not motion.soft and motion.cursor==null and not H.reduced and not H.contrast)
	mark("hidden_elsewhere",not menu.visible)
	p._activate(5)
	mark("mouse_entry",menu.is_visible_in_tree() and not menu.get_rect().intersects(p._reset_page.get_rect()))
	menu.grab_focus()
	menu.pressed.emit()
	await settle()
	var sheet = player.get_node("SystemSheet")
	var opts = sheet.card.get_node("MotionOptions")
	mark("modal",sheet.card.get_node("Caption").text=="动效与指针" and sheet.accept.text=="完成" and player.process_mode==Node.PROCESS_MODE_DISABLED)
	var trial = sheet.card.get_node("MotionDemo")
	mark("eight_options",opts.find_children("*","Button",true,false).size()==8)
	trial.pressed.emit()
	mark("normal_start",is_equal_approx(opts.position.y,121) and is_equal_approx(opts.modulate.a,0.6))
	await create_timer(0.40).timeout
	mark("normal_end",is_equal_approx(opts.position.y,112) and is_equal_approx(opts.modulate.a,1))
	opts.get_node("cursor_style1").pressed.emit()
	mark("cursor",ui.values.cursor_style=="羽毛" and motion.cursor!=null and motion.cursor.get_size()==Vector2(30,30))
	mark("sync",p.find_child("cursor_style",true,false).get_node("Option1").button_pressed)
	opts.get_node("reduce_flash1").pressed.emit()
	mark("soft",ui.values.reduce_flash and motion.soft and film.material==motion._film and motion._film!=null)
	mark("pulse",is_equal_approx(ot.self_modulate.a,0.32) and is_equal_approx(np.self_modulate.a,0.32) and prior==ot.color)
	var late := VideoStreamPlayer.new()
	player.add_child(late)
	await settle()
	mark("late",late.material==motion._film)
	trial.pressed.emit()
	mark("low_flash_preview",is_equal_approx(opts.modulate.a,0.86))
	opts.get_node("reduce_motion1").pressed.emit()
	trial.pressed.emit()
	mark("reduced",H.reduced and opts._demo==null and is_equal_approx(opts.position.y,112) and is_equal_approx(opts.modulate.a,1))
	opts.get_node("high_contrast1").pressed.emit()
	mark("contrast",H.contrast and ui.values.high_contrast)
	if real: await picture("motion")
	sheet.accept.pressed.emit()
	await settle()
	mark("closed",not player.has_node("SystemSheet") and root.gui_get_focus_owner()==menu)
	var cfg := ConfigFile.new()
	mark("persist",cfg.load(player.settings_path())==OK and cfg.get_value("formal_ui","cursor_style","")=="羽毛" and cfg.get_value("formal_ui","reduce_flash",false))
	p.apply_settings(ui._default_preferences)
	mark("clear",motion.cursor==null and not motion.soft and not H.reduced and not H.contrast and film.material==null and late.material==null)
	ui._load_preferences(player.settings_path())
	mark("reload",motion.cursor!=null and motion.soft and H.reduced and H.contrast and film.material==motion._film)
	p._activate(8)
	mark("access_entry",menu.is_visible_in_tree())
	menu.pressed.emit()
	await settle()
	opts = player.get_node("SystemSheet").card.get_node("MotionOptions")
	for row in opts.ROWS:
		mark("checked_"+row[1],opts.get_node(row[1]+"1").button_pressed and not opts.get_node(row[1]+"0").button_pressed)
	key(KEY_ESCAPE)
	await settle()
	mark("dismiss",not player.has_node("SystemSheet"))
	p._reset_page.pressed.emit()
	player.get_node("SystemSheet").accept.pressed.emit()
	await settle()
	mark("access_reset",motion.cursor!=null and not H.reduced and not H.contrast and not motion.soft and film.material==null and late.material==null and ot.color==prior and is_equal_approx(np.self_modulate.a,1.0))
	p._activate(5)
	p._reset(false)
	mark("mouse_reset",motion.cursor==null and ui.values.cursor_style=="系统")
	p._change("cursor_style","羽毛")
	p._change("reduce_flash",true)
	p._reset(true)
	ui._load_preferences(player.settings_path())
	mark("all_reset",not motion.soft and motion.cursor==null and not ui.values.reduce_flash and ui.values.cursor_style=="系统")
	ot.queue_free()
	late.queue_free()
	finish()


func picture(name: String) -> void:
	await create_timer(0.35).timeout
	await RenderingServer.frame_post_draw
	var frame := root.get_texture().get_image()
	mark(name+"_png",frame.save_png(out.path_join(name+".png"))==OK)


func finish() -> void:
	var record := {"ok":not checks.values().has(false),"checks":checks,"profile":OS.get_user_data_dir(),"display":DisplayServer.get_name(),"size":[root.size.x,root.size.y],"details":info}
	var file := FileAccess.open(out.path_join("result.json" if real else "motion-b2.json"),FileAccess.WRITE)
	file.store_line(JSON.stringify(record,"  "))
	file.close()
	print("SYSTEM_MOTION ",record.ok," ",checks.size()," checks")
	quit(0 if record.ok else 1)
