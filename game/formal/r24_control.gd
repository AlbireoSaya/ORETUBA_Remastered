extends RefCounted
## Narrow controller for the admitted R23A -> R24 original source window.

const Story := preload("res://formal/r24_story.gd")
const Progress := preload("res://formal/flow_product_progress.gd")
const KEY := "r24_coda"
const SHARED_GATE_ROUTES := {"1": ["asuka", "kyo"], "2": ["hiyoko"]}
const EDGE := "OTR:s03_23a.tob@TOB:5231:jump:OTR:s03_24.tob"
const SERVICE := "otr-r24-source"
const COMMAND := "otr.r24_source"
var story := Story.new()
var enabled := false


func configure(data: String, store: Object) -> void:
	enabled = FileAccess.file_exists(data.path_join("otr-r24/source-evidence.json")) and story.prepare(data,store)


func projection(scene: Dictionary) -> Dictionary:
	return story.project_scene(scene) if enabled else {}


## Only pass this view at the same-source R23A @5231 gate. An earned
## completed shared closing supplies the R writer's contribution when the
## raw R word is zero. Never replace an existing nonzero raw R value.
func gate_view(flags: Dictionary, profile: Dictionary) -> Dictionary:
	var result := {}
	for word: String in ["1","2","609","734"]:
		if not flags.get(word) is int:
			return {}
		result[word] = flags[word]
	var source_completion := {"1":"","2":""}
	for word: String in SHARED_GATE_ROUTES:
		if result[word] != 0:
			continue
		for route: String in SHARED_GATE_ROUTES[word]:
			if Progress.has_return(route, profile):
				result[word] = 1
				source_completion[word] = route
				break
	return {"flags":result,"completed_shared_routes":source_completion,
		"cache":int((result["1"] & result["2"] & int(result["609"] == 0)) == 0)}


func _preserved_gate(recorded: Variant, flags: Dictionary, profile: Dictionary) -> Dictionary:
	var current := gate_view(flags, profile)
	if (current.is_empty() or current.cache != 0 or not recorded is Dictionary or recorded.size() != 3
			or not recorded.get("cache") is int or recorded.cache != current.cache
			or not recorded.get("flags") is Dictionary or recorded.flags.size() != 4
			or not recorded.get("completed_shared_routes") is Dictionary or recorded.completed_shared_routes.size() != 2):
		return {}
	for word: String in current.flags:
		if not recorded.flags.get(word) is int or recorded.flags[word] != current.flags[word]:
			return {}
	for word: String in SHARED_GATE_ROUTES:
		var route: Variant = recorded.completed_shared_routes.get(word)
		if not route is String:
			return {}
		if route.is_empty():
			if flags[word] != current.flags[word]:
				return {}
		elif (flags[word] != 0 or current.flags[word] != 1 or route not in SHARED_GATE_ROUTES[word]
				or not Progress.has_return(route, profile)):
			return {}
	return recorded.duplicate(true)


func _legacy_close_gate(r: Dictionary, coda: Dictionary, owner: Dictionary) -> Dictionary:
	var flags: Dictionary = r.flags
	var source_return: Variant = r.get("sr05_return")
	# The former R23A latch came entirely from the R bank. The saved cache
	# alone is insufficient, and later shared completions cannot create it.
	if (not coda.get("cache") is int or coda.cache != 0 or not flags.get("718") is int or flags["718"] != 0
			or coda.get("stage_visit") != owner.visit_id or not coda.get("r_visit") is String
			or not coda.r_visit.is_valid_int() or not owner.visit_id.is_valid_int()
			or int(coda.r_visit) < 1 or str(int(coda.r_visit) + 1) != owner.visit_id
			or not source_return is Dictionary or source_return.get("epoch") != owner.epoch
			or source_return.get("pc") != 24928):
		return {}
	var raw := gate_view(flags, {})
	return raw if raw.get("cache") == 0 and raw.flags["734"] == 0 else {}


