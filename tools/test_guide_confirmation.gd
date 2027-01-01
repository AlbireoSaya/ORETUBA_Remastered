extends SceneTree
## Start at the real title with an empty, disposable player directory. The
## fixture grants the map tutorial phase only. No completed route or visit.
const Bench := preload("bench_slots.gd")
const HERO := "asuka"
var _host
var _nav
var _entry: Dictionary
var _failed := "title"


func _initialize() -> void:
	if not Bench.isolated():
		printerr("Use a fresh WinglessBench- profile for this test")
		quit(2)
		return
	_run.call_deferred()


func _run() -> void:
	if change_scene_to_file(ProjectSettings.get_setting("application/run/main_scene")) != OK:
		quit(2)
		return
	var until := Time.get_ticks_msec() + 120000
	while Time.get_ticks_msec() < until:
		await process_frame
		if current_scene and current_scene.name == "FormalPlayer" and current_scene._title_data_initialized:
			break
	_host = current_scene
	if not _host or _host.name != "FormalPlayer" or not _host._available:
		quit(2)
		return
	_nav = _host._navigation
	var ok: bool = await _exercise()
	if is_instance_valid(_host):
		_host.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
		_host.queue_free()
	for i in 12:
		await process_frame
	ok = ok and not is_instance_valid(_host)
	print("Guide confirmation ", "PASS" if ok else "FAIL near " + _failed)
	quit(0 if ok else 1)


func _begin() -> bool:
	_nav._flow_screen._select(_entry)
	if not _nav.has_confirmation():
		return false
	_nav._confirm_jump()
	var worker: Thread = _nav._map_worker
	if worker == null:
		return false
	_nav._confirm_jump()
	return _nav._restoring and _nav._map_worker == worker and _nav._accept.disabled and not _nav._cancel.disabled


func _at_map() -> bool:
	return not _host._playing and _host._overlay == _nav and _nav.visible and _nav._flow_can_locate() \
		and _nav._map_worker == null and _nav._pending_map.is_empty() and not _nav._map_finish.is_valid() \
		and not process_frame.is_connected(_nav._poll_map_check)


func _settle() -> int:
	var until := Time.get_ticks_msec() + 30000
	var frames := 0
	while _nav._restoring and Time.get_ticks_msec() < until:
		await process_frame
		frames += 1
	return frames


func _wait_preparation(worker: Thread) -> bool:
	var until := Time.get_ticks_msec() + 30000
	while worker.is_alive() and Time.get_ticks_msec() < until:
		await process_frame
	return not worker.is_alive()


# Use disposable copies of the two input tables. Change one file after
# parsing but before the click, without changing its size or the atlas.
func _stale_guide() -> bool:
	var folder := OS.get_user_data_dir().path_join("guide-inputs")
	if DirAccess.make_dir_absolute(folder) != OK:
		return false
	var route: String = _nav._guide_route_path
	var context: String = _nav._guide_context_path
	var path := folder.path_join(context.get_file())
	var atlas := folder.path_join(route.get_file())
	if DirAccess.copy_absolute(route, atlas) != OK or DirAccess.copy_absolute(context, path) != OK:
		return false
	var probe: RefCounted = load(_nav.FLOW_GUIDE_PATH).new()
	if not probe.configure_path(atlas) or not probe.inputs_match(atlas):
		return false
	_nav._guide_route_path = atlas
	_nav._guide_context_path = path
	_nav._flow_screen._open_guide()
	var worker: Thread = _nav._guide_worker
	if worker == null or not await _wait_preparation(worker):
		return false
	var source := FileAccess.get_file_as_string(path)
	var expected := FileAccess.get_sha256(atlas)
	if expected.is_empty() or not source.contains(expected):
		return false
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null or not file.store_string(source.replace(expected, "0".repeat(expected.length()))):
		return false
	file.close()
	var rejected: bool = not probe.inputs_match(atlas) and not _nav.set_flow_guide_hero(HERO) and not worker.is_started() \
		and _nav._guide == null and _nav._guide_cg == null and _nav.flow_guide_hero().is_empty()
	_nav._flow_screen.cancel_modal()
	_nav._guide_route_path = route
	_nav._guide_context_path = context
	if not rejected:
		return false
	# Even with matching source bytes, the graph must be a dictionary.
	var bad_graph := JSON.stringify({"main_reachability":[]})
	file = FileAccess.open(atlas, FileAccess.WRITE)
	if file == null or not file.store_string(bad_graph):
		return false
	file.close()
	file = FileAccess.open(path, FileAccess.WRITE)
	if file == null or not file.store_string(source.replace(expected, bad_graph.sha256_text())):
		return false
	file.close()
	return not probe.configure_path(atlas)


func _cancel_preparation() -> bool:
	var before: Dictionary = _nav.guide_state._latest()
	var screen = _nav._flow_screen
	screen._open_guide()
	var worker: Thread = _nav._guide_worker
	if worker == null or not screen.cancel_modal():
		return false
	screen._open_guide()
	if worker != _nav._guide_worker or not screen.cancel_modal() or not await _wait_preparation(worker):
		return false
	for i in 2:
		await process_frame
	if _nav._guide_worker != null or worker.is_started() or process_frame.is_connected(_nav._discard_closed_guide):
		return false
	_failed = "stale guide"
	return await _stale_guide() and _nav.guide_state._latest() == before


