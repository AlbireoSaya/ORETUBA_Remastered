# External SceneTree. Never copied into res:// or the Windows package.
extends SceneTree

var main: Node
var out := OS.get_environment("ASUKA_OUTPUT").replace("\\", "/")
var test := OS.get_environment("ASUKA_CASE")
var count := int(OS.get_environment("ASUKA_FRAMES"))
var records: Dictionary = {}
var errors: Array[String] = []
var details: Dictionary = {}
var summer := false
var prefix := ""

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	if out.is_empty() or test.is_empty():
		quit(2)
		return
	var profile := OS.get_user_data_dir().replace("\\", "/")
	details = {"user_dir": profile, "renderer": RenderingServer.get_video_adapter_name(), "mode": test}
	if not profile.to_lower().begins_with(out.to_lower() + "/roaming/"):
		push_error("Profile is not isolated: " + profile)
		quit(3)
		return
	root.size = Vector2i(1440, 1080)
	await _frames(3)
	if root.get_texture().get_size() != Vector2(1440,1080):
		push_error("Wrong private viewport: " + str(root.get_texture().get_size()))
		quit(5)
		return
	var packed = load("res://main.tscn")
	main = packed.instantiate()
	root.add_child(main)
	current_scene = main
	await _frames(5)
	if not main.has_method("probe_pose") or not main.has_method("probe_state"):
		push_error("Missing director methods")
		quit(4)
		return
	match test:
		"movie", "replay":
			await _movie()
		"greeting", "hover":
			await _interrupts()
		"perf":
			await _performance()
		"play":
			await _controls()
		"menu":
			await _menu()
		"panel":
			await _panel()
		"blink":
			await _blink()
		"pose":
			await _summer_pose()
		"gallery":
			for season in [false, true]:
				summer = season
				prefix = "summer-" if summer else "winter-"
				await _gallery()
	var fp := FileAccess.open(out + "/probe.json", FileAccess.WRITE)
	fp.store_string(JSON.stringify({"details": details, "records": records, "errors": errors}, "\t"))
	fp.close()
	quit(0 if errors.is_empty() else 1)

func _frames(n: int) -> void:
	for i in n:
		await RenderingServer.frame_post_draw

func _key(code: int) -> void:
	for down in [true, false]:
		var event := InputEventKey.new()
		event.keycode = code
		event.physical_keycode = code
		event.pressed = down
		Input.parse_input_event(event)
		await _frames(1)

func _record(label: String, eye := false) -> void:
	label = prefix + label
	var im := root.get_texture().get_image()
	if im.get_size() != Vector2i(1440, 1080):
		errors.append("Wrong resolution " + str(im.get_size()))
	if im.save_png(out + "/" + label + ".png") != OK:
		errors.append("Could not save " + label)
	if eye:
		var area := Rect2i(263, 113, 277, 230) if summer else Rect2i(783, 253, 402, 306)
		if im.get_region(area).save_png(out + "/" + label + "-eyes.png") != OK:
			errors.append("Could not save eye crop " + label)
	records[label] = main.probe_state()

func _pose(label: String, overrides: Dictionary, eye := false, wait := 3) -> void:
	var p := {"t": 4.0, "dt": 0.0, "blink": 0.0, "gaze": Vector2.ZERO, "head": Vector2.ZERO,
		"smile": 0.0, "breath": 0.0, "exhale": 0.0, "wind": 0.0, "hair": 0.0, "scarf": 0.0,
		"snow": 0.0, "mist": 0.0, "title": false, "original": false, "panel": false, "wire": false}
	p["summer"] = summer
	p["joy"] = 0.0
	for field in ["neck_breath", "hand_breath", "lean", "reaction"]:
		p[field] = 0.0
	p.merge(overrides, true)
	main.probe_pose(p)
	await _frames(wait)
	_record(label, eye)

func _at(label: String, t: float, title := false) -> void:
	main.probe_pose({"summer": summer, "t": t, "title": title, "original": false})
	await _frames(4)
	_record(label)

func _gallery() -> void:
	await _at("title", 2.07 if summer else 1.72, true)
	await _pose("original", {"original": true})
	await _pose("neutral", {})
	await _at("natural", 4.0)
	await _at("breeze", 3.12)
	await _at("joy" if summer else "breath", 5.15 if summer else 1.70)
	await _at("blink", 0.955 if summer else 0.90)
	await _at("reopen", 1.075)
	await _at("later", 10.30)

