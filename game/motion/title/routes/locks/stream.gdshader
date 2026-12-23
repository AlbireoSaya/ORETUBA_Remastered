shader_type canvas_item;
render_mode unshaded;

uniform sampler2D art : source_color, filter_linear, repeat_disable;
uniform vec3 strand_force;
uniform vec3 fabric_force;
uniform vec2 strength;
uniform float clock_s;
uniform bool wire;
varying vec2 original_position;
varying vec2 live_position;
varying float pigment;
varying float fabric;

// Position is the rest point, UV stores transverse reach and root-to-tip distance.
// Every rail of one section shares a load, preserving the order of its edges.
void vertex() {
	original_position = VERTEX;
	vec2 axis = COLOR.r > 0.5 ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
	fabric = step(0.5, COLOR.g);
	pigment = COLOR.b;
	float progress = UV.y;
	float phase = COLOR.a * 6.2831853;
	vec3 force = mix(strand_force, fabric_force, fabric);
	float load0 = mix(force.x, force.y, smoothstep(0.04, 0.68, progress));
	float load1 = mix(load0, force.z, smoothstep(0.43, 1.0, progress));
	float depth = mix(strength.x, strength.y, fabric);
	float delay = (3.7 + 0.5 * cos(phase)) * progress;
	float beat = clock_s * mix(1.81, 1.48, fabric);
	float ripple = 0.94 + 0.32 * sin(beat - delay + phase)
		+ 0.18 * sin(1.77 * beat - 1.58 * delay + phase * 1.7)
		+ 0.07 * sin(3.05 * beat - 2.7 * delay - 0.83 * phase);
	float drift = tanh(1.38 * depth * load1 * ripple);
	VERTEX += axis * UV.x * drift;
	live_position = VERTEX;
	COLOR = vec4(1.0);
}

// Misaki's grey locks and black ribbon cross narrow panes and a dark blue guard rail.
// Key out the blue as well as the highlights; include the AA rim on BOTH contours.
float grey_lock(vec3 c) {
	if (fabric > 0.5) {
		return 1.0 - smoothstep(0.52, 0.79, c.g);
	}
	return (1.0 - smoothstep(0.057, 0.129, c.b - c.r)) * (1.0 - smoothstep(0.78, 0.92, c.g));
}

float lock_edge(vec3 c, vec2 uv) {
	vec2 pad = fabric > 0.5 ? vec2(0.0, 0.84 / 600.0) : vec2(0.76 / 800.0, 0.0);
	return max(grey_lock(c), max(grey_lock(texture(art, uv + pad).rgb),
		grey_lock(texture(art, uv - pad).rgb)));
}

void fragment() {
	const vec2 size = vec2(800.0, 600.0);
	vec4 carried = texture(art, original_position / size);
	float matte = smoothstep(0.0, 0.075, length(original_position - live_position));
	if (pigment > 0.5) {
		vec3 behind = texture(art, live_position / size).rgb;
		matte *= max(lock_edge(carried.rgb, original_position / size), lock_edge(behind, live_position / size));
	}
	vec3 ink_color = mix(vec3(0.13, 0.97, 0.90), vec3(1.0, 0.73, 0.28), fabric);
	COLOR = wire ? vec4(ink_color, 0.87) : vec4(carried.rgb, matte);
}
