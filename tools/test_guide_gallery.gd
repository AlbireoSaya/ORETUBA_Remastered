extends SceneTree
## Compare story and flow hints to the full independent profile, including
## locked rows, actual visits and filters. No player directory is loaded.
const Paths := preload("res://formal/data_paths.gd")
const Player := preload("res://formal/player.gd")
const Session := preload("res://formal/session.gd")
const Navigation := preload("res://formal/navigation.gd")
const Book := preload("res://flowchart/flow_library.gd")
const GuideCG := preload("res://formal/flow_guide_cg.gd")
const Atlas := preload("res://formal/flow_route_atlas.gd")
const OTV := preload("res://formal/otv_cg_capabilities.gd")
var _host := Player.new()
var _nav := Navigation.new()
var _story := Book.new()
var _cg := GuideCG.new()
var _reads := 0
var _visited := false
var _mode := "personal"


func _initialize() -> void:
	_host._all_ages = false
	_host._session = Session.new()
	_host._navigation = _nav
	_host.add_child(_nav)
	_story.bind(_nav)
	_nav.bind_age_mode(_host.age_chapter_locked, _host.age_reference_locked)
	_nav.bind_flow_guide_gallery(_read, func() -> String: return _mode, func(_node) -> bool: return _visited)
	_nav._guide_cg = _cg
	_nav._guide_hero = "asuka"
	var ok := _cg.configure(Paths.root(), Paths.flow_dir().path_join(Atlas.FILE)) and _test() and _merge()
	_host.free()
	print("Guide gallery ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _read() -> Dictionary:
	_reads += 1
	return _host._flow_gallery_progress()


func _test() -> bool:
	if not _host._age_rating.configure(Paths.root()):
		return false
	var menus := GuideCG.PROVEN_CG.duplicate()
	menus["OT:s01_02c.sob@native-choice-15612"] = {"row-0": [], "row-1": [], "row-2": []}
	var pages := {}
	for i in 16384:
		pages[str(i)] = true
	var profile := {"np_r10_page_read": pages, "ot_flags": {"3": 1}}
	_host._session.load_profile(profile)
	_host._session._state = {"profile": {"ot_flags": {"2": 1}}}
	var merged := profile.merged(_host._session._state.profile, true)
	for variant in ["personal", "cleared", "visited", "age", "stale", "replay"]:
		_visited = variant == "visited"
		_host._all_ages = variant == "age"
		_mode = "cleared" if variant in ["cleared", "stale"] else "personal"
		_nav._history.progress_mode = "personal" if variant == "stale" else _mode
		_host._session._state.ot = {"replay_context": {"active": true}} if variant == "replay" else {}
		var options := []
		_reads = 0
		var start := Time.get_ticks_usec()
		for id: String in menus:
			var scene := id.get_slice("@", 0)
			var ref := {"source": scene.get_slice(":", 0), "scene": scene.substr(scene.find(":") + 1),
				"step": id.get_slice("@", 1)}
			var state := {"reference": ref, "options": []}
			for row: String in menus[id]:
				var option := {"id": row, "menu_id": id, "enabled": true}
				state.options.append(option)
				options.append(option)
				var actual := _story.story_flags(state, state.options.size() - 1, {})
				var expected := {}
				var kind := ""
				if variant not in ["stale", "replay"] and not _host.age_reference_locked(ref):
					kind = _cg.choice_hint(id, row, merged, _mode, _nav._guide_visited, _host, expected)
				if actual.guide_kind != kind or actual.get("cg_count") != expected.get("cg_count"):
					printerr("Story hint mismatch ", [variant, id, row])
					return false
		print("HINT_", variant, " ", JSON.stringify({"reads": _reads, "ms": (Time.get_ticks_usec() - start) / 1000.0}))
		if options.size() != 19 or (variant == "personal" and _reads != 6) or (variant in ["cleared", "stale", "replay"] and _reads):
			return false
		if variant == "replay":
			continue
		_reads = 0
		var locked: Array = options.duplicate(true)
		_nav._apply_flow_guide("common", {"placements": [{"choice_options": options}, {"locked": true, "choice_options": locked}]})
		if _reads != (0 if variant in ["cleared", "stale"] else 1) or not locked.all(func(o): return o.guide_kind.is_empty()):
			return false
		for item: Dictionary in options:
			var wanted := "" if variant == "stale" else _cg.choice_hint(item.menu_id, item.id, merged, _mode, _nav._guide_visited, _host)
			if item.guide_kind != wanted:
				return false
	return _host._session._profile == profile


func _merge() -> bool:
	var session := _host._session
	var saved := {"ot_flags": {"2": 1}, OTV.KEY: {"77": 1}}
	session._cg_writes._flags = {"2": true}
	session._otv_cg_caps = OTV.new()
	session._otv_cg_caps._flags = {"77": true}
	session.load_profile(saved)
	session._state = {"profile": {"ot_flags": {"2": 0, "4": 1}, OTV.KEY: {"77": 0, "78": 1}}}
	var banks: Array[String] = ["ot_flags", OTV.KEY]
	var flags := session.guide_gallery_flags(banks)
	if flags != {"ot_flags": {"2": 1, "4": 1}, OTV.KEY: {"77": 1, "78": 1}}:
		return false
	flags.ot_flags.clear()
	flags[OTV.KEY].clear()
	session._event = {"kind": "gallery"}
	return session.guide_gallery_flags(banks) == saved and session._state.profile.ot_flags["2"] == 0
