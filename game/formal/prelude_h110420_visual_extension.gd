extends RefCounted
## Source-pinned effects for the signed long chapter 03 Stage adapters.

const SourceGate := preload("res://formal/prelude_h110420_effect_gate.gd")
const Routes := preload("res://formal/prelude_chapter_routes.gd")
const Sites := preload("res://formal/prelude_h110420_visual_sites.gd")
const KEY := "prelude_h110420_visual_extension"
const WAIT_CONTROLS := "prelude_h110420_visual_wait_controls"
const PRODUCT := "product_visual_approximation"
const ORIGINAL_EDGE := "source_h110420_mask2_with_compatible_visual"
const HORIZONTAL := "horizontal_no_fill_quake"
const PAN := "current_page_pan"
const ROTATE := "current_page_rotation"
const OWNER_FIELDS := ["source", "scene", "pc", "source_sha256", "raw_sha256", "epoch", "visit_id", "operation_id"]
const EARLY_PAN := {"effect": PAN, "source_sha": SourceGate.SCENE_03_02A_SHA,
	"span": "5992fbe6cfad67c042a1f6d43e2288f4645466a17c189d5cb1060b509ffa2c21",
	"duration": 2000, "asset": "Prelude:PIC.LPK/bg03c.elg", "geo": [1200, 600], "literal": "a0 <4",
	"next_stage_pc": 2052, "next_stage_method": "background_wait",
	"next_stage_raw_sha": "fa80cc7ea9e2cf4d803648572380f9c2012966b93a9efe148b121722c2837e28"}


static func project(row: Dictionary, ctx: Dictionary, frame: Dictionary, edge: Dictionary,
		library: PackedByteArray, scene_bytes: PackedByteArray, player: Dictionary) -> Dictionary:
	var pin := _matching_pin(row, ctx)
	if pin.is_empty() or ctx.get("reference_mode") == true:
		return {}
	# The horizontal call was originally held only for its visual literal. Check
	# the very same reach/parent rule through the independently pinned exception.
	var ownership_row := row
	if pin.effect == HORIZONTAL:
		ownership_row = row.merged({"disposition": "candidate"}, true)
	if not SourceGate._owns_call(ownership_row, ctx, frame) or not SourceGate._same_frame_edge(edge, ctx):
		return {}
	var bounds: Array = SourceGate.CALLEE_EDGES[int(row.callee)]
	if (Routes.digest(scene_bytes) != pin.source_sha or Routes.digest(library) != SourceGate.LIBRARY_SHA
			or Routes.code_sha(library, 110420, 110708) != SourceGate.MASK_HELPER_SHA
			or Routes.code_sha(library, int(row.callee), bounds[0]) != bounds[1]):
		return {}
	if pin.effect == HORIZONTAL and Routes.code_sha(scene_bytes, 4612, 4764) != pin.owned_source_case_sha:
		return {}

	var proof_kind := PRODUCT
	var mode := ""
	if pin.effect == HORIZONTAL:
		var h8 := SourceGate._owned_h8_word(ctx.get("source_h8_0_0"), ctx, edge.device_frame)
		if edge.just_pressed or not h8.is_empty():
			proof_kind = ORIGINAL_EDGE
			mode = "endpoint" if edge.just_pressed or h8.get("value", 0) != 0 else "timed"
	if mode.is_empty():
		if (edge.just_pressed or ctx.has("source_skip_mask2") or ctx.has("source_h8_0_0")
				or not _actual_controls(player, ctx, edge.device_frame)):
			return {}
		mode = "timed" if player.display_effects_enabled and not player.reading_fast else "endpoint"

	var owner := {"device_frame": edge.device_frame}
	for field: String in OWNER_FIELDS:
		owner[field] = ctx[field]
	return {"kind": proof_kind, "mode": mode, "effect": pin.effect,
		"source_mask2_state": "unknown" if proof_kind == PRODUCT else "observed_nonzero" if mode == "endpoint" else "observed_zero",
		"duration_ms": pin.duration, "span_sha256": pin.span, "next_stage_pc": pin.next_stage_pc,
		"owner": owner}


