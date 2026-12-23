extends "res://motion/title/pose/pose.gd"
## ASU21. The hat, fingertips and face share one rotation about the neck.
## Each silk strip has its own cross sections and travel delay. Positive wind goes right.

const BODICE := [
	Vector3(100, 215, 386), Vector3(144, 194, 435), Vector3(175, 176, 436),
	Vector3(225, 173, 430), Vector3(270, 188, 432), Vector3(325, 221, 414)
]
# The left arm is suspended from the near shoulder. The wider last three
# sections carry the fingers as one piece, clear of the leaf and the hem.
const FREE_ARM := [
	Vector3(166, 188, 267), Vector3(228, 175, 290), Vector3(304, 174, 282),
	Vector3(360, 158, 259), Vector3(415, 145, 247), Vector3(468, 124, 246),
	Vector3(498, 108, 256), Vector3(526, 108, 256), Vector3(555, 122, 243),
	Vector3(591, 144, 232)
]
# The upper contour follows the open weave, the crown, then the knot above
# the fingers. The blue corner beyond the left tip does not follow the hat.
const HAT := [
	Vector3(0, 145, 158), Vector3(29, 111, 158), Vector3(62, 88, 158),
	Vector3(119, 73, 158), Vector3(164, 38, 164), Vector3(201, 28, 175),
	Vector3(231, 9, 179), Vector3(290, 4, 179), Vector3(323, -6, 154),
	Vector3(360, 43, 112), Vector3(412, 57, 112)
]

# Prebound at the same indices as the inherited shoulder and rotation channels.
var _neck_lift := PackedVector2Array()
var _hand_lift := PackedVector2Array()
var _balance := PackedVector2Array()
var _brace := PackedVector2Array()
var _last_follow := Vector4(INF, INF, INF, INF)


func _configure() -> void:
	_pivot = Vector2(269, 189)
	_mouth = Vector2(245, 149)
	_roll = Vector2(1.22, 0.27)


func _bind(i: int, p: Vector2) -> void:
	var x := p.x
	var y := p.y
	if x > 611.0 or y > 591.0 or (y > 325.0 and (x < 106.0 or x > 282.0)):
		return
	# The left cloud bank sits immediately below the openwork brim.
	var brim := smoothstep(139, 221, x)
	var hat := _profile(x, HAT)
	var head := smoothstep(hat.x - 57.0, hat.x + 1.0, y) * (1.0 - smoothstep(335, 440, x))
	head *= 1.0 - smoothstep(hat.y, hat.y + 40.0 + 13.0 * brim, y)

	# A two-link chain transfers the fingertip hold to the elbow and the near shoulder.
	var hand := Vector2(303, 59)
	var elbow := Vector2(439, 155)
	var forearm := Geometry2D.get_closest_point_to_segment(p, hand, elbow)
	var upper_arm := Geometry2D.get_closest_point_to_segment(p, elbow, Vector2(309, 145))
	var reach := clampf(forearm.distance_to(hand) / hand.distance_to(elbow), 0.0, 1.0)
	var link := 1.0 - smoothstep(22, 52, p.distance_to(forearm))
	var arm := maxf(link, 1.0 - smoothstep(20, 51, p.distance_to(upper_arm)))
	head = maxf(head, link * lerpf(1.0, 0.18, smoothstep(0.14, 1.0, reach)))
	_bind_body(i, p, head, arm)

	if x < 390.0 or y > 207.0:
		return
	# The high tip at (550,104) and the low tip at (512,171) both meet thin
	# locks. Keep a continuous pressure field through the gaps. The two
	# strip waves crossfade between their crests and follow the lock tangent.
	var blend := smoothstep(54, 118, y)
	var high := (1.0 - blend) * smoothstep(390, 481, x) * (1.0 - smoothstep(531, 611, x))
	var low := blend * smoothstep(405, 501, x) * (1.0 - smoothstep(510, 575, x))
	var lower_edge := 105.0 + 25.0 * smoothstep(400, 510, x)
	low *= 1.0 - smoothstep(lower_edge, lower_edge + 79.0, y)
	if high > 0.0:
		var u := clampf((x - 391.0) / 177.0, 0.0, 1.0)
		var room := sin(PI * 0.5 * minf(1, y / 58.0))
		var push := Vector2(4.80, (-2.69 + 1.12 * blend) * room)
		var sway := Vector2(0.56, (3.55 - 2.97 * blend) * room)
		var flutter := Vector2(0.83, -0.45 * room)
		_fabric(i, push * high, sway * high, flutter * high, 5.20 * u)
	if low > 0.0:
		var u := clampf((x - 401.0) / 142.0, 0.0, 1.0)
		var free := 1.0 - smoothstep(106, 168, y)
		var push := Vector2(4.26, -1.40 - 1.02 * free)
		var sway := Vector2(-0.69, 0.43 + 2.47 * free)
		var flutter := Vector2(0.77, -0.44 * free)
		_fabric(i, push * low, sway * low, flutter * low, 4.71 * u + 1.31)


