extends SceneTree
## Drives the existing Session with input rows from the reviewed original certificate.
## Media receipts are contract fixtures. This script loads no player scene and writes no saves.

const SessionScript = preload("res://formal/session.gd")
const Controls = preload("res://formal/controls.gd")
const Store = preload("res://formal/vendor/execution_store.gd")
const Flow = preload("res://formal/vendor/flow_navigation.gd")
const Data = preload("res://formal/data_paths.gd")
const MAX_EVENTS := 60000

func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var input := _argument("--otr-test-input=")
	var mode := _argument("--otr-test-mode=")
	var file := FileAccess.open(input, FileAccess.READ)
	var fixture: Variant = JSON.parse_string(file.get_as_text()) if file != null else null
	if not fixture is Dictionary or fixture.get("schema") != "wingless-session-route-test-input/1":
		quit(2)
		return
	if mode == "targeted":
		_run_targeted()
		return
	if mode not in ["original", "subtitled_mp4"]:
		quit(2)
		return
	_run_main(fixture, mode)


func _run_main(fixture: Dictionary, mode: String) -> void:
	var session := SessionScript.new()
	session.load_profile({"credits_presentation": mode})
	var choices: Array = fixture["choices"].duplicate(true)
	choices.append(fixture["verified_suffix_choice"])
	var event := session.boot("main")
	var observed := {"test": "natural_entry_protocol", "profile": mode, "read_lines": 0,
		"selected_choices": [], "checkpoints": [], "receipts": "synthetic_no_media_or_window"}
	var index := 0
	var previous := ""
	for counter in range(MAX_EVENTS):
		var scene: String = event.get("scene", "")
		var marker := "%s:%s" % [event.get("source", ""), scene]
		if marker != previous:
			if scene.begins_with("s03c_") or scene in ["s04_05i.sob", "s04_06j1.sob", "s03_23a.sob", "s03_24.tob"]:
				observed.checkpoints.append(marker)
			previous = marker
		match event.get("kind"):
			"line":
				observed["read_lines"] += 1
				event = session.advance()
			"choice":
				var scene_base := scene.get_basename()
				if index >= choices.size() or choices[index]["scene"] != scene_base:
					_finish(observed, "unproved_choice", event, 3)
					return
				var choice: Dictionary = choices[index]
				var option_id := "row-%d" % int(choice["row"])
				var enabled := false
				for option: Dictionary in event.get("options", []):
					if option.get("id") == option_id and option.get("enabled") == true:
						enabled = true
				if not enabled:
					_finish(observed, "original_choice_not_offered", event, 3)
					return
				observed.selected_choices.append({"scene": marker, "row": choice["row"],
					"original_wait": choice["original_wait"], "actual_step": event["step"]})
				index += 1
				event = session.choose(option_id)
			"action":
				var action: Dictionary = event["action"]
				var args: Dictionary = action.get("args", {})
				var service := String(args.get("service", ""))
				if service.begins_with("otr-") or service == "ot-main-reset":
					observed.checkpoints.append({"service": service, "at": event.get("step", ""), "native_entry_at": args.get("native_entry_at")})
				if service == "otr-credits" and mode == "original" and not args.has("adapter_id"):
					var negative := _receipt(action)
					negative.merge({"ok": false, "status": "service_not_bound", "reason": service, "did_start": false}, true)
					event = session.complete(event["token"], negative)
					var r: Dictionary = session.snapshot()["state"]["otr"]
					observed["blocked_flags"] = {"G712": r["flags"]["712"], "seen": r["flags"]["10:5"], "sr05_return": r.has("sr05_return")}
					var unchanged: bool = event.get("kind") == "blocked" and r["flags"]["712"] == 0 \
						and r["flags"]["10:5"] == 0 and not r.has("sr05_return")
					_finish(observed, "expected_baseline_default_19a_block" if unchanged else "unexpected_default_19a_advance", event, 0 if unchanged else 4)
					return
				if service == "otr-credits":
					if not _adapter_is_approved(args):
						_finish(observed, "unexpected_explicit_credit_contract", event, 4)
						return
					var wrong := _receipt(action)
					wrong["visit_id"] = "stale-test-visit"
					var after_wrong := session.complete(event["token"], wrong)
					if after_wrong.get("token") != event["token"]:
						_finish(observed, "stale_credit_receipt_advanced_session", after_wrong, 4)
						return
				event = session.complete(event["token"], _receipt(action))
			"blocked":
				_finish(observed, "current_product_block", event, 3)
				return
			"end", "title":
				var returned: bool = mode == "subtitled_mp4" and "OT:s03_23a.sob" in observed["checkpoints"]
				_finish(observed, "existing_product_coda_return" if returned else "unexpected_terminal", event, 0 if returned else 4)
				return
			_:
				_finish(observed, "unsupported_event", event, 4)
				return
	_finish(observed, "event_budget_exhausted", event, 4)


