extends RefCounted

## G01 source-aware planner. The execution host supplies actual source receipts and applies state writes.

func capture(cue: Dictionary, live: Dictionary) -> Dictionary:
	var when: Dictionary = cue.get("when", {})
	var args: Dictionary = cue.get("args", {})
	if live.get("mode") == "ot_original":
		return {"kind": "original_control"}
	if live.get("mode") != "r_aya" or not _valid_owner(live):
		return {"kind": "wait", "reason": "r_state_owner_required"}
	if not when.get("before_body", false) or live.get("body_started") != false \
		or live.get("scene") != cue.get("origin", {}).get("locator") \
		or live.get("pc") != cue.get("origin", {}).get("site", {}).get("offset"):
		return {"kind": "wait", "reason": "capture_at_original_scene_entry"}
	var source: Dictionary = args.get("r_source", {})
	var flags: Dictionary = live.get("r_flags", {})
	if not _r_scalar(flags, "766"):
		return {"kind": "wait", "reason": "r_history_slot_required"}
	var cache: int
	match source.get("scene"):
		"s03c_04b.tob":
			cache = int(flags["766"] == 0)
		"s04_06j1.tob":
			if not _paired_05i(live):
				return {"kind": "wait", "reason": "accepted_same_run_r_05i_row_zero_required"}
			for index: String in ["763", "757", "758"]:
				if not _r_scalar(flags, index):
					return {"kind": "wait", "reason": "original_r_header_flags_required"}
			cache = _six_j1_cache(flags)
		_:
			return {"kind": "wait", "reason": "unexpected_r_scene"}
	return {"kind": "capture", "epoch": live["epoch"], "visit": live["visit"], "r_owner": live["r_owner"],
		"source": source, "cache_718": cache, "source_records": args["r_header_records"],
		"staged_writes": [{"domain": "OTR", "slot": 718, "value": cache}]}


func plan_04b_cut(cue: Dictionary, live: Dictionary, captured: Dictionary, wait: Dictionary) -> Dictionary:
	var when: Dictionary = cue.get("when", {})
	var args: Dictionary = cue.get("args", {})
	if (cue.get("command") != "flow.dispatch_at_native_fence" and cue.get("resolver") != "otr.ai_04b_at_normal_wait") \
		or live.get("scene") != "s03c_04b.sob" \
		or live.get("pc") != 50716 or wait.get("epoch") != live.get("epoch") or wait.get("visit") != live.get("visit") \
		or wait.get("source") != "OT" or wait.get("scene") != live["scene"] \
		or wait.get("pc") != when.get("original_wait_pc") or wait.get("guard_pc") != when.get("return_guard_pc") \
		or wait.get("result") != when.get("native_wait_result"):
		return {"kind": "wait", "reason": "last_shared_04b_wait_has_not_returned_normally"}
	if live.get("mode") == "ot_original":
		return {"kind": "original_control", "target": args.get("original_continuation", {})}
	if live.get("mode") != "r_aya" or not _same_capture(live, captured, "s03c_04b.tob"):
		return {"kind": "wait", "reason": "need_r_04b_entry_capture"}
	return {"kind": "enter_r_control", "target": args["target"], "retain_ot_visit": true}


func plan_paired_05i(cue: Dictionary, live: Dictionary, ot_accepted_row: int, r_accepted: Dictionary) -> Dictionary:
	if live.get("mode") == "ot_original":
		return {"kind": "original_control"}
	if live.get("mode") != "r_aya" or not _valid_owner(live) or live.get("scene") != "s04_05i.sob" \
		or live.get("pc") != 21940 or cue.get("args", {}).get("phase") != "pair_public_menu":
		return {"kind": "wait", "reason": "r_05i_original_menu_owner_required"}
	var flags: Dictionary = live.get("r_flags", {})
	for slot: String in ["1", "2", "3"]:
		if not _r_scalar(flags, slot):
			return {"kind": "wait", "reason": "r_05i_original_completion_flags_required"}
	if ot_accepted_row not in [0, 1] or (ot_accepted_row == 1 and (flags["1"] & flags["2"] & flags["3"]) == 0):
		return {"kind": "wait", "reason": "row_not_eligible_in_both_05i_menus"}
	if r_accepted.get("epoch") != live["epoch"] or r_accepted.get("visit") != live["visit"] \
		or r_accepted.get("r_owner") != live["r_owner"] or r_accepted.get("scene") != "s04_05i.tob" \
		or r_accepted.get("pc") != 26979 or r_accepted.get("accepted") != true \
		or r_accepted.get("row") != ot_accepted_row or r_accepted.get("result_slot") != 752:
		return {"kind": "wait", "reason": "same_visit_r_05i_row_receipt_required"}
	return {"kind": "paired_choice", "r_05i": r_accepted.duplicate(true), "preserve_ot_accepted_row": ot_accepted_row}


