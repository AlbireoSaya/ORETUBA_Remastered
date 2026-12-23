extends Node2D
## TL2_BG1. Each eye uses its own upper contour, lower clearance and existing
## foreground fringe. Coordinates are in the 1600 by 1200 source texture.
const Acting := preload("res://routes/group/ensemble.gd")
const EyeShader := preload("res://routes/group/eyes.gdshader")
const LipShader := preload("res://routes/group/mouth.gdshader")
const ANGLE := [0.273, -0.244, 0.226, -0.334]
const EYES := [
	Vector2(932, 231), Vector2(1002, 247), Vector2(277, 354), Vector2(356, 332),
	Vector2(1223, 350), Vector2(1293, 368), Vector2(585, 651), Vector2(663, 628),
]
const GLINT := [
	Vector2(5.0, -7.6), Vector2(8.8, -7.3), Vector2(4.6, -5.0), Vector2(-4.5, -9.5),
	Vector2(3.5, -5.5), Vector2(6.7, -4.7), Vector2(-3.0, -6.1), Vector2(-5.0, -8.7),
]
const IRIS := [
	Vector2(2.4, 10.4), Vector2(2.3, 15.6), Vector2(3.3, 14.1), Vector2(-0.7, 15.9),
	Vector2(3.5, 9.3), Vector2(2.1, 16.3), Vector2(-1.6, 16.7), Vector2(-2.8, 11.7),
]
const MOUTH := [Vector2(954, 288), Vector2(334, 390), Vector2(1238, 406), Vector2(643, 687)]
const LIP := [Vector2.ZERO, Vector2(0.3, -2.0), Vector2(2.0, 0.0), Vector2(0.4, 0.1)]

# Columns are x, upper ink, underside of the upper lashes, last covered
# lower texel. The corners are asymmetric and deliberately not mirrored.
const PROFILE := [
	[[-17.5,-6,-4,1],[-15,-10,-5,7],[-12,-13,-8,13],[-9,-16,-10,15],
	 [-5,-18,-12,20],[0,-18.4,-12,19],[6,-18.2,-12,18],[11,-16,-10,18],
	 [13,-14,-8,15],[14.6,-7,-6,6]],
	[[-23.5,-11,-9,-5],[-20,-14,-7,0],[-16,-17,-10,16],[-13,-18,-11,19],
	 [-8,-18.3,-12.5,19],[0,-17.8,-12,20],[7,-16,-10,21],[12,-13,-7,19],
	 [16,-10,-4,14],[19,-7,0,11],[22.8,-3,2,7],[24,2,3,6]],
	[[-24.4,-5,-2,5],[-21,-6,0,10],[-17,-7,-2,14],[-12,-9,-5,15],
	 [-8,-11.5,-6.7,19],[-3,-13,-7.2,19],[4,-13.5,-8.5,18],[11,-13.2,-7.3,17],
	 [16,-12.4,-6,16],[18.2,-10,-5,13],[21.0,-8,-6,-2]],
	[[-22.6,-10.6,-8,0],[-19,-14,-8,15],[-16,-15,-9,17],[-13,-15.6,-10.6,17],
	 [-5,-16.2,-11.1,17],[2,-15.8,-9.8,17],[8,-14.9,-9,18],[14,-11.4,-6,16],
	 [17,-9.8,-4.8,11],[20,-7.1,-2,9.3],[22.7,-1.8,2.7,7.4]],
	[[-16.9,-6,-2,2],[-15,-10,-5,10],[-12,-12,-8,14],[-8,-14,-10.2,17],
	 [-5,-14.5,-10.6,19],[1,-13.9,-9.1,19],[7,-13,-8.6,19],[11,-10.5,-6,18],
	 [13.3,-8,-4,8],[14.6,-5,-4,-1]],
	[[-25,-5,-3,-0.8],[-22,-9,-5,2],[-18,-13,-7,9],[-14,-14,-8,17],
	 [-8,-14.2,-8.7,18],[0,-14.2,-8.6,20],[7,-13,-7.3,20],[13,-10.6,-4.5,17],
	 [17,-7.3,-1.2,14],[20,-5.9,2.3,11],[23,-3,4,9],[25,1,4,8]],
	[[-22.6,0,2,6],[-20,-4,0,10],[-17,-7.8,-2.4,11],[-14,-9,-4,17],
	 [-9,-12.3,-7.8,21],[-4,-15.2,-9.3,21],[4,-16.2,-10.8,20],[10,-16.1,-10.5,20],
	 [15,-15.5,-9.5,19],[18,-14,-8,14],[22,-12.5,-7,7],[25,-10,-6,0],[27,-7,-5,-2]],
	[[-15.8,-9,-6,13],[-13.9,-13,-8,16],[-11,-15.8,-10,18],[-6,-17,-11,18],
	 [0,-16.7,-10.5,19],[6,-15,-9,19],[9,-13.8,-8,14],[14,-11,-6,9],
	 [17,-10,-4,5],[20,-6,-2,2]],
]

