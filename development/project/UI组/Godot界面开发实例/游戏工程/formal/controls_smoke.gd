extends SceneTree

const Controls = preload("res://formal/controls.gd")
const Store = preload("res://formal/vendor/execution_store.gd")
const Flow = preload("res://formal/vendor/flow_navigation.gd")


func _initialize() -> void:
	var paths := OS.get_cmdline_user_args()
	if paths.size() != 3:
		_failure("Usage: <manifest> <text-root> <flow-dir>")
		return
	var store := Store.new()
	var flow := Flow.new()
	var controls := Controls.new()
	var epoch := "control-smoke"
	if not store.open_manifest(paths[0], paths[1]) or not flow.load_catalog(paths[2]) \
			or not flow.begin_epoch(epoch) or not controls.configure(store, flow, paths[2]).get("ok"):
		_failure("Could not load r07 inputs: " + store.last_error + " | " + str(flow.last_error))
		return
	var state := controls.initial_state()
	var reference := store.entry()
	var visit := "1"
	var entered := controls.enter(reference, state, epoch, visit)
	state = entered.get("state", state)
	var lines := 0
	for counter in range(1500):
		var scene := store.load_scene(reference["source"], reference["scene"])
		var step := store.step_at(scene, reference["step"])
		if step.is_empty():
			_failure(store.last_error)
			return
		var plan := controls.resolve(reference, step, state, epoch, visit)
		if step["kind"] == "line":
			if store.read_line(scene, step).is_empty():
				_failure("Formal text could not be read at " + step["id"])
				return
			lines += 1
		match plan["kind"]:
			"blocked":
				_failure(str(plan))
				return
			"service":
				var service_receipt := _receipt(plan)
				var stale := service_receipt.duplicate()
				stale["visit_id"] = "wrong"
				if controls.finish(reference, step, plan["state"], epoch, visit, stale)["kind"] != "blocked":
					_failure("Service admitted another visit")
					return
				plan = controls.finish(reference, step, plan["state"], epoch, visit, service_receipt)
				if plan["kind"] != "video":
					_failure("Opening animation did not request OP1: " + str(plan))
					return
				var media_receipt := _receipt(plan)
				media_receipt.merge(plan["action"]["media"])
				plan = controls.finish(reference, step, plan["state"], epoch, visit, media_receipt)
				if plan["kind"] != "jump":
					_failure("Film did not resume original opening: " + str(plan))
					return
			"choice":
				if reference["scene"] != "s01_02c.sob" or plan["options"].size() != 2 or lines != 709:
					_failure("First choice or run-up differs from the documented r07 entry: %d" % lines)
					return
				var paths_observed: Array = []
				for row: int in range(2):
					var picked := controls.choose(reference, step, "row-%d" % row, state, epoch, visit)
					var after: Dictionary = picked.get("state", {}).get("ot", {}).get("flags", {})
					paths_observed.append(picked.get("target", {}).get("scene"))
					if picked["kind"] != "jump" or after.get("791") != row or after.get("372") != 1 \
							or after.get("913") != row or after.get("807") != row or after.get("808") != 1:
						_failure("First choice flag or history write differs on row %d" % row)
						return
				if paths_observed != ["s01_02d1.sob", "s01_02d2.sob"] or state["ot"]["flags"]["808"] != 0:
					_failure("First choice targets or snapshot isolation differ")
					return
				if not _film_checks(controls, store, epoch, state):
					_failure("Movie and credits owner, identity, skip, or completion flags differ")
					return
				print("PASS r07 control runner startup through %d actual script lines, both S01_02C rows, OP2, and credits policy; media receipts are fixtures" % lines)
				quit(0)
				return
		state = plan.get("state", state)
		var target: Dictionary = plan.get("target", {})
		if target.is_empty():
			target = store.next_reference(scene, step["id"])
		if target.is_empty():
			_failure("No reference after " + step["id"])
			return
		if target["scene"] != reference["scene"]:
			visit = str(counter + 2)
			entered = controls.enter(target, state, epoch, visit)
			if entered["kind"] == "blocked":
				_failure(str(entered))
				return
			state = entered.get("state", state)
		reference = target
	_failure("No first choice found")



