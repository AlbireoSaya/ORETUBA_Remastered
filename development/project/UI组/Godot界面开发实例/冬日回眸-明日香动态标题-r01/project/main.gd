extends Node

const Stage := preload("res://stage.gd")
const Motion := preload("res://motion.gd")
const REVEAL_SECONDS := 0.34
const PAGE := Vector2(1440.0, 1080.0)
const SCENE_IDS := [
	"asu21", "asu20", "miy01", "miy05", "hiy10a", "hiy09", "nar25", "nar13",
	"ai_36a", "ai_38", "kob28a", "kob27", "mis76", "mis74a", "tl2_bg1"
]
# Approximate eye line centres in 800 × 600 coordinates. Start on the side
# of the outgoing subject so the incoming face arrives after the old one.
const FOCUS_X := [225, 538, 335, 465, 161, 217, 550, 503, 418, 330, 168, 398, 400, 236, 400]
const GROUP_INDEX := 14

var motion := Motion.new()
# The user's target can lead the displayed scene while its illustration loads.
var scene_index := 0
var summer: bool:
	get:
		return scene_index != 1
var _last_personal := 0
var paused := false
var title := true
var original := false
var panel := false
var wire := false
var focus := 0
var notice := -1

var _summer_stage: Stage
var _winter_stage: Stage
var _active: Stage
var _leaving: Stage
var _loading_index := -1
var _loading_files: Array[String] = []
var _from_right := false
var _menu: Control
var _overlay: Control
var _actor: Control
var _edge: TextureRect
var _reveal_time := 0.0
var _menu_enabled := false
var _last: Dictionary = {}
var _probe: Dictionary = {}
var _refresh := true


func _ready() -> void:
	_fit_window()
	_summer_stage = _add_stage(0)
	_winter_stage = _add_stage(1)
	_active = _summer_stage
	_winter_stage.hide()
	_active.show()
	_make_reveal_edge()
	_menu = _interface("res://menu/menu.gd", "TitleMenu")
	if _menu != null:
		_menu.connect("activated", _on_menu_action)
		_menu.connect("focus_changed", _on_focus)
		_menu.call("setup")
	_overlay = _interface("res://overlay.gd", "Studio")
	if _overlay != null:
		_overlay.call("setup", self)
	_sync()
	_apply(0.0)
	if OS.get_cmdline_user_args().has("--actor-demo"):
		_enter_actor()


func _fit_window() -> void:
	if DisplayServer.get_name() == "headless" or OS.get_cmdline_user_args().has("--sample-size"):
		return
	var win := get_window()
	if win.mode != Window.MODE_WINDOWED or win.is_embedded():
		return
	var work := DisplayServer.screen_get_usable_rect(win.current_screen)
	if work.size.x < 500 or work.size.y < 410:
		return
	var unit := mini(270, floori(minf((work.size.x - 44) / 4.0, (work.size.y - 82) / 3.0)))
	win.min_size = Vector2i(4, 3) * mini(unit, 160)
	win.size = Vector2i(4, 3) * unit
	win.position = work.position + (work.size - win.size) / 2


func _route_file(index: int) -> String:
	return "res://art/routes/" + SCENE_IDS[index] + ".png"


func _queue_illustration(index: int) -> bool:
	var base := _route_file(index)
	if ResourceLoader.load_threaded_request(base, "Texture2D") != OK:
		return false
	_loading_index = index
	_loading_files.append(base)
	if index == GROUP_INDEX:
		return true

	# Look up the same card as eyes.gd. Read the small chart only when a
	# personal route is first requested, never during the initial title.
	var charts := load("res://routes/eyes/traces.gd") as GDScript
	var data: Dictionary = charts.get_script_constant_map()["DATA"]
	var card: Dictionary = data[SCENE_IDS[index]]
	for tag: String in ["open", "shut", "laugh"]:
		if not card.has(tag):
			continue
		var path := "res://art/routes/%s.png" % card[tag]
		if not _loading_files.has(path):
			if ResourceLoader.load_threaded_request(path, "Texture2D") == OK:
				_loading_files.append(path)
			else:
				push_warning("Expression will load during setup: " + path)
	return true


