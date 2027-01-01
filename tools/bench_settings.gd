extends SceneTree
## Use an isolated profile. This opens the player's settings and exercises
## the real signal handlers, including synchronous writes to the profile.
const Bench := preload("bench_slots.gd")
var _errors := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if not Bench.isolated():
		printerr("Use a fresh WinglessBench- profile")
		quit(2)
		return
	if change_scene_to_file(ProjectSettings.get_setting("application/run/main_scene")) != OK:
		quit(1)
		return
	var deadline := Time.get_ticks_msec() + 90000
	while Time.get_ticks_msec() < deadline:
		await process_frame
		if current_scene and current_scene.name == "FormalPlayer" and current_scene._title_data_initialized:
			if current_scene._available:
				if "--gallery-drag" in OS.get_cmdline_user_args():
					await _gallery_drag(current_scene)
				elif "--drag" in OS.get_cmdline_user_args():
					await _drag(current_scene)
				else:
					_exercise(current_scene)
			else:
				_errors += 1
			if current_scene:
				current_scene.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
				current_scene.queue_free()
			for i in 12:
				await process_frame
			print("Live settings ", "PASS" if not _errors else "FAIL")
			quit(0 if not _errors else 1)
			return
	printerr("Player startup timed out")
	quit(1)


func _controls(nodes: Array[Node]) -> Array:
	var values := []
	for node in nodes:
		if node is Button:
			values.append([node.text, node.icon, node.disabled, node.button_pressed, node.visible,
				node.tooltip_text, node.accessibility_name])
		elif node is Range:
			values.append(node.value)
		elif node is Label:
			values.append([node.text, node.visible])
	return values


func _saved(player: Node, key: String, value: Variant) -> bool:
	var cfg := ConfigFile.new()
	if cfg.load(player.settings_path()) != OK:
		return false
	if key == "master_volume":
		return cfg.get_value("audio", key, -1) == roundi(100.0 * value)
	if key in player._ui.NOTE_TIMERS:
		value -= player._ui.NOTE_TIME_OFFSET
	if not cfg.has_section_key("formal_ui", key):
		return false
	var stored: Variant = cfg.get_value("formal_ui", key)
	return stored == value or (stored is float and value is float and is_equal_approx(stored, value))


func _exercise(player: Node) -> void:
	var ui = player._ui
	ui._title_action(5)
	var panel = ui.preferences
	panel._ensure_pages()
	var nodes: Array[Node] = panel.find_children("*", "Control", true, false)
	var checks := 0
	for index in panel._groups.size():
		panel._activate(index)
		for key: String in panel._groups[index]:
			var muted := key.begins_with("character_muted/")
			if not muted and (panel.OPTIONS.has(key) or typeof(panel._values[key]) not in [TYPE_INT, TYPE_FLOAT]):
				continue
			for step: int in [0, 1, 27, 70, 100, 55]:
				if muted:
					panel._change(key, step % 2 == 0)
				else:
					panel._apply_range(key, step)
				var before := _controls(nodes)
				panel._refresh()
				var value: Variant = panel._values[key]
				if before != _controls(nodes) or ui.values[key] != value or not _saved(player, key, value):
					printerr("FAIL live setting ", key, " at ", step)
					_errors += 1
				checks += 1
	print("Live setting comparisons ", checks)
	for pair in [[3, "se_volume"], [3, "master_volume"], [1, "text_speed"], [1, "text_size"], [9, "note_opacity"]]:
		panel._activate(pair[0])
		var key: String = pair[1]
		_time(key, func(i: int): panel._apply_range(key, 25 + i % 15 * (1 if key == "text_size" else 5)))
	panel._activate(1)
	panel._reset(true)
	for group: Dictionary in panel._groups:
		for key: String in group:
			if panel._values[key] != group[key] or ui.values[key] != group[key]:
				printerr("FAIL reset ", key)
				_errors += 1
	_time("reset_defaults", func(_i: int): panel._reset(true))
	player._close_overlay()


func _check(ok: bool, detail: String) -> void:
	if not ok:
		printerr("FAIL ", detail)
		_errors += 1


func _mouse(slider: HSlider, ratio: float, action: String) -> int:
	var event: InputEventMouse
	if action in ["move", "no button"]:
		event = InputEventMouseMotion.new()
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if action == "move" else 0
	else:
		event = InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = action == "press"
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if event.pressed else 0
		event.canceled = action == "cancel"
	var rect := slider.get_global_rect()
	event.position = rect.position + rect.size * Vector2(ratio, .5)
	event.global_position = event.position
	var start := Time.get_ticks_usec()
	root.push_input(event, true)
	return Time.get_ticks_usec() - start