func plan_tail(request: Dictionary, live: Dictionary, captured: Dictionary, observed: Dictionary) -> Dictionary:
	if live.get("mode") == "ot_original":
		var original: Dictionary = request.get("args", {}).get("original_control", {})
		return {"kind": "original_control", "control": original} if not original.is_empty() else {
			"kind": "wait", "reason": "original_control_not_supplied"}
	var resolver: String = request.get("resolver", "")
	var args: Dictionary = request.get("args", {})
	var source_scene: String
	var cases: Array
	match resolver:
		"otr.ai_04b_dispatch":
			source_scene = "s03c_04b.tob"
			cases = args.get("native_cases", [])
		"otr.ai_06j1_or_ot_original":
			source_scene = "s04_06j1.tob"
			cases = args.get("tail_cases", [])
		_:
			return {"kind": "wait", "reason": "unsupported_r_resolver"}
	if not _same_capture(live, captured, source_scene) or live.get("body_completed") != true:
		return {"kind": "wait", "reason": "native_r_capture_and_body_completion_required"}
	for candidate: Dictionary in cases:
		if candidate.get("cache718") != captured["cache_718"]:
			continue
		var native: Dictionary = candidate.get("native", candidate["target"])
		if not _match_named_receipt(observed, live, source_scene, candidate["record"], native):
			return {"kind": "wait", "reason": "matching_original_named_load_required"}
		if candidate.has("target_offset") and observed.get("target", {}).get("offset") != candidate["target_offset"]:
			return {"kind": "wait", "reason": "wrong_original_target_cursor"}
		for target: Dictionary in request.get("candidates", []):
			if target.get("source") == candidate["target"]["source"] and target.get("scene") == candidate["target"]["scene"]:
				var plan := {"kind": "target", "target": target, "retain_r_state": true}
				if source_scene == "s04_06j1.tob" and candidate.get("cache718") == 3:
					plan["edge_id"] = "%s:%s:%s" % [request["id"], target["source"], target["scene"]]
				return plan
	return {"kind": "wait", "reason": "missing_r_control_destination"}


func plan_shared_body(request: Dictionary, live: Dictionary, loaded: Dictionary) -> Dictionary:
	if live.get("mode") != "r_aya" or not _valid_owner(live):
		return {"kind": "wait", "reason": "r_state_owner_required"}
	var resolver: String = request.get("resolver", "")
	if resolver not in ["otr.ai_04b1_canonical_slice", "otr.ai_04c_canonical_body"]:
		return {"kind": "wait", "reason": "unsupported_r_resolver"}
	var args: Dictionary = request["args"]
	var original: Dictionary = request["origin"]
	var scene := "s03c_04b1.tob" if resolver == "otr.ai_04b1_canonical_slice" else "s03c_04c.tob"
	if loaded.get("epoch") != live["epoch"] or loaded.get("visit") != live["visit"] \
		or loaded.get("r_owner") != live["r_owner"] or loaded.get("source") != "OTR" \
		or loaded.get("scene") != scene or loaded.get("native_entry_at") != original["site"] \
		or loaded.get("named_load_completed") != true or loaded.get("scheduled_r_site_effects_done") != true:
		return {"kind": "wait", "reason": "original_entry_and_site_effects_required"}
	if args.has("resume_ot_public_services") and loaded.get("public_stage_reconciled") != true:
		return {"kind": "wait", "reason": "public_stage_transition_required"}
	var target: Dictionary = args["shared_body"]
	for candidate: Dictionary in request.get("candidates", []):
		if candidate.get("source") == target["source"] and candidate.get("scene") == target["scene"] \
			and (not target.has("step") or candidate.get("step") == target["step"]):
			return {"kind": "target", "target": candidate, "retain_r_state": true}
	return {"kind": "wait", "reason": "missing_shared_body_destination"}


