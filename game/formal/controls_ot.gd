extends RefCounted
const ParsedRules=preload("res://fast/treatments.gd")
const FastArchive := preload("res://fast/archive.gd")

const Guard = preload("res://formal/vendor/ot_guard_runtime.gd")
const ReplayTable = preload("res://formal/ot_gallery_replay_table.gd")
const ReplayPrefix = preload("res://formal/ot_replay_prefix_plan.gd")
var _replay_prefix := ReplayPrefix.new()

func _replay_slot_admitted(row:Dictionary)->bool:
	return row.admitted and (row.entry.mode!="source_replay_prefix_candidate" or _replay_prefix.has(row.scene))

func replay_prefix_expected(scene:String)->Dictionary:
	return _replay_prefix._find(scene).duplicate(true)


func gallery_replay_slots(profile:Dictionary,page:int,mode:int=7)->Array:
	var out:Array=[]
	if mode!=7 or page not in [0,1]:return out
	var flags:Dictionary=profile.get("ot_flags",{})
	for row:Dictionary in ReplayTable.TABLE:
		if row.page!=page:continue
		var v:Variant=flags.get(str(row.G_flag),0)
		var unlocked:bool=(v is int or v is float) and is_finite(float(v)) and v==int(v) and int(v)>0 and int(v)<=4294967295
		out.append({"page":page,"index":row.index,"mode":7,"H699_action":row.H699_action,"label":row.target if unlocked else "未解锁","unlocked":unlocked,"enabled":unlocked and _replay_slot_admitted(row),"held_reason":"原回想特有前段未接入" if unlocked and not _replay_slot_admitted(row) else ""})
	return out

func begin_gallery_replay(profile:Dictionary,page:int,index:int,mode:int,action:int,epoch:String,visit:String)->Dictionary:
	if mode!=7 or action!=19+index:return _blocked("回想模式或源菜单动作不符")
	var row:Dictionary={}
	for candidate:Dictionary in ReplayTable.TABLE:
		if candidate.page==page and candidate.index==index:row=candidate;break
	if row.is_empty() or not _replay_slot_admitted(row):return _blocked("原回想入口前段尚未完整接入")
	var unlocked:Variant=profile.get("ot_flags",{}).get(str(row.G_flag),0)
	if not (unlocked is int or unlocked is float) or not is_finite(float(unlocked)) or unlocked!=int(unlocked) or int(unlocked)<=0 or int(unlocked)>4294967295:return _blocked("原回想槽尚未解锁")
	var pinned:Dictionary=_store._scene_files.get("OT",{}).get(row.scene,{})
	var scene:Dictionary=_store.load_scene("OT",row.scene)
	if pinned.get("sha256")!=row.scene_sha256 or scene.get("entry")!=row.entry.baseline_entry:return _blocked("原回想场身份不符")
	var st:=initial_state(profile)
	# Source Gallery mode7 H699 selects per-page slot, G911->G805 via H57,
	# MAIN+1292 writes G892=1, H0+1336 enters child, parent +1364.
	st.ot.flags["892"]=1
	st.ot.parent={"source":"OT","scene":"main.sob","offset":1364,"epoch":epoch,"stack_frame_id":"OT:gallery:1364:"+visit}
	st.ot.replay_context={"schema":"ot-gallery-replay-reference/1","epoch":epoch,"visit_id":visit,"page":page,"index":index,"mode":7,"H699_action":action,"scene":row.scene,"source_sha256":row.child_source_sha256,"G911":row.target,"G805":row.target,"entry_pc":row.entry.entry_pc,"return_pc":row.return.ret_pc}
	return {"kind":"jump","state":st,"target":{"source":"OT","scene":row.scene,"step":scene.entry}}

func gallery_replay_row(state:Dictionary,epoch:String,visit:String)->Dictionary:
	var ot:Dictionary=state.get("ot",{})
	var c:Dictionary=ot.get("replay_context",{})
	if c.get("schema")!="ot-gallery-replay-reference/1" or c.get("epoch")!=epoch or c.get("visit_id")!=visit or ot.get("flags",{}).get("892")!=1 or ot.get("flags",{}).get("910")!=0:return {}
	var p:Dictionary=ot.get("parent",{})
	if p.get("source")!="OT" or p.get("scene")!="main.sob" or p.get("offset")!=1364 or p.get("epoch")!=epoch or p.get("stack_frame_id")!="OT:gallery:1364:"+visit:return {}
	for row:Dictionary in ReplayTable.TABLE:
		if _replay_slot_admitted(row) and row.page==c.get("page") and row.index==c.get("index") and row.scene==c.get("scene") and row.child_source_sha256==c.get("source_sha256") and c.get("G911")==row.target and c.get("G805")==row.target and c.get("entry_pc")==row.entry.entry_pc and c.get("return_pc")==row.return.ret_pc and c.get("mode")==7 and c.get("H699_action")==row.H699_action:return row
	return {}

func begin_gallery_replay_return(reference:Dictionary,step:Dictionary,state:Dictionary,epoch:String,visit:String,completed_line:Dictionary)->Dictionary:
	var row:=gallery_replay_row(state,epoch,visit)
	if row.is_empty() or reference.get("source")!="OT" or reference.get("scene")!=row.scene or step.get("id")!=row.return.terminal_step:return _blocked("回想原尾位或父帧不匹配")
	if completed_line.get("source")!="OT" or completed_line.get("scene")!=row.scene or completed_line.get("step")!=row.return.last_line or completed_line.get("epoch")!=epoch or completed_line.get("visit_id")!=visit:return _blocked("回想未完成原最后正文")
	return _service(reference,step,state,epoch,visit,"ot-gallery-replay-return",{"source":"OT","scene":row.scene,"G892_gate_pc":row.return.gate_pc,"ret_pc":row.return.ret_pc,"stop_voice_slot5":row.return.stop_voice_slot5,"parent_resume":1364,"main_G910_test":1376,"main_cleanup":1428,"main_gallery_jump":1444,"gallery_entry":932})