static func horizontal_allowed(row: Dictionary, ctx: Dictionary) -> bool:
	return _owns_receipt(row, ctx, HORIZONTAL)


static func stage_mode(row: Dictionary, ctx: Dictionary, background: Dictionary, effect: String) -> String:
	if not _owns_receipt(row, ctx, effect):
		return ""
	if effect != HORIZONTAL:
		var pin := _matching_pin(row, ctx)
		var crop: Variant = background.get("pan_origin", Vector2.ZERO)
		if (not background.get("texture") is Texture2D or background.get("origin") != Vector2.ZERO
				or background.get("size") != Vector2(pin.geo[0], pin.geo[1]) or not crop is Vector2
				or not crop.is_finite()):
			return ""
		var max_crop: Vector2 = background.size - Vector2(800, 600)
		if crop != crop.clamp(Vector2.ZERO, max_crop):
			return ""
		if effect == PAN and background.get("asset_key") != pin.asset:
			return ""
	return ctx[KEY].mode


static func motion_origin(row: Dictionary, ctx: Dictionary) -> Dictionary:
	var pin := _matching_pin(row, ctx)
	if pin.is_empty() or pin.next_stage_method != "background_wait" or not _owns_receipt(row, ctx, pin.effect):
		return {}
	return {"scene": row.scene, "pc": int(row.pc), "source_sha": pin.source_sha, "span": pin.span}


static func earlier_pan_origin(row: Dictionary, ctx: Dictionary, verified_projection: Dictionary) -> Dictionary:
	# Called only after PanProjection.owns_stage_receipt checked the live page.
	if (row.get("scene") != "03_02a.sob" or row.get("pc") != 848 or row.get("callee") != 59268
			or row.get("raw_span_sha256") != EARLY_PAN.span or row.get("source_sha256") != EARLY_PAN.source_sha
			or verified_projection.get("effect") != "prelude_pan_from_live_stage"
			or verified_projection.get("mode") != "timed" or verified_projection.get("raw_span_sha256") != EARLY_PAN.span
			or not _same(verified_projection.get("owner", {}), ctx, OWNER_FIELDS)):
		return {}
	return {"scene": row.scene, "pc": 848, "source_sha": EARLY_PAN.source_sha, "span": EARLY_PAN.span}


static func wait_decision(row: Dictionary, ctx: Dictionary, task: Dictionary, background: Dictionary) -> String:
	var saved: Variant = task.get("prelude_visual_origin")
	if (not saved is Dictionary or saved.get("scene") != row.get("scene") or saved.get("source_sha") != row.get("source_sha256")
			or not saved.get("pc") is int or row.get("callee") != 63792 or row.get("method") != "background_wait"
			or row.get("disposition") != "candidate" or row.get("args", {}).get("group") != 0
			or not _same(row, ctx, ["source", "scene", "pc", "source_sha256", "raw_sha256"])):
		return ""
	var pin: Dictionary = EARLY_PAN if saved.scene == "03_02a.sob" and saved.pc == 848 else Sites.SITES.get("%s@%d" % [saved.scene, saved.pc], {})
	if (pin.is_empty() or pin.span != saved.get("span") or pin.next_stage_pc != row.pc
			or pin.next_stage_raw_sha != row.raw_sha256 or pin.next_stage_method != row.method
			or task.get("duration_ms") != pin.duration or not background.get("texture") is Texture2D
			or background.get("origin") != Vector2.ZERO or background.get("size") != Vector2(pin.geo[0], pin.geo[1])):
		return ""
	if pin.effect == ROTATE:
		var target: Variant = task.get("to")
		if (task.get("kind") != "rotation_native" or not target is Dictionary
				or target.get("angle_degrees") != pin.angle_degrees or target.get("scale") != pin.scale
				or target.get("offset") != Vector2(pin.offset[0], pin.offset[1])):
			return ""
	else:
		var from: Variant = task.get("from_origin")
		var target: Variant = task.get("to_origin")
		if task.get("kind") != "pan" or background.get("asset_key") != pin.asset or not from is Vector2 or not target is Vector2:
			return ""
		var limit: Vector2 = background.size - Vector2(800, 600)
		if not from.is_finite() or from != from.clamp(Vector2.ZERO, limit) or not target.is_finite() or target != target.clamp(Vector2.ZERO, limit):
			return ""
	var player: Variant = ctx.get(WAIT_CONTROLS)
	if player is Dictionary and _actual_controls(player, ctx, Engine.get_process_frames()) and player.reading_fast:
		return "endpoint"
	return "timed"


