extends SceneTree

const Store = preload("res://execution_store.gd")


func _initialize() -> void:
	call_deferred("run")


func run() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() not in [3, 4]:
		fail("Expected manifest, text root, receipt path, and optional flow directory")
		return
	var store := Store.new()
	if not store.open_manifest(args[0], args[1]):
		fail(store.last_error)
		return
	var manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	var kind_counts: Dictionary = {}
	var source_counts: Dictionary = {}
	var seen_scenes: Dictionary = {}
	var checked_targets := 0
	var checked_host_requests := 0
	var checked_native_targets := 0
	var verified_scoped_returns := 0
	var rejected_return_probes := 0
	var checked_prompts := 0
	var checked_native_cues := 0
	var checked_restricted_scenes := 0
	var voiced_line_results := 0
	var checked_native_menu_labels := 0
	var checked_native_lines := 0
	var checked_scoped_lines := 0
	var checked_lines := 0
	for entry in manifest["scenes"]:
		var scene := store.load_scene(entry["source"], entry["scene"])
		if scene.is_empty():
			fail(store.last_error)
			return
		var source_stats: Dictionary = source_counts.get_or_add(scene["source"], {"scenes": 0, "lines": 0})
		source_stats["scenes"] += 1
		var ids: Dictionary = {}
		for step in scene["steps"]:
			ids[step["id"]] = true
		var source_index: Dictionary = seen_scenes.get_or_add(scene["source"], {})
		source_index[scene["scene"]] = ids
		if scene["coverage"].get("use_policy") == "site_only":
			checked_restricted_scenes += 1
			if scene.get("text_source") != null or scene["steps"].any(func(step):
				return step["kind"] == "line" and step.get("presentation_class") != "admitted_site_only"
			):
				fail("A site-only scene exposes manuscript: %s" % scene["scene"])
				return
		for prompt in scene.get("native_prompts", []):
			if store.read_line(scene, prompt).is_empty():
				fail("Cannot read the anchored menu prompt: %s" % store.last_error)
				return
			checked_prompts += 1
		for native_line in scene.get("native_lines", []):
			var visible := store.read_native_line(scene, native_line["id"])
			if visible.is_empty():
				fail("Cannot read the retained native line: %s" % store.last_error)
				return
			checked_native_lines += 1
			if native_line.get("presentation_class") == "admitted_site_only":
				if not visible.has("voice_gate") or not visible.has("voice"):
					fail("Admitted site-only line lost its gated voice")
					return
				checked_scoped_lines += 1
		for row in scene.get("native_controls", []):
			if row["status"] != "selected" or not row["step"].has("origin"):
				fail("Candidate leaked into native controls")
				return
			checked_native_cues += 1
		for menu in scene.get("native_menus", []):
			for option in menu["options"]:
				if store.read_line(scene, option).is_empty():
					fail("Cannot read the native menu label: %s" % store.last_error)
					return
				checked_native_menu_labels += 1
		for step in scene["steps"]:
			kind_counts[step["kind"]] = int(kind_counts.get(step["kind"], 0)) + 1
			if step["kind"] != "line":
				continue
			var visible := store.read_line(scene, step)
			if visible.is_empty():
				fail("%s / %s / %s: %s" % [scene["source"], scene["scene"], step["id"], store.last_error])
				return
			checked_lines += 1
			source_stats["lines"] += 1
			voiced_line_results += int(visible.has("voice"))
	for entry in manifest["scenes"]:
		var scene := store.load_scene(entry["source"], entry["scene"])
		for control in scene["steps"]:
			var kind: String = control["kind"]
			if kind in ["line", "action", "parallel"]:
				continue
			if kind in ["dispatch", "return", "call"]:
				var request := store.control_request(scene, control["id"])
				if request.is_empty() or not store.next_reference(scene, control["id"]).is_empty():
					fail("Invalid host control contract at %s / %s" % [scene["source"], scene["scene"]])
					return
				checked_host_requests += 1
				var candidates: Array = request.get("candidates", [])
				if kind == "call":
					candidates = [request["target"], request["resume"]]
				if candidates.is_empty():
					if not store.accept_host_target(scene, control["id"], store.entry()).is_empty():
						fail("Unrestricted host target accepted without evidence")
						return
					rejected_return_probes += int(kind == "return")
				for target in candidates:
					var valid := scoped_return_probe(store, scene, control["id"], target) if kind == "return" else (
						not store.accept_host_target(scene, control["id"], target).is_empty()
					)
					if not valid:
						fail("Host target failed: %s / %s / %s" % [scene["source"], scene["scene"], store.last_error])
						return
					checked_targets += 1
					checked_native_targets += int(target.has("site"))
					verified_scoped_returns += int(kind == "return")
				continue
			var options: Array = [{"id": ""}]
			if kind == "choice":
				options = control["options"]
			elif kind == "branch":
				options = control["cases"]
			for option in options:
				var destination := store.next_reference(scene, control["id"], option["id"])
				if kind in ["end", "blocked"]:
					if not destination.is_empty() or not store.last_error.is_empty():
						fail("Terminal step produced a successor")
						return
					continue
				var indexed: Dictionary = seen_scenes.get(destination.get("source"), {})
				if not indexed.has(destination.get("scene")) or (
					destination.has("step") and not indexed[destination["scene"]].has(destination["step"])
				):
					fail("Invalid branch destination from %s / %s" % [scene["source"], scene["scene"]])
					return
				checked_targets += 1
				checked_native_targets += int(destination.has("site"))
	var opening := opening_line(store)
	if opening.is_empty():
		fail("Opening did not reach a line: %s" % store.last_error)
		return
	var ota_transition := check_ota_transition(store)
	if ota_transition.is_empty():
		fail("OTA 54_1 still exposes the old background before the original transition")
		return
	var choice_probe := {}
	if args.size() == 4:
		choice_probe = check_original_choice(store, args[3])
		if choice_probe.is_empty():
			fail("Original OT selection did not yield a valid state-write plan")
			return
	var receipt := FileAccess.open(args[2], FileAccess.WRITE)
	if receipt == null:
		fail("Cannot write the test receipt")
		return
	receipt.store_string(JSON.stringify({
		"engine": Engine.get_version_info(), "scenes": manifest["scenes"].size(),
		"steps": kind_counts, "by_source": source_counts,
		"lines_read_and_verified": checked_lines, "terminal_targets_verified": checked_targets,
		"host_requests_verified": checked_host_requests,
		"native_targets_preserved": checked_native_targets, "scoped_return_contracts_checked": verified_scoped_returns,
		"return_candidates_empty_rejections": rejected_return_probes,
		"native_prompts_read": checked_prompts, "native_cues_read": checked_native_cues,
		"native_menu_labels_read": checked_native_menu_labels, "original_choice_probe": choice_probe,
		"native_lines_read": checked_native_lines,
		"scoped_native_lines_read": checked_scoped_lines,
		"restricted_scenes_checked": checked_restricted_scenes, "voice_references_read": voiced_line_results,
		"first_visible_reference": opening["visible"], "opening_host_gate": opening["gate"],
		"ota_transition_probe": ota_transition,
	}, "\t") + "\n")
	receipt.close()
	quit()


