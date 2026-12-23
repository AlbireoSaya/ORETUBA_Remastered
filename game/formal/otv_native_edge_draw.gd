extends "res://formal/pc_native_portrait_texture.gd"
## Draw the same HD portrait and original-size edge tiles in one logical plane.
## A virtual 2x size keeps the ordinary OTV stable sampling path enabled.

const VIRTUAL := 2.0

func _get_width() -> int:
	return int(super._get_width() * VIRTUAL)

func _get_height() -> int:
	return int(super._get_height() * VIRTUAL)

func _draw(canvas_item: RID, pos: Vector2, modulate: Color, transpose: bool) -> void:
	_draw_rect(canvas_item, Rect2(pos, get_size()), false, modulate, transpose)

func _draw_rect(canvas_item: RID, rect: Rect2, tile: bool, modulate: Color, transpose: bool) -> void:
	if tile or transpose or rect.size.x < 0 or rect.size.y < 0:
		return
	super._draw_rect_region(canvas_item, rect, Rect2(Vector2.ZERO, get_size() / VIRTUAL), modulate, false, true)

func _draw_rect_region(canvas_item: RID, dest: Rect2, source: Rect2, modulate: Color,
		transpose: bool, clip_uv: bool) -> void:
	if transpose or dest.size.x < 0 or dest.size.y < 0 or not source.has_area():
		return
	super._draw_rect_region(canvas_item, dest, Rect2(source.position / VIRTUAL, source.size / VIRTUAL),
		modulate, false, clip_uv)

