extends RefCounted
## Authorizes the two source-proven Prelude mode-1 calls for the existing stage.

const Routes := preload("res://formal/prelude_chapter_routes.gd")
const SCENE := "p04_01b.sob"
const SOURCE_SHA := "d366d1d4ec3831883b22ee79bc4a2aad3586a7485b398e8ffdc7a95cefa59b3c"
const CALL_SHA := "7ff851be1f0c20c7b441ee893eb03f17c2570cb1a31d4d881c915fad0bfeafc7"
const MODELS := {
	6212: {
		"slot": 1, "scale": 1.5, "scale_argument": "1.5", "wait": 6260, "actor": "Prelude:CHR.LPK/har02f.elg",
		"span": "8c3a037c53f639fe2cd148656b3074f5c5038bd938dc69d3c4e3e09fdc71089f",
	},
	39400: {
		"slot": 0, "scale": 3.0, "scale_argument": "3.0", "wait": 39556, "actor": "Prelude:CHR.LPK/kyo01b.elg",
		"span": "b76dc36defd0f5dae8f0ff2b09d01a8d5666b6b26bb0632160b019b91e53e11f",
	},
}


static func approve(context: Dictionary, row: Dictionary, stage: Control, frame: Dictionary,
		routes, edge := {}) -> Dictionary:
	var site := _bound_call(context, row, frame, routes)
	if site.is_empty() or not site.effects_enabled or _fast_or_cancel(site, edge, context) 			or site.flags["177"] != 0 or not _idle_actor(stage, site.model):
		return {}
	var model: Dictionary = site.model
	return {"family":"actor_mode1_pulse", "model":"source_mode1_approximate_transient_pulse",
		"source_native_samples":false, "raw_span_sha256":model.span, "slot":model.slot,
		"group":0, "mode":1, "duration_ms":300, "peak_scale":model.scale, "pivot":"0",
		"actor_key":model.actor, "original_wait_pc":model.wait}


static func checked_no_new_pulse(context: Dictionary, row: Dictionary, stage: Control,
		frame: Dictionary, routes, edge := {}) -> Dictionary:
	var site := _bound_call(context, row, frame, routes)
	if site.is_empty():
		return {}
	var model: Dictionary = site.model
	if site.flags["177"] != 0:
		return {"status":"no_new_pulse","reason":"G177_replay_return","original_site":context.pc,
			"native_return_pc":91132,"original_wait_pc":model.wait,"touched_existing_slot":false,
			"source_native_samples":false,"slot":model.slot}
	var cancel := _live_cancel(edge,context)
	if (site.effects_enabled and site.flags["185"] == 0 and site.flags["186"] == 0 and not cancel) 			or not _idle_actor(stage, model):
		return {}
	return {"status":"no_new_pulse","reason":"source_effect_gate","original_site":context.pc,
		"native_return_pc":92196,"original_wait_pc":model.wait,"touched_existing_slot":false,
		"source_native_samples":false,"slot":model.slot,"h552":cancel,
		"G185":site.flags["185"],"G186":site.flags["186"],"effects_enabled":site.effects_enabled}


static func _bound_call(context: Dictionary, row: Dictionary, frame: Dictionary, routes) -> Dictionary:
	if (not Routes.owns_chapter(frame, context) or frame.get("chapter_row") != 5
		or context.get("scene") != SCENE or context.get("source_sha256") != SOURCE_SHA
		or context.get("raw_sha256") != CALL_SHA or context.get("normal_effects") != true
		or not context.get("H8_6_0_enabled") is bool or not _active_source(context)):
		return {}
	var flags: Dictionary = context.get("flags", {})
	for key: String in ["177", "185", "186"]:
		var value: Variant = flags.get(key)
		if (not (value is int or value is float) or not is_finite(float(value))
			or value != floorf(float(value)) or value < -2147483648 or value > 4294967295):
			return {}
	var pc := int(context.get("pc", -1))
	var choice: Dictionary = MODELS.get(pc, {})
	if (choice.is_empty() or row.get("source") != "Prelude" or row.get("scene") != SCENE
		or row.get("source_sha256") != SOURCE_SHA or row.get("raw_sha256") != CALL_SHA
		or row.get("raw_span_sha256") != choice.span or row.get("pc") != pc or row.get("callee") != 91092
		or row.get("method") != "actor_zoom" or row.get("disposition") != "candidate"):
		return {}
	var args: Dictionary = row.get("args", {})
	var raw: Array = row.get("raw_stack", [])
	if (args.get("slot") != choice.slot or args.get("scale") != choice.scale or args.get("group") != 0
		or args.get("duration_ms") != 300 or args.get("mode") != 1 or args.get("pivot") != "0"
		or args.get("sampling") != "source_mode1_approximate_transient_pulse"
		or raw.size() != 6 or raw[0] != choice.slot or raw[1] != 300 or raw[2] != choice.scale_argument
		or raw[3] != "0" or raw[4] != 1 or raw[5] != 0):
		return {}
	var original: PackedByteArray = routes.source_bytes(SCENE, SOURCE_SHA)
	if (Routes.code_sha(original, pc, pc + 8) != CALL_SHA
		or Routes.code_sha(original, pc - 48, pc + 16) != choice.span):
		return {}
	return {"model":choice,"flags":flags,"effects_enabled":context.H8_6_0_enabled}


static func _idle_actor(stage: Control, model: Dictionary) -> bool:
	if not is_instance_valid(stage):
		return false
	var front: Variant = stage.get("front")
	var pages: Variant = stage.get("pages")
	if not pages is Array or pages.size() != 2 or front not in [0, 1] or not stage.has_method("_motion_key"):
		return false
	var actor: Dictionary = pages[int(front)].get("actors", {}).get(int(model.slot), {})
	var key: String = stage.call("_motion_key", int(front), int(model.slot))
	var motions: Variant = stage.get("motions")
	var zooms: Variant = stage.get("actor_zooms")
	return (actor.get("texture") is Texture2D and actor.get("asset_key") == model.actor
		and motions is Dictionary and not motions.has(key) and zooms is Dictionary and not zooms.has(key))


static func _fast_or_cancel(site: Dictionary, edge: Dictionary, context: Dictionary) -> bool:
	return site.flags["185"] != 0 or site.flags["186"] != 0 or _live_cancel(edge, context)


static func _live_cancel(edge: Dictionary, context: Dictionary) -> bool:
	return (edge.get("just_pressed") == true and edge.get("epoch") == context.epoch
		and edge.get("visit_id") == context.visit_id and edge.get("device_frame") == Engine.get_process_frames())


static func _active_source(context: Dictionary) -> bool:
	var reach: Dictionary = context.get("source_reach", {})
	if reach.get("authority") != "actual_source_control" or str(context.get("operation_id", "")).is_empty():
		return false
	for field: String in ["epoch", "visit_id", "operation_id", "pc", "raw_sha256", "source_sha256"]:
		if reach.get(field) != context.get(field):
			return false
	return true

