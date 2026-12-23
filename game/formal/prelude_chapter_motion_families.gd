extends RefCounted

const Routes := preload("res://formal/prelude_chapter_routes.gd")
const Motion := preload("res://prelude_motion_model.gd")
const MotionTask := preload("res://prelude_motion_task.gd")
const SOURCE_LIB_SHA := "619ee5fb1643f86f98851f46312ea9caf501515e97429eee172458e842aa163b"
const H89004_SHA := "fb8fb10c9923c97fe664742b14737a52f3bde91507fabe85cbd9f878176725b3"
const H201_CALL_SHA := "b0b7c292d04f5841bd5a291da196eda79c7e60f67c747da9345cbdca9b01c4c3"


static func approve(context: Dictionary, row: Dictionary, stage: Control, frame: Dictionary,
		sample: Callable = Callable(), load_source: Callable = Callable()) -> Dictionary:
	if (not is_instance_valid(stage) or not Routes.owns_chapter(frame, context)
			or row.get("source") != "Prelude" or row.get("scene") != context.scene
			or row.get("source_sha256") != context.source_sha256 or row.get("raw_sha256") != context.raw_sha256
			or row.get("pc") != context.pc or row.get("disposition") != "candidate"):
		return {}
	if row.get("method") == "actor_motion_direct" and row.get("callee") == 87784:
		return _direct(context, row, stage)
	if row.get("method") != "actor_motion" or row.get("callee") != 89004:
		return {}
	var values: Dictionary = row.get("args", {})
	var raw: Array = row.get("raw_stack", [])
	var slot: Variant = values.get("slot")
	var duration: Variant = values.get("duration_ms")
	var symbol: Variant = values.get("motion")
	if (raw.size() != 4 or values.get("group") != 0 or raw[3] != 0 or not _nonnegative_word(slot)
			or not _nonnegative_word(duration) or duration == 0 or not symbol is String
			or raw[0] != slot or raw[1] != symbol or raw[2] != duration
			or values.get("sampling") != "explicit_compatible_sp_move_preview_only"):
		return {}
	var plan := Motion.compile_motion(symbol, int(duration))
	if plan.get("ok") != true or plan.get("records", []).is_empty():
		return {}
	var has_movement := false
	var has_swing := false
	var has_fade := false
	var has_layer := false
	for segment: Dictionary in plan.records:
		if segment.get("timed", false):
			if ((segment.moves.is_empty() and segment.swings.is_empty())
					or not _nonnegative_word(segment.get("duration_ms")) or int(segment.duration_ms) == 0):
				return {}
			has_movement = has_movement or not segment.moves.is_empty()
			has_swing = has_swing or not segment.swings.is_empty()
		for control: Dictionary in segment.controls:
			match control.get("op"):
				"fade":
					has_fade = true
				"duration":
					if not _nonnegative_word(control.get("value")) or int(control.value) == 0:
						return {}
				"easing":
					if absi(int(control.get("value", 0))) > 16:
						return {}
				"layer":
					has_layer = true
				_:
					return {}
	if not has_movement and not has_swing and not has_layer:
		return {}
	var pages: Variant = stage.get("pages")
	var front: Variant = stage.get("front")
	if not pages is Array or pages.size() != 2 or front not in [0, 1]:
		return {}
	var actor: Dictionary = pages[int(front)].get("actors", {}).get(int(slot), {})
	if actor.is_empty() or not actor.get("texture") is Texture2D or not stage.has_method("_motion_key"):
		return {}
	var key: String = stage.call("_motion_key", int(front), int(slot))
	var motions: Variant = stage.get("motions")
	var zooms: Variant = stage.get("actor_zooms")
	if not motions is Dictionary or (zooms is Dictionary and zooms.has(key)):
		return {}
	var replacement := {}
	if motions.has(key):
		replacement = _prior_owned_task(context, stage, motions[key], int(front), int(slot), sample, load_source)
		if replacement.is_empty():
			return {}
	var family := "position_and_swing" if has_movement and has_swing else "position" if has_movement else "swing" if has_swing else "layer"
	return {"family": family, "model": Motion.APPROXIMATION_ID, "source_native_samples": false, "raw_span_sha256": row.raw_span_sha256,
		"slot": int(slot), "group": 0, "duration_ms": int(duration), "symbols": symbol,
		"fade_control": has_fade, "layer_control": has_layer, "actor_key": actor.get("asset_key", ""),
		"prior_task_replacement": replacement}


