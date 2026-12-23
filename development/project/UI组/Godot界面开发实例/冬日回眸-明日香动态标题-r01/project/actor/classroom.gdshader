shader_type canvas_item;
render_mode unshaded;

// A 1440x1080 crop from the supplied 1920x1080 classroom, biased to the
// windows. Only the room passes through the aperture, never the figure.
void fragment() {
	vec2 uv = vec2(0.09375 + 0.75 * UV.x, UV.y);
	float radius = 5.8 - 2.6 * smoothstep(0.49, 1.00, UV.y);
	vec2 d = TEXTURE_PIXEL_SIZE * radius;
	vec3 light = texture(TEXTURE, uv).rgb * 0.12;
	// Aperture quadrature. Both rings together have unit gain with the centre.
	for (int i = 0; i < 8; i++) {
		float a = float(i) * 0.78539816;
		vec2 v = vec2(cos(a), sin(a));
		vec2 w = vec2(0.9238795 * v.x - 0.3826834 * v.y, 0.3826834 * v.x + 0.9238795 * v.y);
		light += texture(TEXTURE, uv + v * d * 0.49).rgb * 0.071;
		light += texture(TEXTURE, uv + w * d).rgb * 0.039;
	}
	vec2 p = UV - vec2(0.43, 0.37);
	float falloff = 1.0 - 0.10 * smoothstep(0.15, 0.66, dot(p, p));
	float window = 1.0 - smoothstep(0.02, 0.62, length((UV - vec2(0.15, 0.32)) * vec2(1.15, 1.0)));
	vec3 room = mix(light, vec3(0.87, 0.90, 0.95), 0.074);
	room += (1.0 - room) * vec3(0.22, 0.15, 0.075) * window;
	COLOR = vec4(room * falloff, 1.0);
}
