extends Node2D
## Single continuous forward mesh. The four joint groups operate on shared
## vertices; occlusion and the railing are constraints on the same surface.
const Acting := preload("res://motion/title/routes/group/ensemble.gd")
const Body := preload("res://motion/title/routes/group/body.gdshader")
const STEP := 4
const WIDTH := 201
const HEIGHT := 151
const SIZE := Vector2(800.0, 600.0)
var _body: ShaderMaterial
var _breath := PackedVector4Array()
var _attention := PackedVector4Array()


func setup(art: Texture2D, painting: Texture2D) -> void:
	var canvas := MeshInstance2D.new()
	canvas.name = "FourPoses"
	canvas.texture = art
	canvas.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	canvas.texture_repeat = CanvasItem.TEXTURE_REPEAT_DISABLED
	_body = ShaderMaterial.new()
	_body.shader = Body
	_body.set_shader_parameter(&"painting", painting)
	canvas.material = _body
	canvas.mesh = _sheet()
	add_child(canvas)
	_breath.resize(4)
	_attention.resize(4)
	apply_frame({})


func _sheet() -> ArrayMesh:
	var position_data := PackedVector2Array()
	var coordinates := PackedVector2Array()
	var index := PackedInt32Array()
	position_data.resize(WIDTH * HEIGHT)
	coordinates.resize(WIDTH * HEIGHT)
	index.resize(6 * (WIDTH - 1) * (HEIGHT - 1))
	var k := 0
	for row in HEIGHT:
		for col in WIDTH:
			var i := row * WIDTH + col
			var point := Vector2(col * STEP, row * STEP)
			position_data[i] = point
			coordinates[i] = point / SIZE
			if col + 1 < WIDTH and row + 1 < HEIGHT:
				index[k] = i
				index[k + 1] = i + 1
				index[k + 2] = i + WIDTH + 1
				index[k + 3] = i
				index[k + 4] = i + WIDTH + 1
				index[k + 5] = i + WIDTH
				k += 6
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = position_data
	arrays[Mesh.ARRAY_TEX_UV] = coordinates
	arrays[Mesh.ARRAY_INDEX] = index
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


func apply_frame(p: Dictionary) -> void:
	for i: int in 4:
		_breath[i] = Acting.breathing(p, i)
		_attention[i] = Acting.attention(p, i)
	_body.set_shader_parameter(&"breath", _breath)
	_body.set_shader_parameter(&"head", _attention)
	_body.set_shader_parameter(&"clock_s", float(p.get("t", 0.0)))
	_body.set_shader_parameter(&"hair_gain", clampf(float(p.get("hair", 0.0)), 0.0, 1.5))
	_body.set_shader_parameter(&"cloth_gain", clampf(float(p.get("scarf", 0.0)), 0.0, 1.5))
	_body.set_shader_parameter(&"gust", clampf(float(p.get("wind", 0.0)), -1.0, 1.0))
	_body.set_shader_parameter(&"wing_glow", clampf(float(p.get("mist", 0.0)), 0.0, 1.5))
	_body.set_shader_parameter(&"wire", bool(p.get("wire", false)))