static func _owns_receipt(row: Dictionary, ctx: Dictionary, effect: String) -> bool:
	var pin := _matching_pin(row, ctx)
	var receipt: Variant = ctx.get(KEY)
	if (pin.is_empty() or pin.effect != effect or not receipt is Dictionary or receipt.get("effect") != effect
			or receipt.get("duration_ms") != pin.duration or receipt.get("span_sha256") != pin.span
			or receipt.get("next_stage_pc") != pin.next_stage_pc or receipt.get("mode") not in ["timed", "endpoint"]):
		return false
	if receipt.get("kind") == PRODUCT:
		if receipt.get("source_mask2_state") != "unknown" or ctx.has("source_skip_mask2") or ctx.has("source_h8_0_0"):
			return false
	elif receipt.get("kind") != ORIGINAL_EDGE or effect != HORIZONTAL or receipt.get("source_mask2_state") != (
			"observed_zero" if receipt.mode == "timed" else "observed_nonzero"):
		return false
	var owner: Variant = receipt.get("owner")
	return owner is Dictionary and owner.get("device_frame") == Engine.get_process_frames() and _same(owner, ctx, OWNER_FIELDS)


static func _matching_pin(row: Dictionary, ctx: Dictionary) -> Dictionary:
	if not _same(row, ctx, ["source", "scene", "pc", "source_sha256", "raw_sha256"]) or row.source != "Prelude":
		return {}
	var pin: Dictionary = Sites.SITES.get("%s@%d" % [row.scene, row.pc], {})
	if (pin.is_empty() or row.get("method") != pin.method or row.get("callee") != pin.callee
			or row.get("source_sha256") != pin.source_sha or row.get("raw_sha256") != pin.raw_sha
			or row.get("raw_span_sha256") != pin.span or row.get("disposition") != pin.disposition):
		return {}
	var args: Dictionary = row.get("args", {})
	if args.get("duration_ms") != pin.duration:
		return {}
	if pin.effect == HORIZONTAL:
		var words: Variant = row.get("raw_stack")
		if not words is Array or words.size() != 6:
			return {}
		for i: int in range(6):
			if words[i] != pin.raw_stack[i]:
				return {}
		return pin
	if args.get("group") != pin.group or not SourceGate._is_effect(row):
		return {}
	if pin.effect == PAN:
		return pin if args.get("symbol") == pin.literal else {}
	var offsets: Variant = args.get("offset")
	if (args.get("source_curve_literal") != pin.literal or args.get("angle_degrees") != pin.angle_degrees
			or args.get("angle_index") != pin.angle_index or args.get("scale") != pin.scale
			or not offsets is Array or offsets.size() != 2 or offsets[0] != pin.offset[0] or offsets[1] != pin.offset[1]):
		return {}
	return pin


static func _actual_controls(player: Dictionary, ctx: Dictionary, device_frame: int) -> bool:
	return (player.get("authority") == "actual_player_prelude_visual_controls" and player.get("mode") == "active_reading"
		and player.get("device_frame") == device_frame and player.get("display_effects_enabled") is bool
		and player.get("reading_fast") is bool and _same(player, ctx, ["source", "scene", "pc", "epoch", "visit_id", "operation_id"]))


static func _same(first: Dictionary, second: Dictionary, fields: Array) -> bool:
	for field: String in fields:
		if first.get(field) == null or first.get(field) != second.get(field):
			return false
	return true