const Opening = preload("res://formal/vendor/ot_opening_runtime.gd")
const FilmExecution = preload("res://formal/vendor/film_execution.gd")
const EXECUTION_TREE_SHA256 := "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"
const POST_CHOICE_SCENE := "s01_02c.sob"
const POST_CHOICE_STEP := "native-choice-15612"
const POST_CHOICE_WAIT_PC := 15928
const OPENING_CUSTODY_PCS := [5632, 5792, 5940, 6960, 7120, 7280, 7440, 7600, 7760, 8776, 8936, 9096, 9256, 9416, 9576, 9736, 9896, 10648, 10808, 10968, 11128, 11288, 11620, 11780, 11940, 12100, 12260, 12808, 12968, 13128, 13288, 14336, 14496, 14644, 14776, 14924, 15068, 15216, 16288, 16460]
const OPENING_CUSTODY_STAGE_PCS := [5308,5500,5572,6636,6828,6900,8520,8628,8716,10348,10412,10600,12736,14012,14204,14276,15864,16156,16228,16780]
const CINEMATIC_PHASES := ["ot-animated-opening", "ot-op1", "ot-op2", "ot-credits", "otr-credits"]
# Original G798 entry latches and normal post-body continuations (OT3138).
# Exact original +106396/+105816 tail sites after normal three-route
# dispatch returns to parent. Do not play on cross-route H57/H1 branch.
const CLOSE_RETURN_FADES := {
 "s01_19a.sob":{"step":"ot-3201:s01_19a.sob:close","fade_offset":3180,"wait_offset":3220,"duration_ms":800},
 "s02_17a.sob":{"step":"ot-3201:s02_17a.sob:close","fade_offset":3824,"wait_offset":3864,"duration_ms":800},
 "s03_23a.sob":{"step":"ot-3201:s03_23a.sob:close","fade_offset":4008,"wait_offset":4048,"duration_ms":800},
}
const PRE_MENU_GATES := {
	"s01_12b.sob": {"branch_line": "line-534", "menu_line": "line-539",
		"target": "s01_12d.sob", "h1": 23620, "completion": 451},
	"s01_13b.sob": {"branch_line": "line-694", "menu_line": "line-699",
		"target": "s01_13e.sob", "h1": 31568, "completion": 456},
}

var _store: Object
var _flow: Object
var _guards: Dictionary = {}
var _guard := Guard.new()
var _opening := Opening.new()
var _film := FilmExecution.new()
var _film_entries: Dictionary = {}


func configure(store: Object, flow: Object, flow_root: String) -> Dictionary:
	_store = store
	_flow = flow
	_replay_prefix.configure(flow_root.path_join("..").simplify_path())
	var film_path := flow_root.path_join("../影片合同-r01.json").simplify_path()
	if not FastArchive.file_exists(film_path):
		film_path = flow_root.path_join("../影片演出/影片合同-r01.json").simplify_path()
	if not _film.open_contract(film_path, EXECUTION_TREE_SHA256):
		return _blocked("正式影片合同无法绑定 r07：" + _film.last_error)
	var contract: Dictionary = preload("res://fast/ledger.gd").document(film_path)
	_film_entries = contract["entries"]
	_guards.clear()
	var rows:Variant=ParsedRules.guards(flow_root.path_join("OT状态分支.jsonl"))
	if rows is Array:
		for row:Variant in rows:
			if not row is Dictionary or not row.get("exit") is Dictionary or not row.get("scene") is String:
				return _blocked("本篇状态分支表格式错误")
			_guards[row["scene"]]=row["exit"]
		return {"ok":true}
	var file := FileAccess.open(flow_root.path_join("OT状态分支.jsonl"), FileAccess.READ)
	if file == null:
		return _blocked("本篇状态分支表无法读取")
	while not file.eof_reached():
		var line := file.get_line().strip_edges()
		if line.is_empty():
			continue
		var row: Variant = JSON.parse_string(line)
		if not row is Dictionary or not row.get("exit") is Dictionary or not row.get("scene") is String:
			return _blocked("本篇状态分支表格式错误")
		_guards[row["scene"]] = row["exit"]
	return {"ok": true}


func initial_state(profile: Dictionary = {}) -> Dictionary:
	# Normal new game initializes route scores and menu history. Clear/seen slots
	# come from the player's formal profile when available.
	var flags: Dictionary = {}
	for index in [0, 1, 2, 3, 4, 5, 7, 368, 681, 786, 787, 788, 805, 806, 808, 864, 892, 905, 907, 910, 912, 913, 914, 915]:
		flags[str(index)] = 0
	for index in range(791, 803):
		flags[str(index)] = 0
	for index in range(368, 756):
		flags[str(index)] = 0
	flags["0:1"] = 0
	for slot in range(1, 5):
		flags[_flag_key(7, slot)] = 0
	var profile_flags: Dictionary = profile.get("ot_flags", {})
	for key: String in profile_flags:
		if _persistent_flag(key):
			flags[key] = int(profile_flags[key]) & 0xffffffff
	var settings := {"H5_4": 1, "H9_6_4": 1, "H9_6_8": 0, "H9_6_5": 256}
	settings.merge(profile.get("opening_settings", {}), true)
	var r_flags := {"10:5": 0, "1": 0, "2": 0, "3": 0, "4": 0, "5": 0, "6": 0, "7": 0, "8": 0, "9": 0,
		"582": 0, "609": 0, "712": 0, "713": 0, "718": 0, "734": 0, "752": 0,
		"756": 0, "757": 0, "758": 0, "763": 0, "764": 0, "766": 0}
	for key: String in profile.get("otr_flags", {}):
		if key == "10:5" or (key.is_valid_int() and int(key) >= 0 and int(key) <= 714):
			r_flags[key] = int(profile["otr_flags"][key]) & 0xffffffff
	return {"ot": {"flags": flags, "settings": settings, "parent": {},
		"mode": str(profile.get("ot_mode", "combined"))},
		"otr": {"flags": r_flags}, "side": {}, "profile": profile.duplicate(true)}


func persistent_state(state: Dictionary) -> Dictionary:
	var profile: Dictionary = state.get("profile", {})
	var ot_flags: Dictionary = profile.get("ot_flags", {}).duplicate(true)
	var r_flags: Dictionary = profile.get("otr_flags", {}).duplicate(true)
	# Persist confirmed monotonic flags by union. The story's own flag snapshots
	# remain intact when a bookmark is restored.
	for key: String in state.get("ot", {}).get("flags", {}):
		if _persistent_flag(key) and state["ot"]["flags"][key] == 1:
			ot_flags[key] = 1
	for key: String in ["1", "2", "3", "4", "5", "6", "7", "8", "9", "582", "294", "608", "609", "712", "713", "10:5"]:
		if state.get("otr", {}).get("flags", {}).get(key) == 1:
			r_flags[key] = 1
	return {"ot_flags": ot_flags, "otr_flags": r_flags}


