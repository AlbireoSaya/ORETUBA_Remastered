extends RefCounted
## Admit the chapter-entry G177 copy and jump after the real title helper returns.

const Operands = preload("res://formal/prelude_chapter_state_operands.gd")
const Routes = preload("res://formal/prelude_chapter_routes.gd")

const ZERO_TARGETS := {
	"02_03c.sob": 320, "02_03d.sob": 320, "02_03g1.sob": 452,
	"02_03g2.sob": 452, "02_03g3.sob": 452, "02_03g4.sob": 320,
	"03_03c1.sob": 452, "03_03c2.sob": 452, "03_03j1.sob": 320,
	"03_03j2.sob": 320, "03_03k.sob": 320,
}


static func prepare(step: Dictionary, context: Dictionary, branch: Dictionary,
		branch_origin: Dictionary, frame: Dictionary, routes,
		previous: Dictionary) -> Dictionary:
	if (context.get("pc") != 40 or not ZERO_TARGETS.has(context.get("scene"))
			or step.get("id") != context.get("step") or not Operands._owner(context, frame)
			or not frame.get("id") is String or frame.id.is_empty()):
		return {}
	var g177: Variant = _flag(context)
	if (not Operands._u32(g177) or previous.get("callee") != 110196
			or previous.get("family") != "library" or previous.get("source_arity") != 1):
		return {}
	var rows: Array = Operands._raw_rows(step)
	if (rows.size() != 3 or not rows[0] is Dictionary or not rows[1] is Dictionary
			or not rows[2] is Dictionary):
		return {}
	var source: PackedByteArray = routes.source_bytes(context.scene, context.source_sha256)
	var maps: Dictionary = routes.source_relocations(context.scene, context.source_sha256)
	if (maps.is_empty() or not Operands._row(source, rows[0], 40)
			or rows[0].opcode != 12 or not Operands._row(source, rows[1], 48)
			or not Operands._returned_to_this_store(source, maps, rows[0], rows[1], context, previous)):
		return {}
	var block_end: int = 68 if step.get("kind") == "dispatch" else 48
	if Routes.code_sha(source, 40, block_end) != context.raw_sha256:
		return {}
	var move: Dictionary = rows[2]
	if (move.get("pc") != 56 or move.get("end_pc") != 68 or move.get("opcode") != 32
			or move.get("raw_sha256") != Routes.code_sha(source, 56, 68)
			or maps.get(60) != [0, 177] or maps.get(64) != [4, 72]):
		return {}
	var base: int = Routes.code_start(source)
	var words: Variant = move.get("words")
	if (not words is Array or words.size() != 3 or words[0] != 32
			or words[1] != source.decode_u32(base + 60) or words[2] != source.decode_u32(base + 64)
			or source.decode_u32(base + 56) != 32):
		return {}
	var branch_sha: String = Routes.code_sha(source, 68, 80)
	var zero_pc: int = ZERO_TARGETS[context.scene]
	if (branch_origin.get("pc") != 68 or branch_origin.get("raw_sha256") != branch_sha
			or source.decode_u32(base + 68) != 30 or source.decode_u32(base + 72) != 0
			or maps.has(72) or maps.get(76) != [4, zero_pc]
			or not _branch_cases(branch, context.scene, zero_pc)):
		return {}
	return {"epoch": context.epoch, "visit_id": context.visit_id, "frame_id": frame.id,
		"scene": context.scene, "source_sha256": context.source_sha256,
		"branch": branch.id, "branch_sha": branch_sha, "g177": int(g177),
		"source_pc": 56, "condition_pc": 72}


static func resolve(branch: Dictionary, context: Dictionary, frame: Dictionary,
		prepared: Dictionary) -> Dictionary:
	if (prepared.is_empty() or context.get("pc") != 68
			or not Operands._owner(context, frame) or prepared.get("frame_id") != frame.get("id")
			or context.get("step") != branch.get("id") or prepared.get("branch") != branch.get("id")
			or context.get("raw_sha256") != prepared.get("branch_sha")):
		return {}
	for key: String in ["epoch", "visit_id", "scene", "source_sha256"]:
		if context.get(key) != prepared.get(key):
			return {}
	var g177: Variant = _flag(context)
	if (not Operands._u32(g177) or g177 != prepared.get("g177")
			or not ZERO_TARGETS.has(context.scene)
			or not _branch_cases(branch, context.scene, ZERO_TARGETS[context.scene])):
		return {}
	return {"case_id": "zero" if g177 == 0 else "nonzero", "source_result": int(g177)}


static func _flag(context: Dictionary) -> Variant:
	var flags: Variant = context.get("flags")
	return flags.get("177") if flags is Dictionary else null


static func _branch_cases(branch: Dictionary, scene: String, zero_pc: int) -> bool:
	var older: bool = scene.begins_with("02_")
	var resolver: String = "prelude.source_branch" if older else "prelude.native_jz"
	var prefix: String = "pc:" if older else "prelude:%s:pc:" % scene
	if (branch.get("kind") != "branch" or branch.get("resolver") != resolver
			or branch.get("id") != prefix + "68"):
		return false
	var args: Dictionary = branch.get("args", {})
	if older:
		var guard: Dictionary = args.get("source_guard", {})
		if (guard.get("kind") != "actual_global_nonzero" or guard.get("flag") != 177
				or guard.get("jump_if_zero_pc") != zero_pc or guard.get("fallthrough_pc") != 80):
			return false
	else:
		var event: Dictionary = args.get("source_event", {})
		var control: Dictionary = event.get("control", {})
		if (event.get("opcode") != 30 or control.get("condition_word") != 0
				or control.get("target_pc") != zero_pc or control.get("fallthrough_pc") != 80):
			return false
	return branch.get("cases") == [
		{"id": "zero", "target": {"source": "Prelude", "scene": scene, "step": prefix + str(zero_pc)}},
		{"id": "nonzero", "target": {"source": "Prelude", "scene": scene, "step": prefix + "80"}},
	]
