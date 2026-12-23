extends RefCounted
const Geometry:=preload("res://fast/geometry.gd")
var _sampler:=preload("res://fast/pose.gd").new()
## Source-pixel rig for a single drawing. Image UVs never follow another pose.
## The old uniform sheet is retained for its two measured CUT-v1 endpoints.

const Sheet := preload("res://motion/actors/sheet.gd")
const ROWS := 58
var rest := PackedVector2Array()
var points := PackedVector2Array()
var cells: Vector2
var uv := PackedVector2Array()
var indices := PackedInt32Array()

var _neck: Vector2
var _shoulder: Vector2
var _waist: Vector2
var _span: float
var _height: float
var _unit: float
var _head := PackedFloat32Array()
var _chest := PackedVector2Array()
var _lean := PackedVector2Array()
var _hands := PackedFloat32Array()
var _ground := PackedInt32Array()
var _release := PackedVector2Array()
var _hair := Sheet.Stream.new()
var _cloth := Sheet.Stream.new()
var _cols: int
var _rect: Rect2


static func xy(pair: Array) -> Vector2:
	return Vector2(float(pair[0]), float(pair[1]))


static func accepts(body: Dictionary, size: Vector2) -> bool:
	for key in ["size", "pivot", "head", "neck", "waist", "shoulders"]:
		if not body.get(key) is Array or body[key].size() != 2:
			return false
	for shoulder: Variant in body.shoulders:
		if not shoulder is Array or shoulder.size() != 2:
			return false
	return xy(body.size) == size and float(body.get("scale", 0)) > 0.0 \
		and xy(body.waist).y > xy(body.neck).y and xy(body.neck).y > xy(body.head).y


func _init(body: Dictionary) -> void:
	_neck = xy(body.neck)
	_waist = xy(body.waist)
	var left := xy(body.shoulders[0])
	var right := xy(body.shoulders[1])
	_shoulder = (left + right) * 0.5
	_span = maxf(1.0, absf(right.x - left.x) * 0.5)
	_height = maxf(1.0, _waist.y - _neck.y)
	_unit = clampf(_height / 460.0, 0.35, 2.4) * clampf(float(body.get("amplitude", 1.0)), 0.0, 1.3)
	var size := xy(body.size)
	_rect = Rect2(Vector2.ZERO, size)
	var bounds: Array = body.get("bounds", [])
	if bounds.size() == 4:
		var box := Rect2(bounds[0], bounds[1], bounds[2], bounds[3]).grow(2.0).intersection(_rect)
		if box.has_area():
			_rect = box
	if body.has("formal_rect"):
		_rect = body.formal_rect
	_cols = clampi(roundi(_rect.size.x / _rect.size.y * ROWS), 24, 88)
	cells = Vector2(_cols - 1, ROWS - 1)
	var key:=Geometry.identity(body)
	if Geometry.fill(self,key):
		points=rest.duplicate()
		_sampler.setup(self,false)
		return
	var foot := ((xy(body.pivot) - _rect.position) / _rect.size).clamp(Vector2.ZERO, Vector2.ONE) * cells
	for row in ROWS:
		for col in _cols:
			var i := row * _cols + col
			var src := _rect.position + Vector2(col, row) / cells * _rect.size
			rest.append(src)
			uv.append(src / size)
			if row < ROWS - 1 and col < _cols - 1:
				indices.append_array(PackedInt32Array([i, i+1, i+_cols+1, i, i+_cols+1, i+_cols]))
			_bind(i, src, body)
			# A close-up can crop through a moving sleeve or prop. Keep the
			# support point fixed without clamping the outer hair tips in X.
			var dy := absf(row - foot.y)
			if dy < 3.5:
				_ground.append(i)
				_release.append(Vector2(smoothstep(1.0, 3.5, maxf(dy, absf(col - foot.x))),
					smoothstep(1.0, 3.5, dy)))
	Geometry.remember(key,self)
	points = rest.duplicate()
	_sampler.setup(self,false)


