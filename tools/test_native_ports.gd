extends SceneTree
## Run via test_native_ports.py in a clean project. Only deterministic
## synthetic buffers are used. Nothing is drawn or sent to an audio device.
const T := &"WinglessRaster"
const Integrity := preload("res://fast/integrity.gd")
const Scale := preload("res://fast/scale.gd")
const Mask := preload("res://fast/mask.gd")
const Seal := preload("res://fast/seal.gd")
const Pressure := preload("res://fast/pressure.gd")
var failures := 0


func _check(ok: bool, label: String) -> void:
	if not ok:
		printerr("FAIL ", label)
		failures += 1


func _bytes(size: int) -> PackedByteArray:
	var out := PackedByteArray()
	out.resize(size)
	for i in size:
		out[i] = (i * 307 + (i >> 5)) & 255
	return out


func _sha(data: PackedByteArray) -> String:
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	ctx.update(data)
	return ctx.finish().hex_encode()


func _region(image: Image, box: Rect2i, size: Vector2i) -> Image:
	var out := image.get_region(box)
	out.resize(size.x, size.y, Image.INTERPOLATE_BILINEAR)
	return out


func _scale(native: bool) -> void:
	var pixels := _bytes(4 * 83 * 67)
	var before := pixels.duplicate()
	var image := Image.create_from_data(83, 67, false, Image.FORMAT_RGBA8, pixels)
	for box: Rect2i in [Rect2i(3, 1, 79, 64), Rect2i(1, 1, 1, 62), Rect2i(8, 5, 71, 1)]:
		for size: Vector2i in [Vector2i(110, 51), Vector2i(99, 97), Vector2i(128, 128)]:
			var actual := Scale.sample(image, box, size) if native else Scale.crop_to(image, box, size)
			var expected := _region(image, box, size)
			_check(actual != null and actual.get_data() == expected.get_data(), "crop %s to %s" % [box, size])
	if native:
		_check(Scale.sample(image, Rect2i(-1, 0, 3, 4), Vector2i(3, 4)) == null, "reject negative crop")
		_check(Scale.sample(image, Rect2i(0, 0, 83, 67), Vector2i(5000, 5000)) == null, "limit output")
		var visible := pixels.duplicate()
		for i in range(0, visible.size(), 4):
			if visible[i + 3] == 0:
				visible.encode_u32(i, 0)
		_check(Scale.grid(pixels, Vector2i(83, 67), Vector2i(83, 67), Vector2.ZERO, Vector2.ONE) == visible,
			"identity grid")
	_check(image.get_data() == before, "source retained")


func _pcm(channels: int, width: int, count: int) -> void:
	var packet := _bytes(44 + channels * width * count)
	for i in 44:
		packet[i] = 0
	packet.encode_u32(0, 0x46464952)
	packet.encode_u32(4, packet.size() - 8)
	packet.encode_u32(8, 0x45564157)
	packet.encode_u32(12, 0x20746d66)
	packet.encode_u32(16, 16)
	packet.encode_u16(20, 1)
	packet.encode_u16(22, channels)
	packet.encode_u32(24, 48000)
	packet.encode_u32(28, 48000 * channels * width)
	packet.encode_u16(32, channels * width)
	packet.encode_u16(34, width * 8)
	packet.encode_u32(36, 0x61746164)
	packet.encode_u32(40, packet.size() - 44)
	var original := packet.duplicate()
	# Encode int16/int32 edge cases independently of the native decoder.
	var bits := width * 8
	var mask := (1 << bits) - 1
	for c in channels:
		var last := 0
		var slope := 0
		for j in count:
			var at := 44 + (j * channels + c) * width
			var value := original.decode_u16(at) if width == 2 else original.decode_u32(at)
			var delta := (value - last - slope) & mask
			var word := ((delta << 1) ^ -(delta >> (bits - 1))) & mask
			for b in width:
				packet[44 + (c * width + b) * count + j] = (word >> (8 * b)) & 255
			slope = value - last
			last = value
	var encoded := packet.duplicate()
	var raw: Variant = ClassDB.class_call_static(T, &"restore_wave", packet)
	_check(raw is PackedByteArray and raw == original and packet == encoded, "PCM %d/%d/%d" % [channels, width, count])
	packet.encode_u32(40, packet.size())
	_check(ClassDB.class_call_static(T, &"restore_wave", packet) == null, "reject corrupt packet")