func _collect_illustration() -> Dictionary:
	# Every successful request must be collected exactly once. This includes
	# superseded destinations and an in-flight switch when the game exits.
	var textures := {}
	for path in _loading_files:
		if ResourceLoader.load_threaded_get_status(path) != ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
			textures[path] = ResourceLoader.load_threaded_get(path)
	_loading_files.clear()
	_loading_index = -1
	return textures


func _add_stage(index: int, art: Texture2D = null) -> Stage:
	var id: String = SCENE_IDS[index]
	var file := _route_file(index)
	var label := "Route_" + id
	if index < 2:
		file = "res://art/summer.png" if index == 0 else "res://art/asuka.png"
		label = "Summer" if index == 0 else "Winter"
	if art == null:
		art = load(file) as Texture2D
	if art == null:
		push_error("Missing illustration: " + file)
		return null
	var stage := Stage.new()
	stage.name = label
	stage.scene_index = index
	add_child(stage)
	stage.setup(index != 1, art, id if index >= 2 else "")
	# Keep the two original paintings warm. A route receives its first sample
	# directly from the current timeline, without a spurious frame at t = 0.
	if index < 2:
		stage.frame(motion.sample(0.0, 0.0, index == 0, false), false, false)
	return stage


func _interface(file: String, label: String) -> Control:
	if not ResourceLoader.exists(file):
		push_warning("Missing interface: " + file)
		return null
	var source := load(file) as GDScript
	if source == null or not source.can_instantiate():
		push_error("Invalid interface: " + file)
		return null
	var view: Control = source.new()
	view.name = label
	view.size = PAGE
	add_child(view)
	return view


func _make_reveal_edge() -> void:
	# A narrow translucent glint follows a moving clip. The two full paintings
	# are never alpha blended, and the outgoing face clears before the next one.
	var stops := Gradient.new()
	stops.offsets = PackedFloat32Array([0.0, 0.42, 0.50, 0.58, 1.0])
	stops.colors = PackedColorArray([
		Color("caedff00"), Color("e5f5ff73"), Color("ffffffed"),
		Color("fff3da73"), Color("fff2db00")
	])
	var tex := GradientTexture1D.new()
	tex.gradient = stops
	_edge = TextureRect.new()
	_edge.name = "PageEdge"
	_edge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_edge.texture = tex
	_edge.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_edge.size = Vector2(80.0, PAGE.y)
	_edge.z_index = 2
	_edge.hide()
	add_child(_edge)


func _finish_reveal() -> void:
	if _leaving != null:
		_leaving.park()
		if _leaving.scene_index >= 2:
			_leaving.queue_free()
		_leaving = null
	_active.crop(1.0, false)
	_active.z_index = 0
	_edge.hide()


func _select(index: int, immediate: bool, art: Texture2D = null) -> void:
	if index < 0 or index >= SCENE_IDS.size():
		push_error("Unknown scene index: " + str(index))
		return
	if index == _active.scene_index:
		if immediate:
			_finish_reveal()
		return
	if _leaving != null and index == _leaving.scene_index:
		# Reversing a half-finished wipe should preserve every visible pixel.
		var previous := _active
		_active = _leaving
		_leaving = previous
		_leaving.crop(1.0, false)
		_leaving.z_index = 0
		_active.z_index = 1
		_from_right = not _from_right
		_reveal_time = REVEAL_SECONDS - _reveal_time
		if immediate:
			_finish_reveal()
		else:
			_reveal(0.0)
		_refresh = true
		return
	if index >= 2 and not immediate and art == null:
		# At most one destination in flight, including its own expression art.
		if _loading_index >= 0 or _queue_illustration(index):
			return
	_finish_reveal()
	var next: Stage
	if index == 0:
		next = _summer_stage
	elif index == 1:
		next = _winter_stage
	else:
		next = _add_stage(index, art)
	if next == null:
		if _probe.is_empty():
			scene_index = _active.scene_index
		return
	_leaving = _active
	_active = next
	_active.entered_at = motion.clock
	_from_right = FOCUS_X[index] < FOCUS_X[_leaving.scene_index]
	_active.show()
	_active.z_index = 1
	_reveal_time = 0.0
	if immediate:
		_finish_reveal()
	else:
		_reveal(0.0)
	_refresh = true


