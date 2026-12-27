extends SceneTree
## Run from bench_window.py in temporary copies of the desktop players.
## The title can finish loading behind the opening movie or after it ends.
const MAKER := &"wingless_maker"
const TIMEOUT_US := 120000000
const SETTLE_US := 3000000
const SAMPLE_FRAMES := 180

var _start_us := 0
var _menu_us := 0
var _ready_us := 0
var _uncovered_us := 0
var _menu_frame := 0
var _ready_frame := 0
var _menu_covered := false
var _ready_covered := false
var _events := {}
var _previous := [0, 0]
var _longest := [0, 0]
var _gap_end := [0, 0]
var _inputs := 0
var _resizes := 0


func _initialize() -> void:
	_run.call_deferred()


func _gap(index: int, now: int) -> void:
	var last: int = _previous[index]
	if last > 0 and now - last > _longest[index]:
		_longest[index] = now - last
		_gap_end[index] = now - _start_us
	_previous[index] = now


func _first(key: String, now: int) -> void:
	if not _events.has(key):
		_events[key] = (now - _start_us) / 1000.0


func _observe_draw() -> void:
	var now := Time.get_ticks_usec()
	_gap(1, now)
	# The window owns this flag until the movie overlay is hidden. The boot
	# node's own "played once" flag persists and cannot indicate visibility.
	var covered := root.has_meta(MAKER)
	if covered:
		_first("maker", now)
		var maker := root.get_meta(MAKER) as Node
		if is_instance_valid(maker):
			var entered: Variant = maker.get(&"_entered")
			if entered is int and entered >= 0:
				_first("maker_enter", now)
	elif _events.has("maker"):
		_first("maker_release", now)
	var art := root.get_node_or_null(^"FormalTitleStartup/Title/Artwork") as CanvasItem
	var shown := art != null and art.is_visible_in_tree()
	if shown and _menu_us == 0:
		_menu_us = now
		_menu_frame = Engine.get_frames_drawn()
		_menu_covered = covered
	if current_scene != null and current_scene.name == &"FormalPlayer":
		_first("player", now)
		art = current_scene.get_node_or_null(^"Title/Artwork") as CanvasItem
		var title_visible := art != null and art.is_visible_in_tree()
		shown = shown or title_visible
		if current_scene.get(&"_title_data_initialized") == true:
			_first("initialized", now)
			if _ready_us == 0 and current_scene.get(&"_available") == true and title_visible:
				_ready_us = now
				_ready_frame = Engine.get_frames_drawn()
				_ready_covered = covered
	if shown and not covered and _uncovered_us == 0:
		_uncovered_us = now


func _run() -> void:
	if OS.get_environment("WINGLESS_WINDOW_BENCH") != "1" or DisplayServer.get_name() == "headless" \
			or OS.low_processor_usage_mode or FileAccess.file_exists("user://settings.cfg"):
		printerr("Expected a fresh windowed profile from bench_window.py")
		quit(3)
		return
	var preferences := ConfigFile.new()
	preferences.set_value("display", "windowed_size", Vector2i(800, 600))
	preferences.set_value("display", "fullscreen", false)
	if preferences.save("user://settings.cfg") != OK:
		quit(4)
		return
	# Match ports/start.gd on Linux. The Windows launcher already loads it.
	var boot := root.get_node_or_null("WinglessBoot")
	if boot == null:
		boot = load("res://fast/boot.gd").new()
		boot.name = "WinglessBoot"
		root.add_child(boot)
	if root.has_meta(MAKER) or boot.has_meta(MAKER):
		quit(5)
		return
	var intro := not "--without-intro" in OS.get_cmdline_user_args()
	if not intro:
		boot.set_meta(MAKER, true)
	RenderingServer.frame_post_draw.connect(_observe_draw)
	_start_us = Time.get_ticks_usec()
	if change_scene_to_file(ProjectSettings.get_setting("application/run/main_scene")) != OK:
		RenderingServer.frame_post_draw.disconnect(_observe_draw)
		quit(6)
		return
	while (_ready_us == 0 or _uncovered_us == 0) and Time.get_ticks_usec() - _start_us < TIMEOUT_US:
		await process_frame
		_gap(0, Time.get_ticks_usec())
	# A live post-draw listener prevents the static title from entering idle.
	RenderingServer.frame_post_draw.disconnect(_observe_draw)
	if _uncovered_us == 0 or _ready_us == 0 or _menu_us == 0 or _menu_frame >= _ready_frame \
			or intro != _events.has("maker") or intro != _menu_covered \
			or (intro and (not _events.has("maker_enter") or not _events.has("maker_release"))):
		printerr("Missing title samples or mismatched opening movie")
		quit(7)
		return
	var player := current_scene
	var settle := maxi(_uncovered_us, _ready_us)
	while Time.get_ticks_usec() - settle < SETTLE_US:
		await process_frame
	root.window_input.connect(_record_input)
	root.size_changed.connect(_record_resize)
	var begin := Time.get_ticks_usec()
	var first := await _sample()
	var second := await _sample()
	root.window_input.disconnect(_record_input)
	root.size_changed.disconnect(_record_resize)
	if not is_instance_valid(player) or player != current_scene:
		quit(8)
		return
	var art := player.get_node_or_null(^"Title/Artwork") as CanvasItem
	var bridge := player.get(&"_motion_bridge") as Object
	var available: bool = not root.has_meta(MAKER) and player.get(&"_available") \
			and art != null and art.is_visible_in_tree() and is_instance_valid(bridge) and bridge.get(&"_title_id") == ""
	print("WINDOW_BENCH ", JSON.stringify({
		"menu_ms": (_menu_us - _start_us) / 1000.0, "ready_ms": (_ready_us - _start_us) / 1000.0,
		"frames_between": _ready_frame - _menu_frame, "uncovered_ms": (_uncovered_us - _start_us) / 1000.0,
		"maker_seen": _events.has("maker"), "menu_covered": _menu_covered, "ready_covered": _ready_covered,
		"maker_enter_ms": _events.get("maker_enter"), "maker_release_ms": _events.get("maker_release"),
		"trace_ms": _events, "max_frame_gap_ms": _longest[0] / 1000.0, "frame_gap_end_ms": _gap_end[0] / 1000.0,
		"max_draw_gap_ms": _longest[1] / 1000.0, "draw_gap_end_ms": _gap_end[1] / 1000.0,
		"settle_ms": (begin - settle) / 1000.0, "idle_ms": first.ms, "draws": first.draws, "low": first.low,
		"next_ms": second.ms, "next_draws": second.draws, "next_low": second.low,
		"inputs": _inputs, "resizes": _resizes, "width": root.size.x, "height": root.size.y,
		"cap": Engine.max_fps, "static": available, "driver": DisplayServer.get_name(),
		"renderer": RenderingServer.get_video_adapter_name()
	}))
	player.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
	player.queue_free()
	for i in 12:
		await process_frame
	quit(0 if available and not OS.low_processor_usage_mode else 1)


func _record_input(_event: InputEvent) -> void:
	_inputs += 1


func _record_resize() -> void:
	_resizes += 1


func _sample() -> Dictionary:
	var begin := Time.get_ticks_usec()
	var draws := Engine.get_frames_drawn()
	var low := 0
	for i in SAMPLE_FRAMES:
		await process_frame
		if OS.low_processor_usage_mode:
			low += 1
	return {"ms": (Time.get_ticks_usec() - begin) / 1000.0, "draws": Engine.get_frames_drawn() - draws, "low": low}
