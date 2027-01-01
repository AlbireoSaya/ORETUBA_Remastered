extends RefCounted

signal accepted(menu: String)

const SAVE_KEY := "flow_ui_choices_v1"
const Atlas := preload("res://formal/flow_route_atlas.gd")
const SourceChoices := preload("res://formal/flow_route_choices.gd")
const OTControls := preload("res://formal/controls_ot.gd")
const NON_FORWARD := ["return", "parent_return", "terminal", "credits_call"]
const R_MENU := "OTR:s03c_01d.tob"
const R_REJECT := "OTR:s03c_01d2.tob"

var _history
var _cells := {}
var _incoming := {}
var _groups := {}
var _evidence := {}
var _pending := {}
var _source_choices := SourceChoices.new()
var _source_options := {}


func configure(history: RefCounted, formal_data_root := "", flow_dir := "") -> void:
	if _history != history:
		_evidence.clear()
	clear_pending()
	_history = history
	_source_choices = SourceChoices.new()
	_source_options.clear()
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
	if not formal_data_root.is_empty() and FileAccess.file_exists(flow_dir.path_join(Atlas.FILE)):
		_source_choices.configure(history, formal_data_root)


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
	_pending = _actual_input(event, option_id)


func finish_submission(result: Dictionary) -> bool:
	if _pending.is_empty():
		return false
	if result.get("kind") in ["blocked", "end"] or result.get("epoch") != _pending.epoch:
		_pending.clear()
	elif (_node_id(result) == _pending.origin and result.get("visit_id") == _pending.visit
			and result.get("step", "") != _pending.step):
		# Session.choose advanced this exact visit to another source step.
		var proof := _pending
		_pending = {}
		return _record_choice(proof)
	elif result.get("kind") == "choice":
		_pending.clear()
	return false


func note_prelude_accepted(event: Dictionary, option_id: String) -> bool:
	var proof := _actual_input(event, option_id)
	return not proof.is_empty() and _record_choice(proof)


func clear_pending() -> void:
	_pending.clear()


func note_landing(previous: Dictionary, following: Dictionary) -> bool:
	if _pending.is_empty():
		return false
	var proof := _pending
	_pending = {}
	if _node_id(previous) != proof.origin or following.get("epoch") != proof.epoch \
			or not proof.visit.is_valid_int() or following.get("visit_id") != str(int(proof.visit) + 1):
		return false
	var target := _node_id(following)
	var edge: String = following.get("edge_id", "")
	var option: Dictionary = proof.options[proof.selected]
	for match_case: Dictionary in option.get("cases", []):
		if match_case.get("target") == target and match_case.get("edge_id", "") in ["", edge]:
			return _record_choice(proof)
	if option.get("target") == target and option.get("edge", "") in ["", edge]:
		return _record_choice(proof)
	return false


func _actual_input(event: Dictionary, option_id: String) -> Dictionary:
	if event.get("kind") != "choice":
		return {}
	var origin := _node_id(event)
	var step := str(event.get("step", ""))
	var menu := _group_key(origin, step)
	var options := _group_options(menu)
	var offered := _offered_rows(event, options)
	var selected := _matching_row(options, option_id)
	var visit := str(event.get("visit_id", ""))
	if not offered.has(selected) or str(event.get("epoch", "")).is_empty() or visit.is_empty():
		return {}
	return {"origin": origin, "step": step, "group": menu, "selected": selected, "offered": offered,
		"epoch": event.epoch, "visit": visit, "options": options}


func _offered_rows(event: Dictionary, options: Dictionary) -> Array[String]:
	if options.is_empty() or options.values().has({}):
		return []
	var offered: Array[String] = []
	for option: Dictionary in event.get("options", []):
		if option.get("enabled") != true:
			continue
		var native: String = option.get("id", "")
		var row := _matching_row(options, native)
		if row.is_empty():
			return []
		var observed: Variant = option.get("text", option.get("label"))
		var expected: Variant = options[row].get("text")
		if expected is String and observed != expected:
			return []
		offered.append(row)
	return offered


func note_menu_offer(event: Dictionary) -> bool:
	if event.get("kind") != "choice" or str(event.get("epoch", "")).is_empty() \
			or str(event.get("visit_id", "")).is_empty():
		return false
	var menu := _group_key(_node_id(event), str(event.get("step", "")))
	var options := _group_options(menu)
	if not _menu_requires_offer(menu, options):
		return false
	var offered := _offered_rows(event, options)
	if offered.is_empty():
		return false
	var group: Dictionary = _evidence.get_or_add(menu, {"chosen": [], "excluded": []})
	if group.get("seen_offer") == offered and group.get("seen_offer_at", 0) >= group.get("last_at", 0):
		return false
	group["seen_offer"] = offered
	group["seen_offer_at"] = _next_evidence_time(group)
	return true


