extends Node
# Optional per-process observation. No changes to persisted preferences, fixed FPS or input.
var _mode := OS.get_environment("WINGLESS_CAPTURE_VSYNC_PROBE")
var _events: FileAccess
var _last_vsync := -1
var _last_fps := -1
var _last_log := -600
var _changes := 0


func _enter_tree() -> void:
	var out := OS.get_environment("J1_OUT").replace("\\", "/").simplify_path()
	var profile := OS.get_user_data_dir().replace("\\", "/").simplify_path()
	if not out.is_absolute_path() or profile != out.path_join("roaming/Wingless/Candidate-20261212-RC02"):
		get_tree().quit.call_deferred(57)
		return
	if _mode not in ["observe", "disable"] or DisplayServer.get_name() != "Windows" or AudioServer.get_driver_name() != "Dummy":
		get_tree().quit.call_deferred(57)
		return
	_events = FileAccess.open(out.path_join("vsync.jsonl"), FileAccess.WRITE)
	if _events == null:
		get_tree().quit.call_deferred(57)
		return
	_sample()
	get_tree().process_frame.connect(_sample)


func _sample() -> void:
	var frame := Engine.get_frames_drawn()
	var before := int(DisplayServer.window_get_vsync_mode())
	var after := before
	if _mode == "disable" and before != DisplayServer.VSYNC_DISABLED:
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
		after = int(DisplayServer.window_get_vsync_mode())
		_changes += 1
	if before != _last_vsync or Engine.max_fps != _last_fps or frame - _last_log >= 300:
		_events.store_line(JSON.stringify({"mode": _mode, "frame": frame, "time_us": Time.get_ticks_usec(),
				"before": before, "after": after, "changes": _changes, "max_fps": Engine.max_fps,
				"physics_hz": Engine.physics_ticks_per_second, "pid": OS.get_process_id()}))
		_events.flush()
		_last_log = frame
	_last_vsync = after
	_last_fps = Engine.max_fps
