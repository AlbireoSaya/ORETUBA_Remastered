extends SceneTree
## Synthetic RGBA only. Compare every base pixel against a scalar reference,
## including the two rounded box passes used after premultiplication.
const Effects := preload("res://formal/ot_portrait_effects.gd")


func _initialize() -> void:
	var ok := _verify(Vector2i(1, 1)) and _verify(Vector2i(3, 9)) and _verify(Vector2i(37, 23))
	if ok and "--large-portrait" in OS.get_cmdline_user_args():
		ok = _large()
	print("Portrait filters ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _pattern(size: Vector2i) -> Image:
	var data := PackedByteArray()
	data.resize(size.x * size.y * 4)
	var random := RandomNumberGenerator.new()
	random.seed = 7112027
	for i in size.x * size.y:
		data.encode_u32(i * 4, random.randi())
		if i % 5 == 0:
			data[i * 4 + 3] = 0
		elif i % 3 == 0:
			data[i * 4 + 3] = 255
	return Image.create_from_data(size.x, size.y, false, Image.FORMAT_RGBA8, data)


func _verify(size: Vector2i) -> bool:
	var source := _pattern(size)
	var mip: Image = source.duplicate()
	if mip.generate_mipmaps() != OK:
		return false
	var input := source.get_data()
	var levels := mip.get_data()
	for tone in 7:
		var colored := _reference(input, tone)
		for radius: int in [0, 2, 4, 8]:
			var word := tone | (radius << 16)
			var expected := _blur(colored, size, radius) if radius else colored
			var flat := Effects.raster(source, word, size)
			if flat == null or flat.get_size() != size or flat.get_data() != expected:
				printerr("Base pixels ", size, " word ", word)
				return false
			if flat.generate_mipmaps() != OK:
				return false
			var filtered := Effects.raster(mip, word, size)
			if filtered == null or filtered.get_data() != flat.get_data() or input != source.get_data() or levels != mip.get_data():
				printerr("Mipmap chain or input changed ", size, " word ", word)
				return false
	return Effects.raster(source, -1, size) == null and Effects.raster(source, 7, size) == null


func _reference(input: PackedByteArray, tone: int) -> PackedByteArray:
	var output := input.duplicate()
	for i in range(0, input.size(), 4):
		var rgb := Effects.color_sample(input[i], input[i + 1], input[i + 2], tone)
		output[i] = rgb.x
		output[i + 1] = rgb.y
		output[i + 2] = rgb.z
	return output


func _blur(input: PackedByteArray, size: Vector2i, radius: int) -> PackedByteArray:
	var plane := input.duplicate()
	for i in range(0, input.size(), 4):
		for c in 3:
			plane[i + c] = roundi(float(input[i + c]) * input[i + 3] / 255)
	for step: Vector2i in [Vector2i.RIGHT, Vector2i.DOWN]:
		var next := plane.duplicate()
		for y in size.y:
			for x in size.x:
				var sum := Vector4i.ZERO
				for distance in range(-radius, radius + 1):
					var p := (Vector2i(x, y) + distance * step).clamp(Vector2i.ZERO, size - Vector2i.ONE)
					var i := (p.y * size.x + p.x) * 4
					sum += Vector4i(plane[i], plane[i + 1], plane[i + 2], plane[i + 3])
				for c in 4:
					next[(y * size.x + x) * 4 + c] = roundi(float(sum[c]) / (2 * radius + 1))
		plane = next
	for i in range(0, plane.size(), 4):
		for c in 3:
			var a := plane[i + 3]
			plane[i + c] = mini(255, roundi(float(plane[i + c]) * 255 / a)) if a > 0 else 0
	return plane


func _large() -> bool:
	# Exercise the script fallback even in a release with the native filter.
	# Leave a partial final strip, and also call it from a background worker.
	var edge := _pattern(Vector2i(641, 411))
	for tone in range(1, 7):
		var expected := _reference(edge.get_data(), tone)
		if Effects._colored(edge.get_data(), tone) != expected:
			return false
		if not OS.has_feature("nothreads"):
			var worker := Thread.new()
			if worker.start(Effects._colored.bind(edge.get_data(), tone)) != OK or worker.wait_to_finish() != expected:
				return false
	var size := Vector2i(1980, 3486)
	var source := _pattern(size)
	var input := source.get_data()
	for tone: int in [5, 6]:
		var base := OS.get_static_memory_usage()
		var start := Time.get_ticks_usec()
		var image := Effects.raster(source, tone, size)
		var elapsed := Time.get_ticks_usec() - start
		var peak := OS.get_static_memory_peak_usage()
		if image == null or image.get_size() != size or image.get_data() != _reference(input, tone) or input != source.get_data():
			printerr("Large portrait ", tone)
			return false
		print("TONE", tone, " ", JSON.stringify({"ms": elapsed / 1000.0, "pixels": size.x * size.y,
			"peak_over_start": maxi(0, peak - base)}))
	return true
