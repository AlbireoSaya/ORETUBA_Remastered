extends RefCounted

const Routes := preload("res://formal/prelude_chapter_routes.gd")

# Operand block entry relative to the original H50. The four eye bridges
# own their full tails and are deliberately absent from this table.
const STARTS := {
	"02_03a.sob": {30740: -48},
	"02_03b.sob": {33832: -40, 34004: -40},
	"02_03c.sob": {2664: -40},
	"02_03d.sob": {12712: -48},
	"02_03e.sob": {37944: -48},
	"02_03f.sob": {30864: -48},
	"02_03g.sob": {64156: -40, 64368: -40, 64532: -40},
	"02_03g1.sob": {2748: -40},
	"02_03g2.sob": {2888: -40},
	"02_03g3.sob": {4432: -40},
	"02_03g4.sob": {16340: -48},
	"02_03h.sob": {14080: -40},
	"02_03i.sob": {34136: -48},
	"03_02a.sob": {57492: -48},
	"03_03a.sob": {32340: -48},
	"03_03b.sob": {25348: -40, 25512: -40},
	"03_03c1.sob": {6804: -48},
	"03_03c2.sob": {5924: -48},
	"03_03d.sob": {27160: -48},
	"03_03e.sob": {50936: -48},
	"03_03f.sob": {13604: -48},
	"03_03g.sob": {45900: -40},
	"03_03h.sob": {22512: -48},
	# The J1 arm starts with op26/G86 in the same authored block. Its menu
	# consumer must attest that write before this module can take the tail.
	"03_03i.sob": {38976: -48, 39140: -40},
	"03_03j1.sob": {1540: -40},
	"03_03j2.sob": {3996: -40},
}
const TAIL_NEXT := {0: 16, 16: 24, 24: 36, 36: 52, 52: 64, 64: 96}
const END_WRITES := {"02_03j.sob": 22496, "03_03k.sob": 8120}
const FINISH_LIBRARY := 126700


static func base_at(scene: String, pc: int) -> int:
	var starts: Dictionary = STARTS.get(scene, {})
	for base: int in starts:
		var offset := pc - base
		if offset == starts[base] or TAIL_NEXT.has(offset) or offset == 96:
			return base
	return -1


static func end_pc(scene: String) -> int:
	return END_WRITES.get(scene, -1)


static func _owned(frame: Dictionary, context: Dictionary) -> bool:
	return Routes.owns_chapter(frame, context) and not str(frame.get("id", "")).is_empty() \
		and context.get("source") == "Prelude" and not str(context.get("epoch", "")).is_empty() \
		and not str(context.get("visit_id", "")).is_empty()


static func _where(frame: Dictionary, ctx: Dictionary, pc: int) -> Dictionary:
	return {"frame": frame.id, "epoch": ctx.epoch, "visit": ctx.visit_id,
		"scene": ctx.scene, "sha": ctx.source_sha256, "expected_pc": pc}


static func _real_result(routes, source: PackedByteArray, frame: Dictionary, ctx: Dictionary,
		previous: Dictionary, result_pc: int) -> bool:
	var maps: Dictionary = routes.source_relocations(ctx.scene, ctx.source_sha256)
	var start := Routes.code_start(source)
	return previous.get("status") == "completed" and previous.get("family") == "library" \
		and previous.get("pc") == result_pc - 8 and previous.get("callee") == FINISH_LIBRARY \
		and previous.get("source_arity") == 0 and previous.get("scene") == frame.scene \
		and previous.get("epoch") == ctx.epoch and previous.get("visit_id") == ctx.visit_id \
		and source.decode_u32(start + result_pc - 8) == 4 \
		and maps.get(result_pc - 4, []) == [3, FINISH_LIBRARY] \
		and source.decode_u32(start + result_pc) == 3 \
		and maps.get(result_pc + 4, [-1])[0] == 4