func _receipt(action: Dictionary) -> Dictionary:
	var args: Dictionary = action.get("args", {})
	var reply := {"ok": true, "state": "ended", "status": "ended", "did_start": true, "released": true}
	for key in ["epoch", "visit_id", "operation_id"]:
		if action.has(key):
			reply[key] = action[key]
		elif args.has(key):
			reply[key] = args[key]
	reply.merge(action.get("media", {}))
	reply.merge(args.get("adapter_media", {}), true)
	if args.has("adapter_id"):
		reply["adapter_id"] = args["adapter_id"]
	return reply


func _adapter_is_approved(args: Dictionary) -> bool:
	var media: Dictionary = args.get("adapter_media", {})
	return args.get("adapter_id") == "same_character_subtitled_ed" and media.get("source") == "OTV" \
		and int(media.get("use_id", -1)) == 609162 and media.get("asset_key") == "loose::media/data/ED_ai.usm"


func _finish(result: Dictionary, status: String, event: Dictionary, code: int) -> void:
	result["status"] = status
	var stop := {}
	for key in ["kind", "source", "scene", "step", "reason"]:
		if event.has(key):
			stop[key] = event[key]
	result["stop"] = stop
	print(JSON.stringify(result))
	quit(code)


func _argument(prefix: String) -> String:
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with(prefix):
			return argument.trim_prefix(prefix)
	return ""


func _run_targeted() -> void:
	var store := Store.new()
	var flow := Flow.new()
	var controls := Controls.new()
	var epoch := "otr-contract-test"
	if not store.open_manifest(Data.manifest_path(), Data.text_root()) or not flow.load_catalog(Data.flow_dir()) \
			or not flow.begin_epoch(epoch) or not controls.configure(store, flow, Data.flow_dir()).get("ok"):
		_finish({"test": "targeted_protocol"}, "failed_setup", {}, 2)
		return
	var result := {"test": "targeted_protocol", "state": "constructed_boundary_state", "checks": [],
		"receipts": "synthetic_no_media_or_window"}
	_check_credits(store, controls, epoch, result)
	_check_open04c(store, controls, epoch, result)
	_check_coda(store, controls, epoch, result)
	var all_ok := true
	for row: Dictionary in result["checks"]:
		all_ok = all_ok and row["ok"]
	_finish(result, "passed" if all_ok else "contract_mismatch", {}, 0 if all_ok else 4)


