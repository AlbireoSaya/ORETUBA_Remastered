extends RefCounted
## The original subtype 5 blends each distinct zoom raster into the last displayed raster.

const PASS := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D history : filter_nearest, repeat_disable;
uniform sampler2D next_frame : filter_nearest, repeat_disable;
uniform ivec2 crop_origin;
uniform ivec2 crop_size;
uniform ivec2 destination_size;
uniform int opacity = 8;
void fragment() {
	ivec2 target = clamp(ivec2(floor(UV * vec2(destination_size))), ivec2(0), destination_size - ivec2(1));
	ivec2 ratio = (crop_size << 16) / destination_size;
	ivec2 point = crop_origin + ((target * ratio) >> 16);
	ivec3 source = ivec3(round(texelFetch(next_frame, point, 0).rgb * 255.0));
	ivec3 previous = ivec3(round(texelFetch(history, target, 0).rgb * 255.0));
	COLOR = vec4(vec3(previous + (((source - previous) * opacity) >> 8)) / 255.0, 1.0);
}
"""

var _owner: Control
var _targets: Array[SubViewport] = []
var _passes: Array[ShaderMaterial] = []
var _current := -1
var _phase := -1
var _grid := Vector2i.ZERO
var _last: Texture2D


func _init(owner: Control) -> void:
	_owner = owner


func reset() -> void:
	_current = -1
	_phase = -1
	_grid = Vector2i.ZERO
	_last = null
	for i in _targets.size():
		_targets[i].render_target_update_mode = SubViewport.UPDATE_DISABLED
		_passes[i].set_shader_parameter("history", null)


func sample(phase: float, outgoing: Texture2D, incoming: Texture2D) -> Texture2D:
	var at := clampi(floori(phase * 512.0), 0, 512)
	var source := outgoing if at <= 256 else incoming
	var grid := Vector2i(source.get_size())
	if grid != _grid:
		# Display-mode changes invalidate the physical previous framebuffer.
		reset()
		_grid = grid
	if at == _phase:
		return _last
	_phase = at
	if at == 0 or at == 512:
		_last = source
		return _last
	if _last == null:
		_last = outgoing
	var crop := rectangle(grid, at)
	if crop.size.x == 0 or crop.size.y == 0:
		return _last

	_ensure_passes()
	var index := 0 if _current != 0 else 1
	if _current >= 0:
		# The completed previous viewport stays readable without a dependency on its future target.
		_passes[_current].set_shader_parameter("history", null)
	var target := _targets[index]
	target.size = grid
	var material := _passes[index]
	material.set_shader_parameter("destination_size", grid)
	material.set_shader_parameter("crop_origin", crop.position)
	material.set_shader_parameter("crop_size", crop.size)
	material.set_shader_parameter("next_frame", source)
	material.set_shader_parameter("history", _last)
	target.render_target_update_mode = SubViewport.UPDATE_ONCE
	_current = index
	_last = target.get_texture()
	return _last


static func rectangle(grid: Vector2i, phase: int) -> Rect2i:
	var span := maxi(1, absi(256 - phase))
	var extent := Vector2i(grid.x * span >> 8, grid.y * span >> 8)
	return Rect2i((grid - extent) / 2, extent)


func _ensure_passes() -> void:
	if not _targets.is_empty():
		return
	var shader := Shader.new()
	shader.code = PASS
	for index in 2:
		var target := SubViewport.new()
		target.name = "OTAZoomflipHistory%d" % index
		target.render_target_update_mode = SubViewport.UPDATE_DISABLED
		target.gui_disable_input = true
		_owner.add_child(target)
		var rect := ColorRect.new()
		rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
		target.add_child(rect)
		rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		var material := ShaderMaterial.new()
		material.shader = shader
		rect.material = material
		_targets.append(target)
		_passes.append(material)
