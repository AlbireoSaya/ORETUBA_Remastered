extends RefCounted
## OTA op59 original per-page bg_haze and bg_rast.

const Tables := preload("res://formal/ota_stage_haze_tables.gd")
const BORDER := 10
const LANES := BORDER * 2 + 1
const SHADER := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D shifts : filter_nearest, repeat_disable;
uniform ivec2 canvas_size;
uniform bool horizontal_only;
uniform vec4 fill;

void fragment() {
	ivec2 pos = clamp(ivec2(floor(UV * vec2(canvas_size))), ivec2(0), canvas_size - 1);
	int column = pos.x < 10 ? pos.x : (pos.x >= canvas_size.x - 10 ? pos.x - canvas_size.x + 21 : 10);
	ivec2 encoded = ivec2(round(texelFetch(shifts, ivec2(horizontal_only ? 10 : column, pos.y), 0).rg * 255.0));
	int shift = (encoded.x | (encoded.y << 8)) - 256;
	int source_x = pos.x + shift;
	if (horizontal_only && (source_x < 0 || source_x >= canvas_size.x)) {
		COLOR = fill;
	} else {
		float source_y = horizontal_only ? 0.0 : float(shift);
		COLOR = texture(TEXTURE, UV + vec2(float(shift), source_y) / vec2(canvas_size));
	}
}
"""

var _recipe: Dictionary
var _dimensions: Vector2i
var _clock_ms := 0.0
var _clock_started := false
var _phase := 0
var _strength := 0
var _hold_phase := 0
var _retire_at := 0
var _retire_gain := -1
var _rows := PackedByteArray()
var _paint: ImageTexture
var _fill := Color.BLACK


static func recipe(values: Array) -> Dictionary:
	if values.size() != 9:
		return {}
	values = values.map(func(value): return int(value) if value is int or value is float else value)
	if values[4] not in [0, 1] or values[8] not in [null, 0]:
		return {}
	var hold: int = 0 if values[5] == null else int(values[5])
	var key := values.slice(1, 4) + [values[4], hold] + values.slice(6, 8)
	# Only original 3235 r03's nine observed argument shapes.
	var valid_shapes := [[100, 200, 4000, 1, 0, 1000, 1000], [0, 400, 3000, 1, 0, 1000, 1000],
		[50, 50, 6000, 1, 0, 1000, 1000]] if values[0] == 1 else [
		[200, 500, 600, 0, 100, 300, 300], [200, 500, 600, 0, 200, 300, 300],
		[30, 500, 300, 0, 500, 1000, 1000], [50, 200, 2000, 1, 0, 500, 500],
		[30, 300, 300, 0, 300, 1000, 1000], [20, 200, 1000, 1, 0, 1000, 1000]]
	if values[0] not in [0, 1] or not valid_shapes.any(func(expected): return key == expected):
		return {}
	return {"horizontal": values[0] == 0, "gain": 512 if values[0] == 1 else key[0],
		"length": key[1], "period": key[2], "bank": key[3], "hold": hold,
		"fade_in": key[5], "fade_out": key[6], "camera_slot": hold > 0}


func begin(layer: TextureRect, settings: Dictionary, fill: Color) -> void:
	attach(layer, {"recipe": settings, "fill": fill})


func attach(layer: TextureRect, state: Dictionary = {}) -> void:
	_recipe = state.get("recipe", recipe([1, 100, 200, 4000, 1, null, 1000, 1000, null])).duplicate(true)
	_dimensions = Vector2i(layer.size)
	_fill = state.get("fill", Color.BLACK)
	_clock_ms = float(state.get("clock_ms", float(state.get("seconds", 0.0)) * 1000.0))
	_clock_started = state.get("clock_started", _clock_ms != 0.0)
	_phase = int(state.get("phase", 0))
	_strength = int(state.get("gain", 0))
	_hold_phase = int(state.get("hold_phase", int(_clock_ms >= _recipe.fade_in)))
	_retire_at = int(state.get("retire_at", 0))
	_retire_gain = int(state.get("retire_gain", -1))
	_rows = state.get("rows", PackedByteArray()).duplicate()
	if _rows.size() == LANES * _dimensions.y:
		# Older saves use one byte biased by 128 for the heat-only recipe.
		var older := _rows
		_rows = PackedByteArray()
		_rows.resize(LANES * _dimensions.y * 2)
		for i in older.size():
			_store(i, int(older[i]) - 128)
	if _rows.size() != LANES * _dimensions.y * 2:
		_rows.resize(LANES * _dimensions.y * 2)
		for i in LANES * _dimensions.y:
			_store(i, 0)
	_paint = ImageTexture.create_from_image(_image())
	var shader := Shader.new()
	shader.code = SHADER
	var material := ShaderMaterial.new()
	material.shader = shader
	material.set_shader_parameter("canvas_size", _dimensions)
	material.set_shader_parameter("horizontal_only", _recipe.horizontal)
	material.set_shader_parameter("fill", _fill)
	material.set_shader_parameter("shifts", _paint)
	layer.material = material


func tick(delta_seconds: float) -> bool:
	if _clock_started:
		_clock_ms += delta_seconds * 1000.0
	_clock_started = true
	var ms := floori(_clock_ms + 0.0001)
	var gain: int = _recipe.gain
	match _hold_phase:
		0:
			if ms >= int(_recipe.fade_in):
				_hold_phase = 1
			else:
				gain = int(float(gain * ms) / _recipe.fade_in)
		1:
			if _recipe.hold > 0 and ms - int(_recipe.fade_in) >= _recipe.hold:
				_hold_phase = 2
		2, 3:
			if _hold_phase == 2:
				_hold_phase = 3
				_retire_at = ms
			var progress := ms - _retire_at
			if progress >= _recipe.fade_out:
				return false
			if _retire_gain >= 0:
				gain = _retire_gain
			gain -= int(float(gain * progress) / _recipe.fade_out)
	var span: int = 512 if _recipe.horizontal else _recipe.length
	var phase := int(float((ms % int(_recipe.period)) * span) / _recipe.period)
	if phase != _phase or _strength != gain:
		_phase = phase
		_strength = gain
		_render_offsets()
		_paint.update(_image())
	return true


func request_tail() -> void:
	if _hold_phase < 2:
		if _hold_phase == 0:
			_retire_gain = _strength
		_hold_phase = 2


func snapshot() -> Dictionary:
	return {"recipe": _recipe.duplicate(), "clock_ms": _clock_ms, "clock_started": _clock_started,
		"phase": _phase, "gain": _strength, "hold_phase": _hold_phase, "retire_at": _retire_at,
		"retire_gain": _retire_gain, "rows": _rows.duplicate(), "fill": _fill}


func _render_offsets() -> void:
	for y in _dimensions.y:
		var row := y * LANES
		if _recipe.horizontal:
			var wave := int((512 << 16) / float(_recipe.length))
			var theta := posmod(_phase + ((wave * y) >> 16) - 128, 512)
			var word := int(cos(float(theta) * TAU / 512.0) * 65536.0)
			_store(row + BORDER, -((word * _strength) >> 16))
			continue
		var shifts: Array = Tables.SHIFTS[_recipe.length]
		var delta: int = (shifts[(y + _phase) % shifts.size()] * _strength) >> 9
		if y + delta < 0 or y + delta >= _dimensions.y:
			continue
		_store(row + BORDER, delta)
		for x in BORDER:
			if x + delta >= 0:
				_store(row + x, delta)
			if _dimensions.x - BORDER + x + delta < _dimensions.x:
				_store(row + BORDER + 1 + x, delta)


func _store(index: int, delta: int) -> void:
	var word := delta + 256
	_rows[index * 2] = word & 255
	_rows[index * 2 + 1] = (word >> 8) & 255


func _image() -> Image:
	return Image.create_from_data(LANES, _dimensions.y, false, Image.FORMAT_RG8, _rows)
