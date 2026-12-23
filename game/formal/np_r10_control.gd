extends RefCounted

const Graph := preload("res://formal/np_r10_graph.gd")
const FRAME_RETURN := "framework/CODE/7140"
const DATE_PATH := "framework/CallEx/date_path"
const DATE_WORKER := "framework/CODE/6828"
const DATE_RESUME := "framework/CODE/6832"
const ROOT_RETURN := "system/root_return"
const CLEANUP := "scrmain/FILE/658"
const WORK_SELECT := "scnrslct._bp/FILE/602"
const WORK_RETURN := "title._bp/FILE/2938"
const RETIRE := "source.hold_or_release_caller_frame"
const PREPARE_PAIR := "audio.prepare_pair"
const ENABLE_PAIR := "audio.enable_prepared_pair"

var _graph: Graph


func _init(graph: Graph) -> void:
	_graph = graph


func boot(state: Dictionary, ctx: Dictionary) -> Dictionary:
	if ctx.get("graph_sha256") != Graph.SHA256 or str(ctx.get("epoch", "")).is_empty() or not ctx.get("stack", []).is_empty():
		return _blocked("明日香篇原入口缺少当前运行世代。")
	var profile: Dictionary = state.get("profile", {})
	var local := {"np_r10_sha256": Graph.SHA256, "epoch": ctx.epoch, "entry_tag": "", "flag.43": 0,
		"flag.1921": 1 if profile.get("np_asuka_flag1921", 0) == 1 else 0,
		"ending.1900": 0, "ending_skip_input_gate": true, "save_permission": false, "load_permission": false}
	return {"kind": "jump", "target": _graph.entry(), "state": _state(state, local)}


