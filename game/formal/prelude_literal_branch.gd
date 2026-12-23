extends RefCounted

const Routes := preload("res://formal/prelude_chapter_routes.gd")
const Operands := preload("res://formal/prelude_chapter_state_operands.gd")
const PREPARE_ACTOR := 69752


static func plan(step: Dictionary, context: Dictionary, frame: Dictionary, routes,
		previous: Dictionary, authored_following: Dictionary) -> Dictionary:
	if not Operands._owner(context, frame) or step.get("id") != context.get("step"):
		return {}
	var branch := _following(authored_following, "branch", context)
	if branch.is_empty() or branch.get("kind") != "branch":
		return {}
	var scene: String = context.scene
	var dispatch: bool = scene.begins_with("02_") and step.get("kind") == "dispatch" \
		and branch.get("resolver") == "prelude.source_branch"
	var raw_action: bool = scene.begins_with("03_") and step.get("kind") == "action" \
		and branch.get("resolver") == "prelude.native_jz"
	if not dispatch and not raw_action:
		return {}
	var rows := Operands._raw_rows(step)
	if rows.size() != 3 or not rows.all(func(row: Variant) -> bool: return row is Dictionary) \
			or rows[0].get("opcode") != 12 or rows[1].get("opcode") != 3 or rows[2].get("opcode") != 44:
		return {}
	var pc: int = context.pc
	var branch_pc := pc + 32
	var call_pc := pc - 8
	if pc < 8 or previous.get("family") != "library" or previous.get("callee") != PREPARE_ACTOR \
			or previous.get("status") != "completed" or previous.get("source_arity") != 3 \
			or previous.get("pc") != call_pc or previous.get("scene") != scene \
			or previous.get("epoch") != context.epoch or previous.get("visit_id") != context.visit_id \
			or authored_following.branch.origin.pc != branch_pc:
		return {}
	var source: PackedByteArray = routes.source_bytes(scene, context.source_sha256)
	var maps: Dictionary = routes.source_relocations(scene, context.source_sha256)
	if maps.is_empty() or not _verified_head(step, context, source, branch, dispatch) \
			or not Operands._row(source, rows[0], pc) or not Operands._row(source, rows[1], pc + 8) \
			or not Operands._library_call(source, maps, call_pc, PREPARE_ACTOR) \
			or rows[0].words[1] != 12 or not rows[0].relocs.is_empty() or maps.has(pc + 4):
		return {}
	var compare := _read_comparison(source, maps, pc, rows[1], rows[2], context.source_sha256)
	# Only this comparison may refer to the immediate consumed by the following JZ.
	if compare.is_empty() or not routes.source_module_reference_is_unique(
			scene, context.source_sha256, branch_pc + 4, branch_pc - 4):
		return {}
	var destinations := _read_destinations(source, maps, branch, authored_following, context, branch_pc)
	if destinations.is_empty():
		return {}
	var value: int = compare.result
	var case_id := "zero" if value == 0 else "nonzero"
	if dispatch:
		if not _authored_static_guard(branch, source, rows, compare, call_pc, branch_pc, destinations, case_id):
			return {}
	elif not _authored_native_guard(branch, branch_pc, destinations.zero.pc):
		return {}
	return {"operand_steps": [step.id], "branch_step": branch.id, "branch_pc": branch_pc,
		"branch_raw_sha256": authored_following.branch.origin.raw_sha256, "case_id": case_id,
		"source_result": value, "expected_next": destinations[case_id].reference.duplicate(false),
		"clear_previous": true, "signed_operands": compare.signed_operands,
		"discarded_return_sink": compare.return_sink, "comparison_target_pc": branch_pc + 4}


