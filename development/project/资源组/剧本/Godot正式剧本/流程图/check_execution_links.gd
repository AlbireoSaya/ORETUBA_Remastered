extends SceneTree

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 2:
		_fail("Expected the execution manifest and manuscript root.")
		return
	var directory: String = get_script().resource_path.get_base_dir()
	var program: Script = load(directory.path_join("../执行稿/execution_store.gd").simplify_path())
	if program == null or not program.can_instantiate():
		_fail("Cannot load the execution store.")
		return
	var store: RefCounted = program.new()
	if not store.open_manifest(args[0], args[1]):
		_fail(store.last_error)
		return
	var graph_program: Script = load(directory.path_join("flow_navigation.gd"))
	if graph_program == null or not graph_program.can_instantiate():
		_fail("Cannot load the navigation model.")
		return
	var graph: RefCounted = graph_program.new()
	if not graph.load_catalog(directory) or not graph.begin_epoch("opening-smoke"):
		_fail("Cannot initialize the navigation graph.")
		return
	var first: Dictionary = store.entry()
	var opening_script: Script = load(directory.path_join("ot_opening_runtime.gd"))
	if opening_script == null or not opening_script.can_instantiate():
		_fail("Cannot load the opening controller.")
		return
	var opening: RefCounted = opening_script.new()
	var data := _opening(store, graph, opening, first)
	if data.is_empty():
		_fail("The installed execution entry did not reach its first loaded choice.")
		return
	var aya: Dictionary = _aya(store)
	if aya.is_empty():
		_fail("The Aya execution pack does not preserve its original entrance, R selection, and OT shared return.")
		return
	var pending: Array = [first]
	var visited := {}
	var categories := {}
	var source_counts := {}
	var additional_aya_scenes: Array[String] = []
	var blocked: Array[String] = []
	var awaiting_host: Array[String] = []
	var native_choices := 0
	var known_returns: Array[String] = []
	while not pending.is_empty():
		var reference: Dictionary = pending.pop_front()
		var id: String = reference["source"] + ":" + reference["scene"]
		if visited.has(id):
			continue
		visited[id] = true
		var scene: Dictionary = store.load_scene(reference["source"], reference["scene"])
		if scene.is_empty():
			_fail(store.last_error)
			return
		var source: String = scene["source"]
		source_counts[source] = int(source_counts.get(source, 0)) + 1
		if source == "OTR" and scene.get("coverage", {}).get("use_policy") == "scene_uses":
			additional_aya_scenes.append(id)
		var steps: Array = scene["steps"]
		for projected: Dictionary in steps.slice(0, steps.size() - 1):
			if projected.get("kind") != "dispatch":
				continue
			var request: Dictionary = store.control_request(scene, projected["id"])
			if request.is_empty():
				_fail(store.last_error)
				return
			for target: Dictionary in request.get("candidates", []):
				var accepted: Dictionary = store.accept_host_target(scene, projected["id"], target)
				if accepted.is_empty():
					_fail(store.last_error)
					return
				pending.append(accepted)
		var tail: Dictionary = scene["steps"][-1]
		var kind: String = tail["kind"]
		categories[kind] = int(categories.get(kind, 0)) + 1
		if kind == "blocked":
			blocked.append(id)
		elif kind in ["dispatch", "return", "call", "branch"]:
			var request: Dictionary = store.control_request(scene, tail["id"])
			if request.is_empty():
				_fail(store.last_error)
				return
			awaiting_host.append(id)
			if request.get("resolver") == "ot.plan_choice":
				native_choices += 1
			if request.get("resolver") == "ot.scene_return":
				known_returns.append(id)
			for target: Dictionary in request.get("candidates", []):
				var accepted: Dictionary = store.accept_host_target(scene, tail["id"], target)
				if accepted.is_empty():
					_fail(store.last_error)
					return
				pending.append(accepted)
		elif kind in ["jump", "choice"]:
			for option: Dictionary in tail.get("options", [{"id": ""}]):
				var target: Dictionary = store.next_reference(scene, tail["id"], option["id"])
				if target.is_empty():
					_fail(store.last_error)
					return
				pending.append(target)
	blocked.sort()
	awaiting_host.sort()
	known_returns.sort()
	additional_aya_scenes.sort()
	print(JSON.stringify({"boundary": "Read existing execution tables and exercise the Godot store. Traverse choice destinations without story-state feasibility or live handoff acknowledgement.",
		"manifest_sha256": FileAccess.get_sha256(args[0]), "entry": first, "first_choice": data, "aya": aya,
		"unique_referenced_scenes": visited.size(), "tail_kinds": categories,
		"reachable_by_source": source_counts, "reachable_added_aya_scenes": additional_aya_scenes,
		"blocked_scenes": blocked, "native_choice_requests": native_choices,
		"host_dispatch_or_return_count": awaiting_host.size(), "known_return_scenes": known_returns}, "\t"))
	quit(0)