func _bind(i: int, src: Vector2, body: Dictionary) -> void:
	var base := 1.0 - smoothstep(_neck.y - _height * 0.06, _shoulder.y + _height * 0.09, src.y)
	var head := base
	var across := clampf((src.x - _shoulder.x) / _span, -1.0, 1.0)
	var arm := smoothstep(0.85, 1.36, absf(src.x - _shoulder.x) / _span)
	var rise := 1.0 - smoothstep(_shoulder.y + _height * 0.25, _waist.y, src.y)
	var weight := 1.0 - smoothstep(_waist.y - _height * 0.34, _waist.y, src.y)
	var hold := 0.0
	var hand := 0.0
	# A fingertip against the cheek takes the jaw transform. A pointing
	# palm translates as a unit. Hip contacts and planted hands stay put.
	for pin: Dictionary in body.get("hands", []):
		var radius := xy(pin.radius).max(Vector2.ONE)
		var local := ((src - xy(pin.center)) / radius).abs()
		# Rounded rectangular core covers the end of an outstretched thumb.
		var d := Vector2(local.x * local.x, local.y * local.y).length()
		var w := 1.0 - smoothstep(1.08, 2.18, d)
		if w > hold:
			hold = w
			hand = w if pin.bind == "body" else 0.0
			head = lerpf(base, float(pin.bind == "head"), w)
	var free := 1.0 - hold
	var torso := free * (1.0 - base)
	_head.append(head)
	_hands.append(hand)
	_chest.append(Vector2(-0.38 + across * 1.43, -5.12 - 0.58 * across)
		* (torso * rise * (1.0 - 0.46 * arm) * _unit))
	_lean.append(Vector2(-3.0 + 0.29 * across, 1.4 - 0.16 * across)
		* (torso * weight * (1.0 - 0.42 * arm) * _unit))
	if free > 0.0:
		_bind_stream(i, src, body.get("hair", []), _hair, free, true)
		_bind_stream(i, src, body.get("cloth", []), _cloth, free, false)


func _bind_stream(i: int, src: Vector2, strips: Array, stream: Sheet.Stream, free: float, hair: bool) -> void:
	var best := 0.0001
	var delay := 0.0
	var side := 0.0
	for strip: Dictionary in strips:
		var root := xy(strip.root)
		var axis := xy(strip.tip) - root
		var f := clampf((src - root).dot(axis) / maxf(1.0, axis.length_squared()), 0.0, 1.0)
		var d := src.distance_to(root + axis * f) / maxf(1.0, float(strip.width))
		var link := smoothstep(0.0, 0.96, f) * (1.0 - smoothstep(0.35, 1.50, d))
		if link > best:
			best = link
			side = signf(root.x - _neck.x)
			delay = (4.2 if hair else 2.1) * f + 0.39 * side
	if best <= 0.0001:
		return
	var strength := best * free * _unit
	var room := 1.0 - smoothstep(_rect.end.y - _height * 0.20, _rect.end.y, src.y)
	var tangent := Vector2(1.0, -0.17 * side * room) if hair else Vector2(0.94, -0.38 * room)
	var stroke := tangent * strength
	stream.add(i, delay, stroke * (9.8 if hair else 4.15), stroke * (6.7 if hair else 2.81),
		Vector2(2.23, 1.43 * room) * strength * (1.0 if hair else 0.48))


func sample(p: Dictionary, _raised: bool) -> void:
	var neck := float(p.neck_breath)
	var breath := float(p.breath)
	var elbow := float(p.hand_breath)
	var lean := float(p.lean)
	var look: Vector2 = p.head
	var tilt := deg_to_rad(1.49 * look.x + 0.22 * look.y - 0.46 * lean + 0.10 * neck)
	var rot := Transform2D(tilt * minf(_unit * 460.0 / _height, 1.0), Vector2.ZERO)
	var move := Vector2(-0.69, -3.74) * neck + Vector2(-3.66, 1.83) * lean + Vector2(2.84, 2.68) * look
	var anchor := _neck + move * _unit
	var wrist := (Vector2(-0.69, -2.59) * elbow + Vector2(-2.24, 1.45) * lean + Vector2(0.82, 0.32) * look) * _unit
	var updated:=_sampler.sample(_neck,anchor,rot,wrist,breath,lean,elbow,0.0,neck,p.t,p.wind,p.hair,p.scarf)
	if updated.size()==rest.size():
		points=updated
		return
	for i in rest.size():
		var offset := _chest[i] * breath + _lean[i] * lean + wrist * _hands[i]
		if _head[i] > 0.0:
			offset += (anchor + rot * (rest[i] - _neck) - rest[i]) * _head[i]
		points[i] = rest[i] + offset
	_hair.wave(points, p.t, p.wind, p.hair, -0.18 * lean + 0.072 * (elbow - neck))
	_cloth.wave(points, float(p.t) + 0.11, p.wind, p.scarf, 0.14 * (elbow - breath))
	for j in _ground.size():
		var index := _ground[j]
		points[index] = rest[index] + (points[index] - rest[index]) * _release[j]


func offset_at(src: Vector2) -> Vector2:
	var tex := ((src - _rect.position) / _rect.size).clamp(Vector2.ZERO, Vector2.ONE)
	var q := tex * cells
	var x := clampi(int(q.x), 0, _cols - 2)
	var y := clampi(int(q.y), 0, ROWS - 2)
	var u := q.x - x
	var v := q.y - y
	var i := y * _cols + x
	var j := i + (1 if u >= v else _cols)
	var k := i + _cols + 1
	return ((points[i] - rest[i]) * (1.0 - maxf(u, v))
		+ (points[j] - rest[j]) * absf(u - v)
		+ (points[k] - rest[k]) * minf(u, v))
