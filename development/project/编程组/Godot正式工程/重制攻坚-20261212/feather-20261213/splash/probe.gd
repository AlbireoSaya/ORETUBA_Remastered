extends SceneTree
const H := preload("res://formal/ui/h12.gd")
const Domain := preload("res://formal/progress_domain.gd")
const PANEL := preload("res://formal/ui/title_panel.tscn")
const BOOT := preload("res://formal/title_startup.tscn")
var fails := []
var clicks := []
var checks := 0

func _initialize() -> void:
	if DisplayServer.get_name() != "headless" or "/d4/splash/light/" not in OS.get_user_data_dir().replace("\\","/").to_lower():
		quit(3)
		return
	run.call_deferred()

func check(tag: String, ok: bool) -> void:
	checks += 1
	if not ok:
		fails.append(tag)
		print("FAIL ", tag)

func make_panel(reduced: bool) -> Control:
	var host := Control.new()
	root.add_child(host)
	var panel = PANEL.instantiate()
	host.add_child(panel)
	panel.get_node("Artwork").selected.connect(func(index): clicks.append(index))
	panel.get_node("Artwork/Menu/Button1").grab_focus()
	panel.startup_notice(reduced)
	return panel

func press(kind: String, down: bool, button: Button, echo := false) -> void:
	var e
	match kind:
		"mouse":
			e = InputEventMouseButton.new()
			e.button_index = MOUSE_BUTTON_LEFT
			e.position = button.get_global_transform_with_canvas() * (button.size * .5)
			e.global_position = e.position
		"touch":
			e = InputEventScreenTouch.new()
			e.index = 2
			e.position = button.get_global_transform_with_canvas() * (button.size * .5)
		"pad":
			e = InputEventJoypadButton.new()
			e.button_index = JOY_BUTTON_A
		_:
			e = InputEventKey.new()
			e.keycode = KEY_ENTER
			e.physical_keycode = KEY_ENTER
			e.echo = echo
	e.pressed = down
	root.push_input(e,true)

func inspect_notice(panel: Control) -> void:
	var notice := panel.get_node("StartupNotice") as Control
	var logo := notice.get_node("Logo") as TextureRect
	var source := logo.texture.get_size()
	var scale := minf(logo.size.x/source.x,logo.size.y/source.y)
	var center := logo.get_rect().get_center() + (Vector2(408.42,152.13)-source*.5)*scale
	check("source",source == Vector2(900,317) and logo.texture == load("res://assets/logo.png"))
	check("centroid", absf(center.x-640.) < 1. and logo.stretch_mode == TextureRect.STRETCH_KEEP_ASPECT_CENTERED)
	check("buttons",notice.find_children("*","BaseButton",true,false).is_empty())
	var labels := notice.find_children("*","Label",true,false)
	check("captions",labels.size() == 2 and "耳机" in labels[0].text and "自动存档" in labels[1].text)
	check("leading",labels[1].position.y - labels[0].position.y == 48.)
	for label: Label in labels:
		check("font",label.get_theme_font("font") == H.hui() and label.get_theme_font_size("font_size") == 27)
		check("align",label.horizontal_alignment == HORIZONTAL_ALIGNMENT_CENTER and label.size.x == 1280. and label.get_line_count() == 1)
		for c in label.text:
			check("glyph "+c,H.hui().base_font.has_char(c.unicode_at(0)))
	var products: Array[Dictionary] = panel.read_early_products()
	check("name",products.back().id == "replay" and products.back().label == "本篇回想")
	print("Logo ink ",center," size ",logo.size," label min ",labels[0].get_minimum_size(),", ",labels[1].get_minimum_size())

func run() -> void:
	var panel = make_panel(false)
	var notice = panel.get_node("StartupNotice")
	var paper = notice.get_node("Paper")
	var start := Time.get_ticks_msec()
	var fade_in := false
	var hold := false
	var fade_out := false
	var backing := true
	while panel.startup_notice_active() and Time.get_ticks_msec()-start < 4500:
		backing = backing and panel.get_node("Artwork/Stock").is_visible_in_tree() and panel.get_node("Artwork").modulate.a == 1.
		fade_in = fade_in or (paper.modulate.a > 0.01 and paper.modulate.a < .99)
		fade_out = fade_out or (notice.modulate.a > .01 and notice.modulate.a < .99)
		if not hold and paper.modulate.a == 0. and notice.modulate.a == 1.:
			hold = true
			inspect_notice(panel)
		await process_frame
	print("Automatic ms ",Time.get_ticks_msec()-start)
	check("fade", fade_in and hold and fade_out and backing)
	check("auto",not panel.startup_notice_active() and clicks.is_empty())
	panel.startup_notice()
	check("one shot",not panel.startup_notice_active())
	panel.get_parent().queue_free()
	await process_frame
	for kind: String in ["key","mouse","pad","touch"]:
		panel = make_panel(kind == "touch")
		await process_frame
		var button: Button = panel.get_node("Artwork/Menu/Button1")
		clicks.clear()
		press(kind,true,button)
		await create_timer(.25).timeout
		check(kind+" skip",not panel.startup_notice_active())
		if kind=="key": press(kind,true,button,true)
		press(kind,false,button)
		await process_frame
		check(kind+" consumed",clicks.is_empty() and panel._skip_held.is_empty())
		press("key" if kind=="touch" else kind,true,button)
		press("key" if kind=="touch" else kind,false,button)
		check(kind+" fresh",clicks == [0])
		panel.get_parent().queue_free()
		await process_frame
	var config := ConfigFile.new()
	config.set_value("formal_ui","reduce_motion",true)
	check("isolated config",config.save(Domain.settings_path()) == OK)
	var boot = BOOT.instantiate()
	root.add_child(boot)
	panel = boot.get_node("Title")
	check("settings",panel._notice_reduced and not panel.has_node("StartupNotice/Paper"))
	start = Time.get_ticks_msec()
	var reduced_ok := true
	check("initial threaded requests",boot._opening._pending.has(boot._opening.SESSION_PATH) and boot._opening._pending.has(boot._opening.CATALOG_PATH))
	var loaded_scripts := 0
	var player_requested := false
	while panel.startup_notice_active() and Time.get_ticks_msec()-start < 4000:
		reduced_ok = reduced_ok and panel._notice.modulate.a == 1.
		loaded_scripts = maxi(loaded_scripts, boot._opening._scripts.size())
		player_requested = player_requested or boot._player_requested
		await process_frame
	print("Reduced automatic ms ",Time.get_ticks_msec()-start," scripts ready ",loaded_scripts," Player requested by end of splash ",player_requested)
	check("reduced",reduced_ok and not panel.startup_notice_active())
	check("preload progress",loaded_scripts > 0)
	var requested_by_handoff := player_requested
	while not current_scene and Time.get_ticks_msec()-start < 15000:
		requested_by_handoff = requested_by_handoff or (is_instance_valid(boot) and boot._player_requested)
		await process_frame
	check("Player requested before handoff",requested_by_handoff)
	check("handoff",current_scene != null and panel.get_parent() == current_scene and not panel.startup_notice_active())
	check("no selection",current_scene != null and not current_scene._playing)
	if current_scene:
		await create_timer(.55).timeout
		check("no replay after handoff",not panel.has_node("StartupNotice") and panel._has_noticed)
		current_scene.queue_free()
	await create_timer(.25).timeout
	print("orphan nodes ", Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	print("SPLASH ",checks," checks, failures ",fails)
	quit(0 if fails.is_empty() else 1)
