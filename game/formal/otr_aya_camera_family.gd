extends RefCounted
## Original R #163–190 background and camera directives. The caller owns
## source-record, physical page, clock, and resource admission.

const CANVAS := Vector2i(800, 600)
const OPS := ["op38", "op44", "op48", "op49", "op50", "op57", "op106", "op108", "op111"]
const DIRECTIONS := {"l": Vector2(0, 0.5), "r": Vector2(1, 0.5),
	"u": Vector2(0.5, 0), "d": Vector2(0.5, 1), "c": Vector2(0.5, 0.5)}
static var _hex := RegEx.create_from_string("^[0-9a-f]{64}$")
static var _scene := RegEx.create_from_string("^s03c_[0-9]{2}[a-z0-9]*\\.tob$")


static func decode(op: String, words: Array, site: Dictionary) -> Dictionary:
	if op not in OPS or not _valid_site(op, site):
		return _hold("camera_source_site_unbound")
	# JSON stores both wire integer encodings as numeric Variant floats.
	words = words.duplicate()
	for i: int in words.size():
		if words[i] is float and _integer(words[i]):
			words[i] = int(words[i])
	var result := {"supported": true, "op": op, "bank": 0, "duration_ms": 0,
		"lifecycle": "stage", "exact": ["source_operands", "logical_owner"], "approx": []}
	match op:
		"op38":
			if words != [1, null, null, null, 1]:
				return _hold("camera_grayscale_shape_unproved")
			result.merge({"kind": "grayscale", "bank": 1, "asset_patch": {"ot_portrait_effect_word": 1}}, true)
		"op44":
			if words not in [["2.0", 400, 300, 1], ["3", null, null, 1]]:
				return _hold("camera_initial_zoom_shape_unproved")
			result.merge({"kind": "crop_zoom", "bank": 1, "zoom": float(words[0]),
				"center": _center(words[1], words[2])}, true)
		"op48", "op49":
			return _pan(op, words, site, result)
		"op50":
			return _zoom(words, result)
		"op57":
			if words != [0, 1]:
				return _hold("camera_background_wait_shape_unproved")
			result.merge({"kind": "background", "lifecycle": "wait", "fast_allowed": true}, true)
		"op106", "op108":
			return _quake(op, words, site, result)
		"op111":
			if words != [null]:
				return _hold("camera_local_quake_stop_shape_unproved")
			result.merge({"kind": "local_quake", "lifecycle": "stop"}, true)
	return result


static func _pan(op: String, words: Array, site: Dictionary, result: Dictionary) -> Dictionary:
	if op == "op49":
		if words.size() != 2 or words[1] != 1:
			return _hold("camera_crop_selector_unproved")
		if words[0] == "-16":
			if site.scene != "s03c_08c.tob" or int(site.start) != 7885:
				return _hold("camera_numeric_crop_site_unproved")
			result["fixed_origin"] = Vector2i(0, 200)
		elif not DIRECTIONS.has(words[0]):
			return _hold("camera_crop_direction_unproved")
		result.merge({"kind": "pan", "bank": 1, "direction": words[0]}, true)
		return result
	if words.size() != 7 or words[0] not in ["l", "c", "r"] or not _integer(words[1]) \
		or int(words[1]) not in [100, 300, 500, 10000] or words.slice(2, 5) != [null, null, null] \
		or words[5] not in [null, 1] or words[6] != null:
		return _hold("camera_animated_pan_shape_unproved")
	result.merge({"kind": "pan", "lifecycle": "start", "duration_ms": int(words[1]),
		"bank": 0 if words[5] == null else 1, "direction": words[0],
		"end_on_replacement": true, "end_on_skip": true}, true)
	return result


