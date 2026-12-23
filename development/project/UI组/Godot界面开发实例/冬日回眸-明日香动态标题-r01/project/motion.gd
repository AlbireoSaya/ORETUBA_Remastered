extends RefCounted

# Phase in seconds. Rest periods are deliberately unequal, including a quiet
# interval after each double blink. Changing cadence never speeds up the lids.
const LIDS := [0.80, 5.39, 9.58, 9.94, 14.37, 18.11, 22.82, 26.10, 31.75, 35.07]
# ASU21 keeps the same spacing except for the second half of the quick pair.
const SUMMER_LIDS := [0.80, 5.39, 9.58, 14.37, 18.11, 22.82, 26.10, 31.75, 35.07]
const SUMMER_BLINK := 0.420
const SMILES := [4.63, 17.98, 29.27, 45.15]
const DEFAULTS := {
	"blink": 1.0, "gaze": 1.0, "smile": 1.0, "head": 1.0, "breath": 1.0,
	"hair": 1.0, "scarf": 1.0, "wind": 1.0, "snow": 1.0, "mist": 1.0,
}
var amounts: Dictionary = DEFAULTS.duplicate()
var clock := 0.0
var speed := 1.0
var _blink_bias := 0.0
var _blink_at := -100.0
var _summer_blink_at := -100.0
var _summer_anchor := -INF
var _summer_start := -100.0
var _gust_at := -100.0
var _greeting_at := -100.0
var _summer_greeting_at := -100.0
var _hover := 0.0
var _wait := 1.90


func reset() -> void:
	amounts = DEFAULTS.duplicate()
	speed = 1.0
	_blink_bias = 0.0
	_blink_at = -100.0
	_summer_blink_at = -100.0
	_summer_anchor = -INF
	_summer_start = -100.0
	_gust_at = -100.0
	_greeting_at = -100.0
	_summer_greeting_at = -100.0
	_hover = 0.0
	_wait = 1.90


func set_amount(key: String, value: float) -> void:
	if not amounts.has(key):
		return
	if key == "blink":
		# Frequency edits move future cues, never the start of the current stroke.
		var old_rate: float = amounts.blink
		var anchor := _summer_mark(clock, old_rate)
		if anchor != _summer_anchor:
			_summer_anchor = anchor
			_summer_start = (anchor - _blink_bias) / old_rate if old_rate > 0.0 else -100.0
		_blink_bias += (float(amounts.blink) - value) * clock
	amounts[key] = value


func advance(dt: float, over_continue: bool) -> void:
	clock += dt
	if over_continue:
		_hover += dt
		if _hover >= _wait and clock - _greeting_at >= 12.0:
			_greeting_at = clock
			_summer_greeting(false)
			_hover = 0.0
			_wait = 16.8 + 1.7 * sin(clock)
	else:
		_hover = 0.0
		_wait = 1.90


func trigger(action: String, frozen: bool) -> void:
	match action:
		"blink":
			_blink_at = clock - (0.097 if frozen else 0.0)
			if frozen:
				_summer_blink_at = clock - 0.154
			elif _summer_blink_at <= clock and _summer_blink(clock) == 0.0:
				_summer_blink_at = _next_clear_blink(clock)
		"gust":
			_gust_at = clock - (0.88 if frozen else 0.0)
		"greeting":
			_greeting_at = clock - (0.83 if frozen else 0.0)
			_summer_greeting(frozen)


func _summer_greeting(frozen: bool) -> void:
	if frozen:
		_summer_greeting_at = clock - 0.83
		return
	if clock < _summer_greeting_at + 2.12:
		return
	# A smile cannot take over an eyelid already in flight. Its first closed-eye
	# frame must stay beyond the 420 ms stroke and the 320 ms recovery window.
	var cue := clock
	if _summer_blink(clock) > 0.0:
		var start := _summer_blink_at if _summer_lid(clock - _summer_blink_at) > 0.0 else _summer_natural_start(clock)
		cue = maxf(cue, start + SUMMER_BLINK + 0.32 - 0.25 + 0.01)
	_summer_greeting_at = cue
	if _summer_blink_at >= clock:
		_summer_blink_at = _next_clear_blink(_summer_blink_at)


func _bump(x: float, begin: float, top: float, hold: float, end: float) -> float:
	return smoothstep(begin, top, x) * (1.0 - smoothstep(hold, end, x))


func _lid(elapsed: float) -> float:
	return _bump(elapsed, 0.0, 0.078, 0.121, 0.265)


