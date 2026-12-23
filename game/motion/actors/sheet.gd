extends RefCounted
var _sampler:=preload("res://fast/pose.gd").new()
## The ASU02 family is registered to a common 946 x 1082 canvas. The base
## body, the hand on the chin and the outer locks are bound only once.
const SIZE := Vector2(946.0, 1082.0)
const COLS := 80
const ROWS := 91
const CELLS := Vector2(COLS - 1, ROWS - 1)
const NECK := Vector2(483, 390)
var rest := PackedVector2Array()
var points := PackedVector2Array()
var uv := PackedVector2Array()
var indices := PackedInt32Array()
var _head := PackedFloat32Array()
var _lift := PackedVector2Array()
var _sleeve := PackedVector2Array()
var _weight := PackedVector2Array()
var _brace := PackedVector2Array()
var _bent := PackedInt32Array()
var _reach := PackedVector4Array()
var _hair := Stream.new()
var _silk := Stream.new()


# Store the phase along each strand as coefficients. Each pass needs just two
# pairs of sines and cosines for the entire sheet, even when seeking in time.
class Stream:
	var ids := PackedInt32Array()
	var push := PackedVector2Array()
	var s := PackedVector2Array()
	var c := PackedVector2Array()
	var flick_s := PackedVector2Array()
	var flick_c := PackedVector2Array()

	func add(i: int, delay: float, steady: Vector2, arc: Vector2, tip: Vector2) -> void:
		ids.append(i)
		push.append(steady)
		s.append(arc * cos(delay))
		c.append(arc * -sin(delay))
		flick_s.append(tip * cos(delay * 1.74))
		flick_c.append(tip * -sin(delay * 1.74))

	func wave(dst: PackedVector2Array, t: float, wind: float, gain: float, drag: float) -> void:
		if gain == 0.0:
			return
		var pressure := gain * (wind + drag)
		var speed := gain * (0.23 + 0.77 * absf(wind))
		var s0 := sin(1.49 * t) * speed
		var c0 := cos(1.49 * t) * speed
		var s1 := sin(2.67 * t + 0.53) * speed
		var c1 := cos(2.67 * t + 0.53) * speed
		for j in ids.size():
			dst[ids[j]] += (push[j] * pressure + s[j] * s0 + c[j] * c0
				+ flick_s[j] * s1 + flick_c[j] * c1)


func _init() -> void:
	if preload("res://fast/forms.gd").bind_body(self):
		points=rest.duplicate()
		_sampler.setup(self,true)
		return
	for row in ROWS:
		for col in COLS:
			var i := row * COLS + col
			var tex := Vector2(col, row) / CELLS
			uv.append(tex)
			rest.append(tex * SIZE)
			if row < ROWS - 1 and col < COLS - 1:
				indices.append_array(PackedInt32Array([i, i+1, i+COLS+1, i, i+COLS+1, i+COLS]))
			_bind(i, rest[i])
	points = rest.duplicate()
	_sampler.setup(self,true)


static func _oval(point: Vector2, center: Vector2, radii: Vector2) -> float:
	return 1.0 - smoothstep(0.45, 1.0, ((point - center) / radii).length())


static func _link(p: Vector2, a: Vector2, b: Vector2, core: float, edge: float) -> float:
	return 1.0 - smoothstep(core, edge, p.distance_to(Geometry2D.get_closest_point_to_segment(p, a, b)))


