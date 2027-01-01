extends SceneTree
## Check the complete R01 plans, including original chapter rows and
## selection proofs. Do not install the plans or write player progress.
const Paths := preload("res://formal/data_paths.gd")
const History := preload("res://formal/navigation_history.gd")
const Atlas := preload("res://formal/flow_route_atlas.gd")
const Guide := preload("res://formal/flow_guide_recommendation.gd")
const Runner := preload("res://formal/flow_guide_run.gd")
const Session := preload("res://formal/session.gd")
const Fast := preload("res://fast/data.gd")
const PLANS := "2ab73f9b1de9910ef685d127411b23795c1a774a2f9e2c10786b4832b772528c"


class MissingScene extends Runner.BranchStore:
	var missing := ""
	var rejected := false

	func load_scene(source: String, scene: String, revision := "") -> Dictionary:
		if scene == missing:
			rejected = true
			last_error = "Test scene unavailable"
			return {}
		return super(source, scene, revision)


func _initialize() -> void:
	var ok := _test()
	print("Guide starts ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _check_roots() -> bool:
	var graph := {"chapters":["chapter"], "states":[[0, 1, []]], "menus":[],
		"routes":["asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki"], "roots":[0]}
	var context := {"schema":Guide.SCHEMA, "flag_order":["1", "2", "3", "681"],
		"root_states":{"0000":0}, "scores":[[]], "chapter_count":1, "state_count":1}
	if not Guide.new().configure(graph, context):
		return false
	for index: Variant in [1, -1, 0.5, "0", true, null, INF]:
		graph.roots = [index]
		context.root_states["0000"] = index
		if Guide.new().configure(graph, context):
			printerr("Invalid guide state accepted ", index)
			return false
	return true


func _test() -> bool:
	if not _check_roots():
		return false
	var folder := Paths.flow_dir()
	var history := History.new()
	var atlas := Atlas.new()
	var guide := Guide.new()
	var file := folder.path_join(Atlas.FILE)
	if not history.configure(folder, Callable(), folder.path_join("chapter-directory-r01.json")) \
			or not atlas.load_file(file, history._chapter_directory.chapters, history.pages) or not guide.configure_path(file):
		return false
	var session := Session.new()
	var flags := {"1": 1, "2": 1, "3": 1, "681": 1}
	var profile := {"ot_flags": flags}
	if "--stress-guide-start" in OS.get_cmdline_user_args():
		var pages := {}
		for i in 16384:
			pages[str(i)] = true
		profile["np_r10_page_read"] = pages
		profile["otv_cg_flags"] = {"1701": 1}
	session.load_profile(profile)
	if not session._prepare_cleared_chapters():
		return false
	var results := []
	var threaded := "--thread-guide-check" in OS.get_cmdline_user_args()
	for hero: String in atlas._reachability._routes:
		var projection := Runner.project_choices(atlas, guide, hero, flags, {})
		if not projection.ok:
			return false
		var start := Time.get_ticks_usec()
		var result: Dictionary
		if threaded:
			var job := session.guide_route_request(atlas, guide, hero, projection.choices)
			var worker := Thread.new()
			if not job.ok or worker.start(job.run.bind(Semaphore.new())) != OK:
				return false
			result = worker.wait_to_finish()
		else:
			result = session.prepare_guide_route(atlas, guide, hero, projection.choices)
		var elapsed := Time.get_ticks_usec() - start
		if not result.ok or result.choices != projection.choices or session.profile() != profile:
			printerr("Incorrect or mutating guide plan for ", hero)
			return false
		results.append(result)
		print("PLAN_", hero, " ", JSON.stringify({"ms": elapsed / 1000.0, "proofs": result.proofs.size()}))
	if results.size() != 7 or Fast.sha(var_to_bytes(results)) != PLANS:
		printerr("Chapter row, choices or proof changed")
		return false
	var id: String = atlas._entry_nodes.ai
	var ticket: Dictionary = session._cleared_chapters.selection(id, session._store, session.profile())
	var original := ticket.duplicate(true)
	for missing in ["s03c_01d.tob", "s03c_01d1.tob", "s03c_04c.tob", "s01_02c.sob"]:
		var runner := Runner.new()
		var store := MissingScene.new()
		store.missing = missing
		runner._store = store
		var failure := runner.plan(atlas, guide, "ai", session.profile(), ticket, {})
		if not store.rejected or failure.get("ok") != false or ticket != original:
			printerr("Expected failed plan without modifying ticket for ", missing)
			return false
	return session.profile() == profile
