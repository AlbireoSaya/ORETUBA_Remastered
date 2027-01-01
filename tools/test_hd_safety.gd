extends "test_mirror_render.gd"
## The original first-frame test uses green/black textures. Repeat in 16:9
## including the matte, on overlay changes and returning from a hidden stage.
const HD := preload("res://formal/hd_framing.gd")
var failures := 0


func _run() -> void:
	if DisplayServer.get_name() == "headless":
		printerr("A rendering driver is required")
		quit(2)
		return
	var log := preload("hd_test_log.gd").new()
	OS.add_logger(log)
	root.size = HD.Frame.OUTPUT
	HD.Frame.configure(root,HD.Frame.WIDE)
	root.add_child(stage)
	HD.Frame.fill(stage)
	stage.set_all_ages(true)
	var pixels := Image.create_empty(800,600,false,Image.FORMAT_RGB8)
	pixels.fill(Color.BLACK)
	dark = ImageTexture.create_from_image(pixels)
	pixels.fill(Color.GREEN)
	bright = ImageTexture.create_from_image(pixels)
	await process_frame
	stage._background_data = _entry("bg28b")
	var control := await _flat(bright)
	if control.get_size() != HD.Frame.OUTPUT or control.get_pixel(5,540) != Color.GREEN:
		_fail("unrestricted control frame")
	for code in ["kob09","kob09a","kob09b","kob09c","kob10","kob07","kob08a","kob23a"]:
		stage._background_data = _entry(code)
		var a := await _flat(bright)
		var b := await _flat(dark)
		_sides(a,b,code)
		if code in ["kob07","kob08a","kob23a"]:
			if a.get_data() != b.get_data(): _fail("opaque " + code)
		else:
			for rect: Rect2i in [Rect2i(240,621,1440,459), Rect2i(1117,0,563,1080), Rect2i(786,468,894,612)]:
				if a.get_region(rect).get_data() != b.get_region(rect).get_data(): _fail("mask " + code)
			if a.get_pixel(559,439) != Color.GREEN or b.get_pixel(559,439) != Color.BLACK:
				_fail("safe area " + code)
	stage._background_data = _entry("ec28")
	var owner := Stage.ApproxStageHost.new(stage)
	stage._ot_approx_host = owner
	var overlay: TextureRect = owner.transition.overlay
	overlay.position = Vector2.ZERO
	overlay.size = stage.size
	overlay.show()
	for side in ["old_frame","new_frame"]:
		owner.transition.active = {"old_frame":{}, "new_frame":{}}
		owner.transition.active[side] = {"background":_entry("kob09c")}
		overlay.texture = bright
		var a := await _flat(bright)
		overlay.texture = dark
		var b := await _flat(dark)
		_sides(a,b,side)
		if a.get_pixel(1140,720) == Color.GREEN: _fail("transition " + side)
	owner.transition.active = {}
	overlay.hide()
	stage._background_data = _entry("bg28b")
	if (await _flat(bright)).get_data() != control.get_data():
		_fail("normal page after transition")
	stage.hide()
	stage._background_data = _entry("kob07")
	await _flat(dark)
	stage.show()
	_sides(await _flat(bright),await _flat(dark),"resume")
	stage.free()
	await process_frame
	OS.remove_logger(log)
	print("HD visibility frames=",checks," failures=",failures," errors=",log.failed)
	quit(int(failures != 0 or log.failed))


func _flat(texture: ImageTexture) -> Image:
	stage._background.texture = texture
	stage._layout_background(stage._background,stage._background_data)
	return await _draw_frame(texture)


func _sides(a: Image, b: Image, title: String) -> void:
	for x in [0,1680]:
		var rect := Rect2i(x,0,240,1080)
		if a.get_region(rect).get_data() != b.get_region(rect).get_data():
			_fail(title + " side " + str(x))


func _fail(message: String) -> void:
	failures += 1
	printerr("FAIL ",message)
