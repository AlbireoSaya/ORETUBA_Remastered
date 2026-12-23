shader_type canvas_item;
render_mode unshaded, blend_premul_alpha;

void fragment() {
	// Each bilinear sample averages a 2x2 block in the 4x glyph texture.
	vec2 texel = TEXTURE_PIXEL_SIZE;
	vec4 a = texture(TEXTURE, UV + vec2(-texel.x, -texel.y));
	vec4 b = texture(TEXTURE, UV + vec2( texel.x, -texel.y));
	vec4 c = texture(TEXTURE, UV + vec2(-texel.x,  texel.y));
	vec4 d = texture(TEXTURE, UV + vec2( texel.x,  texel.y));
	COLOR = (a + b + c + d) * 0.25;
}