func _poll_illustration() -> void:
	var index := _loading_index
	for path in _loading_files:
		if ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			return
	var textures := _collect_illustration()
	if _actor != null or not _probe.is_empty() or scene_index == _active.scene_index:
		return
	if index == scene_index:
		var file := _route_file(index)
		var art := textures.get(file) as Texture2D
		if art == null:
			push_error("Cannot load illustration: " + file)
			scene_index = _active.scene_index
		else:
			# Keep strong references until eyes.setup has taken its own from
			# Godot's resource cache. Stage disposal owns their lifetime after that.
			_select(index, false, art)
	textures.clear()
	_sync()


func _exit_tree() -> void:
	if _loading_index >= 0:
		_collect_illustration()


func _reveal(dt: float) -> void:
	if _leaving == null:
		return
	_reveal_time += minf(dt, 0.065)
	if _reveal_time >= REVEAL_SECONDS:
		_finish_reveal()
		return
	var progress := smoothstep(0.0, REVEAL_SECONDS, _reveal_time)
	_active.crop(progress, _from_right)
	_edge.position.x = PAGE.x * (1.0 - progress if _from_right else progress) - _edge.size.x * 0.5
	_edge.show()


func _sync(immediate: bool = false) -> void:
	var target := scene_index
	if _probe.has("scene_index"):
		target = int(_probe.scene_index)
	elif _probe.has("summer"):
		target = 0 if _probe.summer else 1
	var show_title: bool = _probe.get("title", title)
	var show_panel: bool = _probe.get("panel", panel)
	_select(target, immediate or not _probe.is_empty())
	var current := _active.scene_index
	var now_summer := current != 1
	if _probe.is_empty() and current != GROUP_INDEX:
		_last_personal = current
	if _menu != null:
		_menu.z_index = 3
		if _menu.has_method("set_scene_index"):
			_menu.call("set_scene_index", current)
		elif _menu.has_method("set_summer"):
			_menu.call("set_summer", now_summer)
		if _menu.has_method("set_inspecting"):
			_menu.call("set_inspecting", show_panel)
		_menu.visible = show_title
		_menu_enabled = show_title and not show_panel and notice < 0
		_menu.call("set_enabled", _menu_enabled)
	if _overlay != null:
		_overlay.z_index = 4
		if _overlay.has_method("set_scene_index"):
			_overlay.call("set_scene_index", current)
		_overlay.call("sync", now_summer, show_panel, notice)
	_refresh = true


func _over_continue() -> bool:
	if _menu == null or not _menu_enabled or focus != 1:
		return false
	return not _menu.has_method("is_continue_hovered") or _menu.call("is_continue_hovered")


func _enter_actor() -> void:
	if _actor != null:
		return
	# A separate, short-lived stage keeps the title clock and controls intact.
	var studio := _interface("res://actor/studio.gd", "ActorStudio")
	if studio == null:
		return
	if not studio.call("setup"):
		studio.hide()
		studio.queue_free()
		return
	_actor = studio
	_finish_reveal()
	_active.park()
	_menu_enabled = false
	if _menu != null:
		_menu.call("set_enabled", false)
		_menu.hide()
	if _overlay != null:
		_overlay.call("sync", _active.scene_index != 1, false, -1)


func _leave_actor() -> void:
	_actor.hide()
	_actor.queue_free()
	_actor = null
	_active.show()
	_refresh = true


func _process(delta: float) -> void:
	if _loading_index >= 0:
		_poll_illustration()
	if _actor != null:
		_actor.call("tick", delta)
		return
	_reveal(delta)
	var dt := 0.0
	if _probe.is_empty() and not paused and not original:
		dt = minf(delta, 0.1) * motion.speed
		motion.advance(dt, _over_continue())
	if dt > 0.0 or _refresh:
		_apply(dt, delta)
	elif _menu != null and _menu.visible:
		_last.ui_dt = delta if _probe.is_empty() else 0.0
		_menu.call("apply_frame", _last)
	if _overlay != null and _overlay.visible:
		_overlay.call("update_clock", delta, _last)


