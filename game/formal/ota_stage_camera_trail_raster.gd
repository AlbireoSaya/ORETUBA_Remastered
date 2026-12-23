extends RefCounted
## One persistent RGB accumulator per active physical page. Read and draw use different targets.

const VIEW := Vector2i(800, 600)
const BLIT := """
shader_type canvas_item;
render_mode unshaded, blend_disabled;
uniform sampler2D scene_image : filter_nearest, repeat_disable;
uniform sampler2D previous_image : filter_nearest, repeat_disable;
uniform sampler2D draws : filter_nearest, repeat_disable;
uniform ivec2 grid;
uniform ivec2 texture_grid;
uniform ivec4 initial_box;
uniform ivec3 fill_rgb;
uniform bool seed_scene;
uniform int draw_count;
uniform int mix_amount;

bool covered(ivec2 at, ivec4 box) {
	return all(greaterThanEqual(at, box.xy)) && all(lessThan(at, box.xy + box.zw));
}

ivec3 stretch(ivec2 at, ivec4 box) {
	ivec2 ratio = (grid << 16) / box.zw;
	ivec2 native = ((at - box.xy) * ratio) >> 16;
	ivec2 pixel = min((native * texture_grid) / grid, texture_grid - ivec2(1));
	return ivec3(round(texelFetch(scene_image, pixel, 0).rgb * 255.0));
}

void fragment() {
	ivec2 at = min(ivec2(floor(UV * vec2(800.0, 600.0))), ivec2(799, 599));
	ivec3 rgb = fill_rgb;
	if (seed_scene) {
		if (covered(at, initial_box)) {
			rgb = stretch(at, initial_box);
		}
	} else {
		rgb = ivec3(round(texelFetch(previous_image, at, 0).rgb * 255.0));
	}
	for (int i = 0; i < draw_count; i++) {
		ivec4 box = ivec4(texelFetch(draws, ivec2(i, 0), 0));
		if (covered(at, box)) {
			ivec3 src = stretch(at, box);
			if (mix_amount == 255) {
				rgb = src;
			} else {
				rgb += ((src - rgb) * mix_amount) >> 8;
			}
		}
	}
	COLOR = vec4(vec3(rgb) / 255.0, 1.0);
}
"""

var _owner: Control
var _targets: Array[SubViewport] = []
var _passes: Array[ShaderMaterial] = []
var _textures: Array[ImageTexture] = [null, null]
var _source: Texture2D
var _grid := VIEW
var _initial := Rect2i(Vector2i.ZERO, VIEW)
var _fill := Vector3i.ZERO
var _current := -1
var _base := -1
var _accepted := 0
var _base_count := 0
var _submitted_frame := -1


func _init(owner: Control) -> void:
	_owner = owner


func begin(source: Texture2D, grid: Vector2i, initial: Rect2i, fill: Color) -> void:
	reset()
	_source = source
	_grid = grid
	_initial = initial
	_fill = Vector3i(fill.r8, fill.g8, fill.b8)
	_ensure_targets()


func sample(history: PackedVector4Array, opacity: int) -> void:
	if _source == null or (_current >= 0 and _accepted == history.size()):
		return
	var frame := Engine.get_process_frames()
	if _submitted_frame != frame:
		_base = _current
		_base_count = _accepted
		_current = 1 if _base == 0 else 0
		if _base >= 0:
			# The prior viewport already finished rendering.
			_passes[_base].set_shader_parameter("previous_image", null)
	_submitted_frame = frame
	_accepted = history.size()
	var frames := history.slice(_base_count)
	if frames.is_empty():
		frames.append(Vector4.ZERO)
	var image := Image.create_from_data(frames.size(), 1, false, Image.FORMAT_RGBAF,
		frames.to_byte_array())
	_textures[_current] = ImageTexture.create_from_image(image)
	var material := _passes[_current]
	material.set_shader_parameter("scene_image", _source)
	material.set_shader_parameter("previous_image", null if _base < 0 else _targets[_base].get_texture())
	material.set_shader_parameter("draws", _textures[_current])
	material.set_shader_parameter("seed_scene", _base < 0)
	material.set_shader_parameter("grid", _grid)
	material.set_shader_parameter("texture_grid", Vector2i(_source.get_size()))
	material.set_shader_parameter("initial_box", Vector4i(_initial.position.x, _initial.position.y,
		_initial.size.x, _initial.size.y))
	material.set_shader_parameter("fill_rgb", _fill)
	material.set_shader_parameter("draw_count", _accepted - _base_count)
	material.set_shader_parameter("mix_amount", opacity)
	_targets[_current].render_target_update_mode = SubViewport.UPDATE_ONCE


func texture() -> Texture2D:
	return null if _current < 0 else _targets[_current].get_texture()


func reset() -> void:
	_source = null
	_current = -1
	_base = -1
	_accepted = 0
	_base_count = 0
	_submitted_frame = -1
	for i in _targets.size():
		_targets[i].render_target_update_mode = SubViewport.UPDATE_DISABLED
		_passes[i].set_shader_parameter("previous_image", null)
		_passes[i].set_shader_parameter("scene_image", null)
		_passes[i].set_shader_parameter("draws", null)
		_textures[i] = null


func _ensure_targets() -> void:
	if not _targets.is_empty():
		return
	var shader := Shader.new()
	shader.code = BLIT
	for i in 2:
		var target := SubViewport.new()
		target.name = "OTACameraTrail%d" % i
		target.size = VIEW
		target.gui_disable_input = true
		target.render_target_update_mode = SubViewport.UPDATE_DISABLED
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
