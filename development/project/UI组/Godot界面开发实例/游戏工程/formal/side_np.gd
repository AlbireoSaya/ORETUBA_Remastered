extends RefCounted

const STORY := "np-v101-bgi1539:data01100.arc:"
const SYSTEM := "np-v101-bgi1539:sysprg.arc:"
const START := STORY + "start_oretuba"
const TITLE := SYSTEM + "title._bp"
const TITLES := SYSTEM + "scnrslct._bp"
const R10_GRAPH_PATH := "res://formal/np_r10_graph.gd"
const R10_CONTROL_PATH := "res://formal/np_r10_control.gd"
const CALLS := {"a04_a0": 1820, "a05_a0": 3760, "a05_d0": 5364, "a05_e0": 6148, "a06_a0": 7052}
const CHOICE_TARGETS := {
	2060: ["a04_a1", "a04_a3", "a04_a2", "a04_a4"],
	4000: ["a05_b0", "a05_c0", "a05_d0", "a05_e0"],
	5516: ["a05_b0", "a05_c0"],
	6300: ["a05_b0", "a05_c0"]
}

var _owner: WeakRef
var _r10_graph: RefCounted
var _r10_control: RefCounted
var host: RefCounted:
	get:
		return _owner.get_ref()


func _init(owner: RefCounted) -> void:
	_owner = weakref(owner)


func prepare_r10() -> bool:
	if _r10_control != null:
		return true
	if not ResourceLoader.exists(R10_GRAPH_PATH) or not ResourceLoader.exists(R10_CONTROL_PATH):
		return false
	var graph_script := load(R10_GRAPH_PATH) as Script
	var control_script := load(R10_CONTROL_PATH) as Script
	if graph_script == null or control_script == null or not graph_script.can_instantiate() or not control_script.can_instantiate():
		return false
	var graph: RefCounted = graph_script.new()
	if graph == null or graph.call("configure") != true:
		return false
	var control: RefCounted = control_script.new(graph)
	if control == null:
		return false
	_r10_graph = graph
	_r10_control = control
	host.store.install_np_r10_view(graph)
	return true


func r10_ref(node_id: String) -> Dictionary:
	return _r10_graph.call("ref_for_node", node_id) if _r10_graph != null else {}


func r10_node(node_id: String) -> Dictionary:
	return _r10_graph.call("node", node_id) if _r10_graph != null else {}


func plan_r10(method: StringName, ref: Dictionary, step: Dictionary, state: Dictionary, context: Dictionary,
		payload: Variant = null) -> Dictionary:
	if _r10_control == null:
		return host.blocked("明日香篇正式原位控制未接入。")
	match method:
		&"boot":
			return _r10_control.call(method, state, context)
		&"resolve", &"after_line":
			if not _r10_control.has_method(method):
				return host.unhandled()
			return _r10_control.call(method, ref, step, state, context)
		&"choose":
			return _r10_control.call(method, ref, step, str(payload), state, context)
		&"finish":
			return _r10_control.call(method, ref, step, state, context, payload)
	return host.unhandled()


func begin_work(args: Dictionary, state: Dictionary, epoch: String, visit: String) -> Dictionary:
	if args.get("original_selected_work_index") != 1 or args.get("entry_tag") != "empty_on_new_work":
		return host.blocked("明日香作品入口与原选择合同不符")
	var next := {"epoch": epoch, "work_index": 1, "product_visit": visit, "entry_tag": "", "phase": "title"}
	return host.go(host.node_ref(args["origin_menu"]), host.with_side_state(state, "NP", next))


