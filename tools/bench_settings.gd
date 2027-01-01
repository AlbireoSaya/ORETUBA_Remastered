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
				_exercise(current_scene)
			else:
				_errors += 1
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
	var stored: Variant = cfg.get_value("formal_ui", key, null)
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