func _bind(i: int, p: Vector2) -> void:
	var x := p.x
	var y := p.y
	var room := 1.0 - smoothstep(991, 1079, y)
	var outside := maxf(1.0 - smoothstep(230, 300, x), smoothstep(706, 788, x))
	var h := 1.0 - smoothstep(357, 460, y)
	var part := smoothstep(291, 688, x)
	var chest := (1.0 - h) * (1.0 - smoothstep(552, 821, y)) * (1.0 - 0.88 * outside)
	var hang := maxf(_oval(p, Vector2(302,733), Vector2(73,294)),
		_oval(p, Vector2(679,679), Vector2(103,269)))
	hang *= smoothstep(481,623,y) * (1.0 - smoothstep(772,912,y))
	var coat := chest * (1.0 - hang)
	var across := part * 2.0 - 1.0
	_head.append(h)
	_lift.append(Vector2(-0.38 + 1.45 * across, -5.12 - 0.59 * across) * coat)
	_sleeve.append(Vector2(0.74 * across, -2.55) * hang)
	_weight.append(Vector2(-3.25 + 0.58 * part, 1.56 - 0.33 * part) * (coat + 0.68 * hang))
	_brace.append(Vector2(0.48 * across, -0.92 - 0.35 * part) * (coat + 0.48 * hang))

	# The raised index finger is registered to the jaw. From there the hand
	# leads into the cuff, a turning forearm, and the elbow below the shoulder.
	if y >= 334.0:
		var palm := _link(p, Vector2(482,400), Vector2(512,530), 43.0, 86.0)
		var fore := _link(p, Vector2(528,548), Vector2(666,773), 53.0, 104.0)
		var down := _link(p, Vector2(294,593), Vector2(218,944), 57.0, 96.0)
		down = maxf(down, _link(p, Vector2(217,935), Vector2(155,1087), 51.0, 83.0))
		down *= smoothstep(507,666,y)
		var raised := maxf(palm, fore) * smoothstep(335,368,y)
		var w := maxf(raised, down)
		if w > 0.0:
			_bent.append(i)
			_reach.append(Vector4(w, 1.0 - smoothstep(410,727,y), float(raised > 0.0), room))

	_bind_hair(i, p, outside, room)
	_bind_silk(i, p)


func _bind_hair(i: int, p: Vector2, outside: float, room: float) -> void:
	var x := p.x
	var y := p.y
	var side := -1.0 if x < 430.0 else 1.0
	# Main twin tails fan out on opposite sides of the sailor collar.
	var tail := outside * smoothstep(153, 1044, y)
	var seam := 532.0 + 0.00135 * (y - 683.0) * (y - 683.0)
	var lock := (1.0 - smoothstep(19,55,absf(x - seam))) * smoothstep(404,679,y)
	var ends := _oval(p, Vector2(342,395), Vector2(52,79))
	ends = maxf(ends, _oval(p, Vector2(561,387), Vector2(34,64)))
	var bead := _oval(p, Vector2(631,110), Vector2(58,70))
	bead = maxf(bead, _oval(p, Vector2(265,148), Vector2(35,46)))
	var tip := _oval(p, Vector2(195,158), Vector2(72,114))
	var span := maxf(tail, 0.36 * lock)
	var free := 0.22 * ends + 0.38 * tip + 0.07 * bead
	var gain := span + free
	if gain < 0.0001:
		return
	var delay := (y - 171.0) * 0.0049 + 0.39 * side + 0.005 * absf(x - 461.0)
	delay += 0.63 * lock + 0.53 * ends
	var tangent := Vector2(1.0, -0.17 * side * room)
	_hair.add(i, delay, tangent * (9.8 * gain), tangent * (6.7 * gain),
		Vector2(2.23, 1.43 * room) * gain)


func _bind_silk(i: int, p: Vector2) -> void:
	var y := p.y
	if y < 388.0 or y > 801.0:
		return
	# Shoulder loops are sewn down at their knots. The chest ribbon opens
	# below the dark clasp and finishes over the stationary belt.
	var near := _oval(p, Vector2(686,475), Vector2(88,122))
	var far := _oval(p, Vector2(305,493), Vector2(82,101))
	var centre := _oval(p, Vector2(400,685), Vector2(127,118))
	var strip := (near + far) * smoothstep(437,565,y)
	var flap := centre * smoothstep(584,728,y)
	var a := strip + flap
	if a < 0.0001:
		return
	var delay := (y - 420.0) * 0.015 + near * 0.88 + centre * 0.31
	_silk.add(i, delay, Vector2(4.15 * a, -2.04 * strip - 0.79 * flap),
		Vector2(2.81 * a, 2.48 * strip + 1.34 * flap), Vector2(1.02 * a, -0.88 * a))