func resolve(ref: Dictionary, step: Dictionary, state: Dictionary, ctx: Dictionary) -> Dictionary:
	var node := _bound(ref, step, state, ctx)
	if node.is_empty():
		return _blocked("明日香篇原位或运行世代无法核对。")
	if step.get("kind") == "jump":
		return {"kind": "unhandled"}
	var local := _local(state).duplicate(true)
	var control: Dictionary = node.get("control", {})
	var kind: String = control.get("kind", "step")
	var edges: Dictionary = control.get("edges", {})
	match kind:
		"goto":
			return _jump(step, edges.target, state)
		"branch":
			var predicate: Array = control.get("predicate", {}).get("eq", [])
			if predicate.size() != 2 or not local.has(predicate[0]):
				return _blocked("明日香原分支尚无本次状态。")
			return _jump(step, edges.if_true if local[predicate[0]] == predicate[1] else edges.if_false, state)
		"set_state":
			if control.field == "ending_skip_input_gate":
				return _device(node, state, ctx, "source.rule_dispatch", {"requested_input_gate": control.value})
			return _write(step, node, state, local)
		"copy_state":
			if not local.has(control.source):
				return _blocked("明日香篇换装尚无本次原选择。")
			local[control.destination] = local[control.source]
			return _jump(step, node.next, _state(state, local))
		"call":
			return _call(step, node, state, "call")
		"chapter_call":
			var chapters: Array = state.get("profile", {}).get("np_r10_completed_chapters", [])
			if control.callee in chapters and _settings(ctx, local).get("ask_read_skip") == true:
				local["active_read_choice"] = {"node": node.node, "epoch": ctx.epoch, "visit_id": ctx.visit_id}
				return {"kind": "choice", "prompt": "要跳过已读章节吗？", "state": _state(state, local), "options": [
					_option("np-read-no", "否"), _option("np-read-yes", "是")]}
			return _call(step, node, state, "chapter")
		"return":
			return _return_from(step, node, state, local, ctx)
		"framework_return":
			if not _frame(ctx, "chapter") or ctx.frame.get("framework_return") != _graph.ref_for_node(node.node) \
					or ctx.frame.get("body_retired") != true:
				return _blocked("原章退场需要已退休的本章父帧。")
			return _device(node, state, ctx, RETIRE)
		"framework_date_path", "external_framework_date_call", "framework_date_resume":
			return _date_request(node, state, local, ctx)
		"work_selection":
			if not _frame(ctx, "call") or ctx.frame.get("call_node") != "title._bp/FILE/2925":
				return _blocked("当前明日香作品选单没有标题调用帧。")
			return {"kind": "choice", "options": [_option("np-work-1", "渡来明日香篇"),
				_option("np-work-cancel", "返回")]}
		"dispatch_work":
			match local.get("work_selection"):
				1: return _jump(step, node.next, state)
				-1: return {"kind": "end", "np_return": "selector_cancel_title", "state": state}
				0, 2: return {"kind": "end", "np_return": "outside_np_work", "state": state}
			return _blocked("原标题未收到当前选作结果。")
		"choice":
			var options: Array = _graph.step_record(node.node).get("np_choice_rows", [])
			if options.size() != control.options.size():
				return _blocked("明日香篇原选项中文窗口无法核验。")
			return {"kind": "choice", "options": options.duplicate(true)}
		"driver_return":
			if not ctx.get("stack", []).is_empty() or local.get("driver_returned") != true:
				return _blocked("明日香篇原驱动回口尚未收到父返回。")
			var mode: String = ctx.get("driver_return_context", "ordinary")
			if not control.outcomes.has(mode):
				return _blocked("明日香篇原驱动结果待核对。")
			return {"kind": "end", "np_return": control.outcomes[mode], "state": state}
		"active_driver_cleanup":
			var active: Dictionary = local.get("active_driver_cancel", {})
			if active.get("frame_id") != ctx.get("frame", {}).get("stack_frame_id") or active.is_empty():
				return _blocked("原片尾清退缺少仍在活动的驱动帧。")
			return _device(node, state, ctx, control.receipt, {"driver_cancel": active})
		"stop":
			return _blocked(str(control.get("status", "原场无法接受当前入口。")))
	var semantics: Dictionary = node.get("semantics", {})
	if semantics.get("rule") == "voice_first_miss":
		var voice: Dictionary = semantics.get("voice", {})
		if _graph.material(int(voice.get("use_id", -1))).get("selection_status") != "missing":
			return _blocked("原缺声结果没有精确素材依据。")
		return _jump(step, node.next, state)
	var external: Dictionary = node.get("external_state_receipt", {})
	if not external.is_empty():
		return _device(node, state, ctx, external.kind)
	var device: Dictionary = semantics.get("presentation_receipt", {})
	if not device.is_empty():
		return _device(node, state, ctx, device.kind)
	return _blocked("明日香篇原动作未接入 %s。" % node.node)


func choose(ref: Dictionary, step: Dictionary, option_id: String, state: Dictionary, ctx: Dictionary) -> Dictionary:
	var node := _bound(ref, step, state, ctx)
	if node.is_empty():
		return _blocked("明日香篇选择不属于当前原位。")
	var local := _local(state).duplicate(true)
	var control: Dictionary = node.get("control", {})
	match control.get("kind"):
		"work_selection":
			if not _frame(ctx, "call") or ctx.frame.get("call_node") != "title._bp/FILE/2925":
				return _blocked("原选作返回缺少当前标题父帧。")
			var results := {"np-work-1": 1, "np-work-cancel": -1, "np-work-0": 0, "np-work-2": 2}
			if results.has(option_id):
				local["work_selection"] = results[option_id]
				return _jump(step, node.next, _state(state, local))
		"chapter_call":
			var offered: Dictionary = local.get("active_read_choice", {})
			if offered.get("node") == node.node and offered.get("epoch") == ctx.epoch and offered.get("visit_id") == ctx.visit_id \
					and option_id in ["np-read-no", "np-read-yes"]:
				local.erase("active_read_choice")
				return _call(step, node, _state(state, local), "chapter", "yes" if option_id == "np-read-yes" else "no")
		"choice":
			if option_id == "original_cancel" and control.receipt.get("on_cancel_write_choice_value") == false:
				return {"kind": "end", "np_return": "original_choice_cancel_requires_driver", "state": state}
			var options: Array = _graph.step_record(node.node).get("np_choice_rows", [])
			for index in options.size():
				if options[index].id == option_id:
					local[control.result_state] = index
					local["last_choice"] = {"node": node.node, "row": index, "epoch": ctx.epoch, "visit_id": ctx.visit_id}
					return _jump(step, node.next, _state(state, local))
	return _blocked("明日香篇收到未确认的原选项。")


