extends RefCounted
## Scoped owned-actor projection for the two retained H91092 mode-zero requests.

const Routes := preload("res://formal/prelude_chapter_routes.gd")
const SCENE := "03_02a.sob"
const SOURCE_SHA := "7d4f4eefccff13cc1132ec14f51339525c962fbc559470275a92efa55bc9307c"
const LIBRARY_SHA := "619ee5fb1643f86f98851f46312ea9caf501515e97429eee172458e842aa163b"
const HELPER_SHA := "7e702a5ad56e4f8e2cb3479948ea4302ee165c6582e5f7f4c2932f4951322be5"
const CALL_SHA := "7ff851be1f0c20c7b441ee893eb03f17c2570cb1a31d4d881c915fad0bfeafc7"
const WAIT_SHA := "0097c296acda87cc6b8a066802187e346ff7928bef124dfaecb313a541a1110a"
const WAIT_SPAN := "684aa92be5d754a716e7a7116a2a5b5e8e7f6561d32b89b66213c088aebf76c9"
const ACTOR := "Prelude:CHR.LPK/kab01b.elg"
const SITES := {
	42768: {"scale": 0.8, "raw_scale": "0.8", "raw_secondary": "2.0", "wait": 42816,
		"span": "b061785fdcc51535763f22f4d89b18151c44d0669d835aa29eecc037bd884b14"},
	42888: {"scale": 1.8, "raw_scale": "1.8", "raw_secondary": "-2.0", "wait": 43060,
		"span": "b857ab07edeb5ea637a817e218083b345bc0c68131ffbb0c2dda111b1b8b1286"},
}


static func project(context: Dictionary, row: Dictionary, stage: Control, frame: Dictionary, routes,
		edge: Dictionary, library: PackedByteArray) -> Dictionary:
	var pc := int(context.get("pc", -1))
	var model: Dictionary = SITES.get(pc, {})
	if model.is_empty() or not _owned(context, row, frame, model, edge):
		return {}
	if not _raw_pins(context, row, stage, routes, library, model):
		return {}
	var receipt := {"family": "actor_zoom_mode0", "source_pc": pc, "source_library_pc": 91092,
		"source_native_pc": 92152, "native_id": 46, "raw_sha256": CALL_SHA,
		"raw_span_sha256": model.span, "original_wait_pc": model.wait, "original_arguments": row.raw_stack.duplicate(),
		"raw_secondary_argument": model.raw_secondary, "source_native_samples": false,
		"secondary_argument_geometry_verified": false, "actor_key": ACTOR, "slot": 0, "group": 0}
	var flags: Dictionary = context.flags
	if flags["177"] != 0:
		return receipt.merged({"status": "native_replay_no_new_zoom", "native_return_pc": 91132})
	var front: int = int(stage.get("front"))
	var pages: Array = stage.get("pages")
	if front not in [0, 1] or pages.size() != 2:
		return {}
	var actor: Dictionary = pages[front].get("actors", {}).get(0, {})
	var key: String = stage.call("_motion_key", front, 0)
	var zooms: Dictionary = stage.get("actor_zooms")
	var motions: Dictionary = stage.get("motions")
	if (actor.get("asset_key") != ACTOR or not actor.get("texture") is Texture2D
			or not actor.get("position") is Vector2 or not actor.get("size") is Vector2
			or motions.has(key) or zooms.has(key)
			or not stage.get("transition").is_empty() or not stage.get("quake").is_empty()):
		return {}
	if not context.H8_6_0_enabled or flags["185"] != 0 or flags["186"] != 0 or edge.just_pressed:
		return receipt.merged({"status": "native_gate_no_new_zoom", "native_return_pc": 92196,
			"H552": edge.just_pressed, "effects_enabled": context.H8_6_0_enabled,
			"G185": flags["185"], "G186": flags["186"]})
	stage.call("_finish_transition")
	zooms[key] = {"start": stage.get("clock_ms"), "duration_ms": 300, "scale": model.scale,
		"index": front, "slot": 0, "source_pc": pc, "raw_secondary_argument": model.raw_secondary}
	var result := receipt.merged({"status": "owned_scale_pulse_started", "model": "existing_stage_scale_pulse_approximation",
		"surface": front, "duration_ms": 300, "scale": model.scale, "canvas": [800, 600],
		"native_actor_position": [actor.position.x, actor.position.y], "native_actor_size": [actor.size.x, actor.size.y]})
	stage.set("last_pc", pc)
	var receipts: Dictionary = stage.get("source_receipts")
	receipts[pc] = result.duplicate(true)
	return result