func scoped_return_probe(store: RefCounted, scene: Dictionary, step_id: String, target: Dictionary) -> bool:
	if not store.accept_host_target(scene, step_id, target).is_empty():
		return false
	var frame := {
		"epoch": "return-probe", "visit_id": "test-visit", "stack_frame_id": "test-caller-frame",
		"callee": {"source": scene["source"], "scene": scene["scene"]}, "resume": target,
	}
	var other := frame.duplicate(true)
	other["visit_id"] = "another-visit"
	if not store.accept_host_return(scene, step_id, target, frame, other).is_empty():
		return false
	if not store.accept_host_return(scene, step_id, store.entry(), frame, frame).is_empty():
		return false
	var parent: Dictionary = store.load_scene(target["source"], target["scene"])
	var restart := {"source": target["source"], "scene": target["scene"], "step": parent["entry"]}
	if target.has("site") and not store.accept_host_return(scene, step_id, restart, frame, frame).is_empty():
		return false
	return store.accept_host_return(scene, step_id, target, frame, frame) == target


func opening_line(store: RefCounted) -> Dictionary:
	var target: Dictionary = store.entry()
	var visited: Dictionary = {}
	var gate: Dictionary = {}
	while not target.is_empty():
		var identity := JSON.stringify(target)
		if visited.has(identity):
			return {}
		visited[identity] = true
		var scene: Dictionary = store.load_scene(target["source"], target["scene"])
		var step: Dictionary = store.step_at(scene, target["step"])
		if step.get("kind") == "line":
			return {"visible": target, "gate": gate} if not store.read_line(scene, step).is_empty() else {}
		if step.get("resolver") == "ot.opening_movie" and step.get("candidates", []).size() == 1:
			gate = {"reference": target, "resolver": step["resolver"], "media": step["media"],
				"actual_playback": "not_executed_in_data_probe"}
			target = store.accept_host_target(scene, step["id"], step["candidates"][0])
			continue
		target = store.next_reference(scene, target["step"])
	return {}


func check_ota_transition(store: RefCounted) -> Dictionary:
	var scene: Dictionary = store.load_scene("OTA", "54_1")
	if scene.is_empty():
		return {}
	var native: Array = []
	for step in scene["steps"]:
		if step.get("command") == "stage.background":
			return {}
		if step["id"] in ["ota:54_1:160", "ota:54_1:194", "ota:54_1:212"]:
			native.append(step)
			if step["id"] == "ota:54_1:212":
				break
	if native.size() != 3 or native.map(func(step): return step["command"]) != [
		"background.prepare", "transition.cross", "transition.wait"
	]:
		return {}
	if native[1]["args"]["duration_ms"] != 1000 or native[2]["wait"] != "complete":
		return {}
	var removed: Array = scene["coverage"]["unplaced_events"].filter(
		func(row): return row["reason"] == "original_transition_protects_background"
	).map(func(row): return row["id"])
	if removed != ["g08:ota_54_1:bg[0]", "g08:ota_54_1:stage[0]"]:
		return {}
	return {"order": native.map(func(step): return step["id"]), "suppressed": removed,
		"fade_ms": 1000, "end_wait": "complete"}


func check_original_choice(store: RefCounted, flow_dir: String) -> Dictionary:
	var logic: Script = load(flow_dir.path_join("flow_navigation.gd"))
	if logic == null or not logic.can_instantiate():
		return {}
	var flow: RefCounted = logic.new()
	if not flow.load_catalog(flow_dir) or not flow.begin_epoch("execution-smoke"):
		return {}
	var scene: Dictionary = store.load_scene("OT", "s01_02c.sob")
	if scene.is_empty():
		return {}
	var step: Dictionary = scene["steps"][-1]
	if not store.plan_ot_choice(scene, step["id"], flow, "execution-smoke", 0, {}, false).is_empty():
		return {}
	var selected: Dictionary = store.plan_ot_choice(scene, step["id"], flow, "execution-smoke", 0, {}, true)
	if selected.get("target", {}).get("scene") != "s01_02d1.sob" or selected.get("global_writes", []).is_empty():
		return {}
	return selected


func fail(message: String) -> void:
	push_error(message)
	quit(1)