var _eyes: Array[ShaderMaterial] = []
var _lips: Array[ShaderMaterial] = []
var _last_cue := [-INF, -INF, -INF, -INF]
var _start := [-100.0, -100.0, -100.0, -100.0]


func setup(art: Texture2D, _id: String) -> void:
	var paper := Node2D.new()
	paper.name = "FourExpressions"
	paper.scale = Vector2(0.5, 0.5)
	add_child(paper)
	for i: int in 4:
		for n: int in [2 * i, 2 * i + 1]:
			var mat := _panel(paper, art, EyeShader, EYES[n], ANGLE[i], Vector2(32, 27))
			mat.set_shader_parameter(&"eye", n)
			mat.set_shader_parameter(&"contour", _profile(PROFILE[n]))
			mat.set_shader_parameter(&"glint", GLINT[n])
			mat.set_shader_parameter(&"iris", IRIS[n])
			mat.set_shader_parameter(&"limits", Vector2(PROFILE[n][0][0], PROFILE[n][-1][0]))
			_eyes.append(mat)
		var lips := _panel(paper, art, LipShader, MOUTH[i], ANGLE[i], Vector2(16, 14))
		lips.set_shader_parameter(&"person", i)
		lips.set_shader_parameter(&"origin", LIP[i])
		_lips.append(lips)
	apply_frame({})


func _panel(paper: Node2D, art: Texture2D, shader: Shader, centre: Vector2, angle: float, size: Vector2) -> ShaderMaterial:
	var item := Polygon2D.new()
	item.position = centre
	item.rotation = angle
	var points := PackedVector2Array([-size, Vector2(size.x, -size.y), size, Vector2(-size.x, size.y)])
	item.polygon = points
	var uv := PackedVector2Array()
	for point: Vector2 in points:
		uv.append(centre + point.rotated(angle))
	item.uv = uv
	item.texture = art
	item.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter(&"angle", angle)
	item.material = mat
	paper.add_child(item)
	return mat


func _profile(rows: Array) -> ImageTexture:
	var lut := Image.create(64, 1, false, Image.FORMAT_RGBAF)
	var k := 0
	for j in 64:
		var x := float(j - 32)
		while k + 2 < rows.size() and x > float(rows[k + 1][0]):
			k += 1
		var a: Array = rows[k]
		var b: Array = rows[k + 1]
		var f := clampf((x - float(a[0])) / (float(b[0]) - float(a[0])), 0.0, 1.0)
		var limits := Vector3(a[1], a[2], a[3]).lerp(Vector3(b[1], b[2], b[3]), f)
		lut.set_pixel(j, 0, Color(limits.x, limits.y, limits.z, 1.0))
	return ImageTexture.create_from_image(lut)


func _blink(p: Dictionary, i: int) -> float:
	if Acting.probe(p, "blink") or not p.has("blink_phase"):
		return clampf(float(p.get("blink", 0.0)), 0.0, 1.0)
	var rate := Acting.amount(p, "blink")
	var manual := float(p.get("manual_blink", 0.0))
	if rate <= 0.0:
		return manual
	var at := float(p.blink_phase)
	var cue := Acting.latest(i, at)
	var now := float(p.t)
	var start := now - (at - cue) / rate
	# A rate edit changes the next cue without stretching a 420 ms stroke.
	# Scrubbing an explicit probe frame has no effect on playback state.
	if not Acting.probe(p, "t"):
		if cue != _last_cue[i] or now < float(_start[i]):
			_last_cue[i] = cue
			_start[i] = start
		start = _start[i]
	return maxf(manual, Acting.lid(now - start))


func apply_frame(p: Dictionary) -> void:
	var wire := bool(p.get("wire", false))
	var active := wire
	for i: int in 4:
		var b := _blink(p, i)
		var g := Acting.gaze(p, i)
		var s := Acting.expression(p, i)
		active = active or b > 0.0 or s > 0.0 or not g.is_zero_approx()
		for n: int in [2 * i, 2 * i + 1]:
			var eye := _eyes[n]
			var closure := b if n % 2 == 0 else b + 0.044 * b * (1.0 - b)
			eye.set_shader_parameter(&"blink", closure)
			eye.set_shader_parameter(&"gaze", g)
			eye.set_shader_parameter(&"smile", s)
			eye.set_shader_parameter(&"wire", wire)
		_lips[i].set_shader_parameter(&"smile", s)
		_lips[i].set_shader_parameter(&"wire", wire)
	visible = active
