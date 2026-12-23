extends "res://formal/ota_original_quake.gd"
## OTA full-screen quake parameters and RNG from 3233's native screen samples.

var _amplitude_y := 0
var _subtype := 0
var _reverse_sample := true
var black_border := false
var offset := Vector2i.ZERO


func _init(seed: int, x: int, milliseconds: int, y: Variant = null, subtype := 0, black := false) -> void:
	super(seed, x, milliseconds)
	_amplitude_y = x if y == null else int(y)
	_subtype = subtype
	black_border = black


func tick(delta_ms: float) -> bool:
	_elapsed = 0.0 if _elapsed < 0.0 else _elapsed + delta_ms
	var elapsed := int(_elapsed)
	if _duration > 0 and elapsed >= _duration:
		offset = Vector2i.ZERO
		_shifts.clear()
		return false
	var decay := 1.0 if _duration == 0 else 1.0 - float(elapsed) / _duration
	if _subtype == 0:
		var x := _normalized_sample()
		var y := _normalized_sample()
		if _amplitude > _amplitude_y:
			x = (x + 0.5) * (-1.0 if _reverse_sample else 1.0)
		elif _amplitude_y > _amplitude:
			y = (y + 0.5) * (-1.0 if _reverse_sample else 1.0)
		_reverse_sample = not _reverse_sample
		offset = Vector2i(int(x * _amplitude * decay), int(y * _amplitude_y * decay))
	else:
		var angle := posmod(int(float(_subtype * 256 * elapsed) / _duration) - 128, 512)
		var word := int(cos(float(angle) * TAU / 512.0) * 65536.0)
		offset = Vector2i(int(float((_amplitude * word) >> 16) * decay), int(float((_amplitude_y * word) >> 16) * decay))
	var shift := Vector2(offset.x * (2 if offset.x < 0 else 1), offset.y * (2 if offset.y < 0 else 1))
	if black_border:
		_shifts = PackedVector2Array([shift])
		return true
	for i in range(_shifts.size() - 1, -1, -1):
		var old := _shifts[i]
		if _covers_axis(shift.x, old.x) and _covers_axis(shift.y, old.y):
			_shifts.remove_at(i)
	_shifts.insert(0, shift)
	return true


func snapshot() -> Dictionary:
	return super.snapshot().merged({"amplitude_y": _amplitude_y, "subtype": _subtype,
		"reverse_sample": _reverse_sample, "black_border": black_border, "offset": offset})


func restore(value: Dictionary) -> void:
	super.restore(value)
	_amplitude_y = int(value.get("amplitude_y", _amplitude))
	_subtype = int(value.get("subtype", 0))
	_reverse_sample = bool(value.get("reverse_sample", true))
	black_border = bool(value.get("black_border", false))
	offset = value.get("offset", Vector2i.ZERO)


static func recipe(opcode: int, values: Array) -> Dictionary:
	if opcode == 105 and values.size() == 6 and values[3] == null \
			and values[4] in [null, 0, 200] and values[5] == 1 \
			and values[0] is int and values[0] >= 0 and values[1] is int and values[1] >= 0 \
			and values[2] is int and values[2] >= 0:
		return {"x": values[0], "y": values[1], "duration_ms": values[2],
			"subtype": 0, "black_border": values[4] == 200}
	if opcode == 106 and values.size() == 7 and values.slice(4) == [null, null, 1] \
			and values[0] is int and values[1] is int and values[2] is int and values[2] > 0 \
			and values[3] is int and values[3] > 0:
		return {"x": values[0], "y": values[1], "duration_ms": values[3],
			"subtype": values[2], "black_border": false}
	return {}