func _aya(store: RefCounted) -> Dictionary:
	var route := ["s03c_01a.sob", "s03c_01b.sob", "s03c_01c.sob", "s03c_01d.sob"]
	for index in range(route.size() - 1):
		var current: Dictionary = store.load_scene("OT", route[index])
		if current.is_empty():
			return {}
		var tail: Dictionary = current["steps"][-1]
		var target: Dictionary = store.next_reference(current, tail["id"])
		var writes: Array = tail.get("source_state", {}).get("staged_writes", [])
		if target.get("source") != "OT" or target.get("scene") != route[index + 1] or writes.size() != 1:
			return {}
		if writes[0].get("index") != 912 or writes[0].get("array_index") != 0 or writes[0].get("value") != 0:
			return {}
	var shared: Dictionary = store.load_scene("OT", route[-1])
	if shared.is_empty():
		return {}
	var native: Array = shared["native_controls"]
	var fence: Dictionary = {}
	for cue: Dictionary in native:
		if cue["step"]["id"] == "handoff-otr-01d-at-12480":
			fence = cue["step"]["when"]
	if fence.get("current_native_pc") != 12480 or fence.get("prior_original_text_wait_pc") != 12440 \
		or fence.get("return_guard_pc") != 12464 or fence.get("prior_wait_result") != "normal_success" \
		or fence.get("same_visit_state") != true or fence.get("require_r_choice_history_owner") != true:
		return {}
	var shared_exit: Dictionary = store.control_request(shared, shared["steps"][-1]["id"])
	if shared_exit.get("resolver") != "otr.ai_01d_handoff_or_ot_continue":
		return {}
	var r_menu: Dictionary = _accept_scene(store, shared, shared_exit, "OTR", "s03c_01d.tob")
	var shared_resume: Dictionary = _accept_scene(store, shared, shared_exit, "OT", "s03c_01e.sob")
	if r_menu.is_empty() or shared_resume.is_empty():
		return {}
	var r_scene: Dictionary = store.load_scene("OTR", r_menu["scene"])
	var menu: Dictionary = store.control_request(r_scene, r_menu["step"])
	if menu.get("resolver") != "otr.ai_choice_01d":
		return {}
	var menu_args: Dictionary = menu["args"]
	var prompt: Array = menu_args.get("prompt_literal_range", [])
	if menu_args.get("r_result_var") != 752 or menu_args.get("r_queue_record") != 14534 \
		or prompt.size() != 2 or prompt[0] != 14494 or prompt[1] != 14504:
		return {}
	var rows: Array = menu_args.get("r_accepted_rows", [])
	if rows.size() != 2 or rows[0].get("row") != 0 or rows[0].get("write_766") != 1 \
		or rows[1].get("row") != 1 or rows[1].get("inherit_766") != true:
		return {}
	var branches: Array[Dictionary] = []
	for row: Dictionary in rows:
		var target: Dictionary = _accept_scene(store, r_scene, menu, "OTR", row["target"])
		if target.is_empty():
			return {}
		var branch: Dictionary = store.load_scene("OTR", target["scene"])
		var rejoin: Dictionary = store.control_request(branch, branch["steps"][-1]["id"])
		var destination: Dictionary = rejoin.get("args", {}).get("first_observe_native_r_target", {})
		var return_pc := 4307 if row["row"] == 0 else 4121
		if rejoin.get("resolver") != "otr.ai_rejoin_ot_shared_after_native" \
			or rejoin.get("origin", {}).get("site") != return_pc \
			or destination.get("source") != "OTR" or destination.get("scene") != "s03c_01e.tob" \
			or destination.get("offset") != 654 or rejoin["args"].get("inherit_V766") != true:
			return {}
		if _accept_scene(store, branch, rejoin, "OT", "s03c_01e.sob") != shared_resume:
			return {}
		if row["row"] == 1:
			var arm: Dictionary = store.step_at(branch, target["step"])
			var line_reference: Dictionary = store.next_reference(branch, target["step"])
			var line: Dictionary = store.step_at(branch, line_reference["step"])
			if arm.get("command") != "text.arm_speaker_voice" or arm["id"] != "native-2077" \
				or line.get("voice", {}).get("use_id") != 697459 or line.get("id") != "site-line-2140" \
				or store.read_line(branch, line).is_empty():
				return {}
		branches.append({"row": row["row"], "source_target": target, "source_return_pc": return_pc,
			"native_rejoin_pc": destination["offset"], "product_resume": shared_resume})
	return {"shared_prefix": route, "ot_handoff_pc": 12480, "r_entry_pc": 14494, "branches": branches,
		"unspliced_ot_resume": shared_resume, "live_source_handoff": "not_exercised"}