func _bind_body(i: int, p: Vector2, head: float, raised: float) -> void:
	var x := p.x
	var y := p.y
	var torso := _band(x, _profile(y, BODICE), 51.0) * smoothstep(94, 162, y)
	torso *= 1.0 - smoothstep(227, 325, y)
	var hanging := _band(x, _profile(y, FREE_ARM), 34.0)
	hanging *= smoothstep(164, 229, y) * (1.0 - smoothstep(546, 591, y))
	var support := maxf(torso, maxf(hanging, raised))
	if support == 0.0 and head == 0.0:
		return

	# The near shoulder lifts more than the far shoulder. Carry the neckline
	# and pendant together. The response tapers at the belt, above the skirt.
	var across := smoothstep(218, 348, x)
	var lift := Vector2(-1.87 + 2.76 * across, -3.64 + 0.85 * across)
	var balance := Vector2(-2.16 + 0.53 * across, 1.58 - 0.56 * across)
	var brace := Vector2(-0.28 + 0.39 * across, -0.65 - 0.73 * across)

	# From the elbow down, let the arm hang under gravity. The wrist lags
	# the shoulder and swings a little less; there is no isolated wrist bend.
	var elbow := smoothstep(220, 375, y)
	var wrist := smoothstep(331, 494, y)
	var pendulum := Vector2(-1.87 + 1.03 * elbow + 0.73 * wrist, -3.64 + 1.34 * elbow + 0.79 * wrist)
	lift = lift.lerp(pendulum, hanging)
	balance = balance.lerp(Vector2(-2.12 + 0.67 * elbow, 1.58 - 0.88 * elbow), hanging)
	brace = brace.lerp(Vector2(-0.28, -0.65) * (1.0 - 0.68 * elbow), hanging)
	var follow := (0.34 * elbow + 0.53 * wrist) * hanging

	# The raised elbow folds inward in the wind. Pressure eases off towards
	# the fingers so the contact patch, brim, eyes and mouth share one pose.
	var reach := smoothstep(318, 441, x)
	lift = lift.lerp(Vector2(0.48 + 0.85 * reach, -2.72 + 0.68 * reach), raised)
	balance = balance.lerp(Vector2(-1.96 + 0.67 * reach, 1.03 - 0.27 * reach), raised)
	brace = brace.lerp(Vector2(-0.25 - 1.49 * reach, -1.21 - 1.18 * reach), raised)
	follow = lerpf(follow, 0.15 + 0.69 * reach, raised)
	var body := (1.0 - head) * support
	var trim := Vector2(smoothstep(0, 26, x), minf(1.0, y / 30.0) * (0.62 + 0.38 * smoothstep(20, 174, x)))
	var neck := Vector2(-1.29, -2.64) * head
	_joint(i, p, head, lift * body * (1.0 - follow), Vector2(2.27, 0.45), Vector2(0.27, 2.36), trim)
	_neck_lift.append(neck * 0.88 * trim)
	_hand_lift.append((neck * 0.12 + lift * body * follow) * trim)
	_balance.append((Vector2(-2.39, 1.41) * head + balance * body) * trim)
	_brace.append((Vector2(-0.94, 0.64) * head + brace * body) * trim)


func apply_frame(p: Dictionary) -> void:
	# All timing belongs to the director. A held frame or a seek reconstructs
	# the same pose without integrating any spring or reading a wall clock.
	var breath := clampf(float(p.get("breath", 0.0)), -1.0, 1.0)
	var neck := clampf(float(p.get("neck_breath", breath)), -1.0, 1.0)
	var hand := clampf(float(p.get("hand_breath", breath)), -1.0, 1.0)
	var lean := clampf(float(p.get("lean", 0.0)), -1.0, 1.0)
	var reaction := clampf(float(p.get("reaction", 0.0)), 0.0, 1.0)
	var follow := Vector4(neck, hand, lean, reaction)
	var prev := _last
	var prev_t := _last_time
	var prev_wire := _wire
	if follow != _last_follow:
		_last_time = INF # invalidate the base cache even if only a delayed joint moved
	super.apply_frame(p)
	if follow == _last_follow and prev == _last and prev_t == _last_time and prev_wire == _wire:
		return
	_last_follow = follow
	# Replace the base head angle with one combined rotation about the neck.
	# Adding two displacement rotations would introduce an unintended scale.
	var base := deg_to_rad(_roll.dot(Vector2(_last.x, _last.y)))
	var tilt := base + deg_to_rad(-0.38 * lean - 0.31 * reaction + 0.09 * neck)
	var s := sin(tilt) - sin(base)
	var c := cos(tilt) - cos(base)
	for j in _joints.size():
		_points[_joints[j]] += (_neck_lift[j] * neck + _hand_lift[j] * hand
			+ _balance[j] * lean + _brace[j] * reaction + _tangent[j] * s + _radial[j] * c)