func enter(ref: Dictionary, state: Dictionary, epoch: String, visit: String) -> Dictionary:
	var local: Dictionary = host.side_state(state, "NP")
	if local.get("epoch") != epoch:
		return host.blocked("明日香短篇缺少同世代作品控制器")
	var name := String(ref["scene"]).get_slice(":", 2)
	if not CALLS.has(name) or String(ref.get("step", "")).begins_with("host-np."):
		return host.unhandled()
	var start: Dictionary = host.store.load_scene("NP", START)
	var callee: Dictionary = host.store.load_scene("NP", ref["scene"])
	var control: Dictionary = host.store.step_at(callee, "host-np.return_to_start." + name)
	var candidates: Array = control.get("candidates", [])
	var contract: Dictionary = control.get("args", {})
	if candidates.size() != 1 or int(candidates[0].get("site", -1)) != CALLS[name] + 4 \
			or int(contract.get("caller_call_ex", -1)) != CALLS[name] or contract.get("preserve_native_call_frame") != true:
		return host.blocked("明日香原父恢复位置无法核验")
	var resume: Dictionary = candidates[0]
	if start.is_empty():
		return host.blocked("明日香篇主控制器无法加载")
	var next := local.duplicate(true)
	next["frame"] = {"epoch": epoch, "visit_id": visit, "stack_frame_id": visit + ":NP:" + str(CALLS[name]), "callee": {"source": "NP", "scene": ref["scene"]}, "resume": resume,
		"caller_call_ex": CALLS[name], "mode_argument": int(contract["caller_mode_argument"])}
	return {"kind": "continue", "state": host.with_side_state(state, "NP", next)}


func resolve(ref: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit: String) -> Dictionary:
	var local: Dictionary = host.side_state(state, "NP").duplicate(true)
	if local.get("epoch") != epoch:
		return host.blocked("明日香原控制拒绝过期访次")
	var resolver := String(step["resolver"])
	match resolver:
		"np.title.work_select":
			if local.get("phase") != "title" or local.get("work_index") != step["args"]["allowed_work_index"]:
				return host.blocked("明日香原作选单未收到作品选择")
			var target: Dictionary = host.candidate(ref, step, "NP", TITLES)
			local["phase"] = "selector"
			local["title_frame"] = {"epoch": epoch, "visit_id": visit, "resume": 2938, "work_index": local["work_index"]}
			return host.go(target, host.with_side_state(state, "NP", local), host.story_ref("NP", TITLES))
		"np.scnrslct.return_to_title":
			var frame: Dictionary = local.get("title_frame", {})
			if local.get("phase") != "selector" or frame.get("epoch") != epoch or frame.get("resume") != step["args"]["caller_resume_file"] or frame.get("work_index") != 1:
				return host.blocked("明日香篇原选作回执无对应标题父帧")
			var checked := _selector_return_frame(ref, step, epoch, visit, "BP_FILE", 2938, visit + ":" + str(frame["visit_id"]))
			if checked.is_empty():
				return host.blocked("明日香原选作返回位置未通过执行稿核验")
			local["phase"] = "playing"
			local.erase("title_frame")
			var title_ref: Dictionary = host.story_ref("NP", TITLE)
			var title: Dictionary = host.store.load_scene("NP", TITLE)
			var title_step: Dictionary = host.store.step_at(title, title_ref["step"])
			return _returned(checked, host.with_side_state(state, "NP", local), {}, host.candidate(title_ref, title_step, "NP", START))
		"np.source_return.3":
			if local.get("phase") != "playing":
				return host.blocked("明日香篇主控制器缺少有效原入口")
			var pc := int(local.get("parent_pc", 12))
			if pc == 12:
				if local.get("entry_tag") != "":
					return host.blocked("未知的明日香篇入口标签")
				local["parent_pc"] = 560
				return _at_parent(host.story_ref("NP", STORY + "a01_a0"), host.with_side_state(state, "NP", local), epoch, visit, pc)
			if CHOICE_TARGETS.has(pc):
				return _choice(ref, pc)
			if pc == 8696 and local.has("ending_result"):
				local["work61"] = 2
				local["flag47"] = 1
				local["phase"] = "returned"
				var next: Dictionary = host.with_side_state(state, "NP", local)
				if not next.has("profile"):
					next["profile"] = {}
				next["profile"]["np_asuka_clear"] = true
				if local["ending_result"] == "played":
					next["profile"]["np_asuka_flag1921"] = 1
				return {"kind": "end", "title": "渡来明日香篇", "state": next}
			return host.blocked("明日香篇主控制器没有对应的原续点")
		"np.source_return.1":
			if local.get("phase") != "playing" or not local.has("outfit"):
				return host.blocked("明日香篇闭幕缺少本轮分支状态")
			if local.has("ending_result") and local.get("ending_pc") == 1644:
				local["ending_pc"] = 7140
				return _at_parent(host.story_ref("NP", STORY + "framework"), host.with_side_state(state, "NP", local), epoch, visit, 1644)
			local["ending_pc"] = 1640
			return _at_parent(host.story_ref("NP", STORY + "end_oretuba"), host.with_side_state(state, "NP", local), epoch, visit, 1640)
		"np.source_return.0":
			if local.get("ending_pc") != 1640:
				return host.blocked("明日香原片尾缺少 A06_C0 调用")
			return host.action("service", "control.service", {"source": "NP", "service": "np-asuka-ending", "allow_player_skip": true, "first_watch": int(state.get("profile", {}).get("np_asuka_flag1921", 0)) == 0}, state)
		"np.source_return.2":
			if not local.has("ending_result") or local.get("ending_pc") != 7140:
				return host.blocked("明日香结尾 framework 缺少子场返回")
			local["parent_pc"] = 8696
			return _at_parent(host.story_ref("NP", START, "host-np.source_return.3"), host.with_side_state(state, "NP", local), epoch, visit, 7140)
	if resolver.begins_with("np.return_to_start."):
		return _return_to_start(ref, step, state, local, epoch, visit)
	return host.unhandled()