func after_line(ref: Dictionary, step: Dictionary, state: Dictionary, ctx: Dictionary) -> Dictionary:
	var node := _bound(ref, step, state, ctx)
	var receipt: Dictionary = ctx.get("advance_receipt", {})
	if node.get("semantics", {}).get("rule") != "print" or receipt.get("np_page_retired") != true \
			or receipt.get("node") != node.get("node") or receipt.get("epoch") != ctx.epoch or receipt.get("visit_id") != ctx.visit_id:
		return _blocked("明日香正文尚未收到同页的真实退页。")
	return {"kind": "continue", "state": state}


func finish(ref: Dictionary, step: Dictionary, state: Dictionary, ctx: Dictionary, receipt: Dictionary) -> Dictionary:
	var node := _bound(ref, step, state, ctx)
	if node.is_empty():
		return _blocked("明日香原任务回执没有当前原位。")
	if not _authentic(node, ctx, receipt):
		return _awaiting("明日香原任务回执不属于当前原位与父帧。")
	var local := _local(state).duplicate(true)
	var control: Dictionary = node.get("control", {})
	var value: Variant = receipt.get("value")
	var external: Dictionary = node.get("external_state_receipt", {})
	if not external.is_empty():
		if not _allowed_source_integer(value, external.allowed_values):
			return _awaiting("原片尾准备回执没有实际状态。")
		local[external.state_field] = int(value)
		return _jump(step, node.next, _state(state, local))
	if not value is String:
		return _awaiting("明日香原任务回执没有当前设备状态。")
	var semantics: Dictionary = node.get("semantics", {})
	if value == "driver_cancel" and semantics.get("presentation_receipt", {}).get("kind") == "credits.rolling_tail":
		return _accept_driver_signal(step, state, local, ctx, receipt)
	match control.get("kind"):
		"framework_return":
			return _retire_chapter(step, state, ctx, receipt)
		"framework_date_path", "external_framework_date_call", "framework_date_resume":
			return _date_reply(step, node, state, local, ctx, receipt)
		"active_driver_cleanup":
			return _driver_cleanup(node, state, local, ctx, receipt)
		"set_state":
			if control.field == "ending_skip_input_gate" and value == "accepted":
				return _write(step, node, state, local)
			return _awaiting("原片尾输入门尚未由当前任务采用。")
	var kind: String = semantics.get("presentation_receipt", {}).get("kind", "")
	if kind == PREPARE_PAIR:
		var prepared: Dictionary = local.get("pending_pair", {})
		var pair: Dictionary = semantics.get("pair", {})
		var used: Array = receipt.get("use_ids", [])
		if used.size() != 2 or used[0] != pair.get("intro_use_id") or used[1] != pair.get("loop_use_id") \
				or receipt.get("lane") != pair.get("physical_lane") or receipt.get("prepared") != true:
			return _awaiting("原配对音轨回执未核对两个文件与原音槽。")
		if prepared.is_empty() and value == "prepared" and receipt.get("enabled") == false:
			local["pending_pair"] = receipt.np_request.duplicate(true)
			return _device(node, _state(state, local), ctx, ENABLE_PAIR, {"prepared_request": local.pending_pair})
		if value != "enabled" or receipt.get("enabled") != true or receipt.get("prepared_request") != prepared.get("request") \
				or prepared.get("node") != node.node or prepared.get("request") == receipt.np_request.request \
				or prepared.get("frame_id") != receipt.np_request.frame_id or prepared.get("epoch") != ctx.epoch \
				or prepared.get("visit_id") != ctx.visit_id:
			return _awaiting("原配对音轨尚未在同一行依序准备及启用。")
		local.erase("pending_pair")
	elif kind == "voice.original_1a8":
		if value == "second_lookup_exit":
			return _blocked("原配音二次读取失败，已收到本次退出选择。")
		if value not in ["accepted", "voice_enabled", "voice_config_off", "second_lookup_continue"]:
			return _awaiting("原语音请求尚未返回受理状态。")
	elif kind == "credits.rolling_tail":
		var allowed_skip: bool = local.get("ending_skip_input_gate") == true and local.get("flag.1921") == 1
		if value != "natural_release" and (value != "original_skip_release" or not allowed_skip \
				or receipt.get("gate_source") != true or receipt.get("gate_input") != true):
			return _awaiting("原片尾未正常释放或本次两个跳过门未同时打开。")
	elif kind.is_empty() or value != "accepted":
		return _awaiting("明日香原任务尚未按本次合同完成。")
	local.merge(node.get("state_after_receipt", {}), true)
	return _jump(step, node.next, _state(state, local))


