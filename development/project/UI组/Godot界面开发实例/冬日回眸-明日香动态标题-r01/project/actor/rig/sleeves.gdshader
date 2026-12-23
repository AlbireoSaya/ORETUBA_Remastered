shader_type canvas_item;
render_mode unshaded, blend_premul_alpha;

// The transparent portrait viewport already contains premultiplied colour.
// Sample it once. The optional F3 wire overlay follows the same mesh.
uniform sampler2D portrait : source_color, filter_linear, repeat_disable;
uniform bool wire = false;
uniform vec2 cells;

void fragment() {
	COLOR = texture(portrait, UV);
	if (wire) {
		// Each third horizontal, vertical and diagonal triangle edge.
		// The lines follow the source UV as drawn by the deformed mesh.
		vec2 grid = UV * cells / 3.0;
		vec3 coord = vec3(grid, grid.x - grid.y);
		vec3 distance_px = abs(fract(coord + 0.5) - 0.5) / max(fwidth(coord), vec3(0.0001));
		float stroke = 1.0 - smoothstep(0.1, 1.0, min(distance_px.x, distance_px.y));
		stroke = max(stroke, 0.56 * (1.0 - smoothstep(0.0, 0.84, distance_px.z)));
		COLOR.rgb = mix(COLOR.rgb, vec3(0.07, 0.82, 0.86) * COLOR.a, stroke * 0.53);
	}
}
