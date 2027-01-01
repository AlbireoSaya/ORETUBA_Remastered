extends SceneTree
## Run in a separate profile. Measures route data only, with no rendering or playback.
## godot --headless --path game --script ../tools/bench_routes.gd -- --formal-data-root=/absolute/path/formal_data
const Paths := preload("res://formal/data_paths.gd")
const History := preload("res://formal/navigation_history.gd")
const Atlas := preload("res://formal/flow_route_atlas.gd")
const Proof := preload("res://formal/flow_choice_proof.gd")
const Fast := preload("res://fast/data.gd")
# R01 with the revised OTA section label (羽田鹰志). Slot order and branches
# retain the original 4.7.2 identities.
const VIEWS := "35e1738a33f1a4696b7f0aa5e365c913c6c26977dbd5e656a757370ba43d4625"
const SLOTS := "6b053de9c746eebb0b255f3a9204f9184fbc588c774e73e200d74c01485aa7d1"
const BRANCHES := "a97e4e66bb15b2cdf802d6f0134e6ee8972105a3a791b0df1e8d1932fafc7736"
# ca6cec6b, including every edge of each selected path.
const GUIDE := "30790cbf4060b50f156caed57961fef0e931730068368b5b14f1709bb62a67b6"


func _initialize() -> void:
	quit(0 if _routes() else 1)


func _routes() -> bool:
	var folder := Paths.flow_dir()
	var history := History.new()
	if not history.configure(folder, Callable(), folder.path_join("chapter-directory-r01.json")):
		return false
	var proof := Proof.new()
	proof.configure(history, Paths.root(), folder)
	var atlas := Atlas.new()
	if not atlas.load_file(folder.path_join(Atlas.FILE), history._chapter_directory.chapters, history.pages):
		return false
	if "--guide-paths" in OS.get_cmdline_user_args():
		return _guide_paths(atlas, folder.path_join(Atlas.FILE))
	var used := OS.get_static_memory_usage()
	var start := Time.get_ticks_usec()
	var views := []
	for page: Dictionary in atlas.pages:
		views.append(atlas.project_view(page.id, history, proof, Callable(), true))
	var open_ms := (Time.get_ticks_usec() - start) / 1000.0
	var extra := OS.get_static_memory_usage() - used
	if Fast.sha(var_to_bytes(views)) != VIEWS:
		printerr("Route page projection changed")
		return false
	var ids := []
	start = Time.get_ticks_usec()
	for page: Dictionary in atlas.pages:
		for slot: Dictionary in atlas._views[page.id].placements:
			ids.append(atlas.current_slot(page.id, slot.node_id, proof, true))
	var locate_ms := (Time.get_ticks_usec() - start) / 1000.0
	if Fast.sha(var_to_bytes(ids)) != SLOTS:
		printerr("Expanded route slot order changed")
		return false

	# Apply 20 sets of decisions in place. Exercise both reuse
	# across seven routes and invalidation after a changed or erased row.
	var choices := {}
	var entries := []
	var model = atlas._reachability
	start = Time.get_ticks_usec()
	for i in 20:
		for j in model.menus.size():
			var key: String = model.menus[j]
			if i in [0, 19] or (i + j) % 5 < 2:
				choices.erase(key)
			else:
				choices[key] = "row-" + str((i >> (j % 4)) & 1)
		for page: Dictionary in atlas.pages:
			if atlas._uses_main_route(page.id):
				entries.append(atlas._main_route(page.id, atlas._views[page.id], choices))
	var branch_ms := (Time.get_ticks_usec() - start) / 1000.0
	if Fast.sha(var_to_bytes(entries)) != BRANCHES:
		printerr("Reachable nodes, links, departures or endings changed")
		return false
	print("ROUTES ", JSON.stringify({"pages":views.size(), "first_pass_ms":open_ms, "extra_bytes":extra,
		"slots":ids.size(), "locate_ms":locate_ms, "projections":entries.size(), "branch_ms":branch_ms}))
	return true


func _guide_paths(atlas: Atlas, path: String) -> bool:
	var guide := preload("res://formal/flow_guide_recommendation.gd").new()
	if not guide.configure_path(path):
		return false
	var model := atlas._reachability
	var planner := load("res://formal/flow_guide_path.gd" if ResourceLoader.exists("res://formal/flow_guide_path.gd")
		else "res://formal/flow_guide_run.gd")
	var results := []
	for mode in 3:
		var previous := {}
		if mode > 0:
			for i in model.menus.size():
				if i % 3 != 0 or mode == 2:
					previous[model.menus[i]] = "row-" + str((i + mode) % 2)
		var samples: Array[int] = []
		for key: String in guide._root_by_flags:
			var flags := {"1": int(key[0]), "2": int(key[1]), "3": int(key[2]), "681": int(key[3])}
			for hero: String in model._routes:
				var start := Time.get_ticks_usec()
				var row: Dictionary = planner.project_choices(atlas, guide, hero, flags, previous)
				samples.append(Time.get_ticks_usec() - start)
				var edges: Array = planner._solve(model, guide, guide._root(flags), hero, atlas._entry_nodes[hero], previous)
				results.append([row, edges])
		samples.sort()
		print("GUIDE", mode, " ", JSON.stringify({"count": samples.size(), "median_ms": samples[samples.size()/2] / 1000.0}))
	if results.size() != 189 or Fast.sha(var_to_bytes(results)) != GUIDE:
		printerr("Guide decisions, path or ordering changed")
		return false
	# Reordering names changes the meaning of the numeric arcs.
	if guide.has_method("matches_model"):
		var menus := model.menus
		model.menus = menus.duplicate()
		model.menus.reverse()
		var invalid: Dictionary = planner.project_choices(atlas, guide, "asuka", {"1": 0, "2": 0, "3": 0}, {})
		model.menus = menus
		if invalid.get("ok") != false or not guide.matches_model(model):
			printerr("Guide accepted another menu ordering")
			return false
	return true