func _blend(dst: Image, src: Image, native: bool, opacity: float) -> Image:
	var out := dst.duplicate() as Image
	var box := Rect2i(Vector2i.ZERO, src.get_size())
	if native:
		if not Mask.composite(out, src, box, box, opacity):
			return null
	else:
		if opacity != 1.0:
			var p := src.get_data()
			for i in range(3, p.size(), 4):
				p[i] = roundi(p[i] * opacity)
			src = Image.create_from_data(box.size.x, box.size.y, false, Image.FORMAT_RGBA8, p)
		out.blend_rect(src, box, Vector2i.ZERO)
	return out


func _compositors() -> void:
	var pixels := _bytes(4 * 97 * 77)
	var src := Image.create_from_data(97, 77, false, Image.FORMAT_RGBA8, pixels)
	var dst := Image.create_empty(97, 77, false, Image.FORMAT_RGBA8)
	dst.fill(Color(0.12, 0.64, 0.9))
	for opacity: float in [1.0, 0.375]:
		var actual := _blend(dst, src, true, opacity)
		_check(actual != null and actual.get_data() == _blend(dst, src, false, opacity).get_data(), "page over")
	var full := Rect2i(0, 0, 97, 77)
	var part := {"feather":3, "protect":[[10, 30, 4, 4]], "keep_alpha":true}
	var ref := dst.duplicate() as Image
	_check(Mask.apply(src, ref, full.size, part, Rect2(full), Vector2.ONE, true), "mask")
	var merged := Mask.compose(src, full, dst, full, full.size, part, Rect2(full))
	_check(merged != null and merged.get_data() == ref.get_data(), "portrait strips")
	var params := Mask._params(full.size, part, Rect2(full), Vector2.ONE, true)
	params.append_array(PackedFloat64Array([97, 77, 0, 0, 97, 77, 97, 77, 0, 0, 97, 77, 0, 0, 97, 77]))
	var layers: Variant = ClassDB.class_call_static(T, &"compose_layers", pixels, [dst.get_data()], params)
	_check(layers == ref.get_data(), "portrait layers")
	_scaled_layers(src, part)
	var inverted := pixels.duplicate()
	for i in inverted.size():
		if i % 4 != 3:
			inverted[i] ^= 255
	var filtered: Variant = ClassDB.class_call_static(T, &"bitmap_filter", pixels, PackedByteArray(),
			PackedFloat64Array([97, 77, 3, 0, 0, 0, 0, 0]))
	_check(filtered == inverted, "bitmap filter")
	_check(pixels == _bytes(pixels.size()) and src.get_data() == pixels, "unaltered source pixels")


func _scaled_layers(src: Image, part: Dictionary) -> void:
	# Cross multiple 16-row strips with odd widths, gaps and an overlap.
	var size := Vector2i(123, 87)
	var area := Rect2(Vector2.ZERO, Vector2(size))
	var upper := Rect2i(13, 2, 71, 42)
	var lower := Rect2i(2, 1, 89, 73)
	var top := _region(src, upper, size)
	var ref := _region(src, lower, size)
	_check(Mask.apply(top, ref, size, part, area, Vector2.ONE, true), "scaled mask")
	var merged := Mask.compose(src, upper, src, lower, size, part, area)
	_check(merged != null and merged.get_data() == ref.get_data(), "scaled portrait strips")
	var params := Mask._params(size, part, area, Vector2.ONE, true)
	params.append_array(PackedFloat64Array([97, 77, 13, 2, 71, 42]))
	var crops := [lower, Rect2i(4, 20, 39, 25)]
	var targets := [Rect2i(0, 0, 77, 62), Rect2i(65, 7, 51, 74)]
	ref.fill(Color(0, 0, 0, 0))
	for i in 2:
		var c: Rect2i = crops[i]
		var t: Rect2i = targets[i]
		ref.blit_rect(_region(src, c, t.size), Rect2i(Vector2i.ZERO, t.size), t.position)
		params.append_array(PackedFloat64Array([97, 77, c.position.x, c.position.y, c.size.x, c.size.y,
			t.position.x, t.position.y, t.size.x, t.size.y]))
	_check(Mask.apply(top, ref, size, part, area, Vector2.ONE, true), "piecewise mask")
	var pixels := src.get_data()
	var layers: Variant = ClassDB.class_call_static(T, &"compose_layers", pixels, [pixels, pixels], params)
	_check(layers == ref.get_data(), "scaled portrait layers")


