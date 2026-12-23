extends SceneTree

const Runtime = preload("otr_aya_runtime.gd")


func _initialize() -> void:
	var path: String = get_script().resource_path.get_base_dir()
	var cues := _index(path.path_join("OTR亚衣公共原位.jsonl"), "step", "id")
	var control := _index(path.path_join("OTR亚衣后段控制.jsonl"), "exit", "resolver")
	var overlay := _index(path.path_join("OTR亚衣产品叠加.jsonl"), "exit", "resolver")
	if cues.size() != 4 or not control.has("otr.ai_04b_dispatch") or overlay.size() != 2:
		_fail("Cannot read generated R control files.")
		return
	var parameters := OS.get_cmdline_user_args()
	if not parameters.is_empty() and not _use_execution(path, parameters, cues, control, overlay):
		_fail("Cannot read the installed G02 Aya control contract.")
		return
	var planner := Runtime.new()
	var live := {"mode": "r_aya", "epoch": "route-a", "visit": "shared-body", "r_owner": "live-r",
		"scene": "s03c_04b.sob", "pc": 104, "body_started": false, "body_completed": false,
		"r_flags": {"766": 1, "763": 1, "757": 0, "758": 0},
		"r_01d": {"epoch": "route-a", "r_owner": "live-r", "scene": "s03c_01d.tob", "pc": 15209,
			"accepted": true, "row": 1}}
	var captured: Dictionary = planner.capture(cues["r-aya-capture-04b-104"], live)
	if captured.get("cache_718") != 0:
		_fail("A refusal wrongly cleared inherited acceptance.")
		return
	var cut: Dictionary = cues["r-aya-branch-04b-50716"]
	live["pc"] = 50716
	var wait := {"epoch": "route-a", "visit": "shared-body", "source": "OT", "scene": "s03c_04b.sob",
		"pc": 50676, "guard_pc": 50700, "result": "return"}
	if planner.plan_04b_cut(cut, live, captured, wait).get("kind") != "wait":
		_fail("An original early return was treated as normal text completion.")
		return
	wait["result"] = "normal_success"
	if planner.plan_04b_cut(cut, live, captured, wait).get("target", {}).get("scene") != "s03c_04b.tob":
		_fail("The normal shared wait cannot reach the R gate.")
		return
	live["body_completed"] = true
	var middle: Dictionary = control["otr.ai_04b_dispatch"]
	var observed := _named(live, "s03c_04b.tob", 54784, "s03c_04b1.tob", 302)
	if planner.plan_tail(middle, live, captured, observed).get("target", {}).get("scene") != "s03c_04b1.tob":
		_fail("The inherited acceptance did not choose the original R04B1.")
		return
	var accept: Dictionary = control["otr.ai_04b1_canonical_slice"]
	var loaded := {"epoch": live["epoch"], "visit": live["visit"], "r_owner": live["r_owner"],
		"source": "OTR", "scene": "s03c_04b1.tob", "native_entry_at": 302,
		"named_load_completed": true, "scheduled_r_site_effects_done": true, "public_stage_reconciled": false}
	if planner.plan_shared_body(accept, live, loaded).get("kind") != "wait":
		_fail("The shared acceptance body entered before its stage transition.")
		return
	loaded["public_stage_reconciled"] = true
	if planner.plan_shared_body(accept, live, loaded).get("target", {}).get("step") != "line-code-51132-index-0":
		_fail("The shared acceptance body resumed at the wrong OT address.")
		return
	var accept_tail: Dictionary = overlay["otr.ai_04b1_tail_or_ot_original"]
	var return_receipt := _named(live, "s03c_04b1.tob", 8390, "s03c_04c.tob", 730)
	if planner.plan_accepted_04b_tail(accept_tail, live, return_receipt).get("target", {}).get("scene") != "s03c_04c.tob":
		_fail("The accepted branch bypassed the real R04C load.")
		return
	live["scene"] = "s04_05i.sob"
	live["pc"] = 21940
	live["r_flags"].merge({"1": 1, "2": 0, "3": 1})
	var r_05i_receipt: Dictionary = {"epoch": "route-a", "visit": live["visit"], "r_owner": "live-r",
		"scene": "s04_05i.tob", "pc": 26979, "accepted": true, "result_slot": 752, "row": 1}
	var menu: Dictionary = cues["r-aya-paired-05i-21940"]
	if planner.plan_paired_05i(menu, live, 1, r_05i_receipt).get("kind") != "wait":
		_fail("A R row disabled by the original G1&G2&G3 was accepted.")
		return
	r_05i_receipt["row"] = 0
	var paired: Dictionary = planner.plan_paired_05i(menu, live, 0, r_05i_receipt)
	if paired.get("kind") != "paired_choice":
		_fail("The two original menus could not take the same live row.")
		return
	live["scene"] = "s04_06j1.sob"
	live["pc"] = 104
	live["visit"] = "fourth-gate"
	live["r_05i"] = paired["r_05i"]
	live["r_predecessor"] = _named(live, "s04_05i.tob", 27043, "s04_06j1.tob", 182)
	live["r_predecessor"]["prior_visit"] = paired["r_05i"]["visit"]
	var capture_cue: Dictionary = cues["r-aya-capture-06j1-104"]
	var chapter: Dictionary = overlay["otr.ai_06j1_or_ot_original"]
	var variants: Array[Dictionary] = [
		{"flags": {"763": 0, "757": 1, "758": 0, "766": 1}, "expect": 0},
		{"flags": {"763": 1, "757": 0, "758": 2, "766": 1}, "expect": 1},
		{"flags": {"763": 1, "757": 0, "758": 0, "766": 0}, "expect": 2},
		{"flags": {"763": 1, "757": 0, "758": 0, "766": 1}, "expect": 3},
	]
	for variant in variants:
		live["r_flags"] = variant["flags"]
		live["body_completed"] = false
		captured = planner.capture(capture_cue, live)
		var expected: int = variant["expect"]
		if captured.get("cache_718") != expected:
			_fail("The original fourth gate order differs.")
			return
		var row: Dictionary = chapter["args"]["tail_cases"][expected]
		observed = _named(live, "s04_06j1.tob", row["record"], row["native"]["scene"], row.get("target_offset", 0))
		if planner.plan_tail(chapter, live, captured, observed).get("kind") != "wait":
			_fail("A real R body wait was bypassed.")
			return
		live["body_completed"] = true
		observed["epoch"] = "wrong-epoch"
		if planner.plan_tail(chapter, live, captured, observed).get("kind") != "wait":
			_fail("An old load callback could advance the story.")
			return
		observed["epoch"] = live["epoch"]
		var result: Dictionary = planner.plan_tail(chapter, live, captured, observed)
		var target: Dictionary = result.get("target", {})
		if target.get("source") != row["target"]["source"] or target.get("scene") != row["target"]["scene"]:
			_fail("The selected fourth gate exit differs from the native descriptor.")
			return
		if expected == 3 and not result.get("edge_id", "").ends_with(":OTR:s03c_06a.tob"):
			_fail("A successful R route cannot unlock the supplemental flow link.")
			return
	print("PASS R 04B/04B1, paired 05I, and four R 06J1 entry/exit rules with isolated host receipts")
	quit(0)


