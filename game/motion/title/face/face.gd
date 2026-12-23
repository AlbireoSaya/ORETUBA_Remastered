extends Node2D
## Local measurements in the 1934×1450 source, in axes tilted to the face.
## No timebase here. The conductor can pause, scrub or pose the same frame.

const EYE := preload("res://motion/title/face/eyelid.gdshader")
const MOUTH := preload("res://motion/title/face/smile.gdshader")
const SHEET := Vector2(1934.0, 1450.0)
const ANGLE := 0.5
const CENTERS := [Vector2(1190, 450), Vector2(1430, 590), Vector2(1228, 678)]

# x, top of ink, underside of ink, lowest covered source pixel, closed seam.
# The farther eye has a very narrow nasal corner. Mirroring the near eye would
# erase the hairline and let the iris cross the bridge of the nose.
const NEAR_PROFILE := [
	[-105, 19, 19, 19, 2], [-98, 12, 13, 16, 6], [-92, 1, 12, 16, 10],
	[-85, -8, 9, 21, 14], [-78, -17, 6, 28, 17], [-70, -25, 1, 36, 20],
	[-66, -28, -6, 29, 21], [-59, -34, -12, 32, 23], [-50, -40, -21, 44, 26],
	[-46, -42, -26, 55, 27], [-39, -45, -30, 60, 29], [-30, -50, -35, 63, 30.5],
	[-20, -53, -39, 61, 32], [-10, -56, -42, 59, 32.7], [0, -58, -44, 58, 33],
	[12, -59.5, -46, 58, 32.7], [24, -60, -46, 58, 31.7], [36, -59.5, -44, 60, 30],
	[47, -58, -41, 62, 27.8], [55, -56.8, -38, 60, 25.5], [61, -55.3, -34, 52, 23.5],
	[64, -54.5, -31, 32, 22.2], [68, -53, -26, 12, 20.5], [71, -51.5, -22, -6, 19.1],
	[76, -49.8, -17, -5, 16.5], [83, -46, -16, -6, 13], [90, -41, -16, -7, 9.5],
	[97, -34, -18, -9, 6], [103, -26, -19, -13, 4], [109, -17, -17, -16, 2],
]
const FAR_PROFILE := [
	[-57, -38, -38, -38, 5], [-53, -42, -40, -35, 8], [-50, -45, -38, -31, 10],
	[-46, -48, -34, -27, 12], [-43, -49.5, -31, -24, 14], [-37, -51.5, -28, -21, 17.5],
	[-31, -53.5, -30, -19, 20.7], [-24, -55, -36, -17, 24], [-14, -56.5, -40, -16, 27.5],
	[-4, -57, -42.5, -16, 29.6], [6, -57, -43, -16, 30], [16, -56, -41, -15, 29.2],
	[26, -54.5, -37, -13, 27.2], [35, -52, -33, -11, 24.5], [43, -48.5, -27, -7, 21],
	[49, -45, -21, -5, 18], [54, -41, -14, -1, 15], [59, -36.5, -7, 16, 11.7],
	[64, -30.5, -2, 11, 8.5], [70, -21, 2, 6, 4], [75, -11.5, -1, 2, -1],
	[80, -4, -4, -2, -5],
]

var _near: ShaderMaterial
var _far: ShaderMaterial
var _mouth: ShaderMaterial


func setup(art: Texture2D) -> void:
	var paper := Node2D.new()
	paper.name = "FaceDetail"
	paper.scale = Vector2(800.0, 600.0) / SHEET
	add_child(paper)
	_near = _patch(paper, art, 0, Rect2(-113, -80, 233, 158), EYE)
	_far = _patch(paper, art, 1, Rect2(-69, -80, 162, 151), EYE)
	_mouth = _patch(paper, art, 2, Rect2(-62, -39, 124, 81), MOUTH)
	_near.set_shader_parameter(&"profile", _strip(NEAR_PROFILE))
	_far.set_shader_parameter(&"profile", _strip(FAR_PROFILE))
	_far.set_shader_parameter(&"far_eye", true)
	apply_frame({})


func apply_frame(p: Dictionary) -> void:
	var blink := clampf(float(p.get("blink", 0.0)), 0.0, 1.0)
	var smile := clampf(float(p.get("smile", 0.0)), 0.0, 1.0)
	var gaze: Vector2 = p.get("gaze", Vector2.ZERO)
	var wire := bool(p.get("wire", false))
	gaze = gaze.clamp(Vector2(-1.0, -1.0), Vector2.ONE)
	visible = wire or blink > 0.0 or smile > 0.0 or not gaze.is_zero_approx()
	if not visible:
		return
	# Both eyelids meet at the same instant. Slightly different arcs on the way.
	_near.set_shader_parameter(&"blink", blink)
	_far.set_shader_parameter(&"blink", blink + 0.064 * blink * (1.0 - blink))
	_near.set_shader_parameter(&"gaze", gaze)
	_far.set_shader_parameter(&"gaze", gaze)
	for part: ShaderMaterial in [_near, _far, _mouth]:
		part.set_shader_parameter(&"smile", smile)
		part.set_shader_parameter(&"wire", wire)


func _patch(paper: Node2D, art: Texture2D, index: int, bounds: Rect2, shader: Shader) -> ShaderMaterial:
	var panel := Polygon2D.new()
	panel.name = ["NearEye", "FarEye", "Smile"][index]
	panel.position = CENTERS[index]
	panel.rotation = ANGLE
	var a := bounds.position
	var b := bounds.end
	panel.polygon = PackedVector2Array([a, Vector2(b.x, a.y), b, Vector2(a.x, b.y)])
	var coords := PackedVector2Array()
	for point: Vector2 in panel.polygon:
		coords.append(panel.position + point.rotated(ANGLE))
	panel.uv = coords
	panel.texture = art
	panel.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	var shading := ShaderMaterial.new()
	shading.shader = shader
	panel.material = shading
	paper.add_child(panel)
	return shading


static func _row(knot: Array) -> Vector4:
	return Vector4(knot[1], knot[2], knot[3], knot[4])


# Hermite interpolation uses actual x distances between knots. The two 4 KiB
# strips are built once, and sampled continuously across each moving lid.
static func _strip(knots: Array) -> Texture2D:
	var strip := Image.create(256, 1, false, Image.FORMAT_RGBAF)
	var j := 0
	for i in 256:
		var x := clampf(i - 128, knots[0][0], knots[-1][0])
		while j + 2 < knots.size() and knots[j + 1][0] < x:
			j += 1
		var p: Array = knots[maxi(0, j - 1)]
		var a: Array = knots[j]
		var b: Array = knots[j + 1]
		var n: Array = knots[mini(knots.size() - 1, j + 2)]
		var span := float(b[0] - a[0])
		var u := (x - float(a[0])) / span
		var v := 1.0 - u
		var ab := (_row(b) - _row(p)) * (span / float(b[0] - p[0]))
		var ba := (_row(n) - _row(a)) * (span / float(n[0] - a[0]))
		var h := _row(a).lerp(_row(b), u * u * (3.0 - 2.0 * u))
		h += (ab * v - ba * u) * (u * v)
		strip.set_pixel(i, 0, Color(h.x, h.y, h.z, h.w))
	return ImageTexture.create_from_image(strip)