func _check_credits(store: Object, controls: Object, epoch: String, result: Dictionary) -> void:
	var reference := {"source": "OTR", "scene": "s03c_19a.tob", "step": "host-otr.ai_19a_after_sr05"}
	var step: Dictionary = store.step_at(store.load_scene("OTR", reference["scene"]), reference["step"])
	for profile in ["original", "subtitled_mp4"]:
		var state := _test_state(controls, epoch, profile)
		var plan: Dictionary = controls.resolve(reference, step, state, epoch, "19")
		var action: Dictionary = plan.get("action", {})
		var args: Dictionary = action.get("args", {})
		var requested: bool = plan.get("kind") == "service" and args.get("service") == "otr-credits"
		_check(result, "19A_%s_service_and_adapter" % profile, requested and \
			(_adapter_is_approved(args) if profile == "subtitled_mp4" else not args.has("adapter_id")), plan.get("kind"))
		if not requested or profile == "original":
			continue
		var pending: Dictionary = plan["state"]
		var ended := _receipt(action)
		var wrong := ended.merged({"use_id": 609161}, true)
		var stale := ended.merged({"visit_id": "old-19"}, true)
		var stopped := ended.merged({"state": "cancelled", "status": "cancelled", "cancel_input": "escape"}, true)
		var stale_done: Dictionary = controls.finish(reference, step, pending, epoch, "19", stale)
		var wrong_done: Dictionary = controls.finish(reference, step, pending, epoch, "19", wrong)
		_check(result, "19A_invalid_callback_identity", stale_done.get("kind") == "blocked" and wrong_done.get("kind") == "blocked",
			[stale_done.get("kind"), wrong_done.get("kind")])
		var early_repeat: Dictionary = controls.finish(reference, step, pending, epoch, "19",
			stopped.merged({"cancel_input": "repeat"}, true))
		_check(result, "19A_unseen_repeat_not_accepted", early_repeat.get("kind") == "blocked", early_repeat.get("kind"))
		for callback in [ended, stopped]:
			var finish: Dictionary = controls.finish(reference, step, pending, epoch, "19", callback)
			var flags: Dictionary = finish.get("state", {}).get("otr", {}).get("flags", {})
			var return_at: Variant = finish.get("target", {}).get("site")
			_check(result, "19A_%s_return" % callback["state"], finish.get("kind") == "jump" and flags.get("712") == 1 \
				and flags.get("10:5") == int(callback["state"] == "ended") and int(return_at if return_at != null else -1) == 450,
				{"kind": finish.get("kind"), "R20A_cursor": return_at, "G712": flags.get("712"), "seen": flags.get("10:5")})


func _check_open04c(store: Object, controls: Object, epoch: String, result: Dictionary) -> void:
	var scene: Dictionary = store.load_scene("OTR", "s03c_04c.tob")
	var reference := {"source": "OTR", "scene": scene["scene"], "step": scene["entry"]}
	var step: Dictionary = store.step_at(scene, scene["entry"])
	var state := _test_state(controls, epoch, "original")
	var wrong_mode := state.duplicate(true)
	wrong_mode["otr"]["flags"]["734"] = 1
	var blocked: Dictionary = controls.resolve(reference, step, wrong_mode, epoch, "04c")
	_check(result, "04C_recall_not_fresh", blocked.get("kind") == "blocked", blocked.get("kind"))
	var opened: Dictionary = controls.resolve(reference, step, state, epoch, "04c")
	var action: Dictionary = opened.get("action", {})
	var args: Dictionary = action.get("args", {})
	var valid: bool = opened.get("kind") == "service" and args.get("service") == "otr-04c-open" \
		and args.get("fresh") == true and int(args.get("native_entry_at", -1)) == 730 and int(args.get("wait_at", -1)) == 2023
	_check(result, "04C_requests_current_open_and_carries_stage_anchor", valid,
		{"kind": opened.get("kind"), "native_entry_at": args.get("native_entry_at"), "stage_anchor": args.get("wait_at")})
	if not valid:
		return
	var stale := _receipt(action).merged({"epoch": "old-epoch"}, true)
	var old: Dictionary = controls.finish(reference, step, opened["state"], epoch, "04c", stale)
	var done: Dictionary = controls.finish(reference, step, opened["state"], epoch, "04c", _receipt(action))
	var target: Dictionary = done.get("target", {})
	_check(result, "04C_current_receipt_only_and_shared_target", old.get("kind") == "blocked" \
		and done.get("kind") == "jump" and target.get("source") == "OT" and target.get("scene") == "s03c_04c.sob",
		{"old": old.get("kind"), "current": done.get("kind"), "target": target.get("scene"), "reason": done.get("reason", "")})