func _index(path: String, field: String, key: String) -> Dictionary:
	var result := {}
	for line: String in FileAccess.get_file_as_string(path).split("\n", false):
		var row: Variant = JSON.parse_string(line)
		if not row is Dictionary:
			return {}
		var data: Dictionary = row[field]
		var id: String = data.get(key, data["id"])
		result[id] = data
	return result


func _use_execution(path: String, parameters: PackedStringArray, cues: Dictionary, control: Dictionary, overlay: Dictionary) -> bool:
	if parameters.size() != 2:
		return false
	var script: Script = load(path.path_join("../执行稿/execution_store.gd").simplify_path())
	var store: RefCounted = script.new()
	if not store.open_manifest(parameters[0], parameters[1]):
		return false
	var shared: Dictionary = store.load_scene("OT", "s03c_04b.sob")
	var fourth: Dictionary = store.load_scene("OT", "s04_06j1.sob")
	var middle: Dictionary = store.load_scene("OTR", "s03c_04b.tob")
	var accept: Dictionary = store.load_scene("OTR", "s03c_04b1.tob")
	if shared.is_empty() or fourth.is_empty() or middle.is_empty() or accept.is_empty():
		return false
	for scene: Dictionary in [shared, fourth]:
		var steps: Array = scene["steps"]
		var wrapper: Dictionary = store.control_request(scene, steps[-1]["id"])
		if wrapper.is_empty() or not wrapper.get("args", {}).has("original_control"):
			return false
		overlay[wrapper["resolver"]] = wrapper
		var entry: Dictionary = steps[0]
		if entry.get("command") != "flow.r_aya":
			return false
		cues[entry["id"]] = entry
	var fence: Dictionary = store.control_request(shared, "r-aya-branch-04b-50716")
	if fence.is_empty() or fence.get("args", {}).get("original_continuation", {}).get("step") != "line-code-51132-index-0":
		return false
	cues[fence["id"]] = fence
	for scene: Dictionary in [middle, accept]:
		var wrapper: Dictionary = store.control_request(scene, scene["steps"][-1]["id"])
		if wrapper.is_empty():
			return false
		control[wrapper["resolver"]] = wrapper
	return true


func _named(live: Dictionary, source: String, pc: int, target: String, offset: int) -> Dictionary:
	return {"epoch": live["epoch"], "visit": live["visit"], "r_owner": live["r_owner"],
		"source": "OTR", "scene": source, "pc": pc, "named_load_completed": true,
		"target": {"source": "OTR", "scene": target, "offset": offset}}


func _fail(message: String) -> void:
	printerr(message)
	quit(1)
