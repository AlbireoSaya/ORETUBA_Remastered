extends RefCounted
## OTA op43/op45 original crop geometry and per-page +150 zoom job.

const VIEW := Vector2(800, 600)


static func crop_source_window(stage, pc: int, values: Array) -> Dictionary:
	if values.size() != 5 or not values[0] is int or not values[1] is int \
			or not values[2] is int or not values[3] is int or values[2] <= 0 or values[3] <= 0 \
			or values[4] not in [null, 0, 1]:
		return stage._fail(pc, "ota_original_crop_recipe_unbound")
	var index: int = stage._page(values[4])
	if stage._backgrounds[index].texture == null:
		return stage._fail(pc, "ota_original_crop_background_unbound")
	var page: Dictionary = stage._pages[index]
	page.erase("pan")
	page.erase("adopted_background_box")
	var crop := Rect2(values[0], values[1], values[2], values[3])
	_set_crop(stage, index, crop)
	return stage._ok(pc, "applied").merged({"page": index, "source_crop": crop})


static func apply(stage, pc: int, opcode: int, values: Array, fast: bool) -> Dictionary:
	if not ((opcode == 43 and values.size() == 4) or (opcode == 45 and values.size() == 6)) \
			or values[0] not in ["1", "2", "3"] or not values[1] is int or not values[2] is int:
		return stage._fail(pc, "ota_original_zoom_recipe_unbound")
	if values.back() not in [null, 0, 1]:
		return stage._fail(pc, "ota_original_zoom_bank_unbound")
	var index: int = stage._page(values.back())
	var background: TextureRect = stage._backgrounds[index]
	if background.texture == null:
		return stage._fail(pc, "ota_original_zoom_background_unbound")
	if opcode == 45 and (not values[3] is int or int(values[3]) <= 0 or values[4] not in [null, "5"]):
		return stage._fail(pc, "ota_original_zoom_timing_unbound")
	var page: Dictionary = stage._pages[index]
	var dimensions := source_size(page, background)
	var target := endpoint(int(values[0]), Vector2(values[1], values[2]), dimensions)
	page.erase("adopted_background_box")
	page.erase("pan")
	if opcode == 43 or fast:
		_set_crop(stage, index, target)
		return stage._ok(pc, "applied").merged({"page": index, "crop": target})
	var start: Rect2 = page.get("zoom_crop", Rect2(page.camera, VIEW))
	page["pan"] = {"mode": "zoom", "from_crop": start, "to_crop": target, "duration_ms": values[3],
		"exponent": 5 if values[4] == "5" else 1, "elapsed_ms": 0.0, "started": false}
	return stage._ok(pc, "registered").merged({"page": index, "duration_ms": values[3], "from_crop": start, "to_crop": target})


static func tick(stage, delta: float) -> void:
	for index in 2:
		var page: Dictionary = stage._pages[index]
		var job: Dictionary = page.get("pan", {})
		if job.get("mode") != "zoom":
			continue
		if not job.started:
			job.started = true
			continue
		var duration_ms: int = job.duration_ms
		job.elapsed_ms = minf(job.elapsed_ms + delta * 1000.0, duration_ms)
		var elapsed := int(job.elapsed_ms)
		_set_crop(stage, index, at(job.from_crop, job.to_crop, duration_ms, elapsed, int(job.exponent)))
		if elapsed >= duration_ms:
			page.erase("pan")


static func layout(stage, index: int) -> void:
	var page: Dictionary = stage._pages[index]
	if not page.has("zoom_crop"):
		return
	var background: TextureRect = stage._backgrounds[index]
	if background.texture == null:
		return
	var crop: Rect2 = page.zoom_crop
	var scale := VIEW / crop.size
	background.size = source_size(page, background) * scale
	background.position = -crop.position * scale
	stage._fit_background(index)


static func source_size(page: Dictionary, background: TextureRect) -> Vector2:
	var size: Variant = page.get("background", {}).get("geometry", {}).get("native_size")
	if size is Array and size.size() == 2:
		return Vector2(size[0], size[1])
	return background.texture.get_size()


static func endpoint(ratio: int, center: Vector2, dimensions: Vector2) -> Rect2:
	var extent := (VIEW / ratio).floor()
	var available := (dimensions - extent).max(Vector2.ZERO)
	var origin := (center - (extent * 0.5).floor()).clamp(Vector2.ZERO, available)
	return Rect2(origin, extent)


static func at(start: Rect2, target: Rect2, duration_ms: int, elapsed_ms: int, exponent: int) -> Rect2:
	if elapsed_ms >= duration_ms:
		return target
	if exponent != 1:
		elapsed_ms = int(pow(float(elapsed_ms) / duration_ms, exponent) * duration_ms)
	var first := start.position.lerp(target.position, float(elapsed_ms) / duration_ms)
	var extent := start.size.lerp(target.size, float(elapsed_ms) / duration_ms)
	return Rect2(Vector2(int(first.x), int(first.y)), Vector2(int(extent.x), int(extent.y)))


static func _set_crop(stage, index: int, crop: Rect2) -> void:
	stage._pages[index]["zoom_crop"] = crop
	stage._pages[index].camera = crop.position
	layout(stage, index)
