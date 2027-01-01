extends RefCounted
## Original op50 runs a camera path over one page-local 800 × 600 work surface.

const VIEW := Vector2i(800, 600)
const MODE := "camera_trail"
const Raster := preload("res://formal/ota_stage_camera_trail_raster.gd")

var _rasters: Array = [null, null]
var _active: Array = [{}, {}]


func apply(stage, pc: int, values: Array, fast: bool) -> Dictionary:
	var path := recipe(values)
	if path.is_empty():
		return stage._fail(pc, "ota_original_camera_trail_recipe_unbound")
	var index: int = stage._page(0)
	var page: Dictionary = stage._pages[index]
	if stage._backgrounds[index].texture == null:
		return stage._fail(pc, "ota_original_camera_trail_background_unbound")
	_release(index)
	page.erase("pan")
	path["site"] = pc
	if fast:
		_finish(stage, index, path)
		return stage._ok(pc, "applied").merged({"page": index, "source_rect": page.zoom_crop})
	path["mode"] = MODE
	path["elapsed_ms"] = 0.0
	path["started"] = false
	path["previous"] = []
	path["history"] = PackedVector4Array()
	page["pan"] = path
	stage._draw(index)
	return stage._ok(pc, "registered").merged({"page": index, "duration_ms": path.duration,
		"waypoint_count": path.points.size(), "opacity": path.opacity})


func tick(stage, delta: float) -> void:
	for index in 2:
		var page: Dictionary = stage._pages[index]
		var job: Dictionary = page.get("pan", {})
		if job.get("mode") != MODE:
			if not _active[index].is_empty():
				_release(index)
				stage._draw(index)
			continue
		if not job.started:
			job.started = true
		else:
			job.elapsed_ms += delta * 1000.0
		var elapsed := floori(job.elapsed_ms)
		if elapsed >= job.duration:
			_finish(stage, index, job)
			continue
		var next := sample(job, elapsed)
		if next.is_empty() or next == job.previous:
			continue
		job.previous = next
		var source_grid: Vector2i = _active[index].get("grid", VIEW)
		var box := draw_box(next, source_grid)
		job.history.append(Vector4(box.position.x, box.position.y, box.size.x, box.size.y))
		if _rasters[index] != null:
			_rasters[index].sample(job.history, job.opacity)
			_project(stage._backgrounds[index], _rasters[index].texture())
			stage._fit_background(index)


func paint(stage, index: int) -> bool:
	var page: Dictionary = stage._pages[index]
	var job: Dictionary = page.get("pan", {})
	if job.get("mode") != MODE:
		_release(index)
		return false
	var bg: TextureRect = stage._backgrounds[index]
	if bg.texture == null:
		return false
	# Called after the host has bound its normal background or op40 work image.
	if not is_same(_active[index].get("job"), job):
		var grid := VIEW
		if not page.has("background_work"):
			var native: Variant = page.background.get("geometry", {}).get("native_size")
			if native is Array and native.size() == 2:
				grid = Vector2i(native[0], native[1])
		_active[index] = {"job": job, "grid": grid}
		if DisplayServer.get_name() == "headless":
			return false
		if _rasters[index] == null:
			_rasters[index] = Raster.new(stage._stage)
		var seed := draw_box(job.points[0], grid)
		var initial := seed if job.reproject_first or job.opacity == 255 else Rect2i(Vector2i.ZERO, grid)
		_rasters[index].begin(bg.texture, grid, initial, page.color)
		_rasters[index].sample(job.history, job.opacity)
	if _rasters[index] == null:
		return false
	_project(bg, _rasters[index].texture())
	stage._fit_background(index)
	return true


func clear() -> void:
	for index in 2:
		_release(index)


func interrupt(stage, index: int) -> bool:
	var job: Dictionary = stage._pages[index].get("pan", {})
	if job.get("mode") != MODE:
		return false
	# Native task slot +0x0c calls the same endpoint commit as natural completion.
	_finish(stage, index, job)
	return true


func _release(index: int) -> void:
	if _active[index].is_empty():
		return
	_active[index] = {}
	if _rasters[index] != null:
		_rasters[index].reset()


func _finish(stage, index: int, job: Dictionary) -> void:
	var page: Dictionary = stage._pages[index]
	var final: Array = job.points.back()
	var grid := VIEW
	if not page.has("background_work"):
		var native: Variant = page.background.get("geometry", {}).get("native_size")
		if native is Array and native.size() == 2:
			grid = Vector2i(native[0], native[1])
	page["zoom_crop"] = Rect2(final_crop(final, grid))
	page.erase("adopted_background_box")
	page.erase("pan")
	_release(index)
	stage._draw(index)


static func _project(background: TextureRect, canvas: Texture2D) -> void:
	if canvas == null:
		return
	background.texture = canvas
	background.size = Vector2(VIEW)
	background.position = Vector2.ZERO
	background.material = null


