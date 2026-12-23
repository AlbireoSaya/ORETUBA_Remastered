extends RefCounted

const Routes := preload("res://formal/prelude_chapter_routes.gd")
const SixGate := preload("res://formal/prelude_six_chapter_gate.gd")


static func plan(step: Dictionary, context: Dictionary, next: Dictionary, wait: Dictionary,
		frame: Dictionary, routes, next_origin: Dictionary) -> Dictionary:
	if not Routes.owns_chapter(frame, context) or next.is_empty():
		return {}
	var args: Dictionary = step.get("args", {})
	var rows: Array = []
	if step.get("resolver") == "prelude.source_operand_block":
		rows = args.get("raw_instructions", [])
	elif step.get("command") == "prelude.source_raw_state_block":
		var event: Variant = args.get("source_event")
		if event is Dictionary and event.get("kind") == "source_raw_state_block":
			rows = event.get("raw_instruction_rows", [])
	if rows.size() != 2:
		return {}
	var start: int = int(context.pc)
	var end: int = int(rows[1].end_pc)
	var source: PackedByteArray = routes.source_bytes(context.scene, context.source_sha256)
	if rows[0].pc != start or rows[0].end_pc != rows[1].pc or end != next_origin.get("pc") \
			or not _same_source_words(source, rows[0]) or not _same_source_words(source, rows[1]):
		return {}
	var expected := Routes.code_sha(source, start, end if step.kind == "dispatch" else int(rows[0].end_pc))
	if expected != context.raw_sha256:
		return {}
	if rows[0].opcode == 40 and rows[1].opcode == 8:
		return _print_projection(rows, source, next, context, next_origin)
	if rows[0].opcode != 12 or not _single_literal(rows[0], 4) \
			or wait.get("scene") != context.scene or wait.get("epoch") != context.epoch \
			or wait.get("visit_id") != context.visit_id or wait.get("result") not in [0, 1]:
		return {}
	if (rows[1].opcode == 8 and next.get("resolver") == "prelude.source_wait"
			and next_origin.get("pc") == wait.get("wait_pc")):
		var contract: Dictionary = next.get("args", {}).get("wait_contract", {})
		var input_arg: Variant = contract.get("wait_argument")
		var pin: Dictionary = contract.get("wait_argument_pin", {})
		if ((input_arg == 0 or input_arg == 1) and _single_literal(rows[1], int(input_arg))
				and pin.get("producer_pc") == rows[1].pc and pin.get("raw_u32") == input_arg
				and pin.get("value") == input_arg and contract.get("display_source_pc") == wait.get("display_pc")
				and contract.get("source_wait", {}).get("sha256") == next_origin.get("raw_sha256")
				and wait.get("wait_sha256") == next_origin.get("raw_sha256")):
			return {"owner": "confirmed_H455_argument_cleanup", "expected_next": next.id,
				"source_wait_pc": wait.wait_pc, "source_wait_argument": int(input_arg)}
	if rows[1].opcode == 3 and next.get("resolver") == "prelude.native_wait_result" \
			and SixGate.wait_origin(next).get("pc") == wait.get("wait_pc") \
			and _module_target(rows[1], 1, int(next_origin.pc) + 4):
		return {"owner": "original_wait_result_transfer", "expected_next": next.id,
			"source_wait_pc": wait.wait_pc, "source_result": wait.result}
	return {}


static func _print_projection(rows: Array, source: PackedByteArray, next: Dictionary,
		context: Dictionary, next_origin: Dictionary) -> Dictionary:
	var body := SixGate.body(next)
	var at: int = int(next_origin.pc)
	if next.kind != "line" or body.is_empty() or body.pc != at \
			or body.text.get("source_sha256") != context.source_sha256 or body.text.get("scene") != context.scene:
		return {}
	var text: Dictionary = body.text
	var display: Dictionary = text.get("display", {})
	if display.get("end_pc") != at + 16 or display.get("sha256") != next_origin.get("raw_sha256") \
			or Routes.code_sha(source, at, at + 16) != display.sha256 \
			or rows[0].words.size() != 3 or rows[0].words[1] != 0 or not _module_target(rows[0], 2, at + 8) \
			or rows[1].words.size() != 2 \
			or text.get("operand_pc") != int(rows[1].pc) + 4:
		return {}
	var relocation: Dictionary = text.get("source_relocation", {})
	if relocation.is_empty() or rows[1].words[1] != relocation.get("raw_word") \
			or text.get("raw_pointer") != relocation.get("value") \
			or not _module_target(rows[1], 1, int(relocation.get("value", -1))):
		return {}
	var start := Routes.code_start(source) + int(relocation.value)
	var payload := String(text.get("original_payload_hex", "")).hex_decode()
	var header := String(text.get("source_header_hex", "")).hex_decode()
	var last := start + payload.size()
	if start < Routes.code_start(source) or last > source.size() or payload.is_empty() \
			or Routes.digest(payload) != text.get("original_payload_sha256") \
			or source.slice(start, start + header.size()) != header \
			or source.slice(start, last) != payload:
		return {}
	return {"owner": "projected_H455_display_operands", "expected_next": next.id, "display_pc": at,
		"operand_pc": text.operand_pc, "display_patch_operand_pc": at + 8, "payload_sha256": text.original_payload_sha256}


static func _same_source_words(source: PackedByteArray, row: Dictionary) -> bool:
	var begin: int = int(row.pc)
	var end: int = int(row.end_pc)
	if Routes.code_sha(source, begin, end) != row.raw_sha256 or row.words.size() * 4 != end - begin:
		return false
	var base := Routes.code_start(source)
	for index: int in range(row.words.size()):
		if source.decode_u32(base + begin + index * 4) != int(row.words[index]):
			return false
	return true


static func _module_target(row: Dictionary, index: int, target: int) -> bool:
	if row.relocs.size() != 1 or target < 0:
		return false
	var relocation: Dictionary = row.relocs[0]
	return relocation.type == "module" and relocation.operand_word_index == index and relocation.value == target


static func _single_literal(row: Dictionary, value: int) -> bool:
	return row.words.size() == 2 and row.words[1] == value and row.relocs.is_empty()
