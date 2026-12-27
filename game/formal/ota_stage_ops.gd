extends RefCounted
## Source-derived operations for the two-page OTA stage.

const DISPLAY_HBLUR := 4
const DISPLAY_ZOOMFLIP_HISTORY := 5
const QUAKES := [107, 108, 110]
const RNG_MODULUS := 1000000000
const DISPLAY_FUNCTIONS := """
vec4 ota_hblur(vec2 uv, float progress) {
	int at = int(floor(progress * 129.0));
	int radius = at <= 64 ? at : 129 - at;
	ivec2 size = textureSize(incoming, 0);
	ivec2 center = clamp(ivec2(floor(uv * vec2(size))), ivec2(0), size - ivec2(1));
	if (radius == 0) {
		return at <= 64 ? texelFetch(outgoing, center, 0) : texelFetch(incoming, center, 0);
	}
	// The original C kernel copies edge samples and rounds with a truncated 16-bit reciprocal.
	ivec4 total = ivec4(0);
	for (int i = -radius; i <= radius; i++) {
		int distance = int(round(float(i) * float(size.x) / 800.0));
		ivec2 sample_at = ivec2(clamp(center.x + distance, 0, size.x - 1), center.y);
		vec4 pixel = at <= 64 ? texelFetch(outgoing, sample_at, 0) : texelFetch(incoming, sample_at, 0);
		total += ivec4(round(pixel * 255.0));
	}
	int inverse = 65536 / (2 * radius + 1);
	return vec4((total * inverse + ivec4(32768)) >> 16) / 255.0;
}
"""

