extends Node2D
## A single continuous sheet takes the already composed face and locks.
## Silhouette weights are bound once, independently for each person.
const Anatomy := preload("res://motion/title/routes/body/anatomy.gd")
const SIZE := Vector2(800, 600)
const STEP := 10
const COLS := 81
const ROWS := 61
var _art: Texture2D
var _rest := PackedVector2Array()
var _points := PackedVector2Array()
var _uv := PackedVector2Array()
var _indices := PackedInt32Array()
var _actors: Array = []
var _mouth := Vector2.ZERO
var _wire := false


func setup(art: Texture2D, id: String) -> void:
	_art = art
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	texture_repeat = CanvasItem.TEXTURE_REPEAT_DISABLED
	for row in ROWS:
		for col in COLS:
			var i := row * COLS + col
			var pt := Vector2(col * STEP, row * STEP)
			_rest.append(pt)
			_uv.append(pt / SIZE)
			if row < ROWS - 1 and col < COLS - 1:
				_indices.append_array(PackedInt32Array([i, i+1, i+COLS+1, i, i+COLS+1, i+COLS]))
	_points = _rest.duplicate()
	_actors = Anatomy.actors(id)
	for actor in _actors:
		actor.bind_sheet(_rest)
	if not _actors.is_empty():
		_mouth = _actors[0].mouth
	queue_redraw()


func apply_frame(p: Dictionary) -> void:
	_wire = bool(p.get("wire", false))
	_points = _rest.duplicate()
	for actor in _actors:
		actor.move_sheet(_points, p)
	queue_redraw()


func offset_at(pt: Vector2) -> Vector2:
	# Barycentric interpolation on the exact diagonal used by the renderer.
	var cell := pt / STEP
	var x := clampi(int(cell.x), 0, COLS - 2)
	var y := clampi(int(cell.y), 0, ROWS - 2)
	var u := cell.x - x
	var v := cell.y - y
	var i := y * COLS + x
	var j := i + (1 if u >= v else COLS)
	var k := i + COLS + 1
	return ((_points[i] - _rest[i]) * (1.0 - maxf(u, v))
		+ (_points[j] - _rest[j]) * absf(u - v)
		+ (_points[k] - _rest[k]) * minf(u, v))


func mouth_offset() -> Vector2:
	return offset_at(_mouth) if not _actors.is_empty() else Vector2.ZERO


func _draw() -> void:
	if _art == null:
		return
	RenderingServer.canvas_item_add_triangle_array(get_canvas_item(), _indices, _points,
		PackedColorArray([Color.WHITE]), _uv, PackedInt32Array(), PackedFloat32Array(), _art.get_rid())
	if not _wire:
		return
	for actor in _actors:
		var edges := PackedVector2Array()
		for i: int in actor.ids:
			if i + COLS + 1 >= _points.size() or (i + 1) % COLS == 0:
				continue
			for delta: int in [1, COLS, COLS + 1]:
				edges.append(_points[i])
				edges.append(_points[i + delta])
		if not edges.is_empty():
			var tint := Color(1.0, 0.60, 0.24, 0.40) if actor.secondary else Color(0.13, 0.87, 0.83, 0.32)
			draw_multiline(edges, tint)
			draw_arc(actor.pivot + offset_at(actor.pivot), 4.0, 0.0, TAU, 24, Color(1,0.92,0.47), 1.0, true)
