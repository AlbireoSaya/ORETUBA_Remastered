shader_type canvas_item;
render_mode unshaded, blend_premul_alpha;

// r46's two independent CSS transitions. X = hover, Y = press.
uniform vec2 state = vec2(0.0);

vec3 porcelain(float t) {
	vec3 mid = vec3(255.0, 253.0, 244.0);
	vec3 base = vec3(224.0, 232.0, 251.0);
	return t < 0.60 ? mix(vec3(255.0), mid, t / 0.60) : mix(mid, base, (t - 0.60) / 0.40);
}

vec3 sunrise(float t) {
	vec3 top = vec3(255.0, 254.0, 241.0);
	vec3 a = vec3(255.0, 249.0, 176.0);
	vec3 b = vec3(255.0, 237.0, 115.0);
	vec3 base = vec3(255.0, 204.0, 76.0);
	if (t < 0.43) {
		return mix(top, a, t / 0.43);
	}
	return t < 0.55 ? mix(a, b, (t - 0.43) / 0.12) : mix(b, base, (t - 0.55) / 0.45);
}

void fragment() {
	// Coverage of the original SVG rim, edge and ink, including antialiasing.
	vec3 mask = COLOR.rgb;
	float alpha = min(dot(mask, vec3(1.0)), 1.0);
	float local_y = fract(UV.y * 7.0) * 66.0;
	float t = clamp((local_y - 14.0) / 38.0, 0.0, 1.0);
	vec3 idle = mask.r * vec3(240.0, 245.0, 255.0) + mask.g * vec3(25.0, 37.0, 81.0)
			+ mask.b * porcelain(t);
	vec3 lit = mask.r * vec3(255.0, 241.0, 190.0) + mask.g * vec3(219.0, 80.0, 24.0)
			+ mask.b * sunrise(t);
	vec3 down = mask.r * vec3(37.0, 62.0, 129.0) + mask.g * vec3(146.0, 188.0, 255.0)
			+ mask.b * vec3(52.0, 75.0, 147.0);
	// Nested mixes are equivalent to the isolated plus-lighter stack in r46.
	COLOR = vec4(mix(mix(idle, lit, state.x), down, state.y) / 255.0, alpha);
}