func _pose() -> void:
	var points := PackedVector2Array([Vector2(1, 2), Vector2(3, 4)]).to_byte_array()
	var shape := PackedInt32Array([1, 0, 0, 0]).to_byte_array()
	shape.resize(16 + 2 * 24)
	shape.fill(0)
	shape.encode_u32(0, 1)
	shape.encode_float(24, 3)
	var params := PackedFloat64Array()
	params.resize(24)
	params.fill(0)
	params[10] = 2
	var adjusted: Variant = ClassDB.class_call_static(T, &"portrait_points", points, shape, params)
	var expected := PackedVector2Array([Vector2(7, 2), Vector2(3, 4)]).to_byte_array()
	_check(adjusted == expected, "pose")
	var mapped: Variant = ClassDB.class_call_static(T, &"map_portrait", points, points, expected, PackedFloat64Array([2]))
	_check(mapped == PackedVector2Array([Vector2(13, 2), Vector2(3, 4)]).to_byte_array(), "pose mapping")


func _median(callback: Callable) -> int:
	var samples := PackedInt64Array()
	callback.call()
	for i in 9:
		var start := Time.get_ticks_usec()
		callback.call()
		samples.append(Time.get_ticks_usec() - start)
	samples.sort()
	return samples[4]


func _bench() -> void:
	var data := _bytes(4 * 1280 * 960)
	var src := Image.create_from_data(1280, 960, false, Image.FORMAT_RGBA8, data)
	var dst := Image.create_empty(1280, 960, false, Image.FORMAT_RGBA8)
	dst.fill(Color(0.12, 0.64, 0.9))
	var box := Rect2i(0, 0, 1280, 960)
	var size := Vector2i(1440, 1080)
	var tests := [
		["sha256", _sha.bind(data), Integrity.digest.bind(data)],
		["scale", _region.bind(src, box, size), Scale.crop_to.bind(src, box, size)],
		["blend", _blend.bind(dst, src, false, 1.0), _blend.bind(dst, src, true, 1.0)],
	]
	for row: Array in tests:
		var slow: Variant = row[1].call()
		var fast: Variant = row[2].call()
		if slow is Image:
			_check(fast is Image and fast.get_data() == slow.get_data(), row[0] + " bytes")
		else:
			_check(slow == fast, row[0] + " digest")
		print(row[0], " median of 9, us: Godot ", _median(row[1]), ", native ", _median(row[2]))


func _initialize() -> void:
	var native := "--fallback" not in OS.get_cmdline_user_args()
	if ClassDB.class_exists(T) != native:
		printerr("Unexpected WinglessRaster availability")
		quit(1)
		return
	var tree := {"a":[1, {"b":[]}]}
	_check(Seal.apply(tree, true) == native and tree.a[1].b.is_read_only() == native, "tree sealing")
	_check(Pressure.headroom() is int, "memory budget")
	for length: int in [512, 513, 4096, 32761]:
		var data := _bytes(length)
		_check(Integrity.digest(data) == _sha(data), "digest")
		if native:
			_check(ClassDB.class_call_static(T, &"sha256_bytes", data) == _sha(data), "native digest")
		data[0] ^= 1
		_check(Integrity.digest(data) == _sha(data), "fresh digest")
	_scale(native)
	if native:
		for count: int in [1, 7, 8, 9, 16, 133]:
			for channels: int in [1, 2]:
				for width: int in [2, 4]:
					_pcm(channels, width, count)
		_compositors()
		_pose()
		if "--bench" in OS.get_cmdline_user_args():
			_bench()
	print("WinglessRaster ", "native " if native else "fallback ", "PASS" if failures == 0 else "FAIL")
	quit(0 if failures == 0 else 1)
