shader_type canvas_item;
render_mode unshaded;
// r12 .avatar img: 136% height, right -27%, top -14%. The outer
// three pixels are white mat and blue rule, outside the 50px portrait.
varying vec4 modulate_in;
void vertex() { modulate_in = COLOR; }
void fragment() {
	vec2 p = (UV - 0.5) * 56.0;
	float distance_from_center = length(p);
	vec2 frame = p / 50.0 + 0.5;
	float ratio = TEXTURE_PIXEL_SIZE.y / TEXTURE_PIXEL_SIZE.x;
	vec2 src = vec2(1.0 + (frame.x - 1.27) / (1.36 * ratio), (frame.y + 0.14) / 1.36);
	vec4 ink = texture(TEXTURE, clamp(src, vec2(0.0), vec2(1.0)));
	vec3 photo = mix(vec3(.875,.922,.945), ink.rgb, ink.a);
	vec3 mat = mix(photo, vec3(1.0), smoothstep(24.5, 25.5, distance_from_center));
	vec3 result = mix(mat, vec3(.62,.706,.76), smoothstep(26.5, 27.5, distance_from_center));
	COLOR = vec4(result, 1.0 - smoothstep(27.35, 28.0, distance_from_center)) * modulate_in;
}