static func _verified_head(step: Dictionary, context: Dictionary, source: PackedByteArray,
		branch: Dictionary, dispatch: bool) -> bool:
	var pc: int = context.pc
	if dispatch:
		var refs: Array = step.get("candidates", [])
		var range_stamp: Dictionary = step.get("args", {}).get("raw_range", {})
		return refs.size() == 1 and _reference(refs[0], context.scene, branch.id) \
			and range_stamp.get("start_pc") == pc and range_stamp.get("end_pc") == pc + 32 \
			and range_stamp.get("sha256") == context.raw_sha256 \
			and Routes.code_sha(source, pc, pc + 32) == context.raw_sha256
	var event: Dictionary = step.get("args", {}).get("source_event", {})
	return event.get("scene") == context.scene and event.get("source_sha256") == context.source_sha256 \
		and event.get("start_pc") == pc and event.get("end_pc") == pc + 32 \
		and Routes.code_sha(source, pc, pc + 8) == context.raw_sha256


static func _read_comparison(source: PackedByteArray, maps: Dictionary, pc: int,
		store: Dictionary, cmp: Dictionary, source_sha: String) -> Dictionary:
	var store_relocs: Array = store.relocs
	if store_relocs.size() != 1 or not store_relocs[0] is Dictionary:
		return {}
	var sink: Variant = store_relocs[0].get("value")
	if not Operands._u32(sink) or not _module_ref(store, maps, 1, int(sink)) \
			or int(sink) not in Operands.WRITE_ONLY_LOCAL.get(source_sha, []):
		return {}
	var compare_pc := pc + 16
	var condition_pc := pc + 36
	var words: Variant = cmp.get("words")
	if cmp.get("pc") != compare_pc or cmp.get("end_pc") != pc + 32 \
			or not words is Array or words.size() != 4 \
			or Routes.code_sha(source, compare_pc, pc + 32) != cmp.get("raw_sha256") \
			or maps.has(compare_pc + 4) or maps.has(compare_pc + 8) or maps.has(condition_pc):
		return {}
	var physical := Routes.code_start(source) + compare_pc
	for index: int in range(4):
		if not Operands._u32(words[index]) or words[index] != source.decode_u32(physical + index * 4):
			return {}
	if words[0] != 44 or not _module_ref(cmp, maps, 3, condition_pc):
		return {}
	var lhs := Operands._signed_word(int(words[1]))
	var rhs := Operands._signed_word(int(words[2]))
	if lhs not in [-1, 0, 1, 2] or rhs != 0:
		return {}
	return {"result": int(lhs >= rhs), "raw_operands": [int(words[1]), int(words[2])],
		"signed_operands": [lhs, rhs], "return_sink": int(sink)}


static func _module_ref(row: Dictionary, maps: Dictionary, at: int, target: int) -> bool:
	var relocs: Variant = row.get("relocs")
	if not relocs is Array or relocs.size() != 1 or not relocs[0] is Dictionary:
		return false
	var ref: Dictionary = relocs[0]
	var offset: int = int(row.pc) + at * 4
	return ref.get("type") == "module" and ref.get("table") == 4 and ref.get("value") == target \
		and ref.get("operand_pc") == offset and ref.get("operand_word_index") == at \
		and ref.get("raw_word") == row.words[at] and maps.get(offset) == [4, target]


static func _read_destinations(source: PackedByteArray, maps: Dictionary, branch: Dictionary,
		following: Dictionary, context: Dictionary, pc: int) -> Dictionary:
	var cases: Variant = branch.get("cases")
	var origin: Dictionary = following.branch.origin
	var jump_map: Array = maps.get(pc + 8, [])
	if not cases is Array or cases.size() != 2 or jump_map.size() != 2 or jump_map[0] != 4 \
			or Routes.code_sha(source, pc, pc + 12) != origin.raw_sha256:
		return {}
	var physical := Routes.code_start(source) + pc
	if source.decode_u32(physical) != 30 or source.decode_u32(physical + 4) != 0 or jump_map[1] == pc + 12:
		return {}
	var expected := {"zero":jump_map[1], "nonzero":pc + 12}
	var checked := {}
	for entry: Variant in cases:
		if not entry is Dictionary or not expected.has(entry.get("id")) or checked.has(entry.id):
			return {}
		var name: String = entry.id
		var next := _following(following, name, context)
		if next.is_empty() or not _reference(entry.get("target"), context.scene, next.id) \
				or following[name].origin.pc != expected[name] \
				or not _origin_bytes(next, following[name].origin, source):
			return {}
		checked[name] = {"reference":entry.target, "pc":expected[name]}
	return checked


