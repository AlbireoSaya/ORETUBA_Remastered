extends RefCounted
## TOB control operations whose destinations are declared by the bound scene document.

const SOURCE := "OTA"
const COORDINATE := "TOB_FILE"
const NUL_SHA := "6e340b9cffb37a989ca544e6bb780a2c78901d3fb33738768511a30617afa01d"
const DISPATCHES := ["ota.native_graph.native_site_pending", "ota.route13.native_site_pending"]
const RETURNS := ["ota.native_graph.native_return_pending", "ota.route13.native_return_pending"]
const JUMP_OPS := {"named_jump": [8], "same_file_jump": [8], "local_relative": [0, 3], "call": [7]}


static func cursor(ref: Dictionary, step: Dictionary) -> Dictionary:
	var operation := _operation(ref, step)
	if operation.is_empty() or ref.get("step") != step.get("id"):
		return {}
	var scene: String = ref.get("scene", "")
	var origin: Dictionary = step.get("origin", {})
	var site: Variant = origin.get("site")
	if not site is Dictionary:
		return {}
	var pc: Variant = site.get("offset")
	if site.get("coordinate") != COORDINATE or not _offset(pc):
		return {}
	var digest: Variant = site.get("record_sha256")
	if operation == "exit":
		var exit: Dictionary = step.get("ota_original_exit", {})
		if origin.get("system") != "original_evidence" or step.get("id") != "ota-control-" + scene \
				or exit.get("offset") != pc:
			return {}
		digest = exit.get("record_sha256")
	elif origin.get("system") != SOURCE or not _sha(origin.get("source_sha256")) \
			or step.get("id") != _step_id(scene, int(pc)):
		return {}
	if not _sha(digest):
		return {}
	return {"site": int(pc), "record_sha256": digest}


static func apply(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String, visit: String) -> Dictionary:
	var operation := _operation(ref, step)
	if operation.is_empty():
		return {}
	var evidence := cursor(ref, step)
	if epoch.is_empty() or visit.is_empty() or local.get("epoch") != epoch or not _active_cursor(ref, evidence):
		return _blocked("ota_control_cursor_or_visit_mismatch")
	match operation:
		"title":
			return _title(ref, step, local, evidence)
		"exit":
			return _exit(ref, step, local, evidence)
		"dispatch", "return":
			var native: Dictionary = step.get("args", {}).get("native_site", {})
			if not _same_record(ref, step, evidence, native):
				return _blocked("ota_control_record_mismatch")
			if operation == "dispatch":
				return _dispatch(ref, step, local, epoch, visit, evidence, native)
			return _return(ref, local, epoch, visit, evidence, native)
	return _blocked("ota_control_operation_unknown")


static func _operation(ref: Dictionary, step: Dictionary) -> String:
	if ref.get("source") != SOURCE:
		return ""
	var resolver: String = step.get("resolver", "")
	if (step.get("kind") == "action" and step.get("command") == "ota.chapter_state"
			and resolver == "ota.chapter_state_at"):
		var site: Variant = step.get("origin", {}).get("site")
		return "title" if site is Dictionary and site.get("opcode") == 18 else ""
	if resolver == "ota.chapter_exit_at" and step.get("kind") == "jump":
		return "exit"
	if resolver in DISPATCHES and step.get("kind") == "dispatch":
		if ref.get("scene") == "13_3c0" and step.get("id") in ["ota:13_3c0:9558", "ota:13_3c0:9668"]:
			return ""  # The C6 choice owner retains selection and branch bookkeeping.
		return "dispatch"
	return "return" if resolver in RETURNS and step.get("kind") == "return" else ""


static func _active_cursor(ref: Dictionary, evidence: Dictionary) -> bool:
	var active: Dictionary = ref.get("native_cursor", {})
	return not evidence.is_empty() and active.get("source") == SOURCE and active.get("scene") == ref.get("scene") \
		and active.get("coordinate") == COORDINATE and active.get("site") == evidence["site"] \
		and active.get("record_sha256") == evidence["record_sha256"]


static func _title(ref: Dictionary, step: Dictionary, local: Dictionary, evidence: Dictionary) -> Dictionary:
	var args: Dictionary = step.get("args", {})
	var parameters: Array = args.get("parameters", [])
	if args.get("rule") != "tob.18" or args.get("guard", {}).get("kind") != "always" or parameters.size() != 1:
		return _blocked("ota_control_title_not_admitted")
	var name: Dictionary = parameters[0]
	if name.get("kind") != "string" or not name.get("decoded") is String:
		return _blocked("ota_control_title_not_admitted")
	var next := local.duplicate(true)
	next["source_scene"] = ref["scene"]
	next["source_scene_title"] = name["decoded"]
	return {"kind": "continue", "local": next, "site": evidence["site"]}


