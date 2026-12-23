extends SceneTree

func _initialize() -> void:
	var path: String = get_script().resource_path.get_base_dir()
	var script: Script = load(path.path_join("flow_navigation.gd"))
	if script == null or not script.can_instantiate():
		printerr("flow module cannot load")
		quit(1)
		return
	var model: RefCounted = script.new()
	var error := _check(model, path)
	if error.is_empty():
		print("PASS flow and R route link, 54 choices, 64 guarded exits, return/title and original OP1 handshake")
	else:
		printerr(error)
	quit(0 if error.is_empty() else 1)


func _check(model: RefCounted, path: String) -> String:
	if not model.load_catalog(path):
		return "catalog load failed"
	if model.load_catalog(path.path_join("missing")):
		return "invalid reload was accepted"
	for view in ["asuka", "ai", "truth"]:
		var projection: Dictionary = model.project_view(view)
		if projection["placements"].is_empty() or not projection["links"].is_empty():
			return "initial projection bounds failed"
		for slot in projection["placements"]:
			if not slot["locked"] or slot.has("node_id") or slot.has("title") or slot.has("preview_key") or slot.has("can_jump"):
				return "locked projection exposed metadata"
	var first := "OT:s00_00.sob"
	var next := "OT:s01_01a.sob"
	var shared := "OT:s03c_01a.sob"
	var edge := "OT:s00_00.sob@SOB_CODE:932:jump:OT:s01_01a.sob"
	if not model.begin_epoch("test-1") or model.request_jump(first) != "":
		return "unvisited scene acquired jump"
	if model.note_visit("stale", first, {}) or model.note_visit("test-1", "OTV:P03_01A", {}):
		return "untrusted visit reached visible state"
	if not model.note_visit("test-1", first, {"title": "visited title", "preview_key": "from live scene"}):
		return "live scene did not reveal"
	if model.request_jump(first) != "" or not model.bind_bookmark("test-1", first, "bookmark-1"):
		return "checkpoint authorization before bind"
	if model.note_transition("test-1", edge, first, "OT:s01_02a.sob"):
		return "wrong destination accepted"
	if not model.note_transition("test-1", edge, first, next) or not model.project_view("asuka")["links"].is_empty():
		return "link exposed a locked endpoint"
	if not model.note_visit("test-1", next, {}) or model.project_view("asuka")["links"].size() != 1:
		return "observed link was not published after arrival"
	if not model.note_visit("test-1", shared, {"title": "shared scene"}):
		return "shared scene did not reveal"
	for view in ["naru", "ai"]:
		var items: Array = model.project_view(view)["placements"].filter(func(slot): return slot.get("node_id") == shared)
		if items.size() != 1 or items[0]["title"] != "shared scene":
			return "read identity did not cross views"
	var r_flow_error := _check_r_aya_link(model)
	if not r_flow_error.is_empty():
		return r_flow_error
	var ticket: String = model.request_jump(first)
	if ticket.is_empty() or model.request_jump(first) != "" or not model.confirm_jump("wrong").is_empty():
		return "jump ticket can be bypassed"
	var confirmed: Dictionary = model.confirm_jump(ticket)
	if confirmed.get("bookmark_id") != "bookmark-1" or not model.confirm_jump(ticket).is_empty():
		return "jump ticket did not bind to exactly one snapshot"
	var expired: String = model.request_jump(first)
	if not model.begin_epoch("test-2") or not model.confirm_jump(expired).is_empty() or model.request_jump(first) != "":
		return "old jump survived epoch change"
	if model.project_view("asuka")["placements"].filter(func(slot): return slot.get("node_id") == first).size() != 1:
		return "epoch change removed progress"
	if model.begin_epoch("test-1"):
		return "expired epoch was reactivated"
	var controls_error := _test_choices(model, path)
	if not controls_error.is_empty():
		return controls_error
	var guards_error := _test_gated_exits(path)
	if not guards_error.is_empty():
		return guards_error
	var opening_error := _test_opening(path)
	if not opening_error.is_empty():
		return opening_error
	return _test_returns(model)