func plan_accepted_04b_tail(request: Dictionary, live: Dictionary, observed: Dictionary) -> Dictionary:
	if live.get("mode") == "ot_original":
		var original: Dictionary = request.get("args", {}).get("original_control", {})
		return {"kind": "original_control", "control": original} if not original.is_empty() else {
			"kind": "wait", "reason": "original_control_not_supplied"}
	if live.get("mode") != "r_aya" or not _valid_owner(live) or live.get("body_completed") != true \
		or request.get("resolver") != "otr.ai_04b1_tail_or_ot_original":
		return {"kind": "wait", "reason": "accepted_r_04b1_body_completion_required"}
	var expected: Dictionary = request["args"]["require_actual_native_r_tail"]
	var branch: Dictionary = expected["target"]
	if not _match_named_receipt(observed, live, "s03c_04b1.tob", expected["record"], branch) \
		or observed.get("target", {}).get("offset") != expected["target_offset"]:
		return {"kind": "wait", "reason": "original_r_04b1_named_return_required"}
	for candidate: Dictionary in request.get("candidates", []):
		if candidate.get("source") == branch["source"] and candidate.get("scene") == branch["scene"]:
			return {"kind": "target", "target": candidate, "retain_r_state": true}
	return {"kind": "wait", "reason": "missing_r_04b1_destination"}


func _valid_owner(live: Dictionary) -> bool:
	var owner: Variant = live.get("r_owner")
	var epoch: Variant = live.get("epoch")
	var visit: Variant = live.get("visit")
	if not owner is String or owner.is_empty() or not epoch is String or epoch.is_empty() \
		or not visit is String or visit.is_empty():
		return false
	var history: Dictionary = live.get("r_01d", {})
	return history.get("epoch") == epoch and history.get("r_owner") == owner \
		and history.get("scene") == "s03c_01d.tob" and history.get("pc") == 15209 \
		and history.get("accepted") == true and history.get("row") in [0, 1]


func _paired_05i(live: Dictionary) -> bool:
	var menu: Dictionary = live.get("r_05i", {})
	var transition: Dictionary = live.get("r_predecessor", {})
	return menu.get("epoch") == live["epoch"] and menu.get("r_owner") == live["r_owner"] \
		and menu.get("scene") == "s04_05i.tob" and menu.get("pc") == 26979 \
		and menu.get("accepted") == true and menu.get("row") == 0 and menu.get("result_slot") == 752 \
		and menu.get("visit") is String and transition.get("prior_visit") == menu["visit"] \
		and _match_named_receipt(transition, live, "s04_05i.tob", 27043, {"source": "OTR", "scene": "s04_06j1.tob"}) \
		and transition.get("target", {}).get("offset") == 182


func _same_capture(live: Dictionary, captured: Dictionary, scene: String) -> bool:
	return live.get("mode") == "r_aya" and _valid_owner(live) and captured.get("kind") == "capture" \
		and captured.get("epoch") == live["epoch"] \
		and captured.get("visit") == live["visit"] and captured.get("r_owner") == live["r_owner"] \
		and captured.get("source", {}).get("scene") == scene


func _r_scalar(flags: Dictionary, key: String) -> bool:
	var value: Variant = flags.get(key)
	return value is int and value >= -2147483648 and value <= 4294967295


func _six_j1_cache(flags: Dictionary) -> int:
	if flags["763"] == 0:
		return 0
	if (flags["757"] | flags["758"]) != 0:
		return 1
	return 2 if flags["766"] == 0 else 3


func _match_named_receipt(observed: Dictionary, live: Dictionary, scene: String, pc: int, native: Dictionary) -> bool:
	var target: Dictionary = observed.get("target", {})
	return observed.get("source") == "OTR" and observed.get("scene") == scene and observed.get("pc") == pc \
		and observed.get("epoch") == live["epoch"] and observed.get("visit") == live["visit"] \
		and observed.get("r_owner") == live["r_owner"] and observed.get("named_load_completed") == true \
		and target.get("source") == native["source"] and target.get("scene") == native["scene"]