func can_inspect_menu(menu: String) -> bool:
	if not _menu_requires_offer(menu, _group_options(menu)):
		return true
	var evidence: Dictionary = _evidence.get(menu, {})
	return not evidence.get("seen_offer", []).is_empty() or not evidence.get("chosen", []).is_empty() \
		or not _legacy_route_rows(menu).is_empty()


static func _menu_requires_offer(menu: String, options: Dictionary) -> bool:
	if options.is_empty():
		return false
	if menu == _group_key(SourceChoices.R_ORIGIN, SourceChoices.R_STEP):
		return options.values().all(func(row: Dictionary) -> bool:
			return row.get("requires_context", false) and row.get("text") is String)
	return menu.begins_with("OT:") and OTControls.PRE_MENU_GATES.has(menu.get_slice("@", 0).trim_prefix("OT:"))


static func _matching_row(options: Dictionary, native: String) -> String:
	for row: String in options:
		if options[row].get("native_id", row) == native:
			return row
	return ""


func _record_choice(proof: Dictionary) -> bool:
	var group: Dictionary = _evidence.get_or_add(proof.group, {"chosen": [], "excluded": []})
	_append_once(group.chosen, proof.selected)
	group["last"] = proof.selected
	group["last_at"] = _next_evidence_time(group)
	group["last_epoch"] = proof.epoch
	group["offered"] = proof.offered.duplicate()
	var chosen_target := _display_target(proof.options[proof.selected])
	for row: String in proof.offered:
		var target := _display_target(proof.options[row])
		if row != proof.selected and not target.is_empty() and target != chosen_target:
			_append_once(group.excluded, row)
	accepted.emit(proof.group)
	return true


static func _next_evidence_time(group: Dictionary) -> int:
	return maxi(int(Time.get_unix_time_from_system() * 1000000),
		maxi(int(group.get("last_at", 0)), int(group.get("seen_offer_at", 0))) + 1)


func latest_scope(menus: Array) -> String:
	var epoch := ""
	var recent := 0
	for menu: String in menus:
		var evidence: Dictionary = _evidence.get(menu, {})
		if int(evidence.get("last_at", 0)) > recent:
			recent = int(evidence.last_at)
			epoch = evidence.get("last_epoch", "")
	return epoch


func scoped_selected_row(menu: String, epoch: String) -> String:
	var evidence: Dictionary = _evidence.get(menu, {})
	return evidence.get("last", "") if not epoch.is_empty() and evidence.get("last_epoch") == epoch else ""


func _group_options(menu: String) -> Dictionary:
	# Index only the immutable script rows. Visits, offers and choices must
	# still be read live on each projection, including after loading a slot.
	if _source_options.has(menu):
		return _source_options[menu]
	var source: Array = _source_choices._menu_rows(menu)
	if source.is_empty():
		return _groups.get(menu, {})
	var verified := {}
	for row: Dictionary in source:
		verified[row.id] = row
	verified.make_read_only()
	_source_options[menu] = verified
	return verified


func menus_for_node(node: String) -> Dictionary:
	return _source_choices.menus_for_node(node)


func selectable_source_rows(menu: String) -> Array:
	return _source_choices._menu_rows(menu).filter(
		func(row: Dictionary) -> bool: return row.get("enabled", false)
	).map(func(row: Dictionary) -> String: return row.id)


func was_chosen(menu: String, row: String) -> bool:
	return row in _evidence.get(menu, {}).get("chosen", []) or row in _legacy_route_rows(menu)


func selected_row(menu: String) -> String:
	var evidence: Dictionary = _evidence.get(menu, {})
	if evidence.has("last"):
		return evidence.last
	var chosen: Array = evidence.get("chosen", []).duplicate()
	for row: String in _legacy_route_rows(menu):
		_append_once(chosen, row)
	return chosen[0] if chosen.size() == 1 else ""


func _legacy_route_rows(menu: String) -> Array[String]:
	var chosen: Array[String] = []
	var options := _group_options(menu)
	# Chapter visits and endpoint-only pairs can be shared by different input rows.
	# The archived original edge ID identifies the actual source menu row.
	for row: String in options:
		var option: Dictionary = options[row]
		var edge: String = option.get("edge", "")
		if not edge.is_empty() and _history.has_route_edge(edge):
			chosen.append(row)
			continue
		for route: Dictionary in option.get("cases", []):
			edge = route.get("edge_id", "")
			if not edge.is_empty() and _history.has_route_edge(edge):
				chosen.append(row)
				break
	return chosen