func _apply(dt: float, ui_dt: float = 0.0) -> void:
	var time: float = _probe.get("t", motion.clock)
	var current := _active.scene_index
	var p := motion.sample(time, dt, current != 1, wire)
	p.ui_dt = ui_dt if _probe.is_empty() else 0.0
	if current >= 2:
		# Local time is for entrance gestures only. Keeping the shared clock
		# intact preserves the user's speed, pause state and manual cues.
		p.scene_t = time if _probe.has("t") else maxf(0.0, time - _active.entered_at)
		p.amounts = motion.amounts.duplicate()
		p.probe_keys = _probe.keys()
	if current == GROUP_INDEX:
		# Let all four sets of eyes share the slider's continuous phase.
		# Only an actual B cue should synchronise their independent blinks.
		p.blink_phase = time * float(motion.amounts.blink) + motion._blink_bias
		p.manual_blink = motion._summer_lid(time - motion._summer_blink_at)
	for key: String in _probe:
		if key != "summer" and key != "probe_keys" and p.has(key):
			p[key] = _probe[key]
	p.scene_index = current
	p.scene_id = SCENE_IDS[current]
	var reference: bool = _probe.get("original", original)
	_active.frame(p, reference, dt > 0.0 and not paused)
	if _menu != null:
		_menu.call("apply_frame", p)
	_last = p
	_refresh = false


# Test-only snapshot injection. No command line or on-screen control activates
# it. Any omitted motion value is sampled from the very same playback curve.
func probe_pose(values: Dictionary) -> void:
	if values.get("actor", false):
		_enter_actor()
		if _actor != null:
			_actor.call("snapshot", values)
		return
	if _actor != null:
		_leave_actor()
	_probe = values.duplicate()
	_sync(true)
	_finish_reveal()
	_apply(0.0)


func probe_state() -> Dictionary:
	var state := _last.duplicate()
	var modules := _active.modules.duplicate()
	var resident: Array[int] = []
	var retiring: Array[int] = []
	for view in get_children():
		if view is Stage:
			if view.is_queued_for_deletion():
				retiring.append(view.scene_index)
			else:
				resident.append(view.scene_index)
	if _menu != null:
		modules.append("menu")
	state.merge({
		"actor": _actor != null, "actor_state": _actor.call("state") if _actor != null else {},
		"scene_index": _active.scene_index, "scene_id": SCENE_IDS[_active.scene_index],
		"resident_scenes": resident, "retiring_scenes": retiring, "scene_count": SCENE_IDS.size(),
		"title": _probe.get("title", title), "panel": _probe.get("panel", panel),
		"paused": _probe.get("paused", paused), "original": _probe.get("original", original),
		"focus": focus, "notice": notice, "speed": motion.speed,
		"transition": _leaving != null or (_loading_index >= 0 and _probe.is_empty()),
		"loading_index": _loading_index, "target_index": scene_index, "menu_enabled": _menu_enabled,
		"loading_files": _loading_files.duplicate(),
		"ready_modules": modules, "overlay": _overlay != null,
		"amounts": motion.amounts.duplicate(),
	}, true)
	return state


func _on_menu_action(index: int) -> void:
	if not _menu_enabled:
		return
	match index:
		5:
			panel = true
		6:
			get_tree().quit()
			return
		_:
			if _overlay != null:
				notice = index
	_sync()


func _on_focus(index: int) -> void:
	focus = index


func _fullscreen() -> void:
	var win := get_window()
	if win.mode == Window.MODE_FULLSCREEN or win.mode == Window.MODE_EXCLUSIVE_FULLSCREEN:
		win.mode = Window.MODE_WINDOWED
	else:
		win.mode = Window.MODE_FULLSCREEN


func adjust(key: String, value: float) -> void:
	if key == "speed":
		motion.speed = clampf(value, 0.25, 2.0)
	else:
		motion.set_amount(key, clampf(value, 0.0, 2.0 if key == "blink" else 1.5))
	_refresh = true


