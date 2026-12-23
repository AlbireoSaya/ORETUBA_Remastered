extends RefCounted
const ScriptTextFormat := preload("res://formal/script_text_format.gd")
## The two long-chapter H455 displays that have no +12268 of their own.

const Routes = preload("res://formal/prelude_chapter_routes.gd")
const Text = preload("res://formal/prelude_chapter_text_operands.gd")
const Operands = preload("res://formal/prelude_chapter_state_operands.gd")
const SixGate = preload("res://formal/prelude_six_chapter_gate.gd")

const Windows := {
	"02_03e.sob": {"display": 23736, "next": 23792, "next_display": 23836, "wait": 23868,
		"sha256": "36d28ede68032ab9a2fa88f6573de8963f866b7eb2331a916fb1cbdd8ad21909"},
	"03_02b.sob": {"display": 60768, "next": 60812, "next_display": 60812, "wait": 60844,
		"sha256": "fac2b478429cbd1ef428c24f4c7e8f2042aab271ee5cfbf6616ee5ce7275f62c"},
}
const StageCall := 108056


static func handles(step: Dictionary) -> bool:
	return ((step.get("kind") == "dispatch" and step.get("resolver") == "prelude.source_display_no_wait")
		or (step.get("kind") == "action" and step.get("command") == "prelude.source_display_without_wait"))


static func _body(step: Dictionary) -> Dictionary:
	var args: Dictionary = step.get("args", {})
	if step.get("kind") == "dispatch":
		return args.get("source_display", {}).get("prelude_source", {})
	return args.get("source_event", {})


static func _text(step: Dictionary, scene: String, row: Dictionary) -> Dictionary:
	var event := _body(step)
	var text: Dictionary = event.get("text", {})
	var tr: Dictionary = text.get("translation", {})
	var pc: int = row.display
	if (not handles(step) or step.get("id") != _id(scene, pc) or event.get("kind") != "line"
			or event.get("pc") != pc or text.get("must_not_insert_manual_wait") != true
			or text.get("wait_policy") != "display_without_wait_then_source_events"
			or text.has("wait") or text.get("source_voice_exact") != "" or text.get("scene") != scene
			or tr.get("voice") != "" or not tr.get("cn") is String or tr.cn.is_empty()
			or not tr.get("speaker") is String):
		return {}
	var args: Dictionary = step.get("args", {})
	if scene == "02_03e.sob":
		var authored: Dictionary = args.get("source_display", {})
		if step.kind != "dispatch" or authored.get("text") != tr.cn or authored.get("speaker") != tr.speaker:
			return {}
	elif step.kind != "action" or args.get("native_line_id") != step.id + ":native-line":
		return {}
	return {"text": tr.cn, "speaker": tr.speaker}


static func _id(scene: String, pc: int) -> String:
	return ("pc:" if scene == "02_03e.sob" else "prelude:%s:pc:" % scene) + str(pc)


static func prepare(step: Dictionary, context: Dictionary, next: Dictionary, next_origin: Dictionary,
		frame: Dictionary, routes) -> Dictionary:
	var row: Dictionary = Windows.get(context.get("scene"), {})
	if (row.is_empty() or not Operands._owner(context, frame) or step.get("id") != context.get("step")
			or context.get("pc") != int(row.display) - 20 or next_origin.get("pc") != row.display
			or _text(next, context.scene, row).is_empty()):
		return {}
	var source: PackedByteArray = routes.source_bytes(context.scene, context.source_sha256)
	if Routes.code_sha(source, int(row.display) - 20, int(row.wait) + 8) != row.sha256:
		return {}
	# The formal wrapper stays dispatch/action. Reuse the H455 operand and payload verifier.
	var print_line := {"id": next.id, "kind": "line", "prelude_source": _body(next)}
	return Text.plan(step, context, print_line, {}, frame, routes, next_origin)


