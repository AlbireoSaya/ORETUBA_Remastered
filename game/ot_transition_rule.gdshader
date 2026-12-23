shader_type canvas_item;
render_mode unshaded, blend_disabled;
// Candidate GPU port for opaque full ordinary composite pages (native pixel
// layout). Caller must preserve indexed grayscale mask and RGB8 precision;
// do not use color-space conversion/linear filtering for the mask.
uniform sampler2D old_page : filter_nearest, repeat_disable;
uniform sampler2D new_page : filter_nearest, repeat_disable;
uniform sampler2D index_mask : filter_nearest, repeat_disable;
uniform ivec2 native_size = ivec2(800, 600);
uniform int extent = 32;
uniform int progress = 0;
ivec3 rgb8(vec3 v) { return ivec3(floor(v*255.0+0.5)); }
int mask_at(ivec2 q) { return int(floor(texelFetch(index_mask,q,0).r*255.0+0.5)); }
void fragment() {
	ivec2 q = clamp(ivec2(floor(UV*vec2(native_size))),ivec2(0),native_size-ivec2(1));
	ivec3 a = rgb8(texelFetch(old_page,q,0).rgb);
	ivec3 b = rgb8(texelFetch(new_page,q,0).rgb);
	ivec3 out_rgb = b;
	if (progress <= 0) {
		out_rgb = a;
	} else if (progress < 255 && extent > 0) {
		int phase = ((256+extent)*progress)/256;
		int m = mask_at(q);
		int other_x = q.x ^ 1;
		bool paired = other_x < native_size.x;
		int other = paired ? mask_at(ivec2(other_x,q.y)) : -1;
		if (extent < 512 && paired && m >= phase && other >= phase) {
			out_rgb = a;
		} else if (extent < 512 && paired && m < phase-extent && other < phase-extent) {
			out_rgb = b;
		} else {
			int weight = clamp(((m-(phase-extent))*255)/extent,0,255);
			out_rgb = clamp(b + 2*ivec3(floor(vec3((a-b)*weight)/512.0)),ivec3(0),ivec3(255));
		}
	}
	COLOR = vec4(vec3(out_rgb)/255.0,1.0);
}
