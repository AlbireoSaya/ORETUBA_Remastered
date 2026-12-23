extends RefCounted

const ShaderSource := preload("res://formal/np_r10_wave.gdshader")


static func material_for(texture: Texture2D, phase: int) -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader = ShaderSource
	material.set_shader_parameter("phase", phase)
	material.set_shader_parameter("source_picture", texture)
	return material


static func tick(state: Dictionary, material: Material, elapsed_ms: float) -> void:
	var duration := float(state.fraction_ms) + elapsed_ms
	var ticks := floori(duration / 16.0)
	state.fraction_ms = fmod(duration, 16.0)
	if ticks > 0 and material is ShaderMaterial:
		state.phase = (int(state.phase) + ticks * int(state.speed)) % 500
		material.set_shader_parameter("phase", state.phase)
