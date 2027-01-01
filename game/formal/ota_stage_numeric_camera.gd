extends RefCounted
## Original op49 numerical zoom or rotation is a task of the current physical page.

const Trail := preload("res://formal/ota_stage_camera_trail.gd")
const MODE := "numeric_camera"
const STOPPED := "numeric_camera_stopped"

var _layers: Array[TextureRect] = [null, null]


func apply(stage, pc: int, values: Array, animate: bool) -> Dictionary:
	var job := recipe(values)
	if job.is_empty():
		return stage._fail(pc, "ota_original_numeric_camera_recipe_unbound")
	stage._complete_display()
	var index: int = stage._page(0)
	var page: Dictionary = stage._pages[index]
	if stage._backgrounds[index].texture == null:
		return stage._fail(pc, "ota_original_numeric_camera_background_unbound")
	job["mode"] = MODE
	job["elapsed_ms"] = 0.0
	job["started"] = false
	page.effects.erase(STOPPED)
	page["pan"] = job
	if not animate:
		_finish(stage, index, job)
		return stage._ok(pc, "applied").merged({"page": index, "source_rect": page.zoom_crop})
	stage._draw(index)
	return stage._ok(pc, "registered").merged({"page": index, "duration_ms": job.duration})


func paint(stage, index: int) -> void:
	var page: Dictionary = stage._pages[index]
	var job: Dictionary = page.get("pan", {})
	if job.get("mode") != MODE:
		job = page.effects.get(STOPPED, {})
	var layer := _layers[index]
	var background: TextureRect = stage._backgrounds[index]
	if job.is_empty() or background.texture == null:
		if is_instance_valid(layer):
			layer.hide()
			layer.texture = null
		return
	if not is_instance_valid(layer):
		layer = stage._texture_node(stage._page_roots[index])
		layer.name = "OTANumericCamera"
		stage._page_roots[index].move_child(layer, background.get_index() + 1)
		_layers[index] = layer
	layer.texture = background.texture
	layer.size = Vector2(_grid(stage, index))
	layer.material = background.material
	layer.show()
	_pose(stage, index, job)


func tick(stage, delta: float) -> void:
	for index in 2:
		var job: Dictionary = stage._pages[index].get("pan", {})
		if job.get("mode") != MODE:
			if is_instance_valid(_layers[index]) and _layers[index].visible \
					and not stage._pages[index].effects.has(STOPPED):
				paint(stage, index)
			continue
		if not job.started:
			job.started = true
			continue
		job.elapsed_ms += delta * 1000.0
		if job.elapsed_ms >= job.duration:
			_finish(stage, index, job)
		elif job.elapsed_ms >= 16.0:
			_pose(stage, index, job)


func detach(stage, index: int) -> bool:
	var page: Dictionary = stage._pages[index]
	var job: Dictionary = page.get("pan", {})
	if job.get("mode") != MODE:
		return false
	# The original task destructor preserves the displayed work pose.
	page.effects[STOPPED] = job
	page.erase("pan")
	return true


func _finish(stage, index: int, job: Dictionary) -> void:
	var page: Dictionary = stage._pages[index]
	var target: Vector2i = job.pivot
	page["zoom_crop"] = Rect2(Trail.final_crop([target.x, target.y, job.final_scale], _grid(stage, index)))
	page.erase("adopted_background_box")
	page.erase("pan")
	page.effects.erase(STOPPED)
	stage._draw(index)


func _pose(stage, index: int, job: Dictionary) -> void:
	var layer := _layers[index]
	if not is_instance_valid(layer):
		return
	var values := at(job, floori(job.elapsed_ms))
	var screen_pivot := Vector2(job.pivot)
	layer.position = Vector2.ZERO
	layer.scale = Vector2.ONE * values.x
	var base: TextureRect = stage._backgrounds[index]
	if base.has_meta(&"hd_projected"):
		layer.position = base.position + screen_pivot * (base.scale - Vector2.ONE)
		layer.scale *= base.scale
	layer.pivot_offset = screen_pivot
	layer.rotation = -float(int(values.y)) * TAU / 512.0
	layer.self_modulate.a = 1.0 if job.elapsed_ms < 16.0 else float(job.opacity) / 255.0


static func _grid(stage, index: int) -> Vector2i:
	var page: Dictionary = stage._pages[index]
	if page.has("background_work"):
		return Trail.VIEW
	var native: Variant = page.background.get("geometry", {}).get("native_size")
	if native is Array and native.size() == 2:
		return Vector2i(native[0], native[1])
	return Trail.VIEW


static func recipe(values: Array) -> Dictionary:
	if values.size() != 11 or not values[0] is int or not values[1] is int \
			or not values[6] is int or values[6] <= 0 or values[7] != 128 \
			or values[9] not in [null, 0] or values[10] not in [null, 0]:
		return {}
	var decoded: Array[float] = []
	for i: int in [2, 3, 4, 5, 8]:
		var input: Variant = values[i]
		if input == null:
			decoded.append(1.0 if i in [2, 4] else 0.0)
		elif str(input).is_valid_float():
			decoded.append(float(input))
		else:
			return {}
	if decoded[0] <= 0.0 or decoded[2] <= 0.0 or decoded[3] != floorf(decoded[3]):
		return {}
	return {"pivot": Vector2i(values[0], values[1]), "start_scale": decoded[0],
		"start_index": int(-512.0 * decoded[1]), "final_scale": decoded[2],
		"final_index": int(-512.0 * decoded[3]), "power": decoded[4],
		"duration": values[6], "opacity": values[7]}


static func at(job: Dictionary, elapsed_ms: int) -> Vector2:
	var fraction := clampf(float(elapsed_ms) / job.duration, 0.0, 1.0)
	if job.power < 0:
		fraction = 1.0 - pow(1.0 - fraction, -job.power)
	elif job.power > 0:
		fraction = pow(fraction, job.power)
	return Vector2(lerpf(job.start_scale, job.final_scale, fraction),
		int(lerpf(job.start_index, job.final_index, fraction)))
