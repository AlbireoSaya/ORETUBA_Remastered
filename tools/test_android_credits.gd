extends SceneTree
## Synthetic-only test. Use test_android_credits.py to stage the temporary project.
const Credits := preload("res://ports/credit_strip.gd")
const PANEL := Vector2i(128, 112)


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var size := Credits.NATIVE * 2
	var image := Image.create_empty(size.x, size.y, false, Image.FORMAT_RGBA8)
	for y in size.y:
		var color := Color8(y * 53 % 256, y * 157 % 256, y * 131 % 256, 48 + y * 61 % 208)
		image.fill_rect(Rect2i(0, y, size.x, 1), color)
	var strip := Credits.new()
	if strip.upload(null) or not strip.upload(image) or strip.upload(image) or strip.get_size() != Vector2(size):
		push_error("Invalid strip lifecycle")
		quit(1)
		return
	var bytes := 0
	for tile in strip._tiles:
		if tile.get_width() != size.x or tile.get_height() > 2048:
			push_error("Unexpected tile dimensions")
			quit(1)
			return
		bytes += tile.get_width() * tile.get_height() * 4
	if bytes != (size.y + 2 * (strip._tiles.size() - 1)) * size.x * 4:
		push_error("Dropped or duplicated rows")
		quit(1)
		return
	print("PASS ", strip.get_size(), " as ", strip._tiles.size(), " uploads, ", bytes, " RGBA bytes")
	if DisplayServer.get_name() != "headless" and not await _compare(image, strip):
		quit(1)
		return
	quit()


func _panel(x: int) -> TextureRect:
	var clip := Control.new()
	clip.clip_contents = true
	clip.size = PANEL
	clip.position.x = x
	root.add_child(clip)
	var node := TextureRect.new()
	node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	node.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	var canvas := Node2D.new()
	clip.add_child(canvas)
	canvas.add_child(node)
	return node


func _compare(image: Image, strip: Credits) -> bool:
	root.content_scale_size = Vector2i.ZERO
	root.size = Vector2i(2 * PANEL.x, PANEL.y)
	var actual := _panel(0)
	var reference := _panel(PANEL.x)
	actual.texture = strip
	actual.size = strip.get_size() / 2
	var worst := 0.0
	var samples := 0
	for seam in range(Credits.ROWS, image.get_height(), Credits.ROWS):
		# A single unbroken reference window fits even the smallest test GPU.
		var piece := image.get_region(Rect2i(0, seam - 192, 512, 384))
		reference.texture = ImageTexture.create_from_image(piece)
		reference.size = reference.texture.get_size() / 2
		for zoom: float in [0.75, 1.0, 1.25, 1.5, 2.0]:
			actual.get_parent().scale = Vector2.ONE * zoom
			reference.get_parent().scale = Vector2.ONE * zoom
			for offset: float in [0.0, 0.25, 0.5]:
				var center := 56.0 + offset
				actual.get_parent().position.y = center
				reference.get_parent().position.y = center
				actual.position.y = -seam * 0.5
				reference.position.y = -96
				await RenderingServer.frame_post_draw
				var pixels := root.get_texture().get_image()
				var left := pixels.get_region(Rect2i(Vector2i.ZERO, PANEL))
				var right := pixels.get_region(Rect2i(Vector2i(PANEL.x, 0), PANEL))
				if right.get_pixel(8, 20) == right.get_pixel(8, 80) and right.get_pixel(8, 20) == right.get_pixel(8, 50):
					push_error("Empty reference panel")
					return false
				var error: float = left.compute_image_metrics(right, false).max
				if error > 2.0:
					push_error("Join %d zoom %s offset %s max error %s" % [seam, zoom, offset, error])
					return false
				worst = maxf(worst, error)
				samples += 1
	print("PASS ", samples, " GPU comparisons, max channel delta ", worst)
	return true
