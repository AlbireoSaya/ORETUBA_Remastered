extends Node2D

const Contours = preload("res://motion/title/hair/contours.gd")
const Flow = preload("res://motion/title/hair/flow.gd")
const Locks = preload("res://motion/title/hair/locks.gdshader")
const HD_TO_STAGE := Vector2(800.0 / 1934.0, 600.0 / 1450.0)

var _flow := Flow.new()
var _image: Image
var _motion: ImageTexture
var _layer: Node2D
var _materials: Array[ShaderMaterial] = []
var _wire := false


func setup(art: Texture2D) -> void:
	_layer = Node2D.new()
	_layer.name = "HairInArtPixels"
	_layer.scale = HD_TO_STAGE
	_layer.visible = false
	add_child(_layer)
	_image = Image.create_from_data(Flow.STEPS, Flow.COUNT, false, Image.FORMAT_RF, _flow.offsets.to_byte_array())
	_motion = ImageTexture.create_from_image(_image)
	_zone(art, "AboveWindows", Flow.STREAM, [Contours.STREAM], 0, 625, 411, 688, true)
	_zone(art, "LeftCascade", Flow.OUTER, [Contours.OUTER, Contours.LOCK_A,
			Contours.LOCK_B, Contours.LOCK_C, Contours.INNER], 600, 1450, 0, 724)
	_zone(art, "LowerLeft", Flow.CORNER, [Contours.CORNER], 1200, 1450, 0, 65)
	_zone(art, "UnderScarf", Flow.RIGHT, [Contours.RIGHT_INNER, Contours.RIGHT_FLOW,
			Contours.RIGHT_TIP], 944, 1450, 1380, 1925)
	_zone(art, "HatFlyaway", Flow.FLY, [Contours.FLYAWAY], 128, 720, 1660, 1934)
	_zone(art, "NearCheek", Flow.CHEEK, [Contours.CHEEK, Contours.CHEEK_TIP], 624, 906, 870, 1072)
	_zone(art, "TempleFringe", -1, [], 539, 662, 1054, 1118)
	_zone(art, "CenterFringe", -1, [], 484, 586, 1248, 1356)


func apply_frame(p: Dictionary) -> void:
	var t := float(p.get("t", 0.0))
	var dt := float(p.get("dt", 0.0))
	var wind := float(p.get("wind", 0.0))
	var strength := float(p.get("hair", 0.0))
	var wire := bool(p.get("wire", false))
	var changed := _flow.advance(t, dt, wind, strength)
	if wire != _wire:
		_wire = wire
		for mat in _materials:
			mat.set_shader_parameter("wire", wire)
	_layer.visible = wire or (strength > 0.0 and (wind != 0.0 or _flow.offsets.count(0.0) != _flow.offsets.size()))
	if changed:
		_image.set_data(Flow.STEPS, Flow.COUNT, false, Image.FORMAT_RF, _flow.offsets.to_byte_array())
		_motion.update(_image)


# 线稿采样点之间按弦长作三次 Hermite 插值，避免发缘在相邻截面之间折出角。
static func _at(data: Array, axis: float, side: int) -> float:
	var i := 0
	var n := data.size() - 3
	if axis <= data[0]:
		return float(data[side]) + 0.5
	if axis >= data[n]:
		return float(data[n + side]) + 0.5
	while i < n - 3 and axis > data[i + 3]:
		i += 3
	var prev := maxi(0, i - 3)
	var after := mini(n, i + 6)
	var h := float(data[i + 3] - data[i])
	var u := (axis - float(data[i])) / h
	var a := float(data[i + side])
	var b := float(data[i + 3 + side])
	var m := (b - float(data[prev + side])) * h / float(data[i + 3] - data[prev])
	var v := (float(data[after + side]) - a) * h / float(data[after] - data[i])
	var t2 := u * u
	return 0.5 + a + (b - a) * t2 * (3.0 - 2.0 * u) + m * u * (1.0 - u) * (1.0 - u) + v * t2 * (u - 1.0)


func _zone(art: Texture2D, title: String, first: int, edges: Array,
		start: int, end: int, low: int, high: int, vertical := false) -> void:
	var n := edges.size()
	var mat := ShaderMaterial.new()
	mat.shader = Locks
	mat.set_shader_parameter("painting", art)
	if n > 0:
		var profile := Image.create(n, end - start + 1, false, Image.FORMAT_RGF)
		for i in n:
			for y in range(start, end + 1):
				profile.set_pixel(i, y - start, Color(_at(edges[i], y, 1), _at(edges[i], y, 2), 0.0))
		mat.set_shader_parameter("profile", ImageTexture.create_from_image(profile))
	mat.set_shader_parameter("motion", _motion)
	mat.set_shader_parameter("scan", Vector2(start, end))
	mat.set_shader_parameter("first", first)
	mat.set_shader_parameter("count", n)
	mat.set_shader_parameter("vertical_offset", vertical)
	mat.set_shader_parameter("wire", false)
	var a := Vector2(start, low) if vertical else Vector2(low, start)
	var b := Vector2(end, high) if vertical else Vector2(high, end)
	var part := Polygon2D.new()
	part.name = title
	part.polygon = PackedVector2Array([a, Vector2(b.x, a.y), b, Vector2(a.x, b.y)])
	part.material = mat
	_layer.add_child(part)
	_materials.append(mat)
