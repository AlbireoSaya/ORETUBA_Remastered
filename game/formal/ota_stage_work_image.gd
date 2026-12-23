extends RefCounted
const Bitmap:=preload("res://fast/filters.gd")
## Original OTA op40/op41 background work canvas attached to one physical page.

const SIZE := Vector2i(800, 600)
const PIXELS := 800 * 600 * 4
const KEY := "background_work"


static func apply(stage, pc: int, opcode: int, values: Array) -> Dictionary:
	if values.is_empty() or values[0] not in [null, 0, 1] \
			or (opcode == 40 and (values.size() != 2 or values[1] != null)) \
			or (opcode == 41 and values.size() != 1):
		return stage._fail(pc, "ota_original_background_work_arguments")
	var index: int = stage._page(values[0])
	var page: Dictionary = stage._pages[index]
	if opcode == 41:
		var previous: Dictionary = page.get(KEY, {})
		if previous.is_empty():
			return stage._ok(pc, "retained")
		page.erase(KEY)
		page.camera = previous.camera
		page.erase("zoom_crop")
		if previous.has("zoom_crop"):
			page["zoom_crop"] = previous.zoom_crop
		if previous.has("adopted_background_box"):
			page["adopted_background_box"] = previous.adopted_background_box
		stage._draw(index)
		return stage._ok(pc, "restored").merged({"page": index, "camera": page.camera})

	var background: TextureRect = stage._backgrounds[index]
	var work: Dictionary = page.get(KEY, {})
	var image := _capture(background, page, stage._hazes[index], not work.is_empty())
	if image == null:
		return stage._fail(pc, "ota_original_background_work_source_unbound")
	if work.is_empty():
		work = {"camera": page.camera}
		for field: String in ["zoom_crop", "adopted_background_box"]:
			if page.has(field):
				work[field] = page[field]
	work["compressed"] = image.get_data().compress(FileAccess.COMPRESSION_ZSTD)
	page[KEY] = work
	page.camera = Vector2.ZERO
	page.erase("zoom_crop")
	page.erase("adopted_background_box")
	stage._draw(index)
	return stage._ok(pc, "captured").merged({"page": index, "width": SIZE.x,
		"height": SIZE.y, "origin": Vector2.ZERO})


static func paint(background: TextureRect, page: Dictionary) -> bool:
	var work: Dictionary = page.get(KEY, {})
	if work.is_empty():
		return false
	var bytes: PackedByteArray = work.compressed.decompress(PIXELS, FileAccess.COMPRESSION_ZSTD)
	if bytes.size() != PIXELS:
		return false
	background.texture = ImageTexture.create_from_image(Image.create_from_data(
		SIZE.x, SIZE.y, false, Image.FORMAT_RGBA8, bytes))
	background.size = Vector2(SIZE)
	background.position = -page.camera
	background.material = null
	return true


static func _capture(background: TextureRect, page: Dictionary, distortion, recapture: bool) -> Image:
	if background.texture == null:
		return _blank(SIZE, page.color)
	var image: Image = Bitmap.Art.pixels(background.texture)
	if image == null or image.is_empty():
		return null
	if image.is_compressed() and image.decompress() != OK:
		return null
	image.convert(Image.FORMAT_RGBA8)
	var size := image.get_size()
	if not recapture:
		var native: Variant = page.background.get("geometry", {}).get("native_size")
		if native is Array and native.size() == 2:
			size = Vector2i(native[0], native[1])
		if image.get_size() != size:
			image.resize(size.x, size.y, Image.INTERPOLATE_NEAREST)
		var passes: Array = page.effects.get("filter37", {}).get("passes", [])
		if passes.is_empty() and page.effects.get("grey_bars", false):
			passes = [[1, 0, 0, 1]]
		_apply_filters(image, passes)
		if distortion != null:
			image = _sample_distortion(image, distortion.snapshot(), page.color)
	var crop: Rect2 = page.get("zoom_crop", Rect2(page.camera, Vector2(SIZE)))
	if page.has("adopted_background_box"):
		var projected: Rect2 = page.adopted_background_box
		var canvas := _blank(SIZE, page.color)
		image.resize(maxi(1, int(projected.size.x)), maxi(1, int(projected.size.y)), Image.INTERPOLATE_NEAREST)
		canvas.blit_rect(image, Rect2i(Vector2i.ZERO, image.get_size()), Vector2i(projected.position))
		return canvas
	return sample_crop(image, crop, page.color)


static func sample_crop(image: Image, crop: Rect2, fill: Color) -> Image:
	var region := Rect2i(Vector2i(crop.position), Vector2i(crop.size))
	var output := _blank(region.size, fill)
	var source := region.intersection(Rect2i(Vector2i.ZERO, image.get_size()))
	if source.has_area():
		output.blit_rect(image, source, source.position - region.position)
	if output.get_size() != SIZE:
		output.resize(SIZE.x, SIZE.y, Image.INTERPOLATE_NEAREST)
	return output


static func _apply_filters(image: Image, passes: Array) -> void:
	for entry: Array in passes:
		if entry[0] != 0 and not (entry[0] is int and Bitmap.apply(image,entry[0])):
			for y in image.get_height():
				for x in image.get_width():
					var c: Color = image.get_pixel(x, y)
					if entry[0] == 3:
						image.set_pixel(x, y, Color8(255 - c.r8, 255 - c.g8, 255 - c.b8, c.a8))
					else:
						var grey := (c.r8 * 29 + c.g8 * 150 + c.b8 * 77) >> 8
						var r := grey if entry[0] == 1 else mini(255, ((grey * 152) >> 7) + 24)
						var b := grey if entry[0] == 1 else maxi(0, ((grey * 107) >> 7) - 4)
						image.set_pixel(x, y, Color8(r, grey, b, c.a8))
		if entry[1] == 1:
			image.flip_x()
		if entry[2] == 1:
			image.flip_y()
		if entry[3] == 1:
			image.fill_rect(Rect2i(0, 0, 800, 75), Color.BLACK)
			image.fill_rect(Rect2i(0, 525, 800, 75), Color.BLACK)


static func _sample_distortion(source: Image, state: Dictionary, fill: Color) -> Image:
	var data: PackedByteArray = state.get("rows", PackedByteArray())
	var dimensions := source.get_size()
	var stride := 21 * dimensions.y
	if data.size() not in [stride, stride * 2]:
		return source
	var newer := data.size() == stride * 2
	var horizontal: bool = state.get("recipe", {}).get("horizontal", false)
	var accelerated:=Bitmap.render(source,8,int(horizontal),data,fill)
	if accelerated!=null:return accelerated
	var output := source.duplicate() as Image
	for y in dimensions.y:
		for x in dimensions.x:
			var column := 10
			if not horizontal:
				column = x if x < 10 else (x - dimensions.x + 21 if x >= dimensions.x - 10 else 10)
			var index := y * 21 + column
			var shift := (int(data[index * 2]) | (int(data[index * 2 + 1]) << 8)) - 256 if newer else int(data[index]) - 128
			var source_x := x + shift
			var source_y := y if horizontal else y + shift
			var valid := source_x >= 0 and source_x < dimensions.x and source_y >= 0 and source_y < dimensions.y
			output.set_pixel(x, y, source.get_pixel(source_x, source_y) if valid else fill)
	return output


static func _blank(size: Vector2i, fill: Color) -> Image:
	var image := Image.create_empty(size.x, size.y, false, Image.FORMAT_RGBA8)
	image.fill(fill)
	return image
