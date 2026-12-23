extends RefCounted

const RNG_MODULUS := 1000000000
const MAX_VISIBLE_HISTORY := 64

var _random := PackedInt32Array()
var _index := 55
var _shifts := PackedVector2Array()
var _amplitude := 0
var _duration := 0
var _elapsed := -1.0


func _init(seed: int, amplitude: int, duration: int) -> void:
	_amplitude = amplitude
	_duration = duration
	_random.resize(55)
	var prior := posmod(seed, RNG_MODULUS)
	var next := 1
	_random[54] = prior
	for k in range(1, 55):
		var index := 21 * k % 55 - 1
		_random[index] = next
		next = posmod(prior - next, RNG_MODULUS)
		prior = _random[index]
	for _step in 3:
		_refresh()


func _refresh() -> void:
	for i in 24:
		_random[i] = posmod(_random[i] - _random[i + 31], RNG_MODULUS)
	for i in range(24, 55):
		_random[i] = posmod(_random[i] - _random[i - 24], RNG_MODULUS)


func _normalized_sample() -> float:
	if _index == 55:
		_refresh()
		_index = 0
	var value := _random[_index]
	_index += 1
	return float(value) / RNG_MODULUS - 0.5


func tick(delta_ms: float) -> bool:
	_elapsed = 0.0 if _elapsed < 0.0 else _elapsed + delta_ms
	if int(_elapsed) >= _duration:
		return false
	var scale: float = _amplitude * (1.0 - float(int(_elapsed)) / _duration)
	var offset := Vector2i(int(_normalized_sample() * scale), int(_normalized_sample() * scale))
	# The original full-rectangle copy crops the input twice for negative offsets.
	var shift := Vector2(offset.x * (2 if offset.x < 0 else 1), offset.y * (2 if offset.y < 0 else 1))
	for i in range(_shifts.size() - 1, -1, -1):
		var old := _shifts[i]
		if _covers_axis(shift.x, old.x) and _covers_axis(shift.y, old.y):
			_shifts.remove_at(i)
	_shifts.insert(0, shift)
	return true


func _covers_axis(next: float, old: float) -> bool:
	return next == 0.0 or (signf(next) == signf(old) and absf(next) <= absf(old))


func history() -> PackedVector2Array:
	return _shifts.duplicate()


func snapshot() -> Dictionary:
	return {"amplitude": _amplitude, "duration": _duration, "elapsed": _elapsed,
		"index": _index, "random": _random.duplicate(), "shifts": _shifts.duplicate()}


func restore(value: Dictionary) -> void:
	_amplitude = value.amplitude
	_duration = value.duration
	_elapsed = value.elapsed
	_index = value.index
	_random = value.random
	_shifts = value.shifts
