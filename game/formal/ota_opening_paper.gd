extends RefCounted
## OTA paper task update at native 0x403880, with the 55-word original recurrence.

const COUNT := 40
const UPDATE_SECONDS := 0.08
const MODULUS := 1000000000

var rows: Array[Dictionary] = []
var _words := PackedInt64Array()
var _index := 0
var _remainder := 0.0
var _size := Vector2i(800, 600)


func start(seed_value: int) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	var words := PackedInt64Array()
	words.resize(56)
	for i in range(1, 56):
		words[i] = rng.randi_range(0, MODULUS - 1)
	start_from_words(words, 0, Vector2i(800, 600))


func start_from_words(words: PackedInt64Array, index: int, dimensions: Vector2i) -> void:
	_size = dimensions
	_words = words.duplicate()
	_index = index
	_remainder = 0.0
	rows.clear()
	for i in COUNT:
		var sheet := _word() & 7
		var dy := _word() * 4e-9 + 4.3 * int(sheet >= 4) + 0.8 * sheet + 7.9
		var force := _unit()
		_word() # Initial tile selection precedes each particle's active-position setup.
		var x := _unit() * _size.x
		var y := _unit() * _size.y
		var frame := _word() % 24
		rows.append({"sheet": sheet, "frame": frame, "x": x, "y": y, "dx": 0.0, "dy": dy, "force": force})


func advance(delta: float) -> bool:
	_remainder += maxf(0.0, delta)
	var updated := false
	while _remainder + 0.000000001 >= UPDATE_SECONDS:
		_remainder = maxf(0.0, _remainder - UPDATE_SECONDS)
		for row: Dictionary in rows:
			row["x"] += row["dx"]
			row["y"] += row["dy"]
			row["dx"] = clampf(row["dx"] + row["force"], -3.0, 3.0)
			row["force"] = clampf(row["force"] + (_unit() - 0.5) * 0.6, -0.5, 0.5)
			if row["y"] >= _size.y:
				row["x"] = _unit() * _size.x
				row["y"] = 0.0
			row["frame"] = (int(row["frame"]) + 1) % 24
		updated = true
	return updated


func snapshot() -> Dictionary:
	return {"words": Array(_words), "index": _index, "remainder": _remainder, "rows": rows.duplicate(true)}


func restore(value: Dictionary) -> bool:
	var words: Variant = value.get("words")
	var index: Variant = value.get("index")
	var remainder: Variant = value.get("remainder")
	var particles: Variant = value.get("rows")
	if not words is Array or words.size() != 56 or not _integer_range(index, 0, 55) \
			or not _number(remainder) or remainder < 0 or remainder >= UPDATE_SECONDS \
			or not particles is Array or particles.size() != COUNT:
		return false
	for word: Variant in words:
		if not _integer_range(word, 0, MODULUS - 1):
			return false
	for row: Variant in particles:
		if not row is Dictionary or not _integer_range(row.get("sheet"), 0, 7) \
				or not _integer_range(row.get("frame"), 0, 23):
			return false
		for name: String in ["x", "y", "dx", "dy", "force"]:
			if not _number(row.get(name)):
				return false
	_words = PackedInt64Array(words)
	_index = int(index)
	_remainder = float(remainder)
	rows.assign(particles.duplicate(true))
	return true


func _unit() -> float:
	return _word() * 1e-9


func _word() -> int:
	_index += 1
	if _index > 55:
		for i in range(1, 25):
			_words[i] = posmod(_words[i] - _words[i + 31], MODULUS)
		for i in range(25, 56):
			_words[i] = posmod(_words[i] - _words[i - 24], MODULUS)
		_index = 1
	return _words[_index]


static func _number(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value))


static func _integer_range(value: Variant, first: int, last: int) -> bool:
	return _number(value) and floorf(value) == value and value >= first and value <= last
