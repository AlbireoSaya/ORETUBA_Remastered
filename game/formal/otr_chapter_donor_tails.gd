extends RefCounted
const ParsedRules=preload("res://fast/treatments.gd")
## Temporary ownership of one original OTR tail. No snapshot fields added.
const FILE := "presentation-otr-chapter-donor-tails-r01.json"
const SHA := "dac6f5816a42005e7259a200791736e8a3c856fcf83a86d9eb83ee65b3ee1423"
const AUDIO_EXTENSION_FILE := "presentation-otr-chapter-donor-tails-audio-r02.json"
const AUDIO_EXTENSION_SHA := "d7ccea70d995bf7b48d08ed482fe249ab28236f901d9d68600342aec5f76eb40"
var _programs: Dictionary = {}
var _raw_checked: Dictionary = {}
var _root := ""
var _pending: Dictionary = {}
var _entered: Dictionary = {}


func configure(root: String, tree: String) -> bool:
	_root = root
	_programs = {}
	_raw_checked = {}
	var path := root.path_join(FILE)
	if not FileAccess.file_exists(path):
		return true
	if ParsedRules.Data.Integrity.file(path) != SHA:
		return false
	var doc: Variant = ParsedRules.document(path)
	if not doc is Dictionary or doc.get("schema") != "wingless-otr-chapter-donor-tails/1" \
			or doc.get("tree") != tree or not doc.get("programs") is Dictionary or doc.programs.size() != 13:
		return false
	_programs = doc.programs
	var extension := root.path_join(AUDIO_EXTENSION_FILE)
	if not FileAccess.file_exists(extension):
		return true
	if ParsedRules.Data.Integrity.file(extension) != AUDIO_EXTENSION_SHA:
		return false
	var audio: Variant = ParsedRules.document(extension)
	if not audio is Dictionary or audio.get("schema") != "wingless-otr-chapter-donor-audio-extension/1" \
			or audio.get("tree") != tree or not audio.get("programs") is Dictionary or audio.programs.size() != 14:
		return false
	for scene: String in audio.programs:
		if _programs.has(scene) or audio.programs[scene].get("audio_tail_extension") != true:
			return false
	_programs.merge(audio.programs)
	return true


func clear() -> void:
	_pending = {}
	_entered = {}


func take(reference: Dictionary, step: Dictionary, acknowledged: Dictionary, state: Dictionary,
		epoch: String, visit: String, product: String, normal: bool) -> Dictionary:
	var scene: String = reference.get("scene", "")
	var pin: Dictionary = _programs.get(scene, {})
	if (not normal or product != "main" or pin.is_empty() or reference.get("source") != "OTR"
			or reference.get("step") != pin.host_anchor or _same_pending(scene,epoch,visit)
			or acknowledged != {"source":"OTR","scene":scene,"step":pin.after_line,"epoch":epoch,"visit_id":visit}):
		return {}
	var owner := _route_owner(state,epoch,visit)
	if owner.is_empty() or not _same_legacy(step,pin.legacy_action) or not _verified_tob(pin):
		return {}
	var scope := {"source":"OTR","scene":scene,"epoch":epoch,"visit_id":visit,"source_owner":owner,
		"actual_source_owner":true,"actual_source_cursor":true}
	_pending = {"scope":scope,"pin":pin,"phase":"offered"}
	return {"id":pin.id,"command":"otr.live_visual_delta","kind":"action","wait":"complete","args":{},
		"program":pin.duplicate(true),"otr_live_visual_context":scope.duplicate(true)}


