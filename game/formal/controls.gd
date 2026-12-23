extends "res://formal/controls_ot.gd"
const Manuscript := preload("res://formal/manuscript.gd")
const Refusal := preload("res://formal/otr_refusal.gd")

const AyaPlanner = preload("res://formal/vendor/otr_aya_runtime.gd")
const AYA_PREDECESSORS := ["s03_08c2.sob", "s03_09a2.sob", "s03c_01a.sob", "s03c_01b.sob", "s03c_01c.sob"]
const AYA_PAIRED_CHOICES := ["s03_03b.sob", "s03_03i.sob", "s03_05c.sob"]
const AYA_ACCEPTED_SUFFIX := "line-code-12496-index-0"
const R23_PAUSE_SHA256 := "934486c4d78af7787df6043fb9894f90d196bbb58f30fd3ddfa2c646ac72006a"
const R23_PAUSE_WAIT_SHA256 := "f46e2ce56b6469eac33885cb54f0283ba3e7350554ffd6fd42c86e66d54da27b"

var _aya := AyaPlanner.new()
var _r24 := preload("res://formal/r24_control.gd").new()
var _donor_root := ""
var _donor_sections:Variant
var _donors: Dictionary = {}
var _donor_transitions: Dictionary = {}

func configure(store: Object, flow: Object, flow_root: String) -> Dictionary:
	var configured := super.configure(store, flow, flow_root)
	if configured.get("ok") != true:
		return configured
	_donor_root = flow_root.path_join("..").simplify_path()
	_r24.configure(_donor_root, store)
	var path := _donor_root.path_join("otr-cursor-receipts.json")
	if FastArchive.file_exists(path):
		var source:Variant=preload("res://fast/sections.gd").open(path)
		if source!=null and source.field("schema")=="otr-cursor-receipts/1":
			_donor_sections=source
			for transition:Dictionary in source.field("transitions"):
				var pair:="%s:%d" % [transition["origin_scene"], int(transition["origin_site"])]
				_donor_transitions[pair]=transition
			return configured
		_donor_sections=null
		var manifest: Variant = preload("res://fast/ledger.gd").document(path)
		if manifest is Dictionary and manifest.get("schema") == "otr-cursor-receipts/1":
			for row: Dictionary in manifest.get("modules", []):
				if row.get("source") == "OTR" and row.get("scene") is String:
					_donors[row["scene"]] = row
			for transition: Dictionary in manifest.get("transitions", []):
				var key := "%s:%d" % [transition["origin_scene"], int(transition["origin_site"])]
				_donor_transitions[key] = transition
	return configured



func _verified_named_pair(origin: String, site: int, target: String, target_site: int) -> bool:
	var pair: Dictionary = _donor_transitions.get("%s:%d" % [origin, site], {})
	if pair.get("target_scene") != target:
		return false
	var expected := int(pair.get("target_site", -1))
	if target_site > 0 and expected != target_site:
		return false
	return _native_donor_ready(origin, site) and _native_donor_ready(target, expected)


func _native_donor_ready(scene: String, site: int, expected_sha := "") -> bool:
	var record: Dictionary = _donor_sections.find_scene(scene) if _donor_sections!=null else _donors.get(scene, {})
	var relative: String = record.get("file", "")
	if not relative.begins_with("otr-donors/") or relative.contains("..") or relative.contains("\\"):
		return false
	var path := _donor_root.path_join(relative)
	if not FastArchive.file_exists(path) or FastArchive.get_sha256(path) != record.get("sha256"):
		return false
	var file := FastArchive.open_read(path)
	if file == null:
		return false
	var matched := false
	for window: Dictionary in record.get("windows", []):
		if int(window.get("site", -1)) != site:
			continue
		var offset := int(window.get("offset", -1))
		var length := int(window.get("length", 0))
		if offset < 0 or length <= 0 or offset + length > file.get_length():
			break
		file.seek(offset)
		var hash := HashingContext.new()
		hash.start(HashingContext.HASH_SHA256)
		hash.update(file.get_buffer(length))
		var actual := hash.finish().hex_encode()
		matched = actual == window.get("sha256") and (expected_sha.is_empty() or actual == expected_sha)
		break
	file.close()
	return matched





func r24_projection(scene: Dictionary) -> Dictionary:
	return _r24.projection(scene)


func persistent_state(state: Dictionary) -> Dictionary:
	var profile := super.persistent_state(state)
	for word: String in ["179", "180", "577"]:
		if state.get("otr", {}).get("flags", {}).get(word) == 1:
			profile.otr_flags[word] = 1
	return profile


