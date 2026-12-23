shader_type canvas_item;
render_mode unshaded;

uniform int phase = 0;
uniform sampler2D source_picture : filter_nearest, repeat_disable;

ivec4 sample_native(int index, ivec2 scale, ivec2 subpixel) {
	if (index < 0 || index >= 921600) {
		return ivec4(0, 0, 0, 255);
	}
	ivec2 physical = ivec2(index % 1280, index / 1280) * scale + subpixel;
	return ivec4(round(texelFetch(source_picture, physical, 0) * 255.0));
}

void fragment() {
	vec2 native = UV * vec2(1280.0, 720.0);
	ivec2 pixel = clamp(ivec2(native), ivec2(0), ivec2(1279, 719));
	ivec2 scale = max(textureSize(source_picture, 0) / ivec2(1280, 720), ivec2(1));
	ivec2 subpixel = min(ivec2(fract(native) * vec2(scale)), scale - ivec2(1));
	vec2 delta = vec2(pixel) + vec2(0.0, 300.0);
	float radius = length(delta);
	ivec2 vector_q15 = ivec2(delta * (32767.0 / radius));
	int row = (int(radius * 4.0) - phase * 4) % 2000;
	row = row < 0 ? row + 2000 : row;
	int amplitude = int(sin(float(row) * TAU / 2000.0) * 35.0);
	ivec2 offset = vector_q15 * amplitude;
	ivec2 fraction = (offset >> ivec2(12)) & ivec2(15);
	int base = pixel.y * 1280 + pixel.x + (offset.x >> 16) + (offset.y >> 16) * 1280;
	ivec4 top = ((16 - fraction.x) * sample_native(base, scale, subpixel) + fraction.x * sample_native(base + 1, scale, subpixel)) >> 4;
	ivec4 bottom = ((16 - fraction.x) * sample_native(base + 1280, scale, subpixel) + fraction.x * sample_native(base + 1281, scale, subpixel)) >> 4;
	COLOR = vec4(((16 - fraction.y) * top + fraction.y * bottom) >> 4) / 255.0;
}
