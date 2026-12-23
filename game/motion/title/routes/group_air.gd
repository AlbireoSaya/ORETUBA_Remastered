extends Node2D
## Use the original feather and its halo together. Small loose barbs drift in
## the clear gaps; paths cross neither the four faces nor the hand contacts.
const Feather := preload("res://motion/title/routes/group/feather.gdshader")
const PATCHES := [
	Rect2(4, 4, 95, 84), Rect2(228, 13, 113, 105),
	Rect2(687, 19, 106, 85), Rect2(258, 118, 68, 58),
]
const SX := 20
const SY := 12
var _fixed: Array[ShaderMaterial] = []
var _floaters: Array[MeshInstance2D] = []


func setup(art: Texture2D, _id: String) -> void:
	for patch: Rect2 in PATCHES:
		var part := _mesh(patch, art, false)
		_fixed.append(part.material as ShaderMaterial)
	for i: int in 2:
		var half_span := Vector2(19, 6.1) if i == 0 else Vector2(25, 7.8)
		_floaters.append(_mesh(Rect2(-half_span, 2.0 * half_span), null, true))
	hide()


func _mesh(rect: Rect2, art: Texture2D, loose: bool) -> MeshInstance2D:
	var verts := PackedVector2Array()
	var uv := PackedVector2Array()
	var indices := PackedInt32Array()
	for j in SY + 1:
		for i in SX + 1:
			var pt := Vector2(float(i) / SX, float(j) / SY)
			uv.append(pt)
			verts.append(rect.position + rect.size * pt)
			if i < SX and j < SY:
				var a := j * (SX + 1) + i
				var b := a + SX + 1
				indices.append_array(PackedInt32Array([a, a + 1, b + 1, a, b + 1, b]))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_TEX_UV] = uv
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var part := MeshInstance2D.new()
	part.mesh = mesh
	part.texture = art
	part.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	var mat := ShaderMaterial.new()
	mat.shader = Feather
	mat.set_shader_parameter(&"free_flight", loose)
	part.material = mat
	add_child(part)
	return part


func apply_frame(p: Dictionary) -> void:
	var amount := clampf(float(p.get("snow", 0.0)), 0.0, 1.5)
	visible = amount > 0.0
	if not visible:
		return
	var t := float(p.get("t", 0.0))
	var wind := clampf(float(p.get("wind", 0.0)), -1.0, 1.0)
	var light := clampf(float(p.get("mist", 0.0)), 0.0, 1.5)
	var wire := bool(p.get("wire", false))
	for i in _fixed.size():
		var mat := _fixed[i]
		var phase := t * (1.08 + 0.094 * i) - 1.672 * i
		var bend := Vector2(1.73 * wind + 0.94 * sin(phase), -1.71 * wind + 1.28 * cos(phase * 0.79))
		var travel := (0.70 if i > 1 else 1.27) * amount
		mat.set_shader_parameter(&"bend", bend * travel)
		mat.set_shader_parameter(&"twist", travel * (1.28 * sin(phase * 1.46) + wind * 2.35))
		mat.set_shader_parameter(&"soft_light", light * (0.5 + 0.5 * cos(phase)))
		mat.set_shader_parameter(&"wire", wire)
	for i in _floaters.size():
		var part := _floaters[i]
		var mat := part.material as ShaderMaterial
		var life := fposmod(t + 1.90 + 7.7 * i, 14.90 + 2.61 * i) / (14.90 + 2.61 * i)
		var u := clampf(life / 0.76, 0.0, 1.0)
		var fade := smoothstep(0.0, 0.13, u) * (1.0 - smoothstep(0.85, 1.0, u))
		part.visible = fade > 0.0
		if not part.visible:
			continue
		var phase := u * 10.80 + 1.98 * i
		var wobble := Vector2(sin(phase) * 8.8 + wind * 8.0, cos(phase * 1.39) * 5.0 - wind * 4.0)
		var start := Vector2(278, 58) if i == 0 else Vector2(397, 401)
		var end := Vector2(394, 234) if i == 0 else Vector2(616, 562)
		part.position = start.lerp(end, u) + wobble
		part.rotation = 0.45 * sin(phase) + 0.28 * cos(phase * 1.44) - 0.53 + 0.13 * wind
		part.scale.y = 0.71 + 0.26 * sin(phase * 1.48)
		part.modulate.a = fade * clampf(amount * 0.82, 0.0, 1.0)
		mat.set_shader_parameter(&"bend", Vector2(1.42 * sin(phase * 1.52), 2.53 * cos(phase) + wind))
		mat.set_shader_parameter(&"twist", phase)
		mat.set_shader_parameter(&"wire", wire)
