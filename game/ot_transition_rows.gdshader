shader_type canvas_item;
render_mode unshaded, blend_disabled;
// Exact row/column copy interface given independently proven counts, not
// an assertion of arbitrary native progress rounding. Both input textures
// must be the full opaque native-size composed ordinary pages.
uniform sampler2D old_page : filter_nearest, repeat_disable;
uniform sampler2D new_page : filter_nearest, repeat_disable;
uniform ivec2 native_size = ivec2(800, 600);
uniform int edge_rows = 0;
uniform bool from_center = false;
uniform bool scroll_enabled = false;
uniform int new_columns = 0;
uniform int scroll_direction = 2;
void fragment() {
	ivec2 q = clamp(ivec2(floor(UV*vec2(native_size))),ivec2(0),native_size-ivec2(1));
	vec4 result = vec4(0.0,0.0,0.0,1.0);
	if (scroll_enabled) {
		int old_columns = native_size.x-new_columns;
		if (scroll_direction == 2) {
			if (q.x < old_columns) {
				result = texelFetch(old_page,ivec2(q.x+new_columns,q.y),0);
			} else {
				result = texelFetch(new_page,ivec2(q.x-old_columns,q.y),0);
			}
		} else {
			if (q.x < new_columns) {
				result = texelFetch(new_page,ivec2(q.x+old_columns,q.y),0);
			} else {
				result = texelFetch(old_page,ivec2(q.x-new_columns,q.y),0);
			}
		}
	} else {
		int half_h = native_size.y/2;
		bool upper = q.y < edge_rows;
		bool lower = q.y >= native_size.y-edge_rows;
		if (upper || lower) {
			int src_y = upper ? q.y+(half_h-edge_rows) : q.y-(half_h-edge_rows);
			if (from_center) {
				result = texelFetch(old_page,ivec2(q.x,src_y),0);
			} else {
				result = texelFetch(new_page,ivec2(q.x,src_y),0);
			}
		} else if (from_center) {
			result = texelFetch(new_page,q,0);
		} else {
			result = texelFetch(old_page,q,0);
		}
	}
	COLOR = result;
}
