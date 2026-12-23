
shader_type canvas_item;
uniform vec4 clip_bounds;
uniform bool clip_on = true;
uniform int pc_color_word = 0;
varying vec2 scene_position;
varying vec4 draw_tint;

void vertex() {
	scene_position = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
	draw_tint = COLOR;
}

void fragment() {
	if (clip_on && (any(lessThan(scene_position, clip_bounds.xy))
			|| any(greaterThanEqual(scene_position, clip_bounds.zw)))) {
		discard;
	}
	if (pc_color_word != 0) {
		vec4 pixel = texture(TEXTURE, UV);
		vec3 q = floor(pixel.rgb * 255.0 + 0.5);
		float luma = floor(dot(q, vec3(0.299, 0.587, 0.114)) + 0.5);
		if (pc_color_word == 1) {
			q = vec3(luma);
		} else if (pc_color_word == 2) {
			q = vec3(floor(luma * 152.0 / 128.0 + 24.5), luma, floor(luma * 107.0 / 128.0 - 3.5));
		} else if (pc_color_word == 3) {
			q = 255.0 - q;
		} else if (pc_color_word == 4) {
			q = floor(q * 128.0 / 255.0 + 0.5);
		} else if (pc_color_word == 5) {
			q = vec3(floor(q.r * 129.0 / 128.0 + 15.5), q.g, floor(q.b * 120.0 / 128.0 + 0.5));
		} else if (pc_color_word == 6) {
			q = vec3(floor(q.r * 126.0 / 128.0 - 6.5), q.g - 7.0, floor(q.b * 115.0 / 128.0 + 25.5));
		}
		COLOR = vec4(clamp(q, vec3(0.0), vec3(255.0)) / 255.0, pixel.a) * draw_tint;
	}
}