func _check_r_aya_link(model: RefCounted) -> String:
	var bridge := "OT:s04_06j1.sob"
	var next := "OTR:s03c_06a.tob"
	var edge := "OT:s04_06j1.sob@SOB_CODE:6524:otr.ai_06j1_or_ot_original:OTR:s03c_06a.tob"
	if not model.note_visit("test-1", bridge, {"title": "shared bridge"}):
		return "shared R route bridge cannot be recorded"
	for view in ["truth", "ai"]:
		var slots: Array = model.project_view(view)["placements"].filter(func(slot): return slot.get("node_id") == bridge)
		if slots.size() != 1 or slots[0].get("title") != "shared bridge":
			return "R route bridge does not share one read identity across pages"
	if model.request_jump(next) != "" or not model.note_transition("test-1", edge, bridge, next) \
		or not model.project_view("ai")["links"].is_empty():
		return "R route link exposed locked content"
	if not model.note_visit("test-1", next, {}) or model.project_view("ai")["links"].size() != 1 \
		or not model.project_view("truth")["links"].is_empty():
		return "observed R route link is not scoped to an unlocked shared view"
	return ""


func _test_choices(model: RefCounted, path: String) -> String:
	var file := FileAccess.open(path.path_join("连接证据.jsonl"), FileAccess.READ)
	var tested := 0
	var seed := {"1": 1, "2": 1, "3": 1, "791": 0, "792": 0, "793": 0,
		"794": 0, "797": 0, "799": 0, "801": 0}
	while not file.eof_reached():
		var line := file.get_line()
		if line.is_empty():
			continue
		var edge: Dictionary = JSON.parse_string(line)
		if not edge["evidence"].has("OTChoice"):
			continue
		var flags := seed.duplicate()
		if edge["from"] == "OT:s04_05i.sob":
			flags["801"] = 1
		var row: int = edge["condition"]["accepted_row"]
		var plan: Dictionary = model.plan_ot_choice("test-2", edge["from"], edge["source_anchor"]["offset"], row, flags, true)
		if plan.get("target") != edge["to"] or plan.get("global_writes", []).is_empty():
			return "source choice plan failed: " + edge["edge_id"]
		tested += 1
	if tested != 54:
		return "unexpected source choice row count"
	var ordinary := "OT:s01_02c.sob"
	var wrapped: Dictionary = model.plan_ot_choice("test-2", ordinary, 15612, 1, {"791": 0xffffffff}, true)
	if wrapped.get("global_writes", []).filter(func(write): return write["index"] == 791 and write["value"] == 0).size() != 1:
		return "u32 increment did not wrap"
	var early := "OT:s03_03b.sob"
	var later := "OT:s04_05i.sob"
	if not model.plan_ot_choice("test-2", early, 27780, 0, {"801": 1}, true).is_empty():
		return "03B conditional row was enabled"
	if not model.plan_ot_choice("test-2", later, 21940, 1, {"1": 1, "2": 1, "3": 2, "801": 1}, true).is_empty():
		return "05I bitwise condition was ignored"
	if not model.plan_ot_choice("test-2", later, 21940, 1, {"1": 1, "2": 1, "3": 1}, true).is_empty():
		return "missing live flag was defaulted"
	if not model.plan_ot_choice("test-2", ordinary, 15612, 1, {"791": 0}, false).is_empty():
		return "live disabled row was ignored"
	return ""


