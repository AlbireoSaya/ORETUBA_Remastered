extends RefCounted
## Preserve H484, the original result helper, and named transfer in one chapter visit.

const Choices := preload("res://formal/prelude_long_choices.gd")
const NamedTail := preload("res://formal/prelude_chapter_named_tail.gd")
var _choices := Choices.new()
var _menu_context := {}


func configure(root: String, routes) -> bool:
	_menu_context.clear()
	return _choices.configure(root, routes)


func new_game_flags(flags: Dictionary) -> Dictionary:
	return _choices.original_history_defaults(flags)


func clear() -> void:
	_menu_context.clear()
	_choices.clear()


func intercept(host, step: Dictionary, context: Dictionary) -> String:
	var setup: bool = step.get("resolver") == "prelude.source_operand_block" \
		or step.get("command") == "prelude.source_raw_state_block"
	if (_menu_context.is_empty() and not setup and step.kind != "choice"
			and step.get("resolver") != "prelude.source_choice_offer"):
		return ""
	var frame: Dictionary = host._frames.back()
	var live: bool = host._shell._live(step, context, "reached")
	if not live:
		return ""
	var routes = host._chapter_routes
	if setup and _menu_context.is_empty():
		var next: Dictionary = host._original_tail_next(step, context)
		var target: Dictionary = next.get("target", {})
		if not target.is_empty():
			var record: Dictionary = host._shell.steps.get(target.step, {})
			var planned := _choices.before_menu(step, context, frame, routes, record, next.get("origin", {}))
			if not planned.is_empty():
				if not host._advance(context, {"target": target} if step.kind == "dispatch" else {}) or host._cursor != target:
					return _consumed(host, false, context)
				host._record("chapter_choice_operands", context.scene, int(context.pc), planned)
				return "continue"
	var offer := _choices.offer_transition(step, context, frame, routes)
	if not offer.is_empty():
		return _consumed(host, host._advance(context, {"target": offer.target}), context)
	if step.kind == "choice":
		var plan := _choices.open_menu(step, context, frame, host._flags, routes)
		if plan.is_empty():
			return ""
		_bind_menu(host, context, plan, "chapter_choice_open")
		if plan.mode == "history":
			var selected: Dictionary = host._shell.store.next_reference(host._shell.document, step.id, plan.route.option_id)
			return _consumed(host, _select(host, context, plan.route, selected), context)
		host.source_state_changed.emit(plan.event)
		return "waiting"
	if _menu_context.is_empty():
		return ""
	if step.get("resolver") == "prelude.source_choice_helper":
		var reply := _choices.helper_projection(step, context, frame, host._flags)
		return _consumed(host, _commit_helper(host, step, context, reply), context)
	var phase := _choices.phase(step, context, frame, host._flags)
	if phase.is_empty():
		return _consumed(host, false, context)
	host._record("chapter_choice_phase", context.scene, int(context.pc), phase)
	match phase.kind:
		"named_handoff":
			var selected := _choices.committed_handoff_row(context, frame, phase)
			return _consumed(host, selected >= 0 and host._named_chapter_handoff(step, context, selected), context)
		"original_early_return":
			# Only a separately proven original menu command can reach this.
			return _consumed(host, false, context)
	var fields := {}
	if context.scene == "03_03i.sob" and context.pc == 38928:
		var next: Dictionary = host._original_tail_next(step, context)
		var custody := NamedTail.choice_j1_prefix(host._chapter_routes, step, context, frame, phase, next.get("origin", {}))
		if custody.is_empty() or not host._original_named_progress.is_empty() or not host._advance(context) or host._cursor != next.get("target"):
			return _consumed(host, false, context)
		_apply(host, phase.writes)
		host._original_named_progress = custody
		return "continue"
	if NamedTail.base_at(context.scene, int(context.pc)) >= 0:
		if not host._consume_original_named_prefix(step, context):
			return "blocked"
		_apply(host, phase.get("writes", {}))
		return "continue"
	if phase.kind in ["named_prepare", "caller_state_write"]:
		if not host._chapter_handoff_control(step, context):
			return "blocked"
	if phase.has("case_id"):
		fields = {"case_id": phase.case_id, "source_result": phase.source_result}
	if not _advance_pc(host, step, context, int(phase.next_pc), fields):
		return _consumed(host, false, context)
	_apply(host, phase.get("writes", {}))
	return "continue"


