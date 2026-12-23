extends RefCounted
## Anatomical controls, in the coordinate frame of the individual portrait.
## The four influence fields are sampled at bind time, never per rendered pixel.
const COLS := 81
const ROWS := 61
const STEP := 10.0
var pivot: Vector2
var mouth: Vector2
var axis: Vector2
var scale: float
var roll: float
var bias: float
var phase: float
var secondary := false

# An ellipse has an oriented core of constant weight and a smooth outer band.
var skull: Array = []
var coat: Array = []
var limb: Array = []
var pin: Array = []
var cuts: Array = []
var ids := PackedInt32Array()
var _chest := PackedVector2Array()
var _neck := PackedVector2Array()
var _hand := PackedVector2Array()
var _weight := PackedVector2Array()
var _react := PackedVector2Array()
var _turn := PackedVector2Array()
var _sin := PackedVector2Array()
var _cos := PackedVector2Array()


func _init(neck: Vector2, lips: Vector2, up: Vector2, amount: float, degrees: float, asymmetry: float, delay: float = -1.0) -> void:
	pivot = neck
	mouth = lips
	axis = up.normalized()
	scale = amount
	roll = degrees
	bias = asymmetry
	phase = delay
	secondary = delay >= 0.0


static func oval(x: float, y: float, rx: float, ry: float, degrees: float = 0.0, gain: float = 1.0, core: float = 0.56) -> Array:
	return [Vector2(x, y), Vector2(rx, ry), deg_to_rad(degrees), gain, core]


static func _field(ellipses: Array) -> PackedFloat32Array:
	var field := PackedFloat32Array()
	field.resize(COLS * ROWS)
	for e: Array in ellipses:
		var center: Vector2 = e[0]
		var radii: Vector2 = e[1]
		var u := Vector2.from_angle(e[2])
		var v := Vector2(-u.y, u.x)
		var ext := u.abs() * radii.x + v.abs() * radii.y
		var min_xy := ((center - ext) / STEP).floor().max(Vector2.ZERO)
		var max_xy := ((center + ext) / STEP).ceil().min(Vector2(COLS-1, ROWS-1))
		u /= radii.x
		v /= radii.y
		for row in range(int(min_xy.y), int(max_xy.y) + 1):
			for col in range(int(min_xy.x), int(max_xy.x) + 1):
				var d := Vector2(col * STEP, row * STEP) - center
				var radius := Vector2(u.dot(d), v.dot(d)).length()
				var j := row * COLS + col
				field[j] = maxf(field[j], (1.0 - smoothstep(e[4], 1.0, radius)) * e[3])
	return field


func bind_sheet(rest: PackedVector2Array) -> void:
	var head := _field(skull)
	var trunk := _field(coat)
	var arm := _field(limb)
	var fixed := _field(pin)
	var side := Vector2(-axis.y, axis.x)
	for i in rest.size():
		if head[i] + trunk[i] + arm[i] == 0.0:
			continue
		var pt := rest[i]
		var w := 1.0 - fixed[i]
		# Projected clearances from the counter, door jamb, desk, etc.
		for cut: Vector4 in cuts:
			w *= smoothstep(cut.z, cut.z + cut.w, pt.x * cut.x + pt.y * cut.y)
		if w < 0.00001:
			continue
		var trim := Vector2(smoothstep(0.0, 73.0, minf(pt.x, 800.0 - pt.x)),
			smoothstep(0.0, 76.0, minf(pt.y, 600.0 - pt.y)))
		var h := head[i] * w
		var g := arm[i] * (1.0 - head[i]) * w
		var b := trunk[i] * (1.0 - arm[i]) * (1.0 - head[i]) * w
		var spread := clampf((pt - pivot).dot(side) / 133.0, -1.0, 1.0)
		var brace := axis * (3.55 + bias * spread) + side * (1.02 * spread)
		var reach := (pt - pivot) * h
		ids.append(i)
		_chest.append(brace * b * trim * scale)
		_neck.append((axis * 2.68 + side * (bias * 0.78)) * h * trim * scale)
		_hand.append((axis * 1.86 + side * (0.27 * bias)) * g * trim * scale)
		_weight.append((side * -2.12 - axis * 1.31) * (h + b * 0.73 + g * 0.52) * trim * scale)
		_react.append((axis * (b * 0.79 - h * 0.65 + g * 0.52) - side * (h * 0.68)) * trim * scale)
		_turn.append(Vector2(2.43, 2.33) * h * trim * scale)
		_sin.append(Vector2(-reach.y, reach.x) * trim)
		_cos.append(reach * trim)


func _partner_lift(t: float) -> float:
	var cycle := fposmod(t / (4.96 + phase * 0.74) + phase + 0.024 * sin(0.82 * t + phase), 1.0)
	var rise := smoothstep(0.0, 0.375, cycle) * (1.0 - smoothstep(0.415, 0.936, cycle))
	return (1.90 * rise - 0.90) * (0.87 + 0.083 * sin(t * 0.53 - phase))


func move_sheet(points: PackedVector2Array, p: Dictionary) -> void:
	var b := clampf(float(p.get("breath", 0.0)), -1.0, 1.0)
	var n := clampf(float(p.get("neck_breath", b)), -1.0, 1.0)
	var a := clampf(float(p.get("hand_breath", b)), -1.0, 1.0)
	var l := clampf(float(p.get("lean", 0.0)), -1.0, 1.0)
	var r := clampf(float(p.get("reaction", 0.0)), 0.0, 1.0)
	var look: Vector2 = p.get("head", Vector2.ZERO)
	look = look.clamp(-Vector2.ONE, Vector2.ONE)
	var probe: Array = p.get("probe_keys", [])
	if probe.has("breath"):
		if not probe.has("neck_breath"):
			n = b
		if not probe.has("hand_breath"):
			a = b
	elif secondary and p.has("amounts"):
		# A separate person has a slower cycle and a different inhale onset.
		# Test poses may explicitly drive both actors to the same extreme.
		var t := float(p.get("t", 0.0))
		var gain: Dictionary = p.amounts
		var depth := clampf(float(gain.get("breath", 1.0)), 0.0, 1.5)
		b = clampf(_partner_lift(t) * depth, -1.0, 1.0)
		n = clampf(_partner_lift(t - 0.19) * depth, -1.0, 1.0)
		a = clampf(_partner_lift(t - 0.30) * depth, -1.0, 1.0)
		l = (0.36 * sin(0.61 * t + 2.0 * phase) - 0.15 * n) * depth
		look = Vector2(0.21 * sin(0.72 * t + phase), 0.12 * cos(0.59 * t)) * float(gain.get("head", 1.0))
		r *= 0.18
	var angle := deg_to_rad(roll * (look.x + 0.18 * look.y - 0.28 * l + 0.08 * n - 0.20 * r))
	var s := sin(angle)
	var c := cos(angle) - 1.0
	for j in ids.size():
		points[ids[j]] += (_chest[j] * b + _neck[j] * n + _hand[j] * a + _weight[j] * l
			+ _react[j] * r + _turn[j] * look + _sin[j] * s + _cos[j] * c)
