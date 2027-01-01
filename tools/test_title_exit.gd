extends SceneTree
## Run each case in a fresh Godot process with --verbose. ObjectDB reports
## leaks after quit(), so check the console as well as the process exit code.
## Use an isolated user data directory, as for any launch of the actual title.

func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	# Port builds first enter a data picker. These cases directly exercise
	# the title controller, including its state before the first update.
	var path := "res://formal/title_startup.tscn"
	var ok := false
	if "--test-title-queue" in args or "--cancel-start" in args:
		ok = _check_queue(path, args)
	elif "--staged-player" in args or "--staged-panels" in args or "--broken-panel" in args or "--broken-player" in args:
		ok = await _close_staged(path, args)
	elif "--early" in args or "--early-player" in args or "--empty-menu" in args or "--pending-menu" in args:
		var title := load(path).instantiate() as Control
		root.add_child(title)
		var opening: RefCounted = title.get("_opening")
		ok = opening.get("_pending").has("res://formal/ui/speech_log.tscn")
		if "--empty-menu" in args or "--pending-menu" in args:
			var art := title.get_node("Title/Artwork")
			var button := art.get_node("Menu/Button2") as Button
			var empty := "--empty-menu" in args
			ok = ok and button.disabled == empty and art.get("_busy")[1] != empty
			print("First menu Continue disabled=", button.disabled, " loading=", art.get("_busy")[1])
		if "--early-player" in args:
			title.call("_request_player")
			ok = ok and title.get("_player_requested")
		title.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
		title.free()
		ok = ok and opening.get("_pending").is_empty()
	elif change_scene_to_file(path) == OK:
		var deadline := Time.get_ticks_msec() + 90000
		while Time.get_ticks_msec() < deadline:
			await process_frame
			if current_scene != null and current_scene.name == "FormalPlayer" and current_scene.get("_title_data_initialized"):
				if "--exit-continue-scan" in args:
					ok = _close_scanning(current_scene)
					break
				ok = await _menu(current_scene)
				current_scene.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
				current_scene.queue_free()
				break
	for frame in 12:
		await process_frame
	print("Title exit ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


# Leave before the next process frame. Queuing deletion here would let
# the old, suspended Continue callback finish and hide a teardown error.
func _close_scanning(player: Node) -> bool:
	var ui = player.get("_ui")
	ui.sync_continue()
	var scan: Thread = ui._slot_scan
	ui.sync_continue()
	var shared: bool = scan != null and scan == ui._slot_scan and scan.is_started()
	player.free()
	return shared and not scan.is_started()


class SlowTitle:
	var cancelled := false

	func busy() -> bool:
		return true

	func cancel() -> void:
		cancelled = true


# Replace the cache entry only in this test process. Godot can still
# instantiate the scene if a script on its root or a child is unavailable.
func _damaged_scene(path: String, panel: bool) -> PackedScene:
	var source := load(path).instantiate() as Node if panel else Control.new()
	if panel:
		source.get_node("Slots/Storage").free()
		var empty := Control.new()
		empty.name = "Storage"
		source.get_node("Slots").add_child(empty)
		empty.owner = source
	var scene := PackedScene.new()
	var packed := scene.pack(source)
	source.free()
	if packed != OK:
		return null
	scene.take_over_path(path)
	return scene


func _close_staged(path: String, args: PackedStringArray) -> bool:
	# Simulate a slow title worker. Keep the actual player and title exit
	# paths, but stop automatic handoff so the narrow window is repeatable.
	var before := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var title := load(path).instantiate() as Control
	root.add_child(title)
	title.set_process(false)
	var opening: RefCounted = title.get("_opening")
	var deadline := Time.get_ticks_msec() + 90000
	while not opening.poll_resources():
		if Time.get_ticks_msec() >= deadline:
			title.free()
			return false
		await process_frame
	var damaged: PackedScene
	if "--broken-panel" in args or "--broken-player" in args:
		damaged = _damaged_scene(title.PLAYER_SCENE, "--broken-panel" in args)
		if damaged == null:
			title.free()
			return false
		title.call("_select", 1)
	else:
		title.call("_request_player")
	var work := SlowTitle.new()
	title.set("_title_work", work)
	if "--broken-player" in args:
		title.call("_install_player")
	while title.get("_staged_player") == null and Time.get_ticks_msec() < deadline:
		if title.get("_load_failed"):
			break
		title.call("_process", 0.0)
		await process_frame
	var player := title.get("_staged_player") as Node
	if damaged != null:
		var art := title.get_node("Title/Artwork")
		var stopped: bool = title.get("_load_failed") and not title.is_processing() and player == null and work.cancelled \
				and title.get("_selected") == -1 and title.get("_title_work") == null \
				and art.get_node("Menu/Button7").has_focus() and art.get_node("Menu/Button2").disabled \
				and art.get_node("Status").is_visible_in_tree() and art.get_node("Status").text.contains("无法载入")
		title.free()
		return stopped and int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) == before
	if player == null or player.is_inside_tree():
		title.free()
		return false
	var ok := not player.has_node("Slots/Storage/ModeTray") and not player.has_node("Settings/Preferences/Find")
	if "--staged-panels" in args:
		# Input stays on the title while both panels are prepared. Neither
		# a queued action nor a cancellation may require a live player.
		title.call("_select", 1)
		title.call("_process", 0.0)
		ok = ok and title.get("_selected") == 1 and player.has_node("Slots/Storage/ModeTray")
		ok = ok and not player.has_node("Settings/Preferences/Find")
		var back := InputEventAction.new()
		back.action = &"ui_cancel"
		back.pressed = true
		title.call("_input", back)
		title.call("_process", 0.0)
		ok = ok and title.get("_selected") == -1 and player.has_node("Settings/Preferences/Find")
		ok = ok and not player.has_node("Settings/Preferences/Display") and not player.is_inside_tree()
	title.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
	title.free()
	var after := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	print("Orphan count before and after closing staged player ", before, " / ", after)
	return ok and work.cancelled and not is_instance_valid(player) and after == before


