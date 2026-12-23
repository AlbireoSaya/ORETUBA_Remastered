shader_type canvas_item;
render_mode unshaded, blend_premul_alpha;

uniform sampler2D portrait : source_color, filter_linear, repeat_disable;
uniform sampler2D previous_face : source_color, filter_linear, repeat_disable;
uniform vec4 face_box;
uniform vec4 previous_uv;
uniform float expression = 1.0;
uniform bool wire = false;
uniform vec2 cells;

void fragment() {
	vec4 ink = texture(portrait, UV);
	// The old facial features can contribute only inside their registered
	// rectangle. A different pose never binds a previous texture.
	if (expression < 1.0) {
		vec2 local = abs((UV - face_box.xy) / face_box.zw);
		float d = max(local.x, local.y);
		if (d < 1.0) {
			float w = (1.0 - smoothstep(0.91, 1.0, d)) * (1.0 - expression);
			vec2 prior = previous_uv.xy * UV + previous_uv.zw;
			ink = mix(ink, texture(previous_face, prior), w);
		}
	}
	if (wire) {
		vec2 grid = UV * cells / 3.0;
		vec3 coord = vec3(grid, grid.x - grid.y);
		vec3 distance_px = abs(fract(coord + 0.5) - 0.5) / max(fwidth(coord), vec3(0.0001));
		float stroke = 1.0 - smoothstep(0.1, 1.0, min(distance_px.x, distance_px.y));
		stroke = max(stroke, 0.56 * (1.0 - smoothstep(0.0, 0.84, distance_px.z)));
		ink.rgb = mix(ink.rgb, vec3(0.07, 0.82, 0.86) * ink.a, stroke * 0.53);
	}
	COLOR = ink;
}
