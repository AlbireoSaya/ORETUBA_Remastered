extends SceneTree
## Run with an actual rendering driver (e.g. Xvfb + gl_compatibility).
## Two flat colors stand in for the source art. Check the first drawn
## frame of every change, including the incoming and outgoing composites.
const Stage := preload("res://formal/presentation_stage.gd")
const Bath := preload("res://formal/ot_bath_rating.gd")
var stage := Stage.new()
var dark: ImageTexture
var bright: ImageTexture
var checks := 0


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	root.content_scale_size = Vector2i.ZERO
	root.size = Vector2i(800, 600)
	root.add_child(stage)
	stage.size = Vector2(800,600)
	var pixels := Image.create_empty(800,600,false,Image.FORMAT_RGB8)
	pixels.fill(Color.BLACK)
	dark = ImageTexture.create_from_image(pixels)
	pixels.fill(Color.GREEN)
	bright = ImageTexture.create_from_image(pixels)
	stage._background.size = stage.size
	stage.set_all_ages(true)
	var ok: bool = await _check()
	print("Mirror render ", "PASS" if ok else "FAIL", " frames=", checks)
	quit(0 if ok else 1)


func _draw_frame(tex: ImageTexture) -> Image:
	stage._background.texture = tex
	await RenderingServer.frame_post_draw
	var frame := root.get_texture().get_image()
	checks += 1
	await process_frame
	return frame


func _entry(stem: String) -> Dictionary:
	return {"asset":{"asset_key":"OT:PIC.LPK/%s.elg" % stem}}


func _check() -> bool:
	stage._background_data = _entry("bg28b")
	var original: Image = await _draw_frame(bright)
	if original == null or original.get_size() != Vector2i(800,600) or original.get_pixel(500,400) != Color.GREEN:
		return false
	for stem: String in ["kob09","kob09a","kob09b","kob09c","kob10"]:
		stage._background_data = _entry(stem)
		var first: Image = await _draw_frame(bright)
		var second: Image = await _draw_frame(dark)
		for rect in [Rect2i(0,345,800,255), Rect2i(487,0,313,600), Rect2i(303,260,497,340)]:
			if first.get_region(rect).get_data() != second.get_region(rect).get_data():
				printerr("Unmasked pixels ", stem, " ", rect)
				return false
		for point in [Vector2i(177,244), Vector2i(330,73)]:
			if first.get_pixelv(point) != Color.GREEN or second.get_pixelv(point) != Color.BLACK:
				return false
	stage.set_all_ages(false)
	if (await _draw_frame(bright)).get_data() != original.get_data():
		return false
	stage.set_all_ages(true)
	if (await _draw_frame(bright)).get_pixel(500,400) == Color.GREEN:
		return false
	stage._background_data = _entry("ec28")
	var host := Stage.ApproxStageHost.new(stage)
	stage._ot_approx_host = host
	var overlay: TextureRect = host.transition.overlay
	overlay.texture = bright
	overlay.show()
	for side: String in ["new_frame","old_frame"]:
		host.transition.active = {"new_frame":{}, "old_frame":{}}
		host.transition.active[side] = {"background":_entry("kob09c")}
		if (await _draw_frame(bright)).get_pixel(500,400) == Color.GREEN:
			return false
	host.transition.active = {}
	overlay.hide()
	if (await _draw_frame(bright)).get_data() != original.get_data():
		return false
	stage._background_data = {"asset":{"files":{"main": "res://media/fe/%s.png" % Bath.PICTURES.kob10[2]}}}
	stage.hide()
	await _draw_frame(bright)
	stage.show()
	if (await _draw_frame(bright)).get_pixel(500,400) == Color.GREEN:
		return false
	for stem: String in ["kob07","kob08a","kob23a"]:
		stage._background_data = _entry(stem)
		var a: Image = await _draw_frame(bright)
		var b: Image = await _draw_frame(dark)
		if a.get_data() != b.get_data():
			return false
	return true
