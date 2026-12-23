extends RefCounted

const SAVE_KEY := "flow_ui_choices_v1"
const NON_FORWARD := ["return", "parent_return", "terminal", "credits_call"]
const R_MENU := "OTR:s03c_01d.tob"
const R_REJECT := "OTR:s03c_01d2.tob"

var _history
var _cells := {}
var _incoming := {}
var _groups := {}
var _evidence := {}
var _pending := {}


func configure(history: RefCounted) -> void:
	_history = history
	_cells.clear()
	_incoming.clear()
	_groups.clear()
	if not _history.has_chapter_directory():
		return
	for page_id: String in _history._display_cells:
		var arranged: Dictionary = _history._layouts[page_id]["cells"]
		var original: Dictionary = _history._display_cells[page_id]
		var nodes := {}
		for cell: Vector2i in original:
			nodes[arranged[cell]] = original[cell]
		_cells[page_id] = nodes
	for edge: Dictionary in _history._edges.values():
		_add_adjacency(edge)
		_add_catalog_choice(edge)
	for edge: Dictionary in _history._chapter_directory.layout_edges:
		_add_adjacency(edge)
	# The native 01D controller resides between the canonical OT card and
	# the rejection's first displayed TOB. The other raw child is internal.
	_add_adjacency({"from": "OT:s03c_01d.sob", "to": R_REJECT, "kind": "choice"})
	_add_option(R_MENU, "host-otr.ai_choice_01d", "row-0", "OTR:s03c_01d1.tob", "")
	_add_option(R_MENU, "host-otr.ai_choice_01d", "row-1", R_REJECT, "")


func _add_adjacency(edge: Dictionary) -> void:
	var preceding: Variant = edge.get("from")
	var following: Variant = edge.get("to")
	if preceding == following or edge.get("kind") in NON_FORWARD \
			or not _history._display_members.has(preceding) or not _history._display_members.has(following):
		return
	_incoming.get_or_add(following, {})[preceding] = true


func _add_catalog_choice(edge: Dictionary) -> void:
	var kind := str(edge.get("kind", ""))
	var row := kind.trim_prefix("choice_")
	if not kind.begins_with("choice_") or not row.is_valid_int() or edge.get("from") == edge.get("to"):
		return
	var anchor: Dictionary = edge.get("source_anchor", {})
	var offset := int(anchor.get("offset", -1))
	var source: String = edge["from"]
	var step := ""
	var native_edge := ""
	if source.begins_with("OT:") and anchor.get("coordinate") == "SOB_CODE" and edge.get("evidence", []).has("OTChoice"):
		step = "native-choice-%d" % offset
		native_edge = edge["edge_id"]
	elif source == "OTA:14_6c0" and anchor.get("coordinate") == "TOB_AFTER_ACCEPT" and offset == 2745:
		step = "ota:14_6c0:2733"
	elif source.begins_with("NP:") and anchor.get("coordinate") == "CONTROLLER_BCS_CODE":
		source = str(edge.get("owning_node", ""))
		if source.ends_with(":start_oretuba") and offset in [2060, 4000, 5516, 6300]:
			step = "start_oretuba/CODE/%d" % offset
	if not step.is_empty():
		_add_option(source, step, "row-" + row, edge["to"], native_edge)


func _add_option(source: String, step: String, row: String, target: String, native_edge: String) -> void:
	var key := _group_key(source, step)
	var options: Dictionary = _groups.get_or_add(key, {})
	if options.has(row) and options[row] != {"target": target, "edge": native_edge}:
		options[row] = {}
		return
	options[row] = {"target": target, "edge": native_edge}


func stage_selection(event: Dictionary, option_id: String) -> void:
	_pending.clear()
	if event.get("kind") != "choice":
		return
	var origin := _node_id(event)
	var step := str(event.get("step", ""))
	var group := _group_key(origin, step)
	var options: Dictionary = _groups.get(group, {})
	if options.is_empty() or options.values().has({}):
		return
	var offered: Array[String] = []
	for option: Dictionary in event.get("options", []):
		if option.get("enabled") != true:
			continue
		var row: String = option.get("id", "")
		if not options.has(row):
			return
		offered.append(row)
	var visit := str(event.get("visit_id", ""))
	if not offered.has(option_id) or str(event.get("epoch", "")).is_empty() or not visit.is_valid_int():
		return
	_pending = {"origin": origin, "step": step, "group": group, "selected": option_id, "offered": offered,
		"epoch": event["epoch"], "next_visit": str(visit.to_int() + 1)}