func _summer_pose() -> void:
	summer = true
	prefix = "summer-"
	await _pose("neutral", {})
	for dir in [-1.0, 1.0]:
		await _pose("inhale" if dir > 0 else "exhale", {"breath": dir, "neck_breath": dir, "hand_breath": dir})
	await _pose("greeting", {"reaction": 1.0, "joy": 1.0, "lean": 1.0, "breath": 1.0, "neck_breath": 1.0, "hand_breath": 1.0})
	await _at("at-090", 0.90)
	await _at("at-370", 3.70)
	await _at("at-510", 5.10)
	await _at("before", 4.62)
	await _at("joy", 5.15)
	await _at("after", 5.91)
	await _at("title", 2.07, true)

func _blink() -> void:
	# Normal input, no pose override; record natural and hand-triggered blink values.
	for i in 390:
		if i == 97:
			await _key(KEY_B)
		if i == 163:
			await _key(KEY_F4)
			await _key(KEY_B)
			_record("manual-frozen")
			await _key(KEY_PERIOD)
			_record("single-step")
			await _key(KEY_F4)
		await _frames(1)
		records[str(i)] = main.probe_state()
	for ticks in [800, 865, 926, 955, 982, 1060, 1140, 1220]:
		var label := "eyelid-%04d" % ticks
		main.probe_pose({"summer":true, "t":ticks/1000.0, "title":false})
		await _frames(4)
		var area := Rect2i(263, 113, 277, 230)
		if root.get_texture().get_image().get_region(area).save_png(out + "/" + label + ".png") != OK:
			errors.append("Could not save " + label)
		records[label] = main.probe_state()

func _pointer(point: Vector2, state: int = -1) -> void:
	if state < 0:
		var move := InputEventMouseMotion.new()
		move.position = point
		move.global_position = point
		Input.parse_input_event(move)
	else:
		var press := InputEventMouseButton.new()
		press.button_index = MOUSE_BUTTON_LEFT
		press.pressed = bool(state)
		press.position = point
		press.global_position = point
		Input.parse_input_event(press)
	await _frames(12)

func _menu() -> void:
	await _frames(19)
	_record("summer-title")
	var pos := Vector2(1305, 662)
	await _pointer(pos)
	_record("hover")
	await _pointer(pos, 1)
	_record("pressed")
	await _pointer(pos, 0)
	_record("released")
	if int(main.probe_state().notice) >= 0:
		await _key(KEY_ESCAPE)
		await _frames(12)
	_record("restored")
	await _pointer(Vector2(980, 572))
	await _key(KEY_UP)
	await _key(KEY_2)
	await _frames(40)
	_record("winter-title")

func _click(x: int, y: int) -> void:
	await _pointer(Vector2(x, y))
	await _pointer(Vector2(x, y), 1)
	await _pointer(Vector2(x, y), 0)

func _panel() -> void:
	await _key(KEY_F1)
	await _frames(28)
	_record("summer-panel")
	await _click(1240, 354)
	_record("slider")
	await _click(1263, 136)
	await _frames(30)
	_record("winter-panel")
	await _click(134, 354)
	_record("toggle")
	await _click(370, 202)
	await _click(134, 900)
	_record("blink")
	await _click(306, 900)
	_record("gust")
	await _click(478, 900)
	_record("greeting")
	await _click(306, 974)
	_record("reset")
	await _click(178, 136)
	await _frames(32)
	_record("back-to-summer")

