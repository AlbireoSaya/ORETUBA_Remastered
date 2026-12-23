extends Node2D
## ASU20. One forward-mapped, indexed canvas mesh for the composited portrait.
## Coordinates and motion amplitudes are expressed in the original 800 x 600 plane.

const STEP := 10
const COLS := 81
const ROWS := 61
const FRAME := Vector2(800, 600)
const WHITE := Color.WHITE

# Each section stores (height, left support limit, right support limit).
# The two insets by the street light and the bridge pin the architectural lines.
const CROWN := [
	Vector3(0, 322, 726), Vector3(45, 333, 724), Vector3(95, 365, 760),
	Vector3(110, 368, 760), Vector3(150, 326, 772), Vector3(180, 298, 775),
	Vector3(222, 302, 763), Vector3(281, 324, 730), Vector3(335, 339, 690),
	Vector3(380, 355, 677), Vector3(460, 425, 654)
]
const COAT := [
	Vector3(160, 282, 428), Vector3(210, 249, 490), Vector3(240, 216, 523),
	Vector3(287, 161, 569), Vector3(349, 135, 596), Vector3(409, 128, 623),
	Vector3(514, 154, 625), Vector3(600, 125, 594)
]
const STOLE := [
	Vector3(372, 406, 474), Vector3(434, 395, 512), Vector3(498, 390, 516),
	Vector3(552, 385, 515), Vector3(600, 388, 506)
]

var _composite: Texture2D
var _pivot := Vector2(445, 321)
var _mouth := Vector2(506, 279)
var _roll := Vector2(1.60, 0.36)
var _rest := PackedVector2Array()
var _points := PackedVector2Array()
var _uv := PackedVector2Array()
var _triangles := PackedInt32Array()
var _white := PackedColorArray([WHITE])
var _bones := PackedInt32Array()
var _weights := PackedFloat32Array()

# Bind the rest pose once. Only localized vertices are evaluated each frame.
var _joints := PackedInt32Array()
var _lift := PackedVector2Array()
var _turn := PackedVector2Array()
var _nod := PackedVector2Array()
var _tangent := PackedVector2Array()
var _radial := PackedVector2Array()
var _cloth := PackedInt32Array()
var _pressure := PackedVector2Array()
var _wave_s := PackedVector2Array()
var _wave_c := PackedVector2Array()
var _wire := false
var _last := Vector4(INF, INF, INF, INF)
var _last_time := INF


var _next_row := 0


func setup(composite: Texture2D) -> void:
	_composite = composite
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	texture_repeat = CanvasItem.TEXTURE_REPEAT_DISABLED
	_configure()


func build_step() -> int:
	var stop := mini(_next_row + 3, ROWS)
	for row in range(_next_row, stop):
		for col in COLS:
			var i := row * COLS + col
			var v := Vector2(col * STEP, row * STEP)
			_rest.append(v)
			_uv.append(v / FRAME)
			_bind(i, v)
			if row + 1 < ROWS and col + 1 < COLS:
				_triangles.append_array(PackedInt32Array([
					i, i + 1, i + COLS + 1, i, i + COLS + 1, i + COLS
				]))
	_next_row = stop
	if stop < ROWS:
		return 0
	_points = _rest.duplicate()
	queue_redraw()
	return 1


func _configure() -> void:
	pass


# Linear interpolation of artist-placed cross sections, with smooth transverse falloff.
static func _profile(value: float, sections: Array) -> Vector2:
	var a: Vector3 = sections[0]
	for k in range(1, sections.size()):
		var b: Vector3 = sections[k]
		if value <= b.x:
			var h := a.lerp(b, clampf((value - a.x) / (b.x - a.x), 0.0, 1.0))
			return Vector2(h.y, h.z)
		a = b
	return Vector2(a.y, a.z)


static func _band(x: float, limits: Vector2, feather: float) -> float:
	return smoothstep(limits.x, limits.x + feather, x) * (1.0 - smoothstep(limits.y - feather, limits.y, x))


func _joint(i: int, p: Vector2, head: float, lift: Vector2, turn: Vector2, nod: Vector2, trim: Vector2) -> void:
	if head == 0.0 and lift == Vector2.ZERO:
		return
	var arm := (p - _pivot) * head
	_joints.append(i)
	_lift.append(lift * trim)
	_turn.append(turn * head * trim)
	_nod.append(nod * head * trim)
	_tangent.append(Vector2(-arm.y, arm.x) * trim)
	_radial.append(arm * trim)


# Rotate a pair of displacement vectors by the local travel delay.
# The same master clock drives every sample, including pause, seek and reset.
func _fabric(i: int, push: Vector2, sway: Vector2, flutter: Vector2, phase: float) -> void:
	if push == Vector2.ZERO and sway == Vector2.ZERO and flutter == Vector2.ZERO:
		return
	var rise := sway * cos(phase) + flutter * sin(phase)
	var fall := flutter * cos(phase) - sway * sin(phase)
	if not _cloth.is_empty() and _cloth[-1] == i:
		_pressure[-1] += push
		_wave_s[-1] += rise
		_wave_c[-1] += fall
	else:
		_cloth.append(i)
		_pressure.append(push)
		_wave_s.append(rise)
		_wave_c.append(fall)