func admit(control, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	if not enabled or not control._verified_named_pair(Story.R23,5231,Story.R24,146):
		return _block("R24 原名跳转或同版演出缺失")
	var parent: Dictionary = state.ot.parent
	var coda: Dictionary = state.otr.coda
	var owner := {"epoch":epoch,"visit_id":visit_id,"source_owner":state.otr.get("owner",""),
		"frame_id":parent.get("stack_frame_id","")}
	if parent.get("epoch") != epoch or not coda.get("r_visit") is String or not control._native_donor_ready(Story.R23,5179):
		return _block("R24 的原进场须承接已关闭的 R23A 与原父")
	var gate := {}
	if coda.has("r24_original_gate"):
		gate = _preserved_gate(coda.r24_original_gate, state.otr.flags, state.get("profile", {}))
	elif control._is_r_active(state, epoch) and control._verified_named_pair("s03c_20a.tob", 16588, Story.R23, 158):
		gate = _legacy_close_gate(state.otr, coda, owner)
	if gate.is_empty():
		return _block("R24 的共享完成事实与原R旗在等待期间发生变化")
	# Called only inside successfully validated _finish_extra(otr-23a-close).
	var proof := owner.merged({"service":"otr-23a-close","normal":true,"source_stage_site":4996,"source_audio_site":5013})
	var plan := story.admit_from_23a(coda,gate.flags,owner,proof)
	if plan.is_empty():
		return _block("R24 普通入口源旗或等待不一致")
	var next := state.duplicate(true)
	next.ot.erase("pending")
	next.otr.flags.merge(plan.writes,true)
	next.otr.coda["r24_original_gate"] = gate.duplicate(true)
	next.otr[KEY] = {"frame":plan.frame,"phase":"offered","original_gate":gate}
	return {"kind":"jump","state":next,"target":plan.target,
		"resolved":{"source":"OTR","scene":Story.R24,"step":"r24:146"},"edge_id":EDGE,
		"r24_source_transfer":owner.merged({"pc":5231,"target":146})}


func enter(reference: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	var previous: Dictionary = state.otr.get(KEY,{})
	var cursor: Dictionary = reference.get("native_cursor",{})
	if not enabled or previous.get("phase") != "offered" or cursor.is_empty() or cursor.get("coordinate") != "TOB_FILE" \
			or cursor.get("site") != 146 or reference.get("step") != "r24:146":
		return _block("R24 缺少合法的具名原入场")
	var next := state.duplicate(true)
	var run: Dictionary = next.otr[KEY]
	var frame: Dictionary = run.frame
	frame["body_visit"] = visit_id
	var owner := _cursor(next,epoch,visit_id,203)
	var begin := story.start_body(frame,owner,next.otr.flags)
	if begin.is_empty():
		return _block("R24 原入场条件未完成")
	next.otr.flags.merge(begin.writes,true)
	run["prelude"] = begin.executed
	run["phase"] = "live"
	run["next"] = 0
	run["step_order"] = []
	run["source_wait_order"] = []
	return {"kind":"continue","state":next}


func offer(control, reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	var pc: int = int(step.get("r24_pc", -1))
	var run: Dictionary = state.otr.get(KEY,{})
	if not _position(run,state,epoch,visit_id,pc):
		return _block("R24 原指令与当前访次或顺序不符")
	if step.get("kind") == "line" and run.get("voice_armed_at") == pc:
		return {"kind":"unhandled"}
	var cursor := _cursor(state,epoch,visit_id,pc)
	var args := {"cursor":cursor,"frame":run.frame.duplicate(true)}
	if step.get("kind") == "line":
		args["voice"] = story.line_voice(pc)
	var device := {"command":COMMAND,"id":step.id,"wait":"complete","args":args}
	if int(story.at(pc).op) in Story.ORIGINAL_AUDIO:
		device["otr_source_audio_context"] = cursor.merged({"schema":"otr-source-audio-context/1",
			"source_owner_admitted":true})
	return control._waiting(reference,step,state,epoch,visit_id,SERVICE,"action",device)


func finish(control, reference: Dictionary, step: Dictionary, state: Dictionary,
		epoch: String, visit_id: String, receipt: Dictionary) -> Dictionary:
	var run: Dictionary = state.otr.get(KEY,{})
	var pending: Dictionary = state.ot.get("pending",{})
	var pc: int = int(step.get("r24_pc", -1))
	if not _position(run,state,epoch,visit_id,pc) or pending.get("phase") != SERVICE or pending.get("step") != step.id \
			or pending.get("epoch") != epoch or pending.get("visit_id") != visit_id or pending.get("source") != "OTR" \
			or pending.get("scene") != Story.R24 or pending.get("parent_frame_id") != run.frame.frame_id \
			or receipt.get("operation_id") != pending.get("operation_id") or receipt.get("epoch") != epoch \
			or receipt.get("visit_id") != visit_id or receipt.get("r24_source_pc") != pc \
			or receipt.get("r24_source_sha256") != story.at(pc).get("sha256") or receipt.get("r24_frame") != run.frame.frame_id \
			or receipt.get("ok") != true or receipt.get("state") != "ended" or receipt.get("did_start") != true \
			or receipt.get("released") != true:
		return _block("R24 演出未从同一原位返回：%s" % str(receipt.get("status","")))
	var next := state.duplicate(true)
	next.ot.erase("pending")
	var live: Dictionary = next.otr[KEY]
	if step.get("kind") == "line":
		if receipt.get("voice_sha256") != story.line_voice(pc).get("sha256"):
			return _block("R24 台词原音回执不同")
		live["voice_armed_at"] = pc
		return {"kind":"continue","state":next}
	if pc != Story.TAIL_GATE:
		live.next += 1
		return {"kind":"continue","state":next}
	if receipt.get("actual_release") != true or receipt.get("status") != "r24_source_stage_audio_released":
		return _block("R24 原尾的声画设备仍占用")
	var owner := _cursor(next,epoch,visit_id,pc)
	var flags: Dictionary = next.otr.flags
	var ret := 6997 if flags.get("734") != 0 else 7063
	var body := owner.merged({"public_scene":Story.OT_BODY,"step_order":live.step_order,
		"source_wait_order":live.source_wait_order,"last_wait_sha256":live.get("last_wait_sha256","")})
	var tail := owner.merged({"original_gate":Story.TAIL_GATE,"stage_audio_released":true,
		"return_site":ret,"return_sha256":story.at(ret).sha256})
	var return_plan := story.retire(live.frame,flags,owner,body,tail)
	if return_plan.is_empty():
		return _block("R24 原正文或尾场释放不能签原回父")
	live["phase"] = "retired"
	live["return_site"] = ret
	flags.merge(return_plan.writes,true)
	if return_plan.role == "gallery":
		return {"kind":"r24_restore_original_gallery_frame","state":next,"r24_return":return_plan}
	next.otr.coda["return"] = {"epoch":epoch,"visit_id":visit_id,"site":ret,"source_stack_depth":0,"vm_return_value":0}
	return control._restore_main(reference,step,next,epoch,visit_id,{"parent":next.ot.parent,"writes":[]})


func after_line(step: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	var pc := int(step.get("r24_pc", -1))
	var run: Dictionary = state.otr.get(KEY,{})
	if not _position(run,state,epoch,visit_id,pc) or run.get("voice_armed_at") != pc:
		return _block("R24 本句原阅读等待与当前原访次不符")
	var pin: Dictionary = step.get("r24_read",{})
	var next := state.duplicate(true)
	var live: Dictionary = next.otr[KEY]
	live.erase("voice_armed_at")
	live.step_order.append(pin.public_step)
	live.source_wait_order.append(pin.wait)
	live["last_wait_sha256"] = pin.wait_sha256
	live.next += 1
	return {"kind":"continue","state":next}


func _position(run: Dictionary, state: Dictionary, epoch: String, visit: String, pc: int) -> bool:
	var frame: Dictionary = run.get("frame", {})
	return pc >= Story.TITLE_SITE and run.get("phase") == "live" and frame.get("epoch") == epoch \
		and frame.get("body_visit") == visit and frame.get("source_owner") == state.otr.get("owner") \
		and frame.get("frame_id") == state.ot.parent.get("stack_frame_id") and run.get("next") == story.ordinal(pc)


func _cursor(state: Dictionary, epoch: String, visit: String, pc: int) -> Dictionary:
	return {"source":"OTR","scene":Story.R24,"site":pc,"source_pc":pc,"record_sha256":story.at(pc).get("sha256"),
		"epoch":epoch,"visit_id":visit,"source_owner":state.otr.get("owner"),"frame_id":state.ot.parent.get("stack_frame_id"),
		"actual_source_owner":true,"actual_source_cursor":true}


func _block(reason: String) -> Dictionary:
	return {"kind":"blocked","reason":reason}