static func recipe(values: Array) -> Dictionary:
	if values.size() != 7 or not values[0] is String or values[1] not in [null, 0, 1] \
			or not values[2] is int or values[2] < 0 or values[3] not in [128, 255] \
			or values[5] not in [null, 0] or values[6] not in [null, 0]:
		return {}
	var power := 0.0
	if values[4] != null:
		var token := str(values[4]).strip_edges()
		if not token.is_valid_float():
			return {}
		power = float(token)
		if power not in [-4.0, -3.0, -2.0, 0.0, 2.0]:
			return {}
	# The original accepts adjacent triples as well as spaces and commas between them.
	var path := RegEx.new()
	path.compile("\\(\\s*(-?\\d+)\\s*,\\s*(-?\\d+)\\s*,\\s*(\\d+(?:\\.\\d+)?)\\s*\\)")
	var points: Array = []
	var end := 0
	for match_result: RegExMatch in path.search_all(values[0]):
		var separator: String = values[0].substr(end, match_result.get_start() - end).strip_edges()
		if separator not in ["", ","]:
			return {}
		var scale := float(match_result.get_string(3))
		if scale < 1.0:
			return {}
		points.append([int(match_result.get_string(1)), int(match_result.get_string(2)), scale])
		end = match_result.get_end()
	if points.size() < 2 or not values[0].substr(end).strip_edges().is_empty():
		return {}
	return {"points": points, "x": _coefficients(points, 0), "y": _coefficients(points, 1),
		"power": power, "duration": values[2] if values[2] != 0 else 1000, "opacity": values[3],
		"reproject_first": values[1] == 1}


static func sample(path: Dictionary, elapsed_ms: int) -> Array:
	if elapsed_ms >= path.duration or (path.opacity != 255 and elapsed_ms < 16):
		return []
	var t := _f32(float(elapsed_ms) / path.duration)
	if path.power < 0.0:
		t = _f32(1.0 - _f32(pow(_f32(1.0 - t), -path.power)))
	elif path.power > 0.0:
		t = _f32(pow(t, path.power))
	var points: Array = path.points
	var coordinate := _f32(t * (points.size() - 1))
	var span := mini(int(coordinate), points.size() - 2)
	var fraction := _f32(coordinate - span)
	var first: Array = points[span]
	var last: Array = points[span + 1]
	return [
		int(_spline(first[0], last[0], path.x[span], path.x[span + 1], fraction)),
		int(_spline(first[1], last[1], path.y[span], path.y[span + 1], fraction)),
		_f32(first[2] + _f32(fraction * _f32(last[2] - first[2]))),
	]


static func draw_box(point: Array, grid: Vector2i = VIEW) -> Rect2i:
	var scale: float = point[2]
	return Rect2i(
		int(_f32(point[0] - _f32(_f32(point[0] * scale) + 0.5))),
		int(_f32(point[1] - _f32(_f32(point[1] * scale) + 0.5))),
		int(_f32(_f32(grid.x * scale) + 0.5)),
		int(_f32(_f32(grid.y * scale) + 0.5)),
	)


static func final_crop(point: Array, grid: Vector2i = VIEW) -> Rect2i:
	var scale: float = point[2]
	return Rect2i(
		int(_f32(_f32(point[0] - _f32(point[0] / scale)) + 0.5)),
		int(_f32(_f32(point[1] - _f32(point[1] / scale)) + 0.5)),
		int(_f32(_f32(grid.x / scale) + 0.5)),
		int(_f32(_f32(grid.y / scale) + 0.5)),
	)


static func _coefficients(points: Array, axis: int) -> PackedFloat32Array:
	var line := PackedFloat32Array()
	line.resize(points.size())
	if points.size() <= 2:
		return line
	var divisor := PackedFloat32Array()
	divisor.resize(points.size())
	divisor[1] = 4.0
	line[1] = points[2][axis] - 2 * points[1][axis] + points[0][axis]
	for i in range(2, points.size() - 1):
		divisor[i] = 4.0 - _f32(1.0 / divisor[i - 1])
		# The native forward sweep subtracts previous divisor × its reciprocal.
		line[i] = points[i + 1][axis] - 2 * points[i][axis] + points[i - 1][axis] - 1.0
	for i in range(points.size() - 2, 0, -1):
		line[i] = _f32(line[i] - line[i + 1]) / divisor[i]
	return line


static func _spline(start: int, end: int, a: float, b: float, t: float) -> float:
	var linear := _f32(end - start - _f32(_f32(2.0 * a) + b))
	var quadratic := _f32(_f32(3.0 * a) + _f32(t * _f32(b - a)))
	return _f32(start + _f32(t * _f32(linear + _f32(t * quadratic))))


static func _f32(value: float) -> float:
	return PackedFloat32Array([value])[0]