func _accept_scene(store: RefCounted, scene: Dictionary, request: Dictionary, source: String, name: String) -> Dictionary:
	for target: Dictionary in request.get("candidates", []):
		if target["source"] == source and target["scene"] == name:
			return store.accept_host_target(scene, request["id"], target)
	return {}


func _opening(store: RefCounted, graph: RefCounted, opening: RefCounted, reference: Dictionary) -> Dictionary:
	var current := reference
	var steps := 0
	var lines := 0
	var loaded: Dictionary = {}
	while not current.is_empty() and steps < 2000:
		var id: String = current["source"] + ":" + current["scene"]
		if not loaded.has(id):
			loaded[id] = store.load_scene(current["source"], current["scene"])
		var scene: Dictionary = loaded[id]
		if scene.is_empty():
			return {}
		var step: Dictionary = store.step_at(scene, current["step"])
		if step.get("kind") == "line":
			if store.read_line(scene, step).is_empty():
				return {}
			lines += 1
		elif step.get("resolver") == "ot.opening_movie":
			var control: Dictionary = store.control_request(scene, step["id"])
			var epoch := "opening-smoke"
			var active := {"epoch": epoch, "parent": {"epoch": epoch, "source": "OT", "scene": "main.sob", "resume": 1984},
				"phase": "entry", "pc": 612, "G905": 0}
			if opening.plan(control, active).get("kind") != "call_animated_op":
				return {}
			active.merge({"phase": "animation_return", "pc": 696, "animation_epoch": epoch,
				"animation_completed": true, "settings": {"H5_4": 1, "H9_6_4": 0}}, true)
			var computed: Dictionary = opening.plan(control, active)
			if computed.get("reason") != "setting_off":
				return {}
			var successor: Dictionary = {}
			for target: Dictionary in control["candidates"]:
				if target["source"] == computed["target"]["source"] and target["scene"] == computed["target"]["scene"]:
					successor = store.accept_host_target(scene, step["id"], target)
					break
			if successor.is_empty():
				return {}
			current = successor
			steps += 1
			continue
		elif step.get("kind") == "choice":
			var targets: Array[Dictionary] = []
			for row: Dictionary in step["options"]:
				var target: Dictionary = store.next_reference(scene, step["id"], row["id"])
				if target.is_empty():
					return {}
				targets.append(target)
			return {"ref": current, "loaded_scenes": loaded.size(), "steps_consumed": steps,
				"lines_read": lines, "option_targets": targets}
		elif step.get("resolver") == "ot.plan_choice":
			var request: Dictionary = store.control_request(scene, step["id"])
			var native_args: Dictionary = request["args"]
			var options: Array[Dictionary] = []
			for row: Dictionary in native_args["options"]:
				var planned: Dictionary = graph.plan_ot_choice("opening-smoke", native_args["node_id"],
						native_args["menu_offset"], row["row"], {"791": 0}, true)
				var accepted := false
				for target: Dictionary in request["candidates"]:
					if planned.get("target") == target["source"] + ":" + target["scene"]:
						var verified: Dictionary = store.accept_host_target(scene, step["id"], target)
						if not verified.is_empty():
							options.append(verified)
							accepted = true
				if not accepted:
					return {}
			return {"ref": current, "loaded_scenes": loaded.size(), "steps_consumed": steps,
				"lines_read": lines, "option_targets": options,
				"source_fixture": "animated OP return, original movie setting disabled, G791=0 and live rows accepted when requests exist"}
		current = store.next_reference(scene, current["step"])
		steps += 1
	return {}


func _fail(message: String) -> void:
	printerr(message)
	quit(1)
