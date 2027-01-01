extends Node
## Keep the production save domain, display and mixer independent of the
## optional offline movie writer. No commands or scripts are read from jobs.
const DLL := "WinglessRaster.dll"
const RASTER_SHA := "3c277a6298ef024ea773aa42a2dd736706e9f874a55cf97ded995ad47e94e7e8"
const CAPTURE_MODE := &"wingless_movie_recording"
const ACTOR := &"WinglessRaster"


func _enter_tree() -> void:
	# Windows beta1 supplies a 1440 x 1080 override.cfg next to the EXE.
	# Adapt at runtime so existing installations need only the new PCK.
	if Engine.get_write_movie_path().is_empty():
		# Standalone developer probes own their output dimensions. A probe
		# loading the real title/player still goes through WindowSettings.
		var args := OS.get_cmdline_args()
		if "--script" in args or "-s" in args:
			get_window().content_scale_size = Vector2i(1280,960)
		else:
			preload("res://formal/hd_frame.gd").configure(get_window(), "")
	if OS.get_name() == "Windows" and Engine.get_architecture_name() == "x86_64":
		var file := OS.get_executable_path().get_base_dir().path_join(DLL)
		if FileAccess.file_exists(file) and FileAccess.get_sha256(file) == RASTER_SHA and not ClassDB.class_exists(ACTOR):
			var loaded := GDExtensionManager.load_extension("res://fast/raster.gdextension")
			if loaded != GDExtensionManager.LOAD_STATUS_OK or not ClassDB.class_exists(ACTOR):
				push_warning("WinglessRaster is unavailable. Using the built-in compositor.")
	if OS.get_environment("WINGLESS_CAPTURE_MANAGED") != "1" or OS.get_environment("WINGLESS_CAPTURE_VERSION") != "20261222":
		return
	var folder := OS.get_environment("J1_OUT").replace("\\", "/").simplify_path()
	var movie := Engine.get_write_movie_path().replace("\\", "/").simplify_path()
	var profile := OS.get_user_data_dir().replace("\\", "/").simplify_path()
	if not folder.is_absolute_path() or movie not in [folder.path_join("record.ogv"),folder.path_join("record.avi"),folder.path_join("record.wfr")] \
			or OS.get_environment("WINGLESS_RECORD") != folder or not FileAccess.file_exists(folder.path_join("job.json")) \
			or profile != folder.path_join("roaming/Wingless/Candidate-20261212-RC02") \
			or AudioServer.get_driver_name() != "Dummy" or AudioServer.get_mix_rate() != 48000:
		push_error("Movie writer requires a dedicated J1 output folder, private profile, 48 kHz and Dummy mixer.")
		get_tree().quit(4)
		return
	if movie.ends_with(".wfr") and (not ClassDB.class_exists(ACTOR) or not ClassDB.class_has_method(ACTOR, &"arm_movie")):
		push_error("Managed WFR recording requires the Windows movie writer.")
		get_tree().quit(4)
		return
	Engine.set_meta(CAPTURE_MODE, true)
	var window := get_window()
	window.mode = Window.MODE_WINDOWED
	window.borderless = true
	window.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	window.content_scale_size = Vector2i(1440,1080)
	window.size = Vector2i(1440,1080)
	print("WFO original raster ",window.size, " visible ", window.get_visible_rect(), " content ",window.content_scale_size, " project ",ProjectSettings.get_setting("display/window/size/viewport_width")," override ",ProjectSettings.get_setting("display/window/size/window_width_override"))
	var clock: Node = load("res://fast/clock.gd").new()
	clock.name = "CaptureClock"
	add_child(clock)
	var recorder: Node = load("res://fast/recording.gd").new()
	recorder.name = "Recorder"
	add_child(recorder)


func _exit_tree() -> void:
	if Engine.has_meta(CAPTURE_MODE):
		Engine.remove_meta(CAPTURE_MODE)