func _allowed_source_integer(value: Variant, allowed: Array) -> bool:
	if not (value is int or value is float) or not is_finite(float(value)) or floorf(float(value)) != float(value):
		return false
	for source_value: Variant in allowed:
		if (source_value is int or source_value is float) and float(source_value) == float(value):
			return true
	return false


func _call(step: Dictionary, node: Dictionary, state: Dictionary, role: String, decision := "") -> Dictionary:
	var control: Dictionary = node.control
	var edges: Dictionary = control.edges
	var target: String = edges.callee
	var frame := {"op": "push", "call_node": node.node, "resume": _graph.ref_for_node(edges.resume),
		"callee": _graph.ref_for_node(edges.callee), "role": role}
	if role == "chapter":
		frame["framework_return"] = _graph.ref_for_node(control.framework_call.return_anchor)
		frame["skipped"] = decision == "yes"
		frame["read_decision"] = decision
		if decision == "yes":
			target = control.framework_call.return_anchor
		else:
			target = edges.get("date_path", edges.callee)
			if target == DATE_PATH:
				frame["entry_detour"] = _graph.ref_for_node(DATE_PATH)
	return _jump(step, target, state, frame)


func _return_from(step: Dictionary, node: Dictionary, state: Dictionary, local: Dictionary, ctx: Dictionary) -> Dictionary:
	var frame: Dictionary = ctx.get("frame", {})
	var ref := _graph.ref_for_node(node.node)
	if not _frame(ctx, str(frame.get("role", ""))) or frame.get("callee", {}).get("scene") != ref.scene or frame.get("body_retired") == true:
		return _blocked("原返回缺少当前子场拥有的调用帧。")
	if frame.role == "chapter":
		return _jump(step, FRAME_RETURN, state, {"op": "body_return", "id": frame.stack_frame_id, "source_return": node.node})
	var resume: Dictionary = frame.get("resume", {})
	if resume.get("step") == ROOT_RETURN:
		if local.get("work.61") != 2 or local.get("flag.47") != 1:
			return _blocked("原篇章尚未提交正常闭幕。")
		local["driver_returned"] = true
	return _jump(step, str(resume.get("step", "")), _state(state, local), {"op": "release", "id": frame.stack_frame_id})


func _retire_chapter(step: Dictionary, state: Dictionary, ctx: Dictionary, receipt: Dictionary) -> Dictionary:
	if not _frame(ctx, "chapter") or ctx.frame.get("body_retired") != true or receipt.get("value") != "released":
		return _awaiting("原章 RET 尚未收到同一父帧的释放。")
	var frame: Dictionary = ctx.frame
	var next: Dictionary = state.duplicate(true)
	if frame.get("skipped") != true:
		var profile: Dictionary = next.get_or_add("profile", {})
		var chapters: Array = profile.get_or_add("np_r10_completed_chapters", [])
		var chapter: String = frame.callee.scene.get_slice(":", 2)
		if chapter not in chapters:
			chapters.append(chapter)
	return _jump(step, frame.resume.step, next, {"op": "release", "id": frame.stack_frame_id})