func enter(reference: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	if reference.get("source") == "OTR" and reference.get("scene") == "s03_24.tob" and _r24.enabled:
		return _r24.enter(reference,state,epoch,visit_id)
	if reference.get("source") == "OTR" and reference.get("scene") == "s03_23a.tob":
		return _r_coda_entry(reference, state, epoch, visit_id)
	if _r_coda_owns(reference, state, epoch):
		return {"kind": "continue"}
	if Refusal.owns(reference) and not Refusal.accepted(state, epoch):
		return _blocked("亚衣拒绝支需要同世代原选择")
	var base := super.enter(reference, state, epoch, visit_id)
	if base.get("kind") == "blocked":
		return base
	var scene: String = reference["scene"]
	var source: String = reference["source"]
	var next: Dictionary = base.get("state", state)
	if source == "OT" and scene in AYA_PREDECESSORS:
		next = next.duplicate(true)
		var r: Dictionary = next["otr"]
		var previous: Array = r.get("early_path", [])
		if scene == AYA_PREDECESSORS[0]:
			previous = []
		if previous.size() < AYA_PREDECESSORS.size() and scene == AYA_PREDECESSORS[previous.size()]:
			previous.append(scene)
			r["early_path"] = previous
		return {"kind": "continue", "state": next}
	if source == "OTR" and scene == "s03c_01d1.tob":
		var accepted: Dictionary = next["otr"].get("r_01d", {})
		if not _is_r_active(next, epoch) or accepted.get("row") != 0:
			return _blocked("亚衣接受支需要同世代原选择")
		var shared: Dictionary = _store.load_scene("OT", "s03c_01d.sob")
		var suffix: Dictionary = _store.step_at(shared, AYA_ACCEPTED_SUFFIX)
		if suffix.get("kind") != "line":
			return _blocked("亚衣接受支未找到同源证据对齐的中文续段")
		next = next.duplicate(true)
		next["otr"]["d1_body"] = {"epoch": epoch, "r_visit": visit_id, "native_entry": reference["step"]}
		return {"kind": "jump", "state": next, "target": {"source": "OT", "scene": shared["scene"], "step": suffix["id"]}}
	return base


func resolve(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	if Refusal.owns(reference) and step.get("command") == "otr.refusal_write":
		var word: String = step.args.word
		if not Refusal.accepted(state, epoch) or Refusal.WRITES.get(step.id) != word:
			return _blocked("亚衣拒绝支原标记与选项不一致")
		if word == "577" and state.otr.get("d2_wait") != {"epoch": epoch, "visit_id": visit_id, "pc": 3822}:
			return _blocked("亚衣拒绝支末句没有确认")
		var marked := state.duplicate(true)
		marked.otr.flags[word] = 1
		return {"kind":"continue", "state":marked}
	var resolver: String = step.get("resolver", "")
	var source: String = reference["source"]
	var r: Dictionary = state["otr"]
	if reference.get("source") == "OTR" and reference.get("scene") == "s03_24.tob" and step.get("otr_r24_coda_v2") == true:
		return _r24.offer(self,reference,step,state,epoch,visit_id)
	if _r_coda_owns(reference, state, epoch):
		if step["id"] in ["g08:ot_s03_23a:stage[1]", "g08:ot_s03_23a:stage[2]"]:
			# This scene consumes the exact R after-body presentation below.
			return {"kind": "continue"}
		if resolver == "ot.three_route_close":
			return _r_coda_close(reference, step, state, epoch, visit_id)
	match resolver:
		"otr.ai_choice_01d":
			return _original_01d_menu(reference, step, state, epoch, visit_id)
		"otr.ai_rejoin_ot_shared_after_native":
			if not Refusal.owns(reference) or not Refusal.accepted(state, epoch) \
					or r.get("d2_wait") != {"epoch": epoch, "visit_id": visit_id, "pc": 3822}:
				return _blocked("亚衣拒绝支原位台词等待未完成")
			return _r_rejoin(reference, step, state)
		"otr.ai_01d_handoff_or_ot_continue":
			var body: Dictionary = r.get("d1_body", {})
			if body.get("epoch") == epoch:
				if r.get("d1_wait") != {"epoch": epoch, "visit_id": visit_id, "pc": 15544}:
					return _blocked("亚衣接受支共同正文未完成")
				var donor: Dictionary = _store.load_scene("OTR", "s03c_01d1.tob")
				var tail: Dictionary = donor.get("steps", [{}])[-1]
				if tail.get("resolver") != "otr.ai_rejoin_ot_shared_after_native":
					return _blocked("亚衣接受支原具名接回口缺失")
				return _r_rejoin({"source": "OTR", "scene": donor["scene"]}, tail, state)
		"otr.ai_04b_at_normal_wait":
			return _r_04b_cut(reference, step, state, epoch, visit_id)
		"otr.ai_04b_dispatch", "otr.ai_06j1_or_ot_original":
			if _is_r_active(state, epoch):
				return _r_guard_tail(reference, step, state, epoch, visit_id)
		"otr.ai_04b1_canonical_slice":
			if not _is_r_active(state, epoch):
				return _blocked("亚衣 04B1 缺少当前分支所有者")
			return _service(reference, step, state, epoch, visit_id, "otr-04b-reconcile",
				{"source": "OTR", "scene": reference["scene"], "native_body_at": step["args"]["native_entry_at"],
					"source_interval": step["args"]["resume_ot_public_services"]["between_last_and_first_text"]})
		"otr.ai_04c_canonical_body":
			if not _is_r_active(state, epoch) or int(r["flags"]["734"]) != 0:
				return _blocked("亚衣 04C 原普通入口条件未确认")
			return _service(reference, step, state, epoch, visit_id, "otr-04c-open",
				{"source": "OTR", "scene": reference["scene"], "native_entry_at": step["args"]["native_entry_at"],
					"fresh": true, "wait_at": 2023})
		"otr.ai_04b1_tail_or_ot_original":
			if _is_r_active(state, epoch):
				var live := _r_live(reference, state, epoch, visit_id, 59352, true)
				var active: Dictionary = r.get("active_04b1", {})
				var expected: Dictionary = step["args"]["require_actual_native_r_tail"]
				if active.get("epoch") != epoch or active.get("loaded") != "s03c_04b1.tob":
					return _blocked("亚衣 04B1 共同后段尚未实际装入")
				var observed := _r_named(live, active["loaded"], int(expected["record"]),
					expected["target"], int(expected["target_offset"]))
				var plan: Dictionary = _aya.plan_accepted_04b_tail(step, live, observed)
				return _r_jump_plan(reference, step, plan, state)
		"otr.ai_19a_after_sr05":
			if not _is_r_active(state, epoch):
				return _blocked("亚衣片尾缺少当前路线状态")
			var entry := _film_entry("otr.credits.sr_05", reference, step, "TOB_FILE", 24735)
			if entry.is_empty():
				return _blocked("亚衣原片尾的父调用合同无法核对")
			return _service(reference, step, state, epoch, visit_id, "otr-credits",
				{"source": "OTR", "scene": "sr_05.sob", "film_id": "otr.credits.sr_05",
					"call": entry["trigger"]["site"], "resume": entry["resume"]["site"],
					"seen": int(r["flags"]["10:5"]) == 1})
		"otr.ai_20a_named_continuation":
			return _r_20a_tail(reference, step, state, epoch)
		"otr.ai_23a_coda_branch", "otr.ai_24_source_frame_return":
			return _blocked("亚衣闭幕的两处公共场正文及原回父位置仍需合成回执")
	if step.get("command") == "flow.r_aya" and source == "OT":
		return _capture_r(reference, step, state, epoch, visit_id)
	if source == "OT" and reference["scene"] == "s03c_04c.sob" and step.get("kind") == "jump" \
			and _is_r_active(state, epoch):
		var active: Dictionary = r.get("active_04c", {})
		if active.get("epoch") != epoch or not _verified_named_pair("s03c_04c.tob", 23254, "s03c_05a.tob", 330):
			return _blocked("亚衣 04C 缺少原起始或具名接续回执")
		return _write_then_jump(reference, step, step["target"], step.get("source_state", {}).get("staged_writes", []), state)
	return super.resolve(reference, step, state, epoch, visit_id)


func choose(reference: Dictionary, step: Dictionary, choice_id: String, state: Dictionary,
		epoch: String, visit_id: String) -> Dictionary:
	if step.get("resolver") == "otr.ai_choice_01d":
		return _choose_01d(reference, step, choice_id, state, epoch, visit_id)
	var plan := super.choose(reference, step, choice_id, state, epoch, visit_id)
	if plan.get("kind") != "jump":
		return plan
	var next: Dictionary = plan["state"]
	var r: Dictionary = next["otr"]
	var scene: String = reference["scene"]
	var row: int = next["ot"]["last_choice"]["row"]
	if scene in AYA_PAIRED_CHOICES:
		r.get_or_add("common_choices", {})[scene] = {"row": row, "epoch": epoch, "visit_id": visit_id}
	if scene == "s04_05i.sob" and _is_r_active(state, epoch):
		var loaded: Dictionary = _store.load_scene(reference["source"], scene)
		var cue := _native(loaded, "r-aya-paired-05i-21940")
		var live := _r_live(reference, state, epoch, visit_id, 21940, true)
		var accepted := {"epoch": epoch, "visit": visit_id, "r_owner": r["owner"],
			"scene": "s04_05i.tob", "pc": 26979, "accepted": true, "result_slot": 752, "row": row}
		var paired: Dictionary = _aya.plan_paired_05i(cue, live, row, accepted)
		if paired.get("kind") != "paired_choice":
			return _blocked("该行未获亚衣原菜单接受")
		r["r_05i"] = paired["r_05i"]
		r["flags"]["752"] = row
	return plan


func after_line(reference: Dictionary, step: Dictionary, state: Dictionary,
		epoch: String, visit_id: String) -> Dictionary:
	var scene: String = reference["scene"]
	var id: String = step["id"]
	if reference.get("source") == "OTR" and scene == "s03_24.tob" and step.get("otr_r24_coda_v2") == true:
		return _r24.after_line(step,state,epoch,visit_id)
	if id == "line-66" and _r_coda_owns(reference, state, epoch):
		var next := state.duplicate(true)
		next["otr"]["coda"]["body_done"] = true
		next["otr"]["coda"]["body_visit"] = visit_id
		return {"kind": "continue", "state": next}
	if scene == "s03c_01d.sob" and id == "line-code-12404-index-0" and _eligible_01d(state, epoch):
		var loaded: Dictionary = _store.load_scene("OT", scene)
		var cue := _native(loaded, "handoff-otr-01d-at-12480")
		var gate: Dictionary = cue.get("when", {})
		if int(gate.get("current_native_pc", -1)) != 12480 or int(gate.get("prior_original_text_wait_pc", -1)) != 12440 \
				or int(gate.get("return_guard_pc", -1)) != 12464 or gate.get("prior_wait_result") != "normal_success":
			return _blocked("亚衣原位接缝表未核对")
		var next := state.duplicate(true)
		next["otr"]["owner"] = "otr-owner/" + visit_id
		next["otr"]["flags"].merge({"756": 1, "757": 0, "758": 0, "763": 1, "764": 1}, true)
		next["otr"]["handoff"] = {"epoch": epoch, "visit_id": visit_id, "source": "OT",
			"scene": scene, "pc": 12480, "prior_wait_pc": 12440}
		return _service(reference, step, next, epoch, visit_id, "otr-01d-handoff",
			{"source": "OT", "scene": scene, "source_wait": 12440, "guard": 12464, "source_exit": 12480})
	if scene == "s03c_04b.sob" and id == "line-code-50640-index-0":
		var next := state.duplicate(true)
		next["otr"]["04b_wait"] = {"epoch": epoch, "visit": visit_id, "source": "OT",
			"scene": scene, "pc": 50676, "guard_pc": 50700, "result": "normal_success"}
		return {"kind": "continue", "state": next}
	if _is_r_active(state, epoch):
		var wait_key := ""
		var wait_pc := 0
		if scene == "s03c_01d2.tob" and id == "site-line-3822":
			wait_key = "d2_wait"
			wait_pc = 3822
		elif scene == "s03c_01d.sob" and id == "line-code-15544-index-0":
			wait_key = "d1_wait"
			wait_pc = 15544
		if not wait_key.is_empty():
			var next := state.duplicate(true)
			next["otr"][wait_key] = {"epoch": epoch, "visit_id": visit_id, "pc": wait_pc}
			return {"kind": "continue", "state": next}
	return super.after_line(reference, step, state, epoch, visit_id)


func voice_enabled(step: Dictionary, state: Dictionary) -> bool:
	var gate: Variant = step.get("voice_gate")
	if gate is String:
		return true
	if not gate is Dictionary:
		return false
	var entry: Dictionary = gate.get("entry", {})
	var observed: Dictionary = state.get("otr", {}).get("r_01d", {})
	return observed.get("scene") == entry.get("scene") and observed.get("row") == entry.get("accepted_row") \
		and observed.get("accepted") == true and gate.get("consume", {}).get("kind") == "always"


func finish(reference:Dictionary,step:Dictionary,state:Dictionary,epoch:String,visit_id:String,receipt:Dictionary)->Dictionary:
	if state.get("ot",{}).get("pending",{}).get("phase") == "otr-r24-source":
		return _r24.finish(self,reference,step,state,epoch,visit_id,receipt)
	var public_pending:Dictionary=state.get("ot",{}).get("pending",{})
	if reference.get("source")=="OTR"and reference.get("scene")=="s03c_04b1.tob"and public_pending.get("phase")=="otr-04b-reconcile":
		if receipt.get("source_04b1_public_receipt_schema")!="otr-04b1-public-reconciliation-receipt/1"or receipt.get("source_04b1_native_entry")!=302 or receipt.get("source_04b1_public_pcs")!=[50796,50980,51052]or receipt.get("source_04b1_public_use_ids")!=[46628,46629,46630]or receipt.get("native_otr_state_inferred")!=false or receipt.get("native_ot_source_owner")!=false or receipt.get("epoch")!=epoch or receipt.get("visit_id")!=visit_id or receipt.get("operation_id")!=public_pending.get("operation_id")or receipt.get("state")!="ended"or receipt.get("released")!=true or receipt.get("ok")!=true:return _blocked("亚衣04B1既审OT公共接续舞台回执未核对")
	var sr05_pending:Dictionary=state.get("ot",{}).get("pending",{})
	if sr05_pending.get("phase")=="otr-credits" and sr05_pending.get("adapter_id","").is_empty():
		if not _valid_sr05_receipt(receipt,sr05_pending):return _blocked("亚衣原片尾的源卷轴及清理回执未通过验证")
	if receipt.has("source_04b_receipt_schema"):
		var pending:Dictionary=state.get("ot",{}).get("pending",{})
		if receipt.source_04b_receipt_schema!="ot-04b-source-receipt/1" or reference.get("source")!="OT" or reference.get("scene")!="s03c_04b.sob" or step.get("id")!="r-aya-branch-04b-50716" or pending.get("phase")!="otr-04b-reconcile" or pending.get("operation_id")!=receipt.get("operation_id") or pending.get("epoch")!=epoch or pending.get("visit_id")!=visit_id or receipt.get("epoch")!=epoch or receipt.get("visit_id")!=visit_id or receipt.get("state")!="ended" or receipt.get("released")!=true or receipt.get("ok")!=true or receipt.get("source_04b_pcs")!=[50732,50796,50836,50932,50980,51052,51092] or receipt.get("source_04b_skip_cues")!=["native-audio-50932","ot.se:s03c_04b.sob:50980"]:
			return _blocked("04B 原位演出回执不匹配")
		var restored:bool=int(state.ot.flags["905"])!=0
		var expected:Array=[] if restored else [{"pc":50896,"flag":783,"value":0}]
		if receipt.get("source_04b_guard_skipped")!=restored or receipt.get("source_04b_writes")!=expected:return _blocked("04B 原位状态写入回执不匹配")
		if not restored:
			var source_receipts:Variant=receipt.get("source_04b_receipts")
			if not source_receipts is Array or source_receipts.size()!=7:return _blocked("04B 原位完整演出回执缺失")
			var source_pcs:Array=[50732,50796,50836,50932,50980,51052,51092]
			for index:int in range(7):
				var member:Variant=source_receipts[index]
				if not member is Dictionary or member.get("pc")!=source_pcs[index] or not member.get("receipt") is Dictionary or member.receipt.get("ok")!=true:return _blocked("04B 原位演出回执不完整")
				if index in [1,2,5,6] and member.get("status")!="ot_stage_approx_complete":return _blocked("04B 原位转场任务未完成")
		state=state.duplicate(true)
		if not restored:state.ot.flags["783"]=0
		state.ot["source_04b_reconciled"]={"epoch":epoch,"visit_id":visit_id,"scene":"s03c_04b.sob","operation_id":pending.operation_id,"source_pcs":[50932,50980]}
	return super.finish(reference,step,state,epoch,visit_id,receipt)


func _valid_sr05_receipt(receipt:Dictionary,pending:Dictionary)->bool:
	if receipt.get("otr_sr05_receipt_schema")!="otr-sr05-source-receipt/1" or receipt.get("source_sha256")!="5a509d0e1cc1bd79e397d48f939a12f9540e754a5a87c74dac909b25d05c9f82" or receipt.get("source_program_sha256")!="66c59d02338888f8e64d3a749c10a2c80e50bef6bddc9975040b3c714983bfe3" or receipt.get("source_ret_pc")!=7572 or receipt.get("source_parent_resume")!=24928 or receipt.get("source_tail_completed")!=true or receipt.get("ok")!=true or receipt.get("released")!=true or receipt.get("did_start")!=true:return false
	var cards:Variant=receipt.get("source_card_receipts")
	if not cards is Array or cards.size()>17:return false
	var sites:Array=[[1672, 1712, 1788, 1888, 8150], [2000, 2040, 2116, 2176, 15550], [2288, 2328, 2404, 2464, 22950], [2576, 2616, 2692, 2752, 30350], [2864, 2904, 2980, 3040, 37750], [3152, 3192, 3268, 3328, 45150], [3440, 3480, 3556, 3616, 52550], [3728, 3768, 3844, 3904, 59950], [4016, 4056, 4132, 4192, 67350], [4304, 4344, 4420, 4480, 74750], [4592, 4632, 4708, 4768, 82150], [4880, 4920, 4996, 5056, 89550], [5168, 5208, 5284, 5344, 96950], [5456, 5496, 5572, 5632, 104350], [5744, 5784, 5860, 5920, 111750], [6032, 6072, 6148, 6208, 119150], [6292, 6332, 6408, 6508, 127611]]
	for i:int in range(cards.size()):
		var card:Variant=cards[i]
		if not card is Dictionary or card.get("index")!=i or card.get("load_pc")!=sites[i][0] or card.get("cross_pc")!=sites[i][1] or card.get("hold_pc")!=sites[i][2] or card.get("seam_pc")!=sites[i][3] or card.get("threshold_ms")!=sites[i][4] or float(card.get("observed_source_ms",-1))<float(sites[i][4]):return false
	if receipt.get("state")=="ended":
		if cards.size()!=17 or receipt.get("natural_mark_written")!=true or receipt.get("source_natural_mark_pc")!=7024:return false
		return true
	if receipt.get("state")!="cancelled" or receipt.get("natural_mark_written")!=false or receipt.get("source_natural_mark_pc")!=null:return false
	var phase:String=receipt.get("cancel_phase","")
	var input_name:String=receipt.get("source_cancel_input","")
	if phase not in ["cross","hold"] or (phase=="cross" and receipt.get("snapshot_preserved")!=true):return false
	return input_name in ["escape","player_skip"] or (phase=="hold" and pending.get("seen")==true and input_name in ["confirm","cancel","left","right"])


func _finish_extra(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String,
		visit_id: String, phase: String, normal: bool, cancelled: bool) -> Dictionary:
	match phase:
		"otr-01d-handoff":
			if not normal:
				return _blocked("亚衣接缝的原输入及演出移交未完成")
			var host: Dictionary = _store.load_scene("OT", reference["scene"])
			var tail: Dictionary = host["steps"][-1]
			var next := state.duplicate(true)
			next["ot"].erase("pending")
			next["otr"]["handoff"]["released"] = true
			return _jump(reference, tail, {"source": "OTR", "scene": "s03c_01d.tob"}, next)
		"otr-04b-reconcile":
			if not normal:
				return _blocked("亚衣 04B1 原位舞台转换未完成")
			if reference["source"] == "OT":
				var next := state.duplicate(true)
				next["ot"].erase("pending")
				return _jump(reference, step, step["args"]["original_continuation"], next)
			return _r_shared_body(reference, step, state, epoch, visit_id, true)
		"otr-04c-open":
			if not normal:
				return _blocked("亚衣 04C 的原场背景、音乐和等待尚未实际就位")
			return _r_shared_body(reference, step, state, epoch, visit_id, true)
		"otr-credits":
			if not normal and not cancelled:
				return _blocked("亚衣原片尾尚未返回同一父帧")
			var next := state.duplicate(true)
			next["ot"].erase("pending")
			next["otr"]["flags"]["712"] = 1
			if normal:
				next["otr"]["flags"]["10:5"] = 1
			next["otr"]["sr05_return"] = {"epoch": epoch, "visit_id": visit_id, "pc": 24928}
			return _r_original_cursor(reference, step, next, 450)
		"otr-23a-open":
			if not normal or not _r_coda_owns(reference, state, epoch):
				return _blocked("亚衣闭幕的原场背景和音乐未实际就位")
			var next := state.duplicate(true)
			next["ot"].erase("pending")
			next["otr"]["flags"]["294"] = 1
			next["otr"]["coda"]["stage_started"] = true
			next["otr"]["coda"]["stage_visit"] = visit_id
			return {"kind": "continue", "state": next}
		"otr-23a-close":
			if not normal or not _r_coda_owns(reference, state, epoch):
				return _blocked("亚衣闭幕的原声和画面等待尚未返回")
			return _r_coda_return(reference, step, state, epoch, visit_id)
	return super._finish_extra(reference, step, state, epoch, visit_id, phase, normal, cancelled)


func _native(scene: Dictionary, id: String) -> Dictionary:
	for row: Dictionary in scene.get("native_controls", []):
		if row.get("step", {}).get("id") == id:
			return row["step"]
	return {}


func _eligible_01d(state: Dictionary, epoch: String) -> bool:
	if state["ot"]["mode"] != "combined" or state["ot"]["parent"].get("epoch") != epoch:
		return false
	var r: Dictionary = state["otr"]
	if r.get("early_path") != AYA_PREDECESSORS:
		return false
	# S2912 crossing-r01 certifies this C2 path from fresh R declarations.
	# A coincidentally equal OT word cannot admit an R choice without its history.
	var required := [1, 0, 1]
	for index in required.size():
		var observed: Dictionary = r.get("common_choices", {}).get(AYA_PAIRED_CHOICES[index], {})
		if observed.get("epoch") != epoch or observed.get("row") != required[index]:
			return false
	return state["ot"]["flags"]["795"] == 0 and state["ot"]["flags"]["796"] == 0 \
		and state["ot"]["flags"]["794"] == 1 and state["ot"]["flags"]["801"] == 1


# Handoff is created at the normal OT 12440 wait, before the OT->R jump.
# The menu is the next visit. The refusal wait is the visit after that.
func valid_01d_handoff(state: Dictionary, epoch: String, visit_id: String, refused := false) -> bool:
	if not state.get("otr") is Dictionary or not state.get("ot") is Dictionary:
		return false
	var r: Dictionary = state.otr
	var ot: Dictionary = state.ot
	if not r.get("handoff") is Dictionary or not r.get("flags") is Dictionary \
			or not r.get("common_choices") is Dictionary or not ot.get("flags") is Dictionary \
			or not ot.get("parent") is Dictionary or not r.get("early_path") is Array:
		return false
	var handoff: Dictionary = r.handoff
	var previous: Variant = handoff.get("visit_id")
	if not previous is String or not previous.is_valid_int() or int(previous) < 1 \
			or str(int(previous)) != previous or visit_id != str(int(previous) + (2 if refused else 1)):
		return false
	if not Manuscript.same_source_value(handoff, {"epoch":epoch,"visit_id":previous,"source":"OT",
			"scene":"s03c_01d.sob","pc":12480,"prior_wait_pc":12440,"released":true}) \
			or r.get("owner") != "otr-owner/" + previous:
		return false
	if ot.get("mode") != "combined" or ot.parent.get("epoch") != epoch \
			or ot.parent.get("source") != "OT" or ot.parent.get("scene") != "main.sob" \
			or ot.parent.get("offset") != 1984 or ot.has("pending"):
		return false
	for word: String in ["794","795","796","801"]:
		if not ot.flags.get(word) is int:
			return false
	var prior := 0
	for scene: String in AYA_PAIRED_CHOICES:
		var accepted: Variant = r.common_choices.get(scene)
		if not accepted is Dictionary or not accepted.get("visit_id") is String \
				or not accepted.visit_id.is_valid_int() or str(int(accepted.visit_id)) != accepted.visit_id \
				or not accepted.get("row") is int or int(accepted.visit_id) <= prior \
				or int(accepted.visit_id) >= int(previous):
			return false
		prior = int(accepted.visit_id)
	if not _eligible_01d(state, epoch):
		return false
	var writes := {"756":1, "757":0, "758":0, "763":1, "764":1}
	for word: String in writes:
		if not r.flags.get(word) is int or r.flags[word] != writes[word]:
			return false
	if refused:
		return r.get("r_01d") is Dictionary and Refusal.accepted(state,epoch) and r.flags.get("582") == 1 \
			and r.r_01d.get("visit") == str(int(previous)+1)
	return not r.has("r_01d")


func _original_01d_menu(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	if reference.get("source")!="OTR" or reference.get("scene")!="s03c_01d.tob" \
			or reference.get("step")!="host-otr.ai_choice_01d" or not valid_01d_handoff(state,epoch,visit_id):
		return _blocked("亚衣原菜单没有同世代原位移交")
	var loaded: Dictionary = _store.load_scene("OTR", "s03c_01d.tob")
	var source: Dictionary = _store.step_at(loaded,"host-otr.ai_choice_01d")
	if source.is_empty() or not Manuscript.same_source_value(step, source) \
			or source.get("args",{}).get("requires_normal_ot_text_wait_continuation") != state.otr.handoff.pc:
		return _blocked("亚衣原菜单续体无法核对")
	var source_rows: Array = _native(loaded, "native-15209").get("args", {}).get("options", [])
	if source_rows.size() != 2:
		return _blocked("亚衣原菜单行暂不可读")
	var rows: Array = []
	for row: Dictionary in source_rows:
		rows.append({"id": "row-%d" % int(row["row"]), "text": row["label"], "label": row["label"],
			"row": int(row["row"]), "enabled": true})
	return {"kind": "choice", "options": rows}


func _choose_01d(reference: Dictionary, step: Dictionary, choice_id: String, state: Dictionary,
		epoch: String, visit_id: String) -> Dictionary:
	var menu := _original_01d_menu(reference, step, state, epoch, visit_id)
	if menu.get("kind") != "choice":
		return menu
	# Dispatch and writes must never be supplied by the serialized continuation.
	var source: Dictionary = _store.step_at(_store.load_scene("OTR","s03c_01d.tob"),"host-otr.ai_choice_01d")
	var arguments: Dictionary = source["args"]
	for row: Dictionary in arguments["r_accepted_rows"]:
		var index := int(row["row"])
		if choice_id != "row-%d" % index:
			continue
		var next := state.duplicate(true)
		var r: Dictionary = next["otr"]
		r["flags"][str(int(arguments["r_result_var"]))] = index
		if row.has("write_766"):
			r["flags"]["766"] = int(row["write_766"])
		r["flags"]["582"] = int(arguments["observed_completion_variable_582"])
		r["r_01d"] = {"epoch": epoch, "visit": visit_id, "r_owner": r["owner"], "scene": reference["scene"],
			"pc": 15209, "accepted": true, "row": index, "dispatch": row["origin_record"]}
		return _jump(reference, source, {"source": "OTR", "scene": row["target"]}, next)
	return _blocked("该行不在亚衣原菜单")


func _is_r_active(state: Dictionary, epoch: String) -> bool:
	var r: Dictionary = state.get("otr", {})
	var accepted: Dictionary = r.get("r_01d", {})
	return accepted.get("epoch") == epoch and accepted.get("accepted") == true and accepted.get("r_owner") == r.get("owner")


func _r_rejoin(reference: Dictionary, step: Dictionary, state: Dictionary) -> Dictionary:
	var args: Dictionary = step["args"]
	var native: Dictionary = args["first_observe_native_r_target"]
	if native.get("source") != "OTR" or int(native["offset"]) != 654 or args.get("inherit_V766") != true \
			or not _verified_named_pair(reference["scene"], int(step["origin"]["site"]), native["scene"], int(native["offset"])):
		return _blocked("亚衣原目标 01E@654 无法装入")
	var next := state.duplicate(true)
	next["ot"]["flags"]["912"] = 0
	next["otr"].erase("d1_body")
	if Refusal.owns(reference) and next.otr.flags.get("577") != 1:
		return _blocked("亚衣拒绝支原结束标记尚未写入")
	next["otr"]["shared_01e"] = native.duplicate(true)
	return _jump(reference, step, args["canonical_body"], next)


func _capture_r(reference: Dictionary, cue: Dictionary, state: Dictionary, epoch: String,
		visit_id: String) -> Dictionary:
	if not _is_r_active(state, epoch):
		return {"kind": "continue"}
	var pc := int(cue["origin"]["site"]["offset"])
	var live := _r_live(reference, state, epoch, visit_id, pc, false)
	var r: Dictionary = state["otr"]
	if reference["scene"] == "s04_06j1.sob":
		var paired: Dictionary = r.get("r_05i", {})
		var proof := _r_named(live, "s04_05i.tob", 27043, {"source": "OTR", "scene": "s04_06j1.tob"}, 182)
		proof["prior_visit"] = paired.get("visit")
		live["r_predecessor"] = proof
	var plan: Dictionary = _aya.capture(cue, live)
	if plan.get("kind") != "capture":
		return _blocked("亚衣原头状态无法捕获：" + str(plan.get("reason", "")))
	var next := state.duplicate(true)
	next["otr"]["flags"]["718"] = int(plan["cache_718"])
	next["otr"]["capture"] = plan
	return {"kind": "continue", "state": next}


func _r_04b_cut(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	var r: Dictionary = state["otr"]
	var live := _r_live(reference, state, epoch, visit_id, 50716, true)
	var plan: Dictionary = _aya.plan_04b_cut(step, live, r.get("capture", {}), r.get("04b_wait", {}))
	if plan.get("kind") not in ["original_control", "enter_r_control"]:
		return _blocked("04B 的原位台词等待或亚衣原头未确认：" + str(plan.get("reason", "")))
	var next := state.duplicate(true)
	if plan["kind"] == "enter_r_control":
		next["otr"]["04b_continuation"] = {"epoch": epoch, "visit_id": visit_id, "pc": 50716}
		return _jump(reference, step, plan["target"], next)
	return _service(reference, step, next, epoch, visit_id, "otr-04b-reconcile",
		{"source": "OT", "scene": reference["scene"], "source_interval": [50716, 51128],
		"source_wait":r.get("04b_wait",{}).duplicate(true),"source_flags":next.ot.flags.duplicate(true)})


func _r_guard_tail(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String,
		visit_id: String) -> Dictionary:
	var r: Dictionary = state["otr"]
	var captured: Dictionary = r.get("capture", {}).duplicate(true)
	var args: Dictionary = step["args"]
	var rows: Array = args.get("native_cases", args.get("tail_cases", []))
	var cap_visit: String = captured.get("visit", "")
	if step["resolver"] == "otr.ai_04b_dispatch" and r.get("04b_continuation", {}).get("visit_id") == cap_visit:
		captured["visit"] = visit_id
	var active := _r_live(reference, state, epoch, visit_id, 0, true)
	for row: Dictionary in rows:
		if row["cache718"] != captured.get("cache_718"):
			continue
		var native: Dictionary = row.get("native", row["target"])
		var observed := _r_named(active, captured.get("source", {}).get("scene", ""),
			int(row["record"]), native, int(row.get("target_offset", 0)))
		var plan: Dictionary = _aya.plan_tail(step, active, captured, observed)
		if plan.get("kind") == "target":
			var next := state.duplicate(true)
			if step["resolver"] == "otr.ai_06j1_or_ot_original" and plan["target"]["source"] == "OT":
				next["otr"].erase("r_01d")
			return _r_jump_plan(reference, step, plan, next)
		return _blocked("亚衣具名原场未被接收：" + str(plan.get("reason", "")))
	return _blocked("亚衣原状态无匹配分支")


func _r_shared_body(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String,
		visit_id: String, reconciled: bool) -> Dictionary:
	var active := _r_live(reference, state, epoch, visit_id, int(step["args"]["native_entry_at"]), false)
	var scene: Dictionary = _store.load_scene("OTR", reference["scene"])
	var loaded := {"epoch": epoch, "visit": visit_id, "r_owner": active.get("r_owner"), "source": "OTR",
		"scene": reference["scene"], "native_entry_at": step["origin"]["site"],
		"named_load_completed": scene.get("entry") == step["id"] and int(step["origin"]["site"]) == int(step["args"]["native_entry_at"]),
		"scheduled_r_site_effects_done": reconciled,
		"public_stage_reconciled": reconciled}
	var plan: Dictionary = _aya.plan_shared_body(step, active, loaded)
	var next := state.duplicate(true)
	next["ot"].erase("pending")
	var key := "active_04b1" if reference["scene"] == "s03c_04b1.tob" else "active_04c"
	next["otr"][key] = {"epoch": epoch, "loaded": reference["scene"], "offset": loaded["native_entry_at"]}
	return _r_jump_plan(reference, step, plan, next)


func _r_jump_plan(reference: Dictionary, step: Dictionary, plan: Dictionary, state: Dictionary) -> Dictionary:
	if plan.get("kind") != "target":
		return _blocked("亚衣原位后续无法核验：" + str(plan.get("reason", "")))
	var result := _jump(reference, step, plan["target"], state)
	if plan.has("edge_id"):
		result["edge_id"] = plan["edge_id"]
	return result


func _r_live(reference: Dictionary, state: Dictionary, epoch: String, visit_id: String,
		pc: int, body_completed: bool) -> Dictionary:
	var r: Dictionary = state["otr"]
	return {"mode": "r_aya" if _is_r_active(state, epoch) else "ot_original", "epoch": epoch,
		"visit": visit_id, "scene": reference["scene"], "pc": pc, "r_owner": r.get("owner"), "r_flags": r["flags"],
		"r_01d": r.get("r_01d", {}), "r_05i": r.get("r_05i", {}), "body_started": body_completed,
		"body_completed": body_completed}


func _r_named(live: Dictionary, scene: String, pc: int, target: Dictionary, offset: int) -> Dictionary:
	var destination: Dictionary = _store.load_scene(target["source"], target["scene"])
	var destination_ready := not destination.is_empty()
	if target["source"] == "OTR" and _donor_transitions.has("%s:%d" % [scene, pc]):
		destination_ready = _verified_named_pair(scene, pc, target["scene"], offset)
	var captured_target := target.duplicate()
	captured_target["offset"] = offset
	return {"source": "OTR", "scene": scene, "pc": pc, "epoch": live["epoch"], "visit": live["visit"],
		"r_owner": live["r_owner"], "named_load_completed": destination_ready, "target": captured_target}


func _r_20a_tail(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String) -> Dictionary:
	if state["otr"].get("sr05_return", {}).get("epoch") != epoch:
		return _blocked("亚衣 20A 缺少同世代原片尾返回")
	var next := state.duplicate(true)
	var flags: Dictionary = next["otr"]["flags"]
	var program: Dictionary = step["args"]["prior_native_order"][0]["write_globals"]
	flags["8"] = int(program["8"])
	var result := 0xffffffff
	for index: Variant in program["9"]["bitwise_and_globals"]:
		result &= int(flags[str(int(index))])
	flags["9"] = result
	flags["713"] = 1
	var to := int(step["args"]["target_body_offset"])
	if to != 158 or not _verified_named_pair("s03c_20a.tob", 16588, "s03_23a.tob", to):
		return _blocked("亚衣闭幕的 R20A 具名原后继未核对")
	next["otr"]["coda"] = {"epoch": epoch, "parent_frame_id": next["ot"]["parent"]["stack_frame_id"]}
	return _r_original_cursor(reference, step, next, to)



func _title_after_reset(state: Dictionary, epoch: String) -> Dictionary:
	var returned: Dictionary = state["otr"].get("coda", {}).get("return", {})
	if returned.get("epoch") != epoch or returned.get("vm_return_value") != 0:
		return super._title_after_reset(state, epoch)
	var flags: Dictionary = state["otr"]["flags"]
	var special := (int(flags["5"]) & int(flags["7"]) & int(flags["4"])) != 0
	return {"source": "OTR", "scene": "title2.sob" if special else "title.sob",
		"main_return": 640, "resume_after_reset": 128, "gate_site": 1096}


func _r_coda_owns(reference: Dictionary, state: Dictionary, epoch: String) -> bool:
	var coda: Dictionary = state["otr"].get("coda", {})
	return reference.get("source") == "OT" and reference.get("scene") == "s03_23a.sob" \
		and coda.get("epoch") == epoch and coda.get("parent_frame_id") == state["ot"]["parent"].get("stack_frame_id")


func _r_coda_entry(reference: Dictionary, state: Dictionary, epoch: String, visit_id: String) -> Dictionary:
	var r: Dictionary = state["otr"]
	var expected: Dictionary = r.get("coda", {})
	var cursor: Dictionary = reference.get("native_cursor", {})
	if not _is_r_active(state, epoch) or expected.get("epoch") != epoch or expected.has("r_visit") \
			or expected.get("parent_frame_id") != state["ot"]["parent"].get("stack_frame_id") \
			or cursor.get("coordinate") != "TOB_FILE" or int(cursor.get("site", -1)) != 158 \
			or not _verified_named_pair("s03c_20a.tob", 16588, "s03_23a.tob", 158):
		return _blocked("亚衣闭幕缺少同一父帧的 R23A@158 原装入")
	if int(r["flags"]["734"]) != 0:
		return _blocked("亚衣闭幕当前是原回想模式，所需父帧入口未接入")
	var ot_shared: Dictionary = _store.load_scene("OT", "s03_23a.sob")
	var first: Dictionary = _store.step_at(ot_shared, "line-14")
	if first.get("origin", {}).get("site", {}).get("source_address") != 956:
		return _blocked("亚衣闭幕共同第一句未对齐原 OT@956")
	var next := state.duplicate(true)
	next["otr"]["coda"]["r_visit"] = visit_id
	var flags: Dictionary = next["otr"]["flags"]
	# R header @300 branches to the assignment at 504 or 705. This latch
	# belongs to the R bank, including its exact unsigned bitwise semantics.
	var extra := int(flags["1"]) & int(flags["2"]) & int(flags["609"] == 0)
	flags["718"] = int(extra == 0)
	if _r24.enabled:
		var gate: Dictionary = _r24.gate_view(flags,next.get("profile",{}))
		if gate.is_empty():
			return _blocked("R23A 原完成旗未核定")
		flags["718"] = gate.cache
		next["otr"]["coda"]["r24_original_gate"] = gate
	next["otr"]["coda"]["cache"] = int(flags["718"])
	return {"kind": "jump", "state": next,
		"target": {"source": "OT", "scene": "s03_23a.sob", "step": first["id"]}}


func before_step(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String,
		visit_id: String) -> Dictionary:
	if reference.get("source") == "OTR" and reference.get("scene") == "s03_24.tob" \
			and step.get("otr_r24_coda_v2") == true and step.get("kind") == "line":
		return _r24.offer(self,reference,step,state,epoch,visit_id)
	if not _r_coda_owns(reference, state, epoch):
		return super.before_step(reference, step, state, epoch, visit_id)
	var coda: Dictionary = state["otr"]["coda"]
	match step["id"]:
		"line-14":
			if coda.get("stage_started") != true:
				return _service(reference, step, state, epoch, visit_id, "otr-23a-open",
					{"source": "OTR", "scene": "s03_23a.tob", "native_entry_at": 158, "fresh": true})
		"line-26", "line-66":
			var pc := 2177 if step["id"] == "line-26" else 4798
			if coda.get("silences", {}).get(str(pc)) != true:
				if not _r_coda_silence_ready(pc):
					return _blocked("亚衣闭幕两处原停顿的有界字节或原等待缺失")
				var next := state.duplicate(true)
				next["otr"]["coda"].get_or_add("silences", {})[str(pc)] = true
				return {"kind": "line", "state": next,
					"line": {"text": "…………。", "speaker": "", "synthetic_source": "OTR",
						"synthetic_scene": "s03_23a.tob", "synthetic_site": pc}}
	return {"kind": "unhandled"}



func valid_synthetic_line(reference: Dictionary, state: Dictionary, event: Dictionary) -> bool:
	var coda: Dictionary = state.get("otr", {}).get("coda", {})
	var sites := {"line-26": 2177, "line-66": 4798}
	var pc := int(event.get("synthetic_site", -1))
	return coda.get("stage_started") == true and coda.get("stage_visit") == event.get("visit_id") \
		and coda.get("epoch") == event.get("epoch") and reference.get("source") == "OT" \
		and reference.get("scene") == "s03_23a.sob" and int(sites.get(reference.get("step", ""), -2)) == pc and event.get("synthetic_source") == "OTR" \
		and event.get("synthetic_scene") == "s03_23a.tob" \
		and Manuscript.saved_matches(event.reference, event, Manuscript.lookup(event.reference)) \
		and Manuscript.legacy_matches(Manuscript.lookup(event.reference), "…………。", "") \
		and coda.get("silences", {}).get(str(pc)) == true \
		and _r_coda_silence_ready(pc)


func _r_coda_silence_ready(pc: int) -> bool:
	return pc in [2177, 4798] and _native_donor_ready("s03_23a.tob", pc, R23_PAUSE_SHA256) \
		and _native_donor_ready("s03_23a.tob", pc + 30, R23_PAUSE_WAIT_SHA256)


func _r_coda_close(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String,
		visit_id: String) -> Dictionary:
	var coda: Dictionary = state["otr"]["coda"]
	if coda.get("stage_started") != true or coda.get("body_done") != true \
			or coda.get("body_visit") != visit_id or coda.get("silences", {}).size() != 2:
		return _blocked("亚衣闭幕正文含两个原停顿，需同访次读完")
	return _service(reference, step, state, epoch, visit_id, "otr-23a-close",
		{"source": "OTR", "scene": "s03_23a.tob", "window_fade_ms": 800,
			"fade_to_black_ms": 1600, "bgm_fade_ms": 1600, "window_site": 4919,
			"audio_site": 4948, "fade_site": 4978, "stage_wait_site": 4996,
			"audio_wait_site": 5013, "character_clear_site": 5030})


func _r_coda_return(reference: Dictionary, step: Dictionary, state: Dictionary, epoch: String,
		visit_id: String) -> Dictionary:
	var coda: Dictionary = state["otr"]["coda"]
	if coda.get("cache") == 0:
		return _r24.admit(self,state,epoch,visit_id)
	if coda.get("cache") != 1 or not _native_donor_ready("s03_23a.tob", 5179) \
			or not _native_donor_ready("s03_23a.tob", 5231) or not _native_donor_ready("s03_23a.tob", 5341):
		return _blocked("亚衣闭幕原 op4、条件分派或 op9 回父未获得核对")
	var next := state.duplicate(true)
	next["otr"]["flags"]["608"] = 1
	next["otr"]["coda"]["return"] = {"epoch": epoch, "visit_id": coda["r_visit"], "site": 5341,
		"source_stack_depth": 0, "vm_return_value": 0}
	var parent: Dictionary = next["ot"]["parent"]
	return _restore_main(reference, step, next, epoch, visit_id, {"parent": parent, "writes": []})


func _r_original_cursor(reference: Dictionary, step: Dictionary, state: Dictionary, offset: int) -> Dictionary:
	for candidate: Dictionary in step.get("candidates", []):
		if int(candidate.get("site", -1)) == offset:
			var result := _jump(reference, step, candidate, state)
			var scene: Dictionary = _store.load_scene(candidate["source"], candidate["scene"])
			if result.get("kind") == "jump" and not scene.is_empty():
				result["resolved"] = {"source": candidate["source"], "scene": candidate["scene"], "step": scene["entry"]}
			return result
	return _blocked("亚衣原游标未获得合规执行稿映射")