func sample(p: Dictionary, raised: bool) -> void:
	var t := float(p.get("t", 0.0))
	var breath := clampf(float(p.get("breath", 0.0)), -1.0, 1.0)
	var neck := clampf(float(p.get("neck_breath", breath)), -1.0, 1.0)
	var elbow := clampf(float(p.get("hand_breath", breath)), -1.0, 1.0)
	var lean := clampf(float(p.get("lean", 0.0)), -1.0, 1.0)
	var reaction := clampf(float(p.get("reaction", 0.0)), 0.0, 1.0)
	var look: Vector2 = p.get("head", Vector2.ZERO)
	look = look.clamp(-Vector2.ONE, Vector2.ONE)
	var tilt := deg_to_rad(1.49 * look.x + 0.22 * look.y - 0.46 * lean + 0.10 * neck - 0.24 * reaction)
	var rot := Transform2D(tilt, Vector2.ZERO)
	var move := (Vector2(-0.69, -3.74) * neck + Vector2(-3.66, 1.83) * lean
		+ Vector2(-0.74, 0.91) * reaction + Vector2(2.84, 2.68) * look)
	var anchor := NECK + move
	var wind := clampf(float(p.get("wind", 0.0)), -1.4, 1.4)
	var hair := clampf(float(p.get("hair", 0.0)), 0.0, 1.5)
	var silk := clampf(float(p.get("scarf", 0.0)), 0.0, 1.5)
	var wrist := Vector2(-0.69, -2.59) * elbow + Vector2(-2.24, 1.45) * lean
	wrist += Vector2(-1.13, -0.69) * reaction + Vector2(0.82, 0.32) * look
	var dropped := Vector2(-1.49, -1.78) * elbow + Vector2(-1.50, 0.56) * lean
	dropped += Vector2(0.36, -0.19) * reaction
	var updated:=_sampler.sample(NECK,anchor,rot,wrist,breath,lean,elbow,reaction,neck,t,wind,hair,silk,raised,dropped)
	if updated.size()==rest.size():
		points=updated
		return
	else:
		points = rest.duplicate()
		for i in rest.size():
			var offset := _lift[i] * breath + _sleeve[i] * elbow + _weight[i] * lean + _brace[i] * reaction
			if _head[i] > 0.0:
				offset += (anchor + rot * (rest[i] - NECK) - rest[i]) * _head[i]
			points[i] += offset

		_hair.wave(points, t, wind, hair, -0.18 * lean + 0.072 * (elbow - neck))
		_silk.wave(points, t + 0.11, wind, silk, 0.14 * (elbow - breath))
	if not raised:
		return
	for j in _bent.size():
		var i := _bent[j]
		var w := _reach[j]
		var target := dropped
		if w.z > 0.0:
			target = wrist.lerp(anchor + rot * (rest[i] - NECK) - rest[i], w.y)
		target.y *= w.w
		points[i] = points[i].lerp(rest[i] + target, w.x)


func offset_at(src: Vector2) -> Vector2:
	var q := (src / SIZE).clamp(Vector2.ZERO, Vector2.ONE) * CELLS
	var x := clampi(int(q.x), 0, COLS - 2)
	var y := clampi(int(q.y), 0, ROWS - 2)
	var u := q.x - x
	var v := q.y - y
	var i := y * COLS + x
	var j := i + (1 if u >= v else COLS)
	var k := i + COLS + 1
	return ((points[i] - rest[i]) * (1.0 - maxf(u, v))
		+ (points[j] - rest[j]) * absf(u - v)
		+ (points[k] - rest[k]) * minf(u, v))
