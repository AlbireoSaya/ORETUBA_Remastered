extends RefCounted
## Authorize the existing compositor only for the source-proven P04 pixelate call.

const Routes := preload("res://formal/prelude_chapter_routes.gd")
const SCENE := "p04_01c.sob"
const SOURCE_SHA := "8f5ea31be6d4f5b1a14316bc23a22c080f09d509e9768654ac5c99e5882675e6"
const CALL_SHA := "d79c313dcec42667de1866eff1f9aed0072cb0f247b755ef338295986a7986f5"
const SPAN_SHA := "773eae3f618efa334d8d15067c5094866137df41a710721a8891f503c8bd2d7a"
const WAIT_SHA := "01adbe03a79c54dead195bcddf59722cccd6e462d1bec8c8f88a68c88b81ec96"
const WAIT_SPAN_SHA := "e5a95802f107797e79a4d7f7695a1b50063464476002e3257e083b02d8042191"
const TARGET_KEY := "Prelude:PIC.LPK/ten56.elg"


static func approve(context: Dictionary, row: Dictionary, stage: Control, frame: Dictionary, routes) -> Dictionary:
	if (not Routes.owns_chapter(frame, context) or frame.get("chapter_row") != 5
			or context.get("scene") != SCENE or context.get("pc") != 21960
			or context.get("source_sha256") != SOURCE_SHA or context.get("raw_sha256") != CALL_SHA
			or context.get("normal_effects") != true or not _actual_reach(context)):
		return {}
	var flags: Dictionary = context.get("flags", {})
	if flags.get("177") != 0 or flags.get("185") != 0 or flags.get("186") != 0:
		return {}
	if (row.get("source") != "Prelude" or row.get("scene") != SCENE or row.get("pc") != 21960
			or row.get("source_sha256") != SOURCE_SHA or row.get("raw_sha256") != CALL_SHA
			or row.get("raw_span_sha256") != SPAN_SHA or row.get("callee") != 101076
			or row.get("disposition") != "candidate" or row.get("method") != "shot_named"
			or not _literal_args(row.get("raw_stack"), ["PIC\\TEN56.ELG", 1200, 69, 0, 0])):
		return {}
	var args: Dictionary = row.get("args", {})
	if (args.get("group") != 1 or args.get("asset_key") != TARGET_KEY or args.get("duration_ms") != 1200
			or args.get("transition") != "pixelate69" or args.get("rule") != 69 or args.get("source_profile") != 69
			or args.get("from_center") != false or args.get("clear_actors") != true
			or args.get("sampling") != "video_constrained_native_grid_approximation"):
		return {}
	if (not is_instance_valid(stage) or stage.get_script().resource_path != "res://candidate_stage_p04trans69.gd"
			or stage.get("bound") != true):
		return {}
	var stage_rows: Dictionary = stage.get("rows")
	var wait_row: Dictionary = stage_rows.get(22012, {})
	if (stage_rows.get(21960, {}) != row or wait_row.get("scene") != SCENE or wait_row.get("source_sha256") != SOURCE_SHA
			or wait_row.get("callee") != 93652 or wait_row.get("method") != "stage_wait"
			or not _literal_args(wait_row.get("raw_stack"), [1, 0]) or wait_row.get("raw_sha256") != WAIT_SHA
			or wait_row.get("raw_span_sha256") != WAIT_SPAN_SHA):
		return {}
	var original: PackedByteArray = routes.source_bytes(SCENE, SOURCE_SHA)
	if (Routes.code_sha(original, 21960, 21968) != CALL_SHA or Routes.code_sha(original, 21920, 21976) != SPAN_SHA
			or Routes.code_sha(original, 22012, 22020) != WAIT_SHA
			or Routes.code_sha(original, 21996, 22028) != WAIT_SPAN_SHA):
		return {}
	return {"family": "background_pixelate69", "model": "video_constrained_native_grid_approximation",
		"source_native_samples": false, "source_profile": 69, "source_library_pc": 101076,
		"raw_span_sha256": SPAN_SHA, "raw_sha256": CALL_SHA, "asset_key": TARGET_KEY, "group": 1,
		"native_canvas": [800, 600], "duration_ms": 1200, "original_wait_pc": 22012, "old_page_visible": false}


static func _actual_reach(context: Dictionary) -> bool:
	var reach: Dictionary = context.get("source_reach", {})
	if (reach.get("authority") != "actual_source_control" or str(context.get("operation_id", "")).is_empty()
			or str(context.get("epoch", "")).is_empty() or str(context.get("visit_id", "")).is_empty()):
		return false
	for field: String in ["epoch", "visit_id", "operation_id", "pc", "raw_sha256", "source_sha256"]:
		if reach.get(field) != context.get(field):
			return false
	return true


static func _literal_args(actual: Variant, expected: Array) -> bool:
	if not actual is Array or actual.size() != expected.size():
		return false
	for i: int in range(expected.size()):
		var value: Variant = actual[i]
		var want: Variant = expected[i]
		if want is int:
			if not (value is int or value is float) or not is_finite(float(value)) or float(value) != float(want):
				return false
		elif not value is String or value != want:
			return false
	return true
