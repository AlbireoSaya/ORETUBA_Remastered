extends Node2D
## Twelve selected route paintings. The pose pass moves all patches together.
## Only the active illustration retains its optional expression textures.

const Charts := preload("res://motion/title/routes/eyes/traces.gd")
const Eyelid := preload("res://motion/title/routes/eyes/lid.gdshader")
const Mouth := preload("res://motion/title/routes/eyes/lips.gdshader")
const PAGE := Vector2(800, 600)
const COLUMNS := 256

var _eyes: Array[ShaderMaterial] = []
var _lip: ShaderMaterial
var _shut: Texture2D
var _laugh: Texture2D
var _laughing := false
var _closed_portrait := false
var _style := 0


func setup(art: Texture2D, id: String, textures: Dictionary) -> void:
	var card: Dictionary = Charts.DATA[id]
	_style = int(card.style)
	_closed_portrait = id == "kob28a"
	var source := art
	if card.has("open"):
		source = textures["res://art/routes/%s.png" % card.open]
		_shut = art
	if card.has("shut"):
		_shut = textures["res://art/routes/%s.png" % card.shut]
	if card.has("laugh"):
		_laugh = textures["res://art/routes/%s.png" % card.laugh]
	var chart := Node2D.new()
	chart.name = "EyePlane"
	chart.scale = PAGE / art.get_size()
	add_child(chart)
	var frame: Vector4 = card.frame
	var angle: float = card.angle
	var origin := Vector2(frame.x, frame.y) - Vector2(frame.z, frame.w).rotated(angle)
	for eye: Dictionary in card.eyes:
		var rows: Array = eye.line
		var low := INF
		var high := -INF
		for row: Array in rows:
			low = minf(low, row[1])
			high = maxf(high, row[3])
		var a := float(rows[0][0])
		var b := float(rows[-1][0])
		var pad := maxf(14.0, (b - a) * 0.11)
		var bounds := Rect2(a - pad, low - pad, b - a + pad * 2.0, high - low + pad * 2.0)
		var mat := _panel(chart, source, origin, angle, bounds, Eyelid)
		mat.set_shader_parameter(&"style_id", _style)
		mat.set_shader_parameter(&"trace", _curves(rows))
		mat.set_shader_parameter(&"span_x", Vector2(a, b))
		mat.set_shader_parameter(&"iris", eye.iris)
		mat.set_shader_parameter(&"glint", eye.mark)
		mat.set_shader_parameter(&"toward", float(eye.sign))
		mat.set_shader_parameter(&"rim", float(eye.rim))
		mat.set_shader_parameter(&"weight", float(eye.lid))
		mat.set_shader_parameter(&"use_art", _shut != null)
		mat.set_shader_parameter(&"closed_art", _shut if _shut != null else art)
		_eyes.append(mat)
	if card.has("lip"):
		var lip: Vector4 = card.lip
		var pad := Vector2(lip.z, lip.w) * Vector2(1.72, 2.0) + Vector2(5.0, 5.0)
		var bounds := Rect2(Vector2(lip.x, lip.y) - pad, pad * 2.0)
		_lip = _panel(chart, art, origin, angle, bounds, Mouth)
		_lip.set_shader_parameter(&"lip", lip)
		_lip.set_shader_parameter(&"mood", float(card.mood))
	visible = false