func _blink(t: float, summer: bool) -> float:
	if summer:
		return _summer_blink(t)
	var b := _lid(t - _blink_at)
	var rate: float = amounts.blink
	if rate > 0.0:
		var age := fposmod(t * rate + _blink_bias, 39.40)
		for mark: float in LIDS:
			var elapsed := (age - mark) / rate
			if elapsed < 0.0 or elapsed > 0.265:
				continue
			b = maxf(b, _lid(elapsed))
	return b


func _summer_mark(t: float, rate: float) -> float:
	var phase := t * rate + _blink_bias
	var epoch := floorf(phase / 39.40) * 39.40
	for i in range(SUMMER_LIDS.size() - 1, -1, -1):
		var mark: float = epoch + SUMMER_LIDS[i]
		if phase >= mark:
			return mark
	return epoch - 39.40 + SUMMER_LIDS[-1]


func _next_clear_blink(t: float) -> float:
	if amounts.smile <= 0.0:
		return t
	# An interactive smile can lead into a scheduled one or vice versa.
	# Check both windows again after moving a queued manual blink.
	var epoch := floorf(t / 53.30) * 53.30
	var first := t
	for pass_index in 2:
		for cue: float in SMILES:
			var begin := epoch + cue
			if first + SUMMER_BLINK + 0.18 > begin and first < begin + 1.38:
				first = begin + 1.38
		if first + SUMMER_BLINK + 0.18 > _summer_greeting_at + 0.25 and first < _summer_greeting_at + 1.64:
			first = _summer_greeting_at + 1.64
	return first


func _summer_lid(elapsed: float) -> float:
	if elapsed <= 0.0 or elapsed >= SUMMER_BLINK:
		return 0.0
	# 126 ms down, 56 ms resting, 238 ms up. The last little lift lingers.
	if elapsed <= 0.182:
		return smoothstep(0.0, 0.126, elapsed)
	var u := (elapsed - 0.182) / (SUMMER_BLINK - 0.182)
	return (1.0 - smoothstep(0.0, 1.0, u)) * (1.0 - 0.40 * u * u)


func _summer_natural_start(t: float) -> float:
	var rate: float = amounts.blink
	if rate <= 0.0:
		return -100.0
	var mark := _summer_mark(t, rate)
	return _summer_start if mark == _summer_anchor else (mark - _blink_bias) / rate


func _summer_blink(t: float) -> float:
	if amounts.smile > 0.0 and _joy(t) > 0.0:
		return 0.0
	var manual := _summer_lid(t - _summer_blink_at)
	var begin := _summer_natural_start(t)
	if t - begin > SUMMER_BLINK or begin < _summer_blink_at + 0.8 and begin >= _summer_blink_at:
		return manual
	if amounts.smile > 0.0 and (_joy(begin - 0.32) > 0.0 or _joy(begin + 0.74) > 0.0):
		return manual
	return maxf(manual, _summer_lid(t - begin))


func _joy(t: float) -> float:
	var phase := fposmod(t, 53.30)
	var result := _bump(t - _summer_greeting_at, 0.25, 0.57, 1.03, 1.44)
	for start: float in SMILES:
		result = maxf(result, _bump(phase - start, 0.0, 0.31, 0.78, 1.18))
	return result


func _summer_lift(t: float) -> float:
	# This is a displacement, not an extra oscillator per body part. A shoulder
	# leads the same breath into the neck and the bent arm a fraction later.
	var time := t / 4.63 + 0.129 + 0.034 * sin(t * 0.515 + 0.40) + 0.018 * sin(t * 0.839 + 0.60)
	var phase := fposmod(time, 1.0)
	var depth := 0.84 + 0.108 * sin(0.472 * t + 0.47) + 0.058 * sin(0.837 * t + 0.94)
	var lift := _bump(phase, 0.0, 0.362, 0.399, 0.906)
	var laugh := clampf(_joy(t - 0.24) * amounts.smile, 0.0, 1.0)
	var value := (1.88 * lift - 0.88) * depth - 0.098 * laugh
	return clampf(value * amounts.breath, -1.0, 1.0)


func _summer_pose(p: Dictionary, t: float, head: Vector2, nod: float, glance: float, gust: float) -> void:
	var neck := _summer_lift(t - 0.16)
	var elbow := _summer_lift(t - 0.24)
	var sway := 0.348 * sin(t * 0.742 - 0.60) + 0.113 * sin(t * 0.337 + 0.21)
	var weight := sway * float(amounts.breath) - 0.238 * _summer_lift(t - 0.37)
	var smile := clampf(_joy(t - 0.075) * amounts.smile, 0.0, 1.0)
	var brace := 0.76 * smoothstep(0.09, 0.97, gust) * minf(1.0, amounts.wind)
	var reaction := 1.0 - (1.0 - 0.88 * smile) * (1.0 - brace)
	head.x += -0.18 * brace + 0.096 * smile
	head.y = (0.099 * sin(0.73 * t - 0.31) + 0.062 * sin(0.442 * t + 0.83)
		+ 0.284 * nod + 0.189 * smile + 0.080 * glance + 0.105 * brace - 0.093 * neck)
	p.head = (head * float(amounts.head)).clamp(-Vector2.ONE, Vector2.ONE)
	p.breath = _summer_lift(t)
	p.neck_breath = neck
	p.hand_breath = elbow
	p.lean = clampf(weight, -1.0, 1.0)
	p.reaction = reaction


