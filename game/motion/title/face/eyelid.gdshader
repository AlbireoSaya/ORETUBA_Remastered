shader_type canvas_item;
render_mode unshaded;

// The two eyes use different measured contours. Only small polygons in the
// face coordinate frame run this shader. Full resolution is one unit per texel.
uniform sampler2D profile : filter_linear, repeat_disable;
uniform bool far_eye = false;
uniform float blink = 0.0;
uniform vec2 gaze = vec2(0.0);
uniform float smile = 0.0;
uniform bool wire = false;
varying vec2 local;

void vertex() {
	local = VERTEX;
}

vec2 on_sheet(vec2 delta) {
	return vec2(dot(vec2(0.87758256, -0.47942554), delta),
		dot(vec2(0.47942554, 0.87758256), delta));
}

float inside(float d) {
	return 1.0 - smoothstep(-1.15, 1.15, d);
}

float oval(vec2 p, vec2 radii) {
	vec2 norm = p / radii;
	return 1.0 - smoothstep(0.34, 1.27, dot(norm, norm));
}

// The old lash cuts each strand at a different height on either side.
// Keep the original entry points and tangents, then taper to a shared tip.
vec3 lock(vec3 base, vec2 p, vec4 roots, vec2 slope, vec2 tip) {
	vec2 length_y = vec2(tip.y) - roots.yw;
	vec2 t = clamp((vec2(p.y) - roots.yw) / length_y, vec2(-0.22), vec2(1.0));
	vec2 edges = mix(roots.xz, vec2(tip.x), t * t) + length_y * slope * t * (1.0 - t);
	float distance_to_edge = min(p.x - edges.x, edges.y - p.x);
	float coverage = smoothstep(-1.27, 1.27, distance_to_edge) * (1.0 - smoothstep(tip.y - 1.9, tip.y + 0.15, p.y));
	float ink = smoothstep(-0.25, 2.86, distance_to_edge);
	float under = 1.0 - smoothstep(0.6, 6.2, edges.y - p.x);
	vec3 color = mix(vec3(0.131, 0.068, 0.101), vec3(0.293, 0.211, 0.260), ink);
	color -= vec3(0.038, 0.025, 0.019) * under;
	float penumbra = (1.0 - smoothstep(0.0, 5.0, abs(p.x - edges.y - 2.0)))
		* (1.0 - smoothstep(tip.y - 1.0, tip.y + 4.0, p.y));
	return mix(base - vec3(0.008, 0.039, 0.026) * penumbra, color, coverage);
}

// Interior strokes carry the dark centre lines of the wider locks below
// their cut into the newly visible part of the eyelid.
vec3 hair_line(vec3 base, vec2 p, vec2 root, vec2 end, float bend, float weight) {
	float t = clamp((p.y - root.y) / (end.y - root.y), 0.0, 1.0);
	float at = mix(root.x, end.x, t) + bend * t * (1.0 - t);
	float mark = (1.0 - smoothstep(0.4, 3.1, abs(p.x - at))) * (1.0 - smoothstep(0.0, 0.99, t));
	return mix(base, vec3(0.104, 0.056, 0.089), mark * weight);
}

