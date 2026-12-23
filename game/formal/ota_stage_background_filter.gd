extends RefCounted
## OTA op37 color, two flips, and 800x75 edge bands on a single page.

const SHADER := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D passes : filter_nearest, repeat_disable;
uniform ivec2 native_size;
uniform int count;

void fragment() {
	vec2 location = UV;
	int zeroed_at = -1;
	for (int i = count - 1; i >= 0; i--) {
		ivec4 step = ivec4(round(texelFetch(passes, ivec2(i, 0), 0) * 255.0));
		ivec2 pixel = ivec2(floor(location * vec2(native_size)));
		if (step.w != 0 && pixel.x < 800 && (pixel.y < 75 || (pixel.y >= 525 && pixel.y < 600))) {
			zeroed_at = i;
			break;
		}
		if (step.y != 0) {
			location.x = 1.0 - location.x;
		}
		if (step.z != 0) {
			location.y = 1.0 - location.y;
		}
	}
	vec4 source = zeroed_at < 0 ? texture(TEXTURE, location) : vec4(0.0, 0.0, 0.0, 1.0);
	ivec3 rgb = ivec3(round(source.rgb * 255.0));
	for (int i = zeroed_at + 1; i < count; i++) {
		int mode = int(round(texelFetch(passes, ivec2(i, 0), 0).r * 255.0));
		if (mode == 1 || mode == 2) {
			int grey = (rgb.r * 29 + rgb.g * 150 + rgb.b * 77) >> 8;
			rgb = ivec3(grey);
			if (mode == 2) {
				rgb = clamp(((rgb * ivec3(152, 128, 107)) >> 7) + ivec3(24, 0, -4), ivec3(0), ivec3(255));
			}
		} else if (mode == 3) {
			rgb = ivec3(255) - rgb;
		}
	}
	COLOR = vec4(vec3(rgb) / 255.0, source.a);
}
"""


static func apply(stage, pc: int, values: Array) -> Dictionary:
	if values.size() != 5 or values[0] not in [0, 1, 2, 3] or values[4] not in [0, 1]:
		return stage._fail(pc, "ota_original_filter_recipe_unbound")
	for flag in values.slice(1, 4):
		if flag not in [null, 0, 1]:
			return stage._fail(pc, "ota_original_filter_flag_unbound")
	var page_index: int = stage._page(values[4])
	var page: Dictionary = stage._pages[page_index]
	page.erase("pan")
	if stage._backgrounds[page_index].texture == null:
		return stage._ok(pc, "retained")
	var saved: Dictionary = page.effects.get("filter37", {})
	if saved.is_empty():
		saved = {"mode": 1, "passes": [[1, 0, 0, 1]]} if page.effects.has("grey_bars") else {"mode": 0, "passes": []}
		page.effects.erase("grey_bars")
		page.effects["filter37"] = saved
	var mode: int = values[0]
	var current: int = saved.mode
	if mode != 0 and current != 0 and not (mode == 3 and current == 3):
		return stage._ok(pc, "retained")
	if mode != 0:
		saved.mode = 0 if current == 3 else mode
	var pass_args := [mode, int(values[1] == 1), int(values[2] == 1), int(values[3] == 1)]
	saved.passes.append(pass_args)
	stage._draw(page_index)
	return stage._ok(pc, "applied").merged({"page": page_index, "filter": mode, "bands": values[3] == 1})


static func paint(background: TextureRect, state: Dictionary, native_size: Vector2i) -> void:
	var stack: Array = state.passes
	if stack.is_empty():
		return
	var bytes := PackedByteArray()
	bytes.resize(stack.size() * 4)
	for i in stack.size():
		for channel in 4:
			bytes[i * 4 + channel] = int(stack[i][channel])
	var material := ShaderMaterial.new()
	var shader := Shader.new()
	shader.code = SHADER
	material.shader = shader
	material.set_shader_parameter("passes", ImageTexture.create_from_image(
		Image.create_from_data(stack.size(), 1, false, Image.FORMAT_RGBA8, bytes)))
	material.set_shader_parameter("native_size", native_size)
	material.set_shader_parameter("count", stack.size())
	background.material = material