static func cleanup_plan(step: Dictionary, context: Dictionary, next: Dictionary,
		next_origin: Dictionary, waited: Dictionary, frame: Dictionary, routes) -> Dictionary:
	var row: Dictionary = Windows.get(context.get("scene"), {})
	if (row.is_empty() or not Operands._owner(context, frame) or step.get("id") != context.get("step")
			or context.get("pc") != int(row.display) + 16 or next_origin.get("pc") != row.next
			or next.get("id") != _id(context.scene, int(row.next))
			or waited.get("id") != _id(context.scene, int(row.next_display)) or waited.get("kind") != "line"):
		return {}
	var source: PackedByteArray = routes.source_bytes(context.scene, context.source_sha256)
	if Routes.code_sha(source, int(row.display) - 20, int(row.wait) + 8) != row.sha256:
		return {}
	var body := SixGate.body(waited)
	var wait: Dictionary = body.get("text", {}).get("wait", {})
	if wait.get("pc") != row.wait or wait.get("sha256") != Routes.code_sha(source, int(row.wait), int(row.wait) + 8):
		return {}
	var rows: Array = Operands._raw_rows(step)
	if rows.size() != (5 if context.scene == "02_03e.sob" else 3):
		return {}
	var raw_pc: int = int(context.pc)
	for instruction: Dictionary in rows:
		if instruction.get("pc") != raw_pc or not Text._same_source_words(source, instruction):
			return {}
		raw_pc = int(instruction.end_pc)
	if (raw_pc != row.next or rows[0].opcode != 12 or not Text._single_literal(rows[0], 4)
			or Routes.code_sha(source, int(context.pc), raw_pc if step.kind == "dispatch" else int(rows[0].end_pc)) != context.raw_sha256):
		return {}
	var proof := {"owner": "original_unwaited_H455_argument_cleanup", "cleanup_bytes": 4,
		"source_print_pc": row.display, "next_pc": raw_pc, "next_display_pc": row.next_display,
		"next_wait_pc": row.wait}
	if context.scene == "03_02b.sob":
		if rows[1].opcode != 40 or rows[2].opcode != 8:
			return {}
		var print_plan := Text._print_projection(rows.slice(1), source, next, context, next_origin)
		return {} if print_plan.is_empty() else print_plan.merged(proof, true)
	var event: Dictionary = next.get("args", {}).get("source_event", {})
	var callee: Dictionary = event.get("callee", {})
	var maps: Dictionary = routes.source_relocations(context.scene, context.source_sha256)
	if (event.get("kind") != "source_call" or callee.get("family") != "library" or callee.get("value") != StageCall
			or not Operands._library_call(source, maps, raw_pc, StageCall)
			or not Operands._site(source, event.get("source_site"), raw_pc, 8, next_origin.get("raw_sha256", ""))
			or Operands.source_call_arity(event) != 4):
		return {}
	var arguments: Array = event.push_order
	for index in arguments.size():
		var instruction: Dictionary = rows[index + 1]
		var arg: Dictionary = arguments[index]
		if (instruction.opcode != 8 or arg.get("producer_pc") != instruction.pc
				or arg.get("raw_u32") != instruction.words[1] or arg.get("dynamic_source_patch") != null
				or arg != event.stack_top_first[arguments.size() - 1 - index]
				or Operands._literal_parameter(source, maps, instruction, arg).is_empty()):
			return {}
	proof["callee"] = StageCall
	return proof


static func _successor(shell, step: Dictionary) -> Dictionary:
	if step.kind == "dispatch":
		var candidates: Array = step.get("candidates", [])
		return candidates[0] if candidates.size() == 1 else {}
	return shell.store.next_reference(shell.document, step.id)


static func _owned(host, context: Dictionary, step: Dictionary, generation: int) -> bool:
	return (is_instance_valid(host) and host._active and host._generation == generation and not host._frames.is_empty()
		and host._held_context == context and host._page.is_empty() and is_instance_valid(host._dialogue)
		and Operands._owner(context, host._frames.back()) and host._shell._live(step, context, "reached"))