static func _exit(ref: Dictionary, step: Dictionary, local: Dictionary, evidence: Dictionary) -> Dictionary:
	var exit: Dictionary = step["ota_original_exit"]
	var target: Dictionary = step.get("target", {})
	var native := {"source": SOURCE, "scene": exit.get("scene"), "original_offset": exit.get("original_offset")}
	if not _native_target(native) or target.get("source") != SOURCE or target.get("scene") != native["scene"] \
			or target.get("original_offset") != native["original_offset"] \
			or target.get("step") != _step_id(native["scene"], int(native["original_offset"])):
		return _blocked("ota_control_exit_not_bound")
	var plan := _jump(_target_ref(native), native, local, evidence, "chapter_exit")
	plan["from_scene"] = ref["scene"]
	return plan


static func _same_record(ref: Dictionary, step: Dictionary, evidence: Dictionary, native: Dictionary) -> bool:
	var origin: Dictionary = step["origin"]
	var site: Dictionary = origin["site"]
	var source_record: Dictionary = native.get("source_record", {})
	var id_suffix := ":terminator" if native.get("rule") == "physical_nul" else ":tob_record"
	var pc: int = evidence["site"]
	return native.get("offset") == pc and source_record.get("id") == _step_id(ref["scene"], pc) + id_suffix \
		and source_record.get("opcode") == site.get("opcode") and source_record.get("raw_sha256") == evidence["record_sha256"] \
		and source_record.get("source_sha256") == origin.get("source_sha256")


static func _dispatch(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String, visit: String,
		evidence: Dictionary, native: Dictionary) -> Dictionary:
	var rule: String = native.get("rule", "")
	var opcode: Variant = step["origin"]["site"].get("opcode")
	if not JUMP_OPS.has(rule) or not _integer(opcode) or not int(opcode) in JUMP_OPS[rule]:
		return _blocked("ota_control_jump_rule_unbound")
	var condition: Variant = _expression(native.get("predicate"), local.get("flags", {}))
	var inverted: Variant = native.get("invert_gate")
	if condition == null or not inverted is bool:
		return _blocked("ota_control_predicate_unbound")
	var taken: bool = (condition != 0) != inverted
	var destination: Dictionary = native.get("target" if taken else "fallthrough", {})
	if not _native_target(destination) or (rule in ["same_file_jump", "local_relative"] and destination["scene"] != ref["scene"]) \
			or (not taken and destination["scene"] != ref["scene"]):
		return _blocked("ota_control_destination_unbound")
	var target := _target_ref(destination)
	if not step.get("candidates", []).has(target):
		return _blocked("ota_control_destination_not_admitted")
	var next := local
	if rule == "call" and taken:
		var resume: Dictionary = native.get("resume", {})
		var saved: Dictionary = step.get("args", {}).get("original_event", {}).get("next", {}) \
			.get("control", {}).get("saved_parent_successor", {})
		if not _native_target(resume) or resume.get("scene") != ref["scene"] \
				or saved.get("id") != _step_id(ref["scene"], int(resume["original_offset"])) + ":tob_record" \
				or saved.get("source_sha256") != step["origin"].get("source_sha256") or not _sha(saved.get("raw_sha256")):
			return _blocked("ota_control_parent_successor_unbound")
		next = local.duplicate(true)
		if not next.has("subcalls"):
			next["subcalls"] = []
		next["subcalls"].append({"epoch": epoch, "caller_visit": visit, "callee": destination["scene"],
			"caller": ref["scene"], "resume": resume.duplicate(true),
			"resume_record_sha256": saved["raw_sha256"], "native_graph": true})
	return _jump(target, destination, next, evidence, rule if taken else "condition_skipped")


