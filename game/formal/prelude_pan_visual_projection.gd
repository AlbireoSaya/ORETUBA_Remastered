extends RefCounted
## Product timing for the two signed pans around the first 03_02a shot.
## This does not synthesize the original input word or any VM coordinates.
const Gate := preload("res://formal/prelude_h110420_effect_gate.gd")
const Routes := preload("res://formal/prelude_chapter_routes.gd")

const KIND := "product_visual_approximation"
const EFFECT := "prelude_pan_from_live_stage"
const SCENE := "03_02a.sob"
const BRIDGE_SHA := "617f13f1c8a292645e90f5c85e7295a2479ae7212920af96c74de29d05515593"
const HELPER_FAST_SHA := "b832a89cfbb428c3fdca879345252324cd992879b52ec5910a65a492cf991e06"
const SITES := {
	276: {"duration":20000,"symbol":"a0 r","asset":"Prelude:PIC.LPK/bg01b.elg",
		"span":"4d4dd7b02ae6353c588b867611cfea35525f832779c54bc60866a7ca98d054fb"},
	848: {"duration":2000,"symbol":"a0 <4","asset":"Prelude:PIC.LPK/bg03c.elg",
		"span":"5992fbe6cfad67c042a1f6d43e2288f4645466a17c189d5cb1060b509ffa2c21"},
}


static func project(row: Dictionary, ctx: Dictionary, frame: Dictionary, edge: Dictionary,
		library: PackedByteArray, scene_bytes: PackedByteArray, player: Dictionary) -> Dictionary:
	var pin := _site(row, ctx)
	if pin.is_empty() or not Gate._owns_call(row, ctx, frame) or not Gate._same_frame_edge(edge, ctx) \
			or edge.just_pressed or not _unreported_source_mask(ctx) or not _controls_match(player, ctx, edge.device_frame):
		return {}
	if Routes.digest(library) != Gate.LIBRARY_SHA \
			or Routes.code_sha(library, 59268, 60612) != Gate.CALLEE_EDGES[59268][1] \
			or Routes.code_sha(library, 110420, 110708) != Gate.MASK_HELPER_SHA \
			or Routes.code_sha(library, 58832, 59268) != HELPER_FAST_SHA \
			or Routes.digest(scene_bytes) != Gate.SCENE_03_02A_SHA \
			or Routes.code_sha(scene_bytes, 164, 864) != BRIDGE_SHA:
		return {}
	return {"kind":KIND,"effect":EFFECT,"source_mask2_state":"unknown",
		"mode":"timed" if player.display_effects_enabled and not player.reading_fast else "endpoint",
		"asset_key":pin.asset,"duration_ms":pin.duration,"symbol":pin.symbol,"raw_span_sha256":pin.span,
		"owner":{"source":ctx.source,"scene":ctx.scene,"pc":ctx.pc,"source_sha256":ctx.source_sha256,
			"raw_sha256":ctx.raw_sha256,"epoch":ctx.epoch,"visit_id":ctx.visit_id,
			"operation_id":ctx.operation_id,"device_frame":edge.device_frame}}


static func owns_stage_receipt(row: Dictionary, ctx: Dictionary, receipt: Variant, background: Dictionary) -> bool:
	var pin := _site(row, ctx)
	if pin.is_empty() or not _unreported_source_mask(ctx) or not receipt is Dictionary \
			or receipt.get("kind") != KIND or receipt.get("effect") != EFFECT \
			or receipt.get("source_mask2_state") != "unknown" or receipt.get("mode") not in ["timed","endpoint"] \
			or receipt.get("asset_key") != pin.asset or receipt.get("duration_ms") != pin.duration \
			or receipt.get("symbol") != pin.symbol or receipt.get("raw_span_sha256") != pin.span \
			or background.get("asset_key") != pin.asset or background.get("origin") != Vector2.ZERO \
			or background.get("size") != Vector2(1200,600) or not background.get("texture") is Texture2D:
		return false
	var current: Variant = background.get("pan_origin")
	if not current is Vector2 or not current.is_finite() or current.y != 0.0 or current.x < 0.0 or current.x > 400.0:
		return false
	var owner: Variant = receipt.get("owner")
	return owner is Dictionary and owner.get("device_frame") == Engine.get_process_frames() \
		and _same_call(owner, ctx, ["source","scene","pc","source_sha256","raw_sha256","epoch","visit_id","operation_id"])


static func _site(row: Dictionary, ctx: Dictionary) -> Dictionary:
	var pin: Dictionary = SITES.get(int(row.get("pc",-1)), {})
	var args: Dictionary = row.get("args", {})
	if pin.is_empty() or row.get("scene") != SCENE or row.get("source_sha256") != Gate.SCENE_03_02A_SHA \
			or row.get("raw_span_sha256") != pin.span or row.get("callee") != 59268 \
			or not Gate._is_effect(row) or args.get("group") != 0 or args.get("symbol") != pin.symbol \
			or args.get("duration_ms") != pin.duration or args.get("source_skip_helper") != 110420 \
			or not _same_call(row,ctx,["source","scene","pc","source_sha256","raw_sha256"]):
		return {}
	return pin


static func _unreported_source_mask(ctx: Dictionary) -> bool:
	return not ctx.has("source_skip_mask2") and not ctx.has("source_h8_0_0") and ctx.get("reference_mode") != true


static func _controls_match(player: Dictionary, ctx: Dictionary, device_frame: int) -> bool:
	return player.get("authority") == "actual_player_prelude_visual_controls" \
		and player.get("mode") == "active_reading" and player.get("device_frame") == device_frame \
		and player.get("display_effects_enabled") is bool and player.get("reading_fast") is bool \
		and _same_call(player,ctx,["source","scene","pc","epoch","visit_id","operation_id"])


static func _same_call(first: Dictionary, second: Dictionary, fields: Array) -> bool:
	for field: String in fields:
		if first.get(field) == null or first.get(field) != second.get(field):
			return false
	return true