static func _source(routes, frame: Dictionary, ctx: Dictionary, next_pc: int, step := {}) -> PackedByteArray:
	if not _owned(frame, ctx):
		return PackedByteArray()
	var source: PackedByteArray = routes.source_bytes(ctx.scene, ctx.source_sha256)
	if ctx.get("raw_sha256", "").is_empty():
		return PackedByteArray()
	if step.get("command") != "prelude.source_raw_state_block":
		return source if Routes.code_sha(source, int(ctx.pc), next_pc) == ctx.raw_sha256 else PackedByteArray()
	# The native compiler puts the first instruction hash in the top-level
	# origin. Validate every instruction through the agreed next operation.
	var event: Dictionary = step.get("args", {}).get("source_event", {})
	var rows: Array = event.get("raw_instruction_rows", [])
	if rows.is_empty() or event.get("scene") != ctx.scene or event.get("source_sha256") != ctx.source_sha256 \
			or event.get("start_pc") != ctx.pc or event.get("end_pc") != next_pc \
			or rows[0].get("raw_sha256") != ctx.raw_sha256:
		return PackedByteArray()
	var pc := int(ctx.pc)
	for row: Dictionary in rows:
		var end := int(row.get("end_pc", -1))
		if row.get("pc") != pc or end <= pc or end > next_pc \
				or Routes.code_sha(source, pc, end) != row.get("raw_sha256"):
			return PackedByteArray()
		pc = end
	return source if pc == next_pc else PackedByteArray()


## One authored step, after the real Shell reached it. Every returned receipt
## is valid only for the exact next operation of the same original frame.
static func plan_prefix(routes, step: Dictionary, ctx: Dictionary, frame: Dictionary,
		previous: Dictionary, progress: Dictionary, next_origin: Dictionary) -> Dictionary:
	var pc := int(ctx.pc)
	var base := base_at(ctx.scene, pc)
	if base < 0:
		return {}
	var offset := pc - base
	var start: int = STARTS[ctx.scene][base]
	var after: int = base if offset == start else base + int(TAIL_NEXT.get(offset, -1))
	if after <= pc or next_origin.get("pc") != after or next_origin.get("raw_sha256", "").is_empty():
		return {}
	var source := _source(routes, frame, ctx, after, step)
	var row: Dictionary = routes.original_named_tail(ctx.scene, base)
	if source.is_empty() or row.is_empty() or row.prepare.source_sha256 != ctx.source_sha256:
		return {}
	if offset == start:
		if not progress.is_empty() or not _operand(step) \
				or (start == -48 and not _real_result(routes, source, frame, ctx, previous, pc)):
			return {}
	else:
		if progress != _where(frame, ctx, pc):
			return {}
	var kind := "operands"
	if offset == 0:
		var event: Dictionary = step.get("args", {}).get("source_event", {}).duplicate(true)
		var args: Array = event.get("stack_top_first", [])
		if not _call(event, 50, 8) or args.size() != 2:
			return {}
		var patch: Dictionary = _dynamic_patch(args[1])
		if patch.get("target_operand_pc") != base - 12 or patch.get("source_type") != "G" \
				or patch.get("source_value") != 89 or args[0].get("producer_pc") != base - 8:
			return {}
		event["semantic_admission"] = "control_named_target_prepare"
		# These source paths do not call the explicit outgoing-stage retirement
		# helper before H50. Named dispatch keeps the existing BGM owner alive.
		event["source_named_preserves_live_bgm"] = (start == -40
			or (ctx.scene == "03_03i.sob" and base == 38976))
		args[1]["dynamic_source_patch"] = patch
		if routes.named_prepare(event, ctx).is_empty():
			return {}
		kind = "prepare"
		return {"kind": kind, "event": event, "next": _where(frame, ctx, after)}
	if offset == 52:
		var event := {"semantic_admission": "requires_actual_source_parent_frame_pointer_no_synthetic_global",
			"pointer_origin_global": 183, "raw_value_u32": 0,
			"source_raw_span": {"start": base + 24, "end": after,
				"sha256": Routes.code_sha(source, base + 24, after)}}
		return {"kind": "parent_write", "event": event, "next": _where(frame, ctx, after)}
	return {"kind": kind, "next": _where(frame, ctx, after), "consumed_result": offset == -48}


