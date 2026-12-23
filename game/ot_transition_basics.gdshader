shader_type canvas_item;
render_mode unshaded, blend_disabled;

// The original grid owns rule indices. The color pages can carry finer samples.
uniform sampler2D old_page : filter_linear, repeat_disable;
uniform sampler2D new_page : filter_linear, repeat_disable;
uniform sampler2D index_mask : filter_nearest, repeat_disable;
uniform bool preserve_detail = false;
uniform int recipe_kind = 0;
uniform float phase = 0.0;
uniform int extent = 32;

void fragment() {
	ivec2 size = ivec2(800, 600);
	ivec2 cell = clamp(ivec2(floor(UV * vec2(size))), ivec2(0), size - ivec2(1));
	vec2 center = (vec2(cell) + vec2(0.5)) / vec2(size);
	vec2 color_uv = preserve_detail ? UV : center;
	vec4 old_color = texture(old_page, color_uv);
	vec4 new_color = texture(new_page, color_uv);
	vec4 result;
	if (phase <= 0.0) {
		result = old_color;
	} else if (phase >= 1.0) {
		result = new_color;
	} else if (recipe_kind == 0) {
		// Written as the two weighted terms to preserve the original RGB8 rounding.
		result = old_color * (1.0 - phase) + new_color * phase;
	} else {
		float mask = float(int(floor(texelFetch(index_mask, cell, 0).r * 255.0 + 0.5)));
		float threshold = (256.0 + float(extent)) * phase;
		float weight = clamp((threshold - mask) / max(1.0, float(extent)), 0.0, 1.0);
		result = mix(old_color, new_color, weight);
	}
	COLOR = vec4(result.rgb, 1.0);
}
