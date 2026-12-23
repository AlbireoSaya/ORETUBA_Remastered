extends RefCounted
## OT H214 bg_haze for s01_01a.sob@724, fixed original factory arguments.

const WIDTH := 800
const HEIGHT := 600
const SPAN := 400
const PERIOD_MS := 3000
const RISE_MS := 1000
const FALL_MS := 1000
const PEAK := 512
const EDGE := 10
const COLUMNS := EDGE * 2 + 1
const BIAS := 16
const COS_STEP := 83886 # floor(0x2000000 / 400), angle in 16.16 units.
const SAMPLE_CODE := """
shader_type canvas_item;
uniform sampler2D shifts : filter_nearest, repeat_disable;
varying vec4 item_color;

void vertex() {
	item_color = COLOR;
}

void fragment() {
	vec2 canvas = vec2(800.0, 600.0);
	ivec2 pixel = clamp(ivec2(floor(UV * canvas)), ivec2(0), ivec2(799, 599));
	int band = pixel.x < 10 ? pixel.x : (pixel.x >= 790 ? pixel.x - 779 : 10);
	float shift = round(texelFetch(shifts, ivec2(band, pixel.y), 0).r * 255.0) - 16.0;
	vec2 source_uv = UV + vec2(shift) / canvas;
	COLOR = item_color * texture(TEXTURE, source_uv);
}
"""

static var _wave := PackedInt32Array()
static var _shader: Shader

var elapsed_ms := 0.0
var started := false
var phase := 0
var angle := -1
var strength := 0
var fall_start_ms := 0
var fall_strength := 0
var _offsets := PackedByteArray()
var _texture: ImageTexture
var _materials: Dictionary


func _init() -> void:
	if _wave.is_empty():
		_wave.resize(SPAN)
		for index in SPAN:
			var source_angle := (index * COS_STEP) >> 16
			var fixed_cos := int(cos(TAU * float(source_angle) / 512.0) * 65536.0)
			_wave[index] = (fixed_cos * 10) >> 16
	_offsets.resize(COLUMNS * HEIGHT)
	# Native fill_edge=0 copies the original into the derived surface first.
	_offsets.fill(BIAS)


func attach(node: TextureRect) -> void:
	if _shader == null:
		_shader = Shader.new()
		_shader.code = SAMPLE_CODE
	if _texture == null:
		_texture = ImageTexture.create_from_image(_image())
	var material := ShaderMaterial.new()
	material.shader = _shader
	material.set_shader_parameter("shifts", _texture)
	node.material = material
	_materials[node.get_instance_id()] = {"node": weakref(node), "material": material}


func forget(node: TextureRect) -> void:
	_materials.erase(node.get_instance_id())


func close() -> void:
	for binding: Dictionary in _materials.values():
		var node: TextureRect = binding.node.get_ref()
		if is_instance_valid(node) and node.material == binding.material:
			node.material = null
	_materials.clear()
	_texture = null


func begin_fall() -> void:
	if phase > 1:
		return
	fall_strength = strength if phase == 0 else PEAK
	phase = 2


@warning_ignore("integer_division")
func advance(delta_ms: float) -> bool:
	# The first manager update establishes the origin used by later updates.
	if started:
		elapsed_ms += delta_ms
	started = true
	var now := int(elapsed_ms)
	var next_strength := PEAK
	match phase:
		0:
			if now >= RISE_MS:
				phase = 1
			else:
				next_strength = (PEAK * now) / RISE_MS
		2, 3:
			if phase == 2:
				fall_start_ms = now
				phase = 3
			var falling := now - fall_start_ms
			if falling >= FALL_MS:
				return false
			next_strength = fall_strength - (fall_strength * falling) / FALL_MS
	var next_angle := ((now % PERIOD_MS) * SPAN) / PERIOD_MS
	if next_angle != angle or next_strength != strength:
		angle = next_angle
		strength = next_strength
		_render_rows()
	return true


func _render_rows() -> void:
	for y in HEIGHT:
		var shift := (_wave[(angle + y) % SPAN] * strength) >> 9
		if y + shift < 0 or y + shift >= HEIGHT:
			continue
		var first := y * COLUMNS
		_offsets[first + EDGE] = shift + BIAS
		# Keep the previous sample in every pixel skipped by a fill_edge=0 update.
		for x in EDGE:
			if x + shift >= 0:
				_offsets[first + x] = shift + BIAS
			if WIDTH - EDGE + x + shift < WIDTH:
				_offsets[first + EDGE + 1 + x] = shift + BIAS
	if _texture != null:
		_texture.update(_image())


func _image() -> Image:
	return Image.create_from_data(COLUMNS, HEIGHT, false, Image.FORMAT_R8, _offsets)


func snapshot() -> Dictionary:
	return {"elapsed_ms": elapsed_ms, "started": started, "phase": phase,
		"angle": angle, "strength": strength, "fall_start_ms": fall_start_ms,
		"fall_strength": fall_strength, "derived_offsets": Marshalls.raw_to_base64(
			_offsets.compress(FileAccess.COMPRESSION_DEFLATE))}


func restore(value: Dictionary) -> bool:
	var raw := Marshalls.base64_to_raw(value.get("derived_offsets", ""))
	if raw.is_empty():
		return false
	var offsets := raw.decompress(COLUMNS * HEIGHT, FileAccess.COMPRESSION_DEFLATE)
	if offsets.size() != COLUMNS * HEIGHT:
		return false
	_offsets = offsets
	elapsed_ms = float(value.get("elapsed_ms", 0.0))
	started = bool(value.get("started", false))
	phase = int(value.get("phase", 0))
	angle = int(value.get("angle", -1))
	strength = int(value.get("strength", 0))
	fall_start_ms = int(value.get("fall_start_ms", 0))
	fall_strength = int(value.get("fall_strength", 0))
	return true