static func _return(ref: Dictionary, local: Dictionary, epoch: String, visit: String, evidence: Dictionary,
		native: Dictionary) -> Dictionary:
	var rule: String = native.get("rule", "")
	var arguments: Dictionary = native.get("args", {})
	var lexical_opcode: Variant = native.get("source_record", {}).get("opcode")
	if rule == "caller_pop":
		if lexical_opcode != 9 or native.get("predicate", {}).get("kind") != "always" or native.get("invert_gate") != false:
			return _blocked("ota_control_explicit_return_unbound")
	elif rule != "physical_nul" or lexical_opcode != null or evidence["record_sha256"] != NUL_SHA:
		return _blocked("ota_control_return_rule_unbound")
	var frames: Array = local.get("subcalls", [])
	var observed := {"epoch": epoch, "visit_id": visit, "site": evidence["site"],
		"record_sha256": evidence["record_sha256"]}
	if not frames.is_empty():
		var frame: Dictionary = frames.back()
		var resume: Dictionary = frame.get("resume", {})
		if rule != "caller_pop" or frame.get("native_graph") != true or frame.get("epoch") != epoch \
				or frame.get("callee") != ref["scene"] or frame.get("callee_visit") != visit \
				or not frame.get("caller_visit", "") is String or frame.get("caller_visit", "").is_empty() \
				or not _native_target(resume) or resume.get("scene") != frame.get("caller") \
				or not _sha(frame.get("resume_record_sha256")):
			return _blocked("ota_control_parent_frame_not_active")
		var next_position := "%s@%d" % [resume["scene"], int(resume["original_offset"])]
		if _admitted_return(native, local, "subscene_return", next_position).is_empty():
			return _blocked("ota_control_parent_resume_not_admitted")
		var next := local.duplicate(true)
		next["subcalls"].pop_back()
		var plan := _jump(_target_ref(resume), resume, next, evidence, "caller_pop")
		plan["verified_source_return"] = true
		plan["observed_frame"] = observed
		plan["resume_record_sha256"] = frame["resume_record_sha256"]
		return plan
	var expected := "empty_explicit_return" if rule == "caller_pop" else "physical_nul"
	var parent := {"ordinary": "H793 -> MAIN@3492", "gallery": "H793 -> MAIN@1904"}
	var mode := _admitted_return(native, local, expected, parent.get(local.get("root_role", "ordinary"), ""))
	var status: Variant = arguments.get("status_if_empty" if rule == "caller_pop" else "status")
	var clear_cursor: Variant = arguments.get("clear_cursor_if_empty" if rule == "caller_pop" else "clear_cursor")
	if mode.is_empty() or status != 0 or clear_cursor != (rule == "caller_pop"):
		return _blocked("ota_control_root_resume_not_admitted")
	return {"kind": "verified_return", "local": local, "observed_frame": observed, "return_mode": mode,
		"status": status, "clear_cursor": clear_cursor}


static func _admitted_return(native: Dictionary, local: Dictionary, kind: String, target: String) -> Dictionary:
	var role: String = local.get("root_role", "ordinary")
	var modes: Array = native.get("return_modes", []).filter(func(item: Dictionary) -> bool:
		return item.get("root") == local.get("root") and item.get("role") == role \
			and item.get("kind") == kind and item.get("into") == target)
	return modes[0].duplicate(true) if modes.size() == 1 else {}


static func _expression(raw: Variant, flags: Dictionary) -> Variant:
	if _integer(raw):
		return int(raw) & 0xffffffff
	if not raw is Dictionary:
		return null
	match raw.get("kind"):
		"always":
			return 1
		"g0_index":
			if not _offset(raw.get("index")) or raw.get("element") != 0:
				return null
			var value: Variant = flags.get(str(int(raw["index"])), 0)
			return int(value) & 0xffffffff if _integer(value) else null
		"not":
			var value: Variant = _expression(raw.get("value"), flags)
			return int(value == 0) if value != null else null
		"bit_and", "eq", "signed_ge":
			var left: Variant = _expression(raw.get("left"), flags)
			var right: Variant = _expression(raw.get("right"), flags)
			if left == null or right == null:
				return null
			match raw["kind"]:
				"bit_and":
					return int(left) & int(right)
				"eq":
					return int(left == right)
				"signed_ge":
					return int(_signed32(left) >= _signed32(right))
	return null


static func _signed32(value: int) -> int:
	return value - 0x100000000 if value >= 0x80000000 else value


static func _native_target(target: Dictionary) -> bool:
	return target.get("source") == SOURCE and target.get("scene") is String \
		and not target["scene"].is_empty() and _offset(target.get("original_offset"))


static func _target_ref(native: Dictionary) -> Dictionary:
	return {"source": SOURCE, "scene": native["scene"], "step": _step_id(native["scene"], int(native["original_offset"]))}


static func _jump(target: Dictionary, native: Dictionary, local: Dictionary, evidence: Dictionary, mode: String) -> Dictionary:
	return {"kind": "jump", "local": local, "target": target, "native": native, "site": evidence["site"], "mode": mode}


static func _step_id(scene: String, pc: int) -> String:
	return "ota:%s:%d" % [scene, pc]


static func _integer(value: Variant) -> bool:
	return value is int or (value is float and floorf(value) == value)


static func _offset(value: Variant) -> bool:
	return _integer(value) and value >= 0


static func _sha(value: Variant) -> bool:
	return value is String and value.length() == 64 and value.is_valid_hex_number(false) and value == value.to_lower()


static func _blocked(error: String) -> Dictionary:
	return {"kind": "blocked", "error": error}
