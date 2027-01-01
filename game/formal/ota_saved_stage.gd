extends RefCounted
## Validate both physical pages before the host retires the current visit.
## Picture migration and resource identity checks still belong to the catalog.


static func valid(value: Variant) -> bool:
	if not value is Dictionary:
		return false
	if value.is_empty():
		return true
	if value.get("schema") not in [1, 2] or value.get("front") not in [0, 1] \
			or not value.get("pages") is Array or value.pages.size() != 2 \
			or not _display(value.get("display")):
		return false
	for page: Variant in value.pages:
		if not _page(page):
			return false
	for key in ["actor_light", "quake", "opening_ops"]:
		if value.has(key) and not value[key] is Dictionary:
			return false
	var opening: Dictionary = value.get("opening_ops", {})
	if not opening.is_empty() and (opening.get("page") not in [0, 1] or not opening.get("paper") is Dictionary):
		return false
	if value.has("particles"):
		if not value.particles is Array or value.particles.size() != 2:
			return false
		for part: Variant in value.particles:
			if not part is Dictionary or (not part.is_empty() and (not part.get("scene") is String \
					or not part.get("site") is int)):
				return false
	return true


static func _display(job: Variant) -> bool:
	if not job is Dictionary:
		return false
	if job.is_empty():
		return true
	# Schema 1 derives its outgoing page from the saved front on restore.
	return job.get("outgoing", 0) in [0, 1] and job.get("incoming", 0) in [0, 1] \
		and _number(job.get("duration")) and job.duration > 0 \
		and _number(job.get("elapsed")) and job.elapsed >= 0 \
		and job.get("kind", 0) is int and job.get("rule", {}) is Dictionary \
		and _number(job.get("softness", 0)) and job.get("style", Vector3i.ZERO) is Vector3i


static func _page(page: Variant) -> bool:
	if not page is Dictionary or not page.get("background") is Dictionary or not page.get("color") is Color \
			or not page.get("camera") is Vector2 or not page.camera.is_finite() \
			or not page.get("effects") is Dictionary or not page.get("rows") is Dictionary:
		return false
	for key in ["adopted_background_box", "zoom_crop"]:
		if page.has(key) and (not page[key] is Rect2 or not page[key].is_finite()):
			return false
	for key: Variant in page.rows:
		if not key is String or not key.is_valid_int() or not _row(page.rows[key]):
			return false
	return _pan(page.get("pan", {})) and page.get("object_quake", {}) is Dictionary


static func _row(row: Variant) -> bool:
	if not row is Dictionary or not row.get("asset", {}) is Dictionary:
		return false
	for key in ["anchor", "origin", "dimensions", "rect"]:
		if row.has(key) and not _numbers(row[key], 4 if key == "rect" else 2):
			return false
	if not _number(row.get("opacity", 1)) or not _number(row.get("rank", 0)):
		return false
	if not row.has("job"):
		return true
	var job: Variant = row.job
	return job is Dictionary and job.get("segment_ms") is int and job.segment_ms >= 0 \
		and job.get("segments") is int and job.segments >= 0 and job.get("primed") is bool \
		and _number(job.get("elapsed_ms")) and job.elapsed_ms >= 0 and job.get("rank_at_end") is int \
		and _numbers(job.get("from"), 4) and _numbers(job.get("to"), 4)


static func _pan(job: Variant) -> bool:
	if not job is Dictionary:
		return false
	if job.is_empty() or is_same(job.get("mode"), "distortion"):
		return true
	var mode: Variant = job.get("mode", "camera")
	# Pre-trajectory cameras store a pair of positions and seconds.
	if is_same(mode, "camera") and not job.has("points"):
		return job.get("from") is Vector2 and job.get("to") is Vector2 \
			and _number(job.get("elapsed")) and _number(job.get("duration")) and job.duration > 0
	if not job.get("started") is bool or not _number(job.get("elapsed_ms")) or job.elapsed_ms < 0:
		return false
	match mode:
		"camera":
			if not job.get("points") is Array or job.points.size() < 2 \
					or not job.get("segment_ms") is int or job.segment_ms <= 0:
				return false
			for point: Variant in job.points:
				if not point is Vector2 or not point.is_finite():
					return false
			return true
		"zoom":
			return job.get("from_crop") is Rect2 and job.get("to_crop") is Rect2 \
				and job.get("duration_ms") is int and job.duration_ms > 0 and job.get("exponent") is int
		"background_cross":
			return job.get("peer") in [0, 1] and job.get("duration") is int and job.duration > 0 \
				and job.get("repeats") is int and job.get("origin_ms") is int and _number(job.get("amount"))
		"camera_trail", "numeric_camera":
			return job.get("duration") is int and job.duration > 0
	return false


static func _number(value: Variant) -> bool:
	return value is int or (value is float and is_finite(value))


static func _numbers(values: Variant, count: int) -> bool:
	if not values is Array or values.size() != count:
		return false
	for value: Variant in values:
		if not _number(value):
			return false
	return true
