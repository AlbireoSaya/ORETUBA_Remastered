extends "res://formal/chapter01_haze.gd"
## OTR op60 @2263 uses the same factory pattern (1,0,10), 400 rows,
## 3000 ms, 1000 ms attack and fill_edge=0 as the verified opening.
## Keep one working map across the live page and its transition views.
var _last_ms := -1


func publish(material: ShaderMaterial, source_ms: float, release_ms := -1.0,
		release_strength := 1.0) -> void:
	var now := maxi(0, floori(source_ms))
	if now < _last_ms:
		_offsets.fill(BIAS)
		angle = -1
	_last_ms = now
	var tick := floori(float(now % PERIOD_MS) * SPAN / PERIOD_MS)
	var gain := floori(float(mini(now, RISE_MS)) * PEAK / RISE_MS)
	if release_ms >= 0.0:
		var initial := floori(clampf(release_strength, 0.0, 1.0) * PEAK)
		var falling := mini(FALL_MS, floori(release_ms))
		gain = initial - floori(float(initial * falling) / FALL_MS)
	if tick != angle or gain != strength:
		angle = tick
		strength = gain
		_render_rows()
	if _texture == null:
		_texture = ImageTexture.create_from_image(_image())
	if material.get_shader_parameter("shifts") != _texture:
		material.set_shader_parameter("shifts", _texture)