func was_offered(menu: String, row: String) -> bool:
	var evidence: Dictionary = _evidence.get(menu, {})
	if evidence.has("seen_offer") and evidence.get("seen_offer_at", 0) >= evidence.get("last_at", 0):
		return row in evidence.seen_offer
	if evidence.has("offered"):
		return row in evidence.offered
	return row in evidence.get("chosen", []) or row in evidence.get("excluded", []) or row in _legacy_route_rows(menu)


func export_marks() -> Dictionary:
	return _evidence.duplicate(true)


func prepare_marks(saved: Variant) -> Dictionary:
	var prepared := {}
	if not saved is Dictionary:
		return prepared
	for key: Variant in saved:
		if not key is String:
			continue
		var row: Variant = saved.get(key)
		if not row is Dictionary or not row.get("chosen") is Array or not row.get("excluded") is Array:
			continue
		var options := _group_options(key)
		if options.is_empty() or row["chosen"].size() > options.size() or row["excluded"].size() > options.size():
			continue
		var valid := func(id: Variant) -> bool: return id is String and options.has(id)
		if row["chosen"].all(valid) and row["excluded"].all(valid):
			var mark := {"chosen": row.chosen.duplicate(), "excluded": row.excluded.duplicate()}
			var shown: Variant = row.get("seen_offer")
			var shown_at: Variant = row.get("seen_offer_at")
			if (_menu_requires_offer(key, options) and shown is Array and not shown.is_empty()
					and shown.size() <= options.size() and shown.all(valid) and shown_at is int and shown_at > 0):
				mark["seen_offer"] = shown.duplicate()
				mark["seen_offer_at"] = shown_at
			if mark.chosen.is_empty() and not mark.has("seen_offer"):
				continue
			var last: Variant = row.get("last")
			if last in mark.chosen:
				mark["last"] = last
				var at: Variant = row.get("last_at")
				if at is int and at > 0:
					mark["last_at"] = at
					if row.get("last_epoch") is String and not row.last_epoch.is_empty():
						mark["last_epoch"] = row.last_epoch
				var offered: Variant = row.get("offered")
				if offered is Array and last in offered and offered.size() <= options.size() and offered.all(valid):
					mark["offered"] = offered.duplicate()
			prepared[key] = mark
	return prepared


func commit_marks(prepared: Dictionary) -> void:
	for key: String in prepared:
		var group: Dictionary = _evidence.get_or_add(key, {"chosen": [], "excluded": []})
		for state: String in ["chosen", "excluded"]:
			for row: String in prepared[key][state]:
				_append_once(group[state], row)
		var latest: Dictionary = prepared[key]
		if latest.get("seen_offer_at", 0) > group.get("seen_offer_at", 0):
			group["seen_offer"] = latest.seen_offer.duplicate()
			group["seen_offer_at"] = latest.seen_offer_at
		if latest.has("last") and (not group.has("last") or latest.get("last_at", 0) > group.get("last_at", 0)):
			group["last"] = latest.last
			group["last_at"] = latest.get("last_at", 0)
			group["last_epoch"] = latest.get("last_epoch", "")
			if latest.has("offered"):
				group["offered"] = latest.offered.duplicate()
			else:
				group.erase("offered")
	clear_pending()


func annotate(page_id: String, projection: Dictionary) -> void:
	if not _cells.has(page_id) or not projection.has("placements"):
		return
	var cells: Dictionary = _cells[page_id]
	var unlocked_slots := {}
	var frontier: Array[String] = []
	var links: Array[Dictionary] = []
	var states := node_states()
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


func node_states() -> Dictionary:
	var states := {}
	for key: String in _evidence:
		var options := _group_options(key)
		for row: String in _evidence[key]["excluded"]:
			var node := _display_target(options.get(row, {}))
			var source: String = options.get(row, {}).get("display_node", key.get_slice("@", 0))
			if not node.is_empty() and node != source and not states.has(node):
				states[node] = "not_chosen"
		for row: String in _evidence[key]["chosen"]:
			var node := _display_target(options.get(row, {}))
			var source: String = options.get(row, {}).get("display_node", key.get_slice("@", 0))
			if not node.is_empty() and node != source:
				states[node] = "chosen"
	return states


static func _display_target(option: Dictionary) -> String:
	return option.get("display_target", option.get("target", ""))


static func _group_key(node: String, step: String) -> String:
	return node + "@" + step


static func _node_id(ref: Dictionary) -> String:
	return str(ref.get("source", "")) + ":" + str(ref.get("scene", ""))


static func _append_once(values: Array, value: String) -> bool:
	if values.has(value):
		return false
	values.append(value)
	return true