static func _owned(context: Dictionary, row: Dictionary, frame: Dictionary, model: Dictionary, edge: Dictionary) -> bool:
	if (not Routes.owns_chapter(frame, context) or frame.get("chapter_row") != 4 or context.get("source") != "Prelude"
			or context.get("scene") != SCENE or context.get("source_sha256") != SOURCE_SHA
			or context.get("raw_sha256") != CALL_SHA or context.get("normal_effects") != true
			or not context.get("H8_6_0_enabled") is bool or not edge.get("just_pressed") is bool
			or edge.get("device_frame") != Engine.get_process_frames()):
		return false
	for field: String in ["epoch", "visit_id"]:
		if str(context.get(field, "")).is_empty() or edge.get(field) != context.get(field):
			return false
	var reach: Dictionary = context.get("source_reach", {})
	if reach.get("authority") != "actual_source_control" or str(context.get("operation_id", "")).is_empty():
		return false
	for field: String in ["epoch", "visit_id", "operation_id", "pc", "raw_sha256", "source_sha256"]:
		if reach.get(field) != context.get(field):
			return false
	var flags: Dictionary = context.get("flags", {})
	for flag: String in ["177", "185", "186"]:
		var word: Variant = flags.get(flag)
		if not (word is int or word is float) or not is_finite(float(word)) or floorf(float(word)) != float(word):
			return false
	var a: Dictionary = row.get("args", {})
	return (row.get("source") == "Prelude" and row.get("scene") == SCENE and row.get("pc") == context.pc
		and row.get("source_sha256") == SOURCE_SHA and row.get("raw_sha256") == CALL_SHA and row.get("raw_span_sha256") == model.span
		and row.get("callee") == 91092 and row.get("method") == "actor_zoom" and row.get("disposition") == "hold"
		and row.get("hold_reason") == "nonzero actor zoom pivot source unreviewed" and row.get("media_admission") == []
		and a.get("group") == 0 and a.get("slot") == 0 and a.get("mode") == 0 and a.get("duration_ms") == 300
		and a.get("scale") == model.scale and a.get("pivot") == model.raw_secondary
		and _literal_args(row.get("raw_stack"), [0, 300, model.raw_scale, model.raw_secondary, 0, 0]))


static func _raw_pins(context: Dictionary, row: Dictionary, stage: Control, routes,
		library: PackedByteArray, model: Dictionary) -> bool:
	if (not is_instance_valid(stage) or stage.get_script().resource_path != "res://candidate_stage_03fill.gd"
			or stage.get("bound") != true):
		return false
	var rows: Dictionary = stage.get("rows")
	var wait: Dictionary = rows.get(int(model.wait), {})
	if (rows.get(int(context.pc), {}) != row or wait.get("scene") != SCENE or wait.get("source_sha256") != SOURCE_SHA
			or wait.get("callee") != 92200 or wait.get("method") != "actor_wait" or not _literal_args(wait.get("raw_stack"), [0, 1, 0])
			or wait.get("raw_sha256") != WAIT_SHA or wait.get("raw_span_sha256") != WAIT_SPAN):
		return false
	var source: PackedByteArray = routes.source_bytes(SCENE, SOURCE_SHA)
	var pc := int(context.pc)
	var target_wait := int(model.wait)
	return (Routes.code_sha(source, pc, pc + 8) == CALL_SHA
		and Routes.code_sha(source, pc - 48, pc + 16) == model.span
		and Routes.code_sha(source, target_wait, target_wait + 8) == WAIT_SHA
		and Routes.code_sha(source, target_wait - 24, target_wait + 16) == WAIT_SPAN
		and Routes.digest(library) == LIBRARY_SHA and Routes.code_sha(library, 91092, 92200) == HELPER_SHA)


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
