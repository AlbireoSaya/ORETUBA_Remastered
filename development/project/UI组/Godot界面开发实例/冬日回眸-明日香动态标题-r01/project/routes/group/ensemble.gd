extends RefCounted
## Order shared by the facial and body controls: high centre, left, right, front.
## All envelopes are sampled in director time, not accumulated in the scene.
const BLINKS := [
	[0.80, 5.98, 10.45, 14.63, 19.77, 24.32, 29.85, 34.11, 37.42],
	[2.34, 7.84, 12.04, 17.58, 22.65, 26.31, 31.24, 36.72],
	[3.75, 8.91, 13.11, 16.74, 21.30, 25.06, 30.52, 35.51],
	[5.52, 9.78, 14.06, 18.88, 23.73, 28.24, 32.92, 38.67],
]
const PERIOD := [4.46, 4.99, 4.26, 4.82]
const START := [0.174, 0.619, 0.84, 0.39]
const INHALE := [0.364, 0.387, 0.338, 0.405]
const REST := [0.908, 0.927, 0.880, 0.952]
const MOOD := [0.32, 2.63, 5.07, 4.17]


static func probe(p: Dictionary, key: String) -> bool:
	return key in p.get("probe_keys", [])


static func amount(p: Dictionary, key: String) -> float:
	return float(p.get("amounts", {}).get(key, 0.0))


static func pulse(t: float, start: float, peak: float, hold: float, end: float) -> float:
	return smoothstep(start, peak, t) * (1.0 - smoothstep(hold, end, t))


static func lid(age: float) -> float:
	if age < 0.0 or age >= 0.420:
		return 0.0
	if age < 0.182:
		return smoothstep(0.0, 0.126, age)
	var f := (age - 0.182) / 0.238
	return (1.0 - smoothstep(0.0, 1.0, f)) * (1.0 - 0.40 * f * f)


static func latest(i: int, at: float) -> float:
	var epoch := floorf(at / 39.4) * 39.4
	var marks: Array = BLINKS[i]
	for j: int in range(marks.size() - 1, -1, -1):
		if epoch + float(marks[j]) <= at:
			return epoch + float(marks[j])
	return epoch - 39.4 + float(marks[-1])


static func expression(p: Dictionary, i: int) -> float:
	var input := float(p.get("smile", 0.0))
	if probe(p, "smile") or not p.has("amounts"):
		return clampf(input, 0.0, 1.0)
	var t := float(p.t)
	var phase := float(MOOD[i])
	var quiet := 0.132 + 0.096 * sin(t * (0.74 + 0.046 * i) - phase)
	var response := pulse(fposmod(t + 1.43 * phase, 13.65 + i * 1.3), 1.3, 2.24, 3.25, 5.18)
	var own := quiet + response * (0.51 if i == 0 else 0.36)
	return clampf(own * amount(p, "smile") + input * (0.58 if i == 0 else 0.45), 0.0, 1.0)


static func gaze(p: Dictionary, i: int) -> Vector2:
	var given: Vector2 = p.get("gaze", Vector2.ZERO)
	if probe(p, "gaze") or not p.has("amounts"):
		return given.clamp(-Vector2.ONE, Vector2.ONE)
	var t := float(p.t)
	var ph := float(MOOD[i])
	var cycle := fposmod(t + 1.33 * ph, 10.37 + i * 1.73)
	var glance := pulse(cycle, 2.13, 2.34, 3.29, 3.87)
	var return_look := pulse(cycle, 7.03, 7.31, 7.72, 8.18)
	var delta := Vector2(0.18 * sin(t * 1.30 - ph), 0.12 * sin(t * 0.78 + ph))
	var across := 1.0 if i == 1 or i == 3 else -1.0
	delta += Vector2(0.47 * across, -0.22) * glance + Vector2(-0.38 * across, 0.21) * return_look
	return (delta * amount(p, "gaze") + 0.66 * given).clamp(-Vector2.ONE, Vector2.ONE)


static func _breath(t: float, i: int) -> float:
	var ph := float(MOOD[i])
	var u := t / float(PERIOD[i]) + float(START[i])
	u += 0.032 * sin(t * (0.52 - i * 0.032) + ph) + 0.018 * sin(t * 0.83 - ph)
	var crest := float(INHALE[i])
	var depth := 0.85 + 0.098 * sin(0.46 * t + ph) + 0.044 * sin(0.78 * t - ph)
	var lift := pulse(fposmod(u, 1.0), 0.0, crest, crest + 0.034, float(REST[i]))
	return depth * (1.88 * lift - 0.88)


static func breathing(p: Dictionary, i: int) -> Vector4:
	# Shoulders, neck, distal sleeve, transfer of weight.
	var base := clampf(float(p.get("breath", 0.0)), -1.0, 1.0)
	if probe(p, "breath") or not p.has("amounts"):
		return Vector4(base, base, base, 0.0)
	var t := float(p.t)
	var ph := float(MOOD[i])
	var gain := amount(p, "breath")
	var shoulder := _breath(t, i)
	var neck := _breath(t - 0.124 - 0.017 * i, i)
	var elbow := _breath(t - 0.263 - 0.026 * i, i)
	var balance := 0.32 * sin(t * (0.72 - i * 0.049) - ph) + 0.11 * sin(t * 0.301 + ph)
	balance -= 0.202 * _breath(t - 0.35, i)
	return Vector4(clampf(gain * shoulder, -1.0, 1.0), clampf(gain * neck, -1.0, 1.0),
		clampf(gain * elbow, -1.0, 1.0), clampf(gain * balance, -1.0, 1.0))


static func attention(p: Dictionary, i: int) -> Vector4:
	var head: Vector2 = p.get("head", Vector2.ZERO)
	var smile := expression(p, i)
	if not probe(p, "head") and p.has("amounts"):
		var t := float(p.t)
		var ph := float(MOOD[i])
		var local := Vector2(0.255 * sin((0.86 - i * 0.06) * t + ph), 0.112 * sin(0.79 * t - ph))
		var attentive := pulse(fposmod(t + 1.3 * ph, 15.87), 3.9, 4.76, 5.14, 6.30)
		local.y += 0.25 * attentive + 0.16 * smile
		local.x -= 0.21 * attentive if i == 2 else -0.10 * attentive
		head = 0.54 * head + amount(p, "head") * local
	head = head.clamp(-Vector2.ONE, Vector2.ONE)
	return Vector4(head.x, head.y, smile, float(p.get("joy", 0.0)))
