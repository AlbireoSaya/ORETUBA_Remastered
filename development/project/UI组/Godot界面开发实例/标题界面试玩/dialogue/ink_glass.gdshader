shader_type canvas_item;
render_mode unshaded;

uniform sampler2D backdrop : hint_screen_texture, filter_linear_mipmap;
uniform sampler2D noise_tex : filter_nearest, repeat_enable;
uniform float name_right = 158.0;

float rect_sd(vec2 point, vec4 bounds, float radius) {
	vec2 q = abs(point - (bounds.xy + bounds.zw) * 0.5) - (bounds.zw - bounds.xy) * 0.5 + radius;
	return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radius;
}

void fragment() {
	vec2 point = UV * vec2(1246.0, 297.0) + vec2(17.0, 650.0);
	vec3 noise = texture(noise_tex, (point - vec2(17.0, 650.0)) / vec2(330.0, 78.0)).rgb;
	float edge = min(
		rect_sd(point, vec4(42.0, 708.0, 1238.0, 924.0), 6.0),
		rect_sd(point, vec4(42.0, 670.0, name_right, 725.0), 3.0)
	);
	float core = clamp(0.5 - (edge + (noise.r - 0.5) * 28.0) * 0.46, 0.0, 1.0);
	float wash = clamp(1.0 - (edge - 1.0) / 11.0, 0.0, 1.0) * noise.g * 0.63;
	vec3 blurred = textureLod(backdrop, SCREEN_UV, 4.15).rgb;
	float shading = 0.071 - 0.044 * UV.y + (noise.b - 0.5) * 0.02;
	vec3 glass = blurred * 0.30 + vec3(shading, shading + 0.005, shading + 0.012);
	COLOR = vec4(glass, max(wash, core));
}
