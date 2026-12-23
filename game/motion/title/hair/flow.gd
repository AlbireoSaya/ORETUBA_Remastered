extends RefCounted

## 每个截面在高清像素坐标中的横向偏移。沿发束插值 48 个位置。
## 长度、阻尼、相邻丝束相位、强风偏转上限均随轮廓而异。
const STEPS := 48
const COUNT := 13
const STREAM := 0
const OUTER := 1
const CORNER := 6
const RIGHT := 7
const FLY := 10
const CHEEK := 11
const DELAY := [0.92, 1.09, 1.01, 1.08, 0.92, 1.14, 1.06, 1.10, 0.94, 0.86, 0.78, 0.72, 0.63]
const PHASE := [0.63, 0.0, 0.94, 1.70, 2.50, 3.45, -0.52, 0.72, 1.65, 2.95, 1.20, 0.26, 1.95]
const RANGE := [19.0, 32.0, 28.0, 28.0, 28.0, 23.0, 11.0, 17.0, 23.0, 26.0, 12.0, 6.7, 7.4]
const ROOT := [0.0, 0.022, 0.112, 0.112, 0.112, 0.112, 0.06, 0.07, 0.0, 0.0, 0.05, 0.02, 0.02]
var offsets := PackedFloat32Array()
var _bend := PackedFloat64Array()
var _velocity := PackedFloat64Array()
var _last_time := -1.0
var _last_wind := 0.0
var _last_strength := -1.0


func _init() -> void:
	offsets.resize(COUNT * STEPS)
	_bend.resize(COUNT * 3)
	_velocity.resize(COUNT * 3)


func _settle(wind: float) -> void:
	_bend.fill(wind)
	_velocity.fill(0.0)


func _step(wind: float, dt: float) -> void:
	# 受迫二阶系统。由发根到发尾逐节传递，末节欠阻尼，快速换向会略微回弹。
	var steps := maxi(1, int(ceil(dt * 120.0)))
	var h := dt / steps
	for step in steps:
		for lane in COUNT:
			var pull := wind
			for joint in 3:
				var j := lane * 3 + joint
				var rate: float = (16.0 - 3.8 * joint) / DELAY[lane]
				var loss := 0.88 - joint * 0.115
				var accel := (pull - _bend[j]) * rate * rate - 2.0 * loss * rate * _velocity[j]
				_velocity[j] += h * accel
				_bend[j] += h * _velocity[j]
				pull = _bend[j]


func advance(t: float, dt: float, wind: float, strength: float) -> bool:
	wind = clampf(wind, -1.0, 1.0)
	strength = clampf(strength, 0.0, 1.5)
	if t == _last_time and wind == _last_wind and strength == _last_strength:
		return false
	# 主控定格可改变风力或指定其他相位，此时直接取该相位的平衡位移。
	if _last_time < 0.0 or t < _last_time or dt > 0.25 or (dt <= 0.0 and (wind != _last_wind or t != _last_time)):
		_settle(wind)
	elif dt > 0.0:
		_step(wind, dt)
	_last_time = t
	_last_wind = wind
	_last_strength = strength
	for lane in COUNT:
		var base := lane * 3
		var phase: float = PHASE[lane]
		for i in STEPS:
			var q := float(i) / (STEPS - 1.0)
			if lane == STREAM:
				q = 1.0 - q
			var u := clampf((q - float(ROOT[lane])) / (1.0 - float(ROOT[lane])), 0.0, 1.0)
			var proximal := lerpf(_bend[base], _bend[base + 1], smoothstep(0.05, 0.68, u))
			var load_at_u := lerpf(proximal, _bend[base + 2], smoothstep(0.46, 1.0, u))
			var wave := 1.0 + 0.18 * sin(t * 2.24 - 5.05 * u + phase) + 0.10 * sin(t * 3.74 - 7.31 * u + 1.7 * phase)
			var weight := u * u * (1.95 - 0.95 * u)
			# 弧顶及横发的中段也受风，弯曲方向由风符号决定。
			if lane == STREAM:
				weight = smoothstep(0.0, 0.89, u) * (0.83 + 0.17 * u)
			elif lane == OUTER:
				weight += 0.34 * sin(PI * u)
			elif lane == FLY:
				weight = smoothstep(0.0, 0.76, u) * (1.0 - 0.93 * smoothstep(0.86, 1.0, u))
			elif lane == CHEEK or lane == CHEEK + 1:
				weight = smoothstep(0.0, 0.96, u)
			var drive := clampf(load_at_u * wave, -1.18, 1.18)
			var displacement := -strength * float(RANGE[lane]) * weight * drive
			offsets[lane * STEPS + i] = displacement if absf(displacement) > 0.0001 else 0.0
	return true