func sample(t: float, dt: float, summer: bool, wire: bool) -> Dictionary:
	# A gently uneven 4.7 s breath, with a longer, softer exhalation.
	var cycle := t / 4.70 + 0.188 + 0.024 * sin(t * 0.497) + 0.015 * sin(t * 0.318)
	var phase := fposmod(cycle, 1.0)
	var out := (phase - 0.44) / 0.56
	var breath := -cos(PI * phase / 0.44) if out < 0.0 else cos(PI * out)
	breath *= 0.92 + 0.065 * sin(0.469 * t + 1.1)
	var fog := _bump(out, 0.0, 0.229, 0.298, 0.945)
	var greeting := t - (_summer_greeting_at if summer else _greeting_at)
	var hello := _bump(greeting, 0.0, 0.50, 1.16, 2.12)
	var look := _bump(greeting, 0.0, 0.29, 0.86, 1.74)
	var nod := _bump(greeting, 0.17, 0.72, 0.80, 1.65)
	var joy := _joy(t) if summer else 0.0
	var blink := _blink(t, summer)
	var opener := 1.0 - smoothstep(0.20, 1.06, t)
	var glance := _bump(fposmod(t, 11.70), 3.47, 3.85, 4.22, 4.79)
	var gaze := Vector2(
		0.158 * sin(t * 1.31) + 0.123 * sin(t * 0.426) - 0.49 * opener + 0.28 * look,
		-0.113 * cos(t * 0.78) + 0.18 * opener + 0.28 * look
	)
	gaze += Vector2(-0.35, -0.15) * glance
	gaze.x *= -1.0 if summer else 1.0
	var smile := 0.15 + 0.10 * sin(0.84 * t - 0.7) + 0.041 * sin(1.74 * t + 0.3)
	smile += 0.48 * _bump(t, 0.71, 1.64, 2.14, 3.52)
	smile += 0.36 * _bump(fposmod(t, 13.78), 6.70, 7.80, 8.75, 10.64) + 0.68 * hello
	smile += 0.40 * joy
	var head := Vector2(
		0.23 * sin(0.858 * t - 0.67) + 0.17 * sin(0.43 * t + 0.89) - 0.41 * opener,
		0.13 * sin(1.06 * t + 0.18) - 0.23 * breath + 0.31 * nod + 0.175 * joy
	)
	head.x += 0.22 * look + 0.064 * gaze.x
	head.x *= -1.0 if summer else 1.0
	var wind := 0.340 + 0.143 * sin(1.046 * t + 0.31) + 0.096 * sin(1.94 * t - 0.74)
	wind += 0.054 * sin(3.07 * t + 1.76)
	var gust := maxf(_bump(fposmod(t, 16.69), 1.98, 2.96, 3.31, 5.60),
		_bump(fposmod(t, 27.85), 10.65, 11.76, 12.32, 14.4))
	gust = maxf(gust, _bump(t - _gust_at, 0.0, 0.73, 1.04, 2.94))
	wind -= 0.33 * _bump(fposmod(t, 18.06), 7.30, 8.21, 8.46, 9.52)
	wind = lerpf(wind, 0.95 + 0.04 * sin(5.6 * t), gust)
	var bounds := Vector2.ONE
	var p := {
		"t": t, "dt": dt, "summer": summer, "wire": wire,
		"blink": blink, "joy": clampf(joy * amounts.smile, 0.0, 1.0),
		"gaze": (gaze * float(amounts.gaze)).clamp(-bounds, bounds),
		"smile": clampf(smile * amounts.smile, 0.0, 1.0),
		"head": (head * float(amounts.head)).clamp(-bounds, bounds),
		"breath": clampf(breath * amounts.breath, -1.0, 1.0),
		"exhale": fog, "wind": clampf(wind * amounts.wind, -1.0, 1.0),
		"hair": amounts.hair, "scarf": amounts.scarf, "snow": amounts.snow,
		"mist": amounts.mist, "mouth_offset": Vector2.ZERO,
	}
	if summer:
		_summer_pose(p, t, head, nod, glance, gust)
	return p
