shader_type canvas_item;
render_mode unshaded;

uniform sampler2D backdrop : hint_screen_texture, filter_linear_mipmap;
uniform sampler2D noise_tex : filter_nearest, repeat_enable;
uniform vec2 box_size = vec2(47.0, 43.0);
uniform int state = 0;

void fragment() {
	vec2 p = UV * box_size;
	vec3 noise = texture(noise_tex, p / vec2(116.0, 37.0)).rgb;
	float inset = state == 2 ? 6.0 : 4.0;
	vec2 q = abs(p - box_size * 0.5) - box_size * 0.5 + vec2(inset + 3.0);
	float edge = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - 3.0;
	float core = clamp(0.5 - (edge + (noise.r - 0.5) * 7.0) * 0.75, 0.0, 1.0);
	float wash = clamp(1.0 - edge / 4.0, 0.0, 1.0) * noise.g * 0.43;
	vec3 blurred = textureLod(backdrop, SCREEN_UV, 4.15).rgb;
	vec3 matte = blurred * 0.22 + vec3(0.050, 0.057, 0.067) + (noise.b - 0.5) * 0.022;
	float gain = state == 2 ? 0.67 : (state == 1 ? 1.26 : 1.0);
	COLOR = vec4(matte * gain, max(wash, core) * 0.98);
}
