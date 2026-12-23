extends RefCounted
const Bitmap:=preload("res://fast/filters.gd")
## The original op38 applies a nondestructive page-local box blur to a bound image.

const RADII := [2, 4, 8, 16]
const KEY := "filter38"
const BYTE_LOW := 0xff
const BYTE_HIGH := 0xff0000
const LANE := 0xffffffff

var _sources: Array[Texture2D] = [null, null]
var _images: Array[Texture2D] = [null, null]
var _settings: Array[Vector3i] = [Vector3i.ZERO, Vector3i.ZERO]


func apply(stage, pc: int, values: Array) -> Dictionary:
	if values.size() != 2 or values[0] not in RADII or values[1] != 1:
		return stage._fail(pc, "ota_original_background_blur_recipe_unbound")
	var index: int = stage._page(values[1])
	var page: Dictionary = stage._pages[index]
	var background: TextureRect = stage._backgrounds[index]
	page.erase("pan")
	if page.effects.has(KEY) or background.texture == null or _has_bands(page.effects):
		stage._draw(index)
		return stage._ok(pc, "retained").merged({"page": index})
	page.effects[KEY] = int(values[0])
	stage._draw(index)
	if _images[index] == null:
		page.effects.erase(KEY)
		stage._draw(index)
		return stage._fail(pc, "ota_original_background_blur_bitmap_unavailable")
	return stage._ok(pc, "applied").merged({"page": index, "radius": values[0]})


func paint(background: TextureRect, page: Dictionary, index: int) -> bool:
	var radius := int(page.effects.get(KEY, 0))
	var source := background.texture
	if source == null or radius not in RADII:
		_invalidate(index)
		return false
	var image_size := Vector2i(source.get_size())
	var native: Variant = page.background.get("geometry", {}).get("native_size")
	if native is Array and native.size() == 2 and not page.has("background_work"):
		image_size = Vector2i(native[0], native[1])
	var setting := Vector3i(image_size.x, image_size.y, radius)
	if _sources[index] != source or _settings[index] != setting:
		_invalidate(index)
		var image := Bitmap.Art.pixels(source)
		if image == null or image.is_empty():
			return false
		if image.is_compressed() and image.decompress() != OK:
			return false
		if image_size != image.get_size():
			image.resize(image_size.x, image_size.y, Image.INTERPOLATE_NEAREST)
		_images[index] = ImageTexture.create_from_image(blur(image, radius))
		_sources[index] = source
		_settings[index] = setting
	background.texture = _images[index]
	return true


func _invalidate(index: int) -> void:
	_sources[index] = null
	_images[index] = null
	_settings[index] = Vector3i.ZERO


static func _has_bands(effects: Dictionary) -> bool:
	if effects.get("grey_bars", false):
		return true
	for filter_pass: Array in effects.get("filter37", {}).get("passes", []):
		if filter_pass[3] == 1:
			return true
	return false


static func blur(image: Image, radius: int) -> Image:
	var source := image.duplicate() as Image
	source.convert(Image.FORMAT_RGBA8)
	var accelerated:=Bitmap.render(source,7,radius)
	if accelerated!=null:return accelerated
	var width := source.get_width()
	var height := source.get_height()
	var bytes := source.get_data()
	var result := PackedByteArray()
	result.resize(bytes.size())
	# Two 32-bit lanes per column keep all four channel sums exact without carry.
	var rb := PackedInt64Array()
	var ga := PackedInt64Array()
	rb.resize(width)
	ga.resize(width)
	var counts := PackedInt32Array()
	counts.resize(width)
	for x in width:
		counts[x] = mini(width, x + radius + 1) - maxi(0, x - radius)
	for y in mini(radius + 1, height):
		_update_columns(bytes, width, y, rb, ga, 1)
	var reciprocal := PackedInt32Array()
	var half := PackedInt32Array()
	var span := radius * 2 + 1
	reciprocal.resize(span * span + 1)
	half.resize(span * span + 1)
	@warning_ignore("integer_division")
	for pixels in range(1, reciprocal.size()):
		reciprocal[pixels] = 65536 / pixels
		half[pixels] = pixels / 2

	for y in height:
		var row_count := mini(height, y + radius + 1) - maxi(0, y - radius)
		var sum_rb: int = 0
		var sum_ga: int = 0
		for x in mini(radius + 1, width):
			sum_rb += rb[x]
			sum_ga += ga[x]
		var pixel := y * width * 4
		for x in width:
			var samples: int = counts[x] * row_count
			var middle: int = half[samples]
			var r: int = (sum_rb & LANE) + middle
			var g: int = (sum_ga & LANE) + middle
			var b: int = (sum_rb >> 32) + middle
			var a: int = (sum_ga >> 32) + middle
			# Original small kernels use the low fixed reciprocal and floor;
			# large kernels perform an exact integer division after adding half.
			if radius <= 4:
				var factor: int = reciprocal[samples]
				r = (r * factor) >> 16
				g = (g * factor) >> 16
				b = (b * factor) >> 16
				a = (a * factor) >> 16
			else:
				@warning_ignore("integer_division")
				r /= samples
				@warning_ignore("integer_division")
				g /= samples
				@warning_ignore("integer_division")
				b /= samples
				@warning_ignore("integer_division")
				a /= samples
			result.encode_u32(pixel, r | (g << 8) | (b << 16) | (a << 24))
			pixel += 4
			if x + radius + 1 < width:
				sum_rb += rb[x + radius + 1]
				sum_ga += ga[x + radius + 1]
			if x >= radius:
				sum_rb -= rb[x - radius]
				sum_ga -= ga[x - radius]
		if y + radius + 1 < height:
			_update_columns(bytes, width, y + radius + 1, rb, ga, 1)
		if y >= radius:
			_update_columns(bytes, width, y - radius, rb, ga, -1)
	return Image.create_from_data(width, height, false, Image.FORMAT_RGBA8, result)


static func _update_columns(bytes: PackedByteArray, width: int, row: int,
		rb: PackedInt64Array, ga: PackedInt64Array, direction: int) -> void:
	var pixel := row * width * 4
	for x in width:
		var rgba := bytes.decode_u32(pixel)
		var shifted := rgba >> 8
		rb[x] += direction * ((rgba & BYTE_LOW) | ((rgba & BYTE_HIGH) << 16))
		ga[x] += direction * ((shifted & BYTE_LOW) | ((shifted & BYTE_HIGH) << 16))
		pixel += 4