func _gallery_drag(player: Node) -> void:
	var ui = player._ui
	var panel = ui.preferences
	var commits := []
	panel.range_committed.connect(func(key: String, value: Variant): commits.append([key, value]))
	for key: String in ["music_volume", "movie_volume"]:
		var bus := AudioServer.get_bus_index("FormalMusic" if key == "music_volume" else "FormalMovie")
		var path: String = player.settings_path()
		var cfg := ConfigFile.new()
		var initial: Variant = cfg.get_value("formal_ui", key, -1.0) if cfg.load(path) == OK else -1.0
		commits.clear()
		ui.gallery._volume(key)
		var sheet = player.get_node("SystemSheet")
		var slider: HSlider = sheet.card.find_children("*", "HSlider", true, false)[0]
		for frame in 4:
			await process_frame
		var steps := 0
		var previous := slider.value
		var elapsed := 0
		var early := 0
		for i in 42:
			elapsed += _mouse(slider, .17 + .015 * i, "press" if i == 0 else ("release" if i == 41 else "move"))
			if previous != slider.value:
				previous = slider.value
				steps += 1
			var live := previous / 100.0
			_check(ui.values[key] == live and is_equal_approx(AudioServer.get_bus_volume_linear(bus), live),
					"live gallery volume %s step %d" % [key, i])
			if i < 41:
				var disk: Variant = cfg.get_value("formal_ui", key, -1.0) if cfg.load(path) == OK else -1.0
				if disk != initial or not commits.is_empty():
					early += 1
		print("Gallery ", key, " steps ", steps, " early ", early, " commits ", commits.size(), " input_us ", elapsed)
		_check(steps >= 30 and early == 0 and commits == [[key, previous / 100.0]]
				and _saved(player, key, previous / 100.0), "gallery release " + key)
		for reason in ["focus", "cancel", "no button", "dismiss"]:
			commits.clear()
			_mouse(slider, .3 if slider.value >= 50 else .7, "press")
			var value := slider.value / 100.0
			_check(panel.dragging(key) and commits.is_empty(), "gallery press " + reason)
			match reason:
				"focus": root.focus_exited.emit()
				"dismiss": sheet.dismiss()
				_: _mouse(slider, .5, reason)
			_mouse(slider, .55, "move")
			_mouse(slider, .55, "release")
			_check(not panel.dragging(key) and commits == [[key, value]] and ui.values[key] == value
					and _saved(player, key, value), "gallery interruption " + reason)
		await process_frame


func _drag(player: Node) -> void:
	auto_accept_quit = false
	var ui = player._ui
	ui._title_action(5)
	var panel = ui.preferences
	panel._activate(3)
	for i in 8:
		await process_frame
	var sliders: Array[Node] = panel._pages[3].find_children("Slider", "HSlider", true, false)
	var master: HSlider = sliders[0]
	var music: HSlider = sliders[1]
	var commits := []
	panel.range_committed.connect(func(key: String, value: Variant): commits.append([key, value]))
	var path: String = player.settings_path()
	var audio := AudioServer.get_bus_index("Master")
	var steps := 0
	var elapsed := 0
	var previous := master.value
	var cfg := ConfigFile.new()
	var initial: Variant = cfg.get_value("audio", "master_volume", -1) if cfg.load(path) == OK else -1
	for i in 42:
		elapsed += _mouse(master, .17 + .015 * i, "press" if i == 0 else ("release" if i == 41 else "move"))
		if previous != master.value:
			previous = master.value
			steps += 1
		var live := master.value / 100.0
		_check(ui.values.master_volume == live and is_equal_approx(AudioServer.get_bus_volume_linear(audio), live),
				"live volume at step %d" % i)
		if i < 41:
			var disk: Variant = cfg.get_value("audio", "master_volume", -1) if cfg.load(path) == OK else -1
			_check(commits.is_empty() and disk == initial, "early write at step %d" % i)
	print("Slider steps ", steps, " commits ", commits.size(), " input_us ", elapsed)
	_check(steps >= 30 and commits == [["master_volume", previous / 100.0]]
			and _saved(player, "master_volume", previous / 100.0), "master release")
	_mouse(master, .2, "press")
	_mouse(master, .77, "move")
	_mouse(master, .77, "release")
	_check(master.value == previous and commits.size() == 1, "return to original volume")
	panel._apply_range("master_volume", 37)
	_check(_saved(player, "master_volume", .37), "discrete edit")
	for reason: String in ["focus", "tab", "pause", "cancel", "no button", "close", "hide", "suspend", "switch", "exit"]:
		commits.clear()
		var ratio := .3 if music.value >= 50 else .7
		var old := music.value
		_mouse(music, ratio, "press")
		var value := music.value / 100.0
		_check(music.value != old and panel.dragging("music_volume") and commits.is_empty(), "press before " + reason)
		match reason:
			"focus": panel.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_OUT)
			"tab": panel._activate(4)
			"pause": panel.notification(Node.NOTIFICATION_PAUSED)
			"suspend": panel.notification(Node.NOTIFICATION_APPLICATION_PAUSED)
			"cancel": _mouse(music, ratio, "cancel")
			"no button": _mouse(music, .57, "no button")
			"close": root.close_requested.emit()
			"hide": player._close_overlay()
			"switch":
				player.request_progress_mode("cleared")
				var until := Time.get_ticks_msec() + 30000
				while player.progress_mode_state().busy and Time.get_ticks_msec() < until:
					await process_frame
			"exit":
				player.queue_free()
				await process_frame
				await process_frame
		_check(commits == [["music_volume", value]] and cfg.load(path) == OK
				and is_equal_approx(cfg.get_value("formal_ui", "music_volume", -1.), value), reason + " during drag")
		if reason == "exit":
			break
		_check(music.get_theme_icon("grabber") == music.rest_thumb, "held slider after " + reason)
		var after: Variant = ui.values.music_volume
		_mouse(music, .57, "move")
		_mouse(music, ratio, "release")
		_check(commits.size() == 1 and not panel.dragging("music_volume") and ui.values.music_volume == after,
				"late movement or release after " + reason)
		if reason == "switch":
			_check(player.progress_mode_state().active == "cleared" and player.settings_path() != path
					and ui.values.music_volume == panel._groups[3].music_volume
					and not _saved(player, "music_volume", value), "drag crossed progress domains")
			path = player.settings_path()
		if reason in ["hide", "switch"]:
			ui._title_action(5)
		panel._activate(3)
		await process_frame


func _time(key: String, operation: Callable) -> void:
	var samples: Array[int] = []
	for i in 36:
		var begin := Time.get_ticks_usec()
		operation.call(i)
		var elapsed := Time.get_ticks_usec() - begin
		if i >= 5:
			samples.append(elapsed)
	samples.sort()
	print("Settings ", key, " median_us ", samples[15], " p95_us ", samples[29])