vec3 underpaint(vec2 p, float crease, float width) {
	// Match the two sides of the original peach/rose shading. The old fold
	// above the eye is on the base art and remains untouched.
	float y = p.y;
	float x = p.x;
	vec3 skin;
	if (far_eye) {
		float fringe = 1.0 - smoothstep(-31.0, -11.0, y + 0.06 * x);
		skin = mix(vec3(1.0, 0.800, 0.722), vec3(0.976, 0.697, 0.643), fringe);
		skin -= vec3(0.0, 0.024, 0.018) * smoothstep(34.0, 63.0, y) * smoothstep(-42.0, 4.0, x);
		skin = lock(skin, p, vec4(-37.8, -54.5, -25.6, -57.6), vec2(-0.22, -0.34), vec2(-47.3, -25.7));
		skin = lock(skin, p, vec4(-14.4, -59.5, 3.2, -60.1), vec2(-0.27, -0.23), vec2(-31.2, -17.7));
		skin = lock(skin, p, vec4(11.5, -59.5, 34.8, -55.3), vec2(-0.31, -0.38), vec2(-5.6, -12.1));
		skin = lock(skin, p, vec4(44.3, -50.5, 63.6, -34.9), vec2(-0.41, -0.43), vec2(26.0, -8.0));
		skin = lock(skin, p, vec4(69.5, -24.0, 77.7, -11.4), vec2(-0.365, -0.62), vec2(60.4, 0.8));
		skin = hair_line(skin, p, vec2(-31, -56), vec2(-42, -29), 2.5, 0.46);
		skin = hair_line(skin, p, vec2(57, -41), vec2(36, -14), 3.8, 0.50);
	} else {
		skin = vec3(1.0, 0.817, 0.741);
		skin += vec3(0.0, 0.037, 0.032) * oval(p - vec2(-15.0, -55.0), vec2(83.0, 67.0));
		skin -= vec3(0.015, 0.040, 0.033) * smoothstep(60.0, 90.0, abs(x)) * (1.0 - smoothstep(-12.0, 22.0, y));
		skin = mix(skin, vec3(0.274, 0.198, 0.245), inside(x + 93.7 - 0.315 * y));
		skin = lock(skin, p, vec4(-92.0, -2.0, -74.0, -24.0), vec2(0.27, 0.19), vec2(-78.3, 15.1));
		skin = lock(skin, p, vec4(-69.2, -28.5, -51.4, -41.8), vec2(0.30, -0.02), vec2(-52.4, -5.9));
		skin = lock(skin, p, vec4(-44.0, -46.0, -26.7, -54.1), vec2(-0.012, -0.009), vec2(-38.8, -16.2));
		skin = lock(skin, p, vec4(15.0, -62.9, 29.4, -62.9), vec2(-0.135, -0.15), vec2(6.6, -24.0));
		skin = lock(skin, p, vec4(34.8, -62.6, 79.3, -51.0), vec2(-0.062, -0.46), vec2(25.7, -4.3));
		skin = lock(skin, p, vec4(91.6, -42.5, 104.7, -27.5), vec2(-0.37, -0.51), vec2(88.9, -10.7));
		skin = hair_line(skin, p, vec2(-81.3, -16), vec2(-78.8, 11), 1.2, 0.65);
		skin = hair_line(skin, p, vec2(-65.1, -33), vec2(-55.0, -10), -1.0, 0.72);
		skin = hair_line(skin, p, vec2(-36.5, -51), vec2(-39.7, -25), -1.0, 0.46);
		skin = hair_line(skin, p, vec2(45.7, -62.5), vec2(30.2, -10), 6.0, 0.90);
		skin = hair_line(skin, p, vec2(72.0, -55), vec2(48.3, -21), 4.1, 0.81);
	}
	float fold = abs(y - crease);
	float line = (1.0 - smoothstep(0.0, 1.85, fold)) * width * smoothstep(0.22, 0.85, blink);
	float shade = (1.0 - smoothstep(1.8, 10.0, fold)) * width;
	return skin * (vec3(1.0) - (line + 0.16 * shade) * vec3(0.19, 0.36, 0.37));
}

// Sub-pixel brush marks, wider at the roots than at the free ends.
float flick(vec2 p, vec2 a, vec2 b, float r) {
	vec2 v = b - a;
	float t = clamp(dot(p - a, v) / max(1.0, dot(v, v)), 0.0, 1.0);
	return inside(length(p - a - v * t) - r * (1.0 - t)) * (1.0 - smoothstep(0.74, 1.0, t));
}

float old_footprint(vec2 p, vec4 curve) {
	float x = p.x;
	float y = p.y;
	float start = smoothstep(-3.0, -0.35, y - curve.x);
	if (far_eye) {
		float nasal = -45.8 + 0.00245 * (y - 12.0) * (y - 12.0);
		nasal -= 18.0 * (1.0 - smoothstep(-31.0, -17.0, y));
		nasal = max(nasal, -45.35 - 0.47 * (y + 50.0) - 0.005 * (y + 50.0) * (y + 50.0));
		nasal -= 11.5 * smoothstep(32.0, 40.5, y);
		float temple = min(76.0 - 0.30 * y, max(31.0, 77.5 - 1.15 * y));
		float bottom = 53.0 + 6.7 * smoothstep(-37.0, 20.0, x);
		float edge = max(max(nasal - x, x - temple), y - bottom);
		return start * inside(edge - 1.4) * smoothstep(-57.0, -52.0, x);
	}
	float temple = max(-99.5, -96.8 + 0.313 * y);
	return start * inside(max(max(temple - x, x - 106.5), y - curve.z) - 1.7);
}