func _write(step: Dictionary, node: Dictionary, state: Dictionary, local: Dictionary) -> Dictionary:
	var control: Dictionary = node.control
	local[control.field] = control.value
	var next := _state(state, local)
	var profile: Dictionary = next.get_or_add("profile", {})
	match control.field:
		"flag.1921": profile["np_asuka_flag1921"] = control.value
		"flag.47": profile["np_asuka_clear"] = control.value == 1
	return _jump(step, node.next, next)


func _date_request(node: Dictionary, state: Dictionary, local: Dictionary, ctx: Dictionary) -> Dictionary:
	if not _frame(ctx, "chapter") or ctx.frame.get("call_node") not in ["start_oretuba/CODE/812", "start_oretuba/CODE/7052"] \
			or ctx.frame.get("body_retired") == true:
		return _blocked("原日期任务不属于当前入章帧。")
	var prior: Dictionary = local.get("date_task", {})
	var card := _graph.date_media(local.get("work.3"))
	if node.node != DATE_PATH and prior.get("frame_id") != ctx.frame.stack_frame_id:
		return _blocked("原日期任务缺少本章已确认的前置状态。")
	return _device(node, state, ctx, node.control.receipt, {"date_card": card, "date_task": prior,
		"read_decision": ctx.frame.get("read_decision", ""), "source_child": ctx.frame.entry.step})


func _date_reply(step: Dictionary, node: Dictionary, state: Dictionary, local: Dictionary,
		ctx: Dictionary, receipt: Dictionary) -> Dictionary:
	if not _frame(ctx, "chapter") or ctx.frame.get("body_retired") == true:
		return _blocked("原日期回执缺少当前入章帧。")
	var card := _graph.date_media(local.get("work.3"))
	var value: Variant = receipt.get("value")
	var frame: Dictionary = ctx.frame
	var task: Dictionary = local.get("date_task", {})
	match node.node:
		DATE_PATH:
			var observed: Dictionary = node.control.observed_activation
			var read_no: bool = frame.call_node == observed.call and frame.get("read_decision") == observed.read_gate \
				and local.get("work.2") == observed["work.2"] and local.get("work.3") == observed["work.3"] \
				and _same_date(local.get("source_date"), observed.date)
			if value == "bypass" and not read_no and receipt.get("cursor") == frame.entry.step and receipt.get("original_F0_CODE") == 7044:
				return _jump(step, frame.entry.step, state)
			var overlay: Variant = receipt.get("active_overlay")
			var overlay_matches: bool = overlay is Dictionary and overlay.get("frame_id") == frame.stack_frame_id \
				and overlay.get("use_id") == card.get("use_id") and overlay.get("handle") is int and overlay.handle > 0
			if value == "dispatch" and not card.is_empty() and _same_date(local.get("source_date"), card.date) \
					and receipt.get("cursor") == DATE_WORKER and receipt.get("effects_enabled") is bool \
					and receipt.has("active_overlay") and (overlay_matches or (overlay == null and not read_no)):
				local["date_task"] = {"frame_id": frame.stack_frame_id, "phase": "dispatch", "use_id": card.use_id,
					"overlay": overlay, "release_effect_ms": (500 if receipt.effects_enabled else 0) if overlay_matches else null}
				return _jump(step, DATE_WORKER, _state(state, local))
		DATE_WORKER:
			if value == "returned" and task.get("frame_id") == frame.stack_frame_id and task.get("phase") == "dispatch" \
					and receipt.get("use_id") == task.use_id and receipt.get("resume") == DATE_RESUME \
					and receipt.has("released_overlay") and receipt.released_overlay == task.overlay \
					and receipt.has("release_effect_ms") and receipt.release_effect_ms == task.release_effect_ms \
					and receipt.get("overlay_handle_after") == 0 and receipt.get("overlay_save_active_after") == 0:
				task["phase"] = "returned"
				return _jump(step, DATE_RESUME, _state(state, local))
		DATE_RESUME:
			if value == "ready_for_F0" and task.get("frame_id") == frame.stack_frame_id and task.get("phase") == "returned" \
					and receipt.get("called_child") == frame.entry.step and receipt.get("original_F0_CODE") == 7044:
				local.erase("date_task")
				return _jump(step, frame.entry.step, _state(state, local))
	return _awaiting("原日期分支或活动遮层回执不符，保留本章父帧。")