func _bind(i: int, p: Vector2) -> void:
	var x := p.x
	var y := p.y
	if x < 125.0 or x > 780.0:
		return
	var jaw := 221.0 + 112.0 * smoothstep(351, 447, x)
	var head := _band(x, _profile(y, CROWN), 87.0) * (1.0 - smoothstep(jaw, jaw + 120.0, y))
	# A common front plane keeps the eyes, nose and mouth in a rigid relationship.
	var front := 1.0 - smoothstep(0.83, 1.27, ((p - Vector2(537, 204)) / Vector2(151, 166)).length())
	var turn := Vector2(1.47, -1.10) + Vector2(2.28, 0.65) * front
	var nod := Vector2(-0.62, 2.30) + Vector2(-0.88, 1.75) * front
	# The near sleeve opens left as it rises. The distant lapel opens to the right.
	var coat := _band(x, _profile(y, COAT), 67.0) * smoothstep(170, 250, y)
	var sleeve := 1.0 - smoothstep(246, 415, x)
	var expansion := lerpf(-1.75, 1.65, smoothstep(232, 552, x))
	var upper := 1.0 - smoothstep(282, 602, y)
	var shoulder := Vector2(expansion, -2.36 - 1.08 * sleeve) * upper * coat
	var lift := shoulder.lerp(Vector2(-0.48, -1.82), head)
	_joint(i, p, head, lift, turn, nod, Vector2(1, smoothstep(0, 85, y) * (1.0 - smoothstep(560, 600, y))))

	# The loose fold above the shoulder and the checked hanging end have distinct roots.
	var fold := 1.0 - smoothstep(0.22, 1.0, ((p - Vector2(301, 204)) / Vector2(59, 43)).length())
	fold *= smoothstep(171, 194, y)
	var edges := _profile(y, STOLE)
	var tail := _band(x, edges + Vector2(-58, 56), 63.0) * smoothstep(367, 639, y)
	if fold + tail > 0.0:
		var u := clampf((y - 367.0) / 233.0, 0, 1)
		var hem := 1.0 - smoothstep(543, 600, y)
		var push := Vector2(-5.70, -0.85 * hem) * tail + Vector2(-1.57, -1.10) * fold
		var sway := Vector2(-1.28, 0.55 * hem) * tail + Vector2(0.27, -0.63) * fold
		var flutter := Vector2(0.14, 1.15 * hem) * tail
		_fabric(i, push, sway, flutter, 3.45 * u + 0.004 * (x - 435))


func apply_frame(p: Dictionary) -> void:
	var head: Vector2 = p.get("head", Vector2.ZERO)
	head = head.clamp(Vector2(-1, -1), Vector2.ONE)
	var breath := clampf(float(p.get("breath", 0.0)), -1.0, 1.0)
	var gust := clampf(float(p.get("wind", 0.0)), -1.0, 1.0) * clampf(float(p.get("scarf", 1.0)), 0.0, 1.5)
	var t := float(p.get("t", 0.0)) if gust != 0.0 else 0.0
	var state := Vector4(head.x, head.y, breath, gust)
	var wire := bool(p.get("wire", false))
	if state == _last and _last_time == t and wire == _wire:
		return
	_wire = wire
	_last = state
	_last_time = t
	var angle := deg_to_rad(_roll.dot(head))
	var s := sin(angle)
	var c := cos(angle) - 1.0
	_points = _rest.duplicate()
	if head != Vector2.ZERO or breath != 0.0:
		for j in _joints.size():
			var i := _joints[j]
			_points[i] += _lift[j] * breath + _turn[j] * head.x + _nod[j] * head.y + _tangent[j] * s + _radial[j] * c
	if gust != 0.0:
		var phase := 2.96 * t + 0.54 * sin(t * 1.53)
		var a := sin(phase)
		var b := cos(phase)
		for j in _cloth.size():
			_points[_cloth[j]] += (_pressure[j] + _wave_s[j] * a + _wave_c[j] * b) * gust
	queue_redraw()


func _offset_at(p: Vector2) -> Vector2:
	# Barycentric lookup on the identical top-left to bottom-right mesh diagonal.
	var cell := p / STEP
	var x := mini(int(cell.x), COLS - 2)
	var y := mini(int(cell.y), ROWS - 2)
	var u := cell.x - x
	var v := cell.y - y
	var i := y * COLS + x
	var mid := i + (1 if u >= v else COLS)
	var end := i + COLS + 1
	return ((_points[i] - _rest[i]) * (1.0 - maxf(u, v))
		+ (_points[mid] - _rest[mid]) * absf(u - v)
		+ (_points[end] - _rest[end]) * minf(u, v))


func mouth_offset() -> Vector2:
	return _offset_at(_mouth) if not _points.is_empty() else Vector2.ZERO


func _draw() -> void:
	if _composite == null or _points.is_empty():
		return
	RenderingServer.canvas_item_add_triangle_array(get_canvas_item(), _triangles, _points, _white, _uv, _bones, _weights, _composite.get_rid())
	if _wire:
		_draw_edges(_joints, Color(0.11, 0.84, 0.82, 0.34))
		_draw_edges(_cloth, Color(1.0, 0.55, 0.21, 0.53))
		var joint := _pivot + _offset_at(_pivot)
		draw_arc(joint, 5.0, 0.0, TAU, 24, Color(1, 0.96, 0.60, 0.9), 1.15, true)


func _draw_edges(ids: PackedInt32Array, color: Color) -> void:
	var edges := PackedVector2Array()
	for i in ids:
		if i + COLS + 1 >= _points.size() or (i + 1) % COLS == 0:
			continue
		var corner := _points[i]
		edges.append(corner)
		edges.append(_points[i + 1])
		edges.append(corner)
		edges.append(_points[i + COLS])
		edges.append(corner)
		edges.append(_points[i + COLS + 1])
	if not edges.is_empty():
		draw_multiline(edges, color)
