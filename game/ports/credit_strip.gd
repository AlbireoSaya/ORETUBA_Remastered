extends Texture2D
## NP's credits are drawn by a linear-filtered, stretch-scale TextureRect.
## Keep all source pixels and the original logical geometry. Only the GPU
## uploads are split. The parent moves the same draw list throughout the roll.

const NATIVE := Vector2i(421, 6531)
const ROWS := 2048 - 2

var _pixels := Vector2i.ZERO
var _tiles: Array[ImageTexture] = []


static func matches(size: Vector2i) -> bool:
	return size == NATIVE * 2 or size == NATIVE


func upload(image: Image) -> bool:
	if image == null or not matches(image.get_size()) or not _tiles.is_empty():
		return false
	_pixels = image.get_size()
	for y in range(0, _pixels.y, ROWS):
		# One extra texel on each interior edge supplies the bilinear
		# footprint. Draw only the interior, so alpha never blends twice.
		var start := maxi(0, y - 1)
		var end := mini(_pixels.y, y + ROWS + 1)
		var piece := image.get_region(Rect2i(0, start, _pixels.x, end - start))
		var texture := ImageTexture.create_from_image(piece)
		if texture == null:
			return false
		_tiles.append(texture)
	return true


func _get_width() -> int:
	return _pixels.x


func _get_height() -> int:
	return _pixels.y


func _has_alpha() -> bool:
	return true


func _draw_rect(item: RID, rect: Rect2, _tile: bool, tint: Color, _transpose: bool) -> void:
	var scale_y := rect.size.y / _pixels.y
	var y := 0
	for texture in _tiles:
		var rows := mini(ROWS, _pixels.y - y)
		var source := Rect2(0, 0 if y == 0 else 1, _pixels.x, rows)
		var dest := Rect2(rect.position.x, rect.position.y + y * scale_y, rect.size.x, rows * scale_y)
		# clip_uv would clamp the filter to the interior at each join.
		texture.draw_rect_region(item, dest, source, tint, false, false)
		y += rows
