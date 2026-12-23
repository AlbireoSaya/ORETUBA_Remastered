shader_type canvas_item;
render_mode unshaded;

uniform sampler2D backdrop : hint_screen_texture, filter_linear_mipmap;
uniform sampler2D noise_tex : filter_nearest, repeat_enable;

void fragment() {
	vec2 size = vec2(1182.0, 878.0);
	vec2 point = UV * size;
	vec2 q = abs(point - size * 0.5) - size * 0.5 + vec2(21.0);
	float edge = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - 7.0;
	vec2 grain_point = point + vec2(
		37.0 * sin(point.y * 0.023) + 6.0 * sin(point.y * 0.071),
		21.0 * sin(point.x * 0.0097) + 7.0 * sin(point.y * 0.019)
	);
	vec3 noise = texture(noise_tex, grain_point / vec2(330.0, 78.0)).rgb;
	float core = clamp(0.5 - (edge + (noise.r - 0.5) * 28.0) * 0.46, 0.0, 1.0);
	float wash = clamp(1.0 - (edge - 1.0) / 11.0, 0.0, 1.0) * noise.g * 0.63;
	vec3 blurred = textureLod(backdrop, SCREEN_UV, 5.2).rgb;
	float shade = 0.037 - 0.016 * UV.y + (noise.b - 0.5) * 0.018;
	vec3 glass = blurred * 0.20 + vec3(shade, shade + 0.004, shade + 0.009);
	COLOR = vec4(glass, max(core, wash));
}
