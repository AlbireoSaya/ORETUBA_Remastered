shader_type canvas_item;
render_mode unshaded;

uniform float smile = 0.0;
uniform bool wire = false;
varying vec2 local;

void vertex() {
	local = VERTEX;
}

void fragment() {
	// The mouth in the supplied painting is already parted. Raise its two
	// corners, retain the small tongue and leave the chin catchlight alone.
	vec2 p = local - vec2(-2.3, -3.4);
	float end = min(1.0, p.x * p.x / 1444.0);
	float top = 1.0 - smoothstep(1.0, 16.5, p.y);
	float width = 1.0 - smoothstep(37.0, 57.0, abs(p.x));
	float soft = width * (1.0 - smoothstep(14.0, 27.0, abs(p.y)));
	float delta_x = p.x * (0.083 + 0.025 * end);
	float delta_y = mix(1.6, -3.9, end) * top + (1.0 - top) * 1.85;
	vec2 delta = soft * smile * vec2(delta_x, delta_y);
	vec2 pixel = vec2(dot(vec2(0.87758256, -0.47942554), delta),
		dot(vec2(0.47942554, 0.87758256), delta));
	vec3 tint = texture(TEXTURE, UV - pixel * TEXTURE_PIXEL_SIZE).rgb;
	float alpha = smoothstep(0.0, 0.06, soft) * step(0.00001, smile);
	if (wire) {
		float seam = p.y + 1.7 - delta.y;
		float guide = 1.0 - smoothstep(0.5, 1.4, abs(seam));
		guide *= 1.0 - smoothstep(34.0, 36.0, abs(p.x - delta.x));
		tint = mix(tint, vec3(1.0, 0.41, 0.35), guide);
		alpha = max(alpha, guide);
	}
	COLOR = vec4(tint, alpha);
}
