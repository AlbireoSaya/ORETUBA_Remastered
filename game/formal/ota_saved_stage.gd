extends RefCounted
## Validate both physical pages before the host retires the current visit.
## Picture migration and resource identity checks still belong to the catalog.
const HazeTables := preload("res://formal/ota_stage_haze_tables.gd")


static func valid(value: Variant) -> bool:
	if not value is Dictionary:
		return false
	if value.is_empty():
		return true
	if value.get("schema") not in [1, 2] or value.get("front") not in [0, 1] \
			or not value.get("pages") is Array or value.pages.size() != 2 \
			or not value.get("foreground_order_revision", 0) is int or not _display(value.get("display")):
		return false
	if value.schema == 2 and not value.display.is_empty():
		var outgoing: Variant = value.display.get("outgoing")
		# Deferred swaps keep the old front until the transition finishes.
		if outgoing == null or outgoing == value.display.get("incoming", value.front) \
				or (value.display.has("incoming") and outgoing != value.front):
			return false
	for page: Variant in value.pages:
		if not _page(page):
			return false
	if not value.get("actor_light", {}) is Dictionary or not value.get("opening_ops", {}) is Dictionary \
			or not _quake(value.get("quake", {})):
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
		and job.get("kind") is int and job.get("rule", {}) is Dictionary \
		and _number(job.get("softness", 0)) and job.get("style", Vector3i.ZERO) is Vector3i


static func _picture(asset: Variant) -> bool:
	return asset is Dictionary and asset.get("files", {}) is Dictionary and asset.get("geometry", {}) is Dictionary \
		and asset.get("image_selection_request", {}) is Dictionary


static func _page(page: Variant) -> bool:
	if not page is Dictionary or not _picture(page.get("background")) or not page.get("color") is Color \
			or not page.get("camera") is Vector2 or not page.camera.is_finite() \
			or not page.get("effects") is Dictionary or not page.get("rows") is Dictionary:
		return false
	for key in ["adopted_background_box", "zoom_crop"]:
		if page.has(key) and (not page[key] is Rect2 or not page[key].is_finite()):
			return false
	for key: Variant in page.rows:
		if not key is String or not key.is_valid_int() or not _row(page.rows[key]):
			return false
	if page.effects.has("numeric_camera_stopped"):
		var stopped: Variant = page.effects.numeric_camera_stopped
		if not stopped is Dictionary or not is_same(stopped.get("mode"), "numeric_camera") or not _pan(stopped):
			return false
	return _object_quake(page.get("object_quake", {})) and _haze(page.effects) \
		and (not page.has("pan") or _pan(page.pan, page.effects))


static func _row(row: Variant) -> bool:
	if not row is Dictionary or not _picture(row.get("asset", {})) or not row.get("asset_key", "") is String:
		return false
	for key in ["anchor", "origin", "dimensions", "rect"]:
		if row.has(key) and not _numbers(row[key], 4 if key == "rect" else 2):
			return false
	if not _number(row.get("opacity", 1)) or not _number(row.get("rank", 0)):
		return false
	var transform: Variant = row.get("actor_transform", {})
	if not transform is Dictionary or (not transform.is_empty() and (not row.has("origin") \
			or not _number(transform.get("zoom", 1)) or not transform.get("rotation_steps", 0) is int)):
		return false
	if not row.has("job"):
		return true
	var job: Variant = row.job
	if not (row.has("origin") and row.has("rect") and job is Dictionary \
		and job.get("segment_ms") is int and job.segment_ms >= 0 \
		and job.get("segments") is int and job.segments >= 0 and job.get("primed") is bool \
		and _number(job.get("elapsed_ms")) and job.elapsed_ms >= 0 and job.get("rank_at_end") is int \
		and _numbers(job.get("from"), 4) and _numbers(job.get("to"), 4)):
		return false
	return _motion(job)


# The foreground worker indexes all tracks with the same segment. A partial
# track may draw the current frame correctly but fail on the very next tick.
static func _motion(job: Dictionary) -> bool:
	var count: int = job.segments
	var duration: int = count * job.segment_ms
	if not job.get("repeat", false) is bool or not job.get("cycle_rank", 0) is int:
		return false
	for key in ["rank_events", "cycle_rank_events"]:
		if job.has(key) and not _tracks(job[key], 2):
			return false
	if job.has("cycle_rank_events") and not job.has("cycle_rank"):
		return false
	if job.has("alpha_points") and not _numbers(job.alpha_points, count + 1):
		return false
	if job.has("transform_points") and not _tracks(job.transform_points, 2, count + 1):
		return false
	if not job.has("waypoints"):
		return job.get("bounce") is bool and _number(job.get("sway_x", 0)) \
			and is_same(job.get("total_ms", duration), duration)
	if not _tracks(job.waypoints, 4, count) or not _numbers(job.get("vertical_excursions"), count) \
			or (job.has("vertical_leads") and not _numbers(job.vertical_leads, count)) \
			or (job.has("horizontal_excursions") and not _tracks(job.horizontal_excursions, 2, count)):
		return false
	if job.has("spans"):
		if not job.spans is Array or job.spans.size() != count:
			return false
		var total := 0
		for span: Variant in job.spans:
			if not span is int or span < 0:
				return false
			total += span
		# Zero-length segments are legal. The worker skips them while
		# elapsed < length, so the sum must cover exactly that interval.
		return is_same(job.get("total_ms", duration), total)
	return is_same(job.get("total_ms", duration), duration)


