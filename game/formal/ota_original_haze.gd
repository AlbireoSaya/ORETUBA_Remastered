extends RefCounted
## Original bg_haze mode 1 at 11_1a @201/@1889, recipe (1,0,10).

# Signed table emitted by the original constructor for length 200.
const SHIFT := [
	10, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 8, 8, 8, 8, 8,
	8, 7, 7, 7, 7, 7, 6, 6, 6, 6, 5, 5, 5, 5, 4, 4, 4, 4, 3, 3,
	3, 2, 2, 2, 1, 1, 1, 0, 0, 0, 0, -1, -1, -1, -2, -2, -2, -3, -3, -3,
	-4, -4, -4, -4, -5, -5, -5, -6, -6, -6, -6, -7, -7, -7, -7, -7, -8, -8, -8, -8,
	-9, -9, -9, -9, -9, -9, -10, -10, -10, -10, -10, -10, -10, -10, -10, -10, -10, -10, -10, -10,
	-10, -10, -10, -10, -10, -10, -10, -10, -10, -10, -10, -10, -10, -10, -10, -9, -9, -9, -9, -9,
	-9, -8, -8, -8, -8, -8, -7, -7, -7, -7, -6, -6, -6, -6, -5, -5, -5, -5, -4, -4,
	-4, -3, -3, -3, -2, -2, -2, -1, -1, -1, -1, 0, 0, 0, 1, 1, 1, 2, 2, 2,
	3, 3, 3, 3, 4, 4, 4, 5, 5, 5, 5, 6, 6, 6, 6, 6, 7, 7, 7, 7,
	8, 8, 8, 8, 8, 8, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9,
]
const WIDTH := 800
const HEIGHT := 600
const BORDER := 10
const MAP_WIDTH := BORDER * 2 + 1
const MAP_SIZE := MAP_WIDTH * HEIGHT
const RECIPE := [1, 100, 200, 4000, 1, null, 1000, 1000, null]
const SHADER := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D row_history : filter_nearest, repeat_disable;

void fragment() {
	ivec2 pos = ivec2(floor(UV * vec2(800.0, 600.0)));
	int column = pos.x < 10 ? pos.x : (pos.x >= 790 ? pos.x - 779 : 10);
	int delta = int(round(texelFetch(row_history, ivec2(column, pos.y), 0).r * 255.0)) - 128;
	COLOR = texture(TEXTURE, UV + vec2(float(delta) / 800.0, float(delta) / 600.0));
}
"""

var _rows := PackedByteArray()
var _paint: ImageTexture
var _phase := 0
var _gain := 0
var _elapsed := 0.0


func attach(layer: TextureRect, state: Dictionary = {}) -> void:
	_rows = state.get("rows", PackedByteArray())
	if _rows.size() != MAP_SIZE:
		_rows.resize(MAP_SIZE)
		_rows.fill(128)
	_phase = int(state.get("phase", 0))
	_gain = int(state.get("gain", 0))
	_elapsed = float(state.get("seconds", 0.0))
	var image := Image.create_from_data(MAP_WIDTH, HEIGHT, false, Image.FORMAT_R8, _rows)
	_paint = ImageTexture.create_from_image(image)
	var shader := Shader.new()
	shader.code = SHADER
	var material := ShaderMaterial.new()
	material.shader = shader
	layer.material = material
	material.set_shader_parameter("row_history", _paint)


func tick(delta: float) -> void:
	_elapsed += delta
	var ms := int(_elapsed * 1000.0)
	var phase := int(float(ms % 4000) * 200.0 / 4000.0)
	var gain := mini(int(float(ms) * 512.0 / 1000.0), 512)
	if phase == _phase and gain == _gain:
		return
	_phase = phase
	_gain = gain
	# A sample outside the source leaves the last written destination pixel in
	# place. Per-row history plus both ten-pixel strips represents all cases.
	for y in HEIGHT:
		var shift: int = int(SHIFT[(y + _phase) % SHIFT.size()]) * _gain >> 9
		if y + shift < 0 or y + shift >= HEIGHT:
			continue
		var row := y * MAP_WIDTH
		_rows[row + BORDER] = shift + 128
		for x in BORDER:
			if x + shift >= 0:
				_rows[row + x] = shift + 128
			if WIDTH - BORDER + x + shift < WIDTH:
				_rows[row + BORDER + 1 + x] = shift + 128
	_paint.update(Image.create_from_data(MAP_WIDTH, HEIGHT, false, Image.FORMAT_R8, _rows))


func snapshot() -> Dictionary:
	return {"seconds": _elapsed, "phase": _phase, "gain": _gain, "rows": _rows.duplicate()}
