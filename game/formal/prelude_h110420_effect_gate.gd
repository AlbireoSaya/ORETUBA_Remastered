extends RefCounted
## Evaluate only the boolean effect of Prelude FUNC_LIB H110420(mask 2).

const ChapterRoutes := preload("res://formal/prelude_chapter_routes.gd")
const LIBRARY_SHA := "619ee5fb1643f86f98851f46312ea9caf501515e97429eee172458e842aa163b"
const MASK_HELPER_SHA := "5e9a7f2cc76e69f3b12f914afb6892b519232f18d661ce91cbbe6bc39dcfd9a4"
const SCENE_03_02A_SHA := "7d4f4eefccff13cc1132ec14f51339525c962fbc559470275a92efa55bc9307c"
const ROTATION_RAW := "53322d4db63ed9a543e295cd27063649ed156218d39a0f8289dc961c0dae4d05"
const FILL_RAW := "3375d76d1c6827ea77631b6b3d76bc13e6b2b9b9b45560f31083bec12c8fd8a7"
const ROTATION_SPANS := {
	36556: "8f166a23368922a125aba4d3b7dddb04dea006a9358fbb189ec32dfa82e7bb78",
	36768: "b30ad89e00f192596764db580790234028937f96d6c68b5da7ab0257691ccfcf",
	48100: "cfe01534fc4f908416dbe59ed5105ae8563bc5708796f932fd9859534b7f6904",
	48512: "a7ad2c54eadde68be857ffa5db9d3ab204ccb4087e40dc533bc91c5e448e5e9c",
}
const CALLEE_EDGES := {
	59268: [60612, "280141503d36aa1985119cb86c6fec4aff620df861e68fa8ca3deee30bb17bb2"],
	62408: [63792, "1741e7837c11a971b0cc04eebc675607df610d3e7215677de72d0dd4123f873d"],
	104084: [105284, "eb19f87d46a0d056212910d05d3da30872bfce3ee1b23eb659a8da0b6dda1ac0"],
}


# The caller supplies the current shell's already pinned row and a device sample
# from ChapterEye._sample_edge. A projected H8 word needs independent authority.
static func project(row: Dictionary, ctx: Dictionary, frame: Dictionary, edge: Dictionary,
		library_bytes: PackedByteArray) -> Dictionary:
	if not _owns_call(row, ctx, frame) or not _is_effect(row) or not _same_frame_edge(edge, ctx):
		return {}
	var h8 := _owned_h8_word(ctx.get("source_h8_0_0"), ctx, edge.device_frame)
	# OP20 is bitwise OR. A present H552 edge establishes nonzero even when
	# H8(0,0) is still unavailable. A released key cannot prove zero alone.
	if not edge.just_pressed and h8.is_empty():
		return {}
	var callee: int = int(row.callee)
	var family: Array = CALLEE_EDGES[callee]
	if (ChapterRoutes.digest(library_bytes) != LIBRARY_SHA
			or ChapterRoutes.code_sha(library_bytes, 110420, 110708) != MASK_HELPER_SHA
			or ChapterRoutes.code_sha(library_bytes, callee, family[0]) != family[1]):
		return {}
	return {
		"source_skip_mask2": edge.just_pressed or h8.get("value", 0) != 0,
		"source_raw_edge": edge.duplicate(),
		"owner": {"source": ctx.source, "scene": ctx.scene, "pc": ctx.pc,
			"epoch": ctx.epoch, "visit_id": ctx.visit_id, "operation_id": ctx.operation_id, "frame_id": frame.id},
		"raw_sha": row.raw_sha256,
		"checked_library_edge": {"library_sha256": LIBRARY_SHA, "callee": callee, "callee_sha256": family[1],
			"helper_pc": 110420, "helper_sha256": MASK_HELPER_SHA, "mask": 2},
		"h8_0_0": h8.duplicate(),
	}