func _menu(player: Node) -> bool:
	var storage := player.get_node("Slots/Storage")
	var settings := player.get_node("Settings/Preferences")
	if storage.get("_rows").size() != storage.SLOTS_PER_PAGE or settings.get("_tabs").size() != settings.TABS.size():
		return false
	if not settings.has_node("Display") or not settings.has_node("Departure"):
		return false
	var title := player.get_node("Title")
	var art := title.get_node("Artwork") as Control
	if not player.get("_available") or not art.is_visible_in_tree():
		return false
	for i in range(1, 8):
		var button := art.get_node_or_null("Menu/Button%d" % i) as Button
		if button == null or not button.is_visible_in_tree() or button.accessibility_name.is_empty():
			return false
	art.get_node("Products").pressed.emit()
	await process_frame
	var choices := title.get_node("Card/Products") as Control
	if not choices.is_visible_in_tree() or choices.get_child_count() != 2 or choices.get_child(0).disabled:
		return false
	title.get_node("Card/Actions/Back").pressed.emit()
	await process_frame
	return art.is_visible_in_tree() and not choices.is_visible_in_tree()


func _check_queue(path: String, args: PackedStringArray) -> bool:
	# The normal first update may queue the player. A same-frame quit or a
	# dedicated opening probe must still be free to defer the heavy request.
	var title := load(path).instantiate() as Control
	root.add_child(title)
	title.set_process(false)
	var opening: RefCounted = title.get("_opening")
	var ok := not bool(title.get("_player_requested"))
	var cancel := "--cancel-start" in args
	if cancel:
		title.call("_select", 0)
		ok = ok and bool(title.get("_opening_requested")) and not title.get("_player_requested")
		var back := InputEventAction.new()
		back.action = &"ui_cancel"
		back.pressed = true
		title.call("_input", back)
		ok = ok and not bool(title.get("_opening_requested")) and title.get("_product") == ""
		ok = ok and not bool(title.get("_player_requested"))
	var held := "--formal-opening-probe=hold-until-handoff" in args \
		or "--formal-opening-probe=hold-until-bg01" in args
	title.call("_process", 0.0)
	var queued := bool(title.get("_player_requested"))
	if held:
		ok = ok and not queued
	elif OS.get_name() in ["Linux", "Windows"]:
		ok = ok and queued
	print("TITLE QUEUE held=", held, " cancelled=", cancel, " queued=", queued)
	title.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
	title.free()
	return ok and opening.get("_pending").is_empty()
