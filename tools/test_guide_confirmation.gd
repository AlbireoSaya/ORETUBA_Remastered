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


func _exercise() -> bool:
	_host._open_title_flow()
	if not _nav._flow_can_locate():
		return false
	_failed = "planner"
	_nav.guide_state.advance(2)
	var t := Time.get_ticks_usec()
	if not _nav.set_flow_guide_hero(HERO):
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
