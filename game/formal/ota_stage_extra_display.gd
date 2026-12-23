extends RefCounted
## Remaining op96 display modes from the original OTA 3240 frame inventory.

const MOSAIC := 9
const ROTAXIS := 10
const ROTCENTER := 11

const DISPLAY_FUNCTIONS := """
vec4 ota_mosaic(vec2 uv, float progress) {
	ivec2 extent = textureSize(outgoing, 0);
	int phase256 = int(floor(progress * 256.0));
	int block = min(phase256, 256 - phase256);
	ivec2 pixel = clamp(ivec2(floor(uv * vec2(extent))), ivec2(0), extent - 1);
	if (block >= 2) {
		vec2 grid = floor((vec2(extent) - float(block)) * 0.5);
		vec2 origin = floor((vec2(pixel) - grid) / float(block)) * float(block) + grid;
		pixel = clamp(ivec2(origin), ivec2(0), extent - 1);
	}
	return phase256 >= 128 ? texelFetch(incoming, pixel, 0) : texelFetch(outgoing, pixel, 0);
}

float ota_det(vec2 a, vec2 b) {
	return a.x * b.y - a.y * b.x;
}

bool ota_in_frame(vec2 uv) {
	return all(greaterThanEqual(uv, vec2(0.0))) && all(lessThan(uv, vec2(1.0)));
}

vec2 ota_axis_vertex(vec2 corner, float c, float s, int axis, vec2 center) {
	vec3 rotated = vec3(corner, 0.0);
	if (axis == 2) {
		rotated.y *= c;
		rotated.z = corner.y * s;
	} else {
		rotated.x *= c;
		rotated.z = corner.x * (axis == 0 ? -s : s);
	}
	// Original 477DD4: projected source square, with the camera at z=2.
	return trunc((vec2(1.0) + vec2(rotated.x, -rotated.y) * (2.0 / (rotated.z + 2.0))) * center);
}

vec4 ota_rotaxis(vec2 uv, float progress, int axis) {
	int phase256 = int(floor(progress * 256.0));
	if (phase256 == 0) {
		return texture(outgoing, uv);
	}
	if (phase256 == 256) {
		return texture(incoming, uv);
	}
	if (phase256 == 128) {
		return vec4(0.0, 0.0, 0.0, 1.0);
	}
	bool swapped = phase256 > 128;
	float angle = float(phase256 + (swapped ? 256 : 0)) * 6.283185307179586 / 512.0;
	float c = cos(angle);
	float s = sin(angle);
	vec2 extent = vec2(textureSize(outgoing, 0));
	vec2 center = floor(extent * 0.5);
	vec2 tl = ota_axis_vertex(vec2(-1.0, 1.0), c, s, axis, center);
	vec2 tr = ota_axis_vertex(vec2(1.0, 1.0), c, s, axis, center);
	vec2 bl = ota_axis_vertex(vec2(-1.0, -1.0), c, s, axis, center);
	vec2 br = ota_axis_vertex(vec2(1.0, -1.0), c, s, axis, center);
	vec2 top_side = tr - br;
	vec2 bottom_side = bl - br;
	vec2 diagonals = tl - tr - bl + br;
	float determinant = ota_det(top_side, bottom_side);
	if (abs(determinant) < 0.5) {
		return vec4(0.0, 0.0, 0.0, 1.0);
	}
	float g = ota_det(diagonals, bottom_side) / determinant;
	float h = ota_det(top_side, diagonals) / determinant;
	vec2 pixel = uv * extent;
	vec2 first = tr - tl + g * (tr - pixel);
	vec2 second = bl - tl + h * (bl - pixel);
	vec2 at = pixel - tl;
	float inverse = ota_det(first, second);
	if (abs(inverse) < 0.000001) {
		return vec4(0.0, 0.0, 0.0, 1.0);
	}
	vec2 source = vec2(ota_det(at, second), ota_det(first, at)) / inverse;
	if (!ota_in_frame(source)) {
		return vec4(0.0, 0.0, 0.0, 1.0);
	}
	return swapped ? texture(incoming, source) : texture(outgoing, source);
}

vec4 ota_rotcenter(vec2 uv, float progress) {
	int phase512 = int(floor(progress * 512.0));
	float scale = float(512 - phase512) / 512.0;
	vec4 next = texture(incoming, uv);
	vec2 extent = vec2(textureSize(outgoing, 0));
	vec2 scaled = trunc(extent * scale);
	// 40A54B and 40A554 omit the affine layer below two source pixels.
	if (any(lessThan(scaled, vec2(2.0)))) {
		return next;
	}
	vec2 center = floor((extent - scaled) * 0.5) + scaled * 0.5;
	vec2 pixel = uv * extent - center;
	// The old rectangle shrinks while turning through 512-angle units.
	float angle = float(phase512) * 6.283185307179586 / 512.0;
	float c = cos(angle);
	float s = sin(angle);
	vec2 source = vec2(c * pixel.x - s * pixel.y, s * pixel.x + c * pixel.y) / scaled + vec2(0.5);
	return ota_in_frame(source) ? texture(outgoing, source) : next;
}
"""


static func recipe(values: Array) -> Dictionary:
	if values.size() != 5 or not values[1] is int or int(values[1]) <= 0:
		return {}
	match values[0]:
		2:
			if values.slice(1) == [1000, 0, 128, 0]:
				return {"duration_ms": 1000, "kind": MOSAIC, "style": Vector3i.ZERO}
		3:
			if values[2] in [0, 1, 2] and values[3] in [null, 0] and values[4] in [null, 0]:
				return {"duration_ms": values[1], "kind": ROTAXIS, "style": Vector3i(values[2], 0, 0)}
		4:
			if values[1] == 100 and values[2] == 1 and values[3] in [null, 0] and values[4] in [null, 0]:
				return {"duration_ms": 100, "kind": ROTCENTER, "style": Vector3i.ZERO}
	return {}