static func _authored_static_guard(branch: Dictionary, source: PackedByteArray, rows: Array,
		cmp: Dictionary, call_pc: int, pc: int, destinations: Dictionary, selected: String) -> bool:
	var guard: Dictionary = branch.get("args", {}).get("source_guard", {})
	var window: Dictionary = guard.get("source_window", {})
	var native_sha := Routes.code_sha(source, pc, pc + 12)
	return guard.get("kind") == "static_signed_ge" and guard.get("grade") == "source_original_control_exact" \
		and guard.get("query_pc") == call_pc and guard.get("no_relocation_to_input_operands") == true \
		and guard.get("comparison_result") == bool(cmp.result) \
		and _operand_pair(guard.get("raw_operands"), cmp.raw_operands) \
		and _operand_pair(guard.get("signed_operands"), cmp.signed_operands) \
		and guard.get("jump_if_zero_pc") == destinations.zero.pc and guard.get("fallthrough_pc") == destinations.nonzero.pc \
		and guard.get("selected_continuation_pc") == destinations[selected].pc \
		and Operands._site(source, guard.get("guard_site"), pc, 12, native_sha) \
		and Operands._site(source, guard.get("query_site"), call_pc, 8, Routes.code_sha(source, call_pc, call_pc + 8)) \
		and Operands._site(source, guard.get("discard_site"), pc - 24, 8, rows[1].raw_sha256) \
		and Operands._site(source, guard.get("compare_site"), pc - 16, 16, rows[2].raw_sha256) \
		and window.get("coordinate") == "SOB_CODE" and window.get("start") == call_pc \
		and window.get("end") == pc and window.get("sha256") == Routes.code_sha(source, call_pc, pc)


static func _authored_native_guard(branch: Dictionary, pc: int, jump_pc: int) -> bool:
	var args: Dictionary = branch.get("args", {})
	var event: Dictionary = args.get("source_event", {})
	var control: Dictionary = event.get("control", {})
	return event.get("kind") == "source_control" and event.get("opcode") == 30 and event.get("pc") == pc \
		and control.get("kind") == "conditional_jump_raw" and control.get("condition_word") == 0 \
		and args.get("condition_word") == 0 and control.get("target_pc") == jump_pc \
		and control.get("fallthrough_pc") == pc + 12


static func _following(authored: Dictionary, name: String, context: Dictionary) -> Dictionary:
	var entry: Variant = authored.get(name)
	if not entry is Dictionary or not entry.get("step") is Dictionary or not entry.get("origin") is Dictionary:
		return {}
	var step: Dictionary = entry.step
	var origin: Dictionary = step.get("origin", {})
	var site := _source_site(step)
	if origin.get("scene") != context.scene or origin.get("source") != "Prelude" \
			or origin.get("source_sha256") != context.source_sha256 or not step.get("id") is String \
			or _pc(site) != entry.origin.get("pc") or _sha(site) != entry.origin.get("raw_sha256"):
		return {}
	return step


static func _origin_bytes(step: Dictionary, origin: Dictionary, source: PackedByteArray) -> bool:
	var site := _source_site(step)
	var end: Variant = site.get("end_pc", site.get("end"))
	return Operands._u32(end) and origin.raw_sha256 == Routes.code_sha(source, int(origin.pc), int(end))


static func _source_site(step: Dictionary) -> Dictionary:
	var origin: Dictionary = step.get("origin", {})
	return step.get("args", {}).get("source_event", {}).get("source_site", origin.get("site", origin))


static func _pc(site: Dictionary) -> Variant:
	return site.get("pc", site.get("offset", -1))


static func _sha(site: Dictionary) -> Variant:
	return site.get("sha256", site.get("raw_sha256", ""))


static func _reference(value: Variant, scene: String, id: String) -> bool:
	return value is Dictionary and value.get("source") == "Prelude" and value.get("scene") == scene and value.get("step") == id


static func _operand_pair(value: Variant, expected: Array) -> bool:
	return value is Array and value.size() == 2 and value[0] == expected[0] and value[1] == expected[1]