func _check_coda(store: Object, controls: Object, epoch: String, result: Dictionary) -> void:
	var source := {"source": "OTR", "scene": "s03_23a.tob", "step": "host-otr.ai_23a_coda_branch",
		"native_cursor": {"coordinate": "TOB_FILE", "site": 158}}
	var shared := {"source": "OT", "scene": "s03_23a.sob", "step": "line-14"}
	var scene: Dictionary = store.load_scene("OT", shared["scene"])
	var closure: Dictionary = {}
	for step: Dictionary in scene.get("steps", []):
		if step.get("resolver") == "ot.three_route_close":
			closure = step
	if closure.is_empty():
		_check(result, "23A_shared_closure_exists", false, null)
		return
	for expected_cache in [0, 1, -1]:
		var prior := _test_state(controls, epoch, "original")
		prior["otr"]["coda"] = {"epoch": epoch, "parent_frame_id": "r03-test-parent"}
		prior["otr"]["flags"].merge({"1": 1, "2": 1, "609": int(expected_cache == 1), "734": int(expected_cache == -1)}, true)
		var enter: Dictionary = controls.enter(source, prior, epoch, "r23")
		if expected_cache == -1:
			_check(result, "23A_revisit_block", enter.get("kind") == "blocked", enter.get("kind"))
			continue
		var entered: Dictionary = enter.get("state", {})
		var cache: Variant = entered.get("otr", {}).get("coda", {}).get("cache")
		var correct: bool = enter.get("kind") == "jump" and enter.get("target", {}).get("step") == "line-14" and cache == expected_cache
		_check(result, "23A_open_cache_%d" % expected_cache, correct, {"cache": cache, "kind": enter.get("kind")})
		if not correct:
			continue
		var open: Dictionary = controls.before_step(shared, store.step_at(scene, "line-14"), entered, epoch, "shared-23")
		var action: Dictionary = open.get("action", {})
		_check(result, "23A_fresh_service_%d" % expected_cache, action.get("args", {}).get("service") == "otr-23a-open", open.get("kind"))
		var opened: Dictionary = controls.finish(shared, store.step_at(scene, "line-14"), open["state"], epoch, "shared-23", _receipt(action))
		var state: Dictionary = opened.get("state", {})
		if state.is_empty():
			_check(result, "23A_open_finish_%d" % expected_cache, false, opened.get("kind"))
			continue
		for pair in [["line-26", 2177], ["line-66", 4798]]:
			var step: Dictionary = store.step_at(scene, pair[0])
			var at := shared.merged({"step": pair[0]}, true)
			var wait: Dictionary = controls.before_step(at, step, state, epoch, "shared-23")
			_check(result, "23A_literal_%d_cache_%d" % [pair[1], expected_cache], wait.get("kind") == "line" \
				and wait.get("line", {}).get("synthetic_site") == pair[1], wait.get("kind"))
			state = wait.get("state", state)
			var continued: Dictionary = controls.after_line(at, step, state, epoch, "shared-23")
			state = continued.get("state", state)
		var close_at := shared.merged({"step": closure["id"]}, true)
		var close: Dictionary = controls.resolve(close_at, closure, state, epoch, "shared-23")
		if close.get("kind") != "service":
			_check(result, "23A_close_service_%d" % expected_cache, false, close.get("kind"))
			continue
		var returned: Dictionary = controls.finish(close_at, closure, close["state"], epoch, "shared-23", _receipt(close["action"]))
		var kept: Dictionary = returned.get("state", {}).get("otr", {}).get("flags", {})
		_check(result, "23A_close_return_cache_%d" % expected_cache,
			(returned.get("kind") == "blocked" and "R24" in returned.get("reason", "")) if expected_cache == 0
				else (returned.get("kind") in ["jump", "service"] and kept.get("608") == 1),
			{"kind": returned.get("kind"), "reason": returned.get("reason", ""), "G608": kept.get("608")})


func _test_state(controls: Object, epoch: String, profile: String) -> Dictionary:
	var state: Dictionary = controls.initial_state({"credits_presentation": profile})
	var parent: Dictionary = state["ot"]["parent"]
	parent.merge({"epoch": epoch, "stack_frame_id": "r03-test-parent", "source": "OT",
		"scene": "main.sob", "offset": 1984}, true)
	state["otr"]["owner"] = "r03-test-otr-owner"
	state["otr"]["r_01d"] = {"epoch": epoch, "accepted": true, "r_owner": state["otr"]["owner"],
		"scene": "s03c_01d.tob", "pc": 15209, "row": 0}
	return state


func _check(result: Dictionary, id: String, ok: bool, actual: Variant) -> void:
	result["checks"].append({"id": id, "ok": ok, "actual": actual})

