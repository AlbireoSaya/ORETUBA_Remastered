extends Node
var title
var opening
var started := 0
var failed := []
var scenario := OS.get_environment("PERF_SCENARIO")

func _enter_tree():
	get_tree().node_added.connect(added)

func added(node):
	if node.scene_file_path == "res://formal/title_startup.tscn":
		opening = node
		title = node.get_node("Title")
		node._opening.session_started.connect(count_visit)
		node.ready.connect(run)

func count_visit(_session, _state):
	started += 1

func click(button):
	if not button.is_visible_in_tree() or button.disabled:
		failed.append("button unavailable: " + button.name)
		return
	var pos = button.get_global_transform_with_canvas() * (button.size * 0.5)
	var motion = InputEventMouseMotion.new()
	motion.position = pos
	motion.global_position = pos
	get_tree().root.push_input(motion,true)
	for down in [true,false]:
		var ev = InputEventMouseButton.new()
		ev.button_index = 1
		ev.pressed = down
		ev.position = pos
		ev.global_position = pos
		ev.button_mask = 1 if down else 0
		get_tree().root.push_input(ev,true)

func escape():
	for down in [true,false]:
		var event = InputEventKey.new()
		event.keycode = KEY_ESCAPE
		event.pressed = down
		get_tree().root.push_input(event,true)

func check(ok,label):
	if not ok: failed.append(label)

func run():
	await get_tree().process_frame
	var menu = title.get_node("Artwork")
	var start = menu.get_node("Menu/Button1")
	check(title.startup_notice_active(),"notice missing")
	click(title.get_node("StartupNotice/Enter"))
	check(not title.startup_notice_active() and not opening._opening_requested,"notice leaked")
	await get_tree().process_frame
	if scenario == "routes":
		await route_cost()
		return
	for i in 4: click(start)
	check(opening._opening_requested and opening._opening_intent == 1,"duplicate start")
	if scenario in ["close","same-frame-quit","notification","normal-frame"]:
		# A real WM_CLOSE delivered after a click is dispatched on a later
		# pump. Keep the stricter same-frame diagnostic separately available.
		if scenario == "notification":
			opening.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
		if scenario != "same-frame-quit":
			await get_tree().process_frame
		finish()
		return
	escape()
	check(not opening._opening_requested and opening._product.is_empty(),"escape")
	click(start)
	click(menu.get_node("Products"))
	check(not opening._opening_requested and title.get_node("Card").visible,"product list")
	escape()
	check(not title.get_node("Card").visible,"return")
	for i in 5: click(start)
	check(opening._opening_requested and opening._opening_intent == 3,"reenter")
	match scenario:
		"load": click(menu.get_node("Menu/Button3"))
		"quit": click(menu.get_node("Quit"))
	var deadline := Time.get_ticks_msec()+26000
	while Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		if scenario == "play":
			if is_instance_valid(opening) and opening._opening.first_opening_media_ready():
				check(started == 1 and not title.is_visible_in_tree(),"one live visit")
				finish()
				return
		else:
			var p = title.get_parent()
			if p.scene_file_path != "res://formal/player.tscn":continue
			check(started == 0 and title.is_visible_in_tree(),"ghost visit")
			if scenario == "quit" and p._confirm.visible:
				finish()
				return
			if scenario == "load" and p._overlay != null and p._overlay.is_visible_in_tree():
				print("Opened ",p._overlay.name)
				finish()
				return
	failed.append("timeout")
	finish()

func finish():
	print("STRESS ", JSON.stringify({"scenario":scenario,"events":started,"errors":failed}))
	get_tree().quit(0 if failed.is_empty() else 1)

func route_cost():
	var deadline := Time.get_ticks_msec()+20000
	while Time.get_ticks_msec()<deadline:
		await get_tree().process_frame
		var p = title.get_parent()
		if p.scene_file_path != "res://formal/player.tscn" or not p._available:
			continue
		check(p._ensure_full_presentation(),"presentation")
		var stage = p._presentation
		var stamp := Time.get_ticks_usec()
		var ota = stage._ota_stage()
		var ota_us := Time.get_ticks_usec()-stamp
		stamp = Time.get_ticks_usec()
		check(is_instance_valid(ota) and ota == stage._ota_stage(),"OTA owner")
		var ota_repeat := Time.get_ticks_usec()-stamp
		stamp = Time.get_ticks_usec()
		var otv: Dictionary = stage.open_otv_source_route(p._dialogue,p._presentation_root)
		var otv_us := Time.get_ticks_usec()-stamp
		stamp = Time.get_ticks_usec()
		check(not otv.is_empty() and otv == stage.open_otv_source_route(p._dialogue,p._presentation_root),"OTV owner")
		var otv_repeat := Time.get_ticks_usec()-stamp
		print("STRESS owners ",JSON.stringify({"ota_us":ota_us,"ota_repeat_us":ota_repeat,"otv_us":otv_us,"otv_repeat_us":otv_repeat}))
		finish()
		return
	failed.append("route timeout")
	finish()
