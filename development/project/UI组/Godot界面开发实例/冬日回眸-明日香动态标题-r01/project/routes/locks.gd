extends Node2D

const Guide = preload("res://routes/locks/guide.gd")
const Stream = preload("res://routes/locks/stream.gdshader")

var _fill: MeshInstance2D
var _frame: MeshInstance2D
var _mats: Array[ShaderMaterial] = []
var _hair := Vector3.ZERO
var _cloth := Vector3.ZERO
var _hair_speed := Vector3.ZERO
var _cloth_speed := Vector3.ZERO
var _when := -1.0
var _wind := 0.0


# A strip can join several fingers of a lock or several folds on one piece of cloth.
# Each section has a pair of outer pins. Contiguous triangles open the space vacated
# by a moving edge using the immediately adjacent material of the original painting.
class Loom:
	var xy := PackedVector2Array()
	var controls := PackedVector2Array()
	var channels := PackedColorArray()
	var fill := PackedInt32Array()
	var wire := PackedInt32Array()

	func add(spec: Array, scale_to_page: Vector2) -> void:
		var axis := String(spec[0])
		var vertical := axis.to_upper() == "X"
		var reverse := axis == axis.to_lower()
		var mode := int(spec[1])
		var color := Color(1.0 if vertical else 0.0, float(mode & 1),
			1.0 if mode > 1 else 0.0, fposmod(float(spec[2]), TAU) / TAU)
		var rows: Array = spec[3]
		var begin := float(rows[0][0])
		var end := float(rows[-1][0])
		var width := 0
		var gain := scale_to_page.x if vertical else scale_to_page.y
		for row: Array in rows:
			var u := float(row[0])
			var progress := (u - begin) / (end - begin)
			if reverse:
				progress = 1.0 - progress
			var rails: Array
			if row.size() == 4:
				var margin := 1.52 * absf(float(row[3])) + 1.6 / gain
				rails = [float(row[1]) - margin, 0.0, row[1], row[3], row[2], row[3], float(row[2]) + margin, 0.0]
			else:
				rails = [row[1], 0.0]
				rails.append_array(row.slice(2, -1))
				rails.append_array([row[-1], 0.0])
			var n := rails.size() >> 1
			assert(width == 0 or n == width)
			var start := xy.size()
			for j in n:
				var v := float(rails[2 * j])
				var reach := float(rails[2 * j + 1])
				xy.append((Vector2(v, u) if vertical else Vector2(u, v)) * scale_to_page)
				controls.append(Vector2(reach * gain, progress))
				channels.append(color)
				var k := start + j
				if j > 0:
					wire.append_array(PackedInt32Array([k - 1, k]))
				if width > 0:
					wire.append_array(PackedInt32Array([k - n, k]))
					if j > 0:
						fill.append_array(PackedInt32Array([k - n - 1, k - n, k, k - n - 1, k, k - 1]))
			width = n

	func mesh(lines: bool) -> ArrayMesh:
		var data := []
		data.resize(Mesh.ARRAY_MAX)
		data[Mesh.ARRAY_VERTEX] = xy
		data[Mesh.ARRAY_COLOR] = channels
		data[Mesh.ARRAY_TEX_UV] = controls
		data[Mesh.ARRAY_INDEX] = wire if lines else fill
		var result := ArrayMesh.new()
		result.add_surface_from_arrays(Mesh.PRIMITIVE_LINES if lines else Mesh.PRIMITIVE_TRIANGLES, data)
		return result


func setup(art: Texture2D, id: String) -> void:
	if not Guide.PANELS.has(id):
		push_error("No personal hair contours for " + id)
		return
	var loom := Loom.new()
	var factor := Vector2.ONE
	if id.begins_with("mis"):
		factor = Vector2(800.0 / 967.0, 600.0 / 725.0)
	elif id.begins_with("ai_"):
		factor = Vector2(800.0 / 1934.0, 600.0 / 1450.0)
	for spec: Array in Guide.PANELS[id]:
		loom.add(spec, factor)
	_fill = _part(art, loom.mesh(false), false)
	_frame = _part(art, loom.mesh(true), true)


func _part(art: Texture2D, mesh: ArrayMesh, wire: bool) -> MeshInstance2D:
	var node := MeshInstance2D.new()
	var mat := ShaderMaterial.new()
	mat.shader = Stream
	mat.set_shader_parameter(&"art", art)
	mat.set_shader_parameter(&"wire", wire)
	_mats.append(mat)
	node.mesh = mesh
	node.material = mat
	node.name = "Rails" if wire else "HairAndCloth"
	node.hide()
	add_child(node)
	return node


# Coupled damped oscillators. A scarf is heavier than a wisp; its end keeps
# travelling after the section resting on the shoulder has started to settle.
func _follow(t: float, dt: float, wind: float) -> void:
	if t == _when and wind == _wind:
		return
	if _when < 0.0 or t < _when or dt <= 0.0 or dt > 0.25 or t - _when > 0.35:
		_hair = Vector3.ONE * wind
		_cloth = _hair
		_hair_speed = Vector3.ZERO
		_cloth_speed = Vector3.ZERO
	else:
		var steps := maxi(1, ceili(dt * 120.0))
		var h := dt / steps
		for step in steps:
			var hair_pull := wind
			var cloth_pull := wind
			for i in 3:
				var a := 21.0 - 5.15 * i
				var b := 16.0 - 4.25 * i
				var loss := 1.76 - 0.265 * i
				_hair_speed[i] += h * ((hair_pull - _hair[i]) * a * a - loss * a * _hair_speed[i])
				_cloth_speed[i] += h * ((cloth_pull - _cloth[i]) * b * b - loss * b * _cloth_speed[i])
				_hair[i] += h * _hair_speed[i]
				_cloth[i] += h * _cloth_speed[i]
				hair_pull = _hair[i]
				cloth_pull = _cloth[i]
	_when = t
	_wind = wind


func apply_frame(p: Dictionary) -> void:
	if _fill == null:
		return
	var t := float(p.get("t", 0.0))
	var wind := clampf(float(p.get("wind", 0.0)), -1.0, 1.0)
	var gain := Vector2(float(p.get("hair", 1.0)), float(p.get("scarf", 1.0))).clamp(Vector2.ZERO, Vector2(1.5, 1.5))
	_follow(t, float(p.get("dt", 0.0)), wind)
	_frame.visible = bool(p.get("wire", false))
	_fill.visible = (gain.x > 0.0 and _hair.length_squared() > 0.00000001) or (gain.y > 0.0 and _cloth.length_squared() > 0.00000001)
	for mat in _mats:
		mat.set_shader_parameter(&"clock_s", t)
		mat.set_shader_parameter(&"strand_force", _hair)
		mat.set_shader_parameter(&"fabric_force", _cloth)
		mat.set_shader_parameter(&"strength", gain)
