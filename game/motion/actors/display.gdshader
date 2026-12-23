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
uniform sampler2D moving_face : source_color, filter_linear, repeat_disable;
uniform sampler2D previous_live : source_color, filter_linear, repeat_disable;
uniform vec4 moving_roi;
uniform vec4 previous_roi;
uniform vec4 ink_limit;
uniform vec4 prior_limit;
uniform vec4 body_map;
uniform vec4 prior_map;
uniform bool mapped = false;
uniform bool prior_mapped = false;
uniform vec4 clip_bounds;
uniform bool clip_on = false;
uniform int pc_color_word = 0;
uniform float vita_gray = 0.0;
uniform vec3 vita_gamma = vec3(1.0);
varying vec2 scene_position;
varying vec4 draw_tint;

void vertex() {
	scene_position = (MODEL_MATRIX * vec4(VERTEX,0.0,1.0)).xy;
	draw_tint = COLOR;
}

vec4 paint_at(sampler2D artwork, sampler2D features, vec4 roi, bool premultiplied, vec4 address, vec4 printed, vec2 at) {
	vec2 coord = at*address.xy+address.zw;
	if (any(lessThan(coord,printed.xy)) || any(greaterThan(coord,printed.zw))) { return vec4(0.0); }
	if (roi.z > 0.0 && all(greaterThanEqual(at,roi.xy)) && all(lessThan(at,roi.xy+roi.zw))) {
		vec2 local = (at-roi.xy)/roi.zw;
		vec2 guard = 1.0/vec2(textureSize(features,0));
		if (all(greaterThanEqual(local,guard)) && all(lessThan(local,vec2(1.0)-guard))) {
			return texture(features,local);
		}
	}
	vec4 ink = texture(artwork,coord);
	if (!premultiplied) { ink.rgb *= ink.a; }
	return ink;
}

void fragment() {
	if (clip_on && (any(lessThan(scene_position,clip_bounds.xy))
			|| any(greaterThanEqual(scene_position,clip_bounds.zw)))) {
		discard;
	}
	vec4 ink = paint_at(portrait,moving_face,moving_roi,mapped,body_map,ink_limit,UV);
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
			vec4 before = paint_at(previous_face,previous_live,previous_roi,prior_mapped,prior_map,prior_limit,prior);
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
	if (pc_color_word != 0 && ink.a > 0.0) {
		vec4 pixel = vec4(ink.rgb / ink.a, ink.a);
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
		ink.rgb = clamp(q,vec3(0.0),vec3(255.0)) * (ink.a/255.0);
	}
	if (ink.a > 0.0 && (vita_gray != 0.0 || any(notEqual(vita_gamma,vec3(1.0))))) {
		vec3 c = ink.rgb * draw_tint.rgb / ink.a;
		c = mix(c,vec3(dot(c,vec3(0.299,0.587,0.114))),vita_gray);
		COLOR = vec4(pow(max(c,vec3(0.00001)),vita_gamma)*ink.a,ink.a)*draw_tint.a;
	} else {
		COLOR = vec4(ink.rgb*draw_tint.rgb,ink.a)*draw_tint.a;
	}
}
