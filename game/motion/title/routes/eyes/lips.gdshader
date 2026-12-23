shader_type canvas_item;
render_mode unshaded;

uniform vec2 along;
uniform vec4 lip;
uniform float mood;
uniform float smile;
uniform bool wire;
varying vec2 chart;

void vertex() {
	chart = VERTEX;
}

void fragment() {
	vec2 p = chart - lip.xy;
	vec2 r = p / lip.zw;
	// The coloured line, teeth, fang and tongue are sampled together.
	// Both ends lift a little more than the centre. No input for scenes
	// with a bread crust or a hair tie in contact with the mouth.
	float fade = (1.0 - smoothstep(1.04, 1.64, abs(r.x))) * (1.0 - smoothstep(0.78, 1.79, abs(r.y)));
	float sides = min(1.12, r.x * r.x);
	float vertical = (0.042 - 0.13 * sides) * lip.z * (1.0 - smoothstep(0.1, 0.94, r.y));
	vertical += max(0.0, r.y) * 0.056 * lip.w;
	vec2 move = smile * mood * fade * vec2(0.083 * p.x, vertical);
	vec2 down = vec2(-along.y, along.x);
	vec3 art = texture(TEXTURE, UV - (move.x * along + move.y * down) * TEXTURE_PIXEL_SIZE).rgb;
	float cover = smoothstep(0.0, 0.03, fade) * step(0.00001, smile);
	if (wire) {
		float guide = (1.0 - smoothstep(0.5, 1.5, abs(p.y - move.y))) * (1.0 - smoothstep(0.96, 1.05, abs(r.x)));
		art = mix(art, vec3(0.97, 0.35, 0.27), guide);
		cover = max(cover, guide);
	}
	COLOR = vec4(art, cover);
}