static func _zoom(words: Array, result: Dictionary) -> Dictionary:
	if words.size() != 11 or words[9] != null or words[10] not in [null, 0]:
		return _hold("camera_animated_zoom_shape_unproved")
	var eased_cross: bool = words == [400, 300, "2", null, "1", null, 500, 128, "2", null, 0]
	var default_center: bool = words == [null, null, "3", "0", "1", "0", 300, 255, null, null, null]
	var explicit_pivot: bool = [words[0], words[1]] in [[800, 200], [300, 220], [0, 200], [800, 450]] \
		and [words[2], words[4]] in [["1", "3"], ["3", "1"]] and words[3] == "0" and words[5] == "0" \
		and words.slice(6) == [200, 255, null, null, null]
	if not (eased_cross or default_center or explicit_pivot):
		return _hold("camera_animated_zoom_shape_unproved")
	result.merge({"kind": "blur_zoom", "lifecycle": "start", "center": _center(words[0], words[1]),
		"start_zoom": float(words[2]), "end_zoom": float(words[4]), "duration_ms": int(words[6]),
		"opacity": float(words[7]) / 255.0, "ease_power": 2.0 if eased_cross else 1.0,
		"minimum_draw_interval_ms": 16 if eased_cross else 0, "end_on_replacement": true, "end_on_skip": true,
		"approx": ["in_flight_blur_filter_and_composite"]}, true)
	return result


static func _quake(op: String, words: Array, site: Dictionary, result: Dictionary) -> Dictionary:
	if op == "op106":
		if words.size() != 6 or words.slice(3) != [null, null, 1] \
			or words[0] not in [10, 20, 30, 50, 100] or words[1] not in [0, words[0]] \
			or words[2] not in [300, 500]:
			return _hold("camera_screen_quake_shape_unproved")
		result.merge({"kind": "screen_quake", "bank": -1, "cancels_local_quake": true,
			"wait_owner": "op91", "persistent": false}, true)
	elif words == [50, 50, 1000, null, null, 1, 1, 1] and site.scene == "s03c_08a.tob" and int(site.start) == 10804:
		result.merge({"kind": "local_quake", "bank": 1, "persistent": false,
			"moves_both_display_hosts": true}, true)
	elif words == [30, 30, 0, null, null, 1, 1, null] and site.scene == "s03c_15a.tob" and int(site.start) == 17367:
		result.merge({"kind": "local_quake", "bank": 0, "persistent": true,
			"moves_both_display_hosts": true}, true)
	else:
		return _hold("camera_local_quake_shape_unproved")
	result.merge({"lifecycle": "start", "amplitude": Vector2i(int(words[0]), int(words[1])),
		"duration_ms": int(words[2]), "approx": ["random_offset_samples"]}, true)
	return result


## Resolve source picture geometry once. For running jobs use the prior view
## origin as captured at dispatch, followed by elapsed time since dispatch.
static func view(recipe: Dictionary, native_size: Vector2i, from_origin := Vector2i.ZERO, elapsed_ms := 0) -> Dictionary:
	if not recipe.get("supported", false) or native_size.x < CANVAS.x or native_size.y < CANVAS.y:
		return {}
	match recipe.kind:
		"pan":
			var end := _pan_origin(recipe, native_size)
			if end.x < 0 or end.y < 0:
				return {}
			var duration: int = int(recipe.duration_ms)
			var p := 1.0 if duration == 0 else clampf(float(elapsed_ms) / duration, 0.0, 1.0)
			var origin := Vector2i(Vector2(from_origin).lerp(Vector2(end), p))
			return {"args": {"canvas": [800, 600], "rect": [-origin.x, -origin.y, native_size.x, native_size.y],
				"source_native_background_clip": true}, "crop": Rect2i(origin, CANVAS), "done": p >= 1.0}
		"crop_zoom":
			var size := Vector2i(Vector2(CANVAS) / float(recipe.zoom))
			var origin: Vector2i = (recipe.center - Vector2i(Vector2(size) / 2.0)).clamp(Vector2i.ZERO, native_size - size)
			return _crop_view(Rect2i(origin, size), native_size, true)
		"blur_zoom":
			var p := clampf(float(elapsed_ms) / int(recipe.duration_ms), 0.0, 1.0)
			var z := lerpf(float(recipe.start_zoom), float(recipe.end_zoom), pow(p, float(recipe.ease_power)))
			var result := _crop_view(_blur_crop(z, recipe.center, native_size), native_size, p >= 1.0)
			result["phase"] = p
			result["opacity"] = 1.0 if p >= 1.0 else recipe.opacity
			result["zoom"] = z
			return result
	return {}