func accept(action: Dictionary, result: Dictionary) -> bool:
	if _pending.get("phase") != "offered":
		return false
	var p: Dictionary = _pending.pin
	var ctx: Dictionary = _pending.scope
	if action.get("id") != p.id or result.get("program_id") != p.id:
		return false
	for field: String in ["scene","epoch","visit_id","source_owner"]:
		if result.get(field) != ctx[field]:
			return false
	var audio: Variant = result.get("completed_audio_legacy_steps",[])
	if not audio is Array or (not audio.is_empty() and audio != [p.host_anchor]):
		return false
	if result.get("status") == "otr_live_visual_held":
		_pending["phase"] = "held"
		_pending["consume_legacy"] = not audio.is_empty()
		return true
	if result.get("status") != "otr_live_visual_committed" or not _complete_trace(p,result) \
			or audio != [p.host_anchor]:
		return false
	_pending["phase"] = "presented"
	_pending["consume_legacy"] = true
	_pending["front"] = result.tail_front.duplicate(true)
	return true


func _complete_trace(p: Dictionary,result: Dictionary) -> bool:
	var rows: Variant = result.get("source_receipts")
	var lead := int(p.lead_count)
	var frame: Variant = result.get("tail_front")
	if (not rows is Array or rows.size() != p.source_records.size() or not frame is Dictionary
			or frame.get("solid_color") != 0 or frame.get("front_clear") != true
			or frame.get("spare_clear") != true or frame.get("picture_sha256") != p.title_cas_sha256):
		return false
	for i: int in range(rows.size()):
		var expected: Dictionary = p.source_records[i].origin_site
		var done: Dictionary = rows[i]
		if done.get("source_pc") != expected.start or done.get("native") != expected.native \
				or done.get("receipt",{}).get("ok") != true:
			return false
	return ((rows[lead+1].receipt.get("actual_visible_commit") == true or rows[lead+2].receipt.get("actual_visible_commit") == true)
		and (rows[lead+5].receipt.get("actual_visible_commit") == true or rows[lead+6].receipt.get("actual_visible_commit") == true)
		and rows[lead+4].receipt.get("status") == "otr_bgm_stop_requested"
		and rows[lead+7].receipt.get("status") in ["otr_bgm_wait_complete","otr_bgm_wait_skipped"]
		and rows[lead+8].receipt.get("status") == "otr_page_all_actors_cleared")


func consume_legacy(reference: Dictionary, epoch: String,visit: String) -> bool:
	if not _same_pending(reference.get("scene",""),epoch,visit) \
			or reference.get("step") != _pending.pin.host_anchor or _pending.get("consume_legacy") != true:
		return false
	_pending["consume_legacy"] = false
	return true


func write_scope(ref: Dictionary, step: Dictionary) -> Dictionary:
	if _pending.get("phase") != "presented" or not _same_pending(ref.get("scene",""),ref.get("epoch",""),ref.get("visit_id","")) \
			or step.get("id") != _pending.pin.completion.id:
		return {}
	var pin: Dictionary = _pending.pin.completion
	var origin: Dictionary = step.get("origin",{}).get("site",{})
	if origin.get("offset") != pin.pc or origin.get("record_sha256") != pin.sha256 \
			or step.get("args",{}).get("index") != pin.index:
		return {}
	return _pending.scope.duplicate(true)


func note_write(ref: Dictionary, step: Dictionary, receipt: Dictionary) -> void:
	if write_scope(ref,step).is_empty():
		return
	var pin: Dictionary = _pending.pin.completion
	if (receipt.get("source_pc") == pin.pc and receipt.get("source_index") == pin.index \
			and receipt.get("after") == 1 and receipt.get("epoch") == ref.epoch
			and receipt.get("visit_id") == ref.visit_id and receipt.get("source_owner") == _pending.scope.source_owner):
		_pending["phase"] = "completed"


