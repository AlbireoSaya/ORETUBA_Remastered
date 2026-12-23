extends "res://formal/ota_opening_paper.gd"

const PAPER := 0
const LIGHT := 1
const SNOW := 2
const FRAMES := [24, 5, 1]
const CELLS := [[8, 8, 8, 8, 16, 16, 16, 16], [16, 24, 32], [6, 8, 10, 12, 14]]

var family: int
var updates := 0
var finishing := false
var _cell_sizes: Array


func begin(kind: int, amount: int, spread: bool, dimensions: Vector2i, seed_value: int) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	var words := PackedInt64Array()
	words.resize(56)
	for i in range(1, 56):
		words[i] = rng.randi_range(0, MODULUS - 1)
	begin_from_words(kind, amount, spread, dimensions, words, 0)


func begin_from_words(kind: int, amount: int, spread: bool, dimensions: Vector2i,
		words: PackedInt64Array, index: int, cell_sizes: Array = []) -> void:
	family = kind
	_cell_sizes = CELLS[kind] if cell_sizes.is_empty() else cell_sizes
	_size = dimensions
	_words = words.duplicate()
	_index = index
	_remainder = 0.0
	rows.clear()
	updates = 0
	finishing = false
	for particle in amount:
		var row := _make_row()
		if spread:
			_spawn(row, true)
		rows.append(row)
	if not spread:
		_spawn(rows.front(), false)


func _make_row() -> Dictionary:
	var cell_count: int = CELLS[family].size()
	var sheet := _word() % cell_count
	var row := {"sheet": sheet, "frame": 0, "x": 0.0, "y": 0.0, "dx": 0.0, "dy": 0.0,
		"force": 0.0, "active": false, "alpha_phase": 0, "alpha": 255}
	match family:
		PAPER:
			row.dy = _word() * 4e-9 + 4.3 * int(sheet >= 4) + 0.8 * sheet + 7.9
			row.force = _unit()
			row.frame = _word() % 24
		LIGHT:
			row.dx = _unit() * 0.2 + sheet * 0.8 + 1.9
			if _word() & 1:
				row.dx = -row.dx
			row.dy = _unit() * 2.0 + sheet * 0.8 + 1.9
			row.force = _unit()
			row.frame = _word() % 5
		SNOW:
			row.dy = _unit() * 0.6 + sheet * 2.4 + 5.7
			row.force = _unit()
	return row


func _spawn(row: Dictionary, spread: bool) -> void:
	row.active = true
	row.x = _unit() * _size.x
	match family:
		PAPER:
			row.y = _unit() * _size.y if spread else 0.0
			row.frame = _word() % 24
		LIGHT:
			row.y = _size.y - _unit() * _size.y if spread else float(_size.y)
			row.frame = _word() % 5
			row.alpha_phase = _word() % 510
		SNOW:
			var cell: int = _cell_sizes[row.sheet]
			row.y = -float(cell) + (_unit() * _size.y if spread else 0.0)


func _step(row: Dictionary) -> void:
	if not row.active:
		var probability := 0.002 if family == SNOW else 0.1
		if not finishing and _unit() < probability:
			_spawn(row, false)
		return
	row.x += row.dx
	row.y += -row.dy if family == LIGHT else row.dy
	var limit_dx := 3.0
	var wind_scale := 0.6
	var limit_force := 0.5
	if family == LIGHT:
		limit_dx = 5.0
	elif family == SNOW:
		limit_dx = 1.5
		wind_scale = 0.3
		limit_force = 0.2
	row.dx = clampf(row.dx + row.force, -limit_dx, limit_dx)
	row.force = clampf(row.force + (_unit() - 0.5) * wind_scale, -limit_force, limit_force)
	var cell: int = _cell_sizes[row.sheet]
	var offstage: bool = row.y < -cell if family == LIGHT else row.y >= _size.y
	if offstage:
		if finishing:
			row.active = false
			return
		row.x = _unit() * _size.x
		match family:
			PAPER:
				row.y = 0.0
			LIGHT:
				row.y = float(_size.y)
			SNOW:
				row.y = -float(cell)
	row.frame = (int(row.frame) + 1) % int(FRAMES[family])
	if family == LIGHT:
		var phase: int = row.alpha_phase + 32
		row.alpha_phase = 0 if phase >= 510 else phase
		row.alpha = (510 - int(row.alpha_phase)) & 255


func advance(delta: float) -> bool:
	_remainder += maxf(0.0, delta)
	var updated := false
	while _remainder + 0.000000001 >= UPDATE_SECONDS:
		_remainder = maxf(0.0, _remainder - UPDATE_SECONDS)
		for row in rows:
			_step(row)
		updates += 1
		updated = true
	return updated


func active_count() -> int:
	var active := 0
	for row in rows:
		active += int(row.active)
	return active