func finish_submission(result: Dictionary) -> void:
	if _pending.is_empty():
		return
	if result.get("kind") in ["choice", "blocked", "end"] or result.get("epoch") != _pending["epoch"]:
		_pending.clear()


func clear_pending() -> void:
	_pending.clear()


func note_landing(previous: Dictionary, following: Dictionary) -> bool:
	if _pending.is_empty():
		return false
	var proof := _pending
	_pending = {}
	if _node_id(previous) != proof["origin"] or following.get("epoch") != proof["epoch"] \
			or following.get("visit_id") != proof["next_visit"]:
		return false
	var options: Dictionary = _groups[proof["group"]]
	var accepted: Dictionary = options[proof["selected"]]
	if accepted["target"] != _node_id(following):
		return false
	if not str(accepted["edge"]).is_empty() and following.get("edge_id") != accepted["edge"]:
		return false
	var group: Dictionary = _evidence.get_or_add(proof["group"], {"chosen": [], "excluded": []})
	var changed := _append_once(group["chosen"], proof["selected"])
	for row: String in proof["offered"]:
		if row != proof["selected"] and options[row]["target"] != accepted["target"]:
			var added := _append_once(group["excluded"], row)
			changed = changed or added
	return changed


func export_marks() -> Dictionary:
	return _evidence.duplicate(true)


func prepare_marks(saved: Variant) -> Dictionary:
	var prepared := {}
	if not saved is Dictionary:
		return prepared
	for key: String in _groups:
		var row: Variant = saved.get(key)
		if not row is Dictionary or not row.get("chosen") is Array or not row.get("excluded") is Array:
			continue
		var options: Dictionary = _groups[key]
		if row["chosen"].is_empty() or row["chosen"].size() > options.size() or row["excluded"].size() > options.size():
			continue
		var valid := func(id: Variant) -> bool: return id is String and options.has(id)
		if row["chosen"].all(valid) and row["excluded"].all(valid):
			prepared[key] = {"chosen": row["chosen"].duplicate(), "excluded": row["excluded"].duplicate()}
	return prepared


func commit_marks(prepared: Dictionary) -> void:
	for key: String in prepared:
		var group: Dictionary = _evidence.get_or_add(key, {"chosen": [], "excluded": []})
		for state: String in ["chosen", "excluded"]:
			for row: String in prepared[key][state]:
				_append_once(group[state], row)
	clear_pending()


func annotate(page_id: String, projection: Dictionary) -> void:
	if not _cells.has(page_id) or not projection.has("placements"):
		return
	var cells: Dictionary = _cells[page_id]
	var unlocked_slots := {}
	var frontier: Array[String] = []
	var links: Array[Dictionary] = []
	var states := _node_states()
	for slot: Dictionary in projection["placements"]:
		if not slot["locked"]:
			unlocked_slots[slot["node_id"]] = slot["slot_id"]
	for slot: Dictionary in projection["placements"]:
		var cell := Vector2i(int(slot["column"]), int(slot["row"]))
		var node: String = cells.get(cell, "")
		if not slot["locked"]:
			if states.has(node):
				slot["choice_state"] = states[node]
			continue
		var adjacent := false
		for preceding: String in _incoming.get(node, {}):
			if unlocked_slots.has(preceding):
				links.append({"from_slot": unlocked_slots[preceding], "to_slot": slot["slot_id"]})
				adjacent = true
			elif not adjacent and _unlocked(preceding):
				adjacent = true
		if adjacent:
			frontier.append(slot["slot_id"])
			if states.has(node):
				slot["choice_state"] = states[node]
	projection["frontier_slot_ids"] = frontier
	projection["frontier_links"] = links


func _unlocked(node: String) -> bool:
	if _history._frames.has(node) or _history._prelude_lines.has(node):
		return true
	var route: Dictionary = _history._chapter_directory.entries_by_node.get(node, {})
	return not route.is_empty() and _history._entry_available.is_valid() and _history._entry_available.call(route)


func _node_states() -> Dictionary:
	var states := {}
	for key: String in _evidence:
		var options: Dictionary = _groups[key]
		for row: String in _evidence[key]["excluded"]:
			var node: String = options[row]["target"]
			if not states.has(node):
				states[node] = "not_chosen"
		for row: String in _evidence[key]["chosen"]:
			states[options[row]["target"]] = "chosen"
	return states


static func _group_key(node: String, step: String) -> String:
	return node + "@" + step


static func _node_id(ref: Dictionary) -> String:
	return str(ref.get("source", "")) + ":" + str(ref.get("scene", ""))


static func _append_once(values: Array, value: String) -> bool:
	if values.has(value):
		return false
	values.append(value)
	return true
