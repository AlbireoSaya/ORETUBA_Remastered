extends SceneTree
## Exercise the title and the real Player with a parseable but damaged
## settings file. Use a fresh temporary profile as for bench_slots.gd.
const Bench := preload("bench_slots.gd")
const WindowSettings := preload("res://window_settings.gd")
const Rating := preload("res://formal/age_rating.gd")
const Maker := preload("res://fast/maker.gd")
const OpeningSettings := preload("res://formal/main_opening_player_settings.gd")
const PATH := WindowSettings.SETTINGS_PATH
var _errors := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, note: String) -> void:
	if not ok:
		printerr("FAIL ", note)
		_errors += 1


func _run() -> void:
	if not Bench.isolated() or FileAccess.file_exists(PATH) or FileAccess.file_exists(Rating.SETTINGS) \
			or FileAccess.file_exists(Rating.SETTINGS + ".next"):
		printerr("Refusing to write outside a fresh WinglessBench- test profile")
		quit(2)
		return
	var fresh := "--fresh-exit" in OS.get_cmdline_user_args()
	if not fresh:
		_check_readers()
		_check_rating()
		if not _write_damaged_settings():
			quit(2)
			return
	await _start(fresh)


func _write_damaged_settings() -> bool:
	var cfg := ConfigFile.new()
	cfg.set_value("audio", "master_volume", [1])
	cfg.set_value("reading", "continue_voice", {})
	cfg.set_value("reading", "credits_presentation", 1)
	cfg.set_value("formal_ui", "brightness", NAN)
	cfg.set_value("formal_ui", "motion_art", [])
	cfg.set_value("formal_ui", "motion_quality", 3)
	cfg.set_value("formal_ui", "mute_unfocused", {})
	cfg.set_value("formal_ui", "reduce_motion", "false")
	cfg.set_value("formal_ui", "quick_count", 12)
	cfg.set_value("ota_playback", "stop_voice_on_choice", 37)
	for key in ["borderless", "fullscreen", "windowed_size"]:
		cfg.set_value("display", key, {})
	return cfg.save(PATH) == OK


func _start(fresh: bool) -> void:
	var title := load("res://formal/title_startup.tscn").instantiate() as Control
	root.add_child(title)
	_check(title.get_node("Title/Artwork").is_connected("selected", Callable(title, "_select")),
			"title setup interrupted")
	var bus := AudioServer.get_bus_index("Master")
	var focused := DisplayServer.get_name() == "headless" or root.has_focus()
	_check(title.modulate == Color.WHITE and AudioServer.is_bus_mute(bus) != focused
			and is_equal_approx(db_to_linear(AudioServer.get_bus_volume_db(bus)), .8), "title tint or volume")
	title.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_OUT)
	_check(AudioServer.is_bus_mute(bus), "title focus mute")
	title.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_IN)
	_check(not AudioServer.is_bus_mute(bus), "title focus restore")
	var deadline := Time.get_ticks_msec() + 90000
	while Time.get_ticks_msec() < deadline:
		await process_frame
		if current_scene and current_scene.name == "FormalPlayer" and current_scene._title_data_initialized:
			if fresh:
				_check_fresh(current_scene)
			else:
				_check_player(current_scene, bus)
			current_scene.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
			current_scene.queue_free()
			for frame in 12:
				await process_frame
			print("Startup preferences ", "PASS" if _errors == 0 else "FAIL")
			quit(0 if _errors == 0 else 1)
			return
	printerr("FAIL Player did not start")
	quit(1)


