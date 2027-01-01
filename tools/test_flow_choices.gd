extends SceneTree
## Exercise the actual flow screen against R01 without loading a user profile.
const Paths := preload("res://formal/data_paths.gd")
const Navigation := preload("res://formal/navigation.gd")
const History := preload("res://formal/navigation_history.gd")
const NODE := "OT:s01_02c.sob"
const SLOT := "common/main/" + NODE
const MENU := NODE + "@native-choice-15612"
const ROW := "row-0"

var _nav := Navigation.new()
var _cleared := true
var _locked := ""
var _offers := 0
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _offer(_id: String) -> Dictionary:
	_offers += 1
	return {"available": true}


func _expect(success: bool, message: String) -> void:
	if not success:
		printerr("FAIL ", message)
		_failures += 1


func _run() -> void:
	root.add_child(_nav)
	var folder := Paths.flow_dir()
	if not _nav.configure(folder, Paths.root(), Callable(), null, folder.path_join("chapter-directory-r01.json")) \
			or _nav._route_atlas == null:
		_nav.free()
		printerr("Could not load flow atlas")
		quit(1)
		return
	_nav.bind_cleared_chapters(func() -> bool: return _cleared, _offer)
	_nav.bind_age_mode(func(id: String) -> bool: return id == _locked, Callable())
	_expect(not _choose(), "trial while closed")
	_nav.open_flow("common")
	var proof := _nav._choice_proof
	var atlas := _nav._route_atlas
	var marks := proof.export_marks()
	_expect(not _nav.select_flow_choice("prelude", SLOT, MENU, ROW), "inactive page")
	_expect(not _nav.select_flow_choice("common", SLOT + "x", MENU, ROW), "unknown card")
	_expect(not _nav.select_flow_choice("common", SLOT, MENU + "x", ROW), "foreign menu")
	_expect(not _nav.select_flow_choice("common", SLOT, MENU, "row-999"), "unknown row")

	# Published rows must not alias the cached source or any nested outcomes.
	var rows: Array = proof.menus_for_node(NODE).get(MENU, [])
	if rows.is_empty() or rows[0].get("cases", []).is_empty():
		_expect(false, "missing R01 menu")
	else:
		var target: String = rows[0].cases[0].target
		rows[0].enabled = false
		rows[0].cases[0].target = ""
		_expect(proof._group_options(MENU)[ROW].cases[0].target == target, "mutated source outcome")

	# Change permissions after the chart was drawn. The old button must
	# never authorize a trial, even with a permitted display chapter.
	_cleared = false
	_expect(not _choose(), "revoked catalog")
	_cleared = true
	_locked = NODE
	_expect(not _choose(), "age-restricted node")
	_locked = "alternate"
	var resolver := func(id: String) -> Dictionary: return {"node_id": id, "locked": false, "entry_id": _locked}
	_expect(not atlas.select_choice("common", SLOT, MENU, ROW, _nav._history, proof, resolver, true,
		_nav._age_slot_locked), "age-restricted entry")
	_locked = ""
	_expect(atlas._overrides.get("common", {}).is_empty(), "rejection changed choice")

	_offers = 0
	_expect(_choose(), "available row")
	_expect(_offers == 1, "trial checked %d chapter offers" % _offers)
	_expect(not _choose(), "duplicate trial")
	_expect(_nav.select_flow_choice("common", SLOT, MENU, "row-1"), "replace trial")
	_expect(atlas._overrides.get("common", {}).get(MENU) == "row-1", "trial selection")
	atlas.undo_trials("common", SLOT, proof)
	_expect(atlas._overrides.get("common", {}).is_empty() and proof.export_marks() == marks,
		"trial altered actual choices")
	_check_neighbors()

	proof.commit_marks({MENU: {"chosen": [ROW], "excluded": ["row-1"]}})
	_expect(proof.was_chosen(MENU, ROW), "live evidence did not update")
	proof.configure(History.new())
	_expect(proof.export_marks().is_empty() and proof.menus_for_node(NODE).is_empty(),
		"evidence or menu leaked into another history")
	_nav.free()
	if not _failures:
		print("PASS flow trials, fresh locks, detached menus, navigation and history isolation")
	quit(1 if _failures else 0)


func _choose() -> bool:
	return _nav.select_flow_choice("common", SLOT, MENU, ROW)


func _check_neighbors() -> void:
	var next := _nav._neighbor_choice_slot("common", 1, SLOT)
	_expect(_nav._neighbor_choice_slot("common", 1, "") == SLOT and not next.is_empty(), "first two menus")
	_expect(_nav._neighbor_choice_slot("common", -1, next) == SLOT, "previous menu")
	_expect(_nav._neighbor_choice_slot("common", -1, SLOT).is_empty(), "before first menu")
	var last := _nav._neighbor_choice_slot("common", -1, "")
	_expect(not last.is_empty() and _nav._neighbor_choice_slot("common", 1, last).is_empty(), "after last menu")
	_locked = NODE
	_nav.age_mode_changed()
	_expect(_nav._neighbor_choice_slot("common", 1, "") == next, "old age mode reused by keyboard navigation")
	_locked = ""
	_nav.age_mode_changed()
	_expect(_nav._neighbor_choice_slot("common", 1, "") == SLOT, "unlocked menu missing")