func apply_frame(p: Dictionary) -> void:
	var blink := clampf(float(p.get("blink", 0.0)), 0.0, 1.0)
	var smile := clampf(float(p.get("smile", 0.0)), 0.0, 1.0)
	var joy := clampf(float(p.get("joy", 0.0)), 0.0, 1.0)
	var gaze: Vector2 = p.get("gaze", Vector2.ZERO)
	gaze = gaze.clamp(-Vector2.ONE, Vector2.ONE)
	var wire := bool(p.get("wire", false))
	var travel := maxf(blink, joy)
	if _closed_portrait:
		# First let the selected closed smile settle in. A coincident blink
		# holds that expression and releases it without a cut or double blink.
		var age := float(p.get("scene_t", p.get("t", 0.0)))
		var amounts: Dictionary = p.get("amounts", {})
		var awake := smoothstep(0.78, 1.68, age)
		if float(amounts.get("blink", 1.0)) <= 0.0:
			awake = 0.0
		travel = 1.0 - (1.0 - travel) * awake
		# Fade the local lip offset with the same weight as the opening,
		# so the return to unmodified artwork has no one-frame lip jump.
		smile *= 1.0 - travel
		if travel >= 1.0 and not wire:
			visible = false
			return
	visible = wire or _closed_portrait or travel > 0.0 or smile > 0.0 or not gaze.is_zero_approx()
	if not visible:
		return
	var use_laugh := _laugh != null and joy > 0.0
	for eye: ShaderMaterial in _eyes:
		if use_laugh != _laughing:
			eye.set_shader_parameter(&"closed_art", _laugh if use_laugh else _shut)
			eye.set_shader_parameter(&"laughing", use_laugh)
		eye.set_shader_parameter(&"closure", travel)
		eye.set_shader_parameter(&"gaze", gaze)
		eye.set_shader_parameter(&"smile", smile)
		eye.set_shader_parameter(&"joy", joy)
		eye.set_shader_parameter(&"wire", wire)
	_laughing = use_laugh
	if _lip != null:
		var expression := smile if _closed_portrait else maxf(smile, 0.92 * joy)
		_lip.set_shader_parameter(&"smile", expression)
		_lip.set_shader_parameter(&"wire", wire)


func _panel(chart: Node2D, art: Texture2D, origin: Vector2, angle: float, box: Rect2, shader: Shader) -> ShaderMaterial:
	var panel := Polygon2D.new()
	panel.position = origin
	panel.rotation = angle
	var a := box.position
	var b := box.end
	panel.polygon = PackedVector2Array([a, Vector2(b.x, a.y), b, Vector2(a.x, b.y)])
	var pixels := PackedVector2Array()
	for point: Vector2 in panel.polygon:
		pixels.append(origin + point.rotated(angle))
	panel.texture = art
	panel.uv = pixels
	panel.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter(&"along", Vector2.RIGHT.rotated(angle))
	panel.material = mat
	chart.add_child(panel)
	return mat


static func _knot(row: Array, happy: bool) -> Vector4:
	var center := float(row[5]) if happy and row.size() > 5 else float(row[4])
	return Vector4(row[1], row[2], row[3], center)


# Piecewise cubic contours. A bounded slope prevents a brush tip overshooting
# the skin mask at the narrow inner corner. The second row is only for NAR13.
static func _curves(rows: Array) -> Texture2D:
	var count := 2 if rows[0].size() == 6 else 1
	var image := Image.create(COLUMNS, count, false, Image.FORMAT_RGBAF)
	for k in count:
		var j := 0
		for i in COLUMNS:
			var x := lerpf(rows[0][0], rows[-1][0], float(i) / (COLUMNS - 1))
			while j + 2 < rows.size() and rows[j + 1][0] < x:
				j += 1
			var p: Array = rows[maxi(0, j - 1)]
			var a: Array = rows[j]
			var b: Array = rows[j + 1]
			var n: Array = rows[mini(rows.size() - 1, j + 2)]
			var dx := float(b[0] - a[0])
			var u := (x - float(a[0])) / dx
			var v := 1.0 - u
			var first := _knot(a, k == 1)
			var last := _knot(b, k == 1)
			var start := (last - _knot(p, k == 1)) * (dx / float(b[0] - p[0]))
			var finish := (_knot(n, k == 1) - first) * (dx / float(n[0] - a[0]))
			var point := first.lerp(last, u * u * (3.0 - 2.0 * u)) + u * v * (v * start - u * finish)
			point = point.clamp(first.min(last), first.max(last))
			image.set_pixel(i, k, Color(point.x, maxf(point.x, point.y), point.z, point.w))
	return ImageTexture.create_from_image(image)