void fragment() {
	vec2 p = local;
	float x = p.x;
	float y = p.y;
	float b = blink;
	vec4 curve = texture(profile, vec2((128.5 + x) / 256.0, 0.5));
	float footprint = old_footprint(p, curve);

	float radius = far_eye ? 60.0 : 91.0;
	float middle = far_eye ? 8.0 : -1.5;
	float u = (x - middle) / radius;
	float span = abs(u);
	float core = 1.0 - smoothstep(0.63, 1.06, span);

	// The iris stays round as the blink sweeps over it. Motion decays into
	// the sclera, away from the corner and the fixed line of the upper lid.
	float gaze_x = far_eye ? smoothstep(-46.0, -29.0, x) * (1.0 - smoothstep(37.0, 54.0, x))
		: smoothstep(-70.0, -56.0, x) * (1.0 - smoothstep(49.0, 66.0, x));
	float gaze_y = smoothstep(-0.5, 18.0, y - curve.y) * (1.0 - smoothstep(23.0, 43.0, y));
	vec2 primary = far_eye ? vec2(-13.4, -29.0) : vec2(-9.1, -31.0);
	float glint = oval(p - primary, vec2(15.0, 13.0));
	vec2 move = gaze * vec2(far_eye ? 4.8 : 6.6, 4.2) * gaze_x * gaze_y;
	move *= 1.0 - 0.22 * glint;
	float lift = (2.35 * smile + 5.8 * b * b) * smoothstep(20.0, 42.5, y)
		* (1.0 - smoothstep(53.0, 72.0, y)) * (1.0 - smoothstep(0.68, 0.96, span));
	move.y -= lift;
	vec3 art = texture(TEXTURE, UV - on_sheet(move) * TEXTURE_PIXEL_SIZE).rgb;
	float reflected = oval(p - move - primary + vec2(4.0, 1.0), vec2(11.0, 8.4));
	art += vec3(0.095, 0.070, 0.059) * reflected * (0.45 * smile + length(gaze) * 0.52);

	// A relaxed blink falls low at the centre. With a smile the cheek lifts
	// the seam into the upward arch seen in the winter illustration.
	float up = smoothstep(0.08, 1.0, smile);
	float seam = mix(curve.w, (far_eye ? 6.5 : 8.0) + 23.0 * u * u, up);
	float taper = (1.0 - 0.35 * span * span) * (1.0 - smoothstep(0.82, 1.055, span));
	float depth = max(0.0, mix(curve.y - curve.x, (11.1 + 2.5 * up) * taper, b));
	depth *= 1.0 - 0.32 * smoothstep(0.63, 1.08, span) * (4.0 * b * (1.0 - b));
	float bottom = mix(curve.y, seam + 0.46 * depth, b);
	float top = bottom - depth;
	float center = (bottom + top) * 0.5;
	float strength = smoothstep(0.002, 0.105, b);
	float erase_top = inside(y - bottom);
	// Old pointed corners extend below the original aperture. Remove their
	// full silhouettes while the moving brush tips replace them.
	float tail = far_eye ? inside(52.25 - x) * inside(y - 21.4) : inside(x + 67.25) * inside(y - 36.3);
	float nose = far_eye ? inside(x + 39.8) * inside(y + 23.0) : inside(71.0 - x) * inside(y + 3.0);
	erase_top = max(erase_top, max(tail, nose));
	erase_top = mix(erase_top, 1.0, smoothstep(0.942, 0.984, b));
	float fold = mix(curve.x - 11.0, seam - 18.0 - up + 3.0 * u * u, b);
	vec3 plate = underpaint(p, fold, 1.0 - smoothstep(0.50, 0.79, span));

	// Preserve the fine lower brushwork as it rises and narrows. Sample just
	// the lash, never the whole iris, and stop at contact with the upper lid.
	float at_rest = far_eye ? 43.1 + 0.061 * (x + 10.0) : 42.7;
	float lower = mix(at_rest - lift, seam, smoothstep(0.60, 0.93, b));
	float contact = smoothstep(0.58, 0.94, b);
	float offset = (y - lower) / (1.0 - 0.71 * contact);
	float local_y = at_rest + max(1.75, offset);
	vec3 brush = texture(TEXTURE, UV + on_sheet(vec2(0.0, local_y - y)) * TEXTURE_PIXEL_SIZE).rgb;
	float keep = far_eye ? smoothstep(-54.0, -39.0, x) * (1.0 - smoothstep(18.0, 32.0, x))
		: smoothstep(-50.0, -35.0, x) * (1.0 - smoothstep(46.0, 63.0, x));
	keep *= (1.0 - smoothstep(12.0, 19.0, offset)) * (1.0 - smoothstep(0.84, 0.965, b));
	// Cast the shadow only into the visible opening. Tinting the hidden
	// half of a feathered mask would trace its outline on the closed lid.
	float gap = smoothstep(-0.45, 0.45, y - bottom) * inside(y - lower);
	float shade = contact * (1.0 - smoothstep(0.0, 10.0, y - bottom)) * 0.78 * gap;
	vec3 visible_eye = art * (vec3(1.0) - vec3(0.94, 1.0, 1.0) * shade * footprint);
	float sweep = smoothstep(0.41, 0.63, b) * inside(lower - y);
	vec3 result = mix(visible_eye, mix(plate, brush, keep), footprint * sweep);
	result = mix(result, plate, footprint * strength * erase_top);

	// Lashes gather into a single ink line and split at the two corners.
	// Both wings vary in opacity and colour down to the last brush tips.
	float tip = smoothstep(0.52, 1.0, span);
	float fringe = clamp((y - top) / max(0.08, depth), 0.0, 1.0);
	float warmth = tip * (0.14 + fringe * 0.86);
	vec3 ink = mix(vec3(0.007, 0.005, 0.021), vec3(0.432, 0.273, 0.241), warmth);
	float edge = max(top - y, y - bottom);
	float extent = mix(far_eye ? 1.12 : 1.16, 1.04, b);
	float body = inside(edge) * (1.0 - smoothstep(extent - 0.15, extent, span));
	body *= 1.0 - 0.34 * tip * fringe;
	float h = y - center;
	float outer = far_eye ? (x - 8.0) * 1.46 : -x;
	float inner = far_eye ? (-x + 8.0) * 1.46 : x;
	float slant = mix(-0.5, 0.2, up);
	vec2 fan = vec2(outer, h + slant * (outer - 69.0));
	float lashes = flick(fan, vec2(64.0, 2.0), vec2(76.0, 16.8), 3.4);
	lashes = max(lashes, flick(fan, vec2(70.0, 2.0), vec2(83.0, 19.0), 3.3));
	lashes = max(lashes, flick(fan, vec2(76.0, 0.0), vec2(90.0, 17.0), 2.9));
	lashes = max(lashes, flick(fan, vec2(82.0, -1.0), vec2(98.0, 12.0), 2.5));
	fan = vec2(inner, h - 0.18 * (inner - 63.0));
	lashes = max(lashes, flick(fan, vec2(59.0, 1.0), vec2(67.0, 11.0), 2.7));
	lashes = max(lashes, flick(fan, vec2(65.0, 1.0), vec2(75.0, 13.0), 2.5));
	lashes = max(lashes, flick(fan, vec2(71.0, 1.0), vec2(82.0, 13.5), 2.3));
	lashes = max(lashes, flick(fan, vec2(76.0, 0.0), vec2(89.0, 11.5), 2.0));
	float silk = 0.67 * lashes * (1.0 - smoothstep(4.0, 24.0, h));
	float cover = max(body, silk);
	float shine = oval(vec2(x + 0.18 * radius, h + 1.0), vec2(0.075 * radius, 2.1));
	shine += oval(vec2(x - 0.32 * radius, h - 0.1), vec2(0.063 * radius, 2.0));
	ink = mix(ink, vec3(0.990, 0.958, 0.925), shine * smoothstep(0.68, 1.0, b) * (0.32 + 0.53 * smile));
	float shadow = 0.12 * core * (1.0 - smoothstep(0.0, 6.0, edge));
	result *= vec3(1.0) - vec3(0.72, 1.0, 1.0) * shadow * strength;
	result = mix(result, ink, cover * strength);

	float alpha = max(footprint, max(cover * strength, smoothstep(0.0, 0.025, length(move))));
	if (wire) {
		float guide = max(inside(abs(top - y) - 0.3), inside(abs(bottom - y) - 0.3));
		guide = max(guide, inside(abs(lower - y) - 0.2) * keep);
		guide *= 1.0 - smoothstep(1.0, 1.06, span);
		guide = max(guide, inside(abs(length(p - primary - move) - 11.0) - 0.2));
		result = mix(result, vec3(0.23, 1.0, 0.85), guide);
		alpha = max(alpha, guide);
	}
	COLOR = vec4(result, alpha);
}
