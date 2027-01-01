extends SceneTree
## Use a fresh process and separate profile for every title measurement.
## godot --headless --path game --script ../tools/bench_startup.gd -- --formal-data-root=/absolute/path/formal_data
## Append --bench-flow to measure both catalogs without opening the title.

func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if "--bench-flow" in OS.get_cmdline_user_args():
		var paths = load("res://formal/data_paths.gd")
		var history = load("res://formal/navigation_history.gd")
		var directory: String = paths.flow_dir()
		var ok := _flow(history, directory, "chapter-directory-r01.json",
			"a5b795409c9d1d73cf492b1037489e74f1538e5effd1707fa900fb8847717c12")
		# The diagnostic page label now reads 后日谈·对决羽田鹰志.
		ok = ok and _flow(history, directory, "",
			"5e5a947d32da275d150f3a20f654c308b03d5d093b7726105a4071a64848c536")
		quit(0 if ok else 1)
		return
	var start := Time.get_ticks_usec()
	if change_scene_to_file(ProjectSettings.get_setting("application/run/main_scene")) != OK:
		quit(1)
		return
	var menu := 0
	var player := 0
	var previous := 0
	var longest := 0
	while Time.get_ticks_usec() - start < 120000000:
		await process_frame
		var now := Time.get_ticks_usec()
		if menu == 0 and root.has_node("FormalTitleStartup/Title/Artwork"):
			menu = now
		if previous > 0:
			longest = maxi(longest, now - previous)
		previous = now
		if current_scene == null or current_scene.name != "FormalPlayer":
			continue
		if player == 0:
			player = now
		if not current_scene.get("_title_data_initialized"):
			continue
		if not current_scene.get("_available") or not current_scene.get_node("Title/Artwork").is_visible_in_tree():
			printerr("Title unavailable")
			break
		# Headless CPU timings, measured from change_scene_to_file. No render
		# or display-latency claims. Record the largest gap after the first frame.
		print("STARTUP ",JSON.stringify({"menu_ms":(menu-start)/1000.0,
			"player_ms":(player-start)/1000.0, "ready_ms":(now-start)/1000.0,
			"max_frame_gap_ms":longest/1000.0, "peak_bytes":OS.get_static_memory_peak_usage()}))
		current_scene.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
		current_scene.queue_free()
		for i in 12:
			await process_frame
		quit(0 if menu > 0 and menu <= player else 1)
		return
	printerr("Could not initialize the title in time")
	quit(1)


# Fixed metadata fixture. Compare both complete projections with the original
# parser. Slot tokens must be fresh per History, so exclude them from the hash.
func _flow(script: Script, directory: String, leaf: String, expected: String) -> bool:
	var samples: Array[int] = []
	var path := directory.path_join(leaf) if not leaf.is_empty() else ""
	var last_tokens := {}
	for i in 7:
		var history = script.new()
		var start := Time.get_ticks_usec()
		if not history.configure(directory, Callable(), path):
			return false
		samples.append(Time.get_ticks_usec() - start)
		var state := [history.pages, history._nodes, history._edges, history._members,
			history._display_members, history._display_cells, history._layouts, history._edges_by_source]
		var tokens := {}
		for page: Dictionary in history.pages:
			var view: Dictionary = history.project_view(page.id)
			if view.is_empty():
				return false
			for slot: Dictionary in view.placements:
				if not slot.locked or slot.slot_id.is_empty() or tokens.has(slot.slot_id) or last_tokens.has(slot.slot_id):
					return false
				tokens[slot.slot_id] = true
				slot.erase("slot_id")
			state.append(view)
		last_tokens = tokens
		if load("res://fast/data.gd").sha(var_to_bytes(state)) != expected:
			printerr("Flow index or projection changed in ", leaf if not leaf.is_empty() else "diagnostics")
			return false
	samples.sort()
	print("FLOW ",JSON.stringify({"display":leaf if not leaf.is_empty() else "diagnostics",
		"iterations":samples.size(), "median_ms":samples[3]/1000.0,"slots":last_tokens.size()}))
	return true