func finish(ref: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit: String, receipt: Dictionary) -> Dictionary:
	if step.get("resolver") != "np.source_return.0":
		return host.unhandled()
	var local: Dictionary = host.side_state(state, "NP").duplicate(true)
	var skipped: bool = receipt.get("cancel_input") == "player_skip"
	var finished: bool = host.player_skip_released(receipt) if skipped else (
		receipt.get("status") in ["natural", "ended", "complete"] and receipt.get("released") == true)
	if not host.receipt_matches(receipt, epoch, visit) or not finished or local.get("ending_pc") != 1640:
		return host.blocked("明日香篇原职员表或首看确认仍未完成")
	local["ending_result"] = "skipped" if skipped else "played"
	local["ending_pc"] = 1644
	return _at_parent(host.story_ref("NP", STORY + "a06_c0", "host-np.source_return.1"), host.with_side_state(state, "NP", local), epoch, visit, 816)


func _return_to_start(ref: Dictionary, step: Dictionary, state: Dictionary, local: Dictionary, epoch: String, visit: String) -> Dictionary:
	var args: Dictionary = step["args"]
	var frame: Dictionary = local.get("frame", {})
	var target: Dictionary = step["candidates"][0]
	if frame.get("epoch") != epoch or frame.get("visit_id") != visit or frame.get("resume") != target or frame.get("callee", {}).get("scene") != ref["scene"] or target.get("site") != args["caller_resume_code"] or frame.get("caller_call_ex") != args["caller_call_ex"] or frame.get("mode_argument") != args["caller_mode_argument"]:
		return host.blocked("明日香短篇返回缺少对应的 _CallEx 原父帧")
	var doc: Dictionary = host.store.load_scene("NP", ref["scene"])
	if host.store.accept_host_return(doc, step["id"], target, frame, frame.duplicate(true)).is_empty():
		return host.blocked("明日香短篇原回父位置未通过执行稿核验")
	local.erase("frame")
	if args.has("caller_later_choice_code"):
		local["parent_pc"] = args["caller_later_choice_code"]
		return _returned(frame, host.with_side_state(state, "NP", local), host.story_ref("NP", START, "host-np.source_return.3"))
	if args.has("route_cases"):
		for option: Dictionary in args["route_cases"]:
			if option["value"] == local.get("outfit"):
				local["parent_pc"] = option["call_ex_code"]
				return _returned(frame, host.with_side_state(state, "NP", local), {}, host.story_ref("NP", option["target"]))
	return host.blocked("明日香收尾需要原换装选择值")