func _same_date(first: Variant, second: Array) -> bool:
	return first is Array and first.size() == 2 and second.size() == 2 \
		and first[0] == second[0] and first[1] == second[1]


func _accept_driver_signal(step: Dictionary, state: Dictionary, local: Dictionary,
		ctx: Dictionary, receipt: Dictionary) -> Dictionary:
	var driver_signal: Dictionary = receipt.get("driver_signal", {})
	var words: Dictionary = driver_signal.get("words", {})
	var frames: Array = ctx.get("stack", [])
	if frames.size() not in [3, 4] or not _frame(ctx, "call") \
			or ctx.frame.get("callee", {}).get("scene") != _graph.ref_for_node(step.id).scene:
		return _awaiting("活动片尾缺少同访次的原驱动取消信号。")
	for offset in ["494", "4D8", "430", "434"]:
		if not words.get(offset) is int:
			return _awaiting("原驱动取消没有提供完整整数状态字。")
	var history: bool = words["4D8"] >= 0
	var load_waiting: bool = words["430"] != 0 and words["434"] >= 0
	var emitter: String = driver_signal.get("source", "")
	var title_confirmed: bool = words.get("424") is int and words["424"] == 1
	var source_match := (history and emitter == "logwnd/FILE/8583") \
		or (load_waiting and emitter in ["loadusdt/FILE/192", "loadusdt/FILE/199"]) \
		or (title_confirmed and emitter in ["gotitle/FILE/133", "gotitle/FILE/167"])
	if words["494"] == 0 or (words["430"] != 0 and not load_waiting) or not source_match \
			or (not history and not load_waiting and not title_confirmed):
		return _awaiting("当前驱动信号或其已证明的原输入来源不符。")
	var outcome := "history" if history else "load_pending" if load_waiting else "title"
	local["active_driver_cancel"] = {"frame_id": ctx.frame.stack_frame_id, "outcome": outcome,
		"site": step.id, "source": emitter, "words": words.duplicate(true)}
	return _jump(step, CLEANUP, _state(state, local))


func _driver_cleanup(node: Dictionary, state: Dictionary, local: Dictionary, ctx: Dictionary, receipt: Dictionary) -> Dictionary:
	var active: Dictionary = local.get("active_driver_cancel", {})
	if active.get("frame_id") != ctx.get("frame", {}).get("stack_frame_id") or receipt.get("value") != "cleaned" \
			or receipt.get("438_finished") != true or receipt.get("task12_finished") != true or receipt.get("47C_after") != 0:
		return _awaiting("原片尾活动指令仍未清退。")
	var frames: Array = ctx.get("stack", [])
	var outcome: String = active.outcome
	return {"kind": "end", "np_return": node.control.outcomes[outcome], "state": state,
		"np_driver_transfer": node.control.transfers[outcome],
		"np_frame": {"op": "retire_driver", "frame_ids": frames.map(func(frame: Dictionary) -> String: return frame.stack_frame_id)}}