func _test_returns(model: RefCounted) -> String:
	var parent := {"source": "OT", "scene": "main.sob", "offset": 1984, "epoch": "test-2"}
	var scenes := {"s01_19a.sob": [2, 3], "s02_17a.sob": [1, 3], "s03_23a.sob": [1, 2]}
	for scene: String in scenes:
		for i in range(16):
			var flags := {"1": i & 1, "2": (i >> 1) & 1, "3": (i >> 2) & 1, "681": (i >> 3) & 1}
			var other: Array = scenes[scene]
			var enters_extra: bool = flags[str(other[0])] == 1 and flags[str(other[1])] == 1 and flags["681"] == 0
			var latch: Dictionary = model.capture_ot_route_latch("test-2", scene, 104, flags)
			var result: Dictionary = model.plan_ot_route_close("test-2", scene, latch, parent, true)
			if result.get("kind") != ("jump" if enters_extra else "return") or result["writes"].size() != 2:
				return "OT route complete state matrix differs"
			if enters_extra and result["target"]["scene"] != "s03_24.sob":
				return "OT extra scene identity differs"
			if not model.plan_ot_route_close("test-2", scene, latch, parent, false).is_empty():
				return "OT scene closed before visible completion"
	var extra: Dictionary = model.plan_ot_scene_return("test-2", "s03_24.sob", {"892": 0}, parent, true)
	if extra.get("ret") != 5836 or extra.get("writes", []).size() != 1 or extra["writes"][0]["index"] != 681:
		return "OT extra completion flag differs"
	var gallery_parent := parent.duplicate()
	gallery_parent["offset"] = 1364
	var gallery: Dictionary = model.plan_ot_scene_return("test-2", "s03_24.sob", {"892": 1}, gallery_parent, true)
	if gallery.get("ret") != 5724 or not gallery.get("writes", [0]).is_empty():
		return "OT gallery return wrote ordinary completion"
	if not model.plan_ot_scene_return("test-2", "s03_24.sob", {"892": 1}, parent, true).is_empty():
		return "OT gallery incorrectly returned to ordinary parent"
	var final: Dictionary = model.plan_ot_scene_return("test-2", "s04_29a.sob", {"910": 0}, parent, true)
	if final.get("ret") != 4088 or final.get("writes", []).map(func(write): return int(write["index"])) != [4, 755]:
		return "OT final chapter did not retain the original two writes"
	for i in range(4):
		var flags := {"4": i & 1, "5": (i >> 1) & 1}
		var title: Dictionary = model.plan_ot_title_after_reset("test-2", flags, 128, true)
		if title.get("scene") != ("title2.sob" if i == 3 else "title.sob"):
			return "OT title branch short-circuited the two completion flags"
	if not model.plan_ot_title_after_reset("test-2", {"4": 1, "5": 1}, 128, false).is_empty():
		return "OT title branch ran before reset"
	return ""


func _test_gated_exits(path: String) -> String:
	var provider: Script = load(path.path_join("ot_guard_runtime.gd"))
	if provider == null or not provider.can_instantiate():
		return "original guard model failed to load"
	var runtime: RefCounted = provider.new()
	var file := FileAccess.open(path.path_join("OT状态分支.jsonl"), FileAccess.READ)
	var cases := 0
	var groups := 0
	while not file.eof_reached():
		var line := file.get_line()
		if line.is_empty():
			continue
		var record: Dictionary = JSON.parse_string(line)
		var control: Dictionary = record["exit"]
		var args: Dictionary = control["args"]
		groups += 1
		for witness: Dictionary in args["witness_cases"]:
			var flags: Dictionary = witness["input_globals"].duplicate()
			flags["913"] = 99
			var captured: Dictionary = runtime.capture(control, flags, args["guard_start"], "native-epoch")
			var expected: Variant = witness["guard_latch"]
			if expected is Dictionary:
				expected = flags["913"]
			if captured.is_empty() or captured.get("selector") != expected:
				return "native guard capture failed " + record["scene"] + " with " + str(witness["input_globals"])
			if not _check_writes(captured["writes"], witness["guard_writes"]):
				return "native guard writes differ " + record["scene"]
			for write: Dictionary in captured["writes"]:
				flags[str(write["index"])] = write["value"]
			var planned: Dictionary = runtime.plan(control, flags, captured, args["dispatch_start"], "native-epoch", true)
			if planned.get("target") != witness["target"] or planned.get("h1") != witness["h1"] or planned.get("ret") != witness["ret"]:
				return "native guarded exit failed " + record["scene"] + " with " + str(witness["input_globals"])
			if not _check_writes(planned["writes"], witness["tail_writes"]):
				return "native tail writes differ " + record["scene"]
			if not runtime.plan(control, flags, captured, args["dispatch_start"], "stale-epoch", true).is_empty():
				return "stale guard passed " + record["scene"]
			cases += 1
	return "" if cases == 64 and groups == 27 else "unexpected guarded scene/sample counts"