func action(command: String) -> void:
	if command == "actor":
		if _actor == null:
			_enter_actor()
		else:
			_leave_actor()
			_sync()
		return
	if command.begins_with("scene:"):
		var text := command.trim_prefix("scene:")
		if text.is_valid_int() and int(text) >= 0 and int(text) < SCENE_IDS.size():
			scene_index = int(text)
			_sync()
		return
	match command:
		"summer", "winter":
			scene_index = 0 if command == "summer" else 1
		"toggle_season":
			scene_index = _last_personal if scene_index == GROUP_INDEX else (scene_index ^ 1)
		"previous_scene", "next_scene":
			var offset := 1 if command == "next_scene" else -1
			scene_index = posmod(scene_index + offset, SCENE_IDS.size())
		"panel":
			notice = -1
			panel = not panel
		"original":
			original = not original
		"title":
			title = not title
		"wire":
			wire = not wire
			if wire:
				original = false
		"pause":
			paused = not paused
		"step":
			paused = true
			motion.advance(1.0 / 60.0, _over_continue())
		"blink", "gust", "greeting":
			original = false
			motion.trigger(command, paused)
		"reset":
			motion.reset()
			paused = false
			original = false
			wire = false
			title = true
		"fullscreen":
			_fullscreen()
		"confirm_exit":
			panel = false
			notice = 6
		"close":
			notice = -1
		"quit":
			get_tree().quit()
			return
		"back":
			if notice >= 0:
				notice = -1
			elif panel:
				panel = false
			elif not title:
				title = true
			elif original:
				original = false
			elif wire:
				wire = false
			elif paused:
				paused = false
			elif get_window().mode == Window.MODE_FULLSCREEN:
				_fullscreen()
			elif _overlay != null:
				notice = 6
			else:
				get_tree().quit()
				return
	_sync()


func _input(event: InputEvent) -> void:
	if not event is InputEventKey or not event.pressed or event.echo:
		return
	if event.alt_pressed or event.ctrl_pressed or event.meta_pressed:
		return
	var key: int = event.keycode if event.keycode != KEY_NONE else event.physical_keycode
	if _actor != null:
		get_viewport().set_input_as_handled()
		if key in [KEY_0, KEY_KP_0, KEY_ESCAPE]:
			action("actor")
			return
		if key == KEY_F11:
			_fullscreen()
			return
		if not ((key >= KEY_1 and key <= KEY_9) or (key >= KEY_KP_1 and key <= KEY_KP_9)):
			_actor.call("handle_key", key)
			return
		# Number keys resume the original title and use its existing mapping.
		_leave_actor()
	var command := ""
	match key:
		KEY_0, KEY_KP_0: command = "actor"
		KEY_ESCAPE: command = "back"
		KEY_F1: command = "panel"
		KEY_F2: command = "original"
		KEY_F3: command = "wire"
		KEY_F4: command = "pause"
		KEY_F11: command = "fullscreen"
		KEY_H: command = "title"
		KEY_1, KEY_KP_1: command = "summer"
		KEY_2, KEY_KP_2: command = "winter"
		KEY_3, KEY_KP_3: command = "scene:2"
		KEY_4, KEY_KP_4: command = "scene:4"
		KEY_5, KEY_KP_5: command = "scene:6"
		KEY_6, KEY_KP_6: command = "scene:8"
		KEY_7, KEY_KP_7: command = "scene:10"
		KEY_8, KEY_KP_8: command = "scene:12"
		KEY_9, KEY_KP_9: command = "scene:14"
		KEY_PAGEUP: command = "previous_scene"
		KEY_PAGEDOWN: command = "next_scene"
		KEY_LEFT, KEY_RIGHT:
			if not panel and notice < 0:
				command = "previous_scene" if key == KEY_LEFT else "next_scene"
		KEY_TAB: command = "toggle_season"
		KEY_B: command = "blink"
		KEY_G: command = "gust"
		KEY_R: command = "greeting"
		KEY_PERIOD, KEY_KP_PERIOD: command = "step"
		KEY_ENTER, KEY_KP_ENTER, KEY_SPACE:
			if notice >= 0:
				command = _overlay.call("accept_notice")
	if not command.is_empty():
		get_viewport().set_input_as_handled()
		action(command)