func reached_context(host) -> Dictionary:
	if (host._frames.size() != 2 or _menu_context.is_empty() or _menu_context != host._held_context
			or not _choices.reached_live(_menu_context, host._frames.back())):
		return {}
	var step: Dictionary = host._shell.steps.get(_menu_context.step, {})
	return _menu_context.duplicate(true) if host._shell._live(step, _menu_context, "reached") else {}


func reached_prepare_pc(frame: Dictionary) -> int:
	return _choices.reached_prepare_pc(_menu_context, frame)


func prepare_reached_menu(step: Dictionary, context: Dictionary, frame: Dictionary,
		flags: Dictionary, routes) -> Dictionary:
	var plan := _choices.open_menu(step, context, frame, flags, routes)
	return plan if plan.get("mode") == "live" else {}


func publish_reached_menu(host, context: Dictionary, plan: Dictionary) -> void:
	_bind_menu(host, context, plan, "chapter_choice_reopened")
	host.source_state_changed.emit(plan.event)


func _bind_menu(host, context: Dictionary, plan: Dictionary, trace_kind: String) -> void:
	_menu_context = context.duplicate(true)
	_apply(host, plan.writes)
	host._record(trace_kind, context.scene, int(context.pc), {"mode": plan.mode, "writes": plan.writes})


func choose(host, operation_id: String, option_id: String) -> bool:
	if _menu_context.is_empty() or host._paused or not host._active or host._frames.size() != 2:
		return false
	var reply := _choices.choose(operation_id, option_id, _menu_context, host._frames.back())
	if reply.is_empty():
		return false
	host._record("chapter_choice_input", _menu_context.scene, int(_menu_context.pc), {"option_id": option_id})
	return _consumed(host, _select(host, _menu_context, reply.route, reply.target), _menu_context) == "continue"


func _select(host, context: Dictionary, route: Dictionary, target: Dictionary) -> bool:
	if target.get("source") != "Prelude" or target.get("scene") != context.scene:
		return false
	if not host._advance(context, route) or host._cursor != target:
		return false
	var step: Dictionary = host._shell.steps.get(target.step, {})
	if step.get("command") != "prelude.source_choice_commit":
		return not step.is_empty()
	# These two projection nodes encode the result helper without independent SOB
	# instructions. Recheck their actual store links before committing at H484.
	var reply := _choices.helper_projection(step, context, host._frames.back(), host._flags)
	if reply.is_empty():
		return false
	var jump: Dictionary = host._shell.store.next_reference(host._shell.document, step.id)
	if (jump.get("source") != "Prelude" or jump.get("scene") != context.scene
			or jump.get("step") != reply.get("projection_jump_id")
			or host._shell.steps.get(jump.step, {}).get("kind") != "jump"
			or host._shell.store.next_reference(host._shell.document, jump.step) != reply.get("gate_ref")):
		return false
	host._cursor = reply.gate_ref
	_apply(host, reply.writes)
	host._record("chapter_choice_commit", context.scene, int(reply.original_helper_pc), reply)
	return true


func _commit_helper(host, step: Dictionary, context: Dictionary, reply: Dictionary) -> bool:
	if reply.is_empty() or not _advance_pc(host, step, context, int(reply.next_pc)):
		return false
	_apply(host, reply.writes)
	host._record("chapter_choice_commit", context.scene, int(reply.original_helper_pc), reply)
	return true


func _advance_pc(host, step: Dictionary, context: Dictionary, next_pc: int, fields := {}) -> bool:
	var target: Dictionary
	if step.kind == "dispatch":
		var candidates: Array = step.get("candidates", [])
		if candidates.size() != 1:
			return false
		target = candidates[0]
		fields = {"target": target}
	else:
		target = host._shell.store.next_reference(host._shell.document, step.id, fields.get("case_id", ""))
	if target.get("source") != "Prelude" or target.get("scene") != context.scene:
		return false
	var next: Dictionary = host._shell.steps.get(target.step, {})
	return (not next.is_empty() and host._shell._origin(next).get("pc") == next_pc
		and host._advance(context, fields) and host._cursor == target)


func _apply(host, writes: Dictionary) -> void:
	for key: String in writes:
		host._flags[key] = writes[key]


func _consumed(host, ok: bool, context: Dictionary) -> String:
	if not ok:
		host._hold(context.scene, int(context.pc), "前奏诗未收到完整的同场原选择结果。")
	return "continue" if ok else "blocked"