static func known_absent_actor(context: Dictionary, row: Dictionary, stage: Control,
		frame: Dictionary, load_source: Callable) -> Dictionary:
	if (not is_instance_valid(stage) or not Routes.owns_chapter(frame, context)
			or row.get("source") != "Prelude" or row.get("scene") != context.scene or row.get("pc") != context.pc
			or row.get("source_sha256") != context.source_sha256 or row.get("raw_sha256") != context.raw_sha256
			or row.get("disposition") != "candidate" or row.get("method") != "actor_motion" or row.get("callee") != 89004
			or context.get("flags", {}).get("177") != 0 or not load_source.is_valid()):
		return {}
	var values: Dictionary = row.get("args", {})
	var raw: Variant = row.get("raw_stack")
	var slot: Variant = values.get("slot")
	if (not raw is Array or raw.size() != 4 or not _nonnegative_word(slot)
			or raw[0] != slot or raw[1] != values.get("motion") or raw[2] != values.get("duration_ms")
			or raw[3] != 0 or values.get("group") != 0):
		return {}
	var front: Variant = stage.get("front")
	var known: Variant = stage.get("actor_page_known")
	var pages: Variant = stage.get("pages")
	# An absent slot differs from a page whose actors have not been reconstructed.
	if (not front is int or not front in [0, 1] or not known is Array or known.size() != 2
			or known[front] != true or not pages is Array or pages.size() != 2
			or pages[front].get("actors", {}).has(int(slot))):
		return {}
	var library: PackedByteArray = load_source.call()
	if (Routes.digest(library) != SOURCE_LIB_SHA or Routes.code_sha(library, 89004, 91092) != H89004_SHA
			or Routes.code_sha(library, 91088, 91092) != "67abdd721024f0ff4e0b3f4c2fc13bc5bad42d0b7851d456d88d203d15aaa450"):
		return {}
	return {"status": "original_no_actor_no_new_task", "library_pc": 89004, "source_return_pc": 91088,
		"group": 0, "surface": front, "slot": int(slot), "motion": raw[1],
		"raw_sha256": row.raw_sha256, "source_sha256": row.source_sha256}


static func _prior_owned_task(context: Dictionary, stage: Control, previous: Variant,
		index: int, slot: int, sample: Callable, load_source: Callable) -> Dictionary:
	if (not previous is Dictionary or previous.get("index") != index or previous.get("slot") != slot
			or not previous.get("task") is MotionTask or not previous.task.active
			or not stage.get("transition").is_empty() or context.get("H8_6_0_enabled") != true
			or not sample.is_valid() or not load_source.is_valid()):
		return {}
	var flags: Dictionary = context.get("flags", {})
	for key: String in ["177", "185", "186"]:
		if not _nonnegative_word(flags.get(key)) or flags[key] != 0:
			return {}
	var edge: Dictionary = sample.call(context)
	if (edge.get("device_frame") != Engine.get_process_frames() or edge.get("epoch") != context.epoch
			or edge.get("visit_id") != context.visit_id or edge.get("just_pressed") != false):
		return {}
	var library: PackedByteArray = load_source.call()
	if (Routes.digest(library) != SOURCE_LIB_SHA or Routes.code_sha(library, 89004, 91092) != H89004_SHA
			or Routes.code_sha(library, 89384, 89400) != H201_CALL_SHA):
		return {}
	# The existing compositor initializes the replacement from the current
	# drawn pose and replaces this one slot with the newly created task.
	return {"source_native": 201, "source_pc": 89384, "surface": index, "slot": slot,
		"prior_task_not_carried": true, "basis": "preserve_current_presentation_pose",
		"source_exact_retirement_pixels": false}


static func _direct(context: Dictionary, row: Dictionary, stage: Control) -> Dictionary:
	var source: Dictionary = row.get("args", {})
	var stack: Array = row.get("raw_stack", [])
	var symbol: Variant = source.get("motion")
	var slot: Variant = source.get("slot")
	var group: Variant = source.get("group")
	if (stack.size() != 4 or not symbol is String or not _nonnegative_word(slot) or int(slot) > 5
			or not _nonnegative_word(group) or int(group) not in [0, 1] or source.get("duration_ms") != 0
			or stack[0] != slot or stack[1] != symbol or not _nonnegative_word(stack[2])
			or not _nonnegative_word(stack[3]) or int(group) != (0 if stack[2] == 0 else 1)
			or source.get("finalize_prior") != (stack[3] != 0)):
		return {}
	var front: Variant = stage.get("front")
	var pages: Variant = stage.get("pages")
	var transition: Variant = stage.get("transition")
	if (not _nonnegative_word(front) or int(front) not in [0, 1] or not pages is Array or pages.size() != 2
			or not transition is Dictionary or not transition.is_empty()):
		return {}
	var active_plane: int = int(front) if int(group) == 0 else 1 - int(front)
	var actor: Dictionary = pages[active_plane].get("actors", {}).get(int(slot), {})
	if not actor.get("texture") is Texture2D:
		return {}
	var plan := Motion.compile_motion(symbol, 0)
	if plan.get("ok") != true or plan.get("records", []).is_empty():
		return {}
	var geometry := {"origin": Vector2i(actor.origin), "size": Vector2i(actor.size), "screen": Vector2i(800, 600)}
	var geometry_state := {"position": Vector2i(actor.position), "alpha": int(actor.alpha), "layer": null}
	var endpoint := Motion.endpoint(plan, geometry_state, geometry, true)
	if endpoint.get("ok") != true:
		return {}
	return {"family": "direct_actor_endpoint", "source_library_pc": 87784,
		"raw_span_sha256": row.raw_span_sha256, "raw_sha256": context.raw_sha256,
		"model": "same_engine_endpoint_projection", "source_native_samples": false, "slot": int(slot),
		"group": int(group), "surface": active_plane, "symbols": symbol, "actor_key": actor.get("asset_key", ""),
		"expected_position": [endpoint.position.x, endpoint.position.y], "duration_ms": 0}


static func _nonnegative_word(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value)) and value >= 0 and value == int(value)