func _exercise() -> bool:
	_host._open_title_flow()
	if not _nav._flow_can_locate():
		return false
	_failed = "planner"
	_nav.guide_state.advance(2)
	var args := OS.get_cmdline_user_args()
	if "--exit-guide-preparation" in args:
		_failed = "shutdown while preparing"
		_nav._flow_screen._open_guide()
		var worker: Thread = _nav._guide_worker
		_host.free()
		return worker != null and not worker.is_started()
	var stress := "--stress-guide-preparation" in args
	if stress:
		_failed = "cancel and reopen"
		if not await _cancel_preparation():
			return false
	_failed = "select guide"
	var t := Time.get_ticks_usec()
	if stress or "--warm-guide-check" in args:
		var screen = _nav._flow_screen
		screen._open_guide()
		var worker: Thread = _nav._guide_worker
		if worker == null or not screen._sheets.visible:
			return false
		var opened := Time.get_ticks_usec()
		var previous := opened
		var peak := 0
		if not stress:
			for i in 18:
				await process_frame
				var now := Time.get_ticks_usec()
				peak = maxi(peak, now - previous)
				previous = now
		print("GUIDE ", JSON.stringify({"open_ms":(opened - t) / 1000.0, "peak_ms":peak / 1000.0}))
		t = Time.get_ticks_usec()
		screen._sheets._pick_hero(HERO)
		if _nav.flow_guide_hero() != HERO or worker.is_started() or _nav._guide_cg == null \
				or process_frame.is_connected(_nav._discard_closed_guide) or not screen.cancel_modal():
			return false
	elif not _nav.set_flow_guide_hero(HERO):
		return false
	var selected := Time.get_ticks_usec()
	var mapped: Dictionary = _host.apply_guide_route(HERO)
	if not mapped.ok or not _nav._flow_screen.show_route_start(mapped):
		return false
	print("MAP ", JSON.stringify({"select_ms": (selected - t) / 1000.0, "project_ms": (Time.get_ticks_usec() - selected) / 1000.0}))
	for i in 8:
		await process_frame
	_entry = _nav._flow_screen._canvas._slots[mapped.slot_id].data
	if not _entry.get("planned_entry", false):
		return false
	var marks: Dictionary = _nav._choice_proof.export_marks()
	var profile: Dictionary = _host._session.profile()
	if "--exit-guide-check" in OS.get_cmdline_user_args():
		_failed = "shutdown"
		process_frame.connect(_host.free, CONNECT_ONE_SHOT)
		if not _begin():
			return false
		var worker: Thread = _nav._map_worker
		await process_frame
		return not worker.is_started()
	if "--stress-guide-check" in OS.get_cmdline_user_args():
		_failed = "cancel"
		if not _begin():
			return false
		var worker: Thread = _nav._map_worker
		_nav._cancel.pressed.emit()
		if worker.is_started() or not _at_map():
			return false
		# Start a new run before the cancelled job's next frame callback.
		_failed = "changed age permission"
		if not _begin():
			return false
		var check: Callable = _nav._age_chapter_check
		_nav._age_chapter_check = func(id: String) -> bool: return id == mapped.node_id
		if await _settle() <= 0 or not _at_map():
			return false
		_nav._age_chapter_check = check
		_failed = "changed progress domain"
		if not _begin():
			return false
		var mode: Callable = _nav._guide_progress_mode
		_nav._guide_progress_mode = func() -> String: return "cleared"
		if await _settle() <= 0 or not _at_map():
			return false
		_nav._guide_progress_mode = mode
		_failed = "changed session progress"
		if not _begin():
			return false
		var altered := profile.duplicate(true)
		altered["ot_flags"] = {"1": 1}
		_host._session.load_profile(altered)
		if await _settle() <= 0 or not _at_map() or _host._session.profile() != altered:
			return false
		_host._session.load_profile(profile)
		_failed = "close request"
		if not _begin():
			return false
		await process_frame
		_host.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
		if not _at_map() or _nav._choice_proof.export_marks() != marks or _host._session.profile() != profile:
			return false
	_failed = "chapter"
	_nav._flow_screen._select(_entry)
	if not _nav.has_confirmation():
		return false
	for i in 18:
		await process_frame
	t = Time.get_ticks_usec()
	_nav._confirm_jump()
	var first := Time.get_ticks_usec() - t
	var last := t
	var peak := 0
	var frames := 0
	while true:
		await process_frame
		var now := Time.get_ticks_usec()
		peak = maxi(peak, now - last)
		last = now
		frames += 1
		if not _nav._restoring or last - t > 30000000:
			break
	print("CONFIRM ", JSON.stringify({"first_ms": first / 1000.0, "total_ms": (last - t) / 1000.0,
		"peak_ms": peak / 1000.0, "frames": frames}))
	var ref: Dictionary = _host._reference(_host._state)
	return _host._playing and not _nav.visible and _host._state.get("kind") == "line" \
		and ref.get("source", "") + ":" + ref.get("scene", "") == mapped.node_id \
		and _nav._choice_proof.export_marks() == marks