const ACTOR_TONE := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D tone_map : filter_nearest, repeat_disable;
uniform bool monochrome = false;
uniform bool negative = false;
void fragment() {
	float alpha = COLOR.a;
	vec3 rgb = round(texture(TEXTURE, UV).rgb * 255.0);
	if (negative) {
		rgb = vec3(255.0) - rgb;
	}
	if (monochrome) {
		int grey = (29 * int(rgb.r) + 150 * int(rgb.g) + 77 * int(rgb.b)) >> 8;
		rgb = round(texelFetch(tone_map, ivec2(grey, 0), 0).rgb * 255.0);
	}
	COLOR = vec4(rgb / 255.0, alpha);
}
"""


static func hblur(values: Array) -> Dictionary:
	if values.size() != 5 or values[0] != 6 or values[2] != 0 or values[3] != 64 \
			or values[4] not in [null, 0] or values[1] not in [300, 500]:
		return {}
	return {"duration_ms": values[1], "kind": DISPLAY_HBLUR}


static func display_recipe(values: Array) -> Dictionary:
	var blur := hblur(values)
	if not blur.is_empty():
		return blur
	if values == [0, 500, 5, null, null]:
		return {"duration_ms": 500, "kind": DISPLAY_ZOOMFLIP_HISTORY}
	return {}


static func object_quake(opcode: int, values: Array, seed: int) -> Dictionary:
	if opcode == 110:
		if values.size() != 1 or values[0] not in [0, 1, null]:
			return {}
		return {"page": 1 if values[0] == 1 else 0, "job": {}}
	if opcode not in [107, 108] or values.size() != (8 if opcode == 107 else 9):
		return {}
	var duration_index := 2 if opcode == 107 else 3
	var cycles: int = 0 if opcode == 107 else values[2]
	if not values[0] is int or not values[1] is int or not values[duration_index] is int \
			or values[duration_index] < 0 or values[duration_index + 1] != null or values[duration_index + 2] != null \
			or values[duration_index + 3] != 1 or values[duration_index + 4] != 1 \
			or values[duration_index + 5] not in [0, 1, null] \
			or (opcode == 108 and (cycles not in [1, 2] or values[duration_index] == 0)):
		return {}
	var axis := Vector2i(values[0], values[1])
	return {"page": 1 if values[duration_index + 5] == 1 else 0,
		"job": {"axis": axis, "cycles": cycles, "duration_ms": values[duration_index],
		"elapsed_ms": -1.0, "offset": Vector2i.ZERO, "rng": _seed(seed) if cycles == 0 else PackedInt32Array(),
		"rng_index": 55, "unequal_sign": -1}}


static func set_object_quake(pages: Array, front: int, command: Dictionary) -> int:
	var index := front if command.page == 0 else 1 - front
	if command.job.is_empty():
		pages[index].erase("object_quake")
	else:
		pages[index]["object_quake"] = command.job
	return index


static func tick_object_quakes(pages: Array, delta_ms: float) -> Array[int]:
	var changed: Array[int] = []
	for i in pages.size():
		var job: Dictionary = pages[i].get("object_quake", {})
		if job.is_empty():
			continue
		var before: Vector2i = job.offset
		if not _advance_quake(job, delta_ms):
			pages[i].erase("object_quake")
			changed.append(i)
		elif before != job.offset:
			changed.append(i)
	return changed


static func object_offset(page: Dictionary) -> Vector2:
	var offset := Vector2(page.get("object_quake", {}).get("offset", Vector2i.ZERO))
	return preload("res://system/visual_options.gd").offset(offset)


static func _advance_quake(job: Dictionary, delta_ms: float) -> bool:
	job.elapsed_ms = 0.0 if job.elapsed_ms < 0.0 else job.elapsed_ms + delta_ms
	var elapsed := int(job.elapsed_ms)
	var duration: int = job.duration_ms
	if duration > 0 and elapsed >= duration:
		return false
	var gain := 1.0 - float(elapsed) / duration if duration > 0 else 1.0
	var axis: Vector2i = job.axis
	var x: float
	var y: float
	if job.cycles:
		var phase := (floori(float(job.cycles * 256 * elapsed) / duration) - 128) & 511
		var slope := int(cos(float(phase) * TAU / 512.0) * 65536.0)
		x = axis.x * slope >> 16
		y = axis.y * slope >> 16
	else:
		x = _draw(job)
		y = _draw(job)
		var sign_value: int = job.unequal_sign
		x = (x * sign_value if axis.x > axis.y else x - 0.5) * axis.x
		y = (y * sign_value if axis.y > axis.x else y - 0.5) * axis.y
		job.unequal_sign = -sign_value
	# Both sprite positions are original positions minus the task's native displacement.
	job.offset = -Vector2i(int(x * gain), int(y * gain)) if preload("res://system/visual_options.gd").shake else Vector2i.ZERO
	return true


static func _seed(seed: int) -> PackedInt32Array:
	var table := PackedInt32Array()
	table.resize(55)
	var prior := posmod(seed, RNG_MODULUS)
	var next := 1
	table[54] = prior
	for k in range(1, 55):
		var index := 21 * k % 55 - 1
		table[index] = next
		next = posmod(prior - next, RNG_MODULUS)
		prior = table[index]
	for _i in 3:
		_refresh(table)
	return table


static func _refresh(table: PackedInt32Array) -> void:
	for i in 24:
		table[i] = posmod(table[i] - table[i + 31], RNG_MODULUS)
	for i in range(24, 55):
		table[i] = posmod(table[i] - table[i - 24], RNG_MODULUS)


static func _draw(job: Dictionary) -> float:
	var table: PackedInt32Array = job.rng
	var i: int = job.rng_index
	if i == 55:
		_refresh(table)
		job.rng = table
		i = 0
	job.rng_index = i + 1
	return float(table[i]) / RNG_MODULUS


static func apply_actor_tone(pages: Array, front: int, pc: int, values: Array) -> Dictionary:
	if values.size() != 6 or not values[0] is int or values[0] not in range(5) \
			or values[1] not in [1, 2, 3] or values[2] != null or values[3] != null \
			or values[4] not in [0, 1] or values[5] != null:
		return {"ok": false, "status": "ota_actor_tone_recipe_unbound", "site": pc}
	var index := front if values[4] == 0 else 1 - front
	var key := str(values[0])
	var row: Dictionary = pages[index].rows.get(key, {})
	if row.get("asset", {}).is_empty():
		return {"ok": true, "status": "source_empty_row", "site": pc, "dirty_pages": []}

	var bitmap_id := str(row.get("bitmap_identity", ""))
	var peer: Dictionary = pages[1-index].rows.get(key, {})
	if not bitmap_id.is_empty() and peer.get("bitmap_identity") == bitmap_id:
		peer.erase("job")
		peer["dirty"] = false
		peer.erase("bitmap_identity")
	row.erase("job")
	row["dirty"] = false
	var tone: Dictionary = row.get("actor_tone", {})
	var style: int = values[1]
	var repeated: bool = tone.get("marker", 0) == style
	if not repeated or style == 3:
		_apply_tone_step(tone, style)
		tone["marker"] = 0 if repeated and style == 3 else style
		row["actor_tone"] = tone
	return {"ok": true, "status": "retained_tone" if repeated and style != 3 else "applied_tone",
		"site": pc, "dirty_pages": [index]}


static func _apply_tone_step(tone: Dictionary, style: int) -> void:
	var old: PackedByteArray = tone.get("palette", PackedByteArray())
	if old.is_empty() and style == 3:
		tone["negative"] = not tone.get("negative", false)
		return
	var palette := PackedByteArray()
	palette.resize(768)
	for i in 256:
		var at := i * 3
		var rgb := Vector3i(i, i, i) if old.is_empty() else Vector3i(old[at], old[at+1], old[at+2])
		var after := _tone_pixel(rgb, style)
		palette[at] = after.x
		palette[at+1] = after.y
		palette[at+2] = after.z
	tone["palette"] = palette


static func _tone_pixel(rgb: Vector3i, style: int) -> Vector3i:
	if style == 3:
		return Vector3i(255, 255, 255) - rgb
	var grey := (29 * rgb.x + 150 * rgb.y + 77 * rgb.z) >> 8
	if style == 1:
		return Vector3i(grey, grey, grey)
	# Original 4D9D40 has 128-unit multipliers and clamps through its initialized byte table.
	return Vector3i(mini(255, (grey * 152 >> 7) + 24), grey, maxi(0, (grey * 107 >> 7) - 4))


static func paint_actor_tone(node: TextureRect, row: Dictionary) -> void:
	var tone: Dictionary = row.get("actor_tone", {})
	if node.get_meta("ota_actor_tone", {}) == tone:
		return
	node.set_meta("ota_actor_tone", tone.duplicate(true))
	if tone.is_empty():
		node.material = null
		return
	var material := node.material as ShaderMaterial
	if material == null:
		var shader := Shader.new()
		shader.code = ACTOR_TONE
		material = ShaderMaterial.new()
		material.shader = shader
		node.material = material
	var palette: PackedByteArray = tone.get("palette", PackedByteArray())
	material.set_shader_parameter("monochrome", not palette.is_empty())
	material.set_shader_parameter("negative", tone.get("negative", false))
	if not palette.is_empty():
		material.set_shader_parameter("tone_map", ImageTexture.create_from_image(
			Image.create_from_data(256, 1, false, Image.FORMAT_RGB8, palette)))


static func place_actor_offstage(pages: Array, front: int, pc: int, values: Array) -> Dictionary:
	if values.size() != 5 or not values[0] is int or values[0] not in range(5) \
			or values[1] not in [0, 1, 2] or values[2] != 1 or values[3] not in [0, 1] or values[4] != null:
		return {"ok": false, "status": "ota_actor_offstage_recipe_unbound", "site": pc}
	var index := front if values[3] == 0 else 1 - front
	var row: Dictionary = pages[index].rows.get(str(values[0]), {})
	if row.get("asset", {}).is_empty():
		return {"ok": true, "status": "source_empty_row", "site": pc, "dirty_pages": []}
	var origin: Array = row.get("origin", [])
	var dimensions: Array = row.get("dimensions", [])
	if origin.size() != 2 or dimensions.size() != 2:
		return {"ok": false, "status": "ota_actor_offstage_geometry_unbound", "site": pc}
	var position := Vector2i(origin[0], origin[1])
	match int(values[1]):
		0: position.y = 600
		1: position.x = -int(dimensions[0])
		2: position.x = 800
	row.erase("job")
	row["dirty"] = false
	row["anchor"] = [400 + position.x - int(origin[0]), 600 + position.y - int(origin[1])]
	row["rect"] = [position.x, position.y, dimensions[0], dimensions[1]]
	return {"ok": true, "status": "placed_offstage", "site": pc, "dirty_pages": [index]}
