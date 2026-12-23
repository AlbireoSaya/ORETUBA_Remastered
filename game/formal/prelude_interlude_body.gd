extends RefCounted
## Uses the registered scene and stage for four fixed, original wrapper children.
const ChapterRoutes := preload("res://formal/prelude_chapter_routes.gd")
const STAFF := "staff.sob"
const STAFF_SHA := "8ec36da7dc95796090582331e999b8e87e5e8b2184c767b9ebcb29e062146dda"
const STAFF_GALLERY := {460:13,676:19,892:24,1108:34,1324:42,1540:52}
var _bytes := PackedByteArray()
var _scene := ""
var _completed_calls := {}


func bind(scene: String, bytes: PackedByteArray, document: Dictionary) -> bool:
	reset()
	if scene not in ["buru02.sob", "buru03.sob", "buru04.sob", STAFF] or bytes.is_empty() \
			or document.get("entry") != ("pc:0" if scene == STAFF else "prelude:%s:call:8" % scene) \
			or (scene == STAFF and ChapterRoutes.digest(bytes) != STAFF_SHA):
		return false
	_scene = scene
	_bytes = bytes
	return true


func reset() -> void:
	_scene = ""
	_bytes.clear()
	_completed_calls.clear()


func source_write(event: Dictionary, context: Dictionary, plan: Dictionary, terminal_open: bool) -> bool:
	var site: Dictionary = event.get("source_site", {})
	var flag: Variant = event.get("flag")
	var word: Variant = event.get("raw_value_u32")
	var pc := int(context.pc)
	if _scene != context.scene or event.get("kind") != "source_global_write" \
			or event.get("semantic_admission") != "direct_source_write" or event.get("value_relocation") != null \
			or not _word(flag) or not _word(word) or site.get("pc") != pc or site.get("end_pc") != pc + 12 \
			or site.get("sha256") != context.raw_sha256 or not _site(site) \
			or _u32(pc) != 31 or _u32(pc+4) != word:
		return false
	var source_flag := int(flag)
	var value := int(word)
	if source_flag == plan.flag:
		return terminal_open and pc == plan.marker_pc and value == 1
	if source_flag in [93,134]:
		return true
	if _scene != STAFF:
		return false
	if source_flag == 84:
		return pc in [4412,6512,8028,8604,9368,10132] and value in [0,1]
	return value == 1 and STAFF_GALLERY.get(pc) == source_flag and _completed_calls.has(pc-24)


func dispatch(host, step: Dictionary, context: Dictionary, generation: int) -> bool:
	if _scene != STAFF or not host._shell._live(step, context, "reached"):
		return false
	var args: Dictionary = step.get("args", {})
	var resolver: String = step.get("resolver", "")
	if resolver == "prelude.source_branch":
		if not _branch(host, step, context):
			host._hold(_scene, context.pc, "前奏诗 STAFF 的原有符号条件缺操作数。")
			return false
		return true
	var allowed: Array = step.get("candidates", [])
	if allowed.size() != 1 or allowed[0].get("scene") != _scene:
		return false
	var expected: Dictionary = allowed[0]
	var ok := false
	match resolver:
		"prelude.source_operand_block":
			ok = _operands(args, context, int(str(expected.step).trim_prefix("pc:")))
			if ok:
				host._record("original_staff_operands", _scene, context.pc, {"next": expected.step})
		"prelude.source_wait":
			ok = _wait(args, context, host._wait_result)
			if ok:
				host._record("raw_wait_dispatched", _scene, context.pc, {"same_input_operation": host._wait_result.owner})
		"prelude.source_global_write":
			var write: Dictionary = args.get("source_event", {})
			if int(context.pc) in [16172, 16760] and write.get("flag") == 134 \
					and host._audio.has_source_event(_scene, context.pc):
				ok = await host._dispatch_audio(write, context)
			else:
				ok = host._interlude_host.write(host, step, context)
		"prelude.source_call":
			ok = await _call(host, step, context)
	if generation != host._generation or not host._active:
		return false
	if not ok:
		if host._trace.is_empty() or host._trace.back().kind != "held":
			host._hold(_scene, context.pc, "前奏诗 STAFF 原操作还缺可执行的设备或同页回执 " + resolver)
		return false
	return host._advance(context, {"target": expected})