func _film_checks(controls: RefCounted, store: RefCounted, epoch: String, original: Dictionary) -> bool:
	var parent_id: String = original["ot"]["parent"]["stack_frame_id"]
	var scene: Dictionary = store.load_scene("OT", "s01_15b.sob")
	var step: Dictionary = scene["steps"][-1]
	var reference := {"source": "OT", "scene": scene["scene"], "step": step["id"]}
	var visit := "credits-test"
	var native: Dictionary = controls.resolve(reference, step, original, epoch, visit)
	if native.get("kind") != "service" or native["action"]["args"].has("adapter_id"):
		return false
	var cancelled := _receipt(native)
	cancelled["state"] = "cancelled"
	cancelled["cancel_input"] = "escape"
	var ended: Dictionary = controls.finish(reference, step, native["state"], epoch, visit, cancelled)
	if ended.get("kind") != "jump" or ended["state"]["ot"]["flags"]["7"] != 0 \
			or ended["state"]["ot"]["flags"]["478"] != 1 or ended["state"]["ot"]["parent"]["stack_frame_id"] != parent_id:
		return false
	var preferred := original.duplicate(true)
	preferred["profile"]["credits_presentation"] = "subtitled_mp4"
	var adapted: Dictionary = controls.resolve(reference, step, preferred, epoch, visit)
	if adapted.get("kind") != "service" or adapted["action"]["args"].get("adapter_id") != "same_character_subtitled_ed":
		return false
	var video := _receipt(adapted)
	if controls.finish(reference, step, adapted["state"], epoch, visit, video).get("kind") != "blocked":
		return false
	video["adapter_id"] = adapted["action"]["args"]["adapter_id"]
	video.merge(adapted["action"]["args"]["adapter_media"])
	var fully_seen: Dictionary = controls.finish(reference, step, adapted["state"], epoch, visit, video)
	if fully_seen.get("kind") != "jump" or fully_seen["state"]["ot"]["flags"]["7"] != 1 \
			or fully_seen["state"]["ot"]["flags"]["478"] != 1:
		return false
	var hiyoko: Dictionary = store.load_scene("OT", "s02_15c.sob")
	var hiyoko_tail: Dictionary = hiyoko["steps"][-1]
	var hiyoko_credits: Dictionary = controls.resolve({"source": "OT", "scene": hiyoko["scene"], "step": hiyoko_tail["id"]},
		hiyoko_tail, preferred, epoch, visit)
	if hiyoko_credits.get("kind") != "service" or hiyoko_credits["action"]["args"].has("adapter_id"):
		return false
	var op2: Dictionary = store.load_scene("OT", "s04_06j2.sob")
	var op2_tail: Dictionary = op2["steps"][-1]
	var op2_reference := {"source": "OT", "scene": op2["scene"], "step": op2_tail["id"]}
	var playing: Dictionary = controls.resolve(op2_reference, op2_tail, original, epoch, visit)
	if playing.get("kind") != "video" or playing["action"]["media"].get("use_id") != 50760:
		return false
	var op2_done := _receipt(playing)
	op2_done.merge(playing["action"]["media"])
	var continued: Dictionary = controls.finish(op2_reference, op2_tail, playing["state"], epoch, visit, op2_done)
	if continued.get("kind") != "jump" or continued["state"]["ot"]["flags"]["708"] != 1 \
			or continued["state"]["ot"]["flags"]["0:1"] != 1 or continued["target"]["scene"] != "s04_07a.sob":
		return false
	var non_fresh := original.duplicate(true)
	non_fresh["ot"]["flags"]["905"] = 1
	var bypass: Dictionary = controls.resolve(op2_reference, op2_tail, non_fresh, epoch, visit)
	return bypass.get("kind") == "jump" and bypass["state"]["ot"]["flags"]["708"] == 1 \
		and bypass["state"]["ot"]["flags"]["0:1"] == 0


func _receipt(plan: Dictionary) -> Dictionary:
	return {"operation_id": plan["operation_id"], "epoch": plan["epoch"], "visit_id": plan["visit_id"],
		"state": "ended", "did_start": true, "did_attempt_open": true, "released": true}


func _failure(message: String) -> void:
	printerr(message)
	quit(1)
