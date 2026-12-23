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

# Only for isolated stage checks during assembly, never part of the final survey.
class WinterStage extends Node:
	var stage: Node
	var motion: RefCounted
	var state: Dictionary
	func _ready() -> void:
		stage = load("res://stage.gd").new()
		motion = load("res://motion.gd").new()
		add_child(stage)
		stage.setup(false, load("res://art/asuka.png"))
		probe_pose({"t": 0.4})
	func probe_pose(p: Dictionary) -> void:
		state = motion.sample(p.get("t", 0.4), 0.0, false, false)
		state.merge(p, true)
		state["ready_modules"] = stage.modules
		stage.frame(state, p.get("original", false), false)
	func probe_state() -> Dictionary:
		return state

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
	if test == "basis":
		var picture := Sprite2D.new()
		picture.centered = false
		root.add_child(picture)
		for name in ["summer", "summer_a", "summer_b", "asuka"]:
			picture.texture = load("res://art/" + name + ".png")
			picture.scale = Vector2(1440, 1080) / picture.texture.get_size()
			await _frames(3)
			root.get_texture().get_image().save_png(out + "/" + name + ".png")
		var basis_fp := FileAccess.open(out + "/probe.json", FileAccess.WRITE)
		basis_fp.store_string(JSON.stringify(details, "\t"))
		basis_fp.close()
		quit()
		return
	if test == "stage":
		main = WinterStage.new()
	else:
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
		"movie":
			await _movie()
		"perf":
			await _performance()
		"play":
			await _controls()
		"menu":
			await _menu()
		"panel":
			await _panel()
		"wind":
			summer = true
			prefix = "summer-"
			await _pose("wind-left", {"hair": 1.5, "wind": 1.0, "t": 0.8}, false, 38)
			await _pose("wind-right", {"hair": 1.5, "wind": -1.0, "t": 2.4}, false, 38)
		_:
			_record("startup")
			for season in [true, false]:
				if (season and test in ["stage", "face", "hair"]) or (not season and test == "summer"):
					continue
				summer = season
				prefix = "summer-" if summer else "winter-"
				await _stills()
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
	if label.begins_with("winter-wind-"):
		var vp := main.get_node_or_null("Winter/Painting") as SubViewport
		if vp != null:
			var raw := vp.get_texture().get_image()
			if raw.save_png(out + "/" + label + "-1934.png") != OK:
				errors.append("Could not save full-res " + label)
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
	p.merge(overrides, true)
	main.probe_pose(p)
	await _frames(wait)
	_record(label, eye)

func _stills() -> void:
	main.probe_pose({"summer": summer, "t": 2.07 if summer else 1.72, "title": true, "original": false})
	await _frames(5)
	_record("title")
	await _pose("original", {"original": true})
	await _pose("neutral", {}, true)
	main.probe_pose({"summer": summer, "t": 4.0, "title": false, "original": false})
	await _frames(4)
	_record("natural", true)
	main.probe_pose({"summer": summer, "t": 3.12, "title": false, "original": false})
	await _frames(4)
	_record("breeze")
	if summer:
		main.probe_pose({"summer": true, "t": 11.88, "title": false, "original": false})
		await _frames(4)
		_record("quiet", true)
	main.probe_pose({"summer": summer, "t": 5.15 if summer else 1.70, "title": false, "original": false})
	await _frames(4)
	_record("joy" if summer else "breath", true)
	if test in ["stage", "survey", "face", "summer"]:
		for level in [25, 50, 75, 90, 100]:
			await _pose("blink%03d" % level, {"blink": level * 0.01}, true)
		await _pose("gaze-left", {"gaze": Vector2(-1, 0.3)}, true)
		await _pose("gaze-right", {"gaze": Vector2(1, -0.3)}, true)
		await _pose("smile", {"smile": 1.0}, true)
		await _pose("closed-smile", {"smile": 1.0, "blink": 1.0}, true)
		if summer:
			for level in [25, 50, 75, 100]:
				await _pose("joy%03d" % level, {"joy": level * 0.01}, true)
	if test in ["survey", "hair", "summer"]:
		await _pose("wind-zero", {"hair": 1.0}, false, 38)
		await _pose("wind-left", {"hair": 1.5, "wind": 1.0, "t": 0.8}, false, 38)
		await _pose("wind-right", {"hair": 1.5, "wind": -1.0, "t": 2.4}, false, 38)
		await _pose("wind-regular", {"hair": 1.0, "wind": 0.5}, false, 38)
	if test in ["survey", "pose"]:
		if summer:
			await _pose("ribbon-a", {"t": 0.5, "wind": 1.0, "scarf": 1.5})
			await _pose("ribbon-b", {"t": 1.5, "wind": 1.0, "scarf": 1.5})
		await _pose("inhale", {"breath": 1.0, "scarf": 1.5, "wind": 1.0, "head": Vector2(-1,-1)})
		await _pose("exhale", {"breath": -1.0, "scarf": 1.5, "wind": -1.0, "head": Vector2(1,1)})
		await _pose("diagonal", {"breath": 1.0, "head": Vector2(1,-1)})
		await _pose("mesh", {"wire": true, "hair": 1.0, "scarf": 1.0, "wind": 1.0})
	if test in ["stage", "survey", "air"]:
		await _pose("mist", {"exhale": 1.0, "mist": 1.0, "breath": 0.7, "head": Vector2(1,1)})
		await _pose("snow", {"snow": 1.5, "wind": 1.0})
		await _pose("gust", {"exhale": 1.0, "mist": 1.5, "snow": 1.5, "wind": 1.0,
			"scarf": 1.5, "hair": 1.5, "head": Vector2(-1,1), "breath": -1.0}, false, 38)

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

func _movie() -> void:
	var release_code := 0
	for i in count:
		var code := 0
		match i:
			58: code = KEY_DOWN
			118: code = KEY_H
			191: code = KEY_H
			248: code = KEY_UP
			330: code = KEY_2
			435: code = KEY_H
			546: code = KEY_H
			670: code = KEY_1
		if code != 0 or release_code != 0:
			var key := InputEventKey.new()
			key.keycode = code if code != 0 else release_code
			key.physical_keycode = key.keycode
			key.pressed = code != 0
			Input.parse_input_event(key)
			release_code = code
		await _frames(1)
		var im := root.get_texture().get_image()
		if im.save_jpg(out + "/frames/frame%04d.jpg" % i, 0.982) != OK:
			errors.append("Frame %d" % i)
			break
		records[i] = main.probe_state()