func _controls() -> void:
	_record("title")
	for row in [[KEY_F1, "panel"], [KEY_ESCAPE, "dismiss"], [KEY_F2, "original"],
			[KEY_F2, "animated"], [KEY_F3, "mesh"], [KEY_F3, "clean"], [KEY_F4, "paused"]]:
		await _key(row[0])
		await _frames(12)
		_record(row[1])
	await _frames(32)
	_record("still")
	await _key(KEY_PERIOD)
	await _frames(4)
	_record("step")
	for row in [[KEY_H, "hidden"], [KEY_F2, "bare-original"], [KEY_2, "winter-compare"],
			[KEY_F2, "winter-bare"], [KEY_H, "winter-paused"], [KEY_F4, "resumed"], [KEY_1, "summer-resumed"],
			[KEY_DOWN, "next"], [KEY_ENTER, "notice"], [KEY_ESCAPE, "dismiss-notice"]]:
		await _key(row[0])
		await _frames(38 if row[0] in [KEY_1, KEY_2] else 15)
		_record(row[1])
	await _key(KEY_TAB)
	await _frames(40)
	_record("tab-winter")
	await _key(KEY_TAB)
	await _frames(40)
	for i in 6:
		await _click(1305, 595 + i * 67)
		records["choice%d" % i] = main.probe_state()
		await _key(KEY_ESCAPE)
		await _frames(5)
	await _pointer(Vector2(1050, 415))
	await _key(KEY_ESCAPE)
	await _frames(6)
	_record("confirm-exit")
	await _key(KEY_ESCAPE)
	await _frames(4)
	records["cancel-exit"] = main.probe_state()

func _performance() -> void:
	for season in ["summer", "winter"]:
		if season == "winter":
			await _key(KEY_2)
		await _perf_scene(season)

func _perf_scene(season: String) -> void:
	await _frames(90)
	var frame_us := PackedInt64Array()
	var start := Time.get_ticks_usec()
	var prev := start
	for i in count:
		await _frames(1)
		var now := Time.get_ticks_usec()
		frame_us.append(now - prev)
		prev = now
		if i % 60 == 0:
			records[season + str(i)] = main.probe_state()
	details[season] = {"elapsed_us": prev - start, "frame_us": frame_us,
		"fps": 1e6 * count / (prev - start),
		"draw_calls": Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
		"video_mem": Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)}

func _interrupts() -> void:
	var hover := test == "hover"
	var release := 0
	var limit := 10.68 if hover else 7.36
	var index := 0
	while float(main.probe_state().t) < limit:
		var p: Dictionary = main.probe_state()
		var tick := roundi(float(p.t) * 60.0)
		var key := 0
		if hover and tick == 469:
			var move := InputEventMouseMotion.new()
			move.position = Vector2(1305, 662)
			move.global_position = move.position
			Input.parse_input_event(move)
		elif not hover:
			match tick:
				57, 189: key = KEY_R
				180, 396, 405: key = KEY_B
		if key != 0 or release != 0:
			var event := InputEventKey.new()
			event.keycode = key if key != 0 else release
			event.physical_keycode = event.keycode
			event.pressed = key != 0
			Input.parse_input_event(event)
			release = key
		await _frames(1)
		var state: Dictionary = main.probe_state()
		if (hover and tick >= 566) or (not hover and (tick < 108 or (tick > 178 and tick < 245) or tick > 393)):
			state["input_tick"] = tick
			state["input_key"] = key
			state["greeting_at"] = main.motion.get("_greeting_at")
			records[str(tick + 1)] = state
			if (hover and tick in [582,583,584]) or (not hover and tick in [56,57,188,189,404,405]):
				var im := root.get_texture().get_image()
				im.get_region(Rect2i(263,113,277,230)).save_png(out + "/eyes-%03d.png" % (tick+1))
		index += 1
		if index > 750:
			errors.append("Clock stalled")
			break

func _movie() -> void:
	var release_code := 0
	details["different_frames"] = []
	for i in count:
		var code := 0
		match i:
			139: code = KEY_H
			676: code = KEY_H
		if code != 0 or release_code != 0:
			var key := InputEventKey.new()
			key.keycode = code if code != 0 else release_code
			key.physical_keycode = key.keycode
			key.pressed = code != 0
			Input.parse_input_event(key)
			release_code = code
		await _frames(1)
		var im := root.get_texture().get_image()
		if test == "replay":
			var src := OS.get_environment("ASUKA_FIRST_FRAMES") + "/frame%04d.jpg" % i
			if im.save_jpg_to_buffer(0.99) != FileAccess.get_file_as_bytes(src):
				details["different_frames"].append(i)
		elif im.save_jpg(out + "/frames/frame%04d.jpg" % i, 0.99) != OK:
			errors.append("Frame %d" % i)
			break
		records[i] = main.probe_state()