func _check_readers() -> void:
	var cfg := ConfigFile.new()
	for bad in [[], {}, false, "loud", NAN, INF, -INF]:
		cfg.set_value("audio", "master_volume", bad)
		_check(WindowSettings.read_master_volume(cfg, 80.0) == 80.0, "invalid master volume")
		cfg.set_value("formal_ui", "movie_volume", bad)
		cfg.set_value("formal_ui", "mute_unfocused", [])
		var maker := Maker.new()
		maker._read_settings(cfg)
		_check(maker._gain == .7 and maker._mute_background, "invalid intro settings")
		maker.free()
	for value in [-7, 0, 35, 42.7, "35", 103]:
		cfg.set_value("audio", "master_volume", value)
		_check(WindowSettings.read_master_volume(cfg) == roundf(clampf(float(value), 0, 100)), "valid master volume")
	var audio := OpeningSettings.RefAudioContext.new()
	var effects := OpeningSettings.RefEffectContext.new()
	cfg.set_value("ot_reference_audio", "mode", {})
	cfg.set_value("ot_reference_effects", "mode", [])
	_check(not audio.configure_from_config(cfg) and not effects.configure_from_config(cfg), "invalid reference mode")
	cfg.clear()
	cfg.set_value("ot_source_se", "H9_0_13", [])
	_check(not audio.configure(OpeningSettings.reference_audio(cfg, true))
			and not OpeningSettings.configure_reference_effects(effects, cfg, null), "invalid skip flag accepted")
	cfg.set_value("ot_source_se", "H9_0_13", 0.0)
	_check(audio.configure(OpeningSettings.reference_audio(cfg, true))
			and OpeningSettings.configure_reference_effects(effects, cfg, null), "valid numeric skip flag")


func _check_rating() -> void:
	_check(not Rating.saved_preference(), "first launch default")
	var cfg := ConfigFile.new()
	cfg.set_value("content", "all_ages", [])
	_check(cfg.save(Rating.SETTINGS) == OK and Rating.saved_preference(), "broken rating relaxed restrictions")
	_check(Rating.store_preference(false) and not Rating.saved_preference(), "explicit unrestricted preference")
	_check(Rating.store_preference(true) and Rating.saved_preference(), "explicit restricted preference")


func _check_fresh(player: Node) -> void:
	var panel = player._settings
	_check(panel._volume.value == 80 and not FileAccess.file_exists(PATH), "first launch")
	# Let both close handlers run before we inspect the profile and set the
	# test's exit status. The default SceneTree handler quits immediately.
	auto_accept_quit = false
	root.close_requested.emit()
	_check(not FileAccess.file_exists(PATH), "closing without edits blocks legacy preferences import")
	var cfg := ConfigFile.new()
	for percent in [100, 80]:
		panel._volume.value = percent
		_check(cfg.load(PATH) == OK and is_same(cfg.get_value("audio", "master_volume"), percent),
				"explicit volume change to %d" % percent)
	# Simulate a failed first display write while the master setting is
	# already on disk. A user-requested retry must commit the live size.
	cfg.erase_section("display")
	_check(cfg.save(PATH) == OK, "write audio-only profile")
	panel._windowed_size = Vector2i(960, 720)
	panel.persistence_failed.emit()
	player._ui.system_hub._retry_settings(player.settings_path())
	_check(cfg.load(PATH) == OK and is_same(cfg.get_value("display", "windowed_size", Vector2i.ZERO),
			Vector2i(960, 720)), "retry did not persist the first display settings")


func _check_player(player: Node, bus: int) -> void:
	var panel = player._settings
	_check(player._available and player._all_ages and player._continue_voice
			and player._credits_mode == "subtitled_mp4", "Player defaults")
	_check(player._ota_stop_voice_on_choice == 37 and player._ui.values.quick_count == 12,
			"valid neighboring preferences lost")
	var focused := DisplayServer.get_name() == "headless" or root.has_focus()
	_check(panel._volume.value == 80.0 and AudioServer.is_bus_mute(bus) != focused, "Player volume")
	panel._save_settings()
	var cfg := ConfigFile.new()
	_check(cfg.load(PATH) == OK and is_same(cfg.get_value("audio", "master_volume"), 80)
			and cfg.get_value("display", "windowed_size") is Vector2i, "write back corrected values")
	cfg.set_value("display", "borderless", {})
	cfg.set_value("reading", "continue_voice", false)
	cfg.set_value("reading", "credits_presentation", "original")
	_check(cfg.save(PATH) == OK, "write valid reading choices")
	panel._save_settings()
	player._load_settings()
	_check(not player._continue_voice and player._credits_mode == "original", "valid reading choices")
	_check_background_audio(player, bus)
	_check_sound_controls(player, bus)
	panel._volume.value = 0
	panel._load_settings()
	_check(panel._volume.value == 0 and AudioServer.is_bus_mute(bus), "explicit mute lost")
	_check(cfg.load(PATH) == OK and cfg.get_value("display", "borderless") is bool
			and is_same(cfg.get_value("formal_ui", "quick_count"), 12), "display repair or sibling persistence")


