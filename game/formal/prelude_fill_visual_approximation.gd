extends RefCounted
## Product-only timing for the single signed whole-stage black-fill effect.
## The current original mask decision always takes precedence.

const SourceGate := preload("res://formal/prelude_h110420_effect_gate.gd")
const Routes := preload("res://formal/prelude_chapter_routes.gd")
const SCENE := "03_02a.sob"
const PC := 33940
const NORMAL_WAIT_PC := 34072
const RETURN_PC := 34088
const JOIN_CODE_SHA := "224f5c8110e62ac38f2ad9bbad2198630f56a0770564f54d0fc82b0bb965b869"
const KIND := "product_visual_approximation"


static func project(row: Dictionary, ctx: Dictionary, frame: Dictionary, edge: Dictionary,
		library: PackedByteArray, scene_bytes: PackedByteArray, player: Dictionary) -> Dictionary:
	if (row.get("scene") != SCENE or row.get("pc") != PC or row.get("callee") != 104084
			or not SourceGate._owns_call(row, ctx, frame) or not SourceGate._is_effect(row)
			or not SourceGate._same_frame_edge(edge, ctx) or edge.just_pressed
			or ctx.has("source_skip_mask2") or ctx.has("source_h8_0_0")
			or ctx.get("reference_mode", false) == true):
		return {}
	if (Routes.digest(library) != SourceGate.LIBRARY_SHA
			or Routes.digest(scene_bytes) != SourceGate.SCENE_03_02A_SHA
			or Routes.code_sha(scene_bytes, PC, 34092) != JOIN_CODE_SHA
			or not _is_player_controls(player, ctx, edge.device_frame)):
		return {}
	var args: Dictionary = row.args
	if (args.get("duration_ms") != 500 or args.get("x") != 0 or args.get("y") != 20
			or args.get("remaining_ratio") != 0 or args.get("owner") != "G112_main_H244"):
		return {}
	return {
		"kind": KIND,
		"effect": "whole_stage_black_fill",
		"source_mask2_state": "unknown",
		"mode": "timed" if player.display_effects_enabled and not player.reading_fast else "endpoint",
		"duration_ms": 500,
		"source_join_wait_pc": NORMAL_WAIT_PC,
		"source_resume_pc": RETURN_PC,
		"owner": {"source": ctx.source, "scene": SCENE, "pc": PC, "source_sha256": ctx.source_sha256,
			"raw_sha256": ctx.raw_sha256, "epoch": ctx.epoch, "visit_id": ctx.visit_id,
			"operation_id": ctx.operation_id, "device_frame": edge.device_frame},
	}


static func owns_stage_receipt(row: Dictionary, ctx: Dictionary, receipt: Variant) -> bool:
	if (not receipt is Dictionary or receipt.get("kind") != KIND
			or receipt.get("effect") != "whole_stage_black_fill" or receipt.get("source_mask2_state") != "unknown"
			or receipt.get("duration_ms") != 500 or receipt.get("source_join_wait_pc") != NORMAL_WAIT_PC
			or receipt.get("source_resume_pc") != RETURN_PC or receipt.get("mode") not in ["timed", "endpoint"]
			or ctx.has("source_skip_mask2") or ctx.has("source_h8_0_0") or row.get("pc") != PC
			or row.get("callee") != 104084 or not SourceGate._is_effect(row)):
		return false
	var owner: Variant = receipt.get("owner")
	if not owner is Dictionary or owner.get("device_frame") != Engine.get_process_frames():
		return false
	for key: String in ["source", "scene", "pc", "source_sha256", "raw_sha256", "epoch", "visit_id", "operation_id"]:
		if owner.get(key) == null or owner.get(key) != ctx.get(key):
			return false
	return true


static func _is_player_controls(player: Dictionary, ctx: Dictionary, device_frame: int) -> bool:
	if (player.get("authority") != "actual_player_prelude_visual_controls"
			or player.get("device_frame") != device_frame or player.get("mode") != "active_reading"
			or not player.get("display_effects_enabled") is bool or not player.get("reading_fast") is bool):
		return false
	for key: String in ["source", "scene", "pc", "epoch", "visit_id", "operation_id"]:
		if player.get(key) != ctx.get(key):
			return false
	return true
