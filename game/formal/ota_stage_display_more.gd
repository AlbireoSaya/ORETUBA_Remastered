extends RefCounted
## Additional source-backed op96 modes. Keep shared Stage job and settlement.

const ZOOM_REVEAL := 6
const WAVE := 7
const SCROLL := 8
const DISPLAY_FUNCTIONS := """
vec4 ota_mix8(vec4 a, vec4 b, int opacity) {
	ivec4 old_value = ivec4(round(a * 255.0));
	ivec4 new_value = ivec4(round(b * 255.0));
	return vec4(old_value + (((new_value - old_value) * opacity) >> 8)) / 255.0;
}

vec4 ota_zoom_reveal(vec2 uv, float progress) {
	int at = int(floor(progress * 256.0));
	ivec2 raster_size = textureSize(incoming, 0);
	ivec2 pixel = clamp(ivec2(floor(uv * vec2(raster_size))), ivec2(0), raster_size - ivec2(1));
	ivec2 extent = (raster_size * at) >> 8;
	vec4 old_value = texelFetch(outgoing, pixel, 0);
	if (any(equal(extent, ivec2(0)))) {
		return old_value;
	}
	ivec2 ratio = (extent << 16) / raster_size;
	ivec2 source = ((raster_size - extent) >> 1) + ((pixel * ratio) >> 16);
	vec4 new_value = texelFetch(incoming, source, 0);
	return at >= 255 ? new_value : ota_mix8(old_value, new_value, at);
}

int ota_cosine(int index) {
	ivec3 encoded = ivec3(round(texelFetch(ota_cosine_words, ivec2(index & 511, 0), 0).rgb * 255.0));
	return (encoded.x | (encoded.y << 8) | (encoded.z << 16)) - 65536;
}

vec4 ota_wave(vec2 uv, float progress, ivec3 recipe) {
	int duration_ms = recipe.x;
	int strength = recipe.y;
	int periodicity = recipe.z;
	int elapsed_ms = int(round(progress * float(duration_ms)));
	int envelope = 128 * min(elapsed_ms, duration_ms - elapsed_ms) / (duration_ms / 2);
	int amplitude = strength * ota_cosine(envelope - 128) >> 16;
	int scroll_phase = (periodicity * elapsed_ms / duration_ms) * strength;
	int logical_row = clamp(int(floor(uv.y * 600.0)), 0, 599);
	int row_angle = ((scroll_phase + logical_row * periodicity) >> 9) - 128;
	int distance = ota_cosine(row_angle) * amplitude >> 16;
	ivec2 raster_size = textureSize(incoming, 0);
	ivec2 pixel = ivec2(floor(uv * vec2(raster_size)));
	pixel.x -= int(round(float(distance * raster_size.x) / 800.0));
	if (pixel.x < 0 || pixel.x >= raster_size.x) {
		return vec4(0.0, 0.0, 0.0, 1.0);
	}
	int opacity = elapsed_ms * 255 / duration_ms;
	return ota_mix8(texelFetch(outgoing, pixel, 0), texelFetch(incoming, pixel, 0), opacity);
}

vec4 ota_scroll(vec2 uv, float progress, ivec3 recipe) {
	int elapsed_ms = int(round(progress * float(recipe.x)));
	int direction = recipe.y;
	bool vertical = (direction & 1) != 0;
	bool from_far_edge = direction >= 2;
	ivec2 raster_size = textureSize(incoming, 0);
	ivec2 pixel = clamp(ivec2(floor(uv * vec2(raster_size))), ivec2(0), raster_size - ivec2(1));
	int edge = vertical ? raster_size.y : raster_size.x;
	int slide = edge * elapsed_ms / recipe.x;
	int coordinate = vertical ? pixel.y : pixel.x;
	bool new_page = from_far_edge ? coordinate >= edge - slide : coordinate < slide;
	if (new_page) {
		coordinate += from_far_edge ? slide - edge : edge - slide;
	} else if (recipe.z != 0) {
		coordinate += from_far_edge ? slide : -slide;
	}
	if (vertical) {
		pixel.y = coordinate;
	} else {
		pixel.x = coordinate;
	}
	return new_page ? texelFetch(incoming, pixel, 0) : texelFetch(outgoing, pixel, 0);
}
"""


static func recipe(values: Array) -> Dictionary:
	if values.size() != 5:
		return {}
	if values[0] == 0 and values[2] in [5, 6] and values[3] in [null, 0] and values[4] in [null, 0]:
		if values[2] == 5 and values[1] in [300, 500, 800]:
			return {"duration_ms": values[1], "kind": 5, "style": Vector3i.ZERO}
		if values[2] == 6 and values[1] == 500:
			return {"duration_ms": 500, "kind": ZOOM_REVEAL, "style": Vector3i.ZERO}
	if values[0] == 1 and values[2] == 3 and values[3] in [500, 550] and values[4] == 768:
		if values[1] == 1000 or (values[1] == 1200 and values[3] == 550):
			return {"duration_ms": values[1], "kind": WAVE, "style": Vector3i(values[1], values[3], values[4])}
	if values[4] == null and _scroll_shape(values):
		return {"duration_ms": values[1], "kind": SCROLL, "style": Vector3i(values[1], values[2], values[3])}
	return {}


static func _scroll_shape(values: Array) -> bool:
	match values[0]:
		7:
			if values[3] == 2:
				return values[2] in range(4) and values[1] in [100, 300, 500, 600, 800, 1000, 2000]
			return values.slice(1,4) == [200, 2, 0]
		40:
			return values.slice(1,4) == [500, 0, 64]
	return false


static func cosine_texture() -> ImageTexture:
	var bytes := PackedByteArray()
	bytes.resize(512 * 3)
	for i in 512:
		var at := 3 * i
		var value := 65536 + int(cos(float(i) * TAU / 512.0) * 65536.0)
		bytes[at] = value & 255
		bytes[at+1] = (value >> 8) & 255
		bytes[at+2] = (value >> 16) & 255
	return ImageTexture.create_from_image(Image.create_from_data(512, 1, false, Image.FORMAT_RGB8, bytes))
