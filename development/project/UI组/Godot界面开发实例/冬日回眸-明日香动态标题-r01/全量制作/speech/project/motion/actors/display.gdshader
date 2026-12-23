shader_type canvas_item;
render_mode unshaded, blend_premul_alpha;

uniform sampler2D portrait : source_color, filter_linear, repeat_disable;
uniform sampler2D previous_face : source_color, filter_linear, repeat_disable;
uniform vec4 face_box;
uniform vec4 detail_box;
uniform vec4 detail_box_b;
uniform vec4 detail_box_c;
uniform vec4 detail_box_d;
uniform bool prior_at_half = false;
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
		if (detail_box.z > 0.0) {
			vec2 mark_uv = abs((UV - detail_box.xy) / detail_box.zw);
			d = min(d, max(mark_uv.x,mark_uv.y));
		}
		if (detail_box_b.z > 0.0) {
			vec2 mark_uv = abs((UV - detail_box_b.xy) / detail_box_b.zw);
			d = min(d, max(mark_uv.x,mark_uv.y));
		}
		if (detail_box_c.z > 0.0) {
			vec2 mark_uv = abs((UV - detail_box_c.xy) / detail_box_c.zw);
			d = min(d, max(mark_uv.x,mark_uv.y));
		}
		if (detail_box_d.z > 0.0) {
			vec2 mark_uv = abs((UV - detail_box_d.xy) / detail_box_d.zw);
			d = min(d, max(mark_uv.x,mark_uv.y));
		}
		if (d < 1.0) {
			vec2 prior = previous_uv.xy * UV + previous_uv.zw;
			vec4 before = texture(previous_face, prior);
			// A dark mark that moved should appear in only one position.
			// Keep the full expression clock for small tone differences.
			vec4 delta = abs(ink - before);
			float contrast = max(max(delta.r, delta.g), max(delta.b, delta.a));
			float mark = smoothstep(0.025, 0.14, contrast);
			float next_line = (expression == 0.5 && prior_at_half) ? 0.0 : step(0.5, expression);
			float amount = mix(expression, next_line, mark);
			float edge = 1.0 - smoothstep(0.91, 1.0, d);
			ink = mix(ink, before, edge * (1.0 - amount));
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