static func choice_j1_prefix(routes, step: Dictionary, ctx: Dictionary, frame: Dictionary,
		phase: Dictionary, next_origin: Dictionary) -> Dictionary:
	if (ctx.get("scene") != "03_03i.sob" or ctx.get("pc") != 38928 or next_origin.get("pc") != 38976
			or step.get("command") != "prelude.source_raw_state_block" or phase.get("next_pc") != 38976
			or not phase.get("writes", {}).has("86")):
		return {}
	var source := _source(routes, frame, ctx, 38976, step)
	var row: Dictionary = routes.original_named_tail(ctx.scene, 38976)
	if (source.is_empty() or row.is_empty() or row.prepare.get("source_sha256") != ctx.source_sha256
			or row.target.get("scene") != "03_03j1.sob"
			or row.dispatch.get("pc") != 39072
			or Routes.code_sha(source, 38928, 38976) != "a28184b6fbec15b726dc41c0eb6b2f93e22de3067e93f4eac31ae8feea2be529"):
		return {}
	var maps: Dictionary = routes.source_relocations(ctx.scene, ctx.source_sha256)
	var original := Routes.code_start(source) + 38928
	var old: Variant = ctx.get("flags", {}).get("86")
	if (source.decode_u32(original) != 26 or maps.get(38932) != [0, 86]
			or not (old is int or old is float) or not is_finite(float(old)) or old != int(old) or old < 0
			or old > 0xffffffff or phase.writes["86"] != ((int(old) + 1) & 0xffffffff)):
		return {}
	return _where(frame, ctx, 38976)


static func handoff(routes, step: Dictionary, ctx: Dictionary, frame: Dictionary,
		progress: Dictionary) -> Dictionary:
	var pc := int(ctx.pc)
	var base := base_at(ctx.scene, pc)
	if base < 0 or pc != base + 96 or not _owned(frame, ctx) or progress != _where(frame, ctx, pc):
		return {}
	var row: Dictionary = routes.original_named_tail(ctx.scene, base)
	var source := _source(routes, frame, ctx, pc + 16)
	if row.is_empty() or source.is_empty() or row.dispatch.source_sha256 != ctx.source_sha256 \
			or row.dispatch.span_sha256 != ctx.raw_sha256 or row.ret_after_handoff.pc != pc + 24 \
			or Routes.code_sha(source, pc + 24, pc + 28) != row.ret_after_handoff.span_sha256:
		return {}
	var event: Dictionary = step.get("args", {}).get("source_event", {})
	var args: Array = event.get("stack_top_first", [])
	if not _call(event, 1, 4) or args.size() != 1:
		return {}
	var patch := _dynamic_patch(args[0])
	if patch.get("target_operand_pc") != pc - 4 or patch.get("source_type") != "G" or patch.get("source_value") != 89:
		return {}
	var name: String = row.target.scene
	var resolver: String = step.get("resolver", "")
	if resolver == "prelude.source_named_handoff":
		var tail: Dictionary = step.args.get("normal_exit", {})
		var span: Dictionary = tail.get("source_tail_span", {})
		if tail.get("target_scene") != name or tail.get("H50_pc") != base or tail.get("H1_pc") != pc \
				or tail.get("requires_all_original_waits_zero") != true \
				or Routes.code_sha(source, base - 40, pc + 28) != span.get("sha256"):
			return {}
	elif resolver == "prelude.native_named_handoff":
		var edge: Dictionary = step.args.get("source_edge", {})
		if edge.get("to") != name or edge.get("prepare_H50_pc") != base or edge.get("dispatch_H1_pc") != pc:
			return {}
	else:
		return {}
	var incoming: PackedByteArray = routes.source_bytes(name, row.target.source_sha256)
	if Routes.code_sha(incoming, 0, 8) != row.target.span_sha256:
		return {}
	var target := {}
	for candidate: Dictionary in step.get("candidates", []):
		if candidate.get("source") != "Prelude":
			return {}
		if candidate.get("scene") == name and candidate.get("step") in ["pc:0", "prelude:%s:pc:0" % name]:
			if not target.is_empty():
				return {}
			target = candidate
		elif not (candidate.get("scene") == ctx.scene and candidate.get("step") == "pc:%d" % (pc + 16)):
			return {}
	if target.is_empty():
		return {}
	return {"target": target, "name": name.trim_suffix(".sob").to_upper(), "tail": {
		"target_source_sha256": row.target.source_sha256, "RET_on_return_pc": int(row.ret_after_handoff.pc),
		"source_G183_derived_write_pc": base + 52}}