func _selector_return_frame(ref: Dictionary, step: Dictionary, epoch: String, visit: String, coordinate: String, site: int, frame_id: String) -> Dictionary:
	var candidates: Array = step.get("candidates", [])
	if candidates.size() != 1:
		return {}
	var target: Dictionary = candidates[0]
	if target.get("source") != "NP" or target.get("scene") != TITLE or target.get("coordinate") != coordinate or int(target.get("site", -1)) != site:
		return {}
	var frame := {"epoch": epoch, "visit_id": visit, "stack_frame_id": frame_id, "callee": {"source": "NP", "scene": ref["scene"]}, "resume": target}
	var doc: Dictionary = host.store.load_scene("NP", ref["scene"])
	return frame if not host.store.accept_host_return(doc, step["id"], target, frame, frame.duplicate(true)).is_empty() else {}


func _choice(ref: Dictionary, pc: int) -> Dictionary:
	var doc: Dictionary = host.store.load_scene("NP", ref["scene"])
	for menu: Dictionary in doc.get("native_menus", []):
		if menu["code"] != pc:
			continue
		var options: Array[Dictionary] = []
		for row: Dictionary in menu["options"]:
			var line: Dictionary = host.store.read_line(doc, row)
			if line.is_empty():
				return host.blocked("明日香原选项中文窗口无法核验")
			options.append({"id": row["id"], "text": line["text"], "enabled": true})
		if options.size() == CHOICE_TARGETS[pc].size():
			return {"kind": "choice", "options": options}
	return host.blocked("明日香篇确认行与原选单不符")


func choose(ref: Dictionary, step: Dictionary, id: String, state: Dictionary, epoch: String, visit: String) -> Dictionary:
	if ref.get("scene") != START or step.get("resolver") != "np.source_return.3":
		return host.unhandled()
	var local: Dictionary = host.side_state(state, "NP").duplicate(true)
	var pc := int(local.get("parent_pc", 0))
	if local.get("epoch") != epoch or not CHOICE_TARGETS.has(pc) or not id.begins_with("row-"):
		return host.blocked("明日香篇选择来自无效的原续点")
	var suffix := id.trim_prefix("row-")
	var ordinal := suffix.to_int() if suffix.is_valid_int() else -1
	var targets: Array = CHOICE_TARGETS[pc]
	if ordinal < 0 or ordinal >= targets.size() or id != "row-" + str(ordinal):
		return host.blocked("明日香篇选择行无效")
	if pc == 2060:
		local["outfit"] = ordinal
	local["last_choice"] = {"site": pc, "row": ordinal}
	return _at_parent(host.story_ref("NP", STORY + targets[ordinal]), host.with_side_state(state, "NP", local), epoch, visit, pc)


func _returned(frame: Dictionary, state: Dictionary, resolved: Dictionary = {}, continuation: Dictionary = {}) -> Dictionary:
	var plan: Dictionary = host.go(frame["resume"], state, resolved)
	plan["active_frame"] = frame.duplicate(true)
	plan["observed_frame"] = frame.duplicate(true)
	if not continuation.is_empty():
		plan["continuation"] = continuation
	return plan


func _at_parent(target: Dictionary, state: Dictionary, epoch: String, visit: String, site: int) -> Dictionary:
	var plan: Dictionary = host.go(target, state)
	plan["verified_source_return"] = true
	plan["observed_frame"] = {"epoch": epoch, "visit_id": visit, "site": site}
	return plan