func enter(previous: Dictionary, target: Dictionary, edge: Dictionary, state: Dictionary,
		epoch: String, before_visit: String, visit: String) -> void:
	_entered = {}
	if _pending.get("phase") == "completed" and _same_pending(previous.get("scene",""),epoch,before_visit) \
			and not _pending.pin.get("audio_tail_extension",false):
		var pin: Dictionary = _pending.pin.origin_exit
		var r: Dictionary = state.get("otr",{})
		if (previous.get("source") == "OTR" and previous.get("step") == pin.id and edge.get("kind") == "jump"
				and edge.get("step") == pin.id and target.get("source") == "OTR" and target.get("scene") == pin.target
				and target.get("step") == pin.target_step and r.get("owner") == _pending.scope.source_owner
				and r.get("flags",{}).get(str(int(_pending.pin.completion.index))) == 1
				and visit.is_valid_int() and before_visit.is_valid_int() and visit.to_int() == before_visit.to_int() + 1):
			_entered = {"schema":"wingless-otr-chapter-tail-handoff/1","source":"OTR","scene":pin.target,
				"source_owner":r.owner,"epoch":epoch,"visit_id":visit,"donor":previous.scene,
				"donor_visit":before_visit,"named_exit":pin.pc,"named_exit_sha256":pin.sha256,
				"source_entry":pin.target_offset,"target_step":pin.target_step,"guard_pc":pin.guard_pc,"front":_pending.front.duplicate(true)}
	_pending = {}


func handoff(reference: Dictionary, epoch: String, visit: String) -> Dictionary:
	if _entered.get("scene") == reference.get("scene") and _entered.get("epoch") == epoch \
			and _entered.get("visit_id") == visit and reference.get("source") == "OTR" \
			and _entered.get("target_step") == reference.get("step"):
		var result := _entered.duplicate(true)
		_entered = {}
		return result
	return {}


func _same_pending(scene: String, epoch: String, visit: String) -> bool:
	var current: Dictionary = _pending.get("scope",{})
	return current.get("scene") == scene and current.get("epoch") == epoch and current.get("visit_id") == visit


func _verified_tob(pin: Dictionary) -> bool:
	if _raw_checked.has(pin.scene):
		return _raw_checked[pin.scene]
	var any_path := _root.path_join("otr-donors").path_join(pin.scene)
	var valid: bool = FileAccess.file_exists(any_path) and FileAccess.get_sha256(any_path) == pin.source_sha256
	_raw_checked[pin.scene] = valid
	return valid


func _same_legacy(step: Dictionary, saved: Dictionary) -> bool:
	for field: String in ["id","kind","command","args","media","origin","wait"]:
		if step.get(field) != saved.get(field):
			return false
	return true


func _route_owner(state: Dictionary, epoch: String, visit: String) -> String:
	if not visit.is_valid_int() or not state.get("ot",{}).get("replay_context",{}).is_empty():
		return ""
	var r: Dictionary = state.get("otr",{})
	var accepted: Dictionary = r.get("r_01d",{})
	var paired: Dictionary = r.get("r_05i",{})
	var origin: Dictionary = r.get("handoff",{})
	var origin_visit := str(origin.get("visit_id",""))
	var earlier := str(accepted.get("visit",""))
	var joined := str(paired.get("visit",""))
	if not origin_visit.is_valid_int() or not earlier.is_valid_int() or not joined.is_valid_int():
		return ""
	var owner := "otr-owner/" + origin_visit
	if (r.get("owner") != owner or origin.get("epoch") != epoch or origin.get("released") != true
			or origin.get("source") != "OT" or origin.get("scene") != "s03c_01d.sob"
			or origin.get("pc") != 12480 or origin.get("prior_wait_pc") != 12440
			or accepted.get("r_owner") != owner or accepted.get("epoch") != epoch or accepted.get("accepted") != true
			or accepted.get("scene") != "s03c_01d.tob" or accepted.get("pc") != 15209
			or accepted.get("row") != 0 or accepted.get("dispatch") != 15438
			or paired.get("scene") != "s04_05i.tob" or paired.get("r_owner") != owner
			or paired.get("epoch") != epoch or paired.get("accepted") != true or paired.get("pc") != 26979
			or paired.get("row") != 0 or paired.get("result_slot") != 752
			or r.get("flags",{}).get("734") != 0 or r.get("flags",{}).get("752") != 0):
		return ""
	if origin_visit.to_int()+1 != earlier.to_int() or earlier.to_int() >= joined.to_int() or joined.to_int() >= visit.to_int():
		return ""
	return owner