func _check_writes(found: Array, expected: Array) -> bool:
	if found.size() != expected.size():
		return false
	for i in range(found.size()):
		var old: Dictionary = expected[i]
		var new: Dictionary = found[i]
		if new["index"] != old["target"]["index"] or new["offset"] != old["target"]["offset"] or new["source_pc"] != old["pc"] or new["value"] != old["value"]:
			return false
	return true


func _test_opening(path: String) -> String:
	var script: Script = load(path.path_join("ot_opening_runtime.gd"))
	if script == null or not script.can_instantiate():
		return "opening provider failed to load"
	var player: RefCounted = script.new()
	var file := FileAccess.open(path.path_join("入口和已证场尾.jsonl"), FileAccess.READ)
	var row: Dictionary = JSON.parse_string(file.get_line())
	var control: Dictionary = row["exit"]
	var frame := {"source": "OT", "scene": "main.sob", "resume": 1984, "epoch": "opening"}
	var session := {"parent": frame, "epoch": "opening", "phase": "entry", "pc": 612, "G905": 0}
	if player.plan(control, session).get("kind") != "call_animated_op":
		return "OP1 skipped the source animated OP"
	session["G905"] = 1
	var recovered: Dictionary = player.plan(control, session)
	if recovered.get("kind") != "replace_scene" or recovered.has("movie_seen_write"):
		return "non-fresh entry modified movie history"
	session.merge({"phase": "animation_return", "pc": 696, "animation_completed": true, "animation_epoch": "opening"}, true)
	session["settings"] = {"H5_4": 2, "H9_6_4": 1}
	var disabled: Dictionary = player.plan(control, session)
	if disabled.get("reason") != "setting_off" or not disabled.has("movie_seen_write"):
		return "original bitwise movie gate changed"
	session["settings"] = {"H5_4": 1, "H9_6_4": 1, "H9_6_8": 0, "H9_6_5": 256}
	if player.plan(control, session).get("kind") != "hold":
		return "missing asset took a fake completion path"
	var key := "OT:DATA.LPK/op1.mpg"
	session["media"] = {"asset_key": key, "ready": true}
	var play: Dictionary = player.plan(control, session)
	if play.get("kind") != "play_movie" or play.get("parent_use_id") != 4946 or play.get("volume_centibels") != 0:
		return "OP1 either picked the wrong original asset or altered native volume"
	session.merge({"phase": "movie_wait", "media_generation": "op1-session"}, true)
	var event := {"epoch": "opening", "asset_key": key, "generation": "op1-session", "did_start": true,
		"state": "playing", "new_repeat_input": true, "old_G0_movie_seen": false}
	session["media_event"] = event
	if player.plan(control, session).get("kind") != "wait_movie":
		return "first view accepted an ordinary repeated-view action"
	event["new_escape"] = true
	if player.plan(control, session).get("kind") != "finish_device_and_restore":
		return "first view skipped without cleanup or rejected the original Escape edge"
	event["original_cleanup_completed"] = true
	var finished: Dictionary = player.plan(control, session)
	if finished.get("target", {}).get("scene") != "s01_01a.sob" or finished.get("movie_seen_write", {}).get("offset") != 3124:
		return "movie completion did not resume the correct parent/native successor"
	event["generation"] = "stale-device"
	if not player.plan(control, session).is_empty():
		return "stale movie device callback committed"
	return ""