static func _tracks(values: Variant, width: int, count := -1) -> bool:
	if not values is Array or (count >= 0 and values.size() != count):
		return false
	for point: Variant in values:
		if not _numbers(point, width):
			return false
	return true


static func _samples(table: Variant, index: Variant) -> bool:
	return table is PackedInt32Array and table.size() == 55 and index is int and index >= 0 and index <= 55


static func _quake(job: Variant) -> bool:
	if not job is Dictionary or job.is_empty():
		return job is Dictionary
	return job.get("duration") is int and job.duration >= 0 and _number(job.get("elapsed")) \
		and job.get("amplitude") is int and job.get("amplitude_y", 0) is int \
		and job.get("subtype", 0) is int and (job.get("subtype", 0) == 0 or job.duration > 0) \
		and job.get("black_border", false) is bool and job.get("reverse_sample", true) is bool \
		and job.get("offset", Vector2i.ZERO) is Vector2i and job.get("shifts") is PackedVector2Array \
		and _samples(job.get("random"), job.get("index"))


static func _object_quake(job: Variant) -> bool:
	if not job is Dictionary or job.is_empty():
		return job is Dictionary
	if not job.get("axis") is Vector2i or not job.get("offset") is Vector2i \
			or not job.get("duration_ms") is int or job.duration_ms < 0 or not _number(job.get("elapsed_ms")):
		return false
	if is_same(job.get("cycles"), 0):
		return job.get("unequal_sign") in [-1, 1] and _samples(job.get("rng"), job.get("rng_index"))
	return job.get("cycles") in [1, 2] and job.duration_ms > 0


static func _haze(effects: Dictionary) -> bool:
	if not effects.has("haze"):
		return true
	var haze: Variant = effects.haze
	if not haze is Dictionary or not haze.get("rows", PackedByteArray()) is PackedByteArray \
			or not haze.get("fill", Color.BLACK) is Color or not haze.get("clock_started", false) is bool \
			or not _number(haze.get("clock_ms", 0)) or not _number(haze.get("seconds", 0)) \
			or haze.get("hold_phase", 0) not in [0, 1, 2, 3]:
		return false
	# Legacy heat-only states derive the recipe during attachment.
	if not haze.has("recipe"):
		return true
	var recipe: Variant = haze.recipe
	if not recipe is Dictionary or not recipe.get("horizontal") is bool or not recipe.get("gain") is int \
			or not recipe.get("hold") is int:
		return false
	for key in ["length", "period", "fade_in", "fade_out"]:
		if not recipe.get(key) is int or recipe[key] <= 0:
			return false
	return recipe.horizontal or HazeTables.SHIFTS.has(recipe.length)


static func _pan(job: Variant, effects: Dictionary = {}) -> bool:
	# op56 waits on the presence of the pan key. An empty task or a
	# distortion with no retiring haze would leave the wait running forever.
	if not job is Dictionary or job.is_empty():
		return false
	if is_same(job.get("mode"), "distortion"):
		return is_same(effects.get("haze_on_camera"), true) and effects.get("haze", {}).get("recipe", {}).get("hold", 0) > 0
	var mode: Variant = job.get("mode", "camera")
	# Pre-trajectory cameras store a pair of positions and seconds.
	if is_same(mode, "camera") and not job.has("points"):
		return job.get("from") is Vector2 and job.from.is_finite() and job.get("to") is Vector2 and job.to.is_finite() \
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
			return job.get("from_crop") is Rect2 and job.from_crop.is_finite() \
				and job.get("to_crop") is Rect2 and job.to_crop.is_finite() \
				and job.get("duration_ms") is int and job.duration_ms > 0 and job.get("exponent") is int
		"background_cross":
			return job.get("peer") in [0, 1] and job.get("duration") is int and job.duration > 0 \
				and job.get("repeats") is int and job.repeats > 0 and job.get("origin_ms") is int and _number(job.get("amount"))
		"camera_trail", "numeric_camera":
			if not job.get("duration") is int or job.duration <= 0 or not job.get("opacity") is int \
					or not _number(job.get("power")):
				return false
			if mode == "numeric_camera":
				return job.get("pivot") is Vector2i and job.get("start_index") is int and job.get("final_index") is int \
					and _number(job.get("start_scale")) and job.start_scale > 0 \
					and _number(job.get("final_scale")) and job.final_scale > 0
			if not _tracks(job.get("points"), 3) or job.points.size() < 2 \
					or not job.get("history") is PackedVector4Array or not job.get("reproject_first") is bool \
					or not job.get("previous") is Array:
				return false
			for axis in ["x", "y"]:
				if not job.get(axis) is PackedFloat32Array or job[axis].size() != job.points.size():
					return false
			for point: Array in job.points:
				if point[2] <= 0:
					return false
			return true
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