static func _owns_call(row: Dictionary, ctx: Dictionary, frame: Dictionary) -> bool:
	if (row.get("source") != "Prelude" or ctx.get("source") != "Prelude"
			or row.get("disposition") != "candidate" or not ChapterRoutes.owns_chapter(frame, ctx)
			or not _word(ctx.get("pc")) or not ctx.get("H8_6_0_enabled") is bool):
		return false
	if (not _nonempty(ctx.get("epoch")) or not _nonempty(ctx.get("visit_id"))
			or not _nonempty(ctx.get("operation_id")) or not _nonempty(frame.get("id"))
			or not _sha(row.get("raw_sha256")) or not _sha(row.get("raw_span_sha256"))
			or not _sha(row.get("source_sha256"))):
		return false
	for key: String in ["scene", "pc", "raw_sha256", "source_sha256"]:
		if row.get(key) != ctx.get(key):
			return false
	var reach: Variant = ctx.get("source_reach")
	if not reach is Dictionary or reach.get("authority") != "actual_source_control":
		return false
	for key: String in ["pc", "raw_sha256", "source_sha256", "epoch", "visit_id", "operation_id"]:
		if reach.get(key) != ctx.get(key):
			return false
	var flags: Variant = ctx.get("flags")
	if not flags is Dictionary:
		return false
	for flag: String in ["177", "185", "186"]:
		var value: Variant = flags.get(flag)
		if not _word(value) or value != 0:
			return false
	return true


static func _is_effect(row: Dictionary) -> bool:
	var callee: Variant = row.get("callee")
	var args: Variant = row.get("args")
	if not _word(callee) or not args is Dictionary:
		return false
	if callee == 59268:
		return row.get("method") == "background_pan_motion"
	var gate: Variant = args.get("normal_gate")
	if (row.get("scene") != "03_02a.sob" or row.get("source_sha256") != SCENE_03_02A_SHA
			or not gate is Dictionary or gate.get("source_skip_helper") != 110420 or gate.get("mask") != 2):
		return false
	var zero: Variant = gate.get("flags_zero")
	if not zero is Array or zero.size() != 2 or zero[0] != 185 or zero[1] != 186:
		return false
	if callee == 62408:
		return (row.get("method") == "background_rotation_native" and row.get("raw_sha256") == ROTATION_RAW
			and ROTATION_SPANS.get(int(row.pc)) == row.get("raw_span_sha256"))
	return (callee == 104084 and row.get("method") == "quake" and row.pc == 33940
		and args.get("fill_word") == 1 and args.get("source_mode") == 1 and args.get("background_only") == false
		and row.get("raw_sha256") == FILL_RAW
		and row.get("raw_span_sha256") == "1d865582a4be34c82da1794caa0c24abfcb110620f6ce7f1b68b74e11b8b893c")


static func _same_frame_edge(edge: Dictionary, ctx: Dictionary) -> bool:
	return (edge.get("just_pressed") is bool and edge.get("device_frame") is int
		and edge.device_frame == Engine.get_process_frames()
		and edge.get("epoch") == ctx.epoch and edge.get("visit_id") == ctx.visit_id)


static func _owned_h8_word(sample: Variant, ctx: Dictionary, device_frame: int) -> Dictionary:
	if (not sample is Dictionary or sample.get("authority") != "actual_source_h8_0_0"
			or sample.get("args") != [0, 0] or sample.get("native_id") != 8
			or sample.get("library_call_pc") != 110620 or sample.get("device_frame") != device_frame
			or not _word(sample.get("value"))):
		return {}
	for key: String in ["source", "scene", "pc", "epoch", "visit_id", "operation_id"]:
		if sample.get(key) != ctx.get(key):
			return {}
	return sample


static func _word(value: Variant) -> bool:
	return ((value is int or value is float) and is_finite(float(value)) and value == floor(value)
		and value >= -2147483648 and value <= 4294967295)


static func _nonempty(value: Variant) -> bool:
	return value is String and not value.is_empty()


static func _sha(value: Variant) -> bool:
	return value is String and value.length() == 64 and value.is_valid_hex_number(false)