func _check_sound_controls(player: Node, bus: int) -> void:
	var ui = player._ui
	ui._title_action(5)
	var panel = ui.preferences
	panel._activate(4)
	var card: Control = panel._pages[4].get_node("Role_bird")
	var play: Button = card.get_node("Audition")
	var meter: Slider = card.get_node("Slider")
	var voice := AudioServer.get_bus_index("FormalVoice")
	var fps := Engine.max_fps
	var aspect := root.content_scale_aspect
	Engine.max_fps = 57
	root.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP_WIDTH
	panel._apply_range("master_volume", 0)
	_check(play.disabled and AudioServer.is_bus_mute(bus), "master zero did not block audition")
	panel._apply_range("master_volume", 72)
	panel._change("mute_unfocused", false)
	_check(not play.disabled and not AudioServer.is_bus_mute(bus), "unmuting did not restore audition")
	_check(Engine.max_fps == 57 and root.content_scale_aspect == Window.CONTENT_SCALE_ASPECT_KEEP_WIDTH,
			"audio settings overwrote the live display configuration")
	Engine.max_fps = fps
	root.content_scale_aspect = aspect
	panel._apply_range("voice_volume", 0)
	_check(play.disabled and AudioServer.is_bus_mute(voice), "voice zero did not block role audio")
	panel._apply_range("voice_volume", 50)
	meter.value = 34
	_check(not play.disabled and card.get_node("Value").text == "34%" \
			and is_equal_approx(AudioServer.get_bus_volume_linear(voice), 0.17), "role slider or gain")
	card.get_node("Mute").pressed.emit()
	_check(play.disabled and AudioServer.is_bus_mute(voice), "muted role can still play")
	card.get_node("Mute").pressed.emit()
	_check(not play.disabled and not AudioServer.is_bus_mute(voice), "unmuted role blocked")
	player._close_overlay()


func _check_background_audio(player: Node, bus: int) -> void:
	var hub = player._ui.system_hub
	var slider = player._settings._volume
	hub.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_OUT)
	slider.value = 53
	_check(AudioServer.is_bus_mute(bus), "background slider unmuted the game")
	slider.value = 0
	hub.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_IN)
	_check(AudioServer.is_bus_mute(bus), "return to foreground lost zero volume")
	hub.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_OUT)
	slider.value = 64
	_check(AudioServer.is_bus_mute(bus), "raising a zero volume in the background")
	player._ui.values.mute_unfocused = false
	hub._update_mute()
	_check(not AudioServer.is_bus_mute(bus), "disabled background mute")
	player._ui.values.mute_unfocused = true
	hub._update_mute()
	_check(AudioServer.is_bus_mute(bus), "enable mute without changing focus")
	if not Engine.has_meta(&"wingless_movie_recording"):
		Engine.set_meta(&"wingless_movie_recording", true)
		hub._update_mute()
		_check(not AudioServer.is_bus_mute(bus), "recording unexpectedly silenced")
		Engine.remove_meta(&"wingless_movie_recording")
		hub._update_mute()
		_check(AudioServer.is_bus_mute(bus), "background mute after recording")
	hub.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_IN)
	_check(not AudioServer.is_bus_mute(bus) and is_equal_approx(db_to_linear(AudioServer.get_bus_volume_db(bus)), .64),
			"return to foreground lost the adjusted volume")
	AudioServer.set_bus_mute(bus, true)
	hub.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_OUT)
	hub.notification(Node.NOTIFICATION_WM_WINDOW_FOCUS_IN)
	_check(AudioServer.is_bus_mute(bus), "focus stole an existing bus mute")
	AudioServer.set_bus_mute(bus, false)