static func _pan_origin(recipe: Dictionary, native_size: Vector2i) -> Vector2i:
	if recipe.has("fixed_origin"):
		return recipe.fixed_origin if native_size == Vector2i(800, 1200) else Vector2i(-1, -1)
	return Vector2i(Vector2(native_size - CANVAS) * DIRECTIONS[recipe.direction])


static func _blur_crop(zoom: float, pivot: Vector2i, native_size: Vector2i) -> Rect2i:
	if is_equal_approx(zoom, 1.0):
		return Rect2i(Vector2i.ZERO, native_size)
	var extent := Vector2i((Vector2(native_size) / zoom).round())
	var start := Vector2i((Vector2(pivot) * (1.0 - 1.0 / zoom)).round())
	return Rect2i(start.clamp(Vector2i.ZERO, native_size - extent), extent)


static func _crop_view(crop: Rect2i, native_size: Vector2i, done: bool) -> Dictionary:
	var ratio := Vector2(CANVAS) / Vector2(crop.size)
	var offset := -Vector2(crop.position) * ratio
	var extent := Vector2(native_size) * ratio
	return {"args": {"canvas": [800, 600], "rect": [offset.x, offset.y, extent.x, extent.y],
		"source_native_background_clip": true}, "crop": crop, "done": done}


## Quake amplitude, clock, and decay are source-derived. The deterministic
## offset sequence substitutes for the original session's shared RNG stream.
static func quake_sample(recipe: Dictionary, elapsed_ms: int, origin_pc: int) -> Dictionary:
	if recipe.get("kind") not in ["screen_quake", "local_quake"] or recipe.get("lifecycle") != "start":
		return {}
	var duration: int = recipe.duration_ms
	if duration > 0 and elapsed_ms >= duration:
		return {"offset": Vector2i.ZERO, "done": true}
	var t := maxi(0, elapsed_ms)
	var fade := 1.0 if duration == 0 else (1.0 - float(t) / duration)
	var rng := RandomNumberGenerator.new()
	rng.seed = (origin_pc + 1) * 747796405 + floori(t * 60.0 / 1000.0) * 2891336453
	var range_px: Vector2i = recipe.amplitude
	var x := int(rng.randf_range(float(-range_px.x), float(range_px.x)) * 0.5 * fade)
	var y := int(rng.randf_range(float(-range_px.y), float(range_px.y)) * 0.5 * fade)
	return {"offset": Vector2i(x, y), "done": false}


static func _center(x: Variant, y: Variant) -> Vector2i:
	return Vector2i(400 if x == null else int(x), 300 if y == null else int(y))


static func _valid_site(op: String, site: Dictionary) -> bool:
	var card: Variant = site.get("card")
	var scene: Variant = site.get("scene")
	var start: Variant = site.get("start")
	var end: Variant = site.get("end")
	var sha: Variant = site.get("sha256")
	return site.get("source") == "OTR" and site.get("native") == op and scene is String and _scene.search(scene) != null \
		and _integer(card) and int(card) >= 163 and int(card) <= 190 and _integer(start) and _integer(end) \
		and int(start) >= 0 and int(start) < int(end) and sha is String and _hex.search(sha) != null


static func _integer(value: Variant) -> bool:
	return value is int or (value is float and is_finite(value) and floor(value) == value)


static func _hold(reason: String) -> Dictionary:
	return {"supported": false, "reason": reason}