func _persistent_flag(key: String) -> bool:
	if not key.contains(":"):
		return key.is_valid_int() and int(key) >= 0 and int(key) <= 756
	var slot := int(key.get_slice(":", 1))
	return (key.get_slice(":", 0) == "0" and slot == 1) or (key.get_slice(":", 0) == "7" and slot >= 1 and slot <= 4)


func enter(reference: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	if reference.get("source") != "OT":
		return {"kind": "unhandled"}
	var scene: String = reference["scene"]
	var current: Dictionary = state.get("ot", {})
	if current.is_empty():
		return _blocked("本篇状态未初始化")
	var next := state.duplicate(true)
	var ot: Dictionary = next["ot"]
	var flags: Dictionary = ot["flags"]
	var marked := false
	if reference.get("source") == _store.entry().get("source") and scene == _store.entry().get("scene") \
			and reference.get("step") == _store.entry().get("step") and ot["parent"].is_empty():
		ot["parent"] = {"source": "OT", "scene": "main.sob", "offset": 1984,
			"epoch": epoch, "stack_frame_id": "OT:main:1984:" + visit_id}
		marked = true
	if PRE_MENU_GATES.has(scene):
		flags["913"] = int(flags["798"] == 0)
		ot["pre_menu"] = {"scene": scene, "epoch": epoch, "visit_id": visit_id, "selector": flags["913"]}
		marked = true
	var request := _entry_guard(scene)
	if not request.is_empty():
		var args: Dictionary = request["args"]
		var captured: Dictionary = _guard.capture(request, flags, int(args["guard_start"]), epoch)
		if captured.is_empty():
			return _blocked("本篇原状态入口未完成 " + scene)
		captured["visit_id"] = visit_id
		captured["signed_g791"] = _signed(int(flags["791"]))
		ot["guard"] = captured
		_apply_writes(flags, captured["writes"])
		marked = true
	var loaded: Dictionary = _store.load_scene("OT", scene)
	if not loaded.is_empty():
		if reference.get("step") == loaded["entry"] and int(flags["905"]) == 0:
			# Fresh original scenes call FUNC_LIB+139980 at +8.
			flags["806"] = 0
			flags["808"] = 0
			marked = true
		var tail: Dictionary = loaded["steps"][-1]
		if tail.get("resolver") == "ot.three_route_close":
			var gate: Dictionary = tail["args"]["latch_at_entry"]
			var latch: Dictionary = _flow.capture_ot_route_latch(epoch, scene, int(gate["from_offset"]), flags)
			if latch.is_empty():
				return _blocked("本篇原收口状态未捕获 " + scene)
			latch["visit_id"] = visit_id
			ot["latch"] = latch
			flags[str(int(gate["global"]))] = int(latch["value"])
			marked = true
	if marked:
		return {"kind": "continue", "state": next}
	return {"kind": "continue"}


func _entry_guard(scene: String) -> Dictionary:
	return _guards.get(scene, {})



func before_step(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String,
		visit_id: String) -> Dictionary:
	if reference.get("source") != "OT":
		return {"kind": "unhandled"}
	var gate: Dictionary = PRE_MENU_GATES.get(reference["scene"], {})
	if gate.is_empty() or step.get("id") != gate["branch_line"]:
		return {"kind": "unhandled"}
	var selector: Variant = _pre_menu_selector(state, reference["scene"], epoch, visit_id)
	if selector == null:
		return _blocked("本篇选前控制需要原入场状态")
	if selector == 1:
		return {"kind": "unhandled"}
	var scene: Dictionary = _store.load_scene("OT", reference["scene"])
	var target: Dictionary = _store.step_at(scene, gate["menu_line"])
	if target.get("kind") != "line":
		return _blocked("本篇原选单前导正文位置缺失")
	return {"kind": "jump", "target": {"source": "OT", "scene": reference["scene"], "step": target["id"]}}


func _pre_menu_selector(state: Dictionary, scene: String, epoch: String, visit_id: String) -> Variant:
	var capture: Dictionary = state["ot"].get("pre_menu", {})
	if capture.get("epoch") != epoch or capture.get("visit_id") != visit_id or capture.get("scene") != scene:
		return null
	return capture.get("selector")


func resolve(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	if reference.get("source") != "OT":
		return {"kind": "unhandled"}
	var resolver: String = step.get("resolver", "")
	var args: Dictionary = step.get("args", {})
	match resolver:
		"ot.opening_movie":
			return _begin_opening(reference, step, state, epoch, visit_id)
		"ot.plan_choice":
			return _choice_menu(reference, step, state, epoch)
		"ot.original_guard_slice":
			return _guard_tail(reference, step, step, state, epoch, visit_id)
		"ot.credits_then_jump":
			return _begin_credits(reference, step, state, epoch, visit_id)
		"ot.write_then_jump":
			return _write_then_jump(reference, step, args["target"], args["writes"], state)
		"ot.three_route_close":
			return _close_route(reference, step, state, epoch, visit_id)
		"ot.scene_return":
			return _scene_return(reference, step, state, epoch, visit_id)
		"otr.ai_01d_handoff_or_ot_continue":
			return _write_then_jump(reference, step, args["original_normal_target"],
				step.get("source_state", {}).get("staged_writes", []), state)
		"otr.ai_04b_at_normal_wait":
			return _jump(reference, step, args["original_continuation"], state)
		"otr.ai_04b1_tail_or_ot_original":
			var original: Dictionary = args.get("original_control", {})
			if original.get("kind") != "jump":
				return _blocked("原本篇 04B 后继缺失")
			return _write_then_jump(reference, step, original["target"],
				original.get("source_state", {}).get("staged_writes", []), state)
		"otr.ai_06j1_or_ot_original":
			return _guard_tail(reference, step, args["original_control"], state, epoch, visit_id)
	if reference.get("scene") == "s04_06j2.sob" and step.get("kind") == "jump":
		return _begin_op2(reference, step, state, epoch, visit_id)
	var writes: Array = step.get("source_state", {}).get("staged_writes", [])
	if step.get("kind") == "jump" and not writes.is_empty():
		return _write_then_jump(reference, step, step["target"], writes, state)
	if step.get("command") == "flow.r_aya":
		return {"kind": "continue"}
	return {"kind": "unhandled"}


func _choice_menu(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String) -> Dictionary:
	var loaded: Dictionary = _store.load_scene(reference["source"], reference["scene"])
	var options: Array = []
	var enabled := 0
	for option: Dictionary in step["args"]["options"]:
		var item := option.duplicate()
		item["text"] = item["label"]
		item["enabled"] = not _store.plan_ot_choice(loaded, step["id"], _flow, epoch,
			int(option["row"]), state["ot"]["flags"], true).is_empty()
		enabled += int(item["enabled"])
		options.append(item)
	return {"kind": "choice", "options": options} if enabled > 0 else _blocked("此原选择没有可用行")


func choose(reference: Dictionary, step: Dictionary, choice_id: String, state: Dictionary,
		epoch: String, visit_id: String) -> Dictionary:
	if step.get("resolver") != "ot.plan_choice":
		return {"kind": "unhandled"}
	var row := -1
	for option: Dictionary in step["args"]["options"]:
		if option["id"] == choice_id:
			row = int(option["row"])
	if row < 0:
		return _blocked("该选项不在当前原菜单")
	var loaded: Dictionary = _store.load_scene(reference["source"], reference["scene"])
	var plan: Dictionary = _store.plan_ot_choice(loaded, step["id"], _flow, epoch, row, state["ot"]["flags"], true)
	if plan.is_empty():
		return _blocked("该选项未获原菜单允许")
	var next := state.duplicate(true)
	var flags: Dictionary = next["ot"]["flags"]
	flags["913"] = int(plan["G913_after_accept"])
	var index := int(flags["808"])
	flags[_flag_key(807, index)] = int(plan["G807_history_value"])
	flags["808"] = (index + 1) & 0xffffffff
	# Source menu acceptance/history is before the common post-menu helper.
	# G372 and row-specific H1 path writes occur only after its wait returns.
	var admission:Dictionary=reference.get("post_choice_admission",{})
	if reference.get("scene")==POST_CHOICE_SCENE and step.get("id")==POST_CHOICE_STEP and admission.get("ticket") is String and not admission.ticket.is_empty() and admission.get("source")=="OT" and admission.get("scene")==POST_CHOICE_SCENE and admission.get("step")==POST_CHOICE_STEP and admission.get("source_registration_pc")==14476 and admission.get("epoch")==epoch and admission.get("visit_id")==visit_id:
		if flags.get("905") is int and flags["905"]==0 and flags.get("914") is int and flags.get("915") is int:
			var deferred:Dictionary={"target":plan["target"],"edge_id":plan["edge_id"],"global_writes":plan["global_writes"],"row":row,"h1":plan["H1"],"ret":plan["RET"]}
			if not next.ot.get("parent",{}).get("stack_frame_id","")=="" and next.ot.parent.get("epoch")==epoch:
				var waiting:=_service(reference,step,next,epoch,visit_id,"ot-post-choice-background-wait",{"source":"OT","scene":POST_CHOICE_SCENE,"source_pc":POST_CHOICE_WAIT_PC,"callee":71288,"raw_stack":[0,1],"row":row,"source_flags":flags.duplicate(true),"post_choice_admission":admission.duplicate(true)})
				waiting.state.ot.pending["post_choice"]=deferred.duplicate(true)
				return waiting
	_apply_writes(flags, plan["global_writes"])
	next["ot"]["last_choice"] = {"epoch": epoch, "visit_id": visit_id, "scene": reference["scene"],
		"step": step["id"], "row": row, "h1": plan["H1"], "ret": plan["RET"]}
	var target: Dictionary = plan["target"]
	return {"kind": "jump", "target": target, "state": next, "edge_id": plan["edge_id"],
		"profile": persistent_state(next)}


func _guard_tail(reference: Dictionary, outer: Dictionary, request: Dictionary, state: Dictionary,
		epoch: String, visit_id: String) -> Dictionary:
	var flags: Dictionary = state["ot"]["flags"]
	var captured: Dictionary = state["ot"].get("guard", {})
	if captured.get("visit_id") != visit_id:
		return _blocked("本篇分支游标与进入本场时不同")
	var plan: Dictionary = _guard.plan(request, flags, captured, int(request["args"]["dispatch_start"]), epoch, true)
	if plan.is_empty():
		return _blocked("本篇原分派条件无法核实")
	var node := String(plan["target"])
	var target := {"source": node.get_slice(":", 0), "scene": node.get_slice(":", 1)}
	var result := _write_then_jump(reference, outer, target, plan["writes"], state)
	# Ephemeral original guard H1/RET proof from the actual native trace.
	# This does not change the historical control edge id or source state.
	if result.get("kind")=="jump":
		result["source_guard_edge_receipt"]={"source":"OT","scene":reference.scene,"step":outer.id,"epoch":epoch,"visit_id":visit_id,"target":target.duplicate(true),"h1":plan.h1,"ret":plan.ret}
	if node == "OT:s01_14j2.sob" and reference["scene"] == "s01_14i.sob" and captured["signed_g791"] < 4 \
			and result.get("kind") == "jump":
		result["state"].get_or_add("side", {})["misaki_gate"] = {"epoch": epoch,
			"signed_g791": captured["signed_g791"], "source_scene": reference["scene"],
			"site": 144, "target": "s01_14j2.sob"}
	return result


func _begin_opening(reference: Dictionary, step: Dictionary, state: Dictionary,
		epoch: String, visit_id: String) -> Dictionary:
	var ot: Dictionary = state["ot"]
	var parent: Dictionary = ot["parent"]
	if parent.get("epoch") != epoch or not parent.has("offset"):
		return _blocked("本篇开场缺少实际 MAIN 父帧")
	var args: Dictionary = step["args"]
	if _film_entry("ot.op1", reference, step, "SOB_CODE", int(args["movie"]["call_offset"])).is_empty():
		return _blocked("开场影片合同与当前源位不符")
	var context := {"epoch": epoch, "phase": "entry", "G905": int(ot["flags"]["905"]),
		"pc": int(args["normal_new_game"]["source_gate"]), "parent": _opening_parent(parent)}
	var plan := _opening.plan(step, context)
	match plan.get("kind"):
		"replace_scene":
			return _complete_opening(reference, step, state, plan)
		"call_animated_op":
			var operation: Dictionary = plan["operation"]
			var opening_args := {
				"source": "OT", "scene": str(operation["module"]).get_slice(":", 1),
				"seen": int(ot["flags"]["368"]) != 0, "call": operation["call_offset"],
				"resume": operation["parent_resume_offset"]}
			if visit_id == "1" and reference.get("opening_custody_fresh_main_epoch") == epoch:
				opening_args["source_opening_fresh_epoch"] = epoch
			return _service(reference, step, state, epoch, visit_id, "ot-animated-opening", opening_args)
	return _blocked("本篇开场原门未通过")


func _begin_credits(reference: Dictionary, step: Dictionary, state: Dictionary,
		epoch: String, visit_id: String) -> Dictionary:
	if state["ot"]["parent"].get("epoch") != epoch:
		return _blocked("片尾缺少本篇当前父帧")
	var args: Dictionary = step["args"]
	var gate: Dictionary = args["original_gate"]
	var flags: Dictionary = state["ot"]["flags"]
	if int(flags[str(int(gate["global"]))]) != int(gate["equals"]):
		return _complete_credits(reference, step, state, false)
	var bank: Dictionary = args["child_seen_bank"]
	var seen := int(flags.get(_flag_key(int(bank["global"]), int(bank["array_index"])), 0)) != 0
	var child: Dictionary = args["child"]
	var film_id := "ot.credits." + str(child["scene"]).get_basename()
	var entry := _film_entry(film_id, reference, step, "SOB_CODE", int(child["h0"]))
	if entry.is_empty() or entry["resume"]["site"] != args["parent_resume"]["offset"]:
		return _blocked("原片尾合同与当前父续点不符")
	return _service(reference, step, state, epoch, visit_id, "ot-credits",
		{"source": child["source"], "scene": child["scene"], "seen": seen, "film_id": film_id,
			"call": child["h0"], "resume": args["parent_resume"]["offset"]})


func _begin_op2(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	var ot: Dictionary = state["ot"]
	if ot["parent"].get("epoch") != epoch:
		return _blocked("第二部开场影片缺少本篇当前父帧")
	var entry := _film_entry("ot.op2", reference, step, "SOB_CODE", 2724)
	if entry.is_empty() or entry["after_resume"]["scene"] != step["target"]["scene"]:
		return _blocked("第二部开场影片合同与当前源位不符")
	if int(ot["flags"]["905"]) != 0:
		return _complete_op2(reference, step, state, false)
	var next := state.duplicate(true)
	next["ot"]["flags"]["912"] = 1
	var settings: Dictionary = ot["settings"]
	if (int(settings["H5_4"]) & int(settings["H9_6_4"])) == 0:
		return _complete_op2(reference, step, next)
	var media: Dictionary = entry["media"]
	var volume := clampi(int(settings["H9_6_5"]), 0, 256)
	var centibels := -10000 if volume == 0 else int(-pow(17.2 - 0.0671875 * volume, 3))
	return _video(reference, step, next, epoch, visit_id, "ot-op2", media,
		int(ot["flags"].get("0:1", 0)) != 0, centibels, int(entry["resume"]["site"]))


func _complete_op2(reference: Dictionary, step: Dictionary, state: Dictionary, seen := true) -> Dictionary:
	var next := state.duplicate(true)
	if seen:
		next["ot"]["flags"]["0:1"] = 1
	next["ot"]["flags"]["708"] = 1
	next["ot"]["flags"]["912"] = 0
	next["ot"].erase("pending")
	return _jump(reference, step, step["target"], next)


func _complete_opening(reference: Dictionary, step: Dictionary, state: Dictionary, plan: Dictionary) -> Dictionary:
	var next := state.duplicate(true)
	var flags: Dictionary = next["ot"]["flags"]
	var resume: Dictionary = plan["resume"]
	flags["368"] = int(resume["G368_write"]["value"])
	flags["912"] = 0
	if plan.has("movie_seen_write"):
		_apply_writes(flags, [plan["movie_seen_write"]])
	next["ot"].erase("pending")
	return _jump(reference, step, plan["target"], next)


func _film_entry(id: String, reference: Dictionary, step: Dictionary, coordinate: String, site: int) -> Dictionary:
	var cursor := {"source": reference["source"], "scene": reference["scene"], "coordinate": coordinate, "site": float(site)}
	var entry: Dictionary = _film_entries.get(id, {})
	if id not in _film.find_at(cursor) or (entry.has("before_r07_step") and entry["before_r07_step"] != step["id"]):
		return {}
	return entry


func _opening_parent(frame: Dictionary) -> Dictionary:
	return {"source": frame["source"], "scene": frame["scene"], "epoch": frame["epoch"], "resume": frame["offset"]}


func _complete_credits(reference: Dictionary, step: Dictionary, state: Dictionary, fully_seen: bool) -> Dictionary:
	var args: Dictionary = step["args"]
	var next := state.duplicate(true)
	var flags: Dictionary = next["ot"]["flags"]
	var resume: Dictionary = args["parent_resume"]
	if fully_seen:
		_apply_writes(flags, [args["child_seen_bank"]])
	_apply_writes(flags, [resume["completion"], resume["clear"]])
	next["ot"].erase("pending")
	return _jump(reference, step, resume["target"], next)


func _close_route(reference: Dictionary, step: Dictionary, state: Dictionary,
		epoch: String, visit_id: String) -> Dictionary:
	var ot: Dictionary = state["ot"]
	var latch: Dictionary = ot.get("latch", {})
	if latch.get("visit_id") != visit_id:
		return _blocked("本篇收口需要同访次状态")
	var plan: Dictionary = _flow.plan_ot_route_close(epoch, reference["scene"], latch, ot["parent"], true)
	match plan.get("kind"):
		"jump":
			return _write_then_jump(reference, step, plan["target"], plan["writes"], state)
		"return":
			var fade:Dictionary=CLOSE_RETURN_FADES.get(reference.get("scene"),{})
			if not fade.is_empty() and fade.get("step")==step.get("id"):
				plan["original_fade"]={"when":{"global":864,"op":"ne","value":0},"fade_offset":fade.fade_offset,"wait_offset":fade.wait_offset,"duration_ms":fade.duration_ms}
			return _restore_main(reference, step, state, epoch, visit_id, plan)
	return _blocked("本篇收口原父帧或旗标不匹配")


func _scene_return(reference: Dictionary, step: Dictionary, state: Dictionary,
		epoch: String, visit_id: String) -> Dictionary:
	var ot: Dictionary = state["ot"]
	var plan: Dictionary = _flow.plan_ot_scene_return(epoch, reference["scene"], ot["flags"], ot["parent"], true)
	if plan.is_empty():
		return _blocked("本篇回返原父帧或旗标不匹配")
	return _restore_main(reference, step, state, epoch, visit_id, plan)


func _restore_main(reference: Dictionary, step: Dictionary, state: Dictionary,
		epoch: String, visit_id: String, plan: Dictionary) -> Dictionary:
	var parent: Dictionary = plan["parent"]
	if parent.get("scene") != "main.sob" or int(parent["offset"]) != 1984 or parent.get("epoch") != epoch:
		return _blocked("此原父回点尚未接入")
	var next := state.duplicate(true)
	_apply_writes(next["ot"]["flags"], plan["writes"])
	var effects := {"source": "OT", "scene": "main.sob", "resume": 1984, "reset_resume": 128,
		"sound_stop": plan.get("original_sound_stop", {}), "fade": {}}
	if next.ot.flags.get("864") is int and next.ot.flags["864"]!=0 and next.ot.flags.get("905") is int and next.ot.flags["905"]==0:
		effects["fade"] = plan.get("original_fade", {})
	return _service(reference, step, next, epoch, visit_id, "ot-main-reset", effects)


func _service(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String,
		service: String, args: Dictionary) -> Dictionary:
	args["service"] = service
	var entry: Dictionary = _film_entries.get(args.get("film_id", ""), {})
	if state.get("profile", {}).get("credits_presentation") == "subtitled_mp4":
		# R12 ships a separate Japanese Hiyoko master. Bind only its original Task7520 cue.
		if service=="ot-credits" and args.get("film_id")=="ot.credits.sr_02" and reference.get("scene")=="s02_15c.sob":
			var media:Dictionary=_film_entries.get("otv.ed.reference.S02_15C",{}).get("media",{})
			if media.get("source")=="OTV" and media.get("scene")=="S02_15C" and media.get("use_id")==598892 \
					and media.get("asset_key")=="loose::media/data/ED_hiyoko.usm" and media.get("site")=="Task7520:L9142" \
					and media.get("raw_sha256")=="6e0b77f06eb8a849babece5a503bf5f8e31745efe85fc7264eaf3b981b3cd5b0":
				args["credits_presentation"]="subtitled_mp4"
				args["adapter_id"]="same_character_japanese_ed"
				args["adapter_media"]=media.duplicate(true)
		for adapter: Dictionary in entry.get("adapters", []):
			if adapter.get("activation") == "explicit_product_selection" and adapter.get("id") == "same_character_subtitled_ed":
				args["credits_presentation"] = "subtitled_mp4"
				args["adapter_id"] = adapter["id"]
				args["adapter_media"] = adapter["media"].duplicate(true)
				break
	return _waiting(reference, step, state, epoch, visit_id, service, "service",
		{"command": "control.service", "args": args, "wait": "complete"})


func _video(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String,
		phase: String, media: Dictionary, seen: bool, centibels: int, resume: int) -> Dictionary:
	return _waiting(reference, step, state, epoch, visit_id, phase, "video", {
		"command": "video.play", "wait": "complete", "media": media.duplicate(true),
		"args": {"allow_first_escape": true, "seen": seen, "volume_centibels": centibels, "resume": resume}})


func _waiting(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String,
		phase: String, kind: String, action: Dictionary) -> Dictionary:
	var next := state.duplicate(true)
	var parent: Dictionary = next["ot"]["parent"]
	var id := "%s/%s/%s/%s" % [epoch, visit_id, step["id"], phase]
	var pending := {"phase": phase, "epoch": epoch, "visit_id": visit_id, "step": step["id"],
		"source": reference["source"], "scene": reference["scene"], "operation_id": id,
		"parent_frame_id": parent["stack_frame_id"], "media": action.get("media", {}),
		"adapter_id": action["args"].get("adapter_id", ""), "adapter_media": action["args"].get("adapter_media", {}),
		"seen": action["args"].get("seen", false)}
	next["ot"]["pending"] = pending
	if phase in CINEMATIC_PHASES:
		action["args"]["allow_player_skip"] = true
	for key: String in ["operation_id", "epoch", "visit_id"]:
		action["args"][key] = pending[key]
	return {"kind": kind, "state": next, "action": action, "operation_id": id, "epoch": epoch, "visit_id": visit_id}


func finish(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String,
		receipt: Dictionary) -> Dictionary:
	var ot: Dictionary = state.get("ot", {})
	var pending: Dictionary = ot.get("pending", {})
	if pending.is_empty():
		return {"kind": "unhandled"}
	if pending["scene"] != reference.get("scene") or pending["source"] != reference.get("source") \
			or pending["step"] != step.get("id") or pending["epoch"] != epoch or pending["visit_id"] != visit_id:
		return _blocked("等待原操作的场景或访次已经变化")
	for key: String in ["operation_id", "epoch", "visit_id"]:
		if receipt.get(key) != pending[key]:
			return _blocked("服务回执与当前原操作不匹配")
	if ot["parent"].get("stack_frame_id") != pending["parent_frame_id"] or ot["parent"].get("epoch") != epoch:
		return _blocked("服务结束后的原父帧不匹配")
	if receipt.get("released") != true:
		return _blocked("原操作未完成清理")
	var adapter: Dictionary = pending.get("adapter_media", {})
	if not adapter.is_empty() and (receipt.get("adapter_id") != pending["adapter_id"] \
			or receipt.get("asset_key") != adapter.get("asset_key") or receipt.get("use_id") != adapter.get("use_id")):
		return _blocked("同角色字幕片尾的影片身份没有通过验证")
	var status: String = receipt.get("state", "")
	var started: bool = receipt.get("did_start") == true
	var normal := status == "ended" and started
	var product_skip := _product_cinematic_skip(pending["phase"], receipt, started)
	var cancelled := status == "cancelled" and (started or product_skip)
	if cancelled and not product_skip and not adapter.is_empty() and receipt.get("cancel_input") != "escape" \
			and not (receipt.get("cancel_input") == "repeat" and pending["seen"]):
		return _blocked("同角色字幕片尾的原输入门不允许这次取消")
	match pending["phase"]:
		"ot-animated-opening":
			return _after_animation(reference, step, state, epoch, visit_id,receipt if normal else {}) if normal or cancelled \
				else _blocked("开场动画未返回")
		"ot-opening-page-custody":
			var return_plan:Dictionary=pending.get("opening_return_plan",{})
			if return_plan.get("kind")!="replace_scene" or return_plan.get("reason")!="setting_off":return _blocked("原OP画面托管续点未绑定")
			var completed:bool=normal and receipt.get("status")=="ot_opening_page_custody_complete" and receipt.get("terminal_source_pcs")==[16968,17008] and receipt.get("stage_instance") is int and receipt.get("source_scope",{}).get("scene")=="s00_00.sob" and receipt.get("source_scope",{}).get("visit_id")==visit_id
			var baseline:bool=status=="not_started" and not started and receipt.get("status")=="ot_opening_page_custody_baseline_unadmitted" and receipt.get("source_custody_completed")==false
			if not (completed or baseline):return _blocked("原OP画面托管未实际完成")
			var result:=_complete_opening(reference,step,state,return_plan)
			if completed and result.get("kind")=="jump":result["opening_page_custody"]=receipt.duplicate(true)
			return result
		"ot-op1", "ot-op2":
			var media: Dictionary = pending["media"]
			if receipt.get("asset_key") != media["asset_key"] or (media.has("use_id") and receipt.get("use_id") != media["use_id"]):
				return _blocked("影片回执素材身份不匹配")
			var open_error: bool = status == "native_open_error" and receipt.get("did_attempt_open") == true
			if not (normal or cancelled or open_error):
				return _blocked("影片未到可返回状态")
			if pending["phase"] == "ot-op2":
				if cancelled and not product_skip and receipt.get("cancel_input") != "escape" \
						and not (receipt.get("cancel_input") == "repeat" and int(ot["flags"]["0:1"]) != 0):
					return _blocked("第二部开场影片原输入门不允许这次取消")
				return _complete_op2(reference, step, state, started or not product_skip)
			if product_skip:
				return _resume_skipped_opening(reference, step, state, started)
			return _after_movie(reference, step, state, epoch, pending, receipt)
		"ot-credits":
			return _complete_credits(reference, step, state, normal) if normal or cancelled \
				else _blocked("原片尾未返回")
		"ot-post-choice-background-wait":
			var tail:Dictionary=pending.get("post_choice",{})
			var waited:bool=normal and receipt.get("status")=="ot_post_choice_wait_complete"
			var baseline:bool=status=="not_started" and not started and receipt.get("status")=="ot_post_choice_wait_baseline_unadmitted" and receipt.get("source_wait_completed")==false
			if not (waited or baseline) or reference.get("scene")!=POST_CHOICE_SCENE or step.get("id")!=POST_CHOICE_STEP or tail.is_empty() or receipt.get("source_pc")!=POST_CHOICE_WAIT_PC or receipt.get("row")!=tail.get("row"):
				return _blocked("原选择后等待未返回同一选项")
			var next:=state.duplicate(true)
			_apply_writes(next.ot.flags,tail.global_writes)
			next.ot.erase("pending")
			next.ot["last_choice"]={"epoch":epoch,"visit_id":visit_id,"scene":POST_CHOICE_SCENE,"step":POST_CHOICE_STEP,"row":tail.row,"h1":tail.h1,"ret":tail.ret}
			return {"kind":"jump","target":tail.target,"state":next,"edge_id":tail.edge_id,"profile":persistent_state(next)}
		"ot-gallery-replay-return":
			if not normal:return _blocked("回想父续点清理尚未完成")
			var row:=gallery_replay_row(state,epoch,visit_id)
			if row.is_empty():return _blocked("回想父帧已变化")
			var next:=state.duplicate(true)
			next.ot.erase("pending")
			next.ot.erase("replay_context")
			next.ot.parent={}
			# MAIN+1364 G910=0 -> +1428 F141060 -> +1444 jump +932 Gallery.
			# No normal GameReset/title/achievement writes. G892 remains source
			# word until ordinary initialization or new Gallery entry.
			return {"kind":"gallery_replay_return","state":next,"page":row.page,"index":row.index}
		"ot-main-reset":
			if not normal:
				return _blocked("本篇父场重置尚未完成")
			var title := _title_after_reset(state, epoch)
			if title.is_empty():
				return _blocked("原标题分流条件未确认")
			var next := state.duplicate(true)
			next["ot"].erase("pending")
			next["ot"]["parent"] = {}
			return {"kind": "end", "state": next, "title": title["scene"], "title_plan": title,
				"profile": persistent_state(next)}
	return _finish_extra(reference, step, state, epoch, visit_id, pending["phase"], normal, cancelled)


func _title_after_reset(state: Dictionary, epoch: String) -> Dictionary:
	return _flow.plan_ot_title_after_reset(epoch, state["ot"]["flags"], 128, true)


func _finish_extra(_reference: Dictionary, _step: Dictionary, _state: Dictionary, _epoch: String,
		_visit_id: String, _phase: String, _normal: bool, _cancelled: bool) -> Dictionary:
	return _blocked("未知的本篇等待服务")


func _opening_normal_custody_receipt(r:Dictionary)->bool:
	if r.get("state")!="ended" or r.get("did_start")!=true or r.get("released")!=true or r.get("input_released")!=true or r.get("source_opening_source_sha256")!="55deed6d868e0dc4064da2956e089b95fc76c0bfd9c1b3abe3ef0de6f07fd444" or r.get("source_opening_pcs")!=OPENING_CUSTODY_PCS or r.get("source_opening_stage_pcs")!=OPENING_CUSTODY_STAGE_PCS or r.get("source_opening_input_breaks")!=[]:
		return false
	var waits:Variant=r.get("source_opening_waits_ms")
	var voices:Variant=r.get("source_opening_voice_receipts")
	if not waits is Array or waits.size()!=40 or not voices is Array or voices.size()!=36:return false
	for w:Variant in waits:
		if not w is int or w<0:return false
	for voice:Variant in voices:
		if not voice is Dictionary or voice.get("ok")!=true or not voice.get("h668_word") is int:return false
		if voice.h668_word==0 and (not voice.get("h613_ms") is int or voice.h613_ms<=0):return false
	return true

func _after_animation(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String, source_receipt:Dictionary={}) -> Dictionary:
	var ot: Dictionary = state["ot"]
	var args: Dictionary = step["args"]
	var plan := _opening.plan(step, {"epoch": epoch, "phase": "animation_return",
		"parent": _opening_parent(ot["parent"]), "pc": args["animated_op"]["parent_resume_offset"],
		"animation_completed": true, "animation_epoch": epoch, "settings": ot["settings"],
		"media": {"asset_key": step["media"]["asset_key"], "ready": true}})
	match plan.get("kind"):
		"replace_scene":
			# Exact normal source child + actual movie setting-off branch;
			# existing legacy/skip/seek route continues without a custody claim.
			if plan.get("reason")=="setting_off" and reference.get("opening_custody_fresh_main_epoch")==epoch and visit_id=="1" and ot.flags.get("905")==0 and ot.flags.get("864")==0 and _opening_normal_custody_receipt(source_receipt):
				var custody:=_service(reference,step,state,epoch,visit_id,"ot-opening-page-custody",{"source":"OT","scene":"s00_00.sob","source_op_sha256":"55deed6d868e0dc4064da2956e089b95fc76c0bfd9c1b3abe3ef0de6f07fd444","terminal_source_pcs":[16968,17008],"movie_return_reason":"setting_off","opening_operation_id":source_receipt.get("operation_id"),"fresh_main_epoch":epoch,"fresh_visit_id":visit_id})
				custody.state.ot.pending["opening_return_plan"]=plan.duplicate(true)
				return custody
			return _complete_opening(reference, step, state, plan)
		"play_movie":
			var next := state.duplicate(true)
			_apply_writes(next["ot"]["flags"], [plan["selection_write"]])
			return _video(reference, step, next, epoch, visit_id, "ot-op1", step["media"],
				int(ot["flags"]["0"]) != 0, int(plan["volume_centibels"]), int(args["movie"]["parent_resume_offset"]))
	return _blocked("开场影片原选片条件未确认")


func _product_cinematic_skip(phase: String, receipt: Dictionary, started: bool) -> bool:
	if phase not in CINEMATIC_PHASES:
		return false
	if receipt.get("state") != "cancelled" or receipt.get("cancel_input") != "player_skip":
		return false
	if started or (receipt.get("did_attempt_open") == true and receipt.get("abandoned_before_start") == true):
		return true
	# The @668 child may hold the opening player before presenting a line.
	# The separate @756 MP4 keeps its existing attempted-open check.
	return phase == "ot-animated-opening" and receipt.get("did_start") == false \
		and receipt.get("source_opening_entered") == true \
		and receipt.get("source_opening_source_sha256") == "55deed6d868e0dc4064da2956e089b95fc76c0bfd9c1b3abe3ef0de6f07fd444" \
		and receipt.get("released") == true and receipt.get("input_released") == true


func _resume_skipped_opening(reference: Dictionary, step: Dictionary, state: Dictionary, started: bool) -> Dictionary:
	var args: Dictionary = step["args"]
	var resume: Dictionary = args["resumed_source"]
	var plan := {"resume": resume, "target": resume["target"]}
	if started:
		plan["movie_seen_write"] = args["movie"]["cleanup"]["finish_flag"]
	return _complete_opening(reference, step, state, plan)


func _after_movie(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String,
		pending: Dictionary, receipt: Dictionary) -> Dictionary:
	var ot: Dictionary = state["ot"]
	var event := {"epoch": epoch, "generation": pending["operation_id"], "asset_key": receipt["asset_key"],
		"state": receipt["state"], "did_start": receipt.get("did_start"),
		"did_attempt_open": receipt.get("did_attempt_open"), "original_cleanup_completed": receipt["released"],
		"new_escape": receipt.get("cancel_input") == "escape",
		"old_G0_movie_seen": int(ot["flags"]["0"]) != 0,
		"new_repeat_input": receipt.get("cancel_input") == "repeat"}
	var plan := _opening.plan(step, {"epoch": epoch, "phase": "movie_wait", "parent": _opening_parent(ot["parent"]),
		"media_generation": pending["operation_id"], "media_event": event})
	if plan.get("kind") != "replace_scene":
		return _blocked("原影片等待条件尚未完成")
	return _complete_opening(reference, step, state, plan)


func after_line(reference: Dictionary, step: Dictionary, state: Dictionary,
		epoch: String, visit_id: String) -> Dictionary:
	if reference.get("source") != "OT":
		return {"kind": "unhandled"}
	var gate: Dictionary = PRE_MENU_GATES.get(reference["scene"], {})
	if gate.is_empty() or step.get("id") != gate["branch_line"]:
		return {"kind": "unhandled"}
	if _pre_menu_selector(state, reference["scene"], epoch, visit_id) != 1:
		return _blocked("本篇无选单支的原入场状态已失效")
	var scene: Dictionary = _store.load_scene("OT", gate["target"])
	if scene.is_empty():
		return _blocked("本篇无选单支缺少原具名后继")
	var next := state.duplicate(true)
	var flags: Dictionary = next["ot"]["flags"]
	flags[str(gate["completion"])] = 1
	flags["912"] = 0
	var target := {"source": "OT", "scene": gate["target"], "step": scene["entry"]}
	var edge := "OT:%s@SOB_CODE:%d:jump:OT:%s" % [reference["scene"], gate["h1"], gate["target"]]
	return {"kind": "jump", "target": target, "state": next, "edge_id": edge,
		"profile": persistent_state(next)}


func _write_then_jump(reference: Dictionary, step: Dictionary, target: Dictionary, writes: Array,
		state: Dictionary) -> Dictionary:
	var next := state.duplicate(true)
	_apply_writes(next["ot"]["flags"], writes)
	return _jump(reference, step, target, next)


func _jump(reference: Dictionary, step: Dictionary, target: Dictionary, state: Dictionary) -> Dictionary:
	var loaded: Dictionary = _store.load_scene(reference["source"], reference["scene"])
	var checked: Dictionary = {}
	if step["kind"] == "jump":
		checked = _store.next_reference(loaded, step["id"])
	else:
		for candidate: Dictionary in step.get("candidates", []):
			if candidate["source"] == target["source"] and candidate["scene"] == target["scene"] \
					and (not target.has("step") or candidate.get("step") == target["step"]):
				checked = _store.accept_host_target(loaded, step["id"], candidate)
				break
	if checked.is_empty():
		return _blocked("目标不在正式原控制合同中 " + step["id"])
	return {"kind": "jump", "target": checked, "state": state, "profile": persistent_state(state)}


func _apply_writes(flags: Dictionary, writes: Array) -> void:
	for write: Dictionary in writes:
		var index := int(write.get("index", write.get("global", -1)))
		var slot := int(write.get("array_index", write.get("slot", 0)))
		if write.has("source_pc"):
			slot = int(write.get("offset", 0)) >> 2
		flags[_flag_key(index, slot)] = int(write["value"]) & 0xffffffff


func _flag_key(index: int, slot: int) -> String:
	return str(index) if slot == 0 else "%d:%d" % [index, slot]


func _signed(word: int) -> int:
	return word if word < 0x80000000 else word - 0x100000000


func _blocked(reason: String) -> Dictionary:
	return {"kind": "blocked", "error": reason, "reason": reason}
