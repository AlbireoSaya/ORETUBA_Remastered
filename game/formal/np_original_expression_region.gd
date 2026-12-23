extends Texture2D
## Keeps a face window on the same mixed-resolution sheet as the body.

var sheet: Texture2D
var source_rect: Rect2


func _init(full: Texture2D, region: Rect2) -> void:
	sheet = full
	source_rect = region


func _get_width() -> int:
	return int(source_rect.size.x)


func _get_height() -> int:
	return int(source_rect.size.y)


func _has_alpha() -> bool:
	return true


func _draw(item: RID, position: Vector2, modulate: Color, transpose: bool) -> void:
	_draw_rect(item, Rect2(position, source_rect.size), false, modulate, transpose)


func _draw_rect(item: RID, target: Rect2, tile: bool, modulate: Color, transpose: bool) -> void:
	if not tile and not transpose:
		sheet.draw_rect_region(item, target, source_rect, modulate, false, true)


func _draw_rect_region(item: RID, target: Rect2, region: Rect2, modulate: Color, transpose: bool, clip_uv: bool) -> void:
	if transpose or not region.has_area() or not Rect2(Vector2.ZERO, source_rect.size).encloses(region):
		return
	sheet.draw_rect_region(item, target, Rect2(source_rect.position + region.position, region.size), modulate, false, clip_uv)