func _device(node: Dictionary, state: Dictionary, ctx: Dictionary, receipt_kind: String, extra: Dictionary = {}) -> Dictionary:
	var semantics: Dictionary = node.get("semantics", {})
	var resources: Array[Dictionary] = []
	for use_id: Variant in semantics.get("asset_uses", []):
		resources.append(_graph.material(int(use_id)))
	var contract: Dictionary = semantics.get("presentation_receipt", {}).duplicate(true)
	contract["kind"] = receipt_kind
	var args := {"node": node, "operation": node.operation, "semantics": semantics, "device": contract,
		"receipt_kind": receipt_kind, "resources": resources, "graph_sha256": Graph.SHA256,
		"parent_frame": ctx.get("frame", {}).duplicate(true), "source_state": _settings(ctx, _local(state))}
	args.merge(extra, true)
	return {"kind": "action", "state": state, "action": {"id": node.node, "kind": "action",
		"command": "np.r10.device", "args": args, "wait": "complete", "origin": {"system": "NP", "site": node.site}}}


func _authentic(node: Dictionary, ctx: Dictionary, receipt: Dictionary) -> bool:
	var tag: Dictionary = receipt.get("np_request", {})
	var pending: Dictionary = ctx.get("pending_request", {})
	return receipt.get("ok") == true and receipt.get("reference_fixture", false) != true and tag.size() == 6 \
		and pending == tag and tag.get("graph_sha256") == Graph.SHA256 \
		and tag.get("node") == node.node and tag.get("epoch") == ctx.epoch and tag.get("visit_id") == ctx.visit_id \
		and tag.get("frame_id") == ctx.get("frame", {}).get("stack_frame_id", "") \
		and tag.get("request") is String and not tag.request.is_empty()


func _bound(ref: Dictionary, step: Dictionary, state: Dictionary, ctx: Dictionary) -> Dictionary:
	var key: String = step.get("id", "")
	var expected := _graph.ref_for_node(key)
	if expected.is_empty() or ref.get("source") != "NP" or ref.get("scene") != expected.scene or ref.get("step") != key \
			or ctx.get("graph_sha256") != Graph.SHA256 or _local(state).get("np_r10_sha256") != Graph.SHA256 \
			or _local(state).get("epoch") != ctx.get("epoch") or str(ctx.get("visit_id", "")).is_empty():
		return {}
	return _graph.node(key)


func _frame(ctx: Dictionary, role: String) -> bool:
	var frame: Dictionary = ctx.get("frame", {})
	var stack: Array = ctx.get("stack", [])
	return not stack.is_empty() and stack.back() == frame and frame.get("epoch") == ctx.get("epoch") \
		and frame.get("role") == role and role in ["call", "chapter"] and not str(frame.get("stack_frame_id", "")).is_empty()


func _settings(ctx: Dictionary, local: Dictionary) -> Dictionary:
	var live := local.duplicate(true)
	for key in ["ask_read_skip", "voice_enabled", "voice_wait_enabled", "effects_enabled"]:
		var setting: Variant = ctx.get("settings", {}).get(key, ctx.get(key))
		if setting is bool:
			live[key] = setting
	return live


func _jump(step: Dictionary, target_node: String, state: Dictionary, frame: Dictionary = {}) -> Dictionary:
	var target := _graph.ref_for_node(target_node)
	var original := _graph.step_record(step.get("id", ""))
	if target.is_empty() or not original.get("candidates", []).has(target):
		return _blocked("明日香原后继不属于当前原位 %s。" % target_node)
	var plan := {"kind": "jump", "target": target, "state": state}
	if not frame.is_empty():
		plan["np_frame"] = frame
	return plan


func _local(state: Dictionary) -> Dictionary:
	return state.get("side", {}).get("NP", {})


func _state(state: Dictionary, local: Dictionary) -> Dictionary:
	var result := state.duplicate(true)
	var sides: Dictionary = result.get_or_add("side", {})
	sides["NP"] = local
	return result


func _option(id: String, label: String) -> Dictionary:
	return {"id": id, "text": label, "enabled": true}


func _blocked(reason: String) -> Dictionary:
	return {"kind": "blocked", "reason": reason}


func _awaiting(reason: String) -> Dictionary:
	return {"kind": "awaiting", "reason": reason}