func _call(host, step: Dictionary, context: Dictionary) -> bool:
	var event: Dictionary = step.args.get("source_event", {})
	var site: Dictionary = event.get("source_site", {})
	if event.get("kind") != "source_call" or site.get("pc") != context.pc \
			or site.get("sha256") != context.raw_sha256 or not _site(site):
		return false
	var span: Dictionary = event.get("raw_span", {})
	if not span.is_empty() and ChapterRoutes.code_sha(_bytes,int(span.start),int(span.end)) != span.sha256:
		return false
	if host._audio.has_source_event(_scene, context.pc):
		if not await host._dispatch_audio(event, context):
			return false
	elif host._shell.stage_bindings.get(step.id, {}).get("disposition") == "external":
		if not await host._chapter_message_control(step, context):
			return false
	else:
		var result: Dictionary = await host._run_chapter_stage(step, context)
		if result.get("ok") != true:
			host._hold(_scene, context.pc, "前奏诗 STAFF 原舞台未通过 " + str(result.get("reason", "")))
			return false
		host._record("stage_complete", _scene, context.pc, {"result": result})
	_completed_calls[int(context.pc)] = true
	return true


func _branch(host, step: Dictionary, context: Dictionary) -> bool:
	var guard: Dictionary = step.args.get("source_guard", {})
	var compare: Dictionary = guard.get("compare_site", {})
	var window: Dictionary = guard.get("source_window", {})
	var pc := int(context.pc)
	if guard.get("kind") != "static_signed_ge" or guard.get("no_relocation_to_input_operands") != true \
			or guard.get("guard_site", {}).get("pc") != pc or guard.get("guard_site", {}).get("sha256") != context.raw_sha256 \
			or not _site(guard.get("guard_site", {})) or not _site(compare) or not _site(guard.get("query_site", {})) \
			or not _site(guard.get("discard_site", {})) or window.is_empty() \
			or ChapterRoutes.code_sha(_bytes,int(window.start),int(window.end)) != window.sha256:
		return false
	var cmp := int(compare.pc)
	var words: Array = guard.get("raw_operands", [])
	if _u32(cmp) != 44 or _u32(pc) != 30 \
			or words.size() != 2 or words[0] != _u32(cmp+4) or words[1] != _u32(cmp+8):
		return false
	var decision := _signed(_u32(cmp+4)) >= _signed(_u32(cmp+8))
	var target: Variant = guard.get("fallthrough_pc" if decision else "jump_if_zero_pc")
	var result := 1 if decision else 0
	var id := "nonzero" if decision else "zero"
	var approved: Dictionary = host._shell.store.next_reference(host._shell.document, step.id, id)
	if guard.get("comparison_result") != decision or guard.get("selected_continuation_pc") != target \
			or approved.get("scene") != STAFF or approved.get("step") != "pc:%d" % int(target):
		return false
	host._record("original_staff_signed_branch", _scene, pc, {"signed_operands": [_signed(_u32(cmp+4)),_signed(_u32(cmp+8))],
		"source_result": result, "target_pc": target})
	return host._advance(context, {"case_id": id, "source_result": result})