static func play(host, step: Dictionary, context: Dictionary, generation: int) -> bool:
	var row: Dictionary = Windows.get(context.get("scene"), {})
	var caption := _text(step, context.scene, row) if not row.is_empty() else {}
	if caption.is_empty() or not _owned(host, context, step, generation) or host._paused:
		return false
	var source: PackedByteArray = host._chapter_routes.source_bytes(context.scene, context.source_sha256)
	if (context.get("pc") != row.display or Routes.code_sha(source, int(row.display) - 20, int(row.wait) + 8) != row.sha256
			or Routes.code_sha(source, int(row.display), int(row.display) + 16) != context.get("raw_sha256")):
		return false
	var cleanup_ref := _successor(host._shell, step)
	if cleanup_ref.get("source") != "Prelude" or cleanup_ref.get("scene") != context.scene:
		return false
	var cleanup: Dictionary = host._shell.steps.get(cleanup_ref.get("step"), {})
	if cleanup.is_empty() or cleanup.id != _id(context.scene, int(row.display) + 16):
		return false
	var next_ref := _successor(host._shell, cleanup)
	if next_ref.get("source") != "Prelude" or next_ref.get("scene") != context.scene:
		return false
	var next: Dictionary = host._shell.steps.get(next_ref.get("step"), {})
	var waited: Dictionary = host._shell.steps.get(_id(context.scene, int(row.next_display)), {})
	if next.is_empty() or waited.is_empty():
		return false
	var flow_ref: Dictionary = host._cursor.duplicate(true)
	host._flags["99"] = 1
	host._dialogue.modulate.a = 1.0
	host._dialogue.show()
	caption = host._translated_page(context.scene, caption.merged({"id": step.id}, true))
	if caption.is_empty():
		return false
	var shown := ScriptTextFormat.visible_text("Prelude", caption.text, caption.speaker, "Prelude:" + context.scene, step.id)
	host._message.text = shown
	host.source_state_changed.emit({"kind": "line", "source": "Prelude", "scene": context.scene, "step": step.id,
		"epoch": context.epoch, "visit_id": context.visit_id, "reference": flow_ref.duplicate(true),
		"prelude_no_wait": true, "prelude_print_operation": context.operation_id, "line": caption.duplicate(true)})
	if not _owned(host, context, step, generation):
		return false
	host._message.visible_characters = -1
	host._record("print_without_wait", context.scene, int(row.display), {"native": 455,
		"next_raw_pc": int(row.display) + 16, "next_display_pc": row.next_display,
		"next_wait_pc": row.wait, "operation_id": context.operation_id})
	# Deliver one complete render between the two source displays even if no stage task yields.
	var tree: SceneTree = host.get_tree()
	await tree.process_frame
	await tree.process_frame
	while _owned(host, context, step, generation) and host._paused:
		await tree.process_frame
	if (not _owned(host, context, step, generation) or host._message.text != shown
			or not host._dialogue.is_visible_in_tree() or host._message.visible_characters != -1):
		return false
	if not host._advance(context, {"target": cleanup_ref} if step.kind == "dispatch" else {}):
		return false
	if host._cursor != cleanup_ref:
		return false
	var cleanup_context: Dictionary = host._make_context(cleanup)
	host._held_context = cleanup_context
	if not _owned(host, cleanup_context, cleanup, generation):
		return false
	var proof := cleanup_plan(cleanup, cleanup_context, next, host._shell._origin(next),
		waited, host._frames.back(), host._chapter_routes)
	if proof.is_empty() or not host._advance(cleanup_context, {"target": next_ref} if cleanup.kind == "dispatch" else {}):
		return false
	host._record("original_chapter_operands", context.scene, int(cleanup_context.pc), proof)
	if host._cursor != next_ref:
		return false
	host.flow_line_read.emit(flow_ref, caption.merged({"epoch": context.epoch, "visit_id": context.visit_id}), {})
	return true
