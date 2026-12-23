shader_type canvas_item;
render_mode unshaded;

uniform sampler2D backdrop : hint_screen_texture, filter_linear_mipmap;
uniform vec2 box_size = vec2(78.0, 30.0);
uniform bool pressed = false;

void fragment() {
	vec2 edge = min(UV, 1.0 - UV) * box_size;
	float frame = 1.0 - smoothstep(0.6, 1.2, min(edge.x, edge.y));
	vec3 matte = textureLod(backdrop, SCREEN_UV, 3.5).rgb * 0.17 + vec3(0.035, 0.037, 0.042);
	vec3 metal = mix(vec3(0.77, 0.79, 0.81), vec3(0.48, 0.51, 0.55), UV.y);
	if (pressed) {
		matte *= 0.66;
		metal *= 0.73;
	}
	COLOR = vec4(mix(matte, metal, frame), mix(0.94, 0.86, frame));
}