func _operands(args: Dictionary, context: Dictionary, target: int) -> bool:
	var range: Dictionary = args.get("raw_range", {})
	var pc := int(context.pc)
	if range.get("start_pc") != pc or range.get("end_pc") != target \
			or range.get("sha256") != context.raw_sha256 or target <= pc \
			or ChapterRoutes.code_sha(_bytes,pc,target) != context.raw_sha256:
		return false
	var rows: Array = args.get("raw_instructions", [])
	for instruction: Dictionary in rows:
		var end := int(instruction.get("end_pc", -1))
		var opcode := _u32(pc)
		if instruction.get("pc") != pc or instruction.get("opcode") != opcode \
				or not opcode in [3,8,12,40,44] or end <= pc or end > target \
				or ChapterRoutes.code_sha(_bytes,pc,end) != instruction.get("raw_sha256"):
			return false
		var width: int = {3:8,8:8,12:8,40:12,44:16}[opcode]
		if end - pc != width:
			return false
		# Original setup, cleanup and result temporaries. Device operands come
		# from the following source_call, input or signed branch, not this span.
		if opcode in [3,40,44] and not _temporary_target(instruction, opcode):
			return false
		pc = end
	return pc == target


func _temporary_target(instruction: Dictionary, opcode: int) -> bool:
	var word := 1 if opcode == 3 else (2 if opcode == 40 else 3)
	for item: Dictionary in instruction.get("relocs", []):
		if item.get("operand_word_index") == word:
			return item.get("type") == "module"
	return false


func _wait(args: Dictionary, context: Dictionary, observed: Dictionary) -> bool:
	var contract: Dictionary = args.get("wait_contract", {})
	var source: Dictionary = contract.get("source_wait", {})
	return (contract.get("wait_argument") == 0 and contract.get("display_source_pc") == observed.get("display_pc")
		and observed.get("scene") == _scene and observed.get("epoch") == context.epoch
		and observed.get("visit_id") == context.visit_id and observed.get("result") in [0,1]
		and observed.get("wait_pc") == context.pc and observed.get("wait_sha256") == context.raw_sha256
		and source.get("pc") == context.pc and source.get("sha256") == context.raw_sha256
		and _site(source) and _u32(int(context.pc)) == 4 and _u32(int(context.pc)+4) == 12268)


func return_matches(step: Dictionary, context: Dictionary, source: Dictionary, marker: Dictionary,
		input_return: Dictionary) -> bool:
	var pc := int(context.pc)
	var args: Dictionary = step.get("args", {})
	if _scene != context.scene or _u32(pc) != 1 or ChapterRoutes.code_sha(_bytes,pc,pc+4) != context.raw_sha256:
		return false
	if not input_return.is_empty():
		return (marker.is_empty() and input_return.get("result") == 1 and input_return.get("return_pc") == pc
			and input_return.get("scene") == _scene and input_return.get("epoch") == context.epoch
			and input_return.get("visit_id") == context.visit_id
			and (args.get("do_not_write_scene_completion") == true
				or args.get("mode") == "nonzero_wait_early_return"))
	return (pc == source["return"].pc and context.raw_sha256 == source["return"].span_sha256
		and marker.get("kind") == "source_global_write" and marker.get("scene") == _scene
		and marker.get("pc") == source.marker.pc and marker.get("epoch") == context.epoch
		and marker.get("visit_id") == context.visit_id and marker.get("details") == {"flag":int(source.flag),"value":1}
		and (args.get("return_kind") == "normal_source_parent_return" or args.get("mode") == "normal_source_return"))


func _site(site: Dictionary) -> bool:
	var start: Variant = site.get("pc")
	var end: Variant = site.get("end_pc")
	return _word(start) and _word(end) and end > start \
		and ChapterRoutes.code_sha(_bytes,int(start),int(end)) == site.get("sha256")


func _u32(pc: int) -> int:
	var pos := int(_bytes.decode_u32(4)) + 16 + pc
	return _bytes.decode_u32(pos) if pc >= 0 and pos + 4 <= _bytes.size() else -1


func _signed(word: int) -> int:
	return word - 4294967296 if word >= 2147483648 else word


func _word(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value)) and floorf(float(value)) == float(value) \
		and float(value) >= 0.0 and float(value) <= 4294967295.0
