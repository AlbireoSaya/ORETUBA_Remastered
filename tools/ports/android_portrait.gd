extends Texture2D
## A full-resolution CPU image with lazily uploaded, overlapping GPU tiles.
## The mesh/shader path needs a single sampler. Only that path resamples.
const Limit := preload("res://ports/android_texture_limit.gd")
var _source: Image
var _edge: int
var _tiles := {}
var _single: ImageTexture


static func oversized(image: Image) -> bool:
	return image.get_height() > Limit.edge or image.get_width() > Limit.edge


static func upload(image: Image) -> Texture2D:
	if not oversized(image):
		return ImageTexture.create_from_image(image)
	var portrait := new()
	portrait._source = _copy(image)
	portrait._edge = Limit.edge
	portrait.set_meta(LARGE, true)
	return portrait


static func _copy(image: Image) -> Image:
	# Return independent Image objects. Packed pixels are copy-on-write.
	return Image.create_from_data(image.get_width(), image.get_height(),
			image.has_mipmaps(), image.get_format(), image.get_data())


func _get_image() -> Image:
	return _copy(_source)


func _get_width() -> int:
	return _source.get_width()


func _get_height() -> int:
	return _source.get_height()


func _get_format() -> Image.Format:
	return _source.get_format()


func _has_alpha() -> bool:
	return _source.get_format() in [Image.FORMAT_RGBA8, Image.FORMAT_LA8]


func _is_pixel_opaque(x: int, y: int) -> bool:
	return _source.get_pixel(clampi(x, 0, get_width()-1), clampi(y, 0, get_height()-1)).a > 0.1


func _sampler() -> ImageTexture:
	if _single == null:
		var image := _get_image()
		var logical := image.get_size()
		image.resize(mini(logical.x, _edge), mini(logical.y, _edge), Image.INTERPOLATE_BILINEAR)
		_single = ImageTexture.create_from_image(image)
		# GLES3 normalizes canvas source rects against this logical extent.
		# Other consumers use normalized UVs. Never read this RID for CPU use.
		_single.set_size_override(logical)
	return _single


func _get_rid() -> RID:
	return _sampler().get_rid()


func _draw(item: RID, pos: Vector2, tint: Color, transpose: bool) -> void:
	_draw_rect(item, Rect2(pos, get_size()), false, tint, transpose)


func _draw_rect(item: RID, rect: Rect2, tile: bool, tint: Color, transpose: bool) -> void:
	if tile:
		_sampler().draw_rect(item, rect, tile, tint, transpose)
		return
	_draw_rect_region(item, rect, Rect2(Vector2.ZERO, get_size()), tint, transpose, false)


func _draw_rect_region(item: RID, dst: Rect2, src: Rect2, tint: Color, transpose: bool, clip_uv: bool) -> void:
	var full := Rect2(Vector2.ZERO, get_size())
	if transpose or not dst.has_area() or not src.has_area() or not full.encloses(src):
		_sampler().draw_rect_region(item, dst, src, tint, transpose, clip_uv)
		return
	var step := _edge - 2
	var scale := dst.size / src.size
	for y in range(0, get_height(), step):
		for x in range(0, get_width(), step):
			var core := Rect2(x, y, step, step)
			var visible := core.intersection(src)
			if not visible.has_area():
				continue
			# Include adjacent samples for linear filtering on both sides.
			var padded := core.grow(1.0).intersection(full)
			var key := Vector2i(x, y)
			if not _tiles.has(key):
				_tiles[key] = ImageTexture.create_from_image(_source.get_region(Rect2i(padded)))
			var texture: ImageTexture = _tiles[key]
			var lo := visible.position
			var hi := visible.end
			if clip_uv and src != full:
				# Apply Godot's half-texel clamp only on the original crop.
				# At the interior joins, clip_uv would discard the gutter.
				var first := src.position + Vector2(0.5, 0.5)
				var last := (src.end - Vector2(0.5, 0.5)).max(first)
				var xcuts := [lo.x, clampf(first.x, lo.x, hi.x), clampf(last.x, lo.x, hi.x), hi.x]
				var ycuts := [lo.y, clampf(first.y, lo.y, hi.y), clampf(last.y, lo.y, hi.y), hi.y]
				for j in 3:
					for i in 3:
						var a := Vector2(xcuts[i], ycuts[j])
						var b := Vector2(xcuts[i+1], ycuts[j+1])
						if a.x < b.x and a.y < b.y:
							_emit(item, texture, a, b, a.clamp(first, last), b.clamp(first, last),
									padded.position, src.position, dst.position, scale, tint)
			else:
				_emit(item, texture, lo, hi, lo, hi, padded.position, src.position, dst.position, scale, tint)


static func _emit(item: RID, texture: ImageTexture, a: Vector2, b: Vector2, uv0: Vector2,
		uv1: Vector2, origin: Vector2, src: Vector2, dst: Vector2, scale: Vector2, tint: Color) -> void:
	var start := dst + (a - src) * scale
	var finish := dst + (b - src) * scale
	texture.draw_rect_region(item, Rect2(start, finish-start), Rect2(uv0-origin, uv1-uv0), tint, false, false)


# Do not let derived tone caches keep an extra full image, its tiles and
# its optional sampler alive after the stage releases them.
const LARGE := &"_android_large_portrait"


static func large(texture: Texture2D) -> bool:
	while texture is AtlasTexture:
		texture = texture.atlas
	return texture != null and texture.has_meta(LARGE)


static func entry(texture: Texture2D) -> Variant:
	if large(texture):
		return weakref(texture)
	return texture


static func lookup(table: Dictionary, key: String) -> Texture2D:
	var value: Variant = table.get(key)
	return value.get_ref() if value is WeakRef else value
