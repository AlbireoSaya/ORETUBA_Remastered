extends RefCounted
## Runtime assembly of an approved, native-size base and its local patches.
## Pixels with alpha zero also replace the old RGBA; these are not decals.

const IO := preload("res://motion/asset_io.gd")


static func _pair(value: Variant) -> Vector2i:
	if not value is Array or value.size() != 2:
		return Vector2i(-1, -1)
	for n in value:
		if not (n is float or n is int) or not is_finite(n) or n != int(n) or n < 0:
			return Vector2i(-1, -1)
	return Vector2i(value[0], value[1])


static func compose(row: Dictionary) -> Image:
	var parts: Array = row.get("parts", [])
	var native := _pair(row.get("size"))
	if not row.get("eligible", false) or parts.size() < 2 or native.x <= 0 or native.y <= 0:
		return null
	var canvas: Image
	for i in parts.size():
		var part: Dictionary = parts[i]
		var op := "base" if i == 0 else "replace"
		if part.get("op") != op or part.get("eligible") != true or part.has("src"):
			return null
		var offset := _pair(part.get("offset"))
		var extent := _pair(part.get("size"))
		if extent.x <= 0 or extent.y <= 0 or offset.x < 0 or offset.y < 0 \
				or offset.x + extent.x > native.x or offset.y + extent.y > native.y:
			return null
		if i == 0 and (offset != Vector2i.ZERO or extent != native):
			return null
		# The package loader returns a new, decoded CPU image for this use.
		var image: Image = IO.image(part)
		if not image or image.is_empty() or image.get_size() != extent:
			return null
		if image.get_format() != Image.FORMAT_RGBA8:
			image.convert(Image.FORMAT_RGBA8)
		if i == 0:
			canvas = image
		else:
			canvas.blit_rect(image, Rect2i(Vector2i.ZERO, extent), offset)
	return canvas