static func terminal_prepare(routes, step: Dictionary, ctx: Dictionary, frame: Dictionary,
		previous: Dictionary, next_origin: Dictionary) -> Dictionary:
	var marker := end_pc(ctx.scene)
	if marker < 0 or ctx.pc != marker - 8 or not _operand(step) or next_origin.get("pc") != marker:
		return {}
	var source := _source(routes, frame, ctx, marker)
	var row: Dictionary = routes.original_terminal_tail(ctx.scene, marker)
	if source.is_empty() or row.is_empty() or row.marker.source_sha256 != ctx.source_sha256 \
			or row.marker.span_sha256 != next_origin.get("raw_sha256") \
			or not _real_result(routes, source, frame, ctx, previous, int(ctx.pc)):
		return {}
	return _where(frame, ctx, marker)


static func terminal_write(routes, event: Dictionary, ctx: Dictionary, frame: Dictionary, gate: Dictionary) -> bool:
	return _owned(frame, ctx) and end_pc(ctx.scene) == ctx.pc and gate == _where(frame, ctx, int(ctx.pc)) \
		and event.get("semantic_admission") in ["direct_source_write", "raw_write_reachable_only_on_actual_source_path"] \
		and routes.terminal_write_allowed(event, ctx, frame)


static func terminal_return(routes, step: Dictionary, ctx: Dictionary, frame: Dictionary, marker_trace: Dictionary) -> Dictionary:
	var marker := end_pc(ctx.scene)
	var pc := int(ctx.pc)
	if marker < 0 or pc != marker + 12 or step.get("kind") != "return" \
			or step.get("resolver") not in ["prelude.source_return", "prelude.native_source_return"]:
		return {}
	var row: Dictionary = routes.original_terminal_tail(ctx.scene, marker)
	if row.is_empty() or _source(routes, frame, ctx, pc + 4).is_empty() \
			or row.return.source_sha256 != ctx.source_sha256 or row.return.span_sha256 != ctx.raw_sha256 \
			or marker_trace.get("kind") != "source_global_write" or marker_trace.get("scene") != ctx.scene \
			or marker_trace.get("epoch") != ctx.epoch or marker_trace.get("visit_id") != ctx.visit_id \
			or marker_trace.get("pc") != marker \
			or marker_trace.get("details") != {"flag": int(row.flag), "value": int(row.value)}:
		return {}
	return row


static func _call(event: Dictionary, helper: int, cleanup: int) -> bool:
	var callee: Dictionary = event.get("callee", {})
	return callee.get("family") == "H" and callee.get("value") == helper and event.get("cleanup_bytes") == cleanup


static func _operand(step: Dictionary) -> bool:
	return step.get("resolver") == "prelude.source_operand_block" \
		or step.get("command") == "prelude.source_raw_state_block"


static func _dynamic_patch(arg: Dictionary) -> Dictionary:
	var compact: Dictionary = arg.get("dynamic_source_patch", {})
	var native: Array = arg.get("dynamic_source_patches", [])
	return native[0] if compact.is_empty() and native.size() == 1 else compact
