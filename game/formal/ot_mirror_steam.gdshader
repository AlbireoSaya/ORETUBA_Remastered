shader_type canvas_item;
render_mode unshaded;

// UV is the original 800 x 600 picture, independent of the output aspect.
// The two compositions have different head positions. During a dissolve
// only the intersection of their clear areas can show through.
uniform bool first_pose = false;
uniform bool last_pose = false;

float cloud(vec2 p) {
	return sin(p.x * 4.9 + sin(p.y * 3.1)) * 0.46
		+ cos(p.y * 5.8 - sin(p.x * 4.3)) * 0.31
		+ sin(dot(p, vec2(7.3, 9.1))) * 0.16
		+ cos(dot(p, vec2(14.1, -8.7))) * 0.07;
}

float steam(vec2 uv, bool last, float drift) {
	vec2 top = last ? vec2(0.396, 0.091) : vec2(0.437, 0.131);
	vec2 low = vec2(0.217, 0.398);
	float d1 = length((uv - top) / vec2(0.145, 0.202));
	float d2 = length((uv - low) / vec2(0.158, 0.205));
	float diagonal = uv.y + 1.29 * uv.x;
	float edge = min(d1, d2) + drift * 0.05;
	float face = smoothstep(0.62, 1.03, edge) * smoothstep(0.28, 0.68, diagonal);
	float bank = smoothstep(0.77, 0.91, diagonal + drift * 0.021);
	// A hard limit on the transparent region, independent of noise.
	return max(face, max(bank, smoothstep(0.49, 0.575, uv.y)));
}

void fragment() {
	vec2 q = vec2(UV.x * 1.6, UV.y * 3.5 + UV.x * 1.5);
	float drift = cloud(q);
	float detail = cloud(q * 2.05 + vec2(3.3, 1.5));
	float opacity = 1.0;
	if (first_pose || last_pose) {
		opacity = max(first_pose ? steam(UV, false, drift) : 0.0,
					  last_pose ? steam(UV, true, drift) : 0.0);
	}
	float depth = clamp(0.62 + 0.40 * drift + 0.19 * detail, 0.0, 1.0);
	vec3 mist = mix(vec3(0.847, 0.871, 0.904), vec3(1.0, 0.995, 0.986), depth);
	mist += vec3(0.02, 0.003, -0.006) * smoothstep(0.25, 0.85, UV.x);
	COLOR = vec4(mist, opacity * COLOR.a);
}
